"""
video_builder.py  (v4 — art style + cinematic effects)
=======================================================
Builds the landscape video with:
- Ken Burns effect per scene (slow pan/zoom)
- Art-style-driven color grading (8 unique looks)
- Cinematic letterbox (optional per style)
- Film grain overlay
- Smooth fade transitions
- Word-by-word synced captions in style colors
Output: 1280x720 MP4 (YouTube / Facebook)
"""

import os
import config

os.environ["IMAGEMAGICK_BINARY"] = config.IMAGEMAGICK_BINARY

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import PIL.Image

if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS

from moviepy.editor import (
    VideoFileClip, AudioFileClip, CompositeVideoClip,
    concatenate_videoclips, ColorClip, ImageClip
)
from moviepy.video.fx.fadein import fadein
from moviepy.video.fx.fadeout import fadeout
from caption_engine import attach_captions_to_clip
from video_effects import apply_all_style_effects, add_letterbox, build_vignette


def load_font(size):
    for p in [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def prepare_clip_for_scene(video_path, target_duration, target_width, target_height):
    """Resize, crop, loop/trim a stock video clip."""
    try:
        clip = VideoFileClip(video_path,
                             target_resolution=(target_height, target_width))
        clip_ratio   = clip.w / clip.h
        target_ratio = target_width / target_height

        if clip_ratio > target_ratio:
            new_h = target_height
            new_w = int(new_h * clip_ratio)
        else:
            new_w = target_width
            new_h = int(new_w / clip_ratio)

        clip = clip.resize((new_w, new_h))
        clip = clip.crop(x_center=new_w // 2, y_center=new_h // 2,
                         width=target_width, height=target_height)

        if clip.duration < target_duration:
            repeats = int(target_duration / clip.duration) + 1
            clip = concatenate_videoclips([clip] * repeats)

        return clip.subclip(0, target_duration).without_audio()

    except Exception as e:
        print(f"[VIDEO] Error loading clip: {e}")
        return ColorClip(size=(target_width, target_height),
                         color=(20, 20, 20), duration=target_duration)


def build_video(script, scene_videos, audio_path, output_name,
                for_tiktok=False, art_style=None, output_folder=None):
    """
    Build the complete landscape or portrait video with full cinematic treatment.

    Args:
        script: Script dict
        scene_videos: {scene_num: video_path}
        audio_path: Path to MP3
        output_name: Base filename
        for_tiktok: True = portrait dimensions
        art_style: dict from art_style_manager (None = use defaults)
        output_folder: Override output directory (for style subfolders)
    """
    if for_tiktok:
        width, height = config.TIKTOK_WIDTH, config.TIKTOK_HEIGHT
        platform = "TikTok"
    else:
        width, height = config.YOUTUBE_WIDTH, config.YOUTUBE_HEIGHT
        platform = "YouTube/Facebook"

    # Use style subfolder if provided, otherwise default
    out_dir = output_folder if output_folder else config.VIDEOS_DIR
    os.makedirs(out_dir, exist_ok=True)

    print(f"[VIDEO] Building {platform} video ({width}x{height})...")
    if art_style:
        print(f"[VIDEO] Art style: {art_style['name']}")

    # Mix background music with voiceover for viral feel
    try:
        from music_engine import get_background_music, mix_voice_and_music
        music_path = get_background_music(art_style)
        if music_path:
            mixed_path = audio_path.replace(".mp3", "_mixed.mp3")
            mixed_result = mix_voice_and_music(audio_path, music_path, mixed_path)
            audio_path = mixed_result  # use mixed if successful, original if not
    except Exception as e:
        print(f"[VIDEO] Music mix skipped: {e}")

    audio                = AudioFileClip(audio_path)
    total_duration       = audio.duration
    total_script_duration = sum(s['duration_seconds'] for s in script['scenes'])

    all_clips = []
    fade_dur  = 0.30

    for scene in script['scenes']:
        scene_num      = scene['scene_number']
        scene_duration = (scene['duration_seconds'] / total_script_duration) * total_duration

        print(f"[VIDEO]   Scene {scene_num}: {scene['scene_name']} ({scene_duration:.1f}s)")

        video_path = scene_videos.get(scene_num)
        if video_path and os.path.exists(video_path):
            clip = prepare_clip_for_scene(video_path, scene_duration, width, height)
        else:
            clip = ColorClip(size=(width, height), color=(20, 20, 20),
                             duration=scene_duration)

        # Apply full art style treatment (Ken Burns + color grade + grain)
        if art_style:
            try:
                clip = apply_all_style_effects(clip, art_style,
                                               enable_ken_burns=True,
                                               enable_grain=True)
            except Exception as e:
                print(f"[VIDEO]   Style effects skipped: {e}")
        else:
            # Fallback generic grade
            try:
                from shorts_builder import _apply_color_grade
                clip = _apply_color_grade(clip)
            except Exception:
                pass

        # Fade transitions
        clip = clip.fx(fadein, min(fade_dur, scene_duration * 0.1))
        clip = clip.fx(fadeout, min(fade_dur, scene_duration * 0.1))
        all_clips.append(clip)

    print("[VIDEO] Concatenating scenes...")
    final_video = concatenate_videoclips(all_clips, method="compose")

    # Letterbox (style-specific)
    if art_style and art_style.get("letterbox") and not for_tiktok:
        try:
            print("[VIDEO] Adding letterbox...")
            final_video = add_letterbox(final_video)
        except Exception as e:
            print(f"[VIDEO] Letterbox skipped: {e}")

    # Vignette
    vignette_strength = art_style.get("vignette_strength", 110) if art_style else 110
    try:
        vignette_arr  = build_vignette(width, height, strength=vignette_strength)
        vignette_clip = ImageClip(vignette_arr, ismask=False).set_duration(final_video.duration)
        final_video   = CompositeVideoClip([final_video, vignette_clip])
    except Exception as e:
        print(f"[VIDEO] Vignette skipped: {e}")

    print("[VIDEO] Adding voiceover...")
    final_video = final_video.set_audio(audio)

    # Word-by-word captions with style colors
    narration = script.get("full_narration", "")
    if narration:
        try:
            caption_color = art_style.get("caption_color", (255, 230, 0)) if art_style else (255, 230, 0)
            final_video = attach_captions_to_clip(
                base_clip=final_video,
                narration_text=narration,
                landscape=not for_tiktok,
                highlight_color=caption_color
            )
        except Exception as e:
            print(f"[VIDEO] Captions skipped: {e}")

    suffix      = "_tiktok" if for_tiktok else "_youtube"
    output_path = os.path.join(out_dir, f"{output_name}{suffix}.mp4")

    print(f"[VIDEO] Exporting: {output_path}")
    final_video.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        fps=24,
        bitrate="6000k",
        audio_bitrate="192k",
        preset="medium",
        verbose=False,
        logger=None,
    )

    final_video.close()
    audio.close()

    # Strip synthetic metadata for Anti-AI detection
    try:
        from metadata_sanitizer import sanitize_video_metadata
        sanitize_video_metadata(output_path)
    except Exception as se:
        print(f"[VIDEO] Metadata sanitization skipped: {se}")

    print(f"[VIDEO] Done! {output_path}")
    return output_path


def create_thumbnail(title, output_name, genre_id="default",
                     search_query="viral trending", art_style=None,
                     output_folder=None):
    """Delegates to thumbnail_generator.py."""
    out_dir = output_folder if output_folder else config.THUMBNAILS_DIR
    os.makedirs(out_dir, exist_ok=True)

    try:
        from thumbnail_generator import create_viral_thumbnail
        return create_viral_thumbnail(
            title=title,
            genre_id=genre_id,
            search_query=search_query,
            output_name=os.path.join(out_dir, output_name)
                        if out_dir != config.THUMBNAILS_DIR else output_name,
        )
    except Exception as e:
        print(f"[VIDEO] Viral thumbnail failed ({e}), using fallback...")
        return _simple_thumbnail(title, output_name, out_dir, art_style)


def _simple_thumbnail(title, output_name, out_dir, art_style=None):
    import textwrap
    w, h = 1280, 720
    img  = Image.new("RGB", (w, h), (15, 15, 35))
    draw = ImageDraw.Draw(img)

    accent = art_style.get("caption_color", (255, 50, 50)) if art_style else (255, 50, 50)
    draw.rectangle([0, 0, w, 10], fill=accent)

    font  = load_font(72)
    lines = textwrap.wrap(title, width=22)
    y     = h // 2 - len(lines) * 45
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        lx   = (w - (bbox[2] - bbox[0])) // 2
        draw.text((lx + 3, y + 3), line, font=font, fill=(0, 0, 0))
        draw.text((lx, y), line, font=font, fill=(255, 220, 50))
        y += 95

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{output_name}_thumbnail.png")
    img.save(path)
    print(f"[VIDEO] Thumbnail: {path}")
    return path
