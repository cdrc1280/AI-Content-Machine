from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.modules.connections.keys import EnvKey
from app.modules.connections.vault import Secret, save_secret
from app.shared.config import REPO_ROOT


def test_env_keys_are_named_but_never_returned_or_saved(
    owner: TestClient, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(EnvKey.PEXELS_API_KEY, "super-secret-value")
    reply = owner.get("/api/connections")
    assert reply.json()["keys_set"] == ["PEXELS_API_KEY"]
    assert "super-secret-value" not in reply.text
    assert b"super-secret-value" not in b"".join(f.read_bytes() for f in data_dir.glob("studio.db*"))


def test_sign_in_tokens_are_encrypted(data_dir: Path) -> None:
    save_secret(Secret.YOUTUBE_REFRESH_TOKEN, "super-secret-value")
    assert b"super-secret-value" not in b"".join(f.read_bytes() for f in data_dir.glob("studio.db*"))
    assert (data_dir / "vault.key").stat().st_mode & 0o077 == 0


@pytest.mark.skipif(not (REPO_ROOT / "compose.yaml").exists(), reason="the test image holds only the backend")
def test_every_key_reaches_both_containers_and_is_in_the_example() -> None:
    compose, example = ((REPO_ROOT / name).read_text() for name in ("compose.yaml", ".env.example"))
    assert compose.count("*platform-keys") == 2
    for key in EnvKey:
        assert f"{key}: ${{{key}:-}}" in compose
        assert f"\n{key}=" in example


def test_youtube_callback_needs_the_matching_state(owner: TestClient) -> None:
    reply = owner.get("/api/connections/youtube/callback", params={"code": "x", "state": "forged"})
    assert reply.status_code == 502
    assert "expired" in reply.json()["detail"]
