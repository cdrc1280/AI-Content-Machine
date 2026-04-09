"""
config.py
=========
Central configuration for the AI Content Machine.
All settings are loaded from your .env file.
You don't need to edit this file - just update your .env
"""

import os
from dotenv import load_dotenv

# Load all values from the .env file
load_dotenv()

# ---- AI / Script ----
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
FACEBOOK_PAGE_ACCESS_TOKEN = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN", "")
FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID", "")

# ---- TikTok ----
TIKTOK_ACCESS_TOKEN = os.getenv("TIKTOK_ACCESS_TOKEN", "")

# ---- Content Settings ----
VIDEOS_PER_RUN = int(os.getenv("VIDEOS_PER_RUN", 1))
SCRIPT_LANGUAGE = os.getenv("SCRIPT_LANGUAGE", "en")
CHANNEL_NICHE = os.getenv("CHANNEL_NICHE", "")

# ---- Video Specs ----
# YouTube / Facebook: 1280x720 (HD, much lighter on RAM than 1920x1080)
YOUTUBE_WIDTH = 1280
YOUTUBE_HEIGHT = 720

# TikTok: Portrait 720x1280 (9:16)
TIKTOK_WIDTH = 720
TIKTOK_HEIGHT = 1280

# Video duration target in seconds
VIDEO_DURATION_SECONDS = 60

# Output folders (will be created automatically)
OUTPUT_DIR = "output"
VIDEOS_DIR = f"{OUTPUT_DIR}/videos"
AUDIO_DIR = f"{OUTPUT_DIR}/audio"
IMAGES_DIR = f"{OUTPUT_DIR}/images"
THUMBNAILS_DIR = f"{OUTPUT_DIR}/thumbnails"

# ---- Windows System Paths ----
# We only define the STRING here. We do NOT import moviepy here.
IMAGEMAGICK_BINARY = os.getenv("IMAGEMAGICK_BINARY", r"C:\Program Files\ImageMagick-7.1.1-Q16-HDRI\magick.exe")

# Supported TTS voices (Microsoft Edge TTS - all FREE)
TTS_VOICES = {
    "en_male":   "en-US-GuyNeural",
    "en_female": "en-US-JennyNeural",
    "ph_female": "fil-PH-BlessicaNeural",
    "ph_male":   "fil-PH-AngeloNeural",
}
DEFAULT_VOICE = TTS_VOICES["en_female"]
