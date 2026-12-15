"""
storage_cleaner.py
==================
Ephemeral Storage & Auto-Cleanup Manager.
Ensures zero-waste storage: automatically removes heavy stock clips,
scratch audio voiceovers, and exported MP4 files after uploading,
while preserving lightweight JSON analytics and thumbnail previews.
"""

import os
import glob
import json
import config

STATS_FILE = os.path.join(config.OUTPUT_DIR, "storage_savings_stats.json")


def _load_savings_stats():
    """Load cumulative cleaned storage tracker."""
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return {
                        "total_bytes_cleaned": data.get("total_bytes_cleaned", 0),
                        "total_files_cleaned": data.get("total_files_cleaned", 0)
                    }
        except Exception:
            pass
    return {"total_bytes_cleaned": 0, "total_files_cleaned": 0}


def _record_cleaned_bytes(num_bytes, num_files=1):
    """Update cumulative cleaned storage tracker."""
    stats = _load_savings_stats()
    stats["total_bytes_cleaned"] += num_bytes
    stats["total_files_cleaned"] += num_files
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    try:
        with open(STATS_FILE, "w") as f:
            json.dump(stats, f, indent=2)
    except Exception:
        pass


def delete_file_safe(file_path):
    """Safely delete a file and return bytes freed."""
    if not file_path or not os.path.exists(file_path):
        return 0
    try:
        size = os.path.getsize(file_path)
        os.remove(file_path)
        print(f"[STORAGE] Cleaned: {os.path.basename(file_path)} ({size // 1024} KB freed)")
        _record_cleaned_bytes(size, 1)
        return size
    except Exception as e:
        print(f"[STORAGE] Could not delete {file_path}: {e}")
        return 0


def cleanup_post_upload(result_dict, force=False):
    """
    Called after a video batch or single video finishes uploading.
    Deletes the heavy video and audio files if AUTO_CLEANUP_AFTER_UPLOAD is enabled.
    """
    if not force and not getattr(config, "AUTO_CLEANUP_AFTER_UPLOAD", True):
        print("[STORAGE] Auto-cleanup is disabled in settings. Keeping video files.")
        return 0

    print("[STORAGE] Running Zero-Storage auto-cleanup...")
    freed_bytes = 0

    # Clean exported landscape and shorts videos
    if isinstance(result_dict, dict):
        for key in ["youtube_video", "shorts_video", "tiktok_video"]:
            path = result_dict.get(key)
            if path and os.path.exists(path):
                freed_bytes += delete_file_safe(path)

    # Clean temporary scene clips in output/images
    for clip in glob.glob(os.path.join(config.IMAGES_DIR, "scene_*.mp4")):
        freed_bytes += delete_file_safe(clip)

    # Clean intermediate audio files in output/audio
    for aud in glob.glob(os.path.join(config.AUDIO_DIR, "*.mp3")):
        freed_bytes += delete_file_safe(aud)

    mb_freed = freed_bytes / (1024 * 1024)
    print(f"[STORAGE] Zero-Storage Cleanup complete: {mb_freed:.2f} MB freed.")
    return freed_bytes


def cleanup_all_scratch_and_videos():
    """Manual full cleanup triggered from Dashboard."""
    freed_bytes = 0
    patterns = [
        os.path.join(config.IMAGES_DIR, "*.mp4"),
        os.path.join(config.AUDIO_DIR, "*.mp3"),
        os.path.join(config.VIDEOS_DIR, "*.mp4"),
        os.path.join(config.VIDEOS_DIR, "**", "*.mp4"),
    ]
    for pattern in patterns:
        for f in glob.glob(pattern, recursive=True):
            freed_bytes += delete_file_safe(f)

    return freed_bytes


def get_storage_stats():
    """Return storage overview for the dashboard."""
    savings = _load_savings_stats()

    def get_dir_size(d):
        total = 0
        if os.path.exists(d):
            for dirpath, _, filenames in os.walk(d):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if os.path.exists(fp):
                        total += os.path.getsize(fp)
        return total

    current_videos_bytes = get_dir_size(config.VIDEOS_DIR)
    current_images_bytes = get_dir_size(config.IMAGES_DIR)
    current_audio_bytes  = get_dir_size(config.AUDIO_DIR)
    current_total_bytes  = current_videos_bytes + current_images_bytes + current_audio_bytes

    return {
        "current_usage_mb": round(current_total_bytes / (1024 * 1024), 2),
        "total_saved_mb": round(savings.get("total_bytes_cleaned", 0) / (1024 * 1024), 2),
        "total_files_cleaned": savings.get("total_files_cleaned", 0),
        "auto_cleanup_enabled": getattr(config, "AUTO_CLEANUP_AFTER_UPLOAD", True),
    }


if __name__ == "__main__":
    print("Storage stats:", get_storage_stats())
