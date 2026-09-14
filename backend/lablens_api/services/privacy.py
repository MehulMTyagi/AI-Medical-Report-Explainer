from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from lablens_api.db.models import AuditLog, Report, User
from lablens_api.schemas.auth import AccountExportResponse, AccountReportExport, UserResponse
from lablens_api.services.safety import SAFETY_NOTICE
from lablens_api.services.storage import ReportStorage


def build_account_export(db: Session, user: User) -> AccountExportResponse:
    reports = db.scalars(
        select(Report)
        .options(selectinload(Report.lab_results))
        .where(Report.user_id == user.id, Report.deleted_at.is_(None))
        .order_by(Report.created_at.desc())
    ).all()
    return AccountExportResponse(
        user=UserResponse.model_validate(user),
        reports=[
            AccountReportExport(
                id=report.id,
                original_filename=report.original_filename,
                status=report.status,
                report_date=report.report_date,
                lab_name=report.lab_name,
                result_count=len(report.lab_results),
            )
            for report in reports
        ],
        safety_notice=SAFETY_NOTICE,
    )


def delete_user_account(db: Session, storage: ReportStorage, user: User) -> int:
    reports = db.scalars(select(Report).where(Report.user_id == user.id)).all()
    deleted_reports = 0
    for report in reports:
        if report.storage_key and report.storage_key != "pending":
            storage.delete(report.storage_key)
        deleted_reports += 1
    for audit_log in db.scalars(select(AuditLog).where(AuditLog.user_id == user.id)):
        audit_log.user_id = None
    db.delete(user)
    return deleted_reports
