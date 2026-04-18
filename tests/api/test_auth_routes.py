import app.api.auth.auth as auth_api
from app.schemas.auth import MessageSchema
from app.service.auth.exceptions import InvalidCredentials


def test_register_endpoint_returns_success_message(client, api_app) -> None:
    class StubAuthService:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str, str]] = []

        def register(self, username: str, email: str, password: str) -> None:
            self.calls.append((username, email, password))

    stub_service = StubAuthService()
    api_app.dependency_overrides[auth_api.get_auth_service] = lambda: stub_service

    response = client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.com",
            "password": "super-secret",
        },
    )

    assert response.status_code == 201
    assert response.json() == MessageSchema(
        message="Registration successful. Please verify your email before login."
    ).model_dump()
    assert stub_service.calls == [("alice", "alice@example.com", "super-secret")]


def test_login_endpoint_maps_invalid_credentials_to_401(client, api_app) -> None:
    class StubAuthService:
        def login(self, email: str, password: str) -> str:
            raise InvalidCredentials("Invalid email or password")

    api_app.dependency_overrides[auth_api.get_auth_service] = lambda: StubAuthService()

    response = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_delete_account_returns_204(client, api_app) -> None:
    class StubAuthService:
        def delete_user(self, user_id: int) -> None:
            assert user_id == 99

    api_app.dependency_overrides[auth_api.get_current_user_id] = lambda: 99
    api_app.dependency_overrides[auth_api.get_auth_service] = lambda: StubAuthService()

    response = client.delete("/auth/delete")

    assert response.status_code == 204
    assert response.content == b""
