"""
main.py  (v3 — art style rotation + cinematic quality)
=======================================================
Every video now:
  - Gets the current art style (Dark Fantasy, Cinematic Doc, etc.)
  - Uses style-specific color grade, Ken Burns, letterbox, caption color
  - Saves to the style's subfolder: output/videos/01_dark_fantasy/
  - Is added to the style's YouTube playlist
  - After 60 videos: automatically switches to next style + new playlist

API cost savings:
  - Idea engine uses claude-haiku (10x cheaper than Opus)
  - Trends cached for 6 hours
  - Only Opus used for final script writing (once per video)

Run one video:          python main.py
Run 3 videos:           python main.py --count=3
Test (no upload):       python main.py --dry-run
Check art style status: python main.py --style-status
"""

import os
import sys
import json
import datetime

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import config

# ── Lazy imports (only load heavy libs when needed) ───────────────────────────
def _import_modules():
    import idea_engine
    import script_generator as script_gen
    import tts_engine
    import media_fetcher
    import video_builder
    import shorts_builder
    from uploader import upload_everywhere_v2
    from art_style_manager import (get_current_style, advance_video_count,
                                   get_current_output_folder, inject_style_into_query,
                                   get_style_genre_overrides)
    from playlist_manager import (get_or_create_playlist, add_video_to_playlist,
                                  get_style_output_folder, record_upload)
    return (idea_engine, script_gen, tts_engine, media_fetcher, video_builder,
            shorts_builder, upload_everywhere_v2,
            get_current_style, advance_video_count, get_current_output_folder,
            inject_style_into_query, get_style_genre_overrides,
            get_or_create_playlist, add_video_to_playlist,
            get_style_output_folder, record_upload)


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
        for e in errors:
            print(f"  - {e}")
        return False
    if warnings:
        print("\n[NOTE] Skipped platforms:")
        for w in warnings:
            print(f"  - {w}")
    return True


def run_single_video(idea, video_id, art_style, dry_run=False):
    """Run the full pipeline for ONE video with art style applied."""

    (_, script_gen, tts_engine, media_fetcher, video_builder, shorts_builder,
     upload_everywhere_v2, _, _, _, inject_style_into_query, _,
     get_or_create_playlist, add_video_to_playlist,
     get_style_output_folder, record_upload) = _import_modules()

    result = {"idea": idea, "status": "running", "video_id": video_id,
              "art_style": art_style["id"]}

    # Style-specific output folder
    style_video_folder = get_style_output_folder(art_style)
    style_thumb_folder = os.path.join(style_video_folder, "thumbnails")
    os.makedirs(style_thumb_folder, exist_ok=True)

    try:
        print(f"\n{'='*60}")
        print(f"  VIDEO: {idea['youtube_title']}")
        print(f"  GENRE: {idea['genre_name']}")
        print(f"  STYLE: {art_style['name']}")
        print(f"  FOLDER: {style_video_folder}")
        print(f"{'='*60}\n")

        # Step 1: Script
        print("Step 1/6: Writing script...")
        script = script_gen.generate_script_from_idea(idea)
        script_path = os.path.join(config.OUTPUT_DIR, f"script_{video_id}.json")
        with open(script_path, "w") as f:
            json.dump(script, f, indent=2)

        # Step 2: Voiceovers
        print("\nStep 2/6: Generating voiceovers...")
        main_audio = tts_engine.generate_voiceover(
            script_gen.get_narration_text(script, for_shorts=False),
            output_filename=f"main_{video_id}.mp3"
        )
        shorts_audio = tts_engine.generate_voiceover(
            script_gen.get_narration_text(script, for_shorts=True),
            output_filename=f"shorts_{video_id}.mp3"
        )

        # Step 3: Fetch footage — inject style keywords into queries
        print("\nStep 3/6: Fetching stock footage (style-enhanced queries)...")

        # Patch scene visual descriptions with style keywords
        for scene in script.get("scenes", []):
            scene["visual_description"] = inject_style_into_query(
                scene.get("visual_description", "cinematic"),
                art_style
            )
        for scene in script.get("shorts", {}).get("scenes", []):
            scene["visual_description"] = inject_style_into_query(
                scene.get("visual_description", "cinematic"),
                art_style
            )

        landscape_clips = media_fetcher.fetch_all_scene_videos(script, for_tiktok=False)
        shorts_stub     = {"scenes": script["shorts"]["scenes"]}
        portrait_clips  = media_fetcher.fetch_all_scene_videos(shorts_stub, for_tiktok=True)

        # Step 4a: Landscape video with full art style treatment
        print("\nStep 4a/6: Building landscape video with cinematic effects...")
        youtube_video = video_builder.build_video(
            script=script,
            scene_videos=landscape_clips,
            audio_path=main_audio,
            output_name=f"main_{video_id}",
            for_tiktok=False,
            art_style=art_style,
            output_folder=style_video_folder
        )

        # Step 4b: Shorts video
        print("\nStep 4b/6: Building shorts video...")
        shorts_video = shorts_builder.build_shorts_video(
            script=script,
            scene_videos=portrait_clips,
            audio_path=shorts_audio,
            output_name=f"shorts_{video_id}",
            art_style=art_style,
            output_folder=style_video_folder
        )

        # Step 4c: Thumbnail (style-aware)
        print("\nGenerating thumbnail...")
        thumb_title = script.get("thumbnail_text", idea["youtube_title"])
        thumb_query = inject_style_into_query(
            (idea.get("search_queries") or ["viral"])[0],
            art_style
        )
        thumbnail = video_builder.create_thumbnail(
            title=thumb_title,
            output_name=f"main_{video_id}",
            genre_id=idea.get("genre_id", "default"),
            search_query=thumb_query,
            art_style=art_style,
            output_folder=style_thumb_folder
        )

        # Step 5: Upload
        if dry_run:
            print(f"\nDRY RUN — files ready in: {style_video_folder}")
            print(f"  Landscape: {youtube_video}")
            print(f"  Shorts:    {shorts_video}")
            result["status"] = "success"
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

            # Add to YouTube playlist for this style
            yt_id     = uploads.get("youtube_main")
            shorts_id = uploads.get("youtube_shorts")

            if yt_id:
                try:
                    playlist_id = get_or_create_playlist(art_style)
                    if playlist_id:
                        add_video_to_playlist(playlist_id, yt_id)
                except Exception as e:
                    print(f"[PLAYLIST] Could not add to playlist: {e}")

            # Record in style log
            record_upload(
                art_style=art_style,
                youtube_id=yt_id,
                shorts_id=shorts_id,
                title=idea["youtube_title"]
            )

            result["status"] = "success"

        result["youtube_video"]  = youtube_video
        result["shorts_video"]   = shorts_video
        result["style_folder"]   = style_video_folder
        print(f"\nDONE: {idea['youtube_title']}")

    except Exception as e:
        import traceback
        print(f"\nERROR: {e}")
        traceback.print_exc()
        result["status"] = "error"
        result["error"]  = str(e)

    return result


def run_batch(num_videos=1, dry_run=False):
    """Generate and upload a batch of videos using the current art style."""

    (idea_engine, script_gen, tts_engine, media_fetcher, video_builder,
     shorts_builder, upload_everywhere_v2,
     get_current_style, advance_video_count, get_current_output_folder,
     inject_style_into_query, get_style_genre_overrides,
     get_or_create_playlist, add_video_to_playlist,
     get_style_output_folder, record_upload) = _import_modules()

    start     = datetime.datetime.now()
    timestamp = start.strftime("%Y%m%d_%H%M%S")

    # Get current art style
    art_style = get_current_style()

    print("\n" + "=" * 60)
    print(f"  AI CONTENT MACHINE v3 — {start.strftime('%Y-%m-%d %H:%M')}")
    print(f"  Videos this run:  {num_videos}")
    print(f"  Art style:        {art_style['name']}")
    print(f"  Style folder:     output/videos/{art_style['folder']}/")
    print("=" * 60)

    create_output_dirs()
    if not check_api_keys():
        return None

    # Generate ideas — bias toward this style's preferred genres
    genre_overrides = get_style_genre_overrides(art_style)
    print(f"\nGenerating {num_videos} idea(s) for style '{art_style['name']}'...")
    ideas = idea_engine.generate_unlimited_ideas(
        num_videos=num_videos,
        genre_overrides=genre_overrides
    )

    if not ideas:
        print("No ideas generated.")
        return None

    all_results = []
    for i, idea in enumerate(ideas, 1):
        print(f"\n\n{'#'*60}")
        print(f"# VIDEO {i} of {num_videos}")
        print(f"{'#'*60}")

        result = run_single_video(
            idea=idea,
            video_id=f"{timestamp}_{i}",
            art_style=art_style,
            dry_run=dry_run
        )
        all_results.append(result)

    # Advance the style video counter
    success_count = sum(1 for r in all_results if r.get("status") == "success")
    if success_count > 0 and not dry_run:
        style_changed, new_style = advance_video_count(success_count)
        if style_changed:
            print(f"\n[STYLE] New style starting: {new_style['name']}")
            print(f"[STYLE] New folder: output/videos/{new_style['folder']}/")

    # Save run report in the style folder
    style_folder = get_style_output_folder(art_style)
    report_path  = os.path.join(style_folder, f"run_report_{timestamp}.json")
    with open(report_path, "w") as f:
        clean = []
        for r in all_results:
            r2 = dict(r)
            if "idea" in r2:
                r2["idea"] = {k: v for k, v in r2["idea"].items()
                              if not k.startswith("_")}
            clean.append(r2)
        json.dump(clean, f, indent=2)

    elapsed = (datetime.datetime.now() - start).seconds
    print(f"\n{'='*60}")
    print(f"  ALL DONE  {success_count}/{num_videos} videos  |  {elapsed//60}m {elapsed%60}s")
    print(f"  Style: {art_style['name']}")
    print(f"  Report: {report_path}")
    print(f"{'='*60}\n")

    return all_results


if __name__ == "__main__":
    dry_run = "--dry-run" in sys.argv
    count   = 1

    if "--style-status" in sys.argv:
        from art_style_manager import get_style_status
        get_style_status()
        sys.exit(0)

    for arg in sys.argv:
        if arg.startswith("--count="):
            try:
                count = int(arg.split("=")[1])
            except ValueError:
                pass

    if dry_run:
        print("DRY RUN mode — videos created but NOT uploaded")

    run_batch(num_videos=count, dry_run=dry_run)
