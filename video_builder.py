""""
video_builder.py
================
Assembles the final video from:
- Stock video clips (one per scene)
- AI voiceover audio (MP3)
- On-screen text / captions
- Thumbnail image

Produces two versions:
  - Landscape 1920x1080 (YouTube + Facebook)
  - Portrait 1080x1920 (TikTok)

Uses MoviePy (free, open source).
"""

import os
import textwrap
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy.editor import (
    VideoFileClip, AudioFileClip, CompositeVideoClip,
    TextClip, concatenate_videoclips, ColorClip, ImageClip
)
import config


def create_text_overlay(text, video_width, video_height, font_size=60):
    """
    Create a text overlay image (PNG with transparent background).
    This text gets placed on top of the video.
    
    Args:
        text: Text to display
        video_width, video_height: Video dimensions
        font_size: Text size in pixels
    
    Returns:
        PIL Image with text on transparent background
    """
    # Create transparent image
    img = Image.new("RGBA", (video_width, video_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Word-wrap long text
    max_chars = 30 if video_width > 1000 else 20
    lines = textwrap.wrap(text, width=max_chars)
    text_block = "\n".join(lines)
    
    # Try to use a bold font, fall back to default
    try:
        # Look for a system font
        import platform
        if platform.system() == "Windows":
            font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", font_size)
        elif platform.system() == "Darwin":  # macOS
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
        else:  # Linux
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except Exception:
        # PIL default font (always works but not as nice)
        font = ImageFont.load_default()
    
    # Calculate text position (centered, near bottom)
    bbox = draw.multiline_textbbox((0, 0), text_block, font=font, align="center")
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    
    x = (video_width - text_w) // 2
    y = video_height - text_h - 120  # 120px from bottom
    
    # Draw text shadow (black outline effect)
    for offset in [(3, 3), (-3, -3), (3, -3), (-3, 3)]:
        draw.multiline_text(
            (x + offset[0], y + offset[1]),
            text_block,
            font=font,
            fill=(0, 0, 0, 220),
            align="center"
        )
    
    # Draw main text (white)
    draw.multiline_text(
        (x, y),
        text_block,
        font=font,
        fill=(255, 255, 255, 255),
        align="center"
    )
    
    return img


def prepare_clip_for_scene(video_path, target_duration, target_width, target_height):
    """
    Take a stock video clip and fit it to the required dimensions and duration.
    - Crops/resizes to fit target size
    - Loops if clip is shorter than needed
    - Trims if clip is longer than needed
    
    Returns:
        MoviePy VideoFileClip object ready to use
    """
    try:
        clip = VideoFileClip(video_path)
        
        # Resize to fill the target dimensions (maintaining aspect ratio, then crop)
        clip_ratio = clip.w / clip.h
        target_ratio = target_width / target_height
        
        if clip_ratio > target_ratio:
            # Clip is wider than target — fit to height, crop width
            new_h = target_height
            new_w = int(clip.h * clip_ratio * (target_height / clip.h))
        else:
            # Clip is taller than target — fit to width, crop height
            new_w = target_width
            new_h = int(clip.h * (target_width / clip.w))
        
        clip = clip.resize((new_w, new_h))
        
        # Center crop to exact target size
        x_center = new_w // 2
        y_center = new_h // 2
        clip = clip.crop(
            x_center=x_center,
            y_center=y_center,
            width=target_width,
            height=target_height
        )
        
        # Loop if clip is too short, trim if too long
        if clip.duration < target_duration:
            # Repeat the clip to fill the needed duration
            repeats = int(target_duration / clip.duration) + 1
            from moviepy.editor import concatenate_videoclips
            clip = concatenate_videoclips([clip] * repeats)
        
        clip = clip.subclip(0, target_duration)
        
        # Remove original audio (we'll replace with our voiceover)
        clip = clip.without_audio()
        
        return clip
        
    except Exception as e:
        print(f"[VIDEO] Error loading clip {video_path}: {e}")
        # Return a black clip as fallback
        return ColorClip(
            size=(target_width, target_height),
            color=(0, 0, 0),
            duration=target_duration
        )


def build_video(script, scene_videos, audio_path, output_name, for_tiktok=False):
    """
    Main function: Build the complete video.
    
    Args:
        script: Script dictionary from script_generator.py
        scene_videos: Dict of {scene_number: video_path} from media_fetcher.py
        audio_path: Path to the MP3 voiceover
        output_name: Name for the output file (without extension)
        for_tiktok: True = portrait 1080x1920, False = landscape 1920x1080
    
    Returns:
        Path to the final video file
    """
    # Set dimensions based on platform
    if for_tiktok:
        width = config.TIKTOK_WIDTH
        height = config.TIKTOK_HEIGHT
        platform = "TikTok"
    else:
        width = config.YOUTUBE_WIDTH
        height = config.YOUTUBE_HEIGHT
        platform = "YouTube/Facebook"
    
    print(f"[VIDEO] Building {platform} video ({width}x{height})...")
    
    os.makedirs(config.VIDEOS_DIR, exist_ok=True)
    
    # Load the voiceover audio
    audio = AudioFileClip(audio_path)
    total_duration = audio.duration
    
    # Calculate actual scene durations based on the real audio length
    total_script_duration = sum(s['duration_seconds'] for s in script['scenes'])
    
    all_clips = []
    current_time = 0
    
    for scene in script['scenes']:
        scene_num = scene['scene_number']
        
        # Scale scene duration proportionally to audio length
        scene_duration = (scene['duration_seconds'] / total_script_duration) * total_duration
        
        print(f"[VIDEO] Processing scene {scene_num}: {scene['scene_name']} ({scene_duration:.1f}s)")
        
        # Get the stock video for this scene
        video_path = scene_videos.get(scene_num)
        
        if video_path and os.path.exists(video_path):
            clip = prepare_clip_for_scene(video_path, scene_duration, width, height)
        else:
            # Black fallback clip
            clip = ColorClip(
                size=(width, height),
                color=(20, 20, 20),
                duration=scene_duration
            )
        
        # Create on-screen text overlay for this scene
        on_screen = scene.get('on_screen_text', '')
        
        if on_screen:
            # Create text image
            text_img = create_text_overlay(on_screen, width, height)
            
            # Convert PIL image to MoviePy clip
            text_array = np.array(text_img)
            text_clip = ImageClip(text_array, ismask=False)
            text_clip = text_clip.set_duration(scene_duration)
            text_clip = text_clip.set_position("center")
            
            # Composite: video + text overlay
            composite = CompositeVideoClip([clip, text_clip])
        else:
            composite = clip
        
        all_clips.append(composite)
        current_time += scene_duration
    
    # Concatenate all scenes
    print("[VIDEO] Combining all scenes...")
    final_video = concatenate_videoclips(all_clips, method="compose")
    
    # Add the voiceover audio
    print("[VIDEO] Adding voiceover...")
    final_video = final_video.set_audio(audio)
    
    # Output file path
    suffix = "_tiktok" if for_tiktok else "_youtube"
    output_path = os.path.join(config.VIDEOS_DIR, f"{output_name}{suffix}.mp4")
    
    # Export the video
    print(f"[VIDEO] Exporting to {output_path} ...")
    final_video.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        fps=24,
        verbose=False,
        logger=None
    )
    
    # Clean up
    final_video.close()
    audio.close()
    
    print(f"[VIDEO] Done! Saved: {output_path}")
    return output_path


def create_thumbnail(title, output_name):
    """
    Create a YouTube thumbnail image (1280x720).
    
    Args:
        title: Video title text
        output_name: Base name for the file
    
    Returns:
        Path to the thumbnail PNG file
    """
    width, height = 1280, 720
    
    # Create gradient-style background
    img = Image.new("RGB", (width, height), color=(20, 20, 40))
    draw = ImageDraw.Draw(img)
    
    # Add a colored background rectangle
    draw.rectangle([0, 0, width, height], fill=(15, 15, 35))
    draw.rectangle([40, 40, width-40, height-40], fill=(25, 25, 55))
    
    # Draw the title text
    try:
        import platform
        if platform.system() == "Windows":
            font_large = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 80)
        elif platform.system() == "Darwin":
            font_large = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 80)
        else:
            font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 80)
    except Exception:
        font_large = ImageFont.load_default()
    
    # Wrap and draw the title
    lines = textwrap.wrap(title, width=20)
    y_pos = height // 2 - len(lines) * 50
    
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font_large)
        text_w = bbox[2] - bbox[0]
        x_pos = (width - text_w) // 2
        
        # Shadow
        draw.text((x_pos + 4, y_pos + 4), line, font=font_large, fill=(0, 0, 0))
        # Main text
        draw.text((x_pos, y_pos), line, font=font_large, fill=(255, 220, 50))
        
        y_pos += 100
    
    os.makedirs(config.THUMBNAILS_DIR, exist_ok=True)
    thumb_path = os.path.join(config.THUMBNAILS_DIR, f"{output_name}_thumbnail.png")
    img.save(thumb_path)
    
    print(f"[VIDEO] Thumbnail saved: {thumb_path}")
    return thumb_path
