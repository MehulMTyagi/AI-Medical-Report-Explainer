import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from lablens_api.core.config import settings
from lablens_api.core.crypto import encrypt_text
from lablens_api.core.security import get_current_user
from lablens_api.db.models import LabResult, Report, User
from lablens_api.db.session import get_db
from lablens_api.schemas.reports import (
    LabResultResponse,
    ReportDetailResponse,
    ReportListItem,
    TrendPoint,
    TrendResponse,
)
from lablens_api.services.audit import record_audit
from lablens_api.services.explanation import summarize_trend
from lablens_api.services.extraction import (
    SUPPORTED_CONTENT_TYPES,
    OcrUnavailableError,
    extract_text_from_upload,
)
from lablens_api.services.lab_parser import parse_lab_results
from lablens_api.services.metadata import extract_report_metadata
from lablens_api.services.safety import SAFETY_NOTICE
from lablens_api.services.storage import storage

router = APIRouter()


@router.post("", response_model=ReportDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_report(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportDetailResponse:
    content_type = (file.content_type or "").lower()
    if content_type not in SUPPORTED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Upload a PDF, JPG, PNG, or WEBP report")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    try:
        extracted_text = extract_text_from_upload(content, content_type)
    except OcrUnavailableError as exc:
        raise HTTPException(
            status_code=422,
            detail=(
                "This report needs OCR, but Tesseract is not installed or configured. "
                "Set LABLENS_TESSERACT_CMD or install the Tesseract binary."
            ),
        ) from exc

    if not extracted_text.strip():
        raise HTTPException(
            status_code=422,
            detail="No readable text was found in this report.",
        )

    metadata = extract_report_metadata(extracted_text)
    report = Report(
        user_id=current_user.id,
        original_filename=file.filename or "report",
        content_type=content_type,
        storage_key="pending",
        report_date=metadata.report_date,
        lab_name=metadata.lab_name,
        encrypted_extracted_text=encrypt_text(extracted_text),
    )
    db.add(report)
    db.flush()

    report.storage_key = storage.save(
        user_id=current_user.id,
        report_id=report.id,
        filename=file.filename or "report",
        content=content,
    )

    for parsed in parse_lab_results(extracted_text):
        db.add(
            LabResult(
                report_id=report.id,
                marker_name=parsed.marker_name,
                display_name=parsed.display_name,
                value=parsed.value,
                unit=parsed.unit,
                reference_range=parsed.reference_range,
                status=parsed.status,
                explanation=parsed.explanation,
                doctor_questions=json.dumps(parsed.doctor_questions),
            )
        )

    record_audit(
        db,
        user_id=current_user.id,
        action="report.uploaded",
        resource_type="report",
        resource_id=report.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    hydrated_report = _get_owned_report_or_404(db, current_user.id, report.id)
    return _serialize_report_detail(hydrated_report)


@router.get("", response_model=list[ReportListItem])
def list_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReportListItem]:
    reports = db.scalars(
        select(Report)
        .options(selectinload(Report.lab_results))
        .where(Report.user_id == current_user.id, Report.deleted_at.is_(None))
        .order_by(Report.created_at.desc())
    ).all()
    return [_serialize_report_list_item(report) for report in reports]


@router.get("/{report_id}", response_model=ReportDetailResponse)
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportDetailResponse:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    return _serialize_report_detail(report)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    report.deleted_at = datetime.now(UTC)
    storage.delete(report.storage_key)
    record_audit(
        db,
        user_id=current_user.id,
        action="report.deleted",
        resource_type="report",
        resource_id=report.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()


@router.get("/trends/{marker_name}", response_model=TrendResponse)
def get_marker_trend(
    marker_name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrendResponse:
    normalized = marker_name.strip().lower()
    rows = db.scalars(
        select(LabResult)
        .join(Report)
        .where(
            Report.user_id == current_user.id,
            Report.deleted_at.is_(None),
            LabResult.marker_name == normalized,
        )
        .order_by(Report.created_at.asc())
    ).all()

    points = [
        TrendPoint(
            report_id=row.report_id,
            report_date=row.report.report_date,
            created_at=row.report.created_at,
            value=row.value,
            unit=row.unit,
            status=row.status,
        )
        for row in rows
    ]
    numeric_values = []
    for point in points:
        try:
            numeric_values.append(float(point.value))
        except ValueError:
            continue

    return TrendResponse(
        marker_name=normalized,
        points=points,
        summary=summarize_trend(normalized, numeric_values),
    )


def _get_owned_report_or_404(db: Session, user_id: str, report_id: str) -> Report:
    report = db.scalar(
        select(Report)
        .options(selectinload(Report.lab_results))
        .where(Report.id == report_id, Report.user_id == user_id, Report.deleted_at.is_(None))
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


def _serialize_report_list_item(report: Report) -> ReportListItem:
    return ReportListItem(
        id=report.id,
        original_filename=report.original_filename,
        status=report.status,
        report_date=report.report_date,
        lab_name=report.lab_name,
        created_at=report.created_at,
        result_count=len(report.lab_results),
    )


def _serialize_report_detail(report: Report) -> ReportDetailResponse:
    base = _serialize_report_list_item(report).model_dump()
    return ReportDetailResponse(
        **base,
        lab_results=[
            LabResultResponse(
                id=result.id,
                marker_name=result.marker_name,
                display_name=result.display_name,
                value=result.value,
                unit=result.unit,
                reference_range=result.reference_range,
                status=result.status,
                explanation=result.explanation,
                doctor_questions=json.loads(result.doctor_questions),
            )
            for result in report.lab_results
        ],
        safety_notice=SAFETY_NOTICE,
    )
