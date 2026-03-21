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
# YouTube / Facebook: Landscape 1920x1080 (16:9)
YOUTUBE_WIDTH = 1920
YOUTUBE_HEIGHT = 1080

# TikTok: Portrait 1080x1920 (9:16)
TIKTOK_WIDTH = 1080
TIKTOK_HEIGHT = 1920

# Video duration target in seconds
VIDEO_DURATION_SECONDS = 60  # 60-second videos work great for all platforms

# Output folders (will be created automatically)
OUTPUT_DIR = "output"
VIDEOS_DIR = f"{OUTPUT_DIR}/videos"
AUDIO_DIR = f"{OUTPUT_DIR}/audio"
IMAGES_DIR = f"{OUTPUT_DIR}/images"
THUMBNAILS_DIR = f"{OUTPUT_DIR}/thumbnails"

# Supported TTS voices (Microsoft Edge TTS - all FREE)
TTS_VOICES = {
    "en_male":   "en-US-GuyNeural",       # English male
    "en_female": "en-US-JennyNeural",     # English female (sounds natural)
    "ph_female": "fil-PH-BlessicaNeural", # Filipino female
    "ph_male":   "fil-PH-AngeloNeural",   # Filipino male
}
DEFAULT_VOICE = TTS_VOICES["en_female"]
