"""
config.py
=========
Central configuration for the AI Content Machine.
All settings are loaded from your .env file.
You don't need to edit this file - just update your .env or the Dashboard Settings!
"""

import os
from dotenv import load_dotenv

# Load all values from the .env file
load_dotenv()

# ---- Google Flow / Gemini AI (Primary) ----
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

# ---- Claude AI (Fallback) ----
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# ---- Music (optional — for background music mixing) ----
# Free key from https://pixabay.com/api/docs/ — leave blank to skip music
# Or drop .mp3 files into assets/music/ for zero-cost local music
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
MUSIC_VOLUME    = float(os.getenv("MUSIC_VOLUME", "0.12"))  # 0.0-1.0, under voiceover

# ---- Media ----
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")

# ---- YouTube ----
YOUTUBE_CLIENT_SECRETS_FILE = os.getenv("YOUTUBE_CLIENT_SECRETS_FILE", "client_secret.json")
YOUTUBE_CHANNEL_URL = os.getenv("YOUTUBE_CHANNEL_URL", "")

# ---- Facebook ----
FACEBOOK_APP_ID = os.getenv("FACEBOOK_APP_ID", "")
FACEBOOK_APP_SECRET = os.getenv("FACEBOOK_APP_SECRET", "")
FACEBOOK_PAGE_ACCESS_TOKEN = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN", "")
FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID", "")

# ---- TikTok ----
TIKTOK_ACCESS_TOKEN = os.getenv("TIKTOK_ACCESS_TOKEN", "")

# ---- Content Settings ----
VIDEOS_PER_RUN = int(os.getenv("VIDEOS_PER_RUN", 1))
SCRIPT_LANGUAGE = os.getenv("SCRIPT_LANGUAGE", "en")
CHANNEL_NICHE = os.getenv("CHANNEL_NICHE", "")

# ---- Video Specs ----
# YouTube / Facebook: 1280x720 (HD, lighter on RAM than 1920x1080)
YOUTUBE_WIDTH = 1280
YOUTUBE_HEIGHT = 720

# TikTok / Shorts / Reels: Portrait 720x1280 (9:16)
TIKTOK_WIDTH = 720
TIKTOK_HEIGHT = 1280

# Video duration target in seconds (30s, 60s, 90s, etc.)
VIDEO_DURATION_SECONDS = int(os.getenv("VIDEO_DURATION_SECONDS", 60))

# ---- Storage & Zero-Local-Storage Cleanup ----
AUTO_CLEANUP_AFTER_UPLOAD = os.getenv("AUTO_CLEANUP_AFTER_UPLOAD", "true").lower() in ("true", "1", "yes")
CLEAN_SCRATCH_FILES = os.getenv("CLEAN_SCRATCH_FILES", "true").lower() in ("true", "1", "yes")

# Output folders (will be created automatically)
OUTPUT_DIR = "output"
VIDEOS_DIR = f"{OUTPUT_DIR}/videos"
AUDIO_DIR = f"{OUTPUT_DIR}/audio"
IMAGES_DIR = f"{OUTPUT_DIR}/images"
THUMBNAILS_DIR = f"{OUTPUT_DIR}/thumbnails"

# ---- Windows System Paths ----
IMAGEMAGICK_BINARY = os.getenv("IMAGEMAGICK_BINARY", r"C:\Program Files\ImageMagick-7.1.2-Q16-HDRI\magick.exe")

# Supported TTS voices (Microsoft Edge TTS - all FREE)
TTS_VOICES = {
    "en_female_us": "en-US-JennyNeural",
    "en_male_us":   "en-US-GuyNeural",
    "en_female_uk": "en-GB-SoniaNeural",
    "en_male_uk":   "en-GB-RyanNeural",
    "ph_female":    "fil-PH-BlessicaNeural",
    "ph_male":      "fil-PH-AngeloNeural",
}
DEFAULT_VOICE = TTS_VOICES["en_female_us"]

# Dashboard server port
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", 8765))
