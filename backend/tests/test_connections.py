from pathlib import Path

from fastapi.testclient import TestClient


def test_secrets_are_encrypted_and_never_returned(owner: TestClient, data_dir: Path) -> None:
    owner.put("/api/connections/secrets/pexels_api_key", json={"value": "super-secret-value"})
    reply = owner.get("/api/connections")
    assert reply.json()["saved"] == ["pexels_api_key"]
    assert "super-secret-value" not in reply.text
    stored = b"".join(f.read_bytes() for f in data_dir.glob("studio.db*"))
    assert b"super-secret-value" not in stored
    assert (data_dir / "vault.key").stat().st_mode & 0o077 == 0


def test_youtube_callback_needs_the_matching_state(owner: TestClient) -> None:
    reply = owner.get("/api/connections/youtube/callback", params={"code": "x", "state": "forged"})
    assert reply.status_code == 502
    assert "expired" in reply.json()["detail"]
