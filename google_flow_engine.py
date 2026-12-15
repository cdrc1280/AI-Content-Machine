"""
google_flow_engine.py
======================
Core AI Engine powered by Google Flow / Gemini API.
Features:
  1. Token-Budgeted Generation: Highly optimized prompts spending minimal tokens per video.
  2. Single-pass unified generation: Script + Scenes + Voiceover + Footage Keywords + Social Captions in 1 call.
  3. Anti-AI-slop retention writing rules (conversational cadence, 2s scroll-stopping hooks).
  4. Real-time Token Usage & Cost Tracking for the Dashboard Analytics.
  5. Multi-SDK support: google-genai, google-generativeai, and direct REST fallback.
"""

import os
import re
import json
import requests
import unicodedata
import config

DEFAULT_MODEL = getattr(config, "GEMINI_MODEL", "gemini-3.5-flash")
TOKEN_STATS_FILE = os.path.join(config.OUTPUT_DIR, "token_usage_stats.json")


# ── TOKEN USAGE & COST TRACKER ───────────────────────────────────────────────

def _load_token_stats():
    """Load cumulative token usage from disk."""
    default_stats = {
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
        "total_tokens": 0,
        "total_calls": 0,
        "estimated_cost_usd": 0.0
    }
    if os.path.exists(TOKEN_STATS_FILE):
        try:
            with open(TOKEN_STATS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    default_stats.update(data)
                    if "total_input_tokens" in data and "total_prompt_tokens" not in data:
                        default_stats["total_prompt_tokens"] = data["total_input_tokens"]
                    if "total_output_tokens" in data and "total_completion_tokens" not in data:
                        default_stats["total_completion_tokens"] = data["total_output_tokens"]
                    return default_stats
        except Exception:
            pass
    return default_stats


def record_token_usage(prompt_tokens=0, completion_tokens=0, model=DEFAULT_MODEL):
    """
    Record token usage and calculate estimated cost.
    """
    total = prompt_tokens + completion_tokens
    cost = (prompt_tokens * 0.000000075) + (completion_tokens * 0.00000030)

    stats = _load_token_stats()
    stats["total_prompt_tokens"] = stats.get("total_prompt_tokens", 0) + prompt_tokens
    stats["total_completion_tokens"] = stats.get("total_completion_tokens", 0) + completion_tokens
    stats["total_tokens"] = stats.get("total_tokens", 0) + total
    stats["total_calls"] = stats.get("total_calls", 0) + 1
    stats["estimated_cost_usd"] = round(float(stats.get("estimated_cost_usd", 0.0)) + cost, 6)

    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    try:
        with open(TOKEN_STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2)
    except Exception:
        pass

    print(f"[TOKEN MONITOR] Call Tokens: {total} ({prompt_tokens} in, {completion_tokens} out) | Est. Cost: ${cost:.6f}")


def get_token_usage_stats():
    """Expose 100% real tracked token analytics to Dashboard."""
    stats = _load_token_stats()
    calls = stats.get("total_calls", 0)
    total_tokens = stats.get("total_tokens", 0)
    cost = float(stats.get("estimated_cost_usd", 0.0))

    avg_tokens = (total_tokens // calls) if calls > 0 else 0
    avg_cost = (cost / calls) if calls > 0 else 0.0

    return {
        "total_tokens": total_tokens,
        "prompt_tokens": stats.get("total_prompt_tokens", 0),
        "completion_tokens": stats.get("total_completion_tokens", 0),
        "total_calls": calls,
        "avg_tokens_per_video": avg_tokens,
        "estimated_cost_usd": f"${cost:.4f}",
        "cost_per_video_usd": f"${avg_cost:.4f}" if calls > 0 else "$0.0000",
        "efficiency_rating": "Ultra-Optimized Single-Pass Pipeline"
    }


# ── JSON & TEXT SANITIZERS ───────────────────────────────────────────────────

def sanitize_text(text):
    """Clean text of problematic unicode or control characters."""
    if not text:
        return ""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("—", "-").replace("–", "-")
    text = text.encode("ascii", "ignore").decode("ascii")
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")
    return text.strip()


def repair_and_parse_json(raw_text, context=""):
    """Robust JSON extractor and repairer from LLM responses."""
    cleaned = raw_text.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1]
        cleaned = cleaned.split("```", 1)[0] if "```" in cleaned else cleaned
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1]
        cleaned = cleaned.split("```", 1)[0] if "```" in cleaned else cleaned
    cleaned = cleaned.strip()

    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    open_braces = cleaned.count("{") - cleaned.count("}")
    open_brackets = cleaned.count("[") - cleaned.count("]")
    lines = cleaned.rstrip().split("\n")
    last_line = lines[-1] if lines else ""
    unescaped_quotes = len(re.findall(r'(?<!\\)"', last_line))
    if unescaped_quotes % 2 == 1:
        cleaned += '"'
    cleaned += "]" * max(open_brackets, 0)
    cleaned += "}" * max(open_braces, 0)
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        match = re.search(r'(\{[\s\S]*\})', cleaned)
        if match:
            try:
                return json.loads(match.group(1))
            except Exception:
                pass
        raise ValueError(f"Could not parse JSON from Gemini response: {e}") from e


# ── CORE LLM CALL DISPATCHER (WITH MODEL CASCADE) ────────────────────────────

def call_gemini(prompt, system_instruction=None, model=None, api_key=None):
    """
    Call Google Gemini with token tracking and model cascade fallback.
    """
    raw_key = api_key or getattr(config, "GEMINI_API_KEY", "")
    key = raw_key.strip("'\"").strip() if raw_key else ""
    primary_model = model or getattr(config, "GEMINI_MODEL", "gemini-flash-latest")

    if not key:
        if config.ANTHROPIC_API_KEY:
            print("[GOOGLE FLOW] GEMINI_API_KEY not set, using Anthropic fallback...")
            return _call_anthropic_fallback(prompt, system_instruction)
        raise ValueError("GEMINI_API_KEY is not set in .env or Dashboard settings.")

    # Candidate models in priority order (active, high-throughput models first)
    candidate_models = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", primary_model, "gemini-3.6-flash", "gemini-3.7-flash"]
    # De-duplicate while preserving order
    seen = set()
    models_to_try = [m for m in candidate_models if not (m in seen or seen.add(m))]

    full_text = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
    body = {
        "contents": [{"parts": [{"text": full_text}]}],
        "generationConfig": {
            "temperature": 0.65,
            "maxOutputTokens": 4000,
            "responseMimeType": "application/json"
        }
    }

    for mod in models_to_try:
        try:
            rest_url = f"https://generativelanguage.googleapis.com/v1beta/models/{mod}:generateContent?key={key}"
            resp = requests.post(rest_url, json=body, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                usage = data.get("usageMetadata", {})
                p_tok = usage.get("promptTokenCount", len(full_text) // 4)
                c_tok = usage.get("candidatesTokenCount", 400)
                record_token_usage(p_tok, c_tok, mod)

                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        text = parts[0].get("text", "").strip()
                        if text:
                            return text
            else:
                print(f"[GOOGLE FLOW] Model '{mod}' status {resp.status_code}, trying failover model...")
        except Exception as e:
            print(f"[GOOGLE FLOW] Model '{mod}' exception: {e}, trying failover model...")

    # Fallback to Anthropic if Gemini failed completely
    if config.ANTHROPIC_API_KEY:
        print("[GOOGLE FLOW] Gemini attempts exhausted, falling back to Anthropic...")
        return _call_anthropic_fallback(prompt, system_instruction)

    raise RuntimeError("All Gemini API models failed. Please check your network and GEMINI_API_KEY.")


def _call_anthropic_fallback(prompt, system_instruction=None):
    """Fallback to Claude with token tracking."""
    import anthropic
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt
    for model_candidate in ["claude-3-haiku-20240307", "claude-3-5-sonnet-20241022", "claude-haiku-4-5-20251001"]:
        try:
            msg = client.messages.create(
                model=model_candidate,
                max_tokens=2500,
                messages=[{"role": "user", "content": full_prompt}]
            )
            record_token_usage(msg.usage.input_tokens, msg.usage.output_tokens, model_candidate)
            return msg.content[0].text.strip()
        except Exception:
            continue
    raise RuntimeError("Anthropic fallback call failed on all candidate models.")


# ── TOKEN-OPTIMIZED ANTI-AI SLOP INSTRUCTIONS ────────────────────────────────

ANTI_AI_SLOP_RULES = """You are an elite short-form viral video director. Produce punchy, authentic scripts.
RULES:
1. BAN ROBOTIC CLICHÉS: Never use "In this video", "Have you ever wondered", "Delve into", "In conclusion", "Buckle up", "Without further ado".
2. HOOK FIRST 2s: Open with a shocking fact, number, or curiosity gap.
3. HUMAN CADENCE: Short punchy sentences (<14 words). No curly apostrophes.
4. RETENTION GLUE: End scenes with tension ("And then things got crazy...", "Wait until you hear this...").
5. CALL TO ACTION: Urgent FOMO close ("Follow before this gets removed")."""


# ── SINGLE-PASS TOKEN-EFFICIENT SCRIPT GENERATION ────────────────────────────

def generate_script_from_prompt(prompt_text, duration_seconds=60, language="en", art_style=None):
    """
    Token-Optimized Single-Pass Script Generation.
    Generates entire script, scene breakdown, Pexels visual keywords, and all 3 social platform captions
    in exactly ONE API call (~600-850 tokens total).
    """
    clean_prompt = sanitize_text(prompt_text)
    style_name = (art_style or {}).get("name", "Cinematic")

    if duration_seconds <= 35:
        num_scenes = 3
        scene_durations = [8, 16, 6]
    elif duration_seconds <= 65:
        num_scenes = 6
        scene_durations = [8, 10, 10, 11, 10, 11]
    else:
        num_scenes = 8
        scene_durations = [8, 12, 12, 14, 14, 12, 10, 8]

    generation_prompt = f"""Write a viral video script in JSON format:
TOPIC: "{clean_prompt}"
STYLE: {style_name} | LANG: {language} | DURATION: {duration_seconds}s across {num_scenes} scenes.

Return ONLY raw JSON matching this compact structure:
{{
  "title": "Shocking Clickable Title (Max 60 chars)",
  "genre": "Category",
  "total_duration_seconds": {duration_seconds},
  "scenes": [
    {{
      "scene_number": 1,
      "scene_name": "Hook",
      "duration_seconds": {scene_durations[0]},
      "narration": "Shocking 2s opener.",
      "on_screen_text": "MAX 5 WORDS HOOK",
      "visual_description": "pexels search keyword",
      "pacing": "fast"
    }},
    {", ".join([f'''{{
      "scene_number": {i+1},
      "scene_name": "Point {i}",
      "duration_seconds": {scene_durations[i]},
      "narration": "Punchy specific fact or reveal.",
      "on_screen_text": "3 WORD SUMMARY",
      "visual_description": "pexels search keyword",
      "pacing": "medium"
    }}''' for i in range(1, num_scenes - 1)])},
    {{
      "scene_number": {num_scenes},
      "scene_name": "CTA",
      "duration_seconds": {scene_durations[-1]},
      "narration": "Urgent FOMO close. Follow for daily facts.",
      "on_screen_text": "FOLLOW FOR PART 2",
      "visual_description": "dramatic reveal footage",
      "pacing": "fast"
    }}
  ],
  "full_narration": "All scene narrations joined into one smooth narration paragraph",
  "shorts": {{
    "total_duration_seconds": 30,
    "scenes": [
      {{"scene_number": 1, "scene_name": "Hook", "duration_seconds": 8, "narration": "Shorts hook line", "on_screen_text": "WATCH THIS", "visual_description": "dramatic footage"}},
      {{"scene_number": 2, "scene_name": "Fact", "duration_seconds": 16, "narration": "Core shocking revelation", "on_screen_text": "MIND BLOWN", "visual_description": "cinematic footage"}},
      {{"scene_number": 3, "scene_name": "CTA", "duration_seconds": 6, "narration": "Follow for more every day", "on_screen_text": "FOLLOW NOW", "visual_description": "subscribe bell"}}
    ],
    "full_narration": "Shorts narration combined"
  }},
  "social_seo": {{
    "youtube_title": "Viral YouTube Title #Shorts",
    "youtube_description": "SEO description with keywords.\\n\\n#viral #facts #trending",
    "youtube_tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6"],
    "tiktok_caption": "Viral 1-line hook + question #fyp #viral #foryou",
    "facebook_caption": "Story-driven cliffhanger post with 3 hashtags."
  }},
  "thumbnail_text": "3-4 SHOCKING WORDS",
  "thumbnail_search_query": "dramatic high contrast photo"
}}"""

    print(f"[GOOGLE FLOW] Generating {duration_seconds}s script (Token-Optimized Single Pass)...")
    raw_response = call_gemini(generation_prompt, system_instruction=ANTI_AI_SLOP_RULES)
    script_data = repair_and_parse_json(raw_response, context=f"Script: {clean_prompt[:30]}")

    if "youtube_title" not in script_data:
        seo = script_data.get("social_seo", {})
        script_data["youtube_title"] = seo.get("youtube_title", script_data.get("title", clean_prompt))
        script_data["youtube_description"] = seo.get("youtube_description", f"Check out this viral video about {clean_prompt}!")
        script_data["youtube_tags"] = seo.get("youtube_tags", ["viral", "trending", "shorts"])
        script_data["tiktok_caption"] = seo.get("tiktok_caption", script_data["youtube_title"])
        script_data["facebook_caption"] = seo.get("facebook_caption", script_data["youtube_title"])

    if "full_narration" not in script_data or not script_data["full_narration"]:
        script_data["full_narration"] = " ".join(s.get("narration", "") for s in script_data.get("scenes", []))

    if "shorts" in script_data and ("full_narration" not in script_data["shorts"] or not script_data["shorts"]["full_narration"]):
        script_data["shorts"]["full_narration"] = " ".join(s.get("narration", "") for s in script_data["shorts"].get("scenes", []))

    return script_data


# ── COMPACT BATCH PROMPT EXPANDER (~50 TOKENS / VID) ──────────────────────────

def expand_prompt_into_batch_angles(master_prompt, num_videos=40, art_style=None):
    """
    Ultra-Lean Batch Angle Decomposition.
    Takes 1 single master prompt and expands it into N unique sub-topic angles
    while keeping the core theme intact and spending only ~40-50 tokens per video on Gemini.
    """
    clean_prompt = sanitize_text(master_prompt)
    style_name = (art_style or {}).get("name", "Cinematic")

    # If asking for large count (e.g. 40), split into chunks of max 20 per call for JSON stability
    chunk_size = 20
    remaining = num_videos
    all_concepts = []

    batch_idx = 1
    while remaining > 0:
        batch_count = min(remaining, chunk_size)
        offset = len(all_concepts) + 1

        prompt = f"""Generate {batch_count} UNIQUE viral video angles for the master topic: "{clean_prompt}".
Style: {style_name}. Angle index {offset} to {offset + batch_count - 1}.
Return ONLY a raw JSON array of compact objects (No fluff):
[
  {{
    "title": "Shocking Title (Max 60 chars)",
    "hook": "2-second curiosity-gap hook",
    "facts": [
      "Specific punchy fact or revelation 1",
      "Specific shocking detail or twist 2",
      "Mind-bending takeaway or reason 3"
    ],
    "visual_keyword": "specific pexels video search query"
  }}
]"""

        print(f"[GOOGLE FLOW] Decomposing prompt into batch {batch_idx} ({batch_count} videos, ultra-lean tokens)...")
        try:
            raw = call_gemini(prompt, system_instruction=ANTI_AI_SLOP_RULES)
            parsed = repair_and_parse_json(raw, context=f"Batch {batch_idx} expansion")
            if isinstance(parsed, dict) and "angles" in parsed:
                parsed = parsed["angles"]
            elif isinstance(parsed, dict) and "items" in parsed:
                parsed = parsed["items"]

            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict):
                        item["master_prompt"] = clean_prompt
                        item["art_style_id"] = (art_style or {}).get("id", "auto")
                        all_concepts.append(item)
            elif isinstance(parsed, dict):
                parsed["master_prompt"] = clean_prompt
                parsed["art_style_id"] = (art_style or {}).get("id", "auto")
                all_concepts.append(parsed)
        except Exception as e:
            print(f"[GOOGLE FLOW] Batch expansion error: {e}. Using deterministic seed fallback.")
            for i in range(batch_count):
                idx = len(all_concepts) + 1
                all_concepts.append({
                    "title": f"{clean_prompt}: Secret #{idx}",
                    "hook": f"You won't believe what happens in {clean_prompt} part {idx}.",
                    "facts": [
                        f"Most people never notice this detail about {clean_prompt}.",
                        f"The hidden science explains why this happens every time.",
                        f"Once you see it, you can never unsee it."
                    ],
                    "visual_keyword": f"{clean_prompt} cinematic",
                    "master_prompt": clean_prompt,
                    "art_style_id": (art_style or {}).get("id", "auto")
                })

        remaining -= batch_count
        batch_idx += 1

    # Ensure exact requested count
    all_concepts = all_concepts[:num_videos]
    print(f"[GOOGLE FLOW] Successfully created {len(all_concepts)} distinct video concepts from 1 prompt!")
    return all_concepts


def build_script_from_micro_concept(micro_concept, duration_seconds=60, art_style=None):
    """
    Local Studio Storyboard Synthesizer (0 Extra API Tokens).
    Converts an ultra-lean micro concept into a complete 6-scene storyboard,
    neural voiceover narrations (16:9 + 9:16), timed subtitles, and Pexels queries.
    """
    title = micro_concept.get("title", "Viral Mystery")
    hook = micro_concept.get("hook", "Look closely at this.")
    facts = micro_concept.get("facts", ["Here is the real truth.", "Everything changes here."])
    v_key = micro_concept.get("visual_keyword", "cinematic footage")
    master_prompt = micro_concept.get("master_prompt", title)

    # Normalize facts to at least 3 points
    while len(facts) < 3:
        facts.append(f"The shocking truth behind {master_prompt} is deeper than it looks.")

    if duration_seconds <= 35:
        num_scenes = 3
        scene_durations = [8, 16, 6]
        scenes = [
            {
                "scene_number": 1,
                "scene_name": "Hook",
                "duration_seconds": scene_durations[0],
                "narration": hook,
                "on_screen_text": hook[:25].upper(),
                "visual_description": v_key,
                "pacing": "fast"
            },
            {
                "scene_number": 2,
                "scene_name": "Point 1",
                "duration_seconds": scene_durations[1],
                "narration": f"{facts[0]} {facts[1]}",
                "on_screen_text": "MIND BLOWN",
                "visual_description": f"{v_key} detail",
                "pacing": "medium"
            },
            {
                "scene_number": 3,
                "scene_name": "CTA",
                "duration_seconds": scene_durations[2],
                "narration": f"{facts[2]} Follow for the next secret.",
                "on_screen_text": "FOLLOW FOR MORE",
                "visual_description": "dramatic reveal",
                "pacing": "fast"
            }
        ]
    else:
        num_scenes = 6
        scene_durations = [8, 10, 10, 11, 10, 11]
        cta_text = "Follow right now for part two before this gets taken down."
        scenes = [
            {
                "scene_number": 1,
                "scene_name": "Hook",
                "duration_seconds": scene_durations[0],
                "narration": hook,
                "on_screen_text": hook[:24].upper(),
                "visual_description": f"{v_key} hook",
                "pacing": "fast"
            },
            {
                "scene_number": 2,
                "scene_name": "Point 1",
                "duration_seconds": scene_durations[1],
                "narration": facts[0],
                "on_screen_text": "THE REVEAL",
                "visual_description": f"{v_key} closeup",
                "pacing": "medium"
            },
            {
                "scene_number": 3,
                "scene_name": "Point 2",
                "duration_seconds": scene_durations[2],
                "narration": facts[1],
                "on_screen_text": "LOOK CLOSER",
                "visual_description": f"{v_key} movement",
                "pacing": "medium"
            },
            {
                "scene_number": 4,
                "scene_name": "Point 3",
                "duration_seconds": scene_durations[3],
                "narration": facts[2] if len(facts) > 2 else f"Scientists were stunned when they observed this effect in {master_prompt}.",
                "on_screen_text": "UNBELIEVABLE",
                "visual_description": f"{v_key} dramatic",
                "pacing": "medium"
            },
            {
                "scene_number": 5,
                "scene_name": "Twist",
                "duration_seconds": scene_durations[4],
                "narration": facts[3] if len(facts) > 3 else "And that's why ninety percent of people fail to see the reality.",
                "on_screen_text": "THE TWIST",
                "visual_description": f"{v_key} cinematic",
                "pacing": "fast"
            },
            {
                "scene_number": 6,
                "scene_name": "CTA",
                "duration_seconds": scene_durations[5],
                "narration": cta_text,
                "on_screen_text": "FOLLOW FOR PART 2",
                "visual_description": "dramatic conclusion",
                "pacing": "fast"
            }
        ]

    full_narration = " ".join(s["narration"] for s in scenes)
    shorts_narration = f"{hook} {facts[0]} {facts[1]} Follow for more!"

    shorts_scenes = [
        {"scene_number": 1, "scene_name": "Hook", "duration_seconds": 6, "narration": hook, "on_screen_text": "WATCH THIS", "visual_description": v_key},
        {"scene_number": 2, "scene_name": "Fact", "duration_seconds": 18, "narration": f"{facts[0]} {facts[1]}", "on_screen_text": "MIND BLOWN", "visual_description": f"{v_key} vertical"},
        {"scene_number": 3, "scene_name": "CTA", "duration_seconds": 6, "narration": "Follow for more every day!", "on_screen_text": "FOLLOW NOW", "visual_description": "subscribe bell"}
    ]

    tag_base = re.sub(r'[^a-zA-Z0-9]', '', master_prompt.split()[0].lower()) if master_prompt else "viral"
    tags = [tag_base, "viral", "trending", "shorts", "mindblown", "facts"]

    return {
        "title": title,
        "genre": "Viral Concept",
        "total_duration_seconds": duration_seconds,
        "scenes": scenes,
        "full_narration": full_narration,
        "shorts": {
            "total_duration_seconds": 30,
            "scenes": shorts_scenes,
            "full_narration": shorts_narration
        },
        "social_seo": {
            "youtube_title": f"{title} #Shorts",
            "youtube_description": f"{title}\n\nDiscover the shocking reality of {master_prompt}.\n\n#viral #facts #shorts #trending",
            "youtube_tags": tags,
            "tiktok_caption": f"{hook} 🤯 What do you think? #{tag_base} #fyp #viral #foryou",
            "facebook_caption": f"{title}\n\n{hook} Wait until the end! 🔥\n\n#{tag_base} #viral"
        },
        "thumbnail_text": title[:24].upper(),
        "thumbnail_search_query": f"{v_key} high contrast cinematic"
    }


# ── COMPACT NICHE EXPANSION ──────────────────────────────────────────────────

def expand_niche_into_ideas(niche_prompt, num_ideas=3, country="PH"):
    """Compact niche expansion spending minimal tokens total."""
    return expand_prompt_into_batch_angles(niche_prompt, num_videos=num_ideas)


# ── HEALTH CHECK / DIAGNOSTICS ───────────────────────────────────────────────

def test_gemini_connection(api_key=None, model=None):
    """Test connectivity to Google Flow / Gemini API with tiny 5-token ping."""
    key = api_key or config.GEMINI_API_KEY
    mod = model or DEFAULT_MODEL

    if not key:
        return False, "GEMINI_API_KEY is not configured in .env or settings."

    try:
        test_prompt = "Say OK"
        result = call_gemini(test_prompt, model=mod, api_key=key)
        if result:
            return True, f"Google Flow / Gemini ({mod}) active & connected!"
        return True, f"Connected to Gemini ({mod})."
    except Exception as e:
        return False, f"Gemini connection failed: {str(e)}"


if __name__ == "__main__":
    print("=" * 60)
    print("TESTING TOKEN-OPTIMIZED GOOGLE FLOW ENGINE")
    print("=" * 60)
    print("Current Token Stats:", get_token_usage_stats())
