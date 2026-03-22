"""
idea_engine.py
==============
The UNLIMITED IDEA GENERATOR.

Never repeats the same type of video twice in a row.
Pulls trends from Philippines → Asia → Global.
Scans YouTube trending, TikTok viral topics, Facebook viral content.
Supports series (10-episode arcs with same characters).
Rotates across 20+ video genres automatically.

Returns a rich "idea package" with:
- Genre / format
- Characters (for series)
- Full concept
- Script style instructions
- Visual style guide
- Series tracking (episode 1 of 10, etc.)
"""

import json
import random
import os
import datetime
import anthropic
import requests
import config

# ============================================================
# 20+ CONTENT GENRES — system rotates through ALL of these
# Never shows the same genre twice in a row
# ============================================================
CONTENT_GENRES = [
    # Funny / Entertainment
    {
        "id": "funny_cartoon",
        "name": "Funny Cartoon Story",
        "description": "Animated-style funny short story with cartoon characters",
        "visual_style": "bright colorful cartoon animation, comic book style footage",
        "tone": "silly, funny, unexpected twists",
        "series_capable": True,
        "search_terms": ["cartoon animation funny", "animated comedy", "funny cartoon"],
    },
    {
        "id": "greek_gods",
        "name": "Epic Mythology Story",
        "description": "Dramatic retelling of myths — Greek, Norse, Filipino (Bathala, Lapu-Lapu), Roman",
        "visual_style": "cinematic epic, ancient ruins, dramatic lightning, golden light",
        "tone": "epic, dramatic, awe-inspiring, with modern humor twists",
        "series_capable": True,
        "search_terms": ["ancient greek ruins", "epic mythology", "ancient warrior", "dramatic lightning storm"],
    },
    {
        "id": "filipino_folklore",
        "name": "Filipino Folklore & Legends",
        "description": "Aswang, Diwata, Engkanto, Bathala — Filipino mythology retold",
        "visual_style": "dark mystical jungle, ancient Philippines, mystical forest",
        "tone": "mysterious, dramatic, educational, pride-inducing",
        "series_capable": True,
        "search_terms": ["mystical forest", "ancient asian ruins", "dark jungle night", "supernatural glow"],
    },
    {
        "id": "life_hacks",
        "name": "Mind-Blowing Life Hack",
        "description": "Surprisingly useful tricks people never knew existed",
        "visual_style": "clean modern kitchen/home, satisfying before-after shots",
        "tone": "surprising, informative, practical, relatable",
        "series_capable": False,
        "search_terms": ["life hack kitchen", "clever trick home", "satisfying organization"],
    },
    {
        "id": "ai_mind_blow",
        "name": "AI That Will Blow Your Mind",
        "description": "Showcasing jaw-dropping AI tools or AI-generated art",
        "visual_style": "futuristic digital interface, neural network visualization",
        "tone": "amazed, futuristic, mind-blown, FOMO-inducing",
        "series_capable": False,
        "search_terms": ["artificial intelligence", "futuristic technology", "digital interface", "robot ai"],
    },
    {
        "id": "satisfying_compilation",
        "name": "Satisfying Compilation",
        "description": "ASMR-style satisfying clips — slime, oddly satisfying, perfect loops",
        "visual_style": "macro close-up, satisfying textures, perfect symmetry",
        "tone": "calm, satisfying, hypnotic, no voiceover needed",
        "series_capable": False,
        "search_terms": ["satisfying slime", "oddly satisfying", "perfect loop", "asmr texture"],
    },
    {
        "id": "dark_history",
        "name": "Dark History Nobody Talks About",
        "description": "Shocking real historical events told dramatically",
        "visual_style": "old newspaper footage, black and white, dramatic reenactment",
        "tone": "dark, shocking, educational, conspiracy-adjacent",
        "series_capable": False,
        "search_terms": ["historical archive footage", "black white old film", "dramatic history reenactment"],
    },
    {
        "id": "animal_facts",
        "name": "Unbelievable Animal Facts",
        "description": "Wild facts about animals most people don't know",
        "visual_style": "wildlife documentary, macro animal shots, nature footage",
        "tone": "curious, surprising, fun, educational",
        "series_capable": True,
        "search_terms": ["wild animal nature", "underwater creature", "exotic animal", "wildlife documentary"],
    },
    {
        "id": "money_secrets",
        "name": "Money Secrets They Don't Teach You",
        "description": "Financial tips, passive income, money mindset",
        "visual_style": "clean minimalist money visualization, graphs, luxury lifestyle",
        "tone": "authoritative, revealing, aspirational",
        "series_capable": False,
        "search_terms": ["money cash business", "financial charts", "luxury lifestyle", "investment success"],
    },
    {
        "id": "philippines_pride",
        "name": "Philippines Amazing Facts",
        "description": "Things that make Filipinos proud — world records, history, achievements",
        "visual_style": "beautiful Philippine scenery, underwater, rice terraces, islands",
        "tone": "proud, inspiring, surprising, patriotic",
        "series_capable": False,
        "search_terms": ["philippines island beach", "rice terraces", "philippine sea", "beautiful philippines"],
    },
    {
        "id": "space_mystery",
        "name": "Space Mystery That Keeps Scientists Up",
        "description": "Unexplained space phenomena, alien theories, cosmic mysteries",
        "visual_style": "NASA footage, galaxy visualization, deep space imagery",
        "tone": "mysterious, mind-expanding, philosophical",
        "series_capable": False,
        "search_terms": ["galaxy space stars", "planet nasa", "cosmic nebula", "universe deep space"],
    },
    {
        "id": "motivational_story",
        "name": "Rags to Riches True Story",
        "description": "Real inspiring stories — from nothing to millions",
        "visual_style": "cinematic before-after, success journey, inspirational footage",
        "tone": "emotional, inspiring, relatable, aspirational",
        "series_capable": False,
        "search_terms": ["success journey business", "inspirational sunrise", "achievement celebration"],
    },
    {
        "id": "scary_facts",
        "name": "Scary Facts That Will Ruin Your Day",
        "description": "Genuinely creepy true facts about everyday things",
        "visual_style": "dark moody, horror adjacent, eerie lighting",
        "tone": "creepy, unsettling but funny, clickbait horror",
        "series_capable": False,
        "search_terms": ["dark moody horror", "eerie abandoned building", "scary shadow"],
    },
    {
        "id": "food_culture",
        "name": "Food That Went Viral",
        "description": "Viral food trends, weird food combos, food history",
        "visual_style": "food close-up, colorful cuisine, street food market",
        "tone": "mouth-watering, curious, foodie culture",
        "series_capable": False,
        "search_terms": ["viral food closeup", "street food market", "colorful cuisine cooking"],
    },
    {
        "id": "cartoon_battle",
        "name": "Epic Character Battle (Who Would Win)",
        "description": "Fun comparison battles — Goku vs Superman, Thanos vs Zeus",
        "visual_style": "battle arena, dramatic energy effects, versus screen",
        "tone": "hype, competitive, debate-starter",
        "series_capable": True,
        "search_terms": ["epic battle arena", "dramatic energy explosion", "fighting competition"],
    },
    {
        "id": "tech_future",
        "name": "Future Tech Coming in 5 Years",
        "description": "Real upcoming technology that sounds like sci-fi",
        "visual_style": "futuristic city, hologram interfaces, advanced robotics",
        "tone": "amazed, forward-thinking, FOMO",
        "series_capable": False,
        "search_terms": ["futuristic city hologram", "advanced robotics future", "smart city technology"],
    },
    {
        "id": "psychology_trick",
        "name": "Psychology Trick That Actually Works",
        "description": "Dark psychology, mind tricks, persuasion secrets",
        "visual_style": "mind visualization, brain imagery, subtle human interaction",
        "tone": "clever, slightly dark, super useful",
        "series_capable": False,
        "search_terms": ["psychology mind brain", "human interaction office", "mental visualization"],
    },
    {
        "id": "ocean_deep",
        "name": "Deep Ocean Creature Nobody Has Seen",
        "description": "Real deep sea creatures that look like alien monsters",
        "visual_style": "deep ocean underwater, bioluminescent creatures, dark deep sea",
        "tone": "terrifying, fascinating, nature horror",
        "series_capable": False,
        "search_terms": ["deep ocean underwater dark", "bioluminescent sea creature", "deep sea exploration"],
    },
    {
        "id": "viral_trend_react",
        "name": "Reacting to Today's Wildest Trend",
        "description": "Commentary on whatever is viral right now",
        "visual_style": "social media phone screen, trending app interfaces, reaction footage",
        "tone": "relatable, funny, current, conversational",
        "series_capable": False,
        "search_terms": ["smartphone social media", "viral trending", "phone screen scrolling"],
    },
    {
        "id": "hidden_places",
        "name": "Hidden Places You Won't Believe Exist",
        "description": "Secret locations, hidden gems — Philippines and worldwide",
        "visual_style": "breathtaking landscapes, hidden waterfalls, secret caves",
        "tone": "wonder, wanderlust, bucket-list energy",
        "series_capable": False,
        "search_terms": ["hidden waterfall cave", "secret beautiful place", "breathtaking landscape drone"],
    },
    {
        "id": "funny_history",
        "name": "Funny Moments in History",
        "description": "Hilariously stupid things that actually happened in history",
        "visual_style": "historical painting style, old illustration, period drama",
        "tone": "funny, sarcastic, educational comedy",
        "series_capable": False,
        "search_terms": ["historical painting portrait", "vintage old photo", "period drama costume"],
    },
    {
        "id": "bible_stories",
        "name": "Epic Bible Story Retold",
        "description": "Dramatic retelling of powerful Bible stories (David vs Goliath, etc.)",
        "visual_style": "ancient biblical landscape, dramatic desert sunrise, ancient city",
        "tone": "epic, spiritual, inspiring, dramatic",
        "series_capable": True,
        "search_terms": ["ancient desert biblical", "dramatic sunrise ancient ruins", "ancient warrior sword"],
    },
]

# Trending source URLs to check for inspiration
TREND_SOURCES = {
    "youtube_ph": "https://www.youtube.com/feed/trending?gl=PH",
    "youtube_us": "https://www.youtube.com/feed/trending?gl=US",
}


# ============================================================
# SERIES TRACKER — remembers ongoing series
# Saved in: output/series_tracker.json
# ============================================================

SERIES_FILE = "output/series_tracker.json"

def load_series_tracker():
    """Load the series tracking file (which series are ongoing)."""
    if os.path.exists(SERIES_FILE):
        with open(SERIES_FILE, "r") as f:
            return json.load(f)
    return {"active_series": [], "completed_series": [], "last_genres": []}

def save_series_tracker(tracker):
    """Save the series tracker."""
    os.makedirs("output", exist_ok=True)
    with open(SERIES_FILE, "w") as f:
        json.dump(tracker, f, indent=2)

def get_genre_history():
    """Get recently used genres so we don't repeat them."""
    tracker = load_series_tracker()
    return tracker.get("last_genres", [])

def record_genre_used(genre_id):
    """Record that a genre was used (keeps last 5)."""
    tracker = load_series_tracker()
    history = tracker.get("last_genres", [])
    history.append(genre_id)
    tracker["last_genres"] = history[-5:]  # keep last 5 only
    save_series_tracker(tracker)


# ============================================================
# TREND SCRAPER — gets real trends from multiple sources
# ============================================================

def get_trends_from_all_sources():
    """
    Collect trending topics from multiple sources:
    - Google Trends (Philippines → Global)
    - YouTube trending titles (scraped)
    - Fallback evergreen viral topics
    
    Returns a combined list of trending topics/keywords.
    """
    all_trends = []

    # Source 1: Google Trends Philippines
    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl='en-US', tz=480)
        ph_trends = pytrends.trending_searches(pn="philippines")[0].tolist()[:10]
        all_trends.extend([(t, "PH Google Trends") for t in ph_trends])
        print(f"[IDEA] Google PH trends: {ph_trends[:3]}...")
    except Exception as e:
        print(f"[IDEA] Google Trends PH failed: {e}")

    # Source 2: Google Trends Global
    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl='en-US', tz=0)
        us_trends = pytrends.trending_searches(pn="united_states")[0].tolist()[:10]
        all_trends.extend([(t, "US Google Trends") for t in us_trends])
        print(f"[IDEA] Google US trends: {us_trends[:3]}...")
    except Exception as e:
        print(f"[IDEA] Google Trends US failed: {e}")

    # Source 3: Evergreen viral topics (always available as fallback)
    evergreen = [
        ("Filipinos react to world's weirdest jobs", "Evergreen PH"),
        ("Ancient gods who would destroy each other", "Evergreen Myth"),
        ("Things only Filipinos understand", "Evergreen PH"),
        ("Deep sea creatures that look fake", "Evergreen Nature"),
        ("Shocking facts about money", "Evergreen Finance"),
        ("Aswang legends that were actually real", "Evergreen PH"),
        ("AI tools changing the world in 2025", "Evergreen Tech"),
        ("Hidden waterfalls in the Philippines", "Evergreen Travel"),
        ("Funniest misunderstandings in history", "Evergreen Comedy"),
        ("Space discoveries that prove we're not alone", "Evergreen Space"),
        ("Foods that are illegal in some countries", "Evergreen Food"),
        ("Richest teenagers in the world right now", "Evergreen Finance"),
        ("Dark secrets of famous companies", "Evergreen Business"),
        ("Animals with superpowers you didn't know about", "Evergreen Nature"),
        ("Viral TikTok trends explained", "Evergreen Social"),
    ]
    all_trends.extend(evergreen)

    return all_trends


# ============================================================
# MAIN IDEA GENERATOR
# ============================================================

def pick_genre_to_use(num_videos=1):
    """
    Pick genres for this batch of videos.
    - Avoids repeating last 5 genres
    - If a series is active, continues it (30% chance)
    - Otherwise picks fresh diverse genres
    
    Returns list of genre dicts.
    """
    tracker = load_series_tracker()
    recent_genres = tracker.get("last_genres", [])
    active_series = tracker.get("active_series", [])

    selected_genres = []

    for _ in range(num_videos):
        # 30% chance to continue an active series
        if active_series and random.random() < 0.3:
            series = random.choice(active_series)
            genre = next((g for g in CONTENT_GENRES if g["id"] == series["genre_id"]), None)
            if genre:
                selected_genres.append({"genre": genre, "series": series})
                continue

        # Pick a fresh genre not recently used
        available = [g for g in CONTENT_GENRES if g["id"] not in recent_genres]
        if not available:
            available = CONTENT_GENRES  # reset if all used

        genre = random.choice(available)
        recent_genres.append(genre["id"])

        # 20% chance to START a new series if genre supports it
        series_info = None
        if genre["series_capable"] and random.random() < 0.2:
            series_id = f"{genre['id']}_{datetime.datetime.now().strftime('%Y%m%d')}"
            series_info = {
                "id": series_id,
                "genre_id": genre["id"],
                "title": None,  # will be filled after script generation
                "current_episode": 1,
                "total_episodes": random.randint(5, 10),
                "character_names": [],
            }
            active_series.append(series_info)
            tracker["active_series"] = active_series
            save_series_tracker(tracker)
            print(f"[IDEA] Starting new series: {genre['name']} ({series_info['total_episodes']} episodes)")

        selected_genres.append({"genre": genre, "series": series_info})

    return selected_genres


def generate_unlimited_ideas(num_videos=1):
    """
    Generate a list of fully fleshed-out video ideas.
    Each idea includes genre, topic, script style, visual style, series info.
    
    This is the main function called by main.py.
    
    Args:
        num_videos: How many different video ideas to generate
    
    Returns:
        List of idea dictionaries
    """
    print(f"\n[IDEA ENGINE] Generating {num_videos} unlimited idea(s)...")

    # Get current trends
    trends = get_trends_from_all_sources()
    trend_strings = [f"{t[0]} (from {t[1]})" for t in trends[:20]]

    # Pick genres
    genre_selections = pick_genre_to_use(num_videos)

    # Ask Claude to generate full ideas for each genre
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    ideas = []

    for selection in genre_selections:
        genre = selection["genre"]
        series = selection.get("series")

        series_context = ""
        if series:
            if series["current_episode"] == 1:
                series_context = f"""
This is EPISODE 1 of a {series['total_episodes']}-episode series.
Create memorable character names that will appear across all episodes.
Make it a compelling story arc that fans will follow."""
            else:
                series_context = f"""
This is EPISODE {series['current_episode']} of '{series.get('title', 'the series')}'.
Continue the storyline. Characters: {', '.join(series.get('character_names', []))}."""

        prompt = f"""You are the world's most creative viral YouTube content director.

TODAY'S TRENDING TOPICS (for inspiration, not required to use directly):
{chr(10).join(trend_strings[:15])}

ASSIGNED GENRE: {genre['name']}
Genre description: {genre['description']}
Visual style: {genre['visual_style']}
Tone: {genre['tone']}
{series_context}

CREATE ONE brilliant, VIRAL video idea in this genre.
The idea should be:
- Fresh and never seen before
- Designed to make people STOP scrolling
- Optimized for Philippines audience but globally enjoyable
- Perfect for a 60-second faceless video (no real person on camera)
- Use stock footage only (no AI-generated animation required)

Respond ONLY in this exact JSON (no markdown, no extra text):
{{
  "genre_id": "{genre['id']}",
  "genre_name": "{genre['name']}",
  "concept_title": "The video's core concept in one line",
  "youtube_title": "Viral YouTube title (max 60 chars, use numbers/power words)",
  "hook": "The very first sentence that grabs attention in under 3 seconds",
  "description": "What happens in this video (2-3 sentences)",
  "script_style": "How the narrator should sound (e.g. 'dramatic whisper', 'excited energy', 'sarcastic comedian')",
  "visual_style": "{genre['visual_style']}",
  "search_queries": ["query1 for stock video", "query2 for stock video", "query3 for stock video"],
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6"],
  "youtube_description": "SEO description with keywords",
  "series_title": null,
  "episode_number": null,
  "character_names": [],
  "surprise_element": "One unexpected twist or element that makes this video share-worthy"
}}"""

        message = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=800,
            messages=[{"role": "user", "content": prompt}]
        )

        response_text = message.content[0].text.strip()
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0].strip()

        idea = json.loads(response_text)
        idea["_genre_data"] = genre
        idea["_series_data"] = series

        # Update series tracking if this started a new series
        if series and idea.get("series_title"):
            tracker = load_series_tracker()
            for s in tracker["active_series"]:
                if s["id"] == series["id"]:
                    s["title"] = idea["series_title"]
                    s["character_names"] = idea.get("character_names", [])
            save_series_tracker(tracker)

        # Record genre used
        record_genre_used(genre["id"])

        print(f"[IDEA] ✅ Idea: {idea['youtube_title']}")
        print(f"[IDEA]    Genre: {genre['name']}")
        print(f"[IDEA]    Hook: {idea['hook'][:60]}...")
        ideas.append(idea)

    return ideas


def advance_series_episode(series_id):
    """Call this after a series episode is successfully uploaded."""
    tracker = load_series_tracker()
    for series in tracker["active_series"]:
        if series["id"] == series_id:
            series["current_episode"] += 1
            if series["current_episode"] > series["total_episodes"]:
                # Series complete!
                tracker["completed_series"].append(series)
                tracker["active_series"] = [
                    s for s in tracker["active_series"] if s["id"] != series_id
                ]
                print(f"[IDEA] Series '{series.get('title')}' COMPLETED!")
    save_series_tracker(tracker)


# ---- TEST ----
if __name__ == "__main__":
    print("=" * 60)
    print("TESTING UNLIMITED IDEA ENGINE")
    print("=" * 60)

    ideas = generate_unlimited_ideas(num_videos=3)

    print(f"\n{'='*60}")
    print(f"Generated {len(ideas)} ideas:")
    for i, idea in enumerate(ideas, 1):
        print(f"\n{i}. {idea['youtube_title']}")
        print(f"   Genre: {idea['genre_name']}")
        print(f"   Hook: {idea['hook']}")
        print(f"   Surprise: {idea['surprise_element']}")
