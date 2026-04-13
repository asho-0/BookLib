from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import UserTable


class UserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_email(self, email: str) -> UserTable | None:
        return self._session.scalar(
            select(UserTable).where(UserTable.email == email)
        )

    def get_by_username(self, username: str) -> UserTable | None:
        return self._session.scalar(
            select(UserTable).where(UserTable.username == username)
        )

    def get_by_id(self, user_id: int) -> UserTable | None:
        return self._session.scalar(
            select(UserTable).where(UserTable.id == user_id)
        )

    def add(self, user: UserTable) -> UserTable:
        self._session.add(user)
        self._session.flush()
        self._session.refresh(user)
        return user

    def delete(self, user: UserTable) -> None:
        self._session.delete(user)
        self._session.flush()

    def update(self, user: UserTable) -> UserTable:
        self._session.add(user)
        self._session.flush()
        self._session.refresh(user)
        return user
