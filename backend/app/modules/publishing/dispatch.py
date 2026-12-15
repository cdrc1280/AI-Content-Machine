"""Which targets are ready to use, and which function publishes to each."""

from app.modules.connections.vault import Secret, saved_secrets
from app.modules.publishing import facebook, tiktok, youtube
from app.modules.publishing.schemas import Post, Published
from app.modules.publishing.targets import Target

NEEDS = {
    "youtube": Secret.YOUTUBE_REFRESH_TOKEN,
    "facebook": Secret.FACEBOOK_PAGE_TOKEN,
    "tiktok": Secret.TIKTOK_REFRESH_TOKEN,
}


def connected_platforms() -> set[str]:
    saved = saved_secrets()
    return {platform for platform, secret in NEEDS.items() if secret in saved}


def active_targets(enabled: list[Target]) -> list[Target]:
    connected = connected_platforms()
    return [t for t in enabled if t.platform in connected]


def publish(target: Target, post: Post) -> Published:
    match target:
        case Target.YOUTUBE | Target.YOUTUBE_SHORTS:
            return youtube.publish(post, short=target.is_portrait)
        case Target.FACEBOOK:
            return facebook.publish_video(post)
        case Target.FACEBOOK_REEL:
            return facebook.publish_reel(post)
        case Target.TIKTOK:
            return tiktok.publish(post)
