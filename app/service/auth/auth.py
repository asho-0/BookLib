import base64
import hashlib
import hmac
import logging
import os

import jwt

from app.core.security import (
    create_access_token,
    create_verification_token,
    decode_verification_token,
)
from app.db.models import UserTable
from app.db.repository.auth.user_repo import UserRepository
from app.service.auth.exceptions import (
    EmailAlreadyRegistered,
    EmailNotVerified,
    InvalidCredentials,
    InvalidVerificationToken,
    UsernameTaken,
)
from app.tasks.worker import send_verification_email

logger = logging.getLogger(__name__)

PASSWORD_ITERATIONS = 390_000


def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )
    return (
        f"{PASSWORD_ITERATIONS}$"
        f"{base64.b64encode(salt).decode()}$"
        f"{base64.b64encode(digest).decode()}"
    )


def _verify_password(password: str, hashed_password: str) -> bool:
    try:
        iterations_str, salt_b64, digest_b64 = hashed_password.split(
            "$", maxsplit=2
        )
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            base64.b64decode(salt_b64),
            int(iterations_str),
        )
        return hmac.compare_digest(digest, base64.b64decode(digest_b64))
    except (ValueError, TypeError):
        return False


class AuthService:
    def __init__(self, repo: UserRepository) -> None:
        self._repo = repo

    def register(self, username: str, email: str, password: str) -> UserTable:
        self._ensure_registration_is_available(username=username, email=email)
        token = create_verification_token(email)
        user = self._repo.add(
            self._build_user(
                username=username,
                email=email,
                password=password,
                verification_token=token,
            )
        )

        try:
            send_verification_email(email, token)
        except Exception:
            logger.warning("Verification email dispatch failed for user %s", user.id, exc_info=True)
        logger.info("User %s registered", user.id)
        return user

    def verify_email(self, token: str) -> None:
        email = self._decode_email_verification_token(token)
        user = self._repo.get_by_email(email)
        if not user:
            raise InvalidVerificationToken("User not found")
        if user.email_verified:
            return

        user.email_verified = True
        user.verification_token = None
        self._repo.update(user)
        logger.info("User %s verified email", user.id)

    def login(self, email: str, password: str) -> str:
        user = self._repo.get_by_email(email)
        if not user or not _verify_password(password, user.password_hash):
            raise InvalidCredentials("Invalid email or password")
        if not user.email_verified:
            raise EmailNotVerified("Please verify your email before logging in")

        token = create_access_token(subject=user.id)
        logger.info("User %s logged in", user.id)
        return token

    def delete_user(self, user_id: int) -> None:
        user = self._repo.get_by_id(user_id)
        if user is None:
            raise InvalidCredentials("User does not exist")
        self._repo.delete(user)
        logger.info("User %s deleted", user_id)

    def _ensure_registration_is_available(self, *, username: str, email: str) -> None:
        if self._repo.get_by_email(email):
            raise EmailAlreadyRegistered("Email already registered")
        if self._repo.get_by_username(username):
            raise UsernameTaken("Username already taken")

    def _build_user(
        self,
        *,
        username: str,
        email: str,
        password: str,
        verification_token: str,
    ) -> UserTable:
        return UserTable(
            username=username,
            email=email,
            password_hash=_hash_password(password),
            email_verified=False,
            verification_token=verification_token,
        )

    def _decode_email_verification_token(self, token: str) -> str:
        try:
            return decode_verification_token(token)
        except jwt.ExpiredSignatureError as exc:
            raise InvalidVerificationToken("Verification link has expired") from exc
        except jwt.InvalidTokenError as exc:
            raise InvalidVerificationToken("Invalid verification token") from exc
