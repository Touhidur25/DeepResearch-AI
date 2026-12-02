
from collections.abc import Generator

from sqlalchemy.orm import Session

from app.db.session import SessionLocal


def get_database_session() -> Generator[Session, None, None]:
    """
    Provide a database session and close it after request completion.
    """

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
