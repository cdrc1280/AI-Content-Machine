"""
shorts_builder.py  (v4 — art style integration)
================================================
Builds vertical SHORT with:
- Art-style-specific color grade
- Ken Burns per scene
- Portrait progress bar
- Word-by-word captions in style accent color
Output: 720x1280 MP4
"""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import config

if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS

from moviepy.editor import (
    VideoFileClip, AudioFileClip, CompositeVideoClip,
    concatenate_videoclips, ColorClip, ImageClip
)
from moviepy.video.fx.fadein  import fadein
from moviepy.video.fx.fadeout import fadeout


def _apply_color_grade(clip):
    """Generic fallback color grade if no art style provided."""
    def grade(frame):
        img = Image.fromarray(frame)
        img = ImageEnhance.Contrast(img).enhance(1.25)
        img = ImageEnhance.Color(img).enhance(1.15)
        img = ImageEnhance.Sharpness(img).enhance(1.1)
        return np.array(img)
    return clip.fl_image(grade)


def _build_vignette(width, height, strength=120):
    cx, cy = width / 2, height / 2
    Y, X   = np.mgrid[0:height, 0:width].astype(np.float32)
    dist   = np.sqrt(((X - cx) / cx) ** 2 + ((Y - cy) / cy) ** 2)
    dist   = np.clip(dist, 0, 1)
    alpha  = (np.power(dist, 2.2) * strength).astype(np.uint8)
    rgba   = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[:, :, 3] = alpha
    return rgba


def _with_fade(clip, fade_dur=0.3):
    return clip.fx(fadein, fade_dur).fx(fadeout, fade_dur)


def create_progress_bar(progress_ratio, width, height=10):
    img  = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, width, height], fill=(255, 255, 255, 80))
    filled = int(width * progress_ratio)
    if filled > 0:
        draw.rectangle([0, 0, filled, height], fill=(255, 255, 255, 220))
    return img


def create_shorts_caption(text, width, height, font_size=90, caption_color=None):
    """Shorts-style caption with art-style accent color."""
    import textwrap
    img  = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    lines      = textwrap.wrap(text, width=18)
    text_block = "\n".join(lines)

    font = None
    for fp in ["C:/Windows/Fonts/arialbd.ttf",
               "/System/Library/Fonts/Helvetica.ttc",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(fp):
            try:
                font = ImageFont.truetype(fp, font_size)
                break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()

    bbox   = draw.multiline_textbbox((0, 0), text_block, font=font, align="center")
    text_w = bbox[2] - bbox[0]
    x      = (width - text_w) // 2
    y      = int(height * 0.55)

    for ox in [-4, -3, 0, 3, 4]:
        for oy in [-4, -3, 0, 3, 4]:
            if ox != 0 or oy != 0:
                draw.multiline_text((x+ox, y+oy), text_block, font=font,
                                    fill=(0, 0, 0, 255), align="center")

    color = caption_color if caption_color else (255, 255, 255)
    draw.multiline_text((x, y), text_block, font=font,
                        fill=(color[0], color[1], color[2], 255), align="center")
    return img


def build_shorts_video(script, scene_videos, audio_path, output_name,
                       art_style=None, output_folder=None):
    """
    Build a YouTube Shorts / TikTok / Reels vertical video.

    Args:
        script: Full script dict
        scene_videos: {scene_num: portrait_video_path}
        audio_path: Shorts narration MP3
        output_name: Base filename
        art_style: dict from art_style_manager (optional)
        output_folder: Override output directory
    """
    width  = config.TIKTOK_WIDTH   # 720
    height = config.TIKTOK_HEIGHT  # 1280

    out_dir = output_folder if output_folder else config.VIDEOS_DIR
    os.makedirs(out_dir, exist_ok=True)

    # Style-specific caption color
    caption_color = art_style.get("caption_color", (255, 255, 255)) if art_style else (255, 255, 255)
    vignette_str  = art_style.get("vignette_strength", 120) if art_style else 120

    print(f"[SHORTS] Building vertical shorts ({width}x{height})"
          + (f" — {art_style['name']}" if art_style else "") + "...")

    # Mix background music with voiceover for viral feel
    try:
        from music_engine import get_background_music, mix_voice_and_music
        music_path = get_background_music(art_style)
        if music_path:
            mixed_path = audio_path.replace(".mp3", "_mixed.mp3")
            mixed_result = mix_voice_and_music(audio_path, music_path, mixed_path)
            audio_path = mixed_result  # use mixed if successful, original if not
    except Exception as e:
        print(f"[SHORTS] Music mix skipped: {e}")

    audio          = AudioFileClip(audio_path)
    total_duration = audio.duration
    shorts_scenes  = script["shorts"]["scenes"]
    total_script_d = sum(s["duration_seconds"] for s in shorts_scenes)

    all_clips    = []
    current_time = 0

    for i, scene in enumerate(shorts_scenes):
        scene_num      = scene["scene_number"]
        scene_duration = (scene["duration_seconds"] / total_script_d) * total_duration

        print(f"[SHORTS] Scene {scene_num}: {scene['scene_name']} ({scene_duration:.1f}s)")

        video_path = scene_videos.get(scene_num)
        clip       = None

        if video_path and os.path.exists(video_path):
            try:
                clip         = VideoFileClip(video_path)
                target_ratio = width / height
                clip_ratio   = clip.w / clip.h

                if clip_ratio > target_ratio:
                    new_h, new_w = clip.h, int(clip.h * target_ratio)
                else:
                    new_w, new_h = clip.w, int(clip.w / target_ratio)

                clip = clip.crop(x_center=clip.w//2, y_center=clip.h//2,
                                 width=new_w, height=new_h)
                clip = clip.resize((width, height))

                if clip.duration < scene_duration:
                    repeats = int(scene_duration / clip.duration) + 1
                    clip    = concatenate_videoclips([clip] * repeats)

                clip = clip.subclip(0, scene_duration).without_audio()

            except Exception as e:
                print(f"[SHORTS] Clip error: {e}")
                clip = None

        if clip is None:
            clip = ColorClip(size=(width, height), color=(10, 10, 10),
                             duration=scene_duration)

        # Apply art style effects
        if art_style:
            try:
                from video_effects import apply_all_style_effects
                clip = apply_all_style_effects(clip, art_style,
                                               enable_ken_burns=True,
                                               enable_grain=True)
            except Exception as e:
                print(f"[SHORTS] Style effects skipped: {e}")
                try:
                    clip = _apply_color_grade(clip)
                except Exception:
                    pass
        else:
            try:
                clip = _apply_color_grade(clip)
            except Exception:
                pass

        clip = _with_fade(clip, fade_dur=min(0.3, scene_duration * 0.1))

        # Caption overlay
        on_screen = scene.get("on_screen_text", "")
        if on_screen:
            cap_img  = create_shorts_caption(on_screen, width, height,
                                             caption_color=caption_color)
            cap_clip = ImageClip(np.array(cap_img)).set_duration(scene_duration)

            prog = (current_time / total_duration + (current_time + scene_duration) / total_duration) / 2
            prog_img  = create_progress_bar(prog, width)
            prog_clip = (ImageClip(np.array(prog_img))
                         .set_duration(scene_duration)
                         .set_position(("center", 30)))
            clip = CompositeVideoClip([clip, prog_clip, cap_clip])

        all_clips.append(clip)
        current_time += scene_duration

    print("[SHORTS] Combining scenes...")
    final_video = concatenate_videoclips(all_clips, method="compose")

    # Vignette
    try:
        vig_arr  = _build_vignette(width, height, strength=vignette_str)
        vig_clip = ImageClip(vig_arr, ismask=False).set_duration(final_video.duration)
        final_video = CompositeVideoClip([final_video, vig_clip])
    except Exception as e:
        print(f"[SHORTS] Vignette skipped: {e}")

    final_video = final_video.set_audio(audio)

    # Word-by-word captions
    shorts_narration = script["shorts"]["full_narration"]
    if shorts_narration:
        try:
            from caption_engine import attach_captions_to_clip
            final_video = attach_captions_to_clip(
                base_clip=final_video,
                narration_text=shorts_narration,
                landscape=False,
                highlight_color=caption_color
            )
            print("[SHORTS] Captions attached")
        except Exception as e:
            print(f"[SHORTS] Captions skipped: {e}")

    output_path = os.path.join(out_dir, f"{output_name}_shorts.mp4")
    print(f"[SHORTS] Exporting: {output_path}")

    final_video.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        fps=30,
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
        print(f"[SHORTS] Metadata sanitization skipped: {se}")

    print(f"[SHORTS] Done! {output_path}")
    return output_path
