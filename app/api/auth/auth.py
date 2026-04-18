from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.security.user import get_current_user_id
from app.db.repository.auth.user_repo import UserRepository
from app.db.session import db
from app.schemas.auth import MessageSchema, TokenScheme, UserLoginScheme, UserRegisterScheme
from app.service.auth import AuthService
from app.service.auth.exceptions import (
    EmailAlreadyRegistered,
    EmailNotVerified,
    InvalidCredentials,
    InvalidVerificationToken,
    UsernameTaken,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])


def get_auth_service(
    session: Annotated[Session, Depends(db.db_dependency)],
) -> AuthService:
    return AuthService(repo=UserRepository(session))


@auth_router.post(
    "/register",
    response_model=MessageSchema,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    body: UserRegisterScheme,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageSchema:
    try:
        async with db.transaction():
            service.register(
                username=body.username,
                email=body.email,
                password=body.password,
            )
    except (EmailAlreadyRegistered, UsernameTaken) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return MessageSchema(
        message="Registration successful. Please verify your email before login."
    )


@auth_router.get("/verify", response_model=MessageSchema)
async def verify_email(
    token: str,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageSchema:
    try:
        async with db.transaction():
            service.verify_email(token)
    except InvalidVerificationToken as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return MessageSchema(message="Email verified successfully.")


@auth_router.post("/login", response_model=TokenScheme)
async def login(
    body: UserLoginScheme,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenScheme:
    try:
        token = service.login(email=body.email, password=body.password)
    except EmailNotVerified as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except InvalidCredentials as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    return TokenScheme(access_token=token)


@auth_router.delete("/delete", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    try:
        async with db.transaction():
            service.delete_user(current_user_id)
    except InvalidCredentials as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
