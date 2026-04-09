"""
video_effects.py
================
Cinematic quality effects that make free stock footage look like Veo AI.

Techniques used:
  1. Ken Burns effect — slow pan/zoom makes static clips feel alive
  2. Style-driven color grading — each art style has unique look
  3. Cinematic letterbox — 2.39:1 black bars (optional per style)
  4. Film grain overlay — subtle texture adds production value
  5. Warm/cool tint shifting — unified color temperature per video

All effects are applied using Pillow + NumPy (free, no GPU needed).
Processing is optimised to be fast: we process frames in batches.
"""

import os
import math
import random
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw

if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS


# ── KEN BURNS EFFECT ─────────────────────────────────────────────────────────

def _ease(p):
    """
    Cubic smoothstep easing: 3p² - 2p³
    Starts slow, accelerates, ends slow — far more cinematic than linear.
    p must be in [0, 1].
    """
    p = max(0.0, min(1.0, p))
    return p * p * (3.0 - 2.0 * p)


def ken_burns_clip(clip, style="zoom_in"):
    """
    Apply Ken Burns (slow pan/zoom) to a MoviePy clip.
    Makes static stock footage look dynamic and cinematic.

    Styles:
      zoom_in   — slowly zoom toward center
      zoom_out  — slowly zoom away from center
      pan_right — slowly slide right
      pan_left  — slowly slide left
      drift     — slow diagonal drift (most cinematic)

    Args:
        clip: MoviePy VideoClip
        style: which movement to apply

    Returns:
        Modified MoviePy VideoClip
    """
    w, h = clip.w, clip.h
    duration = clip.duration

    # Maximum zoom/pan: 8% of frame size (subtle but visible)
    MAX_ZOOM = 0.08
    MAX_PAN  = 0.06

    if style == "zoom_in":
        def make_frame(t):
            progress = _ease(t / max(duration, 0.001))
            zoom = 1.0 + MAX_ZOOM * progress
            frame = clip.get_frame(t)
            return _apply_zoom(frame, w, h, zoom)

    elif style == "zoom_out":
        def make_frame(t):
            progress = _ease(t / max(duration, 0.001))
            zoom = 1.0 + MAX_ZOOM * (1.0 - progress)
            frame = clip.get_frame(t)
            return _apply_zoom(frame, w, h, zoom)

    elif style == "pan_right":
        def make_frame(t):
            progress = _ease(t / max(duration, 0.001))
            offset_x = int(w * MAX_PAN * progress)
            frame = clip.get_frame(t)
            return _apply_pan(frame, w, h, offset_x, 0)

    elif style == "pan_left":
        def make_frame(t):
            progress = _ease(t / max(duration, 0.001))
            offset_x = -int(w * MAX_PAN * progress)
            frame = clip.get_frame(t)
            return _apply_pan(frame, w, h, offset_x, 0)

    else:  # drift
        drift_x = random.choice([-1, 1])
        drift_y = random.choice([-1, 1])
        def make_frame(t):
            progress = _ease(t / max(duration, 0.001))
            ox = int(w * MAX_PAN * 0.5 * progress * drift_x)
            oy = int(h * MAX_PAN * 0.3 * progress * drift_y)
            zoom = 1.0 + MAX_ZOOM * 0.5 * progress
            frame = clip.get_frame(t)
            frame = _apply_zoom(frame, w, h, zoom)
            return _apply_pan(frame, w, h, ox, oy)

    from moviepy.editor import VideoClip
    return VideoClip(make_frame, duration=duration).set_fps(clip.fps or 24)


def _apply_zoom(frame, w, h, zoom):
    """Zoom into center of frame."""
    new_w = int(w * zoom)
    new_h = int(h * zoom)
    img = Image.fromarray(frame).resize((new_w, new_h), Image.LANCZOS)
    left = (new_w - w) // 2
    top  = (new_h - h) // 2
    img  = img.crop((left, top, left + w, top + h))
    return np.array(img)


def _apply_pan(frame, w, h, offset_x, offset_y):
    """Pan the frame by offset."""
    img  = Image.fromarray(frame)
    # Expand slightly so we can pan without showing edges
    pad  = max(abs(offset_x), abs(offset_y)) + 4
    img  = img.resize((w + pad*2, h + pad*2), Image.LANCZOS)
    left = pad + offset_x
    top  = pad + offset_y
    left = max(0, min(left, pad*2))
    top  = max(0, min(top, pad*2))
    img  = img.crop((left, top, left + w, top + h))
    return np.array(img)


def pick_ken_burns_style():
    """Pick a random Ken Burns movement style."""
    return random.choice(["zoom_in", "zoom_out", "pan_right", "pan_left", "drift"])


# ── STYLE-DRIVEN COLOR GRADING ────────────────────────────────────────────────

def apply_style_color_grade(clip, color_grade_params):
    """
    Apply the art style's color grade to a clip.
    Much more precise than the generic grade in video_builder.py.

    color_grade_params keys:
      contrast    float  (1.0 = no change, 1.4 = punchy)
      saturation  float  (0.7 = desaturated, 1.5 = vivid)
      sharpness   float  (1.0 = normal, 1.3 = crisp)
      brightness  float  (1.0 = normal)
      tint        str    ("warm", "cold", "none")
      tint_strength float (0 - 0.3)

    Returns modified clip.
    """
    contrast   = color_grade_params.get("contrast", 1.2)
    saturation = color_grade_params.get("saturation", 1.1)
    sharpness  = color_grade_params.get("sharpness", 1.1)
    brightness = color_grade_params.get("brightness", 1.0)
    tint       = color_grade_params.get("tint", "none")
    tint_str   = color_grade_params.get("tint_strength", 0)

    def grade_frame(frame):
        img = Image.fromarray(frame)
        img = ImageEnhance.Contrast(img).enhance(contrast)
        img = ImageEnhance.Color(img).enhance(saturation)
        img = ImageEnhance.Sharpness(img).enhance(sharpness)
        img = ImageEnhance.Brightness(img).enhance(brightness)

        if tint != "none" and tint_str > 0:
            img = _apply_tint(img, tint, tint_str)

        return np.array(img)

    return clip.fl_image(grade_frame)


def _apply_tint(img, tint_type, strength):
    """Apply warm (orange) or cold (blue) color tint to an image."""
    arr = np.array(img, dtype=np.float32)

    if tint_type == "warm":
        # Boost reds/greens, reduce blues
        arr[:, :, 0] = np.clip(arr[:, :, 0] * (1 + strength * 0.4), 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * (1 + strength * 0.15), 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * (1 - strength * 0.25), 0, 255)
    elif tint_type == "cold":
        # Reduce reds, boost blues
        arr[:, :, 0] = np.clip(arr[:, :, 0] * (1 - strength * 0.25), 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * (1 + strength * 0.05), 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * (1 + strength * 0.35), 0, 255)

    return Image.fromarray(arr.astype(np.uint8))


# ── CINEMATIC LETTERBOX ───────────────────────────────────────────────────────

def add_letterbox(clip, bar_ratio=0.105):
    """
    Add cinematic black letterbox bars (2.39:1 aspect ratio).
    Only called when style has letterbox=True.

    bar_ratio: fraction of height to cover with black bars
               0.105 = about 10.5% top and bottom = 2.39:1 ratio at 16:9
    """
    w, h = clip.w, clip.h
    bar_h = int(h * bar_ratio)

    bar_arr = np.zeros((h, w, 4), dtype=np.uint8)
    bar_arr[:bar_h, :, 3]  = 255   # top bar fully opaque
    bar_arr[-bar_h:, :, 3] = 255   # bottom bar fully opaque

    from moviepy.editor import ImageClip, CompositeVideoClip
    bar_clip = (ImageClip(bar_arr, ismask=False)
                .set_duration(clip.duration))

    return CompositeVideoClip([clip, bar_clip])


# ── VIGNETTE ──────────────────────────────────────────────────────────────────

def build_vignette(width, height, strength=110):
    """
    Build a radial vignette overlay as an RGBA numpy array.
    Used by video_builder.py to darken video edges.
    strength: 0-255, higher = darker vignette
    """
    cx, cy = width / 2, height / 2
    Y, X   = np.mgrid[0:height, 0:width].astype(np.float32)
    dist   = np.sqrt(((X - cx) / cx) ** 2 + ((Y - cy) / cy) ** 2)
    dist   = np.clip(dist, 0, 1)
    alpha  = (np.power(dist, 2.2) * strength).astype(np.uint8)
    rgba   = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[:, :, 3] = alpha
    return rgba


# ── FILM GRAIN ────────────────────────────────────────────────────────────────

_GRAIN_CACHE = {}

def add_film_grain(clip, intensity=8):
    """
    Add subtle film grain for a cinematic/analog feel.
    Intensity 5-10 is barely visible but adds texture.
    Intensity 20+ is a heavy grain effect.

    Uses pre-computed noise to avoid per-frame recalculation.
    """
    w, h = clip.w, clip.h
    cache_key = (w, h, intensity)

    if cache_key not in _GRAIN_CACHE:
        # Pre-compute grain array once
        rng  = np.random.default_rng(42)
        grain = rng.integers(-intensity, intensity + 1,
                              size=(h, w, 3), dtype=np.int16)
        _GRAIN_CACHE[cache_key] = grain

    grain = _GRAIN_CACHE[cache_key]

    def add_grain_frame(frame):
        arr = frame.astype(np.int16) + grain
        return np.clip(arr, 0, 255).astype(np.uint8)

    return clip.fl_image(add_grain_frame)


# ── COMBINED STYLE PROCESSOR ──────────────────────────────────────────────────

def apply_all_style_effects(clip, art_style, enable_ken_burns=True, enable_grain=True):
    """
    Apply the full visual treatment for an art style to a clip.

    This is called once per scene in video_builder.py.
    Replaces the generic apply_color_grade() with a richer pipeline.

    Args:
        clip: Raw stock footage MoviePy clip
        art_style: dict from art_style_manager.ART_STYLES
        enable_ken_burns: Apply slow pan/zoom (recommended)
        enable_grain: Apply film grain (recommended)

    Returns:
        Fully processed MoviePy clip
    """
    # 1. Ken Burns movement
    if enable_ken_burns and clip.duration >= 2:
        try:
            kb_style = pick_ken_burns_style()
            clip = ken_burns_clip(clip, style=kb_style)
        except Exception as e:
            print(f"[EFFECTS] Ken Burns skipped: {e}")

    # 2. Style color grade
    try:
        cg = art_style.get("color_grade", {})
        if cg:
            clip = apply_style_color_grade(clip, cg)
    except Exception as e:
        print(f"[EFFECTS] Color grade skipped: {e}")

    # 3. Film grain
    if enable_grain:
        try:
            clip = add_film_grain(clip, intensity=6)
        except Exception as e:
            print(f"[EFFECTS] Film grain skipped: {e}")

    return clip


# ── TEST ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("video_effects.py loaded OK")
    print("Available Ken Burns styles: zoom_in, zoom_out, pan_right, pan_left, drift")
    print("apply_all_style_effects(clip, art_style) — use this in video_builder.py")
