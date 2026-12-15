import pytest
from fastapi.testclient import TestClient

from app.modules.auth import service
from tests.conftest import PASSWORD


@pytest.fixture(autouse=True)
def clear_failures() -> None:
    service._failures.clear()


def test_data_needs_a_session(visitor: TestClient) -> None:
    for path in (
        "videos",
        "connections",
        "settings",
        "schedule",
        "system",
        "profile",
        "notifications",
        "auth/devices",
    ):
        assert visitor.get(f"/api/{path}").status_code == 401


def test_password_can_only_be_set_once(owner: TestClient) -> None:
    assert owner.post("/api/auth/setup", json={"password": "another password"}).status_code == 409


def test_session_cookie_is_hidden_from_scripts(visitor: TestClient) -> None:
    reply = visitor.post("/api/auth/setup", json={"password": PASSWORD})
    assert "httponly" in reply.headers["set-cookie"].lower()


def test_login_locks_after_five_wrong_passwords(owner: TestClient) -> None:
    for _ in range(5):
        assert owner.post("/api/auth/login", json={"password": "nope"}).json()["detail"] == "Wrong password"
    assert "Too many" in owner.post("/api/auth/login", json={"password": PASSWORD}).json()["detail"]


def test_changing_the_password_ends_other_sessions(owner: TestClient) -> None:
    old = owner.cookies["acm_session"]
    body = {"current": PASSWORD, "new": "a brand new password"}
    assert owner.put("/api/auth/password", json=body).status_code == 204
    assert not service.is_valid(old)
    assert owner.get("/api/videos").status_code == 200


def test_other_sites_are_refused(owner: TestClient) -> None:
    assert owner.post("/api/auth/logout", headers={"Origin": "http://evil.test"}).status_code == 403
    assert owner.get("/api/videos", headers={"Host": "evil.test"}).status_code == 400


def test_signing_out_other_devices_keeps_this_one(owner: TestClient) -> None:
    this = owner.cookies["acm_session"]
    other = service.login(PASSWORD, "Mozilla/5.0 (Linux; Android 16) Chrome/140 Safari/537")
    devices = owner.get("/api/auth/devices").json()
    assert [d["name"] for d in devices if not d["current"]] == ["Chrome on Android"]
    assert owner.post("/api/auth/devices/sign-out-others").status_code == 204
    assert service.is_valid(this)
    assert not service.is_valid(other)
