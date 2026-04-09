"""
caption_engine.py
=================
Word-by-word synced captions with art-style-specific highlight color.
The active word is highlighted in the style's accent color.
"""

import os
import re
import math
import textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    from PIL import Image as _I
    if not hasattr(_I, 'ANTIALIAS'):
        _I.ANTIALIAS = _I.LANCZOS
except Exception:
    pass


def load_font(size, bold=True):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/Arial_Bold.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def estimate_word_timings(narration_text, total_duration_seconds):
    text   = re.sub(r'\s+', ' ', narration_text).strip()
    words  = text.split()
    if not words:
        return []

    weights          = [max(len(w), 2) + 1.5 for w in words]
    total_weight     = sum(weights)
    usable_duration  = total_duration_seconds * 0.95
    start_offset     = total_duration_seconds * 0.02

    timings      = []
    current_time = start_offset
    for word, weight in zip(words, weights):
        word_duration = (weight / total_weight) * usable_duration
        timings.append((word, current_time, current_time + word_duration))
        current_time += word_duration
    return timings


def build_caption_image(words_in_line, active_word_idx, frame_width, frame_height,
                        font_size=None, landscape=True, highlight_color=None):
    """
    Build one caption frame. highlight_color = RGB tuple for active word.
    Defaults to yellow (255, 230, 0) if not specified.
    Font size auto-scales: larger for portrait (shorts) for viral legibility.
    """
    # Auto-size: portrait shorts need bigger text for mobile viewers
    if font_size is None:
        font_size = 64 if landscape else 76

    img   = Image.new("RGBA", (frame_width, frame_height), (0, 0, 0, 0))
    draw  = ImageDraw.Draw(img)
    font  = load_font(font_size, bold=True)
    padding = 22

    total_width = 0
    word_widths = []
    for w in words_in_line:
        bbox = draw.textbbox((0, 0), w, font=font)
        ww   = bbox[2] - bbox[0]
        word_widths.append(ww)
        total_width += ww + padding
    total_width -= padding

    start_x  = (frame_width - total_width) // 2
    v_ratio  = 0.72 if landscape else 0.60
    y        = int(frame_height * v_ratio)

    # Pill background — higher opacity for better legibility on busy footage
    pill_pad_x, pill_pad_y = 30, 16
    pill_img  = Image.new("RGBA", (frame_width, frame_height), (0, 0, 0, 0))
    pill_draw = ImageDraw.Draw(pill_img)
    pill_draw.rounded_rectangle(
        [start_x - pill_pad_x, y - pill_pad_y,
         start_x + total_width + pill_pad_x, y + font_size + pill_pad_y],
        radius=20,
        fill=(0, 0, 0, 190)
    )
    img  = Image.alpha_composite(img, pill_img)
    draw = ImageDraw.Draw(img)

    # Active word color from art style (default yellow)
    hc = highlight_color if highlight_color else (255, 230, 0)

    x = start_x
    for i, (word, ww) in enumerate(zip(words_in_line, word_widths)):
        if i == active_word_idx:
            color = (hc[0], hc[1], hc[2], 255)
            # Thicker stroke on active word for pop-out effect
            for ox, oy in [(-3,-3),(3,-3),(-3,3),(3,3),(-3,0),(3,0),(0,-3),(0,3)]:
                draw.text((x+ox, y+oy), word, font=font, fill=(0, 0, 0, 230))
            draw.text((x, y), word, font=font, fill=color)
        elif i < active_word_idx:
            draw.text((x, y), word, font=font, fill=(255, 255, 255, 220))
        else:
            draw.text((x, y), word, font=font, fill=(170, 170, 170, 150))
        x += ww + padding

    return img


def generate_caption_clips(narration_text, total_duration, frame_width, frame_height,
                            fps=24, landscape=True, words_per_line=5, highlight_color=None):
    timings      = estimate_word_timings(narration_text, total_duration)
    if not timings:
        return []

    caption_frames = []
    words          = [t[0] for t in timings]
    total_words    = len(words)

    for i, (word, start_t, end_t) in enumerate(timings):
        half      = words_per_line // 2
        win_start = max(0, i - half)
        win_end   = min(total_words, win_start + words_per_line)
        win_start = max(0, win_end - words_per_line)

        window_words      = words[win_start:win_end]
        active_in_window  = i - win_start

        img = build_caption_image(
            words_in_line=window_words,
            active_word_idx=active_in_window,
            frame_width=frame_width,
            frame_height=frame_height,
            landscape=landscape,
            highlight_color=highlight_color
        )
        caption_frames.append((start_t, img))

    return caption_frames


def attach_captions_to_clip(base_clip, narration_text, landscape=True, highlight_color=None):
    """Composite word-by-word captions onto a MoviePy clip."""
    from moviepy.editor import ImageClip, CompositeVideoClip

    w        = base_clip.w
    h        = base_clip.h
    duration = base_clip.duration

    print("[CAPTION] Generating word-by-word captions...")
    caption_frames = generate_caption_clips(
        narration_text=narration_text,
        total_duration=duration,
        frame_width=w,
        frame_height=h,
        landscape=landscape,
        highlight_color=highlight_color
    )

    if not caption_frames:
        return base_clip

    caption_clips = []
    frames_list   = list(caption_frames)

    for idx, (start_t, pil_img) in enumerate(frames_list):
        end_t        = frames_list[idx + 1][0] if idx + 1 < len(frames_list) else duration
        seg_duration = max(end_t - start_t, 0.05)

        arr       = np.array(pil_img)
        cap_clip  = (ImageClip(arr, ismask=False)
                     .set_start(start_t)
                     .set_duration(seg_duration))
        caption_clips.append(cap_clip)

    print(f"[CAPTION] Added {len(caption_clips)} caption segments")
    return CompositeVideoClip([base_clip] + caption_clips)


if __name__ == "__main__":
    print("Testing caption engine...")
    timings = estimate_word_timings("Hello world this is a test", 6.0)
    print(f"Word timings: {timings}")
