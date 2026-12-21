"""TikTok Content Posting API: OAuth with rotating refresh tokens, and direct post."""

import time
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from app.modules.connections.keys import EnvKey, require_key
from app.modules.connections.vault import Secret, require_secret, save_secret
from app.modules.publishing.http import UPLOAD_TIMEOUT, call
from app.modules.publishing.schemas import Post, Published, PublishUncertain
from app.shared.errors import StepFailed

API = "https://open.tiktokapis.com/v2"
CHUNK = 10_000_000
SINGLE_CHUNK_LIMIT = 64_000_000
POLL_SECONDS = 5
POLL_ATTEMPTS = 60


def consent_url(state: str) -> str:
    query = {
        "client_key": require_key(EnvKey.TIKTOK_CLIENT_KEY),
        "redirect_uri": require_key(EnvKey.TIKTOK_REDIRECT_URI),
        "response_type": "code",
        "scope": "user.info.basic,video.publish",
        "state": state,
    }
    return f"https://www.tiktok.com/v2/auth/authorize/?{urlencode(query)}"


def read_redirect(url: str) -> tuple[str, str]:
    """The code and state from the address the owner pastes after approving."""
    query = parse_qs(urlparse(url.strip()).query)
    if "code" not in query or "state" not in query:
        raise StepFailed("Paste the full address TikTok sent you to. It contains code= and state=.")
    return query["code"][0], query["state"][0]


def finish_consent(code: str) -> None:
    with httpx.Client(timeout=30) as http:
        _token(
            http,
            grant_type="authorization_code",
            code=code,
            redirect_uri=require_key(EnvKey.TIKTOK_REDIRECT_URI),
        )


def check() -> str:
    with httpx.Client(timeout=30) as http:
        creator = _creator(http, _refresh(http))
    return f"Connected to {creator['creator_nickname']}"


def publish(post: Post) -> Published:
    size = post.file.stat().st_size
    chunk = size if size <= SINGLE_CHUNK_LIMIT else CHUNK
    chunks = size // chunk
    with httpx.Client(timeout=UPLOAD_TIMEOUT) as http:
        token = _refresh(http)
        creator = _creator(http, token)
        levels = creator["privacy_level_options"]
        wanted = "PUBLIC_TO_EVERYONE" if post.privacy == "public" else "SELF_ONLY"
        privacy = wanted if wanted in levels else "SELF_ONLY"
        start = _api(
            http, "TikTok upload", "post/publish/video/init/", token,
            {
                "post_info": {
                    "title": post.text.body,
                    "privacy_level": privacy,
                    "disable_duet": creator["duet_disabled"],
                    "disable_comment": creator["comment_disabled"],
                    "disable_stitch": creator["stitch_disabled"],
                    "brand_content_toggle": False,
                    "brand_organic_toggle": False,
                    "is_aigc": True,
                },
                "source_info": {
                    "source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": chunks,
                },
            },
        )  # fmt: skip
        with post.file.open("rb") as f:
            for i in range(chunks):
                last = i == chunks - 1
                data = f.read() if last else f.read(chunk)
                first = i * chunk
                call(
                    http, "TikTok upload", "PUT", start["upload_url"], content=data, commits=last,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Range": f"bytes {first}-{first + len(data) - 1}/{size}",
                    },
                )  # fmt: skip
        _wait(http, token, start["publish_id"])
    warning = None if privacy == wanted else "TikTok only allowed a private post (the app is not audited yet)"
    return Published(start["publish_id"], warning=warning)


def _wait(http: httpx.Client, token: str, publish_id: str) -> None:
    for _ in range(POLL_ATTEMPTS):
        time.sleep(POLL_SECONDS)
        try:
            state = _api(http, "TikTok status", "post/publish/status/fetch/", token, {"publish_id": publish_id})
        except StepFailed as e:
            raise PublishUncertain(str(e)) from e
        if state["status"] == "PUBLISH_COMPLETE":
            return
        if state["status"] == "FAILED":
            raise StepFailed(f"TikTok rejected the video: {state.get('fail_reason')}")
    raise PublishUncertain("TikTok is still processing the video")


def _creator(http: httpx.Client, token: str) -> dict[str, Any]:
    return _api(http, "TikTok account", "post/publish/creator_info/query/", token, {})


def _api(http: httpx.Client, what: str, path: str, token: str, body: dict[str, Any]) -> dict[str, Any]:
    reply = call(
        http, what, "POST", f"{API}/{path}", json=body, headers={"Authorization": f"Bearer {token}"}
    ).json()
    if reply.get("error", {}).get("code", "ok") != "ok":
        raise StepFailed(f"{what}: {reply['error'].get('message') or reply['error']['code']}")
    data: dict[str, Any] = reply["data"]
    return data


def _refresh(http: httpx.Client) -> str:
    return _token(http, grant_type="refresh_token", refresh_token=require_secret(Secret.TIKTOK_REFRESH_TOKEN))


def _token(http: httpx.Client, **grant: str) -> str:
    client = {
        "client_key": require_key(EnvKey.TIKTOK_CLIENT_KEY),
        "client_secret": require_key(EnvKey.TIKTOK_CLIENT_SECRET),
    }
    tokens = call(http, "TikTok sign-in", "POST", f"{API}/oauth/token/", data={**client, **grant}).json()
    if "access_token" not in tokens:
        raise StepFailed(f"TikTok sign-in: {tokens.get('error_description') or tokens.get('error')}")
    # TikTok replaces the refresh token on every use; the old one stops working.
    save_secret(Secret.TIKTOK_REFRESH_TOKEN, tokens["refresh_token"])
    return str(tokens["access_token"])
