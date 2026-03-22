"""
trend_finder.py
===============
Finds today's trending topics using Google Trends.
This tells us WHAT to make a video about.

How it works:
- Connects to Google Trends (free, no API key needed)
- Gets the top 20 trending searches today
- Uses Claude AI to pick the best topic for a YouTube video
- Returns the best topic + keywords + title suggestion
"""

import random
import time
from pytrends.request import TrendReq
import anthropic
import config


def get_trending_topics(country_code="PH", max_topics=10):
    """
    Fetch today's trending search topics from Google.
    
    Args:
        country_code: 2-letter country code. 
                      "PH" = Philippines, "US" = United States
        max_topics: How many topics to return
    
    Returns:
        List of trending topic strings
    """
    print(f"[TREND FINDER] Searching for trending topics in {country_code}...")
    
    try:
        # Connect to Google Trends
        pytrends = TrendReq(hl='en-US', tz=480)  # tz=480 = Philippines timezone
        
        # Get today's trending searches
        trending_df = pytrends.trending_searches(pn=country_code.lower())
        
        # Convert to a simple list
        topics = trending_df[0].tolist()[:max_topics]
        
        print(f"[TREND FINDER] Found {len(topics)} trending topics: {topics[:5]}...")
        return topics
        
    except Exception as e:
        print(f"[TREND FINDER] Google Trends failed ({e}). Using fallback topics...")
        
        # Fallback: if Google Trends is unavailable, use evergreen popular topics
        fallback_topics = [
            "how to make money online 2025",
            "AI tools that changed my life",
            "passive income ideas",
            "best phone tips and tricks",
            "life hacks everyone should know",
            "free apps that pay you money",
            "ChatGPT tricks most people don't know",
            "investment tips for beginners",
            "fitness transformation tips",
            "viral cooking hacks",
        ]
        random.shuffle(fallback_topics)
        return fallback_topics[:max_topics]


def pick_best_topic_for_youtube(trending_topics, channel_niche=""):
    """
    Uses Claude AI to analyze trending topics and pick the best one
    for a faceless YouTube video that will perform well.
    
    Args:
        trending_topics: List of trending topics
        channel_niche: Optional focus area for the channel
    
    Returns:
        Dictionary with: topic, title, description, tags, keywords
    """
    print("[TREND FINDER] Asking AI to pick the best topic...")
    
    # Create the Claude client
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    
    # Build the prompt
    niche_context = f"The channel focuses on: {channel_niche}" if channel_niche else "The channel covers random viral topics."
    
    prompt = f"""You are a viral YouTube content strategist. 
    
{niche_context}

Here are today's trending topics:
{chr(10).join(f'- {topic}' for topic in trending_topics)}

Pick the SINGLE BEST topic for a short faceless YouTube video (60 seconds) that:
1. Is trending RIGHT NOW (high search volume)
2. Works well as a "Top 5" or "How to" or "Did you know" style video
3. Is safe for all ages (no controversial content)
4. Can be made with stock footage (no need for a real person on camera)
5. Has strong monetization potential

Respond ONLY in this exact JSON format (no extra text):
{{
  "topic": "the chosen topic",
  "video_title": "Catchy YouTube title with numbers or power words (max 60 chars)",
  "description": "2-3 sentence video description with keywords for SEO",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "search_query": "short phrase to search for stock footage",
  "hook_question": "An attention-grabbing question to open the video"
}}"""

    # Call Claude API
    message = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}]
    )
    
    # Parse the JSON response
    import json
    response_text = message.content[0].text.strip()
    
    # Remove any markdown code blocks if Claude added them
    if "```json" in response_text:
        response_text = response_text.split("```json")[1].split("```")[0].strip()
    elif "```" in response_text:
        response_text = response_text.split("```")[1].split("```")[0].strip()
    
    topic_data = json.loads(response_text)
    
    print(f"[TREND FINDER] Selected topic: {topic_data['topic']}")
    print(f"[TREND FINDER] Video title: {topic_data['video_title']}")
    
    return topic_data


def find_todays_topic():
    """
    Main function: Get trending topics and pick the best one.
    This is what you call from main.py
    
    Returns:
        Dictionary with all info about today's chosen topic
    """
    # Step 1: Get trending topics (try Philippines first, fallback to US)
    topics = get_trending_topics(country_code="PH", max_topics=15)
    
    if not topics:
        topics = get_trending_topics(country_code="US", max_topics=15)
    
    # Step 2: Let AI pick the best one for YouTube
    topic_data = pick_best_topic_for_youtube(
        trending_topics=topics,
        channel_niche=config.CHANNEL_NICHE
    )
    
    return topic_data


# ---- TEST: Run this file directly to test it ----
if __name__ == "__main__":
    print("=" * 50)
    print("TESTING TREND FINDER")
    print("=" * 50)
    
    result = find_todays_topic()
    print("\nResult:")
    import json
    print(json.dumps(result, indent=2))
