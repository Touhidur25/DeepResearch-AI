from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository


class AuthService:
    """
    Handles user authentication and credential verification.
    """

    def __init__(self, db: Session):
        self.user_repository = UserRepository(db)

    def authenticate_user(
        self,
        email: str,
        password: str,
    ) -> User | None:
        user = self.user_repository.get_by_email(email.lower())

        if user is None:
            return None

        if not verify_password(password, user.hashed_password):
            return None

        if not user.is_active:
            return None

        return user