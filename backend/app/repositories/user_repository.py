import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        statement = select(User).where(User.id == user_id)
        return self.db.scalar(statement)

    def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(User.email == email)
        return self.db.scalar(statement)

    def create(
        self,
        email: str,
        full_name: str,
        hashed_password: str,
    ) -> User:
        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hashed_password,
        )

        try:
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)

            return user

        except IntegrityError:
            self.db.rollback()
            raise

    def update(self, user: User) -> User:
        try:
            self.db.commit()
            self.db.refresh(user)

            return user

        except IntegrityError:
            self.db.rollback()
            raise