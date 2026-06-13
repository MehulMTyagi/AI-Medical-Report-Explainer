import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from lablens_api.core.config import settings
from lablens_api.core.security import get_current_user
from lablens_api.db.models import LabResult, Report, User
from lablens_api.db.session import get_db
from lablens_api.schemas.reports import (
    AllTrendsResponse,
    LabResultResponse,
    MarkerTrendResponse,
    ReportDetailResponse,
    ReportListItem,
    ReportStatusResponse,
    ReportSummaryResponse,
    TrendPoint,
    TrendResponse,
)
from lablens_api.services.audit import record_audit
from lablens_api.services.explanation import summarize_trend
from lablens_api.services.extraction import (
    SUPPORTED_CONTENT_TYPES,
    OcrUnavailableError,
)
from lablens_api.services.rate_limit import check_upload_rate_limit
from lablens_api.services.report_processing import (
    ReportProcessingError,
    create_uploaded_report,
    process_uploaded_report,
)
from lablens_api.services.report_summary import build_report_summary, render_summary_pdf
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
    check_upload_rate_limit(request, current_user.id)

    content_type = (file.content_type or "").lower()
    if content_type not in SUPPORTED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Upload a PDF, JPG, PNG, or WEBP report")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    report = create_uploaded_report(
        db,
        storage,
        user_id=current_user.id,
        filename=file.filename or "report",
        content_type=content_type,
        content=content,
    )
    try:
        process_uploaded_report(db, report, content=content, content_type=content_type)
    except OcrUnavailableError as exc:
        db.commit()
        raise HTTPException(
            status_code=422,
            detail=(
                "This report needs OCR, but Tesseract is not installed or configured. "
                "Set LABLENS_TESSERACT_CMD or install the Tesseract binary."
            ),
        ) from exc
    except ReportProcessingError as exc:
        db.commit()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        db.commit()
        raise HTTPException(
            status_code=500,
            detail="Report processing failed. Please try again later.",
        ) from exc

    record_audit(
        db,
        user_id=current_user.id,
        action="report.uploaded",
        resource_type="report",
        resource_id=report.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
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


@router.get("/trends", response_model=AllTrendsResponse)
def get_all_marker_trends(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AllTrendsResponse:
    rows = db.scalars(
        select(LabResult)
        .join(Report)
        .where(Report.user_id == current_user.id, Report.deleted_at.is_(None))
        .order_by(LabResult.marker_name.asc(), Report.created_at.asc())
    ).all()

    grouped: dict[str, list[LabResult]] = {}
    display_names: dict[str, str] = {}
    for row in rows:
        grouped.setdefault(row.marker_name, []).append(row)
        display_names[row.marker_name] = row.display_name

    return AllTrendsResponse(
        markers=[
            _build_marker_trend_response(marker_name, display_names[marker_name], marker_rows)
            for marker_name, marker_rows in grouped.items()
        ]
    )


@router.get("/{report_id}", response_model=ReportDetailResponse)
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportDetailResponse:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    return _serialize_report_detail(report)


@router.get("/{report_id}/status", response_model=ReportStatusResponse)
def get_report_status(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportStatusResponse:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    return ReportStatusResponse(
        id=report.id,
        status=report.status,
        processing_error=report.processing_error,
        result_count=len(report.lab_results),
    )


@router.post("/{report_id}/retry", response_model=ReportDetailResponse)
def retry_report_processing(
    report_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportDetailResponse:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    content = storage.read(report.storage_key)
    try:
        process_uploaded_report(db, report, content=content, content_type=report.content_type)
    except OcrUnavailableError as exc:
        db.commit()
        raise HTTPException(
            status_code=422,
            detail=(
                "This report needs OCR, but Tesseract is not installed or configured. "
                "Set LABLENS_TESSERACT_CMD or install the Tesseract binary."
            ),
        ) from exc
    except ReportProcessingError as exc:
        db.commit()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        db.commit()
        raise HTTPException(
            status_code=500,
            detail="Report processing failed. Please try again later.",
        ) from exc

    record_audit(
        db,
        user_id=current_user.id,
        action="report.retried",
        resource_type="report",
        resource_id=report.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    hydrated_report = _get_owned_report_or_404(db, current_user.id, report.id)
    return _serialize_report_detail(hydrated_report)


@router.get("/{report_id}/summary", response_model=ReportSummaryResponse)
def get_report_summary(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportSummaryResponse:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    return build_report_summary(report)


@router.get("/{report_id}/export")
def export_report_summary(
    report_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    summary = build_report_summary(report)
    pdf_bytes = render_summary_pdf(summary)
    record_audit(
        db,
        user_id=current_user.id,
        action="report.exported",
        resource_type="report",
        resource_id=report.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    filename = f"lablens-report-{report.id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{report_id}/download")
def download_original_report(
    report_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    report = _get_owned_report_or_404(db, current_user.id, report_id)
    content = storage.read(report.storage_key)
    record_audit(
        db,
        user_id=current_user.id,
        action="report.downloaded",
        resource_type="report",
        resource_id=report.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return Response(
        content=content,
        media_type=report.content_type,
        headers={"Content-Disposition": f'attachment; filename="{report.original_filename}"'},
    )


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
        request_id=getattr(request.state, "request_id", None),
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

    trend = _build_marker_trend_response(normalized, normalized, rows)
    return TrendResponse(marker_name=trend.marker_name, points=trend.points, summary=trend.summary)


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
        processing_error=report.processing_error,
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
                confidence_score=result.confidence_score,
                explanation=result.explanation,
                doctor_questions=json.loads(result.doctor_questions),
            )
            for result in report.lab_results
        ],
        safety_notice=SAFETY_NOTICE,
    )


def _build_marker_trend_response(
    marker_name: str,
    display_name: str,
    rows: list[LabResult],
) -> MarkerTrendResponse:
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

    return MarkerTrendResponse(
        marker_name=marker_name,
        display_name=display_name,
        points=points,
        summary=summarize_trend(display_name, numeric_values),
    )
