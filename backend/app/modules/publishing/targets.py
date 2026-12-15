from enum import StrEnum


class Target(StrEnum):
    YOUTUBE = "youtube"
    YOUTUBE_SHORTS = "youtube_shorts"
    FACEBOOK = "facebook"
    FACEBOOK_REEL = "facebook_reel"
    TIKTOK = "tiktok"

    @property
    def platform(self) -> str:
        return self.value.split("_")[0]

    @property
    def is_portrait(self) -> bool:
        return self not in (Target.YOUTUBE, Target.FACEBOOK)

    @property
    def label(self) -> str:
        return {"youtube": "YouTube", "facebook": "Facebook", "tiktok": "TikTok"}[self.platform] + {
            Target.YOUTUBE_SHORTS: " Shorts",
            Target.FACEBOOK: " video",
            Target.FACEBOOK_REEL: " Reel",
        }.get(self, "")
