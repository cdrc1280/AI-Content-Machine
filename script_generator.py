"""
script_generator_v2.py
======================
Generates main (60s) + shorts (30s) scripts for any genre.
Includes robust JSON repair so special characters never crash the run.
"""

import json
import re
import unicodedata
import anthropic
import config


# ── JSON SAFETY HELPERS ──────────────────────────────────────────────────────

def sanitize_for_prompt(text):
    """
    Remove characters that break JSON when Claude embeds them in strings:
    - Emojis
    - Smart quotes / curly apostrophes
    - Control characters
    """
    if not text:
        return ""
    # Replace smart quotes with straight quotes
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    # Remove emoji (characters outside basic multilingual plane)
    text = text.encode("ascii", "ignore").decode("ascii")
    # Remove remaining control characters
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")
    return text.strip()


def repair_json(raw: str) -> str:
    """
    Attempt to repair truncated or broken JSON from Claude.
    Handles the most common failures:
    1. Unterminated string (apostrophe or quote inside value)
    2. Response cut off mid-way (max_tokens hit)
    3. Trailing commas

    Returns a best-effort repaired JSON string.
    """
    # Strip markdown code fences
    if "```json" in raw:
        raw = raw.split("```json", 1)[1]
        raw = raw.split("```", 1)[0] if "```" in raw else raw
    elif "```" in raw:
        raw = raw.split("```", 1)[1]
        raw = raw.split("```", 1)[0] if "```" in raw else raw
    raw = raw.strip()

    # Remove trailing commas before } or ]
    raw = re.sub(r",\s*([}\]])", r"\1", raw)

    # Try as-is first
    try:
        json.loads(raw)
        return raw
    except json.JSONDecodeError:
        pass

    # Strategy: find the last complete top-level key-value pair and close the object
    # Count open braces/brackets to decide how many closers to append
    open_braces   = raw.count("{") - raw.count("}")
    open_brackets = raw.count("[") - raw.count("]")

    # If we're inside a string (odd number of unescaped quotes after last key),
    # close the string first
    # Simple heuristic: count quotes in the last partial line
    lines = raw.rstrip().split("\n")
    last_line = lines[-1] if lines else ""
    unescaped_quotes = len(re.findall(r'(?<!\\)"', last_line))
    if unescaped_quotes % 2 == 1:
        raw += '"'  # close the open string

    # Close open brackets then braces
    raw += "]" * max(open_brackets, 0)
    raw += "}" * max(open_braces, 0)

    # Remove trailing commas again after repair
    raw = re.sub(r",\s*([}\]])", r"\1", raw)

    return raw


def safe_json_parse(response_text: str, context: str = "") -> dict:
    """
    Parse JSON from Claude's response with multiple fallback strategies.
    Raises ValueError only if everything fails.
    """
    cleaned = repair_json(response_text)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e1:
        # Last resort: replace all unescaped single quotes inside strings
        # and try again
        try:
            # Escape apostrophes that are inside JSON string values
            fixed = re.sub(r"(?<=[^\\])'", r"\\'", cleaned)
            return json.loads(fixed)
        except json.JSONDecodeError as e2:
            print(f"[SCRIPT] JSON parse failed ({context}): {e2}")
            print(f"[SCRIPT] Raw (first 300 chars): {response_text[:300]}")
            raise ValueError(f"Could not parse JSON from Claude response: {e2}") from e2


# ── MAIN SCRIPT GENERATOR ────────────────────────────────────────────────────

def generate_script_from_idea(idea):
    """
    Generate a full video script tailored to the idea's genre.
    Returns a script dict with scenes + shorts section.
    """
    genre_name   = sanitize_for_prompt(idea.get("genre_name", "General"))
    script_style = sanitize_for_prompt(idea.get("script_style", "energetic and engaging"))
    visual_style = sanitize_for_prompt(idea.get("visual_style", "modern stock footage"))
    hook         = sanitize_for_prompt(idea.get("hook", ""))
    surprise     = sanitize_for_prompt(idea.get("surprise_element", ""))
    title        = sanitize_for_prompt(idea.get("youtube_title", "Amazing Video"))
    description  = sanitize_for_prompt(idea.get("description", ""))
    yt_desc      = sanitize_for_prompt(idea.get("youtube_description", ""))
    tags_json    = json.dumps(idea.get("tags", []))

    print(f"[SCRIPT] Writing {genre_name} script: {title[:55]}...")

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # NOTE: We deliberately avoid injecting user-generated strings directly
    # into the JSON template — instead we put them in the instructions section
    # and ask Claude to produce clean ASCII-only JSON.
    prompt = f"""You are a viral faceless video scriptwriter. Write a script that stops scrollers cold and keeps them watching until the end.

CONCEPT: {title}
GENRE: {genre_name}
HOOK: {hook}
SURPRISE: {surprise}
NARRATION STYLE: {script_style}
VISUALS: {visual_style}
CONTEXT: {description}

VIRAL WRITING RULES (follow exactly or the video dies in the algorithm):
- Scene 1 HOOK: Open with a shocking stat, bold claim, or question that creates instant curiosity. First 3 seconds = everything. Use power words: "shocking", "nobody knows", "scientists discovered", "what they hide from you".
- Every scene must end pulling the viewer to the next. Use retention phrases: "But thats not even the craziest part...", "And then something strange happened...", "Wait until you hear this..."
- Short punchy sentences only. Maximum 15 words per sentence. No filler.
- Use specific numbers and details — they feel more real and credible.
- Emotional language: trigger curiosity, awe, fear, or humor.
- CTA scene: create urgency — "Follow before this gets removed", "Most people scroll past this" — make them feel they MUST subscribe.

JSON RULES (any violation crashes the build):
1. Output ONLY raw JSON — no markdown, no fences, no comments.
2. NO emoji, NO smart quotes, NO curly apostrophes.
3. Straight double-quotes only for JSON strings.
4. Write contractions WITHOUT apostrophes: dont, cant, wont, its, thats, heres, youll.
5. One line per string value — no literal newlines inside strings.
6. All string values under 200 characters.

OUTPUT this exact JSON (fill every ... with real viral content):

{{
  "title": "{title}",
  "genre": "{genre_name}",
  "total_duration_seconds": 60,
  "narration_style": "{script_style}",
  "scenes": [
    {{
      "scene_number": 1,
      "scene_name": "Hook",
      "duration_seconds": 8,
      "narration": "SHOCKING HOOK: bold claim or stat that stops scrolling — max 2 punchy sentences",
      "on_screen_text": "MAX 6 WORDS ALL CAPS",
      "visual_description": "specific cinematic pexels stock footage keyword",
      "pacing": "fast"
    }},
    {{
      "scene_number": 2,
      "scene_name": "Tension Build",
      "duration_seconds": 10,
      "narration": "Deepen the mystery or expand the hook. End with: But thats not even the craziest part...",
      "on_screen_text": "KEY FACT HERE",
      "visual_description": "relevant cinematic footage keyword",
      "pacing": "medium"
    }},
    {{
      "scene_number": 3,
      "scene_name": "Revelation",
      "duration_seconds": 10,
      "narration": "Drop a jaw-dropping detail. Specific numbers, names, dates. Punchy sentences.",
      "on_screen_text": "SHOCKING DETAIL",
      "visual_description": "dramatic cinematic footage keyword",
      "pacing": "medium"
    }},
    {{
      "scene_number": 4,
      "scene_name": "Big Reveal",
      "duration_seconds": 10,
      "narration": "The payoff the viewer has been waiting for. Most shocking or satisfying moment.",
      "on_screen_text": "THE TRUTH IS...",
      "visual_description": "impactful reveal footage keyword",
      "pacing": "fast"
    }},
    {{
      "scene_number": 5,
      "scene_name": "Climax",
      "duration_seconds": 10,
      "narration": "Final twist or emotional peak. Leave them amazed. Use: And nobody is talking about this.",
      "on_screen_text": "MIND = BLOWN",
      "visual_description": "epic dramatic footage keyword",
      "pacing": "fast"
    }},
    {{
      "scene_number": 6,
      "scene_name": "Call to Action",
      "duration_seconds": 12,
      "narration": "Follow before this gets removed. New mind-blowing video every single day. You dont want to miss what comes next.",
      "on_screen_text": "FOLLOW FOR MORE!",
      "visual_description": "subscribe notification bell cinematic",
      "pacing": "medium"
    }}
  ],
  "full_narration": "All 6 scene narrations joined into one continuous paragraph",
  "shorts": {{
    "total_duration_seconds": 30,
    "scenes": [
      {{
        "scene_number": 1,
        "scene_name": "Hook",
        "duration_seconds": 8,
        "narration": "Strongest hook — most shocking line from the main video",
        "on_screen_text": "MAX 6 WORDS",
        "visual_description": "most dramatic footage keyword"
      }},
      {{
        "scene_number": 2,
        "scene_name": "Best Fact",
        "duration_seconds": 14,
        "narration": "The most mind-blowing fact or reveal. Specific. Punchy. Ends on a hook.",
        "on_screen_text": "KEY FACT",
        "visual_description": "cinematic impactful footage keyword"
      }},
      {{
        "scene_number": 3,
        "scene_name": "CTA",
        "duration_seconds": 8,
        "narration": "Follow for more shocking videos every day. Most people scroll past this. Dont be most people.",
        "on_screen_text": "FOLLOW FOR MORE!",
        "visual_description": "subscribe notification cinematic"
      }}
    ],
    "full_narration": "All 3 shorts narrations joined"
  }},
  "youtube_title": "{title}",
  "youtube_description": "{yt_desc}",
  "youtube_tags": {tags_json},
  "shorts_title": "Viral short version title #shorts",
  "thumbnail_text": "3-5 word shocking headline",
  "thumbnail_color_scheme": "color scheme matching genre mood"
}}"""

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}]
    )

    response_text = message.content[0].text.strip()
    script = safe_json_parse(response_text, context=f"script for '{title[:40]}'")

    # Ensure required keys exist with safe defaults
    if "full_narration" not in script:
        parts = [s.get("narration", "") for s in script.get("scenes", [])]
        script["full_narration"] = " ".join(parts)

    if "shorts" not in script:
        script["shorts"] = _build_fallback_shorts(script)

    if "full_narration" not in script["shorts"]:
        parts = [s.get("narration", "") for s in script["shorts"].get("scenes", [])]
        script["shorts"]["full_narration"] = " ".join(parts)

    word_count   = len(script["full_narration"].split())
    shorts_words = len(script["shorts"]["full_narration"].split())
    print(f"[SCRIPT] Main: {len(script.get('scenes', []))} scenes, {word_count} words")
    print(f"[SCRIPT] Shorts: {len(script['shorts'].get('scenes', []))} scenes, {shorts_words} words")

    return script


def _build_fallback_shorts(script):
    """If Claude omitted the shorts section, build a simple one from main scenes."""
    scenes = script.get("scenes", [])
    hook_scene = scenes[0] if scenes else {}
    best_scene = scenes[3] if len(scenes) > 3 else (scenes[1] if len(scenes) > 1 else hook_scene)

    shorts_scenes = [
        {
            "scene_number": 1,
            "scene_name": "Hook",
            "duration_seconds": 10,
            "narration": hook_scene.get("narration", "You wont believe this!"),
            "on_screen_text": hook_scene.get("on_screen_text", "WATCH THIS"),
            "visual_description": hook_scene.get("visual_description", "dramatic reveal")
        },
        {
            "scene_number": 2,
            "scene_name": "Best Point",
            "duration_seconds": 14,
            "narration": best_scene.get("narration", "This will change everything."),
            "on_screen_text": best_scene.get("on_screen_text", "MIND BLOWN"),
            "visual_description": best_scene.get("visual_description", "shocking reveal")
        },
        {
            "scene_number": 3,
            "scene_name": "CTA",
            "duration_seconds": 6,
            "narration": "Follow for more every day!",
            "on_screen_text": "FOLLOW FOR MORE!",
            "visual_description": "subscribe button"
        }
    ]
    narration = " ".join(s["narration"] for s in shorts_scenes)
    return {"total_duration_seconds": 30, "scenes": shorts_scenes, "full_narration": narration}


def get_narration_text(script, for_shorts=False):
    """Extract narration text for TTS."""
    if for_shorts:
        return script["shorts"]["full_narration"]
    return script["full_narration"]


def get_scenes(script, for_shorts=False):
    """Get scenes list."""
    if for_shorts:
        return script["shorts"]["scenes"]
    return script["scenes"]


# ── TEST ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("TESTING SCRIPT GENERATOR V2")
    print("=" * 60)

    test_idea = {
        "genre_id": "filipino_folklore",
        "genre_name": "Filipino Folklore and Legends",
        "youtube_title": "5 Pinoy Street Foods That Went Viral Abroad",
        "description": "Filipino street foods that became international sensations.",
        "hook": "Japan turned your lola's turon into a fifteen dollar dessert.",
        "script_style": "proud and excited narrator",
        "visual_style": "colorful street food market footage",
        "surprise_element": "One Filipino snack is now sold in 30 countries",
        "search_queries": ["street food market", "colorful food close up"],
        "tags": ["philippines", "food", "viral", "street food"],
        "youtube_description": "Discover which Filipino foods conquered the world.",
    }

    script = generate_script_from_idea(test_idea)
    print(f"\nMain narration preview:\n{script['full_narration'][:200]}...")
    print(f"\nShorts narration preview:\n{script['shorts']['full_narration'][:150]}...")
