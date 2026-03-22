"""
video_builder.py
================
Assembles the final video from:
- Stock video clips (one per scene)
- AI voiceover audio (MP3)
- On-screen text / captions
- Thumbnail image

Produces two versions:
  - Landscape 1280x720 (YouTube + Facebook)
  - Portrait 720x1280 (TikTok)
"""

import os
import textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---- COMPATIBILITY FIX ----
# Pillow 10+ removed Image.ANTIALIAS — MoviePy 1.0.3 still uses it.
# This line adds it back so MoviePy works correctly.
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS
# Pillow 10+ removed Image.ANTIALIAS — this patch restores it so
# older libraries (like moviepy) still work without crashing.
import PIL
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

from moviepy.editor import (
    VideoFileClip, AudioFileClip, CompositeVideoClip,
    concatenate_videoclips, ColorClip, ImageClip
)
import config

# Fix for newer Pillow versions that removed ANTIALIAS
try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = Image.LANCZOS


def create_text_overlay(text, video_width, video_height, font_size=55):
    """
    Create a text overlay image with the on-screen caption.
    White text with black shadow, placed near the bottom.
    """
    img = Image.new("RGBA", (video_width, video_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    max_chars = 28 if video_width > 900 else 18
    lines = textwrap.wrap(text, width=max_chars)
    text_block = "\n".join(lines)

    # Try to load a bold system font
    font = None
    font_paths = [
        "C:/Windows/Fonts/arialbd.ttf",          # Windows
        "C:/Windows/Fonts/Arial_Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",    # macOS
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                font = ImageFont.truetype(fp, font_size)
                break
            except Exception:
                continue

    if font is None:
        font = ImageFont.load_default()

    bbox = draw.multiline_textbbox((0, 0), text_block, font=font, align="center")
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    x = (video_width - text_w) // 2
    y = video_height - text_h - 80

    # Shadow
    for ox, oy in [(3, 3), (-3, -3), (3, -3), (-3, 3)]:
        draw.multiline_text((x + ox, y + oy), text_block, font=font,
                            fill=(0, 0, 0, 210), align="center")
    # Main white text
    draw.multiline_text((x, y), text_block, font=font,
                        fill=(255, 255, 255, 255), align="center")
    return img


def prepare_clip_for_scene(video_path, target_duration, target_width, target_height):
    """
    Load a stock video clip, resize + crop to target dimensions,
    loop or trim to exact duration, strip original audio.
    """
    try:
        clip = VideoFileClip(video_path, target_resolution=(target_height, target_width))

        clip_ratio = clip.w / clip.h
        target_ratio = target_width / target_height

        if clip_ratio > target_ratio:
            new_h = target_height
            new_w = int(new_h * clip_ratio)
        else:
            new_w = target_width
            new_h = int(new_w / clip_ratio)

        clip = clip.resize((new_w, new_h))

        clip = clip.crop(
            x_center=new_w // 2,
            y_center=new_h // 2,
            width=target_width,
            height=target_height
        )

        # Loop if shorter than needed
        if clip.duration < target_duration:
            repeats = int(target_duration / clip.duration) + 1
            clip = concatenate_videoclips([clip] * repeats)

        clip = clip.subclip(0, target_duration)
        clip = clip.without_audio()
        return clip

    except Exception as e:
        print(f"[VIDEO] Error loading clip {video_path}: {e}")
        # Return a plain dark fallback clip
        return ColorClip(
            size=(target_width, target_height),
            color=(20, 20, 20),
            duration=target_duration
        )


def build_video(script, scene_videos, audio_path, output_name, for_tiktok=False):
    """
    Build the complete video: stock clips + voiceover + on-screen text.
    """
    if for_tiktok:
        width, height = config.TIKTOK_WIDTH, config.TIKTOK_HEIGHT
        platform = "TikTok"
    else:
        width, height = config.YOUTUBE_WIDTH, config.YOUTUBE_HEIGHT
        platform = "YouTube/Facebook"

    print(f"[VIDEO] Building {platform} video ({width}x{height})...")
    os.makedirs(config.VIDEOS_DIR, exist_ok=True)

    audio = AudioFileClip(audio_path)
    total_duration = audio.duration
    total_script_duration = sum(s['duration_seconds'] for s in script['scenes'])

    all_clips = []

    for scene in script['scenes']:
        scene_num = scene['scene_number']
        scene_duration = (scene['duration_seconds'] / total_script_duration) * total_duration

        print(f"[VIDEO] Processing scene {scene_num}: {scene['scene_name']} ({scene_duration:.1f}s)")

        video_path = scene_videos.get(scene_num)

        if video_path and os.path.exists(video_path):
            clip = prepare_clip_for_scene(video_path, scene_duration, width, height)
        else:
            clip = ColorClip(size=(width, height), color=(20, 20, 20), duration=scene_duration)

        on_screen = scene.get('on_screen_text', '')
        if on_screen:
            try:
                text_img = create_text_overlay(on_screen, width, height)
                text_array = np.array(text_img)
                text_clip = ImageClip(text_array, ismask=False).set_duration(scene_duration)
                composite = CompositeVideoClip([clip, text_clip])
            except Exception as e:
                print(f"[VIDEO] Text overlay failed for scene {scene_num}: {e}")
                composite = clip
        else:
            composite = clip

        all_clips.append(composite)

    print("[VIDEO] Combining all scenes...")
    final_video = concatenate_videoclips(all_clips, method="compose")

    print("[VIDEO] Adding voiceover...")
    final_video = final_video.set_audio(audio)

    suffix = "_tiktok" if for_tiktok else "_youtube"
    output_path = os.path.join(config.VIDEOS_DIR, f"{output_name}{suffix}.mp4")

    print(f"[VIDEO] Exporting to {output_path} ...")
    final_video.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        fps=24,
        preset="ultrafast",   # Faster export, uses less RAM
        verbose=False,
        logger=None
    )

    final_video.close()
    audio.close()

    print(f"[VIDEO] Done! Saved: {output_path}")
    return output_path


def create_thumbnail(title, output_name):
    """
    Create a YouTube thumbnail (1280x720).
    """
    width, height = 1280, 720
    img = Image.new("RGB", (width, height), color=(15, 15, 35))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, width - 40, height - 40], fill=(25, 25, 55))

    font_large = None
    font_paths = [
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                font_large = ImageFont.truetype(fp, 75)
                break
            except Exception:
                continue
    if font_large is None:
        font_large = ImageFont.load_default()

    lines = textwrap.wrap(title, width=20)
    y_pos = height // 2 - len(lines) * 50

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font_large)
        text_w = bbox[2] - bbox[0]
        x_pos = (width - text_w) // 2
        draw.text((x_pos + 4, y_pos + 4), line, font=font_large, fill=(0, 0, 0))
        draw.text((x_pos, y_pos), line, font=font_large, fill=(255, 220, 50))
        y_pos += 100

    os.makedirs(config.THUMBNAILS_DIR, exist_ok=True)
    thumb_path = os.path.join(config.THUMBNAILS_DIR, f"{output_name}_thumbnail.png")
    img.save(thumb_path)
    print(f"[VIDEO] Thumbnail saved: {thumb_path}")
    return thumb_path
