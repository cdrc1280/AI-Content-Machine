"""Facebook Page videos and Reels through the Graph API."""

import time

import httpx

from app.modules.connections.keys import EnvKey, get_key, require_key
from app.modules.connections.vault import Secret, require_secret, save_secret
from app.modules.publishing.http import UPLOAD_TIMEOUT, call
from app.modules.publishing.schemas import Post, Published
from app.shared.errors import StepFailed

VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"
GRAPH_VIDEO = f"https://graph-video.facebook.com/{VERSION}"
RUPLOAD = f"https://rupload.facebook.com/video-upload/{VERSION}"

POST_CHECKS = 13
POST_WAIT_SECONDS = 15


def connect_page(user_token: str) -> str:
    """Trades a Graph API Explorer token for a long-lived Page token."""
    with httpx.Client(timeout=30) as http:
        long_lived = call(
            http, "Facebook token", "GET", f"{GRAPH}/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": require_key(EnvKey.FACEBOOK_APP_ID),
                "client_secret": require_key(EnvKey.FACEBOOK_APP_SECRET),
                "fb_exchange_token": user_token,
            },
        ).json()["access_token"]  # fmt: skip
        pages = call(
            http, "Facebook pages", "GET", f"{GRAPH}/me/accounts", headers=auth_header(long_lived)
        ).json()["data"]
    wanted = get_key(EnvKey.FACEBOOK_PAGE_ID)
    matches = [p for p in pages if p["id"] == wanted] if wanted else pages
    if len(matches) != 1:
        options = ", ".join(f"{p['name']} = {p['id']}" for p in pages) or "none"
        raise StepFailed(
            "Set FACEBOOK_PAGE_ID in .env to the Page to use, run: docker compose up -d, then try again."
            f" Pages found: {options}"
        )
    save_secret(Secret.FACEBOOK_PAGE_ID, matches[0]["id"])
    save_secret(Secret.FACEBOOK_PAGE_TOKEN, matches[0]["access_token"])
    return f"Connected to {matches[0]['name']}"


def check() -> str:
    page, token = page_and_token()
    with httpx.Client(timeout=30) as http:
        reply = call(
            http, "Facebook", "GET", f"{GRAPH}/{page}", params={"fields": "name"}, headers=auth_header(token)
        )
    return f"Connected to {reply.json()['name']}"


def publish_video(post: Post) -> Published:
    page, token = page_and_token()
    with httpx.Client(timeout=UPLOAD_TIMEOUT) as http, post.file.open("rb") as f:
        reply = call(
            http, "Facebook video", "POST", f"{GRAPH_VIDEO}/{page}/videos", commits=True,
            headers=auth_header(token),
            data={"title": post.text.title, "description": post.text.body},
            files={"source": ("video.mp4", f, "video/mp4")},
        )  # fmt: skip
        video_id = str(reply.json()["id"])
        warning = None
        try:
            post_id = _wait_for_post(http, video_id, token)
            post_path = post_id if "_" in post_id else f"{page}_{post_id}"
            call(
                http,
                "AI label",
                "POST",
                f"{GRAPH}/{post_path}",
                data={"is_ai_generated": "true"},
                headers=auth_header(token),
            )
        except StepFailed as e:
            warning = f"{e}. Turn on the AI label for this post on Facebook yourself."
    return Published(
        video_id, f"https://www.facebook.com/{page}/videos/{video_id}", warning, ai_label=warning is None
    )


def _wait_for_post(http: httpx.Client, video_id: str, token: str) -> str:
    """Facebook creates the post a while after the upload, and only a post can carry the AI label."""
    for attempt in range(POST_CHECKS):
        if attempt:
            time.sleep(POST_WAIT_SECONDS)
        found = call(
            http,
            "AI label",
            "GET",
            f"{GRAPH}/{video_id}",
            params={"fields": "post_id"},
            headers=auth_header(token),
        )
        if post_id := found.json().get("post_id"):
            return str(post_id)
    raise StepFailed("AI label: Facebook has not created the post yet")


def publish_reel(post: Post) -> Published:
    page, token = page_and_token()
    size = post.file.stat().st_size
    with httpx.Client(timeout=UPLOAD_TIMEOUT) as http:
        start = call(
            http,
            "Facebook Reel",
            "POST",
            f"{GRAPH}/{page}/video_reels",
            data={"upload_phase": "start"},
            headers=auth_header(token),
        )
        video_id = str(start.json()["video_id"])
        with post.file.open("rb") as f:
            call(
                http, "Facebook Reel upload", "POST", f"{RUPLOAD}/{video_id}", content=f,
                headers={
                    "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
                },
            )  # fmt: skip
        call(
            http, "Facebook Reel publish", "POST", f"{GRAPH}/{page}/video_reels", commits=True,
            headers=auth_header(token),
            data={
                "upload_phase": "finish", "video_id": video_id, "video_state": "PUBLISHED",
                "description": post.text.body, "is_ai_generated": "true",
            },
        )  # fmt: skip
    return Published(video_id, f"https://www.facebook.com/reel/{video_id}")


def page_and_token() -> tuple[str, str]:
    return require_secret(Secret.FACEBOOK_PAGE_ID), require_secret(Secret.FACEBOOK_PAGE_TOKEN)


def auth_header(token: str) -> dict[str, str]:
    """Sent as a header so tokens never show up in URLs or logs."""
    return {"Authorization": f"Bearer {token}"}
