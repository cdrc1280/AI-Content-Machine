"""
main.py (v4 — Google Flow Engine + Custom Prompts + Zero Storage + Anti-AI Sanitization)
========================================================================================
Core orchestration pipeline:
  1. Generates viral script from custom user prompt or trending idea (Google Flow / Gemini)
  2. Synthesizes voiceovers with Microsoft Edge-TTS (Free)
  3. Fetches HD visual footage from Pexels with smart style keywords
  4. Assembles landscape (16:9) and vertical (9:16 Shorts) videos with Ken Burns, grain, captions & music
  5. Strips synthetic metadata via metadata_sanitizer for Anti-AI detection
  6. Auto-uploads to YouTube (Main + Shorts), Facebook (Video + Reels), and TikTok
  7. Cleans temporary video & scratch audio files immediately if zero-storage mode is active
  8. Saves lightweight analytics report for the dashboard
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
    from metadata_sanitizer import sanitize_video_metadata
    from storage_cleaner import cleanup_post_upload
    return (idea_engine, script_gen, tts_engine, media_fetcher, video_builder,
            shorts_builder, upload_everywhere_v2,
            get_current_style, advance_video_count, get_current_output_folder,
            inject_style_into_query, get_style_genre_overrides,
            get_or_create_playlist, add_video_to_playlist,
            get_style_output_folder, record_upload,
            sanitize_video_metadata, cleanup_post_upload)


def create_output_dirs():
    for d in [config.OUTPUT_DIR, config.VIDEOS_DIR,
              config.AUDIO_DIR, config.IMAGES_DIR, config.THUMBNAILS_DIR]:
        os.makedirs(d, exist_ok=True)


def check_api_keys():
    errors, warnings = [], []
    if not config.GEMINI_API_KEY and not config.ANTHROPIC_API_KEY:
        errors.append("GEMINI_API_KEY missing (Google Flow / Gemini)")
    if not config.PEXELS_API_KEY:
        errors.append("PEXELS_API_KEY missing")
    if not config.FACEBOOK_PAGE_ACCESS_TOKEN:
        warnings.append("FACEBOOK_PAGE_ACCESS_TOKEN not set (Facebook skipped)")
    if not config.TIKTOK_ACCESS_TOKEN:
        warnings.append("TIKTOK_ACCESS_TOKEN not set (TikTok skipped)")
    if not os.path.exists(config.YOUTUBE_CLIENT_SECRETS_FILE) and not os.path.exists("youtube_token.json"):
        warnings.append("YouTube credentials not found (YouTube skipped)")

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


def run_single_video(idea=None, custom_prompt=None, video_id=None, art_style=None,
                     duration_seconds=60, dry_run=False, log_callback=None):
    """
    Run full video generation pipeline for ONE video.
    Can be driven either by a structured idea or a direct custom user prompt.
    """
    def log(msg):
        print(msg)
        if log_callback:
            log_callback(msg)

    (idea_engine, script_gen, tts_engine, media_fetcher, video_builder,
     shorts_builder, upload_everywhere_v2,
     get_current_style, advance_video_count, get_current_output_folder,
     inject_style_into_query, get_style_genre_overrides,
     get_or_create_playlist, add_video_to_playlist,
     get_style_output_folder, record_upload,
     sanitize_video_metadata, cleanup_post_upload) = _import_modules()

    if isinstance(art_style, str):
        if art_style != "auto":
            try:
                from art_style_manager import ART_STYLES
                art_style = next((s for s in ART_STYLES if s["id"] == art_style), None)
            except Exception:
                art_style = None
        else:
            art_style = None

    if art_style is None:
        art_style = get_current_style()

    if video_id is None:
        video_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_1")

    style_video_folder = get_style_output_folder(art_style)
    style_thumb_folder = os.path.join(style_video_folder, "thumbnails")
    os.makedirs(style_thumb_folder, exist_ok=True)

    result = {
        "video_id": video_id,
        "art_style": art_style["id"],
        "status": "running",
        "timestamp": datetime.datetime.now().isoformat()
    }

    try:
        title_hint = custom_prompt or (idea.get("youtube_title") if idea else "Viral Story")
        log(f"\n{'='*60}")
        log(f"🎬 STARTING VIDEO GENERATION: {title_hint}")
        log(f"🎨 Style: {art_style['name']} | ⏱️ Target Duration: {duration_seconds}s | 🧪 Mode: {'Dry Run (Test)' if dry_run else 'Live Production'}")
        log(f"{'='*60}\n")

        # Step 1: Script Generation with Google Flow / Gemini
        log("Step 1/6: Generating viral script with Google Flow / Gemini...")
        if idea and isinstance(idea, dict) and "micro_concept" in idea:
            script = script_gen.generate_script_from_micro_concept(
                micro_concept=idea["micro_concept"],
                duration_seconds=duration_seconds,
                art_style=art_style
            )
            title_hint = script.get("title", title_hint)
            idea["youtube_title"] = script.get("youtube_title", script.get("title"))
            idea["genre_name"] = script.get("genre", "Custom Batch Angle")
            idea["search_queries"] = [s.get("visual_description", "cinematic") for s in script.get("scenes", [])]
        elif custom_prompt:
            script = script_gen.generate_script_from_user_prompt(
                prompt_text=custom_prompt,
                duration_seconds=duration_seconds,
                art_style=art_style
            )
            idea = {
                "youtube_title": script.get("youtube_title", script.get("title")),
                "genre_name": script.get("genre", "Custom Prompt"),
                "genre_id": "custom",
                "search_queries": [s.get("visual_description", "cinematic") for s in script.get("scenes", [])]
            }
        else:
            script = script_gen.generate_script_from_idea(
                idea=idea,
                duration_seconds=duration_seconds,
                art_style=art_style
            )

        scenes_count = len(script.get("scenes", []))
        log(f"  ⚡ [SCRIPT] Created '{script.get('title', title_hint)}' ({scenes_count} scenes, ~{duration_seconds}s target)")

        result["idea"] = idea
        result["script_title"] = script.get("title", title_hint)

        # Save script JSON
        script_path = os.path.join(config.OUTPUT_DIR, f"script_{video_id}.json")
        with open(script_path, "w") as f:
            json.dump(script, f, indent=2)

        # Step 2: Voiceover Generation (Edge-TTS)
        log("Step 2/6: Synthesizing voiceover narration (Edge-TTS)...")
        main_narration = script_gen.get_narration_text(script, for_shorts=False)
        shorts_narration = script_gen.get_narration_text(script, for_shorts=True)

        main_audio = tts_engine.generate_voiceover(
            main_narration,
            output_filename=f"main_{video_id}.mp3"
        )
        shorts_audio = tts_engine.generate_voiceover(
            shorts_narration,
            output_filename=f"shorts_{video_id}.mp3"
        )
        log("  🎙️ [VOICEOVER] Generated studio-quality Neural TTS narration with word timestamps")

        # Step 3: Stock Media Fetching
        log("Step 3/6: Fetching visual stock footage from Pexels...")
        for scene in script.get("scenes", []):
            scene["visual_description"] = inject_style_into_query(
                scene.get("visual_description", "cinematic footage"),
                art_style
            )
        if "shorts" in script and "scenes" in script["shorts"]:
            for scene in script["shorts"]["scenes"]:
                scene["visual_description"] = inject_style_into_query(
                    scene.get("visual_description", "cinematic vertical"),
                    art_style
                )

        landscape_clips = media_fetcher.fetch_all_scene_videos(script, for_tiktok=False)
        shorts_stub = {"scenes": script.get("shorts", {}).get("scenes", script.get("scenes", []))}
        portrait_clips = media_fetcher.fetch_all_scene_videos(shorts_stub, for_tiktok=True)
        log(f"  📥 [STOCK HD] Retrieved {len(landscape_clips)} landscape clips + {len(portrait_clips)} portrait clips")

        # Step 4a: Assemble Landscape Video (16:9)
        log("Step 4a/6: Assembling landscape video (1280x720) with cinematic grade & subtitles...")
        youtube_video = video_builder.build_video(
            script=script,
            scene_videos=landscape_clips,
            audio_path=main_audio,
            output_name=f"main_{video_id}",
            for_tiktok=False,
            art_style=art_style,
            output_folder=style_video_folder
        )
        log(f"  🎨 [RENDER 16:9] Landscape master assembled: {os.path.basename(youtube_video)}")

        # Step 4b: Assemble Vertical Shorts Video (9:16)
        log("Step 4b/6: Assembling vertical Shorts / TikTok video (720x1280)...")
        shorts_video = shorts_builder.build_shorts_video(
            script=script,
            scene_videos=portrait_clips,
            audio_path=shorts_audio,
            output_name=f"shorts_{video_id}",
            art_style=art_style,
            output_folder=style_video_folder
        )
        log(f"  🎨 [RENDER 9:16] Vertical viral Shorts/Reels assembled: {os.path.basename(shorts_video)}")

        # Step 4c: Thumbnail Generation
        log("Step 4c/6: Generating high-CTR thumbnail...")
        thumb_title = script.get("thumbnail_text", idea.get("youtube_title", "Viral Secret"))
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
        log(f"  🖼️ [THUMBNAIL] Generated 1280x720 graphic thumbnail: {os.path.basename(thumbnail)}")

        # Step 5: Anti-AI Metadata Sanitizer
        log("Step 5/6: Anti-AI Metadata Sanitizer running...")
        if youtube_video and os.path.exists(youtube_video):
            sanitize_video_metadata(youtube_video)
        if shorts_video and os.path.exists(shorts_video):
            sanitize_video_metadata(shorts_video)
        log("  🛡️ [ANTI-AI] Stripped synthetic markers & injected authentic camera profile")

        result["youtube_video"] = youtube_video
        result["shorts_video"]  = shorts_video
        result["thumbnail"]     = thumbnail

        # Step 6: Upload Distribution / Verification
        if dry_run:
            log(f"\n[DRY RUN] Video created successfully! (Upload skipped)")
            log(f"  📺 16:9 Landscape: {youtube_video}")
            log(f"  📱 9:16 Portrait:  {shorts_video}")
            result["status"] = "success"
            result["uploads"] = {"mode": "dry_run"}
        else:
            log("\nStep 6/6: Auto-posting to YouTube, Facebook, and TikTok...")
            uploads = upload_everywhere_v2(
                youtube_video=youtube_video,
                tiktok_video=shorts_video,
                script=script,
                thumbnail_path=thumbnail,
                shorts_video=shorts_video
            )
            result["uploads"] = uploads

            # Add to YouTube playlist
            yt_id = uploads.get("youtube_main")
            shorts_id = uploads.get("youtube_shorts")
            if yt_id:
                try:
                    playlist_id = get_or_create_playlist(art_style)
                    if playlist_id:
                        add_video_to_playlist(playlist_id, yt_id)
                except Exception as pe:
                    log(f"[PLAYLIST] Playlist add skipped: {pe}")

            record_upload(
                art_style=art_style,
                youtube_id=yt_id,
                shorts_id=shorts_id,
                title=idea.get("youtube_title", "Video")
            )
            result["status"] = "success"

        # Zero-Storage Mode Cleanup
        if not dry_run and getattr(config, "AUTO_CLEANUP_AFTER_UPLOAD", True):
            log("\nZero-Storage Auto-Cleanup executing...")
            cleanup_post_upload(result)

        log(f"\n✅ Finished successfully: '{idea.get('youtube_title', title_hint)}'!")

    except Exception as e:
        import traceback
        log(f"\n❌ ERROR during video generation: {e}")
        traceback.print_exc()
        result["status"] = "error"
        result["error"]  = str(e)

    return result


def run_prompt_batch(prompt=None, num_videos=1, duration=None, art_style=None,
                     duration_seconds=60, dry_run=False, log_callback=None, auto_queue=False, cancel_check=None):
    """
    Run video generation for N videos from a single prompt or auto trending topics.
    Supports dynamic video count (1 to 40+), ultra-lean prompt decomposition,
    daily posting queue enrollment, and live cancellation.
    """
    def log(msg):
        print(msg)
        if log_callback:
            log_callback(msg)

    if duration is not None:
        duration_seconds = duration

    create_output_dirs()
    if not check_api_keys():
        return None

    (idea_engine, _, _, _, _, _, _,
     get_current_style, advance_video_count, _,
     _, get_style_genre_overrides,
     _, _, get_style_output_folder, _,
     _, _) = _import_modules()

    if isinstance(art_style, str):
        if art_style != "auto":
            try:
                from art_style_manager import ART_STYLES
                art_style = next((s for s in ART_STYLES if s["id"] == art_style), None)
            except Exception:
                art_style = None
        else:
            art_style = None

    if not art_style:
        art_style = get_current_style()

    start = datetime.datetime.now()
    timestamp = start.strftime("%Y%m%d_%H%M%S")

    log("\n" + "=" * 60)
    log(f"  AI CONTENT MACHINE — {start.strftime('%Y-%m-%d %H:%M')}")
    log(f"  Prompt:           {prompt if prompt else 'Auto-Trending Topics'}")
    log(f"  Video Quantity:   {num_videos} Video{'s' if num_videos > 1 else ''}")
    log(f"  Target Duration:  {duration_seconds}s")
    log(f"  Art Style:        {art_style['name']}")
    log(f"  Pipeline Mode:    {'Dry Run (Local Only)' if dry_run else 'Live Production & Auto-Post'}")
    if auto_queue:
        log("  Daily Scheduler:  ✅ Auto-enroll into Daily Posting Queue")
    log("=" * 60)

    if cancel_check and cancel_check():
        log("[ABORTED] Batch generation was cancelled before starting.")
        return []

    ideas = []
    if prompt:
        if num_videos == 1:
            ideas = [{"custom_prompt": prompt}]
        else:
            # Ultra-Lean Prompt Decomposition into N distinct angles (~50 tokens / vid)
            from google_flow_engine import expand_prompt_into_batch_angles
            log(f"⚡ [BATCH EXPANDER] Decomposing '{prompt}' into {num_videos} unique angles (~50 tokens / vid)...")
            concepts = expand_prompt_into_batch_angles(prompt, num_videos=num_videos, art_style=art_style)
            ideas = [{"micro_concept": c, "custom_prompt": c.get("title", prompt)} for c in concepts]
    else:
        genre_overrides = get_style_genre_overrides(art_style)
        ideas = idea_engine.generate_unlimited_ideas(num_videos=num_videos, genre_overrides=genre_overrides)

    all_results = []
    for i, idea in enumerate(ideas, 1):
        if cancel_check and cancel_check():
            log(f"\n[ABORTED] Batch generation cancelled by user. Stopped at video {i-1}/{num_videos}.")
            break
        vid_id = f"{timestamp}_{i}"
        c_prompt = idea.get("custom_prompt") if isinstance(idea, dict) and "micro_concept" not in idea else None
        res = run_single_video(
            idea=idea,
            custom_prompt=c_prompt,
            video_id=vid_id,
            art_style=art_style,
            duration_seconds=duration_seconds,
            dry_run=dry_run,
            log_callback=log_callback
        )
        all_results.append(res)
        if cancel_check and cancel_check():
            log(f"\n[ABORTED] Batch generation cancelled by user. Stopped at video {i}/{num_videos}.")
            break

    # Auto-enroll in daily scheduled deployment queue if requested
    if auto_queue and all_results:
        from scheduler import add_to_scheduled_queue
        added = add_to_scheduled_queue(all_results)
        log(f"\n📅 [DAILY QUEUE] Enrolled {added} video(s) into Daily Scheduler Deployment Queue!")

    # Update style rotation
    success_count = sum(1 for r in all_results if r.get("status") == "success")
    if success_count > 0 and not dry_run:
        advance_video_count(success_count)

    # Save run report in output/
    report_path = os.path.join(config.OUTPUT_DIR, f"run_report_{timestamp}.json")
    with open(report_path, "w") as f:
        json.dump(all_results, f, indent=2)

    elapsed = (datetime.datetime.now() - start).seconds
    log(f"\n{'='*60}")
    log(f"🎉 ALL VIDEOS IN BATCH FINISHED: {success_count}/{num_videos} videos created in {elapsed//60}m {elapsed%60}s!")
    log(f"📁 Report saved: {os.path.basename(report_path)}")
    log(f"{'='*60}\n")

    return all_results


def run_batch(num_videos=1, dry_run=False):
    """Backward compatibility entry point for scheduler."""
    return run_prompt_batch(
        prompt=None,
        num_videos=num_videos,
        duration_seconds=getattr(config, "VIDEO_DURATION_SECONDS", 60),
        dry_run=dry_run
    )


if __name__ == "__main__":
    dry_run = "--dry-run" in sys.argv
    count = 1
    duration = getattr(config, "VIDEO_DURATION_SECONDS", 60)
    user_prompt = None

    for arg in sys.argv:
        if arg.startswith("--count="):
            try:
                count = int(arg.split("=")[1])
            except ValueError:
                pass
        elif arg.startswith("--prompt="):
            user_prompt = arg.split("=", 1)[1]
        elif arg.startswith("--duration="):
            try:
                duration = int(arg.split("=")[1])
            except ValueError:
                pass

    run_prompt_batch(
        prompt=user_prompt,
        num_videos=count,
        duration_seconds=duration,
        dry_run=dry_run
    )
