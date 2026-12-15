"""
script_generator.py
===================
Script generation interface utilizing Google Flow / Gemini as primary engine.
Creates multi-scene scripts with anti-AI-slop retention writing,
Pexels visual keywords, and platform-tailored SEO social metadata.
"""

import json
import config
from google_flow_engine import generate_script_from_prompt, sanitize_text


def generate_script_from_idea(idea, duration_seconds=None, art_style=None):
    """
    Generate a full video script tailored to the idea's topic/genre using Google Flow / Gemini.
    """
    duration = duration_seconds or getattr(config, "VIDEO_DURATION_SECONDS", 60)
    title = idea.get("youtube_title") or idea.get("concept_title") or "Amazing Video"
    genre = idea.get("genre_name", "General")
    hook = idea.get("hook", "")
    description = idea.get("description", "")
    language = getattr(config, "SCRIPT_LANGUAGE", "en")

    prompt_builder = f"Topic: {title}. Sub-genre: {genre}. Initial Hook Idea: {hook}. Context: {description}"

    script = generate_script_from_prompt(
        prompt_text=prompt_builder,
        duration_seconds=duration,
        language=language,
        art_style=art_style
    )

    # Carry over genre & idea attributes if missing
    if "genre" not in script:
        script["genre"] = genre
    if "youtube_title" not in script:
        script["youtube_title"] = title

    return script


def generate_script_from_user_prompt(prompt_text, duration_seconds=60, art_style=None):
    """
    Direct entry point for custom user prompts entered from the Dashboard.
    """
    language = getattr(config, "SCRIPT_LANGUAGE", "en")
    return generate_script_from_prompt(
        prompt_text=prompt_text,
        duration_seconds=duration_seconds,
        language=language,
        art_style=art_style
    )


def generate_script_from_micro_concept(micro_concept, duration_seconds=60, art_style=None):
    """
    Synthesizes complete storyboard from pre-decomposed micro-concept with 0 extra API calls.
    """
    from google_flow_engine import build_script_from_micro_concept
    return build_script_from_micro_concept(
        micro_concept=micro_concept,
        duration_seconds=duration_seconds,
        art_style=art_style
    )


def get_narration_text(script, for_shorts=False):
    """Extract full narration text for TTS voiceover."""
    if for_shorts and "shorts" in script and "full_narration" in script["shorts"]:
        return script["shorts"]["full_narration"]
    return script.get("full_narration", "")


def get_scenes(script, for_shorts=False):
    """Get scenes list."""
    if for_shorts and "shorts" in script and "scenes" in script["shorts"]:
        return script["shorts"]["scenes"]
    return script.get("scenes", [])


if __name__ == "__main__":
    print("Testing script_generator.py...")
    test_idea = {
        "genre_name": "Deep Space Mysteries",
        "youtube_title": "3 Signs of Alien Structures Scientists Cannot Explain",
        "description": "Bizarre discoveries in deep space that baffle astronomers.",
        "hook": "NASA detected a megastructure blocking 22 percent of a star's light."
    }
    s = generate_script_from_idea(test_idea, duration_seconds=60)
    print("Generated Script Title:", s.get("title"))
    print("Narration length:", len(s.get("full_narration", "").split()), "words")
