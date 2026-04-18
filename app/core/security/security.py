from datetime import datetime, timedelta, timezone
from typing import Any, TypeAlias

import jwt

from app.core.config import settings

ALGORITHM = "HS256"
TokenPayload: TypeAlias = dict[str, Any]


def _build_expiration(
    *,
    minutes: int | None = None,
    hours: int | None = None,
    expires_delta: timedelta | None = None,
) -> datetime:
    if expires_delta is not None:
        return datetime.now(timezone.utc) + expires_delta
    if minutes is not None:
        return datetime.now(timezone.utc) + timedelta(minutes=minutes)
    if hours is not None:
        return datetime.now(timezone.utc) + timedelta(hours=hours)
    raise ValueError("An expiration window must be provided")


def create_access_token(
    subject: int | str, expires_delta: timedelta | None = None
) -> str:
    expire = _build_expiration(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        expires_delta=expires_delta,
    )
    payload: dict[str, str | datetime] = {"sub": str(subject), "exp": expire}
    return jwt.encode(
        payload, settings.SECRET_KEY_FOR_JWT_AUTH, algorithm=ALGORITHM
    )


def decode_access_token(token: str) -> TokenPayload:
    return jwt.decode(
        token, settings.SECRET_KEY_FOR_JWT_AUTH, algorithms=[ALGORITHM]
    )


def create_verification_token(email: str) -> str:
    expire = _build_expiration(
        hours=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS,
    )
    payload: dict[str, str | datetime] = {
        "sub": email,
        "exp": expire,
        "type": "email_verification",
    }
    return jwt.encode(
        payload, settings.EMAIL_VERIFICATION_SECRET, algorithm=ALGORITHM
    )


def decode_verification_token(token: str) -> str:
    payload: TokenPayload = jwt.decode(
        token, settings.EMAIL_VERIFICATION_SECRET, algorithms=[ALGORITHM]
    )
    if payload.get("type") != "email_verification":
        raise jwt.InvalidTokenError("Invalid token type")
    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise jwt.InvalidTokenError("Invalid token subject")
    return subject
