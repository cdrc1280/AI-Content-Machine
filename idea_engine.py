"""
idea_engine.py
==============
Viral Idea Engine powered by Google Flow / Gemini API.
Features:
  - Generates viral video concepts matching user preferences or Google Trends
  - Niche expansion: generates specific episode concepts from broad prompts
  - Trends caching (6 hours)
  - Content genre diversity and series tracking
"""

import json
import random
import os
import datetime
import config
from google_flow_engine import call_gemini, repair_and_parse_json, ANTI_AI_SLOP_RULES

TREND_CACHE_FILE = os.path.join(config.OUTPUT_DIR, "trend_cache.json")
TREND_CACHE_HOURS = 6
SERIES_FILE = os.path.join(config.OUTPUT_DIR, "series_tracker.json")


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


def load_series_tracker():
    if os.path.exists(SERIES_FILE):
        try:
            with open(SERIES_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"active_series": [], "completed_series": [], "last_genres": []}


def save_series_tracker(tracker):
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    with open(SERIES_FILE, "w") as f:
        json.dump(tracker, f, indent=2)


def record_genre_used(genre_id):
    tracker = load_series_tracker()
    history = tracker.get("last_genres", [])
    history.append(genre_id)
    tracker["last_genres"] = history[-5:]
    save_series_tracker(tracker)


def get_trends_cached():
    """Fetch trends with 6-hour cache."""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    if os.path.exists(TREND_CACHE_FILE):
        try:
            with open(TREND_CACHE_FILE) as f:
                cache = json.load(f)
            cached_at = datetime.datetime.fromisoformat(cache["cached_at"])
            age_hours = (datetime.datetime.now() - cached_at).seconds / 3600
            if age_hours < TREND_CACHE_HOURS:
                return cache["trends"]
        except Exception:
            pass

    trends = []
    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl='en-US', tz=480)
        ph = pytrends.trending_searches(pn="philippines")[0].tolist()[:10]
        trends.extend([(t, "PH Google") for t in ph])
    except Exception:
        pass

    evergreen = [
        ("Filipinos react to worlds weirdest jobs", "Evergreen PH"),
        ("Ancient gods who would destroy each other", "Evergreen Myth"),
        ("Things only Filipinos understand", "Evergreen PH"),
        ("Deep sea creatures that look fake", "Evergreen Nature"),
        ("Shocking facts about money", "Evergreen Finance"),
        ("Aswang legends that were actually real", "Evergreen PH"),
        ("AI tools changing the world in 2026", "Evergreen Tech"),
        ("Hidden waterfalls in the Philippines", "Evergreen Travel"),
    ]
    trends.extend(evergreen)

    try:
        with open(TREND_CACHE_FILE, "w") as f:
            json.dump({"cached_at": datetime.datetime.now().isoformat(), "trends": trends}, f)
    except Exception:
        pass

    return trends


def pick_genre(recent_genres, genre_overrides=None):
    if genre_overrides and random.random() < 0.70:
        available = [g for g in CONTENT_GENRES if g["id"] in genre_overrides and g["id"] not in recent_genres]
        if not available:
            available = [g for g in CONTENT_GENRES if g["id"] in genre_overrides]
        if available:
            return random.choice(available)

    available = [g for g in CONTENT_GENRES if g["id"] not in recent_genres]
    return random.choice(available if available else CONTENT_GENRES)


def generate_unlimited_ideas(num_videos=1, genre_overrides=None, user_niche_prompt=None):
    """
    Generate video ideas using Google Flow / Gemini.
    If user_niche_prompt is provided, generates concepts specifically for that niche.
    """
    print(f"\n[IDEA ENGINE] Generating {num_videos} idea(s)...")

    if user_niche_prompt:
        # Prompt-driven generation
        from google_flow_engine import expand_niche_into_ideas
        return expand_niche_into_ideas(user_niche_prompt, num_ideas=num_videos)

    trends = get_trends_cached()
    trend_strings = [f"{t[0]} ({t[1]})" for t in trends[:10]]
    tracker = load_series_tracker()
    recent_genres = tracker.get("last_genres", [])

    ideas = []
    for _ in range(num_videos):
        genre = pick_genre(recent_genres, genre_overrides)
        prompt = f"""Generate ONE viral YouTube video idea in JSON format.
GENRE: {genre['name']} ({genre['description']})
VISUAL STYLE: {genre['visual_style']}
TONE: {genre['tone']}

TRENDS FOR INSPIRATION:
{chr(10).join(trend_strings[:5])}

Respond ONLY with raw JSON:
{{
  "genre_id": "{genre['id']}",
  "genre_name": "{genre['name']}",
  "concept_title": "Concept Title",
  "youtube_title": "Viral Clickable Title With Numbers (Max 60 chars)",
  "hook": "Attention grabbing scroll-stopping first line",
  "description": "2-3 sentences summary",
  "script_style": "high-energy narrator",
  "visual_style": "{genre['visual_style']}",
  "search_queries": ["pexels query 1", "pexels query 2", "pexels query 3"],
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "surprise_element": "mind-blowing twist",
  "youtube_description": "SEO description with hashtags"
}}"""

        try:
            raw = call_gemini(prompt, system_instruction=ANTI_AI_SLOP_RULES)
            idea = repair_and_parse_json(raw, context=f"Idea for {genre['name']}")
            idea["_genre_data"] = genre
            record_genre_used(genre["id"])
            recent_genres.append(genre["id"])
            print(f"[IDEA] Created: {idea.get('youtube_title', 'Untitled')}")
            ideas.append(idea)
        except Exception as e:
            print(f"[IDEA] Fallback used for {genre['name']}: {e}")
            ideas.append({
                "genre_id": genre["id"],
                "genre_name": genre["name"],
                "concept_title": f"Shocking facts about {genre['name']}",
                "youtube_title": f"5 Secrets About {genre['name']} Nobody Told You",
                "hook": "You wont believe what was discovered about this topic.",
                "description": f"Amazing facts and stories about {genre['description']}.",
                "script_style": "energetic narrator",
                "visual_style": genre["visual_style"],
                "search_queries": genre.get("search_terms", ["cinematic footage"]),
                "tags": ["viral", "facts", "shocking"],
                "surprise_element": "The ending revelation will leave you stunned.",
                "youtube_description": f"Discover incredible facts about {genre['name']}.",
                "_genre_data": genre
            })

    return ideas
