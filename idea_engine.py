"""
idea_engine.py  (v3 — cost-optimised + art style genre bias)
=============================================================
Cost savings:
  - Uses claude-haiku-4-5-20251001 for idea generation (10x cheaper than Opus)
  - Caches Google Trends results for 6 hours (avoids repeated API calls)
  - Only the final script generation uses Opus (in script_generator_v2.py)

Art style integration:
  - generate_unlimited_ideas() accepts genre_overrides list
  - When overrides provided, picks genres from that list 70% of the time
"""

import json
import re
import random
import os
import datetime
import unicodedata
import anthropic
import requests
import config

# ── Cheap Haiku model for idea gen (10x less cost than Opus) ─────────────────
IDEA_MODEL = "claude-haiku-4-5-20251001"

# ── Trend cache (avoid hitting Google every run) ──────────────────────────────
TREND_CACHE_FILE = "output/trend_cache.json"
TREND_CACHE_HOURS = 6


def _sanitize(text):
    if not text:
        return ""
    for old, new in [("\u2019","'"),("\u2018","'"),("\u201c",'"'),("\u201d",'"')]:
        text = text.replace(old, new)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")
    return text.strip()


def _safe_parse(raw, context="idea"):
    for fence in ["```json", "```"]:
        if fence in raw:
            parts = raw.split(fence, 1)
            raw   = parts[1].split("```", 1)[0] if len(parts) > 1 else raw
            break
    raw = raw.strip()
    raw = re.sub(r",\s*([}\]])", r"\1", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    ob  = raw.count("{") - raw.count("}")
    oq  = raw.count("[") - raw.count("]")
    last = raw.rstrip().split("\n")[-1]
    if len(re.findall(r'(?<!\\)"', last)) % 2 == 1:
        raw += '"'
    raw += "]" * max(oq, 0)
    raw += "}" * max(ob, 0)
    raw  = re.sub(r",\s*([}\]])", r"\1", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"[IDEA] JSON parse failed ({context}): {e}")
        raise


# ── 22 CONTENT GENRES ─────────────────────────────────────────────────────────
CONTENT_GENRES = [
    {"id":"funny_cartoon","name":"Funny Cartoon Story","description":"Animated-style funny short story with cartoon characters","visual_style":"bright colorful cartoon animation, comic book style footage","tone":"silly, funny, unexpected twists","series_capable":True,"search_terms":["cartoon animation funny","animated comedy"]},
    {"id":"greek_gods","name":"Epic Mythology Story","description":"Dramatic retelling of myths — Greek, Norse, Filipino, Roman","visual_style":"cinematic epic, ancient ruins, dramatic lightning, golden light","tone":"epic, dramatic, awe-inspiring, with modern humor twists","series_capable":True,"search_terms":["ancient greek ruins","epic mythology","ancient warrior"]},
    {"id":"filipino_folklore","name":"Filipino Folklore & Legends","description":"Aswang, Diwata, Engkanto, Bathala — Filipino mythology retold","visual_style":"dark mystical jungle, ancient Philippines, mystical forest","tone":"mysterious, dramatic, educational, pride-inducing","series_capable":True,"search_terms":["mystical forest","ancient asian ruins","dark jungle night"]},
    {"id":"life_hacks","name":"Mind-Blowing Life Hack","description":"Surprisingly useful tricks people never knew existed","visual_style":"clean modern kitchen/home, satisfying before-after shots","tone":"surprising, informative, practical, relatable","series_capable":False,"search_terms":["life hack kitchen","clever trick home","satisfying organization"]},
    {"id":"ai_mind_blow","name":"AI That Will Blow Your Mind","description":"Showcasing jaw-dropping AI tools or AI-generated art","visual_style":"futuristic digital interface, neural network visualization","tone":"amazed, futuristic, mind-blown, FOMO-inducing","series_capable":False,"search_terms":["artificial intelligence","futuristic technology","digital interface"]},
    {"id":"satisfying_compilation","name":"Satisfying Compilation","description":"ASMR-style satisfying clips — oddly satisfying, perfect loops","visual_style":"macro close-up, satisfying textures, perfect symmetry","tone":"calm, satisfying, hypnotic","series_capable":False,"search_terms":["satisfying slime","oddly satisfying","perfect loop"]},
    {"id":"dark_history","name":"Dark History Nobody Talks About","description":"Shocking real historical events told dramatically","visual_style":"old newspaper footage, black and white, dramatic reenactment","tone":"dark, shocking, educational, conspiracy-adjacent","series_capable":False,"search_terms":["historical archive footage","black white old film","dramatic history"]},
    {"id":"animal_facts","name":"Unbelievable Animal Facts","description":"Wild facts about animals most people dont know","visual_style":"wildlife documentary, macro animal shots, nature footage","tone":"curious, surprising, fun, educational","series_capable":True,"search_terms":["wild animal nature","underwater creature","exotic animal"]},
    {"id":"money_secrets","name":"Money Secrets They Dont Teach You","description":"Financial tips, passive income, money mindset","visual_style":"clean minimalist money visualization, graphs, luxury lifestyle","tone":"authoritative, revealing, aspirational","series_capable":False,"search_terms":["money cash business","financial charts","luxury lifestyle"]},
    {"id":"philippines_pride","name":"Philippines Amazing Facts","description":"Things that make Filipinos proud — world records, history, achievements","visual_style":"beautiful Philippine scenery, underwater, rice terraces, islands","tone":"proud, inspiring, surprising, patriotic","series_capable":False,"search_terms":["philippines island beach","rice terraces","philippine sea"]},
    {"id":"space_mystery","name":"Space Mystery That Keeps Scientists Up","description":"Unexplained space phenomena, alien theories, cosmic mysteries","visual_style":"NASA footage, galaxy visualization, deep space imagery","tone":"mysterious, mind-expanding, philosophical","series_capable":False,"search_terms":["galaxy space stars","planet nasa","cosmic nebula"]},
    {"id":"motivational_story","name":"Rags to Riches True Story","description":"Real inspiring stories — from nothing to millions","visual_style":"cinematic before-after, success journey, inspirational footage","tone":"emotional, inspiring, relatable, aspirational","series_capable":False,"search_terms":["success journey business","inspirational sunrise","achievement celebration"]},
    {"id":"scary_facts","name":"Scary Facts That Will Ruin Your Day","description":"Genuinely creepy true facts about everyday things","visual_style":"dark moody, horror adjacent, eerie lighting","tone":"creepy, unsettling but funny, clickbait horror","series_capable":False,"search_terms":["dark moody horror","eerie abandoned building","scary shadow"]},
    {"id":"food_culture","name":"Food That Went Viral","description":"Viral food trends, weird food combos, food history","visual_style":"food close-up, colorful cuisine, street food market","tone":"mouth-watering, curious, foodie culture","series_capable":False,"search_terms":["viral food closeup","street food market","colorful cuisine cooking"]},
    {"id":"cartoon_battle","name":"Epic Character Battle Who Would Win","description":"Fun comparison battles — Goku vs Superman, Thanos vs Zeus","visual_style":"battle arena, dramatic energy effects, versus screen","tone":"hype, competitive, debate-starter","series_capable":True,"search_terms":["epic battle arena","dramatic energy explosion","fighting competition"]},
    {"id":"tech_future","name":"Future Tech Coming in 5 Years","description":"Real upcoming technology that sounds like sci-fi","visual_style":"futuristic city, hologram interfaces, advanced robotics","tone":"amazed, forward-thinking, FOMO","series_capable":False,"search_terms":["futuristic city hologram","advanced robotics future","smart city technology"]},
    {"id":"psychology_trick","name":"Psychology Trick That Actually Works","description":"Dark psychology, mind tricks, persuasion secrets","visual_style":"mind visualization, brain imagery, subtle human interaction","tone":"clever, slightly dark, super useful","series_capable":False,"search_terms":["psychology mind brain","human interaction office","mental visualization"]},
    {"id":"ocean_deep","name":"Deep Ocean Creature Nobody Has Seen","description":"Real deep sea creatures that look like alien monsters","visual_style":"deep ocean underwater, bioluminescent creatures, dark deep sea","tone":"terrifying, fascinating, nature horror","series_capable":False,"search_terms":["deep ocean underwater dark","bioluminescent sea creature"]},
    {"id":"viral_trend_react","name":"Reacting to Todays Wildest Trend","description":"Commentary on whatever is viral right now","visual_style":"social media phone screen, trending app interfaces, reaction footage","tone":"relatable, funny, current, conversational","series_capable":False,"search_terms":["smartphone social media","viral trending","phone screen scrolling"]},
    {"id":"hidden_places","name":"Hidden Places You Wont Believe Exist","description":"Secret locations, hidden gems — Philippines and worldwide","visual_style":"breathtaking landscapes, hidden waterfalls, secret caves","tone":"wonder, wanderlust, bucket-list energy","series_capable":False,"search_terms":["hidden waterfall cave","secret beautiful place","breathtaking landscape drone"]},
    {"id":"funny_history","name":"Funny Moments in History","description":"Hilariously stupid things that actually happened in history","visual_style":"historical painting style, old illustration, period drama","tone":"funny, sarcastic, educational comedy","series_capable":False,"search_terms":["historical painting portrait","vintage old photo","period drama costume"]},
    {"id":"bible_stories","name":"Epic Bible Story Retold","description":"Dramatic retelling of powerful Bible stories","visual_style":"ancient biblical landscape, dramatic desert sunrise, ancient city","tone":"epic, spiritual, inspiring, dramatic","series_capable":True,"search_terms":["ancient desert biblical","dramatic sunrise ancient ruins","ancient warrior sword"]},
]

SERIES_FILE = "output/series_tracker.json"


def load_series_tracker():
    if os.path.exists(SERIES_FILE):
        try:
            with open(SERIES_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"active_series": [], "completed_series": [], "last_genres": []}


def save_series_tracker(tracker):
    os.makedirs("output", exist_ok=True)
    with open(SERIES_FILE, "w") as f:
        json.dump(tracker, f, indent=2)


def record_genre_used(genre_id):
    tracker = load_series_tracker()
    history = tracker.get("last_genres", [])
    history.append(genre_id)
    tracker["last_genres"] = history[-5:]
    save_series_tracker(tracker)


# ── CACHED TREND FETCHER ──────────────────────────────────────────────────────

def get_trends_cached():
    """
    Get trending topics with 6-hour caching.
    Avoids hitting Google Trends every single video run.
    """
    os.makedirs("output", exist_ok=True)

    # Load cache
    if os.path.exists(TREND_CACHE_FILE):
        try:
            with open(TREND_CACHE_FILE) as f:
                cache = json.load(f)
            cached_at = datetime.datetime.fromisoformat(cache["cached_at"])
            age_hours = (datetime.datetime.now() - cached_at).seconds / 3600
            if age_hours < TREND_CACHE_HOURS:
                print(f"[IDEA] Using cached trends (age: {age_hours:.1f}h)")
                return cache["trends"]
        except Exception:
            pass

    # Fetch fresh trends
    trends = []

    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl='en-US', tz=480)
        ph = pytrends.trending_searches(pn="philippines")[0].tolist()[:10]
        trends.extend([(t, "PH Google") for t in ph])
        print(f"[IDEA] Google PH: {ph[:3]}...")
    except Exception as e:
        print(f"[IDEA] Google Trends PH failed: {e}")

    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl='en-US', tz=0)
        us = pytrends.trending_searches(pn="united_states")[0].tolist()[:8]
        trends.extend([(t, "US Google") for t in us])
    except Exception:
        pass

    # Always include evergreen topics
    evergreen = [
        ("Filipinos react to worlds weirdest jobs", "Evergreen PH"),
        ("Ancient gods who would destroy each other", "Evergreen Myth"),
        ("Things only Filipinos understand", "Evergreen PH"),
        ("Deep sea creatures that look fake", "Evergreen Nature"),
        ("Shocking facts about money", "Evergreen Finance"),
        ("Aswang legends that were actually real", "Evergreen PH"),
        ("AI tools changing the world in 2025", "Evergreen Tech"),
        ("Hidden waterfalls in the Philippines", "Evergreen Travel"),
        ("Funniest misunderstandings in history", "Evergreen Comedy"),
        ("Space discoveries that prove we are not alone", "Evergreen Space"),
        ("Foods that are illegal in some countries", "Evergreen Food"),
        ("Richest teenagers in the world right now", "Evergreen Finance"),
        ("Dark secrets of famous companies", "Evergreen Business"),
        ("Animals with superpowers you didnt know about", "Evergreen Nature"),
    ]
    trends.extend(evergreen)

    # Save to cache
    try:
        with open(TREND_CACHE_FILE, "w") as f:
            json.dump({"cached_at": datetime.datetime.now().isoformat(),
                       "trends": trends}, f)
    except Exception:
        pass

    return trends


# ── GENRE PICKER ──────────────────────────────────────────────────────────────

def pick_genre(recent_genres, genre_overrides=None):
    """
    Pick one genre.
    If genre_overrides provided (from art style), use them 70% of the time.
    """
    if genre_overrides and random.random() < 0.70:
        # Pick from style-preferred genres
        available = [g for g in CONTENT_GENRES
                     if g["id"] in genre_overrides
                     and g["id"] not in recent_genres]
        if not available:
            available = [g for g in CONTENT_GENRES if g["id"] in genre_overrides]
        if available:
            return random.choice(available)

    # Fallback: any genre not recently used
    available = [g for g in CONTENT_GENRES if g["id"] not in recent_genres]
    if not available:
        available = CONTENT_GENRES
    return random.choice(available)


# ── MAIN IDEA GENERATOR ───────────────────────────────────────────────────────

def generate_unlimited_ideas(num_videos=1, genre_overrides=None):
    """
    Generate video ideas using Haiku (cheap).
    genre_overrides: list of genre IDs to prefer (from art_style_manager)
    """
    print(f"\n[IDEA ENGINE] Generating {num_videos} idea(s)...")

    trends        = get_trends_cached()
    trend_strings = [f"{t[0]} (from {t[1]})" for t in trends[:15]]

    tracker      = load_series_tracker()
    recent_genres = tracker.get("last_genres", [])
    active_series = tracker.get("active_series", [])

    # Use Haiku for fast, cheap idea generation
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    ideas  = []

    for _ in range(num_videos):
        # 25% chance to continue active series
        series_info = None
        if active_series and random.random() < 0.25:
            series      = random.choice(active_series)
            genre       = next((g for g in CONTENT_GENRES
                                if g["id"] == series["genre_id"]), None)
            series_info = series
        else:
            genre = pick_genre(recent_genres, genre_overrides)

        if not genre:
            genre = random.choice(CONTENT_GENRES)

        series_context = ""
        if series_info:
            ep = series_info.get("current_episode", 1)
            if ep == 1:
                series_context = f"This is EPISODE 1 of a {series_info['total_episodes']}-episode series. Create memorable characters."
            else:
                series_context = f"This is EPISODE {ep} of '{series_info.get('title','the series')}'. Characters: {', '.join(series_info.get('character_names',[]))}."

        prompt = f"""Create ONE viral YouTube video idea.

GENRE: {genre['name']} — {genre['description']}
VISUAL STYLE: {genre['visual_style']}
TONE: {genre['tone']}
{series_context}

TRENDING TOPICS (use for inspiration):
{chr(10).join(trend_strings[:8])}

TARGET: Philippines audience, globally enjoyable. 60-second faceless video with stock footage.

STRICT RULES:
1. Raw JSON only. No markdown, no fences.
2. No emoji anywhere.
3. Use straight double-quotes only.
4. No apostrophes — write dont, cant, wont, its.
5. All values on ONE line.

Output this JSON:
{{"genre_id":"{genre['id']}","genre_name":"{genre['name']}","concept_title":"one line concept","youtube_title":"viral title max 60 chars with numbers","hook":"attention grabbing opener no apostrophes","description":"2-3 sentences no apostrophes","script_style":"narrator style description","visual_style":"{genre['visual_style']}","search_queries":["query1","query2","query3"],"tags":["tag1","tag2","tag3","tag4","tag5"],"youtube_description":"seo description","series_title":null,"episode_number":null,"character_names":[],"surprise_element":"one twist that makes it shareable"}}"""

        try:
            msg = client.messages.create(
                model=IDEA_MODEL,
                max_tokens=600,
                messages=[{"role": "user", "content": prompt}]
            )
            raw  = msg.content[0].text.strip()
            idea = _safe_parse(raw, context=f"idea for {genre['name']}")

            idea["_genre_data"]  = genre
            idea["_series_data"] = series_info

            record_genre_used(genre["id"])
            recent_genres.append(genre["id"])

            print(f"[IDEA] Idea: {idea['youtube_title']}")
            print(f"[IDEA]  Genre: {genre['name']} | Hook: {idea.get('hook','')[:55]}...")
            ideas.append(idea)

        except Exception as e:
            print(f"[IDEA] Failed for genre '{genre['name']}': {e}")
            # Generate a safe fallback idea
            ideas.append(_fallback_idea(genre))

    return ideas


def _fallback_idea(genre):
    """Safe fallback if Claude fails — uses a template."""
    return {
        "genre_id":       genre["id"],
        "genre_name":     genre["name"],
        "concept_title":  f"Amazing facts about {genre['name']}",
        "youtube_title":  f"5 Facts About {genre['name']} That Will Shock You",
        "hook":           "You wont believe these facts exist.",
        "description":    f"Discover shocking facts about {genre['description']}.",
        "script_style":   "energetic and engaging narrator",
        "visual_style":   genre["visual_style"],
        "search_queries": genre.get("search_terms", ["cinematic footage"])[:3],
        "tags":           ["viral", "facts", "shocking", "educational"],
        "youtube_description": f"Mind-blowing facts about {genre['name']}.",
        "series_title":   None,
        "episode_number": None,
        "character_names": [],
        "surprise_element": "The last fact will completely change how you see this topic.",
        "_genre_data":    genre,
        "_series_data":   None
    }


def advance_series_episode(series_id):
    tracker = load_series_tracker()
    for series in tracker["active_series"]:
        if series["id"] == series_id:
            series["current_episode"] += 1
            if series["current_episode"] > series["total_episodes"]:
                tracker["completed_series"].append(series)
                tracker["active_series"] = [s for s in tracker["active_series"]
                                             if s["id"] != series_id]
                print(f"[IDEA] Series complete: {series.get('title')}")
    save_series_tracker(tracker)


if __name__ == "__main__":
    print("Testing idea engine (Haiku model — cheap)...")
    ideas = generate_unlimited_ideas(num_videos=2)
    for i, idea in enumerate(ideas, 1):
        print(f"\n{i}. {idea['youtube_title']}")
        print(f"   Genre: {idea['genre_name']}")
