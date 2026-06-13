import json

from sqlalchemy.orm import Session

from lablens_api.core.crypto import encrypt_text
from lablens_api.db.models import LabResult, Report
from lablens_api.services.extraction import extract_text_from_upload
from lablens_api.services.lab_parser import parse_lab_results
from lablens_api.services.metadata import extract_report_metadata
from lablens_api.services.storage import ReportStorage


class ReportProcessingError(RuntimeError):
    pass


def create_uploaded_report(
    db: Session,
    storage: ReportStorage,
    *,
    user_id: str,
    filename: str,
    content_type: str,
    content: bytes,
) -> Report:
    report = Report(
        user_id=user_id,
        original_filename=filename,
        content_type=content_type,
        storage_key="pending",
        status="uploaded",
        encrypted_extracted_text=encrypt_text(""),
    )
    db.add(report)
    db.flush()
    report.storage_key = storage.save(
        user_id=user_id,
        report_id=report.id,
        filename=filename,
        content=content,
    )
    db.flush()
    return report


def process_uploaded_report(
    db: Session,
    report: Report,
    *,
    content: bytes,
    content_type: str,
) -> Report:
    report.status = "processing"
    report.processing_error = None
    report.lab_results.clear()
    db.flush()
    try:
        extracted_text = extract_text_from_upload(content, content_type)
        if not extracted_text.strip():
            raise ReportProcessingError("No readable text was found in this report.")

        metadata = extract_report_metadata(extracted_text)
        report.report_date = metadata.report_date
        report.lab_name = metadata.lab_name
        report.encrypted_extracted_text = encrypt_text(extracted_text)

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
                    confidence_score=parsed.confidence_score,
                    explanation=parsed.explanation,
                    doctor_questions=json.dumps(parsed.doctor_questions),
                )
            )

        report.status = "processed"
        report.processing_error = None
        db.flush()
        return report
    except Exception as exc:
        report.status = "failed"
        report.processing_error = str(exc)
        db.flush()
        raise
