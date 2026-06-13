from sqlalchemy.orm import Session

from lablens_api.db.models import AuditLog


def record_audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    user_id: str | None = None,
    resource_id: str | None = None,
    ip_address: str | None = None,
    request_id: str | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            request_id=request_id,
        )
    )
