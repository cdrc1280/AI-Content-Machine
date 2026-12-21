"""Request shapes, checked against fake platforms. Real accounts still need a live test."""

from pathlib import Path

import httpx
import pytest

from app.modules.connections.keys import EnvKey
from app.modules.connections.vault import Secret, get_secret, save_secret
from app.modules.content.catalog import styles
from app.modules.content.schemas import Script
from app.modules.publishing import facebook, tiktok, youtube
from app.modules.publishing.http import call
from app.modules.publishing.schemas import Post, PublishUncertain
from app.modules.publishing.targets import Target
from app.modules.publishing.text import post_text


@pytest.fixture
def post(tmp_path: Path, script: Script, monkeypatch: pytest.MonkeyPatch) -> Post:
    (tmp_path / "v.mp4").write_bytes(b"x" * 100)
    (tmp_path / "t.jpg").write_bytes(b"jpg")
    for secret in Secret:
        save_secret(secret, "saved")
    for key in EnvKey:
        monkeypatch.setenv(key, "set")
    return Post(
        tmp_path / "v.mp4",
        tmp_path / "t.jpg",
        post_text(Target.YOUTUBE, script, [], [], []),
        styles()["nature_epic"],
        "public",
    )


def fake(monkeypatch: pytest.MonkeyPatch, handler) -> list[httpx.Request]:
    seen: list[httpx.Request] = []
    real = httpx.Client

    def wrapped(request: httpx.Request) -> httpx.Response:
        request.read()
        seen.append(request)
        return handler(request)

    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(wrapped), **kw))
    return seen


def test_youtube_declares_ai_content_and_resumes_after_a_drop(post: Post, monkeypatch: pytest.MonkeyPatch) -> None:
    uploads = iter(["drop", 308, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            return httpx.Response(200, json={"access_token": "a"})
        if request.url.path == "/session":
            step = next(uploads)
            if step == "drop":
                raise httpx.ReadError("dropped")
            return httpx.Response(step, json={"id": "vid"}, headers={"range": "bytes=0-49"})
        return httpx.Response(200, json={"id": "x"}, headers={"location": "https://youtube.test/session"})

    seen = fake(monkeypatch, handler)
    assert youtube.publish(post, short=False).remote_id == "vid"
    start = next(r for r in seen if r.url.path.endswith("/videos"))
    assert b'"containsSyntheticMedia":true' in start.content
    ranges = [r.headers["content-range"] for r in seen if r.url.path == "/session"]
    assert ranges == ["bytes 0-99/100", "bytes */100", "bytes 50-99/100"]


def test_tiktok_declares_ai_content_and_keeps_the_new_refresh_token(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tiktok.time, "sleep", lambda _: None)
    creator = {
        "privacy_level_options": ["SELF_ONLY"], "duet_disabled": False, "comment_disabled": False,
        "stitch_disabled": False, "creator_nickname": "n",
    }  # fmt: skip
    answers = {
        "/v2/post/publish/creator_info/query/": creator,
        "/v2/post/publish/video/init/": {"publish_id": "p", "upload_url": "https://up.test/file"},
        "/v2/post/publish/status/fetch/": {"status": "PUBLISH_COMPLETE"},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v2/oauth/token/":
            return httpx.Response(200, json={"access_token": "a", "refresh_token": "rotated"})
        return httpx.Response(200, json={"data": answers.get(request.url.path), "error": {"code": "ok"}})

    seen = fake(monkeypatch, handler)
    result = tiktok.publish(post)
    init = next(r for r in seen if r.url.path.endswith("/init/"))
    assert b'"is_aigc":true' in init.content
    assert b'"privacy_level":"SELF_ONLY"' in init.content
    assert "private" in (result.warning or "")
    assert get_secret(Secret.TIKTOK_REFRESH_TOKEN) == "rotated"


def test_facebook_reel_declares_ai_content(post: Post, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = fake(monkeypatch, lambda _: httpx.Response(200, json={"video_id": "9", "success": True}))
    facebook.publish_reel(post)
    assert b"is_ai_generated=true" in seen[-1].content
    assert seen[1].headers["file_size"] == "100"


def test_losing_the_connection_on_the_final_call_is_uncertain(post: Post, monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    fake(monkeypatch, handler)
    with pytest.raises(PublishUncertain):
        facebook.publish_video(post)


@pytest.mark.parametrize("target", list(Target))
def test_credits_survive_a_text_that_is_too_long(target: Target, script: Script) -> None:
    long = script.model_copy(
        update={
            "title": "t" * 300,
            "description": "é" * 6000,
            "tiktok_caption": "c" * 4000,
            "facebook_caption": "f" * 9000,
        }
    )
    text = post_text(target, long, [], ["https://example.org"], ["Music by Ana, CC BY 4.0"])
    assert "Music by Ana, CC BY 4.0" in text.body
    if target.platform == "youtube":
        assert len(text.title) <= 100
        assert len(text.body.encode()) <= 5000
    if target is Target.TIKTOK:
        assert len(text.body) <= 2200


def test_each_platform_gets_its_own_text(script: Script) -> None:
    own = script.model_copy(update={"tiktok_caption": "for tiktok", "facebook_caption": "for facebook"})
    bodies = {t.platform: post_text(t, own, [], [], []).body for t in Target}
    assert bodies == {"youtube": "About octopuses", "tiktok": "for tiktok", "facebook": "for facebook"}


def test_chapters_are_listed_only_when_youtube_accepts_them(script: Script) -> None:
    good = [("Start", 0.0), ("Middle", 65.0), ("End", 3700.0)]
    assert "0:00 Start\n1:05 Middle\n1:01:40 End" in post_text(Target.YOUTUBE, script, good, [], []).body
    assert "0:00" not in post_text(Target.YOUTUBE, script, good[:2], [], []).body
    assert "0:00" not in post_text(Target.YOUTUBE_SHORTS, script, good, [], []).body


def test_a_busy_server_is_asked_again_but_a_post_is_never_sent_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.modules.publishing.http.time.sleep", lambda _: None)
    answers = iter([503, 200])
    seen = fake(monkeypatch, lambda r: httpx.Response(503 if r.method == "POST" else next(answers)))
    with httpx.Client() as http:
        assert call(http, "x", "GET", "https://x.test").status_code == 200
    assert len(seen) == 2
    with httpx.Client() as http, pytest.raises(PublishUncertain):
        call(http, "x", "POST", "https://x.test", commits=True)
    assert len(seen) == 3


def test_a_youtube_session_that_closed_after_the_last_byte_may_be_live(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    uploads = iter(["drop", 404])

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/session":
            step = next(uploads)
            if step == "drop":
                raise httpx.ReadError("dropped")
            return httpx.Response(int(step))
        return httpx.Response(
            200, json={"access_token": "a", "id": "x"}, headers={"location": "https://youtube.test/session"}
        )

    fake(monkeypatch, handler)
    with pytest.raises(PublishUncertain):
        youtube.publish(post, short=False)


def test_facebook_waits_for_the_post_to_label_it(post: Post, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(facebook.time, "sleep", lambda _: None)
    posts = iter([{}, {"post_id": "7"}])

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json=next(posts))
        return httpx.Response(200, json={"id": "v"})

    seen = fake(monkeypatch, handler)
    assert facebook.publish_video(post).ai_label is True
    assert b"is_ai_generated=true" in seen[-1].content
