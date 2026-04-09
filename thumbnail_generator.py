"""
thumbnail_generator.py
======================
Creates viral-style YouTube thumbnails with:
- Stock photo/video frame as background
- Bold high-contrast title text
- Colored accent bar (genre-specific color)
- Semi-transparent text background for readability
- Auto color scheme per genre

Replaces the plain dark rectangle thumbnails.
Output: 1280x720 PNG (YouTube standard)
"""

import os
import re
import textwrap
import requests
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import config

try:
    if not hasattr(Image, 'ANTIALIAS'):
        Image.ANTIALIAS = Image.LANCZOS
except Exception:
    pass


# ── COLOR SCHEMES per genre ────────────────────────────────────────────────────
# Each scheme: (accent_color, text_color, bg_overlay_color, bg_overlay_alpha)
GENRE_COLORS = {
    "funny_cartoon":     ((255, 200, 0),   (255, 255, 255), (30, 10, 80),  180),
    "greek_gods":        ((200, 160, 30),  (255, 240, 180), (10, 5, 40),   200),
    "filipino_folklore": ((180, 30, 30),   (255, 220, 180), (20, 5, 5),    190),
    "life_hacks":        ((0, 200, 120),   (255, 255, 255), (0, 30, 20),   170),
    "ai_mind_blow":      ((0, 180, 255),   (255, 255, 255), (0, 10, 40),   185),
    "satisfying":        ((200, 100, 255), (255, 255, 255), (20, 0, 40),   175),
    "dark_history":      ((220, 50, 50),   (255, 255, 255), (10, 0, 0),    210),
    "animal_facts":      ((50, 180, 50),   (255, 255, 255), (0, 20, 0),    175),
    "money_secrets":     ((255, 215, 0),   (20, 20, 20),   (255, 240, 200), 200),
    "philippines_pride": ((0, 80, 200),    (255, 255, 255), (0, 0, 60),    185),
    "space_mystery":     ((80, 0, 200),    (200, 200, 255), (0, 0, 20),    210),
    "motivational":      ((255, 120, 0),   (255, 255, 255), (40, 10, 0),   185),
    "scary_facts":       ((200, 0, 0),     (255, 50, 50),  (5, 0, 0),      215),
    "food_culture":      ((255, 100, 0),   (255, 255, 255), (40, 10, 0),   170),
    "cartoon_battle":    ((200, 50, 255),  (255, 255, 0),  (20, 0, 40),    190),
    "tech_future":       ((0, 200, 255),   (255, 255, 255), (0, 10, 30),   185),
    "psychology_trick":  ((150, 0, 200),   (255, 255, 255), (20, 0, 30),   195),
    "ocean_deep":        ((0, 50, 180),    (150, 220, 255), (0, 5, 40),    210),
    "viral_trend_react": ((255, 30, 100),  (255, 255, 255), (40, 0, 20),   175),
    "hidden_places":     ((0, 180, 120),   (255, 255, 255), (0, 30, 20),   170),
    "funny_history":     ((255, 160, 0),   (255, 255, 255), (30, 10, 0),   180),
    "bible_stories":     ((200, 160, 50),  (255, 240, 200), (20, 10, 0),   195),
    "default":           ((255, 50, 50),   (255, 255, 255), (20, 0, 0),    185),
}


# ── FONT LOADER ────────────────────────────────────────────────────────────────

def load_font(size):
    candidates = [
        "C:/Windows/Fonts/impact.ttf",          # Impact — classic YouTube style
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


# ── FETCH THUMBNAIL BACKGROUND FROM PEXELS ────────────────────────────────────

def fetch_thumbnail_bg(search_query, width=1280, height=720):
    """
    Download a high-quality landscape photo from Pexels to use as thumbnail bg.

    Args:
        search_query: What to search for (from idea's search_queries)
        width, height: Target dimensions

    Returns:
        PIL Image (RGB) or None if download fails
    """
    if not config.PEXELS_API_KEY:
        return None

    try:
        headers = {"Authorization": config.PEXELS_API_KEY}
        resp = requests.get(
            "https://api.pexels.com/v1/search",
            headers=headers,
            params={"query": search_query, "per_page": 8,
                    "orientation": "landscape", "size": "large"},
            timeout=15
        )

        if resp.status_code != 200:
            return None

        photos = resp.json().get("photos", [])
        if not photos:
            return None

        # Pick a random one from top results for variety
        photo = random.choice(photos[:5])
        img_url = photo["src"].get("large2x") or photo["src"].get("large")

        img_resp = requests.get(img_url, timeout=30)
        if img_resp.status_code != 200:
            return None

        from io import BytesIO
        img = Image.open(BytesIO(img_resp.content)).convert("RGB")

        # Crop to target aspect ratio
        target_ratio = width / height
        img_ratio = img.width / img.height

        if img_ratio > target_ratio:
            new_w = int(img.height * target_ratio)
            left = (img.width - new_w) // 2
            img = img.crop((left, 0, left + new_w, img.height))
        else:
            new_h = int(img.width / target_ratio)
            top = (img.height - new_h) // 2
            img = img.crop((0, top, img.width, top + new_h))

        img = img.resize((width, height), Image.LANCZOS)
        return img

    except Exception as e:
        print(f"[THUMBNAIL] Background fetch failed: {e}")
        return None


# ── CORE THUMBNAIL BUILDER ─────────────────────────────────────────────────────

def create_viral_thumbnail(title, genre_id, search_query, output_name,
                            width=1280, height=720):
    """
    Build a viral-style YouTube thumbnail.

    Layers:
    1. Stock photo background (from Pexels)
    2. Dark gradient overlay (bottom 40%) for text legibility
    3. Colored accent bar at the top (genre color)
    4. Bold title text with shadow
    5. Small channel watermark bottom-right

    Args:
        title: Thumbnail headline text (short, punchy)
        genre_id: Used to pick color scheme
        search_query: Pexels search query for background image
        output_name: Base filename
        width, height: Output dimensions

    Returns:
        Path to saved PNG file
    """
    scheme = GENRE_COLORS.get(genre_id, GENRE_COLORS["default"])
    accent_color, text_color, overlay_color, overlay_alpha = scheme

    os.makedirs(config.THUMBNAILS_DIR, exist_ok=True)

    # ── Layer 1: Background ─────────────────────────────────────────────────
    bg = fetch_thumbnail_bg(search_query, width, height)

    if bg is None:
        # Fallback: gradient background
        bg = Image.new("RGB", (width, height), overlay_color)
        draw_bg = ImageDraw.Draw(bg)
        # Simple two-tone gradient simulation
        for i in range(height):
            ratio = i / height
            r = int(overlay_color[0] * (1 - ratio * 0.7))
            g = int(overlay_color[1] * (1 - ratio * 0.7))
            b = int(overlay_color[2] * (1 - ratio * 0.5))
            draw_bg.line([(0, i), (width, i)], fill=(r, g, b))

    # ── Layer 2: Darken the background for text contrast ────────────────────
    enhancer = ImageEnhance.Brightness(bg)
    bg = enhancer.enhance(0.55)

    # Apply slight blur for cinematic feel
    bg = bg.filter(ImageFilter.GaussianBlur(radius=1.5))

    # ── Layer 3: Bottom gradient overlay ────────────────────────────────────
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw_ov = ImageDraw.Draw(overlay)

    # Gradient from transparent at top to semi-dark at bottom
    grad_start = int(height * 0.35)
    for y in range(grad_start, height):
        progress = (y - grad_start) / (height - grad_start)
        alpha = int(progress * 200)
        draw_ov.line([(0, y), (width, y)], fill=(0, 0, 0, alpha))

    bg_rgba = bg.convert("RGBA")
    bg_rgba = Image.alpha_composite(bg_rgba, overlay)
    bg = bg_rgba.convert("RGB")

    # ── Layer 4: Accent bar at top ───────────────────────────────────────────
    canvas = bg.copy()
    draw = ImageDraw.Draw(canvas)

    bar_height = 12
    draw.rectangle([0, 0, width, bar_height], fill=accent_color)

    # ── Layer 5: Title text ──────────────────────────────────────────────────
    # Clean title for display (remove emojis that PIL can't render)
    clean_title = title.encode("ascii", "ignore").decode("ascii")
    clean_title = re.sub(r'\s+', ' ', clean_title).strip()

    # Font sizes: try big first, shrink if needed
    for font_size in [95, 80, 68, 56]:
        font = load_font(font_size)
        lines = textwrap.wrap(clean_title, width=22 if font_size > 70 else 26)
        if len(lines) <= 3:
            break

    line_height = int(font_size * 1.25)
    total_text_h = len(lines) * line_height

    # Position: vertically centered in bottom 60% of image
    text_area_top = int(height * 0.30)
    text_y = text_area_top + (height - text_area_top - total_text_h) // 2

    # Draw each line
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        lw = bbox[2] - bbox[0]
        lh = bbox[3] - bbox[1]
        lx = (width - lw) // 2

        # Thick black outline (5-direction shadow for pop)
        for ox in range(-4, 5, 2):
            for oy in range(-4, 5, 2):
                if ox != 0 or oy != 0:
                    draw.text((lx + ox, text_y + oy), line, font=font,
                              fill=(0, 0, 0, 220))

        # Main text
        draw.text((lx, text_y), line, font=font, fill=text_color)
        text_y += line_height

    # ── Layer 6: Colored text highlight bar behind text ──────────────────────
    # Draw a thin accent line under the title
    accent_y = text_y + 8
    draw.rectangle([width // 4, accent_y, 3 * width // 4, accent_y + 5],
                   fill=accent_color)

    # ── Save ─────────────────────────────────────────────────────────────────
    output_path = os.path.join(config.THUMBNAILS_DIR,
                               f"{output_name}_thumbnail.png")
    canvas.save(output_path, "PNG", optimize=True)
    print(f"[THUMBNAIL] Saved: {output_path}")
    return output_path


def create_shorts_thumbnail(title, genre_id, search_query, output_name):
    """
    Create a portrait (1080x1920) thumbnail for Shorts.
    Same logic, different dimensions.
    """
    return create_viral_thumbnail(
        title=title,
        genre_id=genre_id,
        search_query=search_query,
        output_name=f"{output_name}_shorts",
        width=1080,
        height=1920
    )


# ── TEST ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    sys.path.insert(0, ".")

    print("Testing thumbnail generator...")
    os.makedirs("output/thumbnails", exist_ok=True)

    path = create_viral_thumbnail(
        title="5 Pinoy Street Foods That Conquered The World",
        genre_id="philippines_pride",
        search_query="philippine street food market colorful",
        output_name="test_thumb"
    )
    print(f"\nThumbnail saved: {path}")
    print("Open the file to preview it!")
