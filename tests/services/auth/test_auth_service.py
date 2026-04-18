from collections.abc import Callable

import jwt
import pytest
from sqlalchemy.orm import Session

import app.service.auth.auth as auth_module
from app.core.security import decode_access_token
from app.db.repository.auth.user_repo import UserRepository
from app.service.auth import AuthService
from app.service.auth.auth import _hash_password
from app.service.auth.exceptions import (
    EmailAlreadyRegistered,
    EmailNotVerified,
    InvalidCredentials,
    InvalidVerificationToken,
    UsernameTaken,
)


def test_register_creates_user_and_dispatches_email(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    dispatched: dict[str, str] = {}

    def fake_send_verification_email(email: str, token: str) -> None:
        dispatched["email"] = email
        dispatched["token"] = token

    monkeypatch.setattr(auth_module, "send_verification_email", fake_send_verification_email)

    user = service.register(
        username="alice",
        email="alice@example.com",
        password="super-secret",
    )

    assert user.id is not None
    assert user.email_verified is False
    assert user.password_hash != "super-secret"
    assert dispatched["email"] == "alice@example.com"
    assert dispatched["token"] == user.verification_token
    assert repo.get_by_email("alice@example.com") is not None


def test_register_rejects_duplicate_email(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    user_factory(email="duplicate@example.com")

    with pytest.raises(EmailAlreadyRegistered):
        service.register(
            username="new-user",
            email="duplicate@example.com",
            password="super-secret",
        )


def test_register_rejects_duplicate_username(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    user_factory(username="duplicate-user", email="first@example.com")

    with pytest.raises(UsernameTaken):
        service.register(
            username="duplicate-user",
            email="second@example.com",
            password="super-secret",
        )


def test_verify_email_marks_user_as_verified(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    monkeypatch.setattr(auth_module, "send_verification_email", lambda *_args: None)

    user = service.register(
        username="bob",
        email="bob@example.com",
        password="super-secret",
    )

    assert user.verification_token is not None

    service.verify_email(user.verification_token)

    refreshed = repo.get_by_email("bob@example.com")
    assert refreshed is not None
    assert refreshed.email_verified is True
    assert refreshed.verification_token is None


def test_verify_email_rejects_invalid_token(
    db_session: Session,
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)

    with pytest.raises(InvalidVerificationToken):
        service.verify_email("not-a-valid-token")


def test_login_returns_access_token_for_verified_user(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    user = user_factory(
        username="verified-user",
        email="verified@example.com",
        password_hash=_hash_password("super-secret"),
        email_verified=True,
    )

    token = service.login(email="verified@example.com", password="super-secret")
    payload = decode_access_token(token)

    assert payload["sub"] == str(user.id)


def test_login_rejects_unverified_user(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    user_factory(
        email="pending@example.com",
        password_hash=_hash_password("super-secret"),
        email_verified=False,
    )

    with pytest.raises(EmailNotVerified):
        service.login(email="pending@example.com", password="super-secret")


def test_login_rejects_invalid_credentials(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    user_factory(
        email="verified@example.com",
        password_hash=_hash_password("super-secret"),
        email_verified=True,
    )

    with pytest.raises(InvalidCredentials):
        service.login(email="verified@example.com", password="wrong-password")


def test_delete_user_removes_existing_user(
    db_session: Session,
    user_factory: Callable[..., object],
) -> None:
    repo = UserRepository(db_session)
    service = AuthService(repo=repo)
    user = user_factory()

    service.delete_user(user.id)

    assert repo.get_by_id(user.id) is None
