from lablens_api.db.base import Base
from lablens_api.db.models import AuditLog, LabResult, Report, User  # noqa: F401
from lablens_api.db.session import engine


def main() -> None:
    Base.metadata.create_all(bind=engine)
    print("Database tables created.")


if __name__ == "__main__":
    main()

