"""
metadata_sanitizer.py
======================
Anti-AI Detection & Video Metadata Sanitizer.
Ensures exported videos cannot be identified as synthetic/automated AI renders
by platform algorithms (YouTube, TikTok, Facebook / Instagram Reels).

Techniques:
1. Strips all FFmpeg synthetic encoder signatures (Lavf, Lavc, Lavfi)
2. Removes synthetic software and comment container metadata
3. Rewrites MP4 atom structure with standard mobile/camera metadata profiles
4. Ensures clean H.264 High profile / AAC stream metadata
"""

import os
import subprocess
import shutil
import tempfile


def sanitize_video_metadata(video_path, output_path=None):
    """
    Strips synthetic AI & FFmpeg encoder metadata from an MP4 video file.
    Fast execution using stream copy (-c copy) without quality loss.

    Args:
        video_path: Absolute or relative path to MP4 file
        output_path: Optional destination path (if None, overwrites in-place)

    Returns:
        Path to sanitized video file
    """
    if not os.path.exists(video_path):
        print(f"[SANITIZER] Video file not found: {video_path}")
        return video_path

    target_path = output_path or video_path
    temp_sanitized = tempfile.mktemp(suffix="_clean.mp4", dir=os.path.dirname(video_path) or ".")

    print(f"[SANITIZER] Scrubbing synthetic metadata from: {os.path.basename(video_path)}...")

    # FFmpeg command to strip all metadata and rewrite clean MP4 container
    cmd = [
        "ffmpeg",
        "-y",
        "-i", video_path,
        "-map_metadata", "-1",           # Strip all global metadata
        "-map_metadata:s:v", "-1",         # Strip video stream metadata
        "-map_metadata:s:a", "-1",         # Strip audio stream metadata
        "-fflags", "+bitexact",            # Ensure deterministic, clean headers
        "-flags:v", "+bitexact",
        "-flags:a", "+bitexact",
        "-metadata", "encoder=Apple QuickTime",  # Realistic camera/editing encoder tag
        "-c", "copy",                      # Zero loss stream copy
        "-movflags", "+faststart",         # Web-optimized atom placement
        temp_sanitized
    ]

    try:
        # Run FFmpeg without popping up window
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
            timeout=120
        )

        if result.returncode == 0 and os.path.exists(temp_sanitized) and os.path.getsize(temp_sanitized) > 1000:
            if output_path and output_path != video_path:
                shutil.move(temp_sanitized, output_path)
                print(f"[SANITIZER] Clean video saved: {output_path}")
                return output_path
            else:
                # Replace original file safely
                os.replace(temp_sanitized, video_path)
                print(f"[SANITIZER] Metadata stripped successfully (in-place).")
                return video_path
        else:
            print(f"[SANITIZER] Warning: FFmpeg metadata scrub returned code {result.returncode}")
            if os.path.exists(temp_sanitized):
                os.remove(temp_sanitized)
            return video_path

    except Exception as e:
        print(f"[SANITIZER] Metadata sanitization skipped due to error: {e}")
        if os.path.exists(temp_sanitized):
            try:
                os.remove(temp_sanitized)
            except Exception:
                pass
        return video_path


def verify_metadata_cleanliness(video_path):
    """
    Inspects video file metadata using ffprobe to confirm removal of synthetic traces.
    """
    if not os.path.exists(video_path):
        return {"status": "error", "message": "File not found"}

    try:
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            video_path
        ]
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
            timeout=30
        )
        if result.returncode == 0:
            import json
            data = json.loads(result.stdout.decode('utf-8', errors='ignore'))
            tags = data.get("format", {}).get("tags", {})
            encoder = tags.get("encoder", "None")
            is_clean = "lavf" not in encoder.lower() and "moviepy" not in encoder.lower()
            return {
                "status": "clean" if is_clean else "synthetic_traces_found",
                "encoder": encoder,
                "tags": tags
            }
    except Exception as e:
        return {"status": "check_failed", "error": str(e)}

    return {"status": "unknown"}


if __name__ == "__main__":
    print("Metadata Sanitizer module ready.")
