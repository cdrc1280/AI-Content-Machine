"""
music_engine.py
===============
Royalty-free background music for viral faceless videos.

Sources (in priority order):
  1. Local files in assets/music/ (user-provided, zero cost)
  2. Pixabay Music API (free account, PIXABAY_API_KEY in .env)
  3. Silently skipped if neither is available

Usage:
  music_path = get_background_music(art_style)   # returns path or None
  mixed_path = mix_voice_and_music(voice, music, out)  # returns mixed path

Setup for Pixabay music (free):
  1. Register at https://pixabay.com/accounts/register/
  2. Get API key at https://pixabay.com/api/docs/
  3. Add PIXABAY_API_KEY=your_key to your .env
"""

import os
import json
import random
import requests

MUSIC_DIR        = "output/music"
MUSIC_CACHE_FILE = "output/music_cache.json"
LOCAL_MUSIC_DIR  = "assets/music"

# Per art-style music search queries (Pixabay music search)
STYLE_MUSIC = {
    "dark_fantasy":       "dark ambient cinematic horror atmosphere",
    "cinematic_doc":      "cinematic documentary ambient inspiring",
    "lofi_aesthetic":     "lofi chill hip hop relaxing beats",
    "neon_cyberpunk":     "synthwave electronic cyberpunk futuristic",
    "nature_epic":        "epic nature orchestral majestic",
    "true_crime_mystery": "dark suspense thriller mystery ambient",
    "epic_adventure":     "epic adventure orchestral action heroic",
    "hustle_motivation":  "motivational upbeat energy success",
}
DEFAULT_QUERY = "cinematic ambient background calm"


# ── CACHE HELPERS ─────────────────────────────────────────────────────────────

def _load_cache():
    if os.path.exists(MUSIC_CACHE_FILE):
        try:
            with open(MUSIC_CACHE_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_cache(cache):
    os.makedirs(os.path.dirname(MUSIC_CACHE_FILE), exist_ok=True)
    with open(MUSIC_CACHE_FILE, "w") as f:
        json.dump(cache, f, indent=2)


# ── LOCAL MUSIC FALLBACK ──────────────────────────────────────────────────────

def _get_local_music(style_id=""):
    """
    Pick a local file from assets/music/ if any exist.
    Naming convention: dark_fantasy_01.mp3, lofi_01.mp3, etc.
    Any .mp3/.wav/.m4a file works as a fallback.
    """
    for folder in [LOCAL_MUSIC_DIR, MUSIC_DIR]:
        if not os.path.isdir(folder):
            continue
        files = [f for f in os.listdir(folder)
                 if f.lower().endswith((".mp3", ".wav", ".m4a", ".ogg"))]
        if not files:
            continue
        # Prefer style-matched file
        style_files = [f for f in files if style_id and style_id in f.lower()]
        chosen = random.choice(style_files if style_files else files)
        path = os.path.join(folder, chosen)
        print(f"[MUSIC] Using local file: {chosen}")
        return path
    return None


# ── PIXABAY DOWNLOAD ──────────────────────────────────────────────────────────

def _search_pixabay(query, api_key):
    """Search Pixabay for music tracks. Returns list of hit dicts."""
    try:
        r = requests.get(
            "https://pixabay.com/api/",
            params={
                "key":        api_key,
                "q":          query,
                "media_type": "music",
                "per_page":   15,
                "safesearch": "true",
            },
            timeout=15,
        )
        r.raise_for_status()
        return r.json().get("hits", [])
    except Exception as e:
        print(f"[MUSIC] Pixabay search error: {e}")
        return []


def _download_track(url, filename):
    """Download a track to MUSIC_DIR and return its path, or None on failure."""
    os.makedirs(MUSIC_DIR, exist_ok=True)
    dest = os.path.join(MUSIC_DIR, filename)
    if os.path.exists(dest) and os.path.getsize(dest) > 10_000:
        return dest
    try:
        r = requests.get(url, stream=True, timeout=60,
                         headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
        size_kb = os.path.getsize(dest) // 1024
        print(f"[MUSIC] Downloaded {filename} ({size_kb} KB)")
        return dest
    except Exception as e:
        print(f"[MUSIC] Download failed: {e}")
        if os.path.exists(dest):
            os.remove(dest)
        return None


def _fetch_from_pixabay(style_id, api_key):
    """Try to get a Pixabay music track for the given style. Returns path or None."""
    query = STYLE_MUSIC.get(style_id, DEFAULT_QUERY)
    print(f"[MUSIC] Searching Pixabay: {query}")
    hits = _search_pixabay(query, api_key)

    if not hits:
        hits = _search_pixabay(DEFAULT_QUERY, api_key)

    if not hits:
        return None

    # Prefer tracks with previewURL (full download)
    candidates = [h for h in hits[:8] if h.get("previewURL")]
    if not candidates:
        candidates = hits[:5]

    track = random.choice(candidates)
    audio_url = track.get("previewURL") or track.get("audio", "")
    if not audio_url:
        return None

    filename = f"music_{style_id}_{track.get('id', 'track')}.mp3"
    return _download_track(audio_url, filename)


# ── PUBLIC API ────────────────────────────────────────────────────────────────

def get_background_music(art_style=None):
    """
    Return a local path to a background music file, or None if unavailable.

    Priority:
      1. Cached track for this style (already downloaded)
      2. Local file in assets/music/
      3. Pixabay API download (requires PIXABAY_API_KEY)
    """
    import config
    style_id = (art_style or {}).get("id", "default")

    # 1. Check download cache
    cache = _load_cache()
    cached = cache.get(style_id)
    if cached and os.path.exists(cached) and os.path.getsize(cached) > 10_000:
        print(f"[MUSIC] Cache hit: {os.path.basename(cached)}")
        return cached

    # 2. Local files (no API needed)
    local = _get_local_music(style_id)
    if local:
        return local

    # 3. Pixabay API
    api_key = getattr(config, "PIXABAY_API_KEY", "")
    if not api_key:
        print("[MUSIC] No PIXABAY_API_KEY set — skipping background music.")
        print("[MUSIC] Tip: drop .mp3 files into assets/music/ for free music.")
        return None

    path = _fetch_from_pixabay(style_id, api_key)
    if path:
        cache[style_id] = path
        _save_cache(cache)
    return path


def mix_voice_and_music(voice_path, music_path, output_path, music_volume=None):
    """
    Mix voiceover with background music track.

    Args:
        voice_path:   Path to narration MP3
        music_path:   Path to music MP3 (will be looped/trimmed to match)
        output_path:  Where to save the mixed MP3
        music_volume: 0.0-1.0, fraction relative to voice (default: config.MUSIC_VOLUME)

    Returns:
        output_path on success, voice_path on any failure (graceful degradation).
    """
    import config

    if music_volume is None:
        music_volume = getattr(config, "MUSIC_VOLUME", 0.12)

    try:
        from moviepy.editor import AudioFileClip, CompositeAudioClip, concatenate_audioclips

        voice = AudioFileClip(voice_path)
        music = AudioFileClip(music_path)

        # Loop music if shorter than voice
        if music.duration < voice.duration:
            loops   = int(voice.duration / music.duration) + 2
            music   = concatenate_audioclips([music] * loops)

        music = music.subclip(0, voice.duration)
        music = music.volumex(music_volume)

        # Gentle fade in/out on music so it doesn't clip
        fade = min(2.0, voice.duration * 0.08)
        music = music.audio_fadein(fade).audio_fadeout(fade)

        mixed = CompositeAudioClip([voice, music])
        mixed.write_audiofile(output_path, fps=44100, verbose=False, logger=None)

        voice.close()
        music.close()

        size_kb = os.path.getsize(output_path) // 1024
        print(f"[MUSIC] Mixed audio ready ({size_kb} KB): {os.path.basename(output_path)}")
        return output_path

    except Exception as e:
        print(f"[MUSIC] Mix failed ({e}) — using voice only")
        return voice_path


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Testing music_engine...")
    track = get_background_music({"id": "lofi_aesthetic"})
    print(f"Track: {track}")
