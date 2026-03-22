"""
script_generator.py
===================
Generates a complete video script using Claude AI.
This is the "brain" of the content system.

The script includes:
- Hook (attention-grabbing opening line)
- 5 main points with narration
- Call-to-action at the end
- On-screen text for each scene
"""

import anthropic
import json
import config


def generate_video_script(topic_data):
    """
    Generate a full video script for a 60-second faceless YouTube video.
    
    Args:
        topic_data: Dictionary from trend_finder.py with topic, title, etc.
    
    Returns:
        Dictionary with the full script broken into scenes
    """
    print(f"[SCRIPT] Writing script for: {topic_data['topic']}...")
    
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    
    prompt = f"""You are a professional YouTube scriptwriter specializing in viral faceless videos.

Write a complete 60-second video script for this topic:
- Topic: {topic_data['topic']}
- Title: {topic_data['video_title']}
- Hook question: {topic_data['hook_question']}

REQUIREMENTS:
1. The video has NO person on camera (faceless - just stock footage + voiceover)
2. Total narration should be 120-150 words (fits 60 seconds when spoken)
3. Write in a conversational, energetic tone that keeps viewers watching
4. Structure it as exactly 6 scenes
5. Each scene has: narration text + on-screen text (short text shown on screen) + emotion

RESPOND ONLY IN THIS JSON FORMAT (no extra text, no markdown):
{{
  "title": "{topic_data['video_title']}",
  "total_duration_seconds": 60,
  "scenes": [
    {{
      "scene_number": 1,
      "scene_name": "Hook",
      "duration_seconds": 8,
      "narration": "The spoken words for this scene (1-2 sentences)",
      "on_screen_text": "SHORT TEXT shown on screen (max 6 words)",
      "visual_description": "What stock footage to show (e.g. 'person using smartphone')",
      "emotion": "curious"
    }},
    {{
      "scene_number": 2,
      "scene_name": "Point 1",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "emotion": "excited"
    }},
    {{
      "scene_number": 3,
      "scene_name": "Point 2",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "emotion": "surprised"
    }},
    {{
      "scene_number": 4,
      "scene_name": "Point 3",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "emotion": "excited"
    }},
    {{
      "scene_number": 5,
      "scene_name": "Point 4",
      "duration_seconds": 10,
      "narration": "...",
      "on_screen_text": "...",
      "visual_description": "...",
      "emotion": "informative"
    }},
    {{
      "scene_number": 6,
      "scene_name": "Call to Action",
      "duration_seconds": 12,
      "narration": "Found this useful? Hit that like button and subscribe for more tips like this every day!",
      "on_screen_text": "LIKE + SUBSCRIBE!",
      "visual_description": "subscribe button animation or like button",
      "emotion": "upbeat"
    }}
  ],
  "full_narration": "Complete narration text joined together",
  "youtube_title": "{topic_data['video_title']}",
  "youtube_description": "{topic_data['description']}\\n\\n#shorts #viral #trending",
  "youtube_tags": {json.dumps(topic_data.get('tags', []))}
}}"""

    message = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    response_text = message.content[0].text.strip()
    
    # Clean up if Claude wrapped it in markdown
    if "```json" in response_text:
        response_text = response_text.split("```json")[1].split("```")[0].strip()
    elif "```" in response_text:
        response_text = response_text.split("```")[1].split("```")[0].strip()
    
    script = json.loads(response_text)
    
    print(f"[SCRIPT] Script written! {len(script['scenes'])} scenes, "
          f"{len(script['full_narration'].split())} words")
    
    return script


def get_full_narration_text(script):
    """
    Extract just the full narration text from a script.
    This is what gets converted to speech (TTS).
    
    Args:
        script: Script dictionary from generate_video_script()
    
    Returns:
        String with complete narration
    """
    # Join all scene narrations
    narration_parts = [scene['narration'] for scene in script['scenes']]
    return " ".join(narration_parts)


# ---- TEST ----
if __name__ == "__main__":
    print("=" * 50)
    print("TESTING SCRIPT GENERATOR")
    print("=" * 50)
    
    # Fake topic data for testing
    test_topic = {
        "topic": "5 free AI tools",
        "video_title": "5 Free AI Tools That Will Blow Your Mind in 2025",
        "description": "Discover 5 amazing free AI tools you probably don't know about.",
        "tags": ["AI", "tools", "free", "technology", "2025"],
        "search_query": "artificial intelligence technology",
        "hook_question": "Did you know there are 5 free AI tools changing everything?"
    }
    
    script = generate_video_script(test_topic)
    print("\nScript Preview:")
    print(f"Title: {script['title']}")
    print(f"Scenes: {len(script['scenes'])}")
    print(f"\nFull narration:\n{script['full_narration']}")
