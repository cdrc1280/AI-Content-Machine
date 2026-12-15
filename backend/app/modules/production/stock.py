"""Stock clips from Pexels, then Pixabay, kept in a size-limited local cache."""

import os
from dataclasses import dataclass
from pathlib import Path

import httpx

from app.modules.connections.vault import Secret, get_secret
from app.modules.licenses.schemas import Asset
from app.modules.licenses.store import require_license
from app.shared.config import get_config
from app.shared.errors import StepFailed

CACHE_LIMIT_BYTES = 2 * 1024**3
MAX_CLIP_BYTES = 150 * 1024**2
TARGET_SHORT_SIDE = 1080


@dataclass(frozen=True)
class Clip:
    key: str
    url: str
    asset: Asset


@dataclass(frozen=True)
class StockClip:
    path: Path
    asset: Asset


def has_stock_key() -> bool:
    return bool(get_secret(Secret.PEXELS_API_KEY) or get_secret(Secret.PIXABAY_API_KEY))


def find_clips(queries: list[str], count: int, portrait: bool, used: set[str]) -> list[StockClip]:
    """Tries each query in turn until it has `count` clips this video has not used yet."""
    found: list[StockClip] = []
    errors: list[str] = []
    with httpx.Client(timeout=30, follow_redirects=True) as http:
        for query in queries:
            for search in (_pexels, _pixabay):
                if len(found) >= count:
                    return found
                try:
                    clips = search(http, query, portrait)
                    for clip in clips:
                        if clip.key in used or len(found) >= count:
                            continue
                        found.append(StockClip(_download(http, clip), require_license(clip.asset)))
                        used.add(clip.key)
                except httpx.HTTPStatusError as e:
                    errors.append(f"{search.__name__.strip('_')} answered {e.response.status_code}")
                except httpx.HTTPError as e:
                    errors.append(f"{search.__name__.strip('_')}: {type(e).__name__}")
    if not found and errors:
        raise StepFailed(f"Stock video search failed: {', '.join(sorted(set(errors)))}")
    return found


def _pexels(http: httpx.Client, query: str, portrait: bool) -> list[Clip]:
    key = get_secret(Secret.PEXELS_API_KEY)
    if not key:
        return []
    reply = http.get(
        "https://api.pexels.com/videos/search",
        params={"query": query, "per_page": 15, "orientation": "portrait" if portrait else "landscape"},
        headers={"Authorization": key},
    ).raise_for_status()
    clips = []
    for video in reply.json().get("videos", []):
        files = [f for f in video["video_files"] if f.get("width") and f.get("file_type") == "video/mp4"]
        if files:
            best = min(files, key=lambda f: abs(min(f["width"], f["height"]) - TARGET_SHORT_SIDE))
            key = f"pexels-{video['id']}-{min(best['width'], best['height'])}"
            asset = _asset(
                key, "Pexels License", "https://www.pexels.com/license/", video["url"], video["user"]["name"]
            )
            clips.append(Clip(key, best["link"], asset))
    return clips


def _pixabay(http: httpx.Client, query: str, portrait: bool) -> list[Clip]:
    key = get_secret(Secret.PIXABAY_API_KEY)
    if not key:
        return []
    reply = http.get(
        "https://pixabay.com/api/videos/",
        params={"key": key, "q": query[:100], "per_page": 15, "safesearch": "true"},
    ).raise_for_status()
    hits = reply.json().get("hits", [])
    # Pixabay has no orientation filter for videos: put matching shapes first.
    hits.sort(key=lambda h: (h["videos"]["medium"]["height"] > h["videos"]["medium"]["width"]) != portrait)
    clips = []
    for hit in hits:
        key = f"pixabay-{hit['id']}"
        terms = "https://pixabay.com/service/license-summary/"
        asset = _asset(key, "Pixabay Content License", terms, hit["pageURL"], hit["user"])
        clips.append(Clip(key, hit["videos"]["medium"]["url"], asset))
    return clips


def _asset(key: str, name: str, terms: str, page: str, author: str) -> Asset:
    rights = f"Free for commercial use, also edited. No credit required. Terms: {terms}"
    return Asset(kind="footage", key=key, source=page, license=name, rights=rights, author=author)


def _download(http: httpx.Client, clip: Clip) -> Path:
    cache = get_config().clip_cache_dir
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"{clip.key}.mp4"
    if path.exists():
        os.utime(path)  # marks it as recently used for trim_cache
        return path
    partial = path.with_suffix(".part")
    with http.stream("GET", clip.url) as reply:
        reply.raise_for_status()
        size = 0
        with partial.open("wb") as f:
            for chunk in reply.iter_bytes(1 << 20):
                size += len(chunk)
                if size > MAX_CLIP_BYTES:
                    break
                f.write(chunk)
    if size > MAX_CLIP_BYTES:
        partial.unlink()
        raise httpx.TransportError("clip too large")
    partial.replace(path)
    return path


def trim_cache(limit: int = CACHE_LIMIT_BYTES) -> int:
    """Deletes the least recently used clips until the cache fits. Returns the bytes freed."""
    files = sorted(get_config().clip_cache_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    kept = freed = 0
    for file in files:
        size = file.stat().st_size
        if kept + size > limit:
            file.unlink()
            freed += size
        else:
            kept += size
    return freed
