"""
main.py  (v2)
Run one video:           python main.py
Run 3 at once:           python main.py --count=3
Test without uploading:  python main.py --dry-run
"""

import os, sys, json, datetime
import config
import idea_engine
import script_generator_v2 as script_gen
import tts_engine
import media_fetcher
import video_builder
import shorts_builder
from uploader import upload_everywhere_v2


def create_output_dirs():
    for d in [config.OUTPUT_DIR, config.VIDEOS_DIR,
              config.AUDIO_DIR, config.IMAGES_DIR, config.THUMBNAILS_DIR]:
        os.makedirs(d, exist_ok=True)


def check_api_keys():
    errors, warnings = [], []
    if not config.ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY missing")
    if not config.PEXELS_API_KEY:
        errors.append("PEXELS_API_KEY missing")
    if not config.FACEBOOK_PAGE_ACCESS_TOKEN:
        warnings.append("FACEBOOK_PAGE_ACCESS_TOKEN not set")
    if not config.TIKTOK_ACCESS_TOKEN:
        warnings.append("TIKTOK_ACCESS_TOKEN not set")
    if not os.path.exists(config.YOUTUBE_CLIENT_SECRETS_FILE):
        warnings.append("client_secret.json not found")
    if errors:
        print("\n[ERROR] Missing required keys:")
        for e in errors: print(f"  - {e}")
        return False
    if warnings:
        print("\n[NOTE] Skipped platforms:")
        for w in warnings: print(f"  - {w}")
    return True


def run_single_video(idea, video_id, dry_run=False):
    result = {"idea": idea, "status": "running", "video_id": video_id}

    try:
        print(f"\n{'='*60}")
        print(f"  CREATING: {idea['youtube_title']}")
        print(f"  GENRE:    {idea['genre_name']}")
        print(f"{'='*60}\n")

        # Step 1: Script (main 60s + shorts 30s)
        print("Step 1/6: Writing script...")
        script = script_gen.generate_script_from_idea(idea)
        script_path = os.path.join(config.OUTPUT_DIR, f"script_{video_id}.json")
        with open(script_path, "w") as f:
            json.dump(script, f, indent=2)
        result["script_path"] = script_path

        # Step 2: Voiceovers
        print("\nStep 2/6: Generating voiceovers (main + shorts)...")
        main_audio = tts_engine.generate_voiceover(
            script_gen.get_narration_text(script, for_shorts=False),
            output_filename=f"main_{video_id}.mp3"
        )
        shorts_audio = tts_engine.generate_voiceover(
            script_gen.get_narration_text(script, for_shorts=True),
            output_filename=f"shorts_{video_id}.mp3"
        )
        result["main_audio"] = main_audio
        result["shorts_audio"] = shorts_audio
        print("  Voiceovers ready")

        # Step 3: Fetch footage
        print("\nStep 3/6: Fetching stock footage...")
        landscape_clips = media_fetcher.fetch_all_scene_videos(script, for_tiktok=False)
        shorts_stub = {"scenes": script["shorts"]["scenes"]}
        portrait_clips = media_fetcher.fetch_all_scene_videos(shorts_stub, for_tiktok=True)

        # Step 4a: Build landscape video
        print("\nStep 4a/6: Building landscape video (YouTube/Facebook)...")
        youtube_video = video_builder.build_video(
            script=script,
            scene_videos=landscape_clips,
            audio_path=main_audio,
            output_name=f"main_{video_id}",
            for_tiktok=False
        )
        result["youtube_video"] = youtube_video

        # Step 4b: Build shorts video
        print("\nStep 4b/6: Building shorts video (Shorts/TikTok/Reels)...")
        shorts_video = shorts_builder.build_shorts_video(
            script=script,
            scene_videos=portrait_clips,
            audio_path=shorts_audio,
            output_name=f"shorts_{video_id}"
        )
        result["shorts_video"] = shorts_video

        # Step 4c: Thumbnails
        print("\nGenerating thumbnails...")
        thumbnail = video_builder.create_thumbnail(
            title=script.get("thumbnail_text", idea["youtube_title"]),
            output_name=f"main_{video_id}"
        )
        result["thumbnail"] = thumbnail

        # Step 5: Upload
        if dry_run:
            print(f"\nDRY RUN - files ready:")
            print(f"  Landscape: {youtube_video}")
            print(f"  Shorts:    {shorts_video}")
        else:
            print("\nStep 5/6: Uploading to all platforms...")
            uploads = upload_everywhere_v2(
                youtube_video=youtube_video,
                tiktok_video=shorts_video,
                script=script,
                thumbnail_path=thumbnail,
                shorts_video=shorts_video
            )
            result["uploads"] = uploads

            series_data = idea.get("_series_data")
            if series_data:
                idea_engine.advance_series_episode(series_data["id"])

        result["status"] = "success"
        print(f"\nDONE: {idea['youtube_title']}")

    except Exception as e:
        import traceback
        print(f"\nERROR: {e}")
        traceback.print_exc()
        result["status"] = "error"
        result["error"] = str(e)

    return result


def run_batch(num_videos=1, dry_run=False):
    start = datetime.datetime.now()
    timestamp = start.strftime("%Y%m%d_%H%M%S")

    print("\n" + "=" * 60)
    print(f"  AI CONTENT MACHINE v2 — {start.strftime('%Y-%m-%d %H:%M')}")
    print(f"  Videos this run: {num_videos}")
    print("=" * 60)

    create_output_dirs()
    if not check_api_keys():
        return None

    print(f"\nGenerating {num_videos} diverse video idea(s)...")
    ideas = idea_engine.generate_unlimited_ideas(num_videos=num_videos)

    if not ideas:
        print("No ideas generated. Check your ANTHROPIC_API_KEY.")
        return None

    all_results = []
    for i, idea in enumerate(ideas, 1):
        print(f"\n\n{'#'*60}")
        print(f"# VIDEO {i} of {num_videos}")
        print(f"{'#'*60}")
        result = run_single_video(
            idea=idea,
            video_id=f"{timestamp}_{i}",
            dry_run=dry_run
        )
        all_results.append(result)

    # Save report
    report_path = os.path.join(config.OUTPUT_DIR, f"run_report_{timestamp}.json")
    with open(report_path, "w") as f:
        clean = []
        for r in all_results:
            r2 = dict(r)
            if "idea" in r2:
                r2["idea"] = {k: v for k, v in r2["idea"].items() if not k.startswith("_")}
            clean.append(r2)
        json.dump(clean, f, indent=2)

    elapsed = (datetime.datetime.now() - start).seconds
    success = sum(1 for r in all_results if r.get("status") == "success")

    print(f"\n{'='*60}")
    print(f"  ALL DONE  {success}/{num_videos} videos  |  {elapsed//60}m {elapsed%60}s")
    print(f"  Report: {report_path}")
    print(f"{'='*60}\n")

    return all_results


if __name__ == "__main__":
    dry_run = "--dry-run" in sys.argv
    count = 1
    for arg in sys.argv:
        if arg.startswith("--count="):
            try:
                count = int(arg.split("=")[1])
            except ValueError:
                pass
    if dry_run:
        print("DRY RUN mode — videos created but NOT uploaded")
    run_batch(num_videos=count, dry_run=dry_run)
