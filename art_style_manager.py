"""
art_style_manager.py
====================
Manages the art style rotation system.

Pattern:
  Style 1 (Dark Fantasy)       → 60 videos → folder/playlist created
  Style 2 (Cinematic Doc)      → 60 videos → folder/playlist created
  Style 3 (Lofi Aesthetic)     → 60 videos → ...
  ... (8 styles total, then loops back to style 1)

Tracks progress in: output/art_style_state.json

Each style defines:
  - Name and description
  - Color grade parameters (contrast, saturation, warmth)
  - Caption color scheme
  - Visual search bias keywords
  - Letterbox style
  - Pexels search modifiers
"""

import os
import json
import datetime

STATE_FILE = "output/art_style_state.json"
VIDEOS_PER_STYLE = 60   # Change to any number


# ============================================================
# 8 ART STYLES — each produces distinctly different-looking videos
# ============================================================
ART_STYLES = [
    {
        "id": "dark_fantasy",
        "name": "Dark Fantasy & Horror",
        "description": "Moody, dark, supernatural — think aswang, myths, cursed places",
        "folder": "01_dark_fantasy",
        "playlist_title": "Dark Legends & Cursed Stories",
        "playlist_description": "Dark mythology, folklore, and horror facts told cinematically",
        # Color grade: high contrast, desaturated, blue/teal tint
        "color_grade": {
            "contrast": 1.45,
            "saturation": 0.75,
            "sharpness": 1.2,
            "brightness": 0.82,
            "tint": "cold",       # cold = blue shift, warm = orange shift, none
            "tint_strength": 0.18
        },
        "letterbox": True,        # Cinematic black bars
        "vignette_strength": 160, # Heavy vignette
        "caption_color": (200, 30, 30),    # Blood red
        "caption_bg": (0, 0, 0, 180),
        # What kinds of videos to make in this style
        "preferred_genres": [
            "filipino_folklore", "dark_history", "scary_facts",
            "greek_gods", "ocean_deep", "bible_stories"
        ],
        # Appended to Pexels search queries
        "visual_keywords": ["dark", "moody", "dramatic", "cinematic", "fog"],
    },
    {
        "id": "cinematic_doc",
        "name": "Cinematic Documentary",
        "description": "Clean, authoritative, professional — National Geographic vibes",
        "folder": "02_cinematic_doc",
        "playlist_title": "Cinematic Facts & Discoveries",
        "playlist_description": "Mind-blowing facts presented in documentary style",
        "color_grade": {
            "contrast": 1.30,
            "saturation": 1.10,
            "sharpness": 1.3,
            "brightness": 0.95,
            "tint": "none",
            "tint_strength": 0
        },
        "letterbox": True,
        "vignette_strength": 90,
        "caption_color": (255, 255, 255),
        "caption_bg": (0, 0, 0, 160),
        "preferred_genres": [
            "space_mystery", "animal_facts", "ocean_deep",
            "dark_history", "tech_future", "philippines_pride"
        ],
        "visual_keywords": ["cinematic", "professional", "documentary", "clean"],
    },
    {
        "id": "lofi_aesthetic",
        "name": "Lofi Aesthetic",
        "description": "Warm, cozy, nostalgic — vintage film look",
        "folder": "03_lofi_aesthetic",
        "playlist_title": "Chill Facts & Lofi Stories",
        "playlist_description": "Relaxing, feel-good videos with a warm vintage look",
        "color_grade": {
            "contrast": 1.10,
            "saturation": 0.85,
            "sharpness": 0.9,
            "brightness": 1.08,
            "tint": "warm",
            "tint_strength": 0.22
        },
        "letterbox": False,
        "vignette_strength": 70,
        "caption_color": (255, 220, 150),
        "caption_bg": (20, 10, 0, 150),
        "preferred_genres": [
            "life_hacks", "food_culture", "philippines_pride",
            "motivational_story", "hidden_places", "funny_history"
        ],
        "visual_keywords": ["cozy", "warm", "vintage", "aesthetic", "soft"],
    },
    {
        "id": "neon_cyberpunk",
        "name": "Neon Cyberpunk",
        "description": "Electric, vibrant, futuristic — high energy",
        "folder": "04_neon_cyberpunk",
        "playlist_title": "Neon Tech & Future Shock",
        "playlist_description": "AI, future tech, and mind-blowing science with a cyberpunk edge",
        "color_grade": {
            "contrast": 1.50,
            "saturation": 1.60,
            "sharpness": 1.4,
            "brightness": 0.90,
            "tint": "cold",
            "tint_strength": 0.12
        },
        "letterbox": True,
        "vignette_strength": 130,
        "caption_color": (0, 255, 200),
        "caption_bg": (0, 10, 30, 180),
        "preferred_genres": [
            "ai_mind_blow", "tech_future", "space_mystery",
            "cartoon_battle", "psychology_trick", "money_secrets"
        ],
        "visual_keywords": ["neon", "futuristic", "technology", "electric", "urban night"],
    },
    {
        "id": "nature_epic",
        "name": "Nature Epic",
        "description": "Breathtaking nature, wildlife, oceans — Planet Earth quality",
        "folder": "05_nature_epic",
        "playlist_title": "Epic Nature & Wildlife",
        "playlist_description": "The most stunning and shocking nature content you'll see today",
        "color_grade": {
            "contrast": 1.25,
            "saturation": 1.35,
            "sharpness": 1.25,
            "brightness": 1.05,
            "tint": "none",
            "tint_strength": 0
        },
        "letterbox": True,
        "vignette_strength": 80,
        "caption_color": (255, 255, 255),
        "caption_bg": (0, 50, 20, 160),
        "preferred_genres": [
            "animal_facts", "ocean_deep", "hidden_places",
            "philippines_pride", "space_mystery", "satisfying_compilation"
        ],
        "visual_keywords": ["nature", "wildlife", "aerial drone", "ocean", "landscape"],
    },
    {
        "id": "true_crime_mystery",
        "name": "True Crime & Mystery",
        "description": "Grainy, suspenseful, investigative — unsolved mysteries vibe",
        "folder": "06_true_crime_mystery",
        "playlist_title": "Unsolved Mysteries & Dark Truths",
        "playlist_description": "The stories they tried to hide — told with evidence",
        "color_grade": {
            "contrast": 1.40,
            "saturation": 0.65,
            "sharpness": 1.1,
            "brightness": 0.80,
            "tint": "cold",
            "tint_strength": 0.10
        },
        "letterbox": True,
        "vignette_strength": 150,
        "caption_color": (220, 220, 220),
        "caption_bg": (5, 5, 5, 190),
        "preferred_genres": [
            "dark_history", "scary_facts", "psychology_trick",
            "viral_trend_react", "money_secrets", "funny_history"
        ],
        "visual_keywords": ["noir", "mystery", "dark", "investigation", "dramatic"],
    },
    {
        "id": "epic_adventure",
        "name": "Epic Adventure",
        "description": "Wide shots, dramatic, awe-inspiring — movie trailer energy",
        "folder": "07_epic_adventure",
        "playlist_title": "Epic Adventures & Legends",
        "playlist_description": "The most epic stories ever told — mythologies, battles, discoveries",
        "color_grade": {
            "contrast": 1.38,
            "saturation": 1.20,
            "sharpness": 1.3,
            "brightness": 0.92,
            "tint": "warm",
            "tint_strength": 0.12
        },
        "letterbox": True,
        "vignette_strength": 100,
        "caption_color": (255, 220, 50),
        "caption_bg": (20, 10, 0, 170),
        "preferred_genres": [
            "greek_gods", "bible_stories", "motivational_story",
            "philippines_pride", "cartoon_battle", "hidden_places"
        ],
        "visual_keywords": ["epic", "cinematic", "wide shot", "dramatic", "adventure"],
    },
    {
        "id": "hustle_motivation",
        "name": "Hustle & Motivation",
        "description": "Bold, energetic, aspirational — self-improvement content",
        "folder": "08_hustle_motivation",
        "playlist_title": "Mindset & Money Moves",
        "playlist_description": "Financial secrets, psychology tricks, and life hacks that actually work",
        "color_grade": {
            "contrast": 1.35,
            "saturation": 1.25,
            "sharpness": 1.3,
            "brightness": 1.0,
            "tint": "warm",
            "tint_strength": 0.08
        },
        "letterbox": False,
        "vignette_strength": 75,
        "caption_color": (255, 200, 0),
        "caption_bg": (10, 10, 10, 165),
        "preferred_genres": [
            "money_secrets", "life_hacks", "psychology_trick",
            "motivational_story", "ai_mind_blow", "tech_future"
        ],
        "visual_keywords": ["success", "business", "luxury", "motivation", "achievement"],
    },
    {
        "id": "asmr_satisfying",
        "name": "Satisfying & ASMR Macro",
        "description": "Ultra-crisp macro textures, hypnotic kinetics, satisfying physics & clean studio lighting",
        "folder": "09_asmr_satisfying",
        "playlist_title": "Hypnotic ASMR & Oddly Satisfying",
        "playlist_description": "Relaxing and hypnotic satisfying visual moments filmed in stunning macro detail",
        "color_grade": {
            "contrast": 1.20,
            "saturation": 1.20,
            "sharpness": 1.45,
            "brightness": 1.05,
            "tint": "none",
            "tint_strength": 0
        },
        "letterbox": False,
        "vignette_strength": 50,
        "caption_color": (240, 250, 255),
        "caption_bg": (15, 20, 30, 150),
        "preferred_genres": [
            "satisfying_compilation", "life_hacks", "science_tricks", "food_culture"
        ],
        "visual_keywords": ["macro", "satisfying", "asmr", "textures", "slow motion", "clean studio"],
    },
    {
        "id": "vintage_retro",
        "name": "80s Retro VHS / Synthwave",
        "description": "Nostalgic analog VHS tape feel, warm sunset glow, vibrant neon accents",
        "folder": "10_vintage_retro",
        "playlist_title": "80s Retro & Nostalgia Waves",
        "playlist_description": "Nostalgic mysteries, throwback history, and synthwave aesthetics",
        "color_grade": {
            "contrast": 1.28,
            "saturation": 1.35,
            "sharpness": 0.95,
            "brightness": 0.98,
            "tint": "warm",
            "tint_strength": 0.20
        },
        "letterbox": True,
        "vignette_strength": 110,
        "caption_color": (255, 120, 220),
        "caption_bg": (25, 5, 35, 180),
        "preferred_genres": [
            "dark_history", "funny_history", "tech_future", "space_mystery"
        ],
        "visual_keywords": ["retro", "vintage 80s", "synthwave", "analog film", "neon sunset"],
    },
    {
        "id": "minimalist_modern",
        "name": "Minimalist Clean Studio",
        "description": "High-key studio lighting, sleek typography, crisp Apple-like clean design",
        "folder": "11_minimalist_modern",
        "playlist_title": "Clean Perspectives & Modern Mindset",
        "playlist_description": "Sleek, minimalist facts and high-signal concepts",
        "color_grade": {
            "contrast": 1.15,
            "saturation": 0.95,
            "sharpness": 1.35,
            "brightness": 1.10,
            "tint": "none",
            "tint_strength": 0
        },
        "letterbox": False,
        "vignette_strength": 40,
        "caption_color": (255, 255, 255),
        "caption_bg": (0, 0, 0, 140),
        "preferred_genres": [
            "psychology_trick", "life_hacks", "tech_future", "money_secrets"
        ],
        "visual_keywords": ["minimalist", "studio lighting", "sleek", "modern", "white background"],
    },
    {
        "id": "deep_space_cosmos",
        "name": "Cosmic Sci-Fi & Universe",
        "description": "Nebula colors, starry deep space awe, universe discoveries & cosmic mysteries",
        "folder": "12_deep_space_cosmos",
        "playlist_title": "Cosmic Wonders & Deep Space Mysteries",
        "playlist_description": "Journey across black holes, alien planets, and cosmic phenomena",
        "color_grade": {
            "contrast": 1.55,
            "saturation": 1.45,
            "sharpness": 1.30,
            "brightness": 0.85,
            "tint": "cold",
            "tint_strength": 0.15
        },
        "letterbox": True,
        "vignette_strength": 140,
        "caption_color": (160, 230, 255),
        "caption_bg": (5, 5, 20, 190),
        "preferred_genres": [
            "space_mystery", "scary_facts", "tech_future", "science_tricks"
        ],
        "visual_keywords": ["space", "nebula", "galaxy", "stars", "universe", "telescope"],
    },
    {
        "id": "dark_academia_history",
        "name": "Dark Academia & Classical History",
        "description": "Antique parchment, moody library, dramatic candlelight & classical statues",
        "folder": "13_dark_academia_history",
        "playlist_title": "Hidden History & Ancient Secrets",
        "playlist_description": "Ancient philosophy, classical lore, and forgotten historical scrolls",
        "color_grade": {
            "contrast": 1.38,
            "saturation": 0.80,
            "sharpness": 1.20,
            "brightness": 0.90,
            "tint": "warm",
            "tint_strength": 0.18
        },
        "letterbox": True,
        "vignette_strength": 130,
        "caption_color": (250, 230, 180),
        "caption_bg": (20, 15, 10, 180),
        "preferred_genres": [
            "greek_gods", "dark_history", "bible_stories", "philippines_pride"
        ],
        "visual_keywords": ["antique", "library", "classical sculpture", "manuscript", "dramatic lighting"],
    },
    {
        "id": "anime_vibrant",
        "name": "Vibrant Anime & Dynamic Action",
        "description": "Pop colors, high saturation, dynamic motion, energetic comic energy",
        "folder": "14_anime_vibrant",
        "playlist_title": "Dynamic Anime Energy & High Stakes",
        "playlist_description": "High-octane stories and comparisons presented with maximum visual energy",
        "color_grade": {
            "contrast": 1.45,
            "saturation": 1.65,
            "sharpness": 1.40,
            "brightness": 1.05,
            "tint": "none",
            "tint_strength": 0
        },
        "letterbox": False,
        "vignette_strength": 60,
        "caption_color": (255, 240, 0),
        "caption_bg": (20, 0, 40, 175),
        "preferred_genres": [
            "cartoon_battle", "viral_trend_react", "ai_mind_blow", "satisfying_compilation"
        ],
        "visual_keywords": ["vibrant", "dynamic action", "fast motion", "colorful", "anime aesthetic"],
    },
]


# ── STATE MANAGEMENT ──────────────────────────────────────────────────────────

def load_state():
    """Load the current art style state from disk."""
    os.makedirs("output", exist_ok=True)
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    # Default: start at style 0, video count 0
    return {
        "current_style_index": 0,
        "videos_in_current_style": 0,
        "total_videos_created": 0,
        "style_start_date": datetime.datetime.now().isoformat(),
        "history": []
    }


def save_state(state):
    """Save the current art style state to disk."""
    os.makedirs("output", exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def get_current_style():
    """
    Get the current art style dict.
    Call this before generating a video.
    """
    state = load_state()
    idx = state["current_style_index"] % len(ART_STYLES)
    return ART_STYLES[idx]


def get_current_output_folder():
    """Get the output video folder for the current style."""
    style = get_current_style()
    folder = os.path.join("output", "videos", style["folder"])
    os.makedirs(folder, exist_ok=True)
    return folder


def advance_video_count(num_videos=1):
    """
    Called after videos are successfully created.
    Advances the counter and switches style after VIDEOS_PER_STYLE.

    Returns: (style_changed, new_style) tuple
    """
    state = load_state()
    old_style_idx = state["current_style_index"] % len(ART_STYLES)

    state["videos_in_current_style"] += num_videos
    state["total_videos_created"] += num_videos

    style_changed = False
    if state["videos_in_current_style"] >= VIDEOS_PER_STYLE:
        # Log the completed style
        completed = {
            "style_id": ART_STYLES[old_style_idx]["id"],
            "style_name": ART_STYLES[old_style_idx]["name"],
            "videos_made": state["videos_in_current_style"],
            "completed_at": datetime.datetime.now().isoformat()
        }
        state["history"].append(completed)

        # Advance to next style
        state["current_style_index"] += 1
        state["videos_in_current_style"] = 0
        state["style_start_date"] = datetime.datetime.now().isoformat()
        style_changed = True

        new_idx = state["current_style_index"] % len(ART_STYLES)
        new_style = ART_STYLES[new_idx]
        print(f"\n[STYLE] Completed 60 videos in '{ART_STYLES[old_style_idx]['name']}'")
        print(f"[STYLE] Switching to: '{new_style['name']}'")
    else:
        new_style = ART_STYLES[old_style_idx]

    save_state(state)
    return style_changed, new_style


def get_style_status():
    """Print a human-readable status of the art style system."""
    state = load_state()
    style = get_current_style()
    remaining = VIDEOS_PER_STYLE - state["videos_in_current_style"]

    print("\n" + "="*55)
    print("  ART STYLE STATUS")
    print("="*55)
    print(f"  Current style:    {style['name']}")
    print(f"  Style folder:     output/videos/{style['folder']}/")
    print(f"  Videos made:      {state['videos_in_current_style']} / {VIDEOS_PER_STYLE}")
    print(f"  Videos remaining: {remaining} until next style")
    print(f"  Total ever made:  {state['total_videos_created']}")
    print(f"  Style started:    {state['style_start_date'][:10]}")

    if state.get("history"):
        print(f"\n  Completed styles:")
        for h in state["history"][-3:]:
            print(f"    - {h['style_name']}: {h['videos_made']} videos")
    print("="*55 + "\n")


def get_style_genre_overrides(style):
    """
    Given an art style, return a list of preferred genres for this style.
    The idea engine will bias toward these genres.
    """
    return style.get("preferred_genres", [])


def inject_style_into_query(base_query, style):
    """
    Append style-specific keywords to a Pexels search query.
    Makes the stock footage match the visual aesthetic.
    """
    keywords = style.get("visual_keywords", [])
    if keywords:
        # Pick 1-2 keywords to add
        import random
        extras = random.sample(keywords, min(2, len(keywords)))
        return f"{base_query} {' '.join(extras)}"
    return base_query


# ── TEST ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    get_style_status()

    style = get_current_style()
    print(f"Current style: {style['name']}")
    print(f"Color grade: {style['color_grade']}")
    print(f"Caption color: {style['caption_color']}")
    print(f"Output folder: {get_current_output_folder()}")
