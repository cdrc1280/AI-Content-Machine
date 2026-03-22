"""
shorts_builder.py
=================
Converts the landscape video into a vertical SHORT.

Two approaches:
1. REBUILD approach (best quality): Re-assemble scenes using portrait footage
2. CROP approach (fast): Smart-crop the landscape video to 9:16

Also adds:
- SHORTS-style animated captions (big text at center)
- Progress bar at top (common in viral shorts)
- Animated "Follow for more" end card

Output: 1080x1920 MP4 ready for YouTube Shorts, TikTok, Reels
"""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Fix Pillow / MoviePy compatibility
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS

from moviepy.editor import (
    VideoFileClip, AudioFileClip, CompositeVideoClip,
    TextClip, concatenate_videoclips, ColorClip, ImageClip
)
import config


def create_shorts_caption(text, width, height, font_size=72):
    """
    Create a SHORTS-style caption overlay.
    Big bold white text with black outline, centered in frame.
    This is the TikTok/Shorts style that gets high engagement.
    
    Args:
        text: Caption text
        width, height: Frame dimensions
        font_size: Text size (bigger than regular videos)
    
    Returns:
        PIL Image (RGBA) with caption
    """
    import textwrap

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Wrap text for portrait screen
    lines = textwrap.wrap(text, width=18)  # shorter wrap for portrait
    text_block = "\n".join(lines)

    try:
        import platform
        if platform.system() == "Windows":
            font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", font_size)
        elif platform.system() == "Darwin":
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
        else:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()

    bbox = draw.multiline_textbbox((0, 0), text_block, font=font, align="center")
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    # Center horizontally, 55% down vertically (TikTok sweet spot)
    x = (width - text_w) // 2
    y = int(height * 0.55)

    # Thick black outline (4 directions × 2 offsets)
    for ox in [-4, -3, -1, 0, 1, 3, 4]:
        for oy in [-4, -3, -1, 0, 1, 3, 4]:
            if ox != 0 or oy != 0:
                draw.multiline_text(
                    (x + ox, y + oy),
                    text_block,
                    font=font,
                    fill=(0, 0, 0, 255),
                    align="center"
                )

    # Main white text
    draw.multiline_text(
        (x, y),
        text_block,
        font=font,
        fill=(255, 255, 255, 255),
        align="center"
    )

    return img


def create_progress_bar(progress_ratio, width, height=8):
    """
    Create a thin progress bar (like YouTube Shorts loading bar).
    progress_ratio: 0.0 to 1.0
    """
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background bar (semi-transparent white)
    draw.rectangle([0, 0, width, height], fill=(255, 255, 255, 80))

    # Progress fill (bright white)
    filled_width = int(width * progress_ratio)
    if filled_width > 0:
        draw.rectangle([0, 0, filled_width, height], fill=(255, 255, 255, 220))

    return img


def build_shorts_video(script, scene_videos, audio_path, output_name):
    """
    Build a YouTube Shorts / TikTok / Reels vertical video.
    
    Uses the SHORTS scenes from the script (3 scenes, 30 seconds).
    
    Args:
        script: Full script dict (uses script['shorts'] section)
        scene_videos: Dict of {scene_num: portrait_video_path}
        audio_path: Path to the shorts narration MP3
        output_name: Base filename
    
    Returns:
        Path to the finished shorts video
    """
    width = config.TIKTOK_WIDTH    # 1080
    height = config.TIKTOK_HEIGHT  # 1920

    print(f"[SHORTS] Building vertical shorts video ({width}x{height})...")

    os.makedirs(config.VIDEOS_DIR, exist_ok=True)

    # Load audio
    audio = AudioFileClip(audio_path)
    total_duration = audio.duration

    shorts_scenes = script["shorts"]["scenes"]
    total_script_duration = sum(s["duration_seconds"] for s in shorts_scenes)

    all_clips = []
    current_time = 0
    total_time = 0

    for i, scene in enumerate(shorts_scenes):
        scene_num = scene["scene_number"]

        # Scale duration to actual audio length
        scene_duration = (scene["duration_seconds"] / total_script_duration) * total_duration

        print(f"[SHORTS] Scene {scene_num}: {scene['scene_name']} ({scene_duration:.1f}s)")

        # Load portrait video
        video_path = scene_videos.get(scene_num)

        if video_path and os.path.exists(video_path):
            try:
                clip = VideoFileClip(video_path)

                # Crop to portrait 9:16
                target_ratio = width / height
                clip_ratio = clip.w / clip.h

                if clip_ratio > target_ratio:
                    new_h = clip.h
                    new_w = int(clip.h * target_ratio)
                else:
                    new_w = clip.w
                    new_h = int(clip.w / target_ratio)

                clip = clip.crop(
                    x_center=clip.w // 2,
                    y_center=clip.h // 2,
                    width=new_w,
                    height=new_h
                )
                clip = clip.resize((width, height))

                # Loop if needed
                if clip.duration < scene_duration:
                    from moviepy.editor import concatenate_videoclips
                    repeats = int(scene_duration / clip.duration) + 1
                    clip = concatenate_videoclips([clip] * repeats)

                clip = clip.subclip(0, scene_duration).without_audio()

            except Exception as e:
                print(f"[SHORTS] Error loading clip: {e}")
                clip = ColorClip(size=(width, height), color=(10, 10, 10), duration=scene_duration)
        else:
            clip = ColorClip(size=(width, height), color=(10, 10, 10), duration=scene_duration)

        # Add SHORTS-style caption
        on_screen = scene.get("on_screen_text", "")
        if on_screen:
            caption_img = create_shorts_caption(on_screen, width, height)
            caption_array = np.array(caption_img)
            caption_clip = ImageClip(caption_array).set_duration(scene_duration)

            # Add progress bar
            progress_start = current_time / total_duration
            progress_end = (current_time + scene_duration) / total_duration

            # Simple static progress bar at midpoint of scene
            prog_img = create_progress_bar(
                (progress_start + progress_end) / 2, width, height=10
            )
            prog_array = np.array(prog_img)
            prog_clip = (ImageClip(prog_array)
                        .set_duration(scene_duration)
                        .set_position(("center", 30)))  # near top

            clip = CompositeVideoClip([clip, prog_clip, caption_clip])

        all_clips.append(clip)
        current_time += scene_duration

    # Concatenate all scenes
    print("[SHORTS] Combining scenes...")
    final_video = concatenate_videoclips(all_clips, method="compose")
    final_video = final_video.set_audio(audio)

    # Output path
    output_path = os.path.join(config.VIDEOS_DIR, f"{output_name}_shorts.mp4")

    print(f"[SHORTS] Exporting: {output_path}")
    final_video.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        fps=30,  # Shorts prefer 30fps
        verbose=False,
        logger=None
    )

    final_video.close()
    audio.close()

    print(f"[SHORTS] Done! {output_path}")
    return output_path


def create_shorts_thumbnail(title, output_name):
    """
    Create a thumbnail optimized for Shorts (1080x1920 portrait).
    """
    import textwrap
    width, height = 1080, 1920

    img = Image.new("RGB", (width, height), (10, 10, 30))
    draw = ImageDraw.Draw(img)

    # Gradient-like effect with rectangles
    draw.rectangle([0, 0, width, height // 2], fill=(20, 10, 50))
    draw.rectangle([0, height // 2, width, height], fill=(10, 5, 25))

    # Big title text in center
    try:
        import platform
        if platform.system() == "Windows":
            font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 90)
        elif platform.system() == "Darwin":
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 90)
        else:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 90)
    except Exception:
        font = ImageFont.load_default()

    lines = textwrap.wrap(title, width=14)
    y = height // 2 - len(lines) * 60

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        x = (width - tw) // 2

        draw.text((x + 3, y + 3), line, font=font, fill=(0, 0, 0))
        draw.text((x, y), line, font=font, fill=(255, 230, 50))
        y += 110

    # "#SHORTS" label at bottom
    try:
        small_font = ImageFont.truetype(
            "C:/Windows/Fonts/arialbd.ttf" if os.name == 'nt' else
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 50
        )
    except Exception:
        small_font = font

    shorts_text = "#SHORTS"
    bbox = draw.textbbox((0, 0), shorts_text, font=small_font)
    tw = bbox[2] - bbox[0]
    draw.text(((width - tw) // 2, height - 120), shorts_text, font=small_font, fill=(255, 100, 100))

    os.makedirs(config.THUMBNAILS_DIR, exist_ok=True)
    thumb_path = os.path.join(config.THUMBNAILS_DIR, f"{output_name}_shorts_thumb.png")
    img.save(thumb_path)
    print(f"[SHORTS] Thumbnail: {thumb_path}")
    return thumb_path
