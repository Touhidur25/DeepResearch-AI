
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import UserAlreadyExistsError
from app.core.security import get_password_hash, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import PasswordChange, UserCreate, UserUpdate


class UserService:
    """
    Contains business logic related to user management.
    """

    def __init__(self, db: Session):
        self.user_repository = UserRepository(db)

    def create_user(self, user_data: UserCreate) -> User:
        email = str(user_data.email).lower()

        existing_user = self.user_repository.get_by_email(email)

        if existing_user is not None:
            raise UserAlreadyExistsError(email)

        hashed_password = get_password_hash(user_data.password)

        try:
            return self.user_repository.create(
                email=email,
                full_name=user_data.full_name,
                hashed_password=hashed_password,
            )

        except IntegrityError as exc:
            raise UserAlreadyExistsError(email) from exc

    def update_user(
        self,
        user: User,
        user_data: UserUpdate,
    ) -> User:
        """
        Update the authenticated user's profile.
        """

        if user_data.email is not None:
            email = str(user_data.email).lower()

            existing_user = self.user_repository.get_by_email(email)

            if (
                existing_user is not None
                and existing_user.id != user.id
            ):
                raise UserAlreadyExistsError(email)

            user.email = email

        if user_data.full_name is not None:
            user.full_name = user_data.full_name

        try:
            return self.user_repository.update(user)

        except IntegrityError as exc:
            raise UserAlreadyExistsError(user.email) from exc

    def change_password(
        self,
        user: User,
        password_data: PasswordChange,
    ) -> None:
        """
        Verify the current password and update it with a new hash.
        """

        if not verify_password(
            password_data.current_password,
            user.hashed_password,
        ):
            raise ValueError("Current password is incorrect.")

        if verify_password(
            password_data.new_password,
            user.hashed_password,
        ):
            raise ValueError("New password must be different from current password.")

        user.hashed_password = get_password_hash(
            password_data.new_password
        )

        self.user_repository.update(user)

    def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.user_repository.get_by_id(user_id)

    def get_user_by_email(self, email: str) -> User | None:
        return self.user_repository.get_by_email(email.lower())
