import time

import httpx

from app.modules.publishing.schemas import PublishUncertain
from app.shared.errors import StepFailed

RETRY_DELAYS = (2, 8)
UPLOAD_TIMEOUT = httpx.Timeout(60, read=600, write=600)


def call(
    http: httpx.Client, what: str, method: str, url: str, *, commits: bool = False, **kwargs: object
) -> httpx.Response:
    """One request with readable errors. `commits` marks the request that makes the post live."""
    # A request that posts, or whose file is already read, is never sent twice.
    repeatable = not commits and "content" not in kwargs and "files" not in kwargs
    for delay in (*RETRY_DELAYS, None) if repeatable else (None,):
        try:
            reply = http.request(method, url, **kwargs)  # type: ignore[arg-type]
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            if delay is None:
                raise StepFailed(f"{what}: could not connect. Check the internet connection, then retry.") from e
        except httpx.HTTPError as e:
            if commits:
                raise PublishUncertain(f"{what}: connection lost ({type(e).__name__})") from e
            raise StepFailed(f"{what}: {type(e).__name__}") from e
        else:
            if delay is None or not (reply.status_code == 429 or reply.status_code >= 500):
                break
        time.sleep(delay)
    if reply.status_code >= 500 and commits:
        raise PublishUncertain(f"{what}: server error {reply.status_code}")
    if reply.is_error:
        raise StepFailed(f"{what}: {reply.status_code} {_reason(reply)}")
    return reply


def _reason(reply: httpx.Response) -> str:
    try:
        body = reply.json()
    except ValueError:
        return reply.reason_phrase
    error = body.get("error", body) if isinstance(body, dict) else body
    if isinstance(error, dict):
        return str(error.get("message") or error.get("code") or "")[:300]
    return str(body.get("error_description") or error)[:300]
