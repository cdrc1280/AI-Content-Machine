"""
script_generator_v2.py
======================
Upgraded script generator that handles ANY genre.
Adapts tone, pacing, and structure based on the video idea.

- Funny cartoon → comedic punchy lines
- Epic mythology → dramatic narration
- Life hack → practical step-by-step
- Scary facts → building dread
- etc.

Also generates SHORTS script (15-30 second condensed version).
"""

import json
import anthropic
import config


def generate_script_from_idea(idea):
    """
    Generate a full video script tailored to the idea's genre.
    
    Args:
        idea: Idea dictionary from idea_engine.py
    
    Returns:
        Script dictionary with scenes, narration, shorts version
    """
    genre_name = idea.get("genre_name", "General")
    script_style = idea.get("script_style", "energetic and engaging")
    visual_style = idea.get("visual_style", "modern stock footage")
    hook = idea.get("hook", "")
    surprise = idea.get("surprise_element", "")

    print(f"[SCRIPT] Writing {genre_name} script: {idea['youtube_title'][:50]}...")

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    prompt = f"""You are a world-class YouTube scriptwriter specializing in viral faceless videos.

VIDEO CONCEPT:
- Title: {idea['youtube_title']}
- Genre: {genre_name}
- Concept: {idea['description']}
- Narration style: {script_style}
- Opening hook: "{hook}"
- Surprise element: {surprise}
- Visual style: {visual_style}

REQUIREMENTS:
- 60-second landscape video (main video) — 130-150 words narration
- Faceless: stock footage only, NO person on camera
- Style MUST match the genre (funny = comedy timing, epic = dramatic pauses, etc.)
- 6 scenes with clear visual descriptions for stock footage search
- Each scene has on-screen text (subtitle/caption style, max 6 words)

ALSO include a SHORTS version:
- 30-second condensed version of the same video
- 3 scenes only: Hook + Best Point + Call to Action
- 60-70 words narration
- Perfect for YouTube Shorts / TikTok / Reels

RESPOND ONLY IN THIS JSON (no markdown):
{{
  "title": "{idea['youtube_title']}",
  "genre": "{genre_name}",
  "total_duration_seconds": 60,
  "narration_style": "{script_style}",

  "scenes": [
    {{
      "scene_number": 1,
      "scene_name": "Hook",
      "duration_seconds": 8,
      "narration": "Spoken words — match the genre tone perfectly",
      "on_screen_text": "MAX 6 WORDS",
      "visual_description": "Specific stock footage search query (be descriptive)",
      "pacing": "fast"
    }},
    {{
      "scene_number": 2,
      "scene_name": "Setup / Point 1",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "pacing": "medium"
    }},
    {{
      "scene_number": 3,
      "scene_name": "Point 2",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "pacing": "medium"
    }},
    {{
      "scene_number": 4,
      "scene_name": "Point 3 / Big Reveal",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "pacing": "fast"
    }},
    {{
      "scene_number": 5,
      "scene_name": "Point 4 / Climax",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "pacing": "fast"
    }},
    {{
      "scene_number": 6,
      "scene_name": "Call to Action",
      "duration_seconds": 12,
      "narration": "If you enjoyed this, smash that like button and subscribe — we drop new videos every day!",
      "on_screen_text": "LIKE & SUBSCRIBE!",
      "visual_description": "subscribe button animation notification bell",
      "pacing": "medium"
    }}
  ],

  "full_narration": "Complete narration text joined together for TTS",

  "shorts": {{
    "total_duration_seconds": 30,
    "scenes": [
      {{
        "scene_number": 1,
        "scene_name": "Hook",
        "duration_seconds": 8,
        "narration": "Super punchy hook — same as main video hook",
        "on_screen_text": "MAX 6 WORDS",
        "visual_description": "same as main video scene 1"
      }},
      {{
        "scene_number": 2,
        "scene_name": "Best Point",
        "duration_seconds": 14,
        "narration": "The single most interesting/shocking point from the main video",
        "on_screen_text": "KEY FACT HERE",
        "visual_description": "most dramatic visual from main video"
      }},
      {{
        "scene_number": 3,
        "scene_name": "CTA",
        "duration_seconds": 8,
        "narration": "Follow for more! New video every day!",
        "on_screen_text": "FOLLOW FOR MORE!",
        "visual_description": "subscribe button notification"
      }}
    ],
    "full_narration": "Complete shorts narration joined"
  }},

  "youtube_title": "{idea['youtube_title']}",
  "youtube_description": "{idea.get('youtube_description', '')}",
  "youtube_tags": {json.dumps(idea.get('tags', []))},
  "shorts_title": "#{idea['youtube_title'].split()[0]} #shorts #viral",
  "thumbnail_text": "3-5 word thumbnail headline (shocking/curious)",
  "thumbnail_color_scheme": "e.g. 'red and black dramatic' or 'bright yellow energetic'"
}}"""

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2500,
        messages=[{"role": "user", "content": prompt}]
    )

    response_text = message.content[0].text.strip()
    if "```json" in response_text:
        response_text = response_text.split("```json")[1].split("```")[0].strip()
    elif "```" in response_text:
        response_text = response_text.split("```")[1].split("```")[0].strip()

    script = json.loads(response_text)

    word_count = len(script["full_narration"].split())
    shorts_words = len(script["shorts"]["full_narration"].split())
    print(f"[SCRIPT] ✅ Main: {len(script['scenes'])} scenes, {word_count} words")
    print(f"[SCRIPT] ✅ Shorts: {len(script['shorts']['scenes'])} scenes, {shorts_words} words")

    return script


def get_narration_text(script, for_shorts=False):
    """Extract just the narration text for TTS."""
    if for_shorts:
        return script["shorts"]["full_narration"]
    return script["full_narration"]


def get_scenes(script, for_shorts=False):
    """Get scenes list, either main or shorts."""
    if for_shorts:
        return script["shorts"]["scenes"]
    return script["scenes"]


# ---- TEST ----
if __name__ == "__main__":
    print("=" * 60)
    print("TESTING SCRIPT GENERATOR V2")
    print("=" * 60)

    test_idea = {
        "genre_id": "greek_gods",
        "genre_name": "Epic Mythology Story",
        "youtube_title": "The Day Zeus Got Humiliated By a Human",
        "description": "The hilarious true myth where a mortal outsmarted the king of the gods.",
        "hook": "Zeus, the most powerful god in history... lost to a fisherman.",
        "script_style": "dramatic narrator with comedic reveals",
        "visual_style": "cinematic epic, ancient ruins, dramatic lightning, golden light",
        "surprise_element": "The human's trick was so clever that even Athena laughed",
        "search_queries": ["ancient greek ruins", "lightning storm dramatic", "ancient warrior"],
        "tags": ["greek mythology", "zeus", "funny history", "ancient gods"],
        "youtube_description": "The shocking myth of how a mortal humiliated Zeus.",
    }

    script = generate_script_from_idea(test_idea)
    print(f"\nMain narration preview:")
    print(script["full_narration"][:200] + "...")
    print(f"\nShorts narration preview:")
    print(script["shorts"]["full_narration"][:150] + "...")
