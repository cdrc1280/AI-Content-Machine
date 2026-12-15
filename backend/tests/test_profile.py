import pytest
from fastapi.testclient import TestClient

from app.modules.agents import context
from app.modules.profile.schemas import ProfileForm
from app.modules.profile.store import save_profile

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def test_claude_sees_channel_details_but_no_personal_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    save_profile(
        ProfileForm(
            name="Private Name",
            email="me@example.test",
            phone="0917",
            location="Cebu",
            bio="My bio",
            channel_name="Deep Facts",
            niche="ocean life",
            audience="teens",
            tone="calm",
            website="site.test",
        )
    )
    prompts = [context.channel()]
    assert all(text in prompts[0] for text in ("Deep Facts", "ocean life", "teens", "calm"))
    private = ("Private Name", "me@example", "0917", "Cebu", "My bio", "site.test")
    assert not any(text in prompts[0] for text in private)


def test_an_empty_profile_adds_nothing_to_the_prompt() -> None:
    assert context.channel() == ""


def test_links_must_be_web_addresses(owner: TestClient) -> None:
    assert (
        owner.put("/api/profile", json={"website": "youtube.com/@me"}).json()["website"]
        == "https://youtube.com/@me"
    )
    assert owner.put("/api/profile", json={"website": "javascript://x.y/%0aalert(1)"}).status_code == 422


def test_only_real_images_are_accepted_as_photo(owner: TestClient) -> None:
    headers = {"Content-Type": "application/octet-stream"}
    assert owner.put("/api/profile/photo", content=b"<svg onload=alert(1)>", headers=headers).status_code == 409
    assert owner.put("/api/profile/photo", content=PNG + b"0" * 2_000_000, headers=headers).status_code == 409
    assert owner.put("/api/profile/photo", content=PNG, headers=headers).status_code == 204
    photo = owner.get("/api/profile/photo")
    assert (photo.content, photo.headers["content-type"]) == (PNG, "image/png")
    assert owner.get("/api/profile").json()["photo_version"]
    assert owner.delete("/api/profile/photo").status_code == 204
    assert owner.get("/api/profile/photo").status_code == 404
