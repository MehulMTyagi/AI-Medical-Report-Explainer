from sqlalchemy import text

from lablens_api.db.session import engine


def main() -> None:
    with engine.connect() as connection:
        value = connection.execute(text("select 1")).scalar_one()
    print(f"Database connection ok: {value}")


if __name__ == "__main__":
    main()

