#!/usr/bin/env python3
"""
letter.py — Zero-dependency 24-bit ANSI terminal animation.
A sealed golden ASCII envelope opens to reveal a personal letter,
then dissolves into a blooming crimson rose with drifting petals.

Run:
    python3 letter.py

Options:
    python3 letter.py --once
    python3 letter.py --hd       # HD half-block + bloom mode (default)
    python3 letter.py --classic  # classic character-matrix mode
    python3 letter.py --line1 "My dear nikkaa," --line2 "some words fade,"
    python3 letter.py --fps 60 --speed 1.0
    python3 letter.py --at 6.8   # hold on a specific second (0..17)
    python3 letter.py --ascii    # pure ASCII glyphs (implies --classic)
"""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import shutil
import sys
import time
from typing import List, Optional, Tuple

RGB = Tuple[int, int, int]

TOTAL_DURATION = 17.0
RESET = "\x1b[0m"
HIDE_CURSOR = "\x1b[?25l"
SHOW_CURSOR = "\x1b[?25h"
ALT_ENTER = "\x1b[?1049h"
ALT_EXIT = "\x1b[?1049l"
HOME = "\x1b[H"
CLEAR = "\x1b[2J"

# Uniform-width density character tiers
GLYPH_SPARSE = ".:-+=*"
GLYPH_MID = "acemnosruvwxz1234567890+=*#"
GLYPH_BRIGHT = "0123456789ABCDEFGHKMNOPQRSTUVWXYZ@#$%8BWM"

DEFAULT_LINES = (
    "My dear nikkaa,",
    "some words fade,",
    "but a rose",
    "blooms for you",
)
DEFAULT_CREDIT = "letter.py · 2026"

# 6 concentric ruffled petal layers for the rose
PETAL_LAYERS = (
    (0.23, 3, 0.12, 0.55, 0.08, 0.96),
    (0.38, 4, 0.11, 1.45, 0.07, 0.94),
    (0.54, 5, 0.10, 2.15, 0.06, 0.92),
    (0.70, 5, 0.095, 0.75, 0.07, 0.94),
    (0.85, 6, 0.10, 2.55, 0.08, 0.96),
    (1.00, 6, 0.085, 1.20, 0.10, 0.98),
)


def build_code_lines(line1: str) -> List[Tuple[int, str, float, float]]:
    ink_text = f"{line1} a rose blooms for you" if line1 else "a rose blooms for you"
    return [
        (48, "def envelope(t):", 0.00, 0.75),
        (49, '    """Sealed letter with a wax heart."""', 0.75, 1.95),
        (50, "    u = (x - cx) / hw", 1.95, 2.55),
        (51, "    v = (y - cy) / hh", 2.55, 3.15),
        (52, "    flap = -1 + 1.25 * math.cos(angle)", 3.15, 3.90),
        (53, "    seal = math.hypot(x - cx, y - tip) < 54", 3.90, 4.70),
        (54, "    lum[seal] = 0.68 + 0.2 * glow", 4.70, 5.35),
        (55, "", 5.35, 5.45),
        (56, "def paper(rise):", 5.45, 5.95),
        (57, "    top = cy + 10 - 520 * rise", 5.95, 6.60),
        (58, "    lum[inside] = 0.62     # cream page", 6.60, 7.45),
        (59, f'    ink = "{ink_text}"', 7.45, 8.35),
        (60, "", 8.35, 8.50),
        (61, "def rose(bloom):", 8.50, 9.10),
        (62, "    for k in range(6):", 9.10, 9.75),
        (63, "        edge = r[k] * (1 + 0.1 * cos(m[k] * theta))", 9.75, 11.10),
        (64, "        petal = rho <= edge", 11.10, 11.80),
        (65, "        lum[petal] = 0.3 + 0.55 * (rho / edge) ** 2", 11.80, 12.95),
        (66, "    lum[rho < 0.2] += 0.25 * sin(8 * theta + 22 * rho)", 12.95, 13.90),
        (67, "", 13.90, 14.00),
        (68, "for frame in range(510):", 14.00, 14.50),
        (69, "    scene(frame / 30)", 14.50, 15.00),
        (70, "    glow = blur(frame, sigma=12)", 15.00, 15.50),
        (71, "    write(frame + glow)", 15.50, 16.25),
    ]


# ---------------------------------------------------------------------------
# Math & color helpers
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def clamp_byte(v: float) -> int:
    n = int(round(v))
    if n < 0:
        return 0
    if n > 255:
        return 255
    return n


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 0.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    x = clamp(t)
    return 1.0 - (1.0 - x) ** 3


def ease_out_quart(t: float) -> float:
    x = clamp(t)
    return 1.0 - (1.0 - x) ** 4


def ease_in_out_cubic(t: float) -> float:
    x = clamp(t)
    if x < 0.5:
        return 4.0 * x * x * x
    return 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def hash1(i: int) -> float:
    n = ((i + 1) * 2654435761) & 0xFFFFFFFF
    n = ((n ^ (n >> 15)) * 2246822519) & 0xFFFFFFFF
    return ((n ^ (n >> 13)) & 0xFFFFFFFF) / 4294967296.0


def hash2(x: int, y: int) -> float:
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4294967296.0


def pick_glyph(lum: float, seed: float, flicker_bucket: int) -> str:
    if lum < 0.16:
        charset = GLYPH_SPARSE
    elif lum < 0.58:
        charset = GLYPH_MID
    else:
        charset = GLYPH_BRIGHT
    idx = int(hash1(int(seed * 9973) + flicker_bucket) * len(charset))
    return charset[idx % len(charset)]


def dist_to_seg(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    vx = bx - ax
    vy = by - ay
    wx = px - ax
    wy = py - ay
    len_sq = vx * vx + vy * vy
    t = clamp((wx * vx + wy * vy) / len_sq) if len_sq > 0.0 else 0.0
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def in_triangle(
    px: float, py: float,
    ax: float, ay: float,
    bx: float, by: float,
    cx: float, cy: float,
) -> bool:
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    has_neg = d1 < 0.0 or d2 < 0.0 or d3 < 0.0
    has_pos = d1 > 0.0 or d2 > 0.0 or d3 > 0.0
    return not (has_neg and has_pos)


def heart_field(x: float, y: float) -> float:
    px = x * 1.12
    py = -y * 1.12 + 0.16
    a = px * px + py * py - 0.56
    return a * a * a - px * px * (py ** 3) * 1.45


def rose_crown_radius(theta: float) -> float:
    top_bump = 0.06 * math.exp(-((math.sin((theta + math.pi * 0.5) * 0.5)) ** 2) * 8.0)
    wave = (
        0.048 * math.cos(5.0 * theta + 1.05)
        + 0.032 * math.sin(3.0 * theta - 0.35)
        + 0.018 * math.cos(8.0 * theta + 1.9)
    )
    bottom_taper = -0.16 * (max(0.0, math.sin(theta)) ** 2.0)
    return 0.98 + wave + top_bump + bottom_taper


def quantize_rgb(r: float, g: float, b: float) -> RGB:
    # Step by 4 to keep ANSI output compact while preserving smooth 24-bit color
    return (
        (clamp_byte(r) >> 2) << 2,
        (clamp_byte(g) >> 2) << 2,
        (clamp_byte(b) >> 2) << 2,
    )


def scale_rgb(rgb: RGB, alpha: float) -> RGB:
    a = clamp(alpha)
    return quantize_rgb(rgb[0] * a, rgb[1] * a, rgb[2] * a)


def gold_color(lum: float) -> RGB:
    t = clamp(lum)
    return quantize_rgb(
        lerp(56, 250, t ** 0.78),
        lerp(42, 226, t ** 0.88),
        lerp(18, 154, t ** 1.18),
    )


def paper_color(lum: float) -> RGB:
    t = clamp(lum)
    return quantize_rgb(
        lerp(46, 240, t ** 0.82),
        lerp(36, 214, t ** 0.90),
        lerp(22, 164, t ** 1.05),
    )


def seal_color(lum: float, heart_boost: bool = False) -> RGB:
    t = clamp(lum)
    r = lerp(68, 255, t ** 0.65)
    g = lerp(12, 122, t ** 1.55)
    b = lerp(16, 116, t ** 1.65)
    if heart_boost:
        r += 42
        g += 28
        b += 24
    return quantize_rgb(r, g, b)


def rose_petal_color(lum: float, rim_boost: float = 0.0) -> RGB:
    t = clamp(lum)
    r = lerp(52, 255, t ** 0.72) + rim_boost * 18
    g = lerp(8, 128, t ** 1.85) + rim_boost * 78
    b = lerp(12, 126, t ** 1.92) + rim_boost * 74
    return quantize_rgb(r, g, b)


def leaf_color(lum: float) -> RGB:
    t = clamp(lum)
    return quantize_rgb(
        lerp(18, 146, t ** 1.20),
        lerp(56, 236, t ** 0.74),
        lerp(28, 158, t ** 1.10),
    )


def phase_label(t: float) -> str:
    if t < 2.65:
        return "sealed"
    if t < 8.55:
        return "opening"
    if t < 13.55:
        return "blooming"
    return "bloomed"


def enable_windows_ansi() -> None:
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Framebuffer & scene rendering
# ---------------------------------------------------------------------------

class Precomputed:
    def __init__(self) -> None:
        # Normalized star positions (0..1)
        self.stars = [
            (
                hash1(i * 3 + 1),
                hash1(i * 3 + 2),
                0.08 + hash1(i * 11 + 3) * 0.34,
                0.7 + hash1(i * 13 + 9) * 1.9,
                hash1(i * 17 + 7) * math.tau,
                hash1(i * 19 + 11) > 0.72,
            )
            for i in range(95)
        ]

        # Normalized dissolve particles across envelope area
        self.dissolve = []
        for i in range(210):
            u = hash1(i * 11 + 3) - 0.5
            v = hash1(i * 13 + 5) - 0.5
            sx = u * 0.68
            sy = v * 0.62
            angle = math.atan2(sy, sx) + (hash1(i * 17 + 2) - 0.5) * 0.8
            spread = 0.08 + hash1(i * 19 + 7) * 0.30
            self.dissolve.append((
                sx,
                sy,
                math.cos(angle) * spread * 0.5,
                math.sin(angle) * spread * 0.6 - hash1(i * 23 + 4) * 0.08,
                GLYPH_BRIGHT[int(hash1(i * 31 + 9) * len(GLYPH_BRIGHT))],
                hash1(i * 37 + 1) * 0.45,
                hash1(i * 29 + 1) > 0.60,
            ))

        # Falling petals in normalized coordinates relative to rose center
        self.petals = [
            (-0.14, 0.06, 0.055, 0.025, 0.9, 0.4, 0.1),
            (0.08,  0.09, 0.065, 0.032, 0.8, 1.7, 0.3),
            (0.20,  0.14, 0.058, 0.028, 1.1, 2.4, 0.5),
            (-0.22, 0.16, 0.050, 0.030, 0.75, 0.9, 0.8),
            (0.14,  0.20, 0.062, 0.034, 1.0, 3.1, 0.2),
            (-0.05, 0.25, 0.070, 0.024, 0.85, 1.2, 0.7),
            (0.26,  0.28, 0.052, 0.036, 0.7, 2.0, 1.0),
            (-0.16, 0.32, 0.056, 0.026, 1.05, 4.0, 0.4),
            (0.09,  0.37, 0.068, 0.032, 0.92, 0.6, 1.2),
            (-0.28, 0.38, 0.048, 0.022, 0.8, 2.8, 0.6),
            (0.18,  0.42, 0.060, 0.028, 0.95, 1.5, 0.9),
            (-0.02, 0.46, 0.055, 0.024, 1.15, 3.6, 1.4),
        ]

        self._seed_cache_size: Tuple[int, int] = (0, 0)
        self._seeds: List[float] = []

    def get_seeds(self, w: int, h: int) -> List[float]:
        if self._seed_cache_size != (w, h):
            self._seed_cache_size = (w, h)
            self._seeds = [hash2(x, y) for y in range(h) for x in range(w)]
        return self._seeds


def put_cell(
    chars: List[str],
    fg: List[Optional[RGB]],
    bg: List[Optional[RGB]],
    w: int,
    h: int,
    x: int,
    y: int,
    ch: str,
    color: RGB,
    bg_color: Optional[RGB] = None,
) -> None:
    if 0 <= x < w and 0 <= y < h:
        idx = y * w + x
        chars[idx] = ch
        fg[idx] = color
        if bg_color is not None:
            bg[idx] = bg_color


def write_text_row(
    chars: List[str],
    fg: List[Optional[RGB]],
    bg: List[Optional[RGB]],
    w: int,
    h: int,
    x: int,
    y: int,
    text: str,
    color: RGB,
    bg_color: Optional[RGB] = None,
) -> None:
    if y < 0 or y >= h:
        return
    for i, ch in enumerate(text):
        px = x + i
        if 0 <= px < w:
            idx = y * w + px
            chars[idx] = ch
            fg[idx] = color
            if bg_color is not None:
                bg[idx] = bg_color


def render_frame(
    t: float,
    term_w: int,
    term_h: int,
    lines: Tuple[str, str, str, str],
    credit: str,
    code_lines: List[Tuple[int, str, float, float]],
    pre: Precomputed,
    fps: int,
    ascii_only: bool,
    show_code: bool,
    paused: bool,
) -> str:
    # Reserve compact bottom area for simulated code footer when tall enough
    use_code = show_code and term_h >= 28
    code_rows = 4 if use_code else 0
    header_rows = 1 if use_code else 0
    art_h = max(14, term_h - code_rows - header_rows - 1)
    art_w = max(36, term_w - 1)

    total_cells = art_w * art_h
    chars = [" "] * total_cells
    fg: List[Optional[RGB]] = [None] * total_cells
    bg: List[Optional[RGB]] = [None] * total_cells
    seeds = pre.get_seeds(art_w, art_h)

    # 1. Subtle twinkling background starfield
    star_ch = "." if ascii_only else "·"
    for sx, sy, base_a, spd, ph, warm in pre.stars:
        gx = int(sx * art_w)
        gy = int(sy * art_h)
        tw = 0.55 + 0.45 * math.sin(t * spd + ph)
        a = base_a * tw
        if warm:
            col = quantize_rgb(255 * a, 210 * a, 196 * a)
        else:
            col = quantize_rgb(215 * a, 222 * a, 236 * a)
        put_cell(chars, fg, bg, art_w, art_h, gx, gy, star_ch, col)

    glyph_count = 0
    # Coordinate scaling: terminal characters are ~2x taller than wide
    cx = art_w * 0.5
    aspect = 2.0
    unit = min(art_w * 0.92, art_h * aspect * 0.92)  # overall portrait scale

    flicker_bucket = int(t * 4.5)

    # 2. Envelope, wax heart seal, and rising paper
    env_alpha = 1.0 if t < 8.0 else 1.0 - smoothstep(8.0, 9.05, t)
    if env_alpha > 0.02:
        open_p = ease_in_out_cubic((t - 2.65) / 1.45)
        rise_p = ease_in_out_cubic((t - 3.65) / 2.20)

        cy = art_h * lerp(0.49, 0.59, rise_p)
        longest_line = max((len(s) for s in lines), default=14)
        min_hw = min(art_w * 0.44, ((longest_line + 6) / 1.66) * 0.5)
        hw = max(min_hw, min(art_w * 0.38, unit * 0.34))
        hh = min(hw * 0.62 / aspect, art_h * 0.25)
        left = cx - hw
        right = cx + hw
        top = cy - hh
        bottom = cy + hh
        tip_y = cy + hh * 0.24

        flap_angle = open_p * math.pi
        cos_a = math.cos(flap_angle)
        flap_open = open_p > 0.5
        flap_tip_y = top + ((tip_y - top) + (hh * 0.32 if flap_open else 0.0)) * cos_a

        paper_w = hw * 1.66
        paper_h = hh * 2.30
        paper_left = cx - paper_w * 0.5
        paper_right = cx + paper_w * 0.5
        paper_top = lerp(top + hh * 0.22, top - hh * 1.24, rise_p)
        paper_bottom = paper_top + paper_h

        seal_vis = clamp(1.0 - smoothstep(2.45, 3.05, t))
        seal_pulse = 0.90 + 0.10 * math.sin(t * 3.4)
        seal_r = max(2.2, hw * 0.145)
        text_alpha = smoothstep(0.32, 0.88, rise_p) * env_alpha if rise_p > 0.25 else 0.0

        min_x = max(0, int(left - 2))
        max_x = min(art_w - 1, int(right + 2))
        min_y = max(0, int(min(top, flap_tip_y, paper_top) - 2))
        max_y = min(art_h - 1, int(bottom + 2))

        for y in range(min_y, max_y + 1):
            row_stripe = 0.90 + 0.10 * math.sin(y * 1.6)
            py = y + 0.5
            for x in range(min_x, max_x + 1):
                px = x + 0.5
                seed = seeds[y * art_w + x]

                drawn = False
                lum = 0.0
                col: RGB = (0, 0, 0)
                cell_bg: Optional[RGB] = None

                # Wax heart seal (in aspect-corrected coordinates)
                if seal_vis > 0.05:
                    dx = px - cx
                    dy = (py - tip_y) * aspect
                    d = math.hypot(dx, dy)
                    if d <= seal_r:
                        nx = dx / seal_r
                        ny = dy / seal_r
                        hv = heart_field(nx * 1.15, ny * 1.15)
                        rim = smoothstep(0.70, 1.0, d / seal_r)
                        emboss = 0.28 + 0.42 * (1.0 - clamp(abs(hv) * 2.0)) if hv < 0.0 else 0.0
                        shade = 0.46 + 0.22 * (1.0 - d / seal_r) + 0.14 * (-nx * 0.5 - ny * 0.6)
                        lum = clamp(shade + rim * 0.28 + emboss * 0.34) * seal_pulse
                        col = seal_color(lum, heart_boost=hv < 0.03)
                        cell_bg = scale_rgb((82, 12, 18), seal_vis * env_alpha)
                        drawn = not (seal_vis < 0.99 and seed > seal_vis)

                # Main envelope rectangle
                if not drawn and left <= px <= right and top <= py <= bottom:
                    d_left = abs(px - left)
                    d_right = abs(px - right)
                    d_bottom = abs(py - bottom)
                    d_top = abs(py - top)
                    # Convert crease distances into approximate visual x-units
                    d_bl = dist_to_seg(px, py * aspect, left, bottom * aspect, cx, (cy - 0.1) * aspect)
                    d_br = dist_to_seg(px, py * aspect, right, bottom * aspect, cx, (cy - 0.1) * aspect)
                    d_tl = dist_to_seg(px, py * aspect, left, top * aspect, cx, flap_tip_y * aspect)
                    d_tr = dist_to_seg(px, py * aspect, right, top * aspect, cx, flap_tip_y * aspect)

                    in_top_flap = (not flap_open) and in_triangle(px, py, left, top, right, top, cx, flap_tip_y)
                    in_bot_tri = in_triangle(px, py, left, bottom, right, bottom, cx, cy - 0.1)
                    in_side_tri = (
                        in_triangle(px, py, left, top, left, bottom, cx, cy - 0.1)
                        or in_triangle(px, py, right, top, right, bottom, cx, cy - 0.1)
                    )
                    on_paper = (
                        rise_p > 0.02
                        and paper_left <= px <= paper_right
                        and paper_top <= py <= paper_bottom
                    )
                    occluded = in_bot_tri or in_side_tri

                    if in_top_flap:
                        u = (px - cx) / max(1.0, hw)
                        v = (py - top) / max(1.0, tip_y - top)
                        bevel = min(d_tl, d_tr, d_top * aspect)
                        edge_glow = (1.0 - bevel / 1.45) * 0.62 if bevel < 1.45 else 0.0
                        lum = (0.34 + 0.20 * (1.0 - clamp(v)) + 0.14 * (1.0 - abs(u)) + edge_glow) * row_stripe
                        col = gold_color(lum)
                        drawn = True
                    elif on_paper and not occluded and py < max(top + 0.5, cy - 0.1):
                        d_pb = min(abs(px - paper_left), abs(px - paper_right), abs(py - paper_top) * aspect)
                        b_glow = (1.0 - d_pb / 1.35) * 0.52 if d_pb < 1.35 else 0.0
                        lum = (0.42 + 0.12 * row_stripe + b_glow) * (0.88 + 0.12 * math.sin(py * 0.9))
                        col = paper_color(lum)
                        drawn = True
                    elif occluded or (not flap_open and py >= top):
                        border = min(d_left, d_right, d_bottom * aspect)
                        b_glow = (1.0 - border / 1.45) * 0.62 if border < 1.45 else 0.0
                        f_min = min(d_bl, d_br)
                        f_glow = (1.0 - f_min / 1.45) * 0.54 if f_min < 1.45 else 0.0
                        inner = 0.38 if in_bot_tri else 0.29
                        vig = 1.0 - math.hypot((px - cx) / max(1.0, hw), (py - cy) / max(1.0, hh)) * 0.20
                        lum = (inner * vig + b_glow + f_glow) * row_stripe
                        if not in_bot_tri and not in_side_tri and d_top * aspect < 1.2:
                            lum = 0.62
                        col = gold_color(lum)
                        drawn = True
                    elif flap_open:
                        lum = 0.20 + 0.05 * row_stripe
                        col = quantize_rgb(lum * 168, lum * 72, lum * 68)
                        drawn = True

                # Rising paper peeking above envelope
                if (
                    not drawn
                    and rise_p > 0.02
                    and paper_left <= px <= paper_right
                    and paper_top <= py <= top
                ):
                    d_pb = min(abs(px - paper_left), abs(px - paper_right), abs(py - paper_top) * aspect)
                    b_glow = (1.0 - d_pb / 1.35) * 0.58 if d_pb < 1.35 else 0.0
                    p_shade = 0.40 + 0.12 * (1.0 - (py - paper_top) / max(1.0, paper_h))
                    lined = 0.87 + 0.13 * math.sin(py * 0.9)
                    lum = p_shade * lined + b_glow
                    if text_alpha > 0.05:
                        rel_y = (py - paper_top) / max(1.0, paper_h)
                        if 0.12 < rel_y < 0.72:
                            lum *= lerp(1.0, 0.56, text_alpha)
                    col = paper_color(lum)
                    drawn = True

                # Open top flap peeking above rising paper
                if (
                    not drawn
                    and flap_open
                    and in_triangle(px, py, left, top, right, top, cx, flap_tip_y)
                ):
                    d_edge = min(
                        dist_to_seg(px, py * aspect, left, top * aspect, cx, flap_tip_y * aspect),
                        dist_to_seg(px, py * aspect, right, top * aspect, cx, flap_tip_y * aspect),
                    )
                    if d_edge < 1.5:
                        lum = 0.48 + (1.0 - d_edge / 1.5) * 0.55
                        col = gold_color(lum)
                    else:
                        lum = 0.30 + 0.08 * row_stripe
                        col = quantize_rgb(lum * 172, lum * 74, lum * 70)
                    drawn = True

                if not drawn:
                    continue

                ch = pick_glyph(lum, seed, flicker_bucket)
                put_cell(chars, fg, bg, art_w, art_h, x, y, ch, scale_rgb(col, env_alpha), cell_bg)
                glyph_count += 1

        # Crisp readable letter message overlay on rising paper
        if text_alpha > 0.08:
            p_top_i = int(round(paper_top))
            p_left_i = int(round(paper_left))
            p_w_i = max(1, int(round(paper_w)))
            p_h_i = max(1, int(round(paper_h)))

            msg_specs = (
                (lines[0], 0.21, "left", 4.15),
                (lines[1], 0.41, "center", 4.55),
                (lines[2], 0.55, "center", 4.90),
                (lines[3], 0.69, "center", 5.25),
            )
            for msg_text, frac_y, align, delay in msg_specs:
                if not msg_text:
                    continue
                fade = smoothstep(delay, delay + 0.65, t) * text_alpha
                if fade <= 0.05:
                    continue
                ty = p_top_i + max(1, int(round(p_h_i * frac_y)))
                if align == "left":
                    tx = p_left_i + max(2, int(p_w_i * 0.08))
                else:
                    tx = p_left_i + max(0, (p_w_i - len(msg_text)) // 2)
                text_col = scale_rgb((255, 248, 232), fade)
                text_bg = scale_rgb((22, 18, 12), fade * 0.85)
                # Pad 1 dark cell on either side for instant readability over ASCII
                write_text_row(
                    chars, fg, bg, art_w, art_h,
                    tx - 1, ty, f" {msg_text} ", text_col, text_bg,
                )

    # 3. Dissolve transition particles
    if 8.15 <= t <= 10.60:
        p = clamp((t - 8.15) / 2.25)
        span_x = art_w * 0.86
        span_y = art_h * 0.86
        for sx, sy, tx, ty, ch, life_start, is_crimson in pre.dissolve:
            local = clamp((p - life_start * 0.45) / 0.72)
            if local <= 0.0 or local >= 1.0:
                continue
            eased = ease_in_out_cubic(local)
            px = cx + lerp(sx, tx, eased) * span_x + math.sin(t * 2.5 + life_start * 20.0) * 0.8
            py = art_h * 0.44 + lerp(sy, ty, eased) * span_y
            a = math.sin(local * math.pi)
            if a < 0.08:
                continue
            col = scale_rgb((246, 94, 106) if is_crimson else (238, 202, 130), a)
            put_cell(chars, fg, bg, art_w, art_h, int(round(px)), int(round(py)), ch, col)
            glyph_count += 1

    # 4. Blooming & bloomed ASCII rose + sepals + stem
    if t >= 9.15:
        bloom_raw = clamp((t - 9.45) / 4.15)
        bloom = ease_out_cubic(bloom_raw)
        stem_p = ease_out_quart((t - 9.25) / 2.20)
        sepal_p = smoothstep(0.45, 0.85, bloom_raw)
        sway = math.sin((t - 13.0) * 0.95) * 0.75 if t > 13.0 else 0.0

        head_cx = cx + sway
        head_cy = art_h * 0.36
        max_r = min(art_w * 0.25, art_h * aspect * 0.255)
        stem_top = head_cy + (max_r * 0.82) / aspect
        stem_len = max(4.0, (art_h - stem_top - 4.0) * 0.94)
        stem_bot = stem_top + stem_len * stem_p
        mist_a = smoothstep(9.15, 10.10, t)

        min_x = max(0, int(head_cx - max_r - 3))
        max_x = min(art_w - 1, int(head_cx + max_r + 3))
        min_y = max(0, int(head_cy - (max_r / aspect) - 2))
        max_y = min(art_h - 1, int(stem_bot + 2))

        for y in range(min_y, max_y + 1):
            py = y + 0.5
            for x in range(min_x, max_x + 1):
                px = x + 0.5
                seed = seeds[y * art_w + x]

                drawn = False
                lum = 0.0
                col = (0, 0, 0)
                local_a = mist_a

                dx = px - head_cx
                dy = (py - head_cy) * aspect * 0.96
                dist = math.hypot(dx, dy)
                theta = math.atan2(dy, dx)
                crown = rose_crown_radius(theta)
                rho = dist / max(0.001, max_r * crown)

                # Rose head: 6 concentric ruffled petal layers
                if rho <= 1.04 and bloom > 0.01:
                    t_rot = theta + (1.0 - bloom) * 0.55
                    if rho <= lerp(0.18, 1.02, bloom):
                        found = None
                        for k, (lr, lm, lamp, lphase, lbase, lrim) in enumerate(PETAL_LAYERS):
                            lg = clamp((bloom - k * 0.085) / 0.52)
                            if lg <= 0.02:
                                continue
                            scaled_r = lr * lerp(0.35, 1.0, ease_out_cubic(lg))
                            edge = scaled_r * (1.0 + lamp * math.cos(lm * t_rot + lphase))
                            if rho <= edge:
                                found = (k, lbase, lrim, clamp(rho / max(0.001, edge)))
                                break

                        if found is not None:
                            k, lbase, lrim, frac = found
                            p_lum = lbase + (lrim - lbase) * (frac ** 2.35)
                            p_lum *= 0.42 + 0.58 * smoothstep(0.0, 0.32, frac)
                            edge_line = smoothstep(0.80, 0.99, frac)
                            p_lum += edge_line * 0.30
                            if rho < 0.36:
                                swirl = math.sin(7.0 * t_rot + 26.0 * rho - t * 0.45)
                                p_lum += 0.28 * max(-0.4, swirl) * (1.0 - rho / 0.36)
                            light_dir = clamp(0.92 - (dx / max_r) * 0.12 - (dy / max_r) * 0.18, 0.66, 1.18)
                            p_lum *= light_dir
                            rim_boost = edge_line * (0.95 if k == 5 else 0.72)
                            if k == 5 and frac > 0.94:
                                local_a *= smoothstep(1.0, 0.91, frac)
                            if not (bloom_raw < 0.35 and seed > 0.38 + bloom_raw * 1.8):
                                lum = clamp(p_lum, 0.08, 1.0)
                                col = rose_petal_color(lum, rim_boost)
                                drawn = True

                # Green sepals directly below rose head
                if not drawn and sepal_p > 0.02:
                    sep_y_base = head_cy + (max_r * 0.87) / aspect
                    dy_sep = (py - sep_y_base) * aspect
                    if -2.5 <= dy_sep <= 3.0:
                        adx = abs(px - head_cx)
                        span_l = max_r * 0.58 * sepal_p
                        span_r = max_r * 0.50 * sepal_p
                        in_l = px <= head_cx and adx <= span_l and abs(dy_sep + (adx / max(1.0, span_l)) ** 2 * 1.4) < 1.65 * (1.0 - adx / max(1.0, span_l * 1.25))
                        in_r = px >= head_cx and adx <= span_r and abs(dy_sep + (adx / max(1.0, span_r)) ** 2 * 1.4) < 1.65 * (1.0 - adx / max(1.0, span_r * 1.25))
                        if in_l or in_r:
                            lum = clamp(0.46 + 0.34 * (1.0 - adx / max(1.0, max_r * 0.6)) + 0.14 * (seed - 0.5), 0.2, 0.95)
                            col = leaf_color(lum)
                            local_a = sepal_p
                            drawn = True

                # Green tapering stem
                if not drawn and stem_p > 0.02 and stem_top - 0.5 <= py <= stem_bot:
                    v = clamp((py - stem_top) / max(1.0, stem_len))
                    stem_x = head_cx - 0.8 + math.sin(v * math.pi * 1.05) * 0.8 + sway * (1.0 - v) * 0.45
                    half_w = lerp(max(1.8, max_r * 0.14), 0.75, v ** 0.72)
                    dist_x = abs(px - stem_x)
                    if dist_x <= half_w:
                        cyl = math.cos((dist_x / half_w) * math.pi * 0.48)
                        hl = math.exp(-(((px - (stem_x - half_w * 0.25)) / max(0.3, half_w * 0.6)) ** 2))
                        fade_tip = 1.0 - smoothstep(0.68, 1.0, v)
                        if seed < fade_tip + 0.30:
                            lum = clamp((0.24 + 0.36 * cyl + 0.28 * hl) * (0.45 + 0.55 * fade_tip), 0.14, 0.96)
                            col = leaf_color(lum)
                            local_a = mist_a * clamp(fade_tip * 1.35, 0.20, 1.0)
                            drawn = True

                if not drawn or local_a <= 0.05:
                    continue

                ch = pick_glyph(lum, seed, flicker_bucket)
                put_cell(chars, fg, bg, art_w, art_h, x, y, ch, scale_rgb(col, local_a))
                glyph_count += 1

        # Falling glowing crimson petals
        if t >= 12.2:
            gf = smoothstep(12.2, 13.6, t)
            petal_ch = "o" if ascii_only else "•"
            for ox, sy, spd, sway_amp, sway_freq, ph, delay in pre.petals:
                elapsed = t - 12.2 - delay * 0.45
                if elapsed < 0.0:
                    continue
                cycle = 0.55
                dist = (elapsed * spd) % cycle
                prog = dist / cycle
                px = head_cx + (ox + math.sin(elapsed * sway_freq + ph) * sway_amp) * min(art_w, art_h * 2.0)
                py = art_h * (0.44 + sy * 0.65) + dist * art_h * 0.62
                if py >= art_h - 2:
                    continue
                a = math.sin(prog * math.pi) * gf
                if a < 0.12:
                    continue
                col = scale_rgb((255, 58, 76), a)
                put_cell(chars, fg, bg, art_w, art_h, int(round(px)), int(round(py)), petal_ch, col)

    # 5. Bottom-left HUD overlay inside the art frame
    phase = phase_label(t)
    hud_y = art_h - 3
    if hud_y >= 1:
        write_text_row(chars, fg, bg, art_w, art_h, 2, hud_y, credit[: art_w - 4], (108, 108, 114))
        write_text_row(chars, fg, bg, art_w, art_h, 2, hud_y + 1, "letter   ", (92, 92, 98))
        write_text_row(chars, fg, bg, art_w, art_h, 11, hud_y + 1, phase, (220, 214, 206))
        write_text_row(chars, fg, bg, art_w, art_h, 2, hud_y + 2, "letters  ", (92, 92, 98))
        write_text_row(chars, fg, bg, art_w, art_h, 11, hud_y + 2, f"{glyph_count:,}", (220, 214, 206))

    # 6. Serialize buffer with run-length deduplicated 24-bit ANSI codes
    out: List[str] = []
    for y in range(art_h):
        row_start = y * art_w
        parts: List[str] = []
        cur_fg: Optional[RGB] = None
        cur_bg: Optional[RGB] = None
        for x in range(art_w):
            idx = row_start + x
            ch = chars[idx]
            cf = fg[idx] if ch != " " else None
            cb = bg[idx]
            if cf != cur_fg or cb != cur_bg:
                if cf is None and cb is None:
                    parts.append(RESET)
                else:
                    codes = []
                    if cf is not None:
                        codes.append(f"38;2;{cf[0]};{cf[1]};{cf[2]}")
                    if cb is not None:
                        codes.append(f"48;2;{cb[0]};{cb[1]};{cb[2]}")
                    elif cur_bg is not None:
                        codes.append("49")
                    parts.append(f"\x1b[{';'.join(codes)}m")
                cur_fg = cf
                cur_bg = cb
            parts.append(ch)
        if cur_fg is not None or cur_bg is not None:
            parts.append(RESET)
        out.append("".join(parts))

    # 7. Compact simulated `py letter.py` footer panel
    if use_code:
        sep = "-" if ascii_only else "─"
        dot = "*" if ascii_only else "●"
        cursor = "|" if ascii_only else "█"
        out.append(f"\x1b[38;2;48;48;56m{sep * art_w}{RESET}")

        status_label = "paused" if paused else f"running · {fps} fps"
        dot_col = "217;160;91" if paused else "92;230;154"
        left_hdr = " py letter.py"
        right_hdr = f"{dot} {status_label} "
        gap = max(1, art_w - len(left_hdr) - len(right_hdr))
        out.append(
            f"\x1b[38;2;165;165;172m{left_hdr}"
            f"{' ' * gap}"
            f"\x1b[38;2;{dot_col}m{dot} "
            f"\x1b[38;2;125;125;132m{status_label} {RESET}"
        )

        active_idx = 0
        for i, (_, _, st, _) in enumerate(code_lines):
            if t >= st:
                active_idx = i
        num, full_text, st, en = code_lines[active_idx]
        prog = clamp((t - st) / max(0.05, en - st))
        typed = len(full_text) if t >= en else int(len(full_text) * prog)
        max_vis = 3
        start_idx = max(0, min(len(code_lines) - max_vis, active_idx - (max_vis - 1)))

        for i in range(start_idx, start_idx + max_vis):
            if i > active_idx or i >= len(code_lines):
                out.append(" " * art_w)
                continue
            lnum, ltxt, _, _ = code_lines[i]
            visible = ltxt if i < active_idx else ltxt[:typed]
            max_txt = max(1, art_w - 7)
            if len(visible) > max_txt:
                visible = visible[:max_txt]
            cur_str = f"\x1b[38;2;255;91;110m{cursor}{RESET}" if (i == active_idx and int(t * 2.5) % 2 == 0) else ""
            pad = max(0, art_w - 5 - len(visible) - (1 if cur_str else 0))
            out.append(
                f"\x1b[38;2;88;88;96m {lnum:2d}  "
                f"\x1b[38;2;222;214;206m{visible}{cur_str}"
                f"{' ' * pad}{RESET}"
            )

    return HOME + "\r\n".join(out)


# ---------------------------------------------------------------------------
# HD half-block (▀) renderer with 2x vertical resolution & optical bloom glow
# ---------------------------------------------------------------------------

def render_frame_hd(
    t: float,
    term_w: int,
    term_h: int,
    lines: Tuple[str, str, str, str],
    credit: str,
    code_lines: List[Tuple[int, str, float, float]],
    pre: Precomputed,
    fps: int,
    show_code: bool,
    paused: bool,
) -> str:
    use_code = show_code and term_h >= 28
    code_rows = 4 if use_code else 0
    header_rows = 1 if use_code else 0
    art_h = max(14, term_h - code_rows - header_rows - 1)
    art_w = max(36, term_w - 1)

    pw = art_w
    ph = art_h * 2
    n_pix = pw * ph

    pr = [2.0] * n_pix
    pg = [2.0] * n_pix
    pb = [4.0] * n_pix
    seeds = pre.get_seeds(pw, ph)

    # 1. Background starfield
    for sx, sy, base_a, spd, phs, warm in pre.stars:
        gx = int(sx * pw)
        gy = int(sy * ph)
        if 0 <= gx < pw and 0 <= gy < ph:
            tw = 0.55 + 0.45 * math.sin(t * spd + phs)
            a = base_a * tw * 1.45
            idx = gy * pw + gx
            if warm:
                pr[idx] += 255.0 * a
                pg[idx] += 210.0 * a
                pb[idx] += 196.0 * a
            else:
                pr[idx] += 215.0 * a
                pg[idx] += 224.0 * a
                pb[idx] += 242.0 * a

    def blend(x: int, y: int, r: float, g: float, b: float, a: float) -> None:
        idx = y * pw + x
        ia = 1.0 - a
        pr[idx] = pr[idx] * ia + r * a
        pg[idx] = pg[idx] * ia + g * a
        pb[idx] = pb[idx] * ia + b * a

    cx = pw * 0.5
    unit = min(pw * 0.90, ph * 0.90)
    lit_count = 0
    text_overlays = {}

    # 2. Envelope, wax heart seal, and rising paper
    env_alpha = 1.0 if t < 8.0 else 1.0 - smoothstep(8.0, 9.05, t)
    if env_alpha > 0.02:
        open_p = ease_in_out_cubic((t - 2.65) / 1.45)
        rise_p = ease_in_out_cubic((t - 3.65) / 2.20)

        cy = ph * lerp(0.49, 0.59, rise_p)
        longest_line = max((len(s) for s in lines), default=14)
        min_hw = min(pw * 0.43, ((longest_line + 6) / 1.66) * 0.5)
        hw = max(min_hw, min(pw * 0.36, unit * 0.34))
        hh = min(hw * 0.62, ph * 0.25)
        left = cx - hw
        right = cx + hw
        top = cy - hh
        bottom = cy + hh
        tip_y = cy + hh * 0.24

        flap_angle = open_p * math.pi
        cos_a = math.cos(flap_angle)
        flap_open = open_p > 0.5
        flap_tip_y = top + ((tip_y - top) + (hh * 0.34 if flap_open else 0.0)) * cos_a

        paper_w = hw * 1.66
        paper_h = hh * 2.30
        paper_left = cx - paper_w * 0.5
        paper_right = cx + paper_w * 0.5
        paper_top = lerp(top + hh * 0.22, top - hh * 1.24, rise_p)
        paper_bottom = paper_top + paper_h

        seal_vis = clamp(1.0 - smoothstep(2.45, 3.05, t))
        seal_pulse = 0.90 + 0.10 * math.sin(t * 3.4)
        seal_r = max(3.6, hw * 0.15)
        text_alpha = smoothstep(0.32, 0.88, rise_p) * env_alpha if rise_p > 0.25 else 0.0

        min_x = max(0, int(left - 2))
        max_x = min(pw - 1, int(right + 2))
        min_y = max(0, int(min(top, flap_tip_y, paper_top) - 2))
        max_y = min(ph - 1, int(bottom + 2))

        for y in range(min_y, max_y + 1):
            row_stripe = 0.90 + 0.10 * math.sin(y * 1.45)
            py = y + 0.5
            for x in range(min_x, max_x + 1):
                px = x + 0.5
                seed = seeds[y * pw + x]
                grain = 0.92 + 0.16 * seed

                drawn = False
                col: RGB = (0, 0, 0)

                if seal_vis > 0.05:
                    dx = px - cx
                    dy = py - tip_y
                    d = math.hypot(dx, dy)
                    if d <= seal_r:
                        nx = dx / seal_r
                        ny = dy / seal_r
                        hv = heart_field(nx * 1.15, ny * 1.15)
                        rim = smoothstep(0.70, 1.0, d / seal_r)
                        emboss = 0.30 + 0.45 * (1.0 - clamp(abs(hv) * 2.0)) if hv < 0.0 else 0.0
                        shade = 0.48 + 0.22 * (1.0 - d / seal_r) + 0.14 * (-nx * 0.5 - ny * 0.6)
                        lum = clamp(shade + rim * 0.28 + emboss * 0.36) * seal_pulse
                        col = seal_color(lum, heart_boost=hv < 0.04)
                        drawn = not (seal_vis < 0.99 and seed > seal_vis)

                if not drawn and left <= px <= right and top <= py <= bottom:
                    d_left = abs(px - left)
                    d_right = abs(px - right)
                    d_bottom = abs(py - bottom)
                    d_top = abs(py - top)
                    d_bl = dist_to_seg(px, py, left, bottom, cx, cy - 0.2)
                    d_br = dist_to_seg(px, py, right, bottom, cx, cy - 0.2)
                    d_tl = dist_to_seg(px, py, left, top, cx, flap_tip_y)
                    d_tr = dist_to_seg(px, py, right, top, cx, flap_tip_y)

                    in_top_flap = (not flap_open) and in_triangle(px, py, left, top, right, top, cx, flap_tip_y)
                    in_bot_tri = in_triangle(px, py, left, bottom, right, bottom, cx, cy - 0.2)
                    in_side_tri = (
                        in_triangle(px, py, left, top, left, bottom, cx, cy - 0.2)
                        or in_triangle(px, py, right, top, right, bottom, cx, cy - 0.2)
                    )
                    on_paper = (
                        rise_p > 0.02
                        and paper_left <= px <= paper_right
                        and paper_top <= py <= paper_bottom
                    )
                    occluded = in_bot_tri or in_side_tri

                    if in_top_flap:
                        u = (px - cx) / max(1.0, hw)
                        v = (py - top) / max(1.0, tip_y - top)
                        bevel = min(d_tl, d_tr, d_top)
                        edge_glow = (1.0 - bevel / 1.6) * 0.68 if bevel < 1.6 else 0.0
                        lum = (0.34 + 0.22 * (1.0 - clamp(v)) + 0.14 * (1.0 - abs(u)) + edge_glow) * row_stripe * grain
                        col = gold_color(lum)
                        drawn = True
                    elif on_paper and not occluded and py < max(top + 1.0, cy - 0.2):
                        d_pb = min(abs(px - paper_left), abs(px - paper_right), abs(py - paper_top))
                        b_glow = (1.0 - d_pb / 1.5) * 0.56 if d_pb < 1.5 else 0.0
                        lum = (0.42 + 0.10 * row_stripe + b_glow) * (0.88 + 0.12 * math.sin(py * 0.72)) * grain
                        col = paper_color(lum)
                        drawn = True
                    elif occluded or (not flap_open and py >= top):
                        border = min(d_left, d_right, d_bottom)
                        b_glow = (1.0 - border / 1.6) * 0.68 if border < 1.6 else 0.0
                        f_min = min(d_bl, d_br)
                        f_glow = (1.0 - f_min / 1.5) * 0.58 if f_min < 1.5 else 0.0
                        inner = 0.36 if in_bot_tri else 0.27
                        vig = 1.0 - math.hypot((px - cx) / max(1.0, hw), (py - cy) / max(1.0, hh)) * 0.22
                        lum = (inner * vig + b_glow + f_glow) * row_stripe * grain
                        if not in_bot_tri and not in_side_tri and d_top < 1.3:
                            lum = 0.66
                        col = gold_color(lum)
                        drawn = True
                    elif flap_open:
                        lum = (0.19 + 0.05 * row_stripe) * grain
                        col = (int(lum * 168), int(lum * 72), int(lum * 68))
                        drawn = True

                if not drawn and rise_p > 0.02 and paper_left <= px <= paper_right and paper_top <= py <= top:
                    d_pb = min(abs(px - paper_left), abs(px - paper_right), abs(py - paper_top))
                    b_glow = (1.0 - d_pb / 1.5) * 0.62 if d_pb < 1.5 else 0.0
                    p_shade = 0.40 + 0.12 * (1.0 - (py - paper_top) / max(1.0, paper_h))
                    lined = 0.87 + 0.13 * math.sin(py * 0.72)
                    lum = p_shade * lined * grain + b_glow
                    if text_alpha > 0.05:
                        rel_y = (py - paper_top) / max(1.0, paper_h)
                        if 0.12 < rel_y < 0.74:
                            lum *= lerp(1.0, 0.52, text_alpha)
                    col = paper_color(lum)
                    drawn = True

                if not drawn and flap_open and in_triangle(px, py, left, top, right, top, cx, flap_tip_y):
                    d_edge = min(
                        dist_to_seg(px, py, left, top, cx, flap_tip_y),
                        dist_to_seg(px, py, right, top, cx, flap_tip_y),
                    )
                    if d_edge < 1.6:
                        col = gold_color(0.48 + (1.0 - d_edge / 1.6) * 0.58)
                    else:
                        lum = (0.30 + 0.08 * row_stripe) * grain
                        col = (int(lum * 172), int(lum * 74), int(lum * 70))
                    drawn = True

                if not drawn:
                    continue

                blend(x, y, col[0], col[1], col[2], env_alpha)
                lit_count += 1

        if text_alpha > 0.08:
            p_top_cell = int(round(paper_top * 0.5))
            p_left_i = int(round(paper_left))
            p_w_i = max(1, int(round(paper_w)))
            p_h_cell = max(1, int(round(paper_h * 0.5)))

            msg_specs = (
                (lines[0], 0.21, "left", 4.15),
                (lines[1], 0.41, "center", 4.55),
                (lines[2], 0.55, "center", 4.90),
                (lines[3], 0.69, "center", 5.25),
            )
            for msg_text, frac_y, align, delay in msg_specs:
                if not msg_text:
                    continue
                fade = smoothstep(delay, delay + 0.65, t) * text_alpha
                if fade <= 0.06:
                    continue
                ty = p_top_cell + max(1, int(round(p_h_cell * frac_y)))
                tx = p_left_i + max(2, int(p_w_i * 0.08)) if align == "left" else p_left_i + max(0, (p_w_i - len(msg_text)) // 2)
                text_col = scale_rgb((255, 248, 232), fade)
                for i, ch in enumerate(msg_text):
                    cx_i = tx + i
                    if 0 <= cx_i < art_w and 0 <= ty < art_h:
                        text_overlays[(cx_i, ty)] = (ch, text_col, 0.45)

    # 3. Dissolve transition particles
    if 8.15 <= t <= 10.60:
        p = clamp((t - 8.15) / 2.25)
        span_x = pw * 0.86
        span_y = ph * 0.86
        for sx, sy, tx, ty, _ch, life_start, is_crimson in pre.dissolve:
            local = clamp((p - life_start * 0.45) / 0.72)
            if local <= 0.0 or local >= 1.0:
                continue
            eased = ease_in_out_cubic(local)
            px_i = int(round(cx + lerp(sx, tx, eased) * span_x + math.sin(t * 2.5 + life_start * 20.0) * 1.2))
            py_i = int(round(ph * 0.44 + lerp(sy, ty, eased) * span_y))
            if not (0 <= px_i < pw and 0 <= py_i < ph):
                continue
            a = math.sin(local * math.pi)
            if a < 0.08:
                continue
            c = (252, 92, 106) if is_crimson else (244, 206, 132)
            blend(px_i, py_i, c[0], c[1], c[2], a)
            lit_count += 1

    # 4. Blooming & bloomed rose + sepals + stem + falling petals
    if t >= 9.15:
        bloom_raw = clamp((t - 9.45) / 4.15)
        bloom = ease_out_cubic(bloom_raw)
        stem_p = ease_out_quart((t - 9.25) / 2.20)
        sepal_p = smoothstep(0.45, 0.85, bloom_raw)
        sway = math.sin((t - 13.0) * 0.95) * 1.1 if t > 13.0 else 0.0

        head_cx = cx + sway
        head_cy = ph * 0.36
        max_r = min(pw * 0.24, ph * 0.255)
        stem_top = head_cy + max_r * 0.82
        stem_len = max(8.0, (ph - stem_top - 6.0) * 0.94)
        stem_bot = stem_top + stem_len * stem_p
        mist_a = smoothstep(9.15, 10.10, t)

        min_x = max(0, int(head_cx - max_r - 3))
        max_x = min(pw - 1, int(head_cx + max_r + 3))
        min_y = max(0, int(head_cy - max_r - 3))
        max_y = min(ph - 1, int(stem_bot + 2))

        for y in range(min_y, max_y + 1):
            py = y + 0.5
            for x in range(min_x, max_x + 1):
                px = x + 0.5
                seed = seeds[y * pw + x]
                grain = 0.90 + 0.20 * seed

                drawn = False
                col = (0, 0, 0)
                local_a = mist_a

                dx = px - head_cx
                dy = (py - head_cy) * 0.96
                dist = math.hypot(dx, dy)
                theta = math.atan2(dy, dx)
                crown = rose_crown_radius(theta)
                rho = dist / max(0.001, max_r * crown)

                if rho <= 1.04 and bloom > 0.01:
                    t_rot = theta + (1.0 - bloom) * 0.55
                    if rho <= lerp(0.18, 1.02, bloom):
                        found = None
                        for k, (lr, lm, lamp, lphase, lbase, lrim) in enumerate(PETAL_LAYERS):
                            lg = clamp((bloom - k * 0.085) / 0.52)
                            if lg <= 0.02:
                                continue
                            scaled_r = lr * lerp(0.35, 1.0, ease_out_cubic(lg))
                            edge = scaled_r * (1.0 + lamp * math.cos(lm * t_rot + lphase))
                            if rho <= edge:
                                found = (k, lbase, lrim, clamp(rho / max(0.001, edge)))
                                break

                        if found is not None:
                            k, lbase, lrim, frac = found
                            p_lum = lbase + (lrim - lbase) * (frac ** 2.35)
                            p_lum *= 0.40 + 0.60 * smoothstep(0.0, 0.30, frac)
                            edge_line = smoothstep(0.82, 0.99, frac)
                            p_lum += edge_line * 0.32
                            if rho < 0.36:
                                swirl = math.sin(7.0 * t_rot + 26.0 * rho - t * 0.45)
                                p_lum += 0.28 * max(-0.4, swirl) * (1.0 - rho / 0.36)
                            light_dir = clamp(0.92 - (dx / max_r) * 0.12 - (dy / max_r) * 0.18, 0.66, 1.18)
                            p_lum *= light_dir * grain
                            rim_boost = edge_line * (0.98 if k == 5 else 0.76)
                            if k == 5 and frac > 0.93:
                                local_a *= smoothstep(1.0, 0.90, frac)
                            if not (bloom_raw < 0.35 and seed > 0.38 + bloom_raw * 1.8):
                                col = rose_petal_color(clamp(p_lum, 0.08, 1.0), rim_boost)
                                drawn = True

                if not drawn and sepal_p > 0.02:
                    sep_y_base = head_cy + max_r * 0.87
                    dy_sep = py - sep_y_base
                    if -2.5 <= dy_sep <= 3.5:
                        adx = abs(px - head_cx)
                        span_l = max_r * 0.58 * sepal_p
                        span_r = max_r * 0.50 * sepal_p
                        in_l = px <= head_cx and adx <= span_l and abs(dy_sep + (adx / max(1.0, span_l)) ** 2 * 1.6) < 2.2 * (1.0 - adx / max(1.0, span_l * 1.25))
                        in_r = px >= head_cx and adx <= span_r and abs(dy_sep + (adx / max(1.0, span_r)) ** 2 * 1.6) < 2.2 * (1.0 - adx / max(1.0, span_r * 1.25))
                        if in_l or in_r:
                            lum = clamp((0.46 + 0.36 * (1.0 - adx / max(1.0, max_r * 0.6))) * grain, 0.2, 0.98)
                            col = leaf_color(lum)
                            local_a = sepal_p
                            drawn = True

                if not drawn and stem_p > 0.02 and stem_top - 0.5 <= py <= stem_bot:
                    v = clamp((py - stem_top) / max(1.0, stem_len))
                    stem_x = head_cx - 0.8 + math.sin(v * math.pi * 1.05) * 1.2 + sway * (1.0 - v) * 0.45
                    half_w = lerp(max(2.2, max_r * 0.14), 0.9, v ** 0.72)
                    dist_x = abs(px - stem_x)
                    if dist_x <= half_w:
                        cyl = math.cos((dist_x / half_w) * math.pi * 0.48)
                        hl = math.exp(-(((px - (stem_x - half_w * 0.25)) / max(0.4, half_w * 0.6)) ** 2))
                        fade_tip = 1.0 - smoothstep(0.70, 1.0, v)
                        lum = clamp((0.24 + 0.36 * cyl + 0.30 * hl) * (0.45 + 0.55 * fade_tip) * grain, 0.14, 0.98)
                        col = leaf_color(lum)
                        local_a = mist_a * clamp(fade_tip * 1.35, 0.20, 1.0)
                        drawn = True

                if not drawn or local_a <= 0.05:
                    continue

                blend(x, y, col[0], col[1], col[2], local_a)
                lit_count += 1

        if t >= 12.2:
            gf = smoothstep(12.2, 13.6, t)
            scale = min(pw, ph)
            for ox, sy, spd, sway_amp, sway_freq, phs, delay in pre.petals:
                elapsed = t - 12.2 - delay * 0.45
                if elapsed < 0.0:
                    continue
                cycle = 0.55
                dist = (elapsed * spd) % cycle
                prog = dist / cycle
                fx = head_cx + (ox + math.sin(elapsed * sway_freq + phs) * sway_amp) * scale
                fy = ph * (0.44 + sy * 0.65) + dist * ph * 0.62
                if fy >= ph - 3:
                    continue
                a = math.sin(prog * math.pi) * gf
                if a < 0.10:
                    continue
                xx = int(round(fx))
                if 0 <= xx < pw:
                    for oy in (-1, 0, 1):
                        yy = int(round(fy + oy))
                        if 0 <= yy < ph:
                            blend(xx, yy, 255, 58, 76, a * (1.0 if oy == 0 else 0.55))

    # 5. Fast optical bloom pass (downsample 2x -> separable 5-tap blur -> additive composite)
    bw = max((pw + 1) // 2, 1)
    bh = max((ph + 1) // 2, 1)
    bn = bw * bh
    br = [0.0] * bn
    bg_b = [0.0] * bn
    bb = [0.0] * bn
    for by in range(bh):
        y0 = by * 2
        y1 = y0 + 1 if y0 + 1 < ph else y0
        for bx in range(bw):
            x0 = bx * 2
            x1 = x0 + 1 if x0 + 1 < pw else x0
            i00 = y0 * pw + x0
            i10 = y0 * pw + x1
            i01 = y1 * pw + x0
            i11 = y1 * pw + x1
            bi = by * bw + bx
            br[bi] = (pr[i00] + pr[i10] + pr[i01] + pr[i11]) * 0.25
            bg_b[bi] = (pg[i00] + pg[i10] + pg[i01] + pg[i11]) * 0.25
            bb[bi] = (pb[i00] + pb[i10] + pb[i01] + pb[i11]) * 0.25

    tr = [0.0] * bn
    tg = [0.0] * bn
    tb = [0.0] * bn
    for by in range(bh):
        row = by * bw
        for bx in range(bw):
            xm2 = bx - 2 if bx >= 2 else 0
            xm1 = bx - 1 if bx >= 1 else 0
            xp1 = bx + 1 if bx + 1 < bw else bw - 1
            xp2 = bx + 2 if bx + 2 < bw else bw - 1
            bi = row + bx
            tr[bi] = (br[row + xm2] + 4.0 * br[row + xm1] + 6.0 * br[bi] + 4.0 * br[row + xp1] + br[row + xp2]) * 0.0625
            tg[bi] = (bg_b[row + xm2] + 4.0 * bg_b[row + xm1] + 6.0 * bg_b[bi] + 4.0 * bg_b[row + xp1] + bg_b[row + xp2]) * 0.0625
            tb[bi] = (bb[row + xm2] + 4.0 * bb[row + xm1] + 6.0 * bb[bi] + 4.0 * bb[row + xp1] + bb[row + xp2]) * 0.0625

    for by in range(bh):
        ym2 = (by - 2 if by >= 2 else 0) * bw
        ym1 = (by - 1 if by >= 1 else 0) * bw
        y0 = by * bw
        yp1 = (by + 1 if by + 1 < bh else bh - 1) * bw
        yp2 = (by + 2 if by + 2 < bh else bh - 1) * bw
        for bx in range(bw):
            bi = y0 + bx
            br[bi] = (tr[ym2 + bx] + 4.0 * tr[ym1 + bx] + 6.0 * tr[bi] + 4.0 * tr[yp1 + bx] + tr[yp2 + bx]) * 0.0625
            bg_b[bi] = (tg[ym2 + bx] + 4.0 * tg[ym1 + bx] + 6.0 * tg[bi] + 4.0 * tg[yp1 + bx] + tg[yp2 + bx]) * 0.0625
            bb[bi] = (tb[ym2 + bx] + 4.0 * tb[ym1 + bx] + 6.0 * tb[bi] + 4.0 * tb[yp1 + bx] + tb[yp2 + bx]) * 0.0625

    bloom_gain = 0.56
    for y in range(ph):
        by_row = (y // 2) * bw
        y_row = y * pw
        for x in range(pw):
            bi = by_row + (x // 2)
            i = y_row + x
            pr[i] += br[bi] * bloom_gain
            pg[i] += bg_b[bi] * bloom_gain
            pb[i] += bb[bi] * bloom_gain

    # 6. HUD overlay text
    phase = phase_label(t)
    hud_y = art_h - 3
    if hud_y >= 1:
        for i, ch in enumerate(credit[: max(1, art_w - 4)]):
            text_overlays[(2 + i, hud_y)] = (ch, (126, 126, 134), 0.9)
        for i, ch in enumerate("letter   "):
            text_overlays[(2 + i, hud_y + 1)] = (ch, (104, 104, 112), 0.9)
        for i, ch in enumerate(phase):
            text_overlays[(11 + i, hud_y + 1)] = (ch, (232, 226, 218), 0.9)
        for i, ch in enumerate("letters  "):
            text_overlays[(2 + i, hud_y + 2)] = (ch, (104, 104, 112), 0.9)
        for i, ch in enumerate(f"{lit_count:,}"):
            text_overlays[(11 + i, hud_y + 2)] = (ch, (232, 226, 218), 0.9)

    # 7. Pack pixel pairs into half-block (▀) rows with ANSI deduplication
    out: List[str] = []
    for cy_cell in range(art_h):
        row_top = (cy_cell * 2) * pw
        row_bot = row_top + pw
        parts: List[str] = []
        cur_fg: Optional[RGB] = None
        cur_bg: Optional[RGB] = None

        for cx_cell in range(art_w):
            it = row_top + cx_cell
            ib = row_bot + cx_cell
            ov = text_overlays.get((cx_cell, cy_cell))

            if ov is not None:
                ch, ov_fg, darken = ov
                cf = ov_fg
                cb = quantize_rgb(
                    (pr[it] + pr[ib]) * 0.5 * darken,
                    (pg[it] + pg[ib]) * 0.5 * darken,
                    (pb[it] + pb[ib]) * 0.5 * darken,
                )
            else:
                c_top = quantize_rgb(pr[it], pg[it], pb[it])
                c_bot = quantize_rgb(pr[ib], pg[ib], pb[ib])
                if c_top == c_bot:
                    ch = " "
                    cf = cur_fg
                    cb = c_top
                else:
                    ch = "▀"
                    cf = c_top
                    cb = c_bot

            if cf != cur_fg or cb != cur_bg:
                codes = []
                if cf != cur_fg and cf is not None:
                    codes.append(f"38;2;{cf[0]};{cf[1]};{cf[2]}")
                if cb != cur_bg and cb is not None:
                    codes.append(f"48;2;{cb[0]};{cb[1]};{cb[2]}")
                if codes:
                    parts.append(f"\x1b[{';'.join(codes)}m")
                cur_fg = cf
                cur_bg = cb
            parts.append(ch)
        parts.append(RESET)
        out.append("".join(parts))

    # 8. Compact simulated `py letter.py` footer panel
    if use_code:
        out.append(f"\x1b[38;2;48;48;56m{'─' * art_w}{RESET}")
        status_label = "paused" if paused else f"hd · {fps} fps"
        dot_col = "217;160;91" if paused else "92;230;154"
        left_hdr = " py letter.py"
        right_hdr = f"● {status_label} "
        gap = max(1, art_w - len(left_hdr) - len(right_hdr))
        out.append(
            f"\x1b[38;2;165;165;172m{left_hdr}"
            f"{' ' * gap}"
            f"\x1b[38;2;{dot_col}m● "
            f"\x1b[38;2;125;125;132m{status_label} {RESET}"
        )

        active_idx = 0
        for i, (_, _, st, _) in enumerate(code_lines):
            if t >= st:
                active_idx = i
        _, full_text, st, en = code_lines[active_idx]
        prog = clamp((t - st) / max(0.05, en - st))
        typed = len(full_text) if t >= en else int(len(full_text) * prog)
        max_vis = 3
        start_idx = max(0, min(len(code_lines) - max_vis, active_idx - (max_vis - 1)))

        for i in range(start_idx, start_idx + max_vis):
            if i > active_idx or i >= len(code_lines):
                out.append(" " * art_w)
                continue
            lnum, ltxt, _, _ = code_lines[i]
            visible = ltxt if i < active_idx else ltxt[:typed]
            max_txt = max(1, art_w - 7)
            if len(visible) > max_txt:
                visible = visible[:max_txt]
            show_cur = i == active_idx and int(t * 2.5) % 2 == 0
            cur_str = f"\x1b[38;2;255;91;110m█{RESET}" if show_cur else ""
            pad = max(0, art_w - 5 - len(visible) - (1 if show_cur else 0))
            out.append(
                f"\x1b[38;2;88;88;96m {lnum:2d}  "
                f"\x1b[38;2;222;214;206m{visible}{cur_str}"
                f"{' ' * pad}{RESET}"
            )

    return HOME + "\r\n".join(out)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="24-bit ANSI ASCII letter & rose terminal animation")
    p.add_argument("--fps", type=int, default=60, help="Target frames per second (default: 60)")
    p.add_argument("--speed", type=float, default=1.0, help="Playback speed multiplier (default: 1.0)")
    p.add_argument("--once", action="store_true", help="Play once and wait on the bloomed rose")
    p.add_argument("--at", type=float, default=None, help="Hold at a specific timestamp in seconds (0..17)")
    p.add_argument("--hd", action="store_true", help="HD half-block mode with bloom glow (default)")
    p.add_argument("--classic", action="store_true", help="Classic character-matrix ASCII mode")
    p.add_argument("--line1", default=DEFAULT_LINES[0], help="Salutation line")
    p.add_argument("--line2", default=DEFAULT_LINES[1], help="Message line 2")
    p.add_argument("--line3", default=DEFAULT_LINES[2], help="Message line 3")
    p.add_argument("--line4", default=DEFAULT_LINES[3], help="Message line 4")
    p.add_argument("--credit", default=DEFAULT_CREDIT, help="HUD watermark line")
    p.add_argument("--ascii", action="store_true", help="Use pure ASCII characters only (implies --classic)")
    p.add_argument("--no-code", action="store_true", help="Hide the simulated bottom code panel")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    enable_windows_ansi()
    use_hd = (not args.classic) and (not args.ascii)

    # Best-effort UTF-8 output so Unicode glyphs work cleanly
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    fps = max(5, min(60, args.fps))
    speed = max(0.1, min(5.0, args.speed))
    frame_dt = 1.0 / fps
    lines = (args.line1, args.line2, args.line3, args.line4)
    code_lines = build_code_lines(args.line1)
    pre = Precomputed()

    sys.stdout.write(ALT_ENTER + HIDE_CURSOR + CLEAR)
    sys.stdout.flush()

    try:
        if args.at is not None:
            t_hold = clamp(args.at, 0.0, TOTAL_DURATION)
            while True:
                sz = shutil.get_terminal_size((88, 36))
                if use_hd:
                    buf = render_frame_hd(
                        t_hold, sz.columns, sz.lines, lines, args.credit,
                        code_lines, pre, fps, not args.no_code, paused=True,
                    )
                else:
                    buf = render_frame(
                        t_hold, sz.columns, sz.lines, lines, args.credit,
                        code_lines, pre, fps, args.ascii, not args.no_code, paused=True,
                    )
                sys.stdout.write(buf)
                sys.stdout.flush()
                time.sleep(0.25)

        start_mono = time.monotonic()
        while True:
            loop_start = time.monotonic()
            elapsed = (loop_start - start_mono) * speed

            if args.once and elapsed >= TOTAL_DURATION:
                t = TOTAL_DURATION
                finished_once = True
            else:
                t = elapsed % TOTAL_DURATION
                finished_once = False

            sz = shutil.get_terminal_size((88, 36))
            if use_hd:
                buf = render_frame_hd(
                    t, sz.columns, sz.lines, lines, args.credit,
                    code_lines, pre, fps, not args.no_code, paused=finished_once,
                )
            else:
                buf = render_frame(
                    t, sz.columns, sz.lines, lines, args.credit,
                    code_lines, pre, fps, args.ascii, not args.no_code, paused=finished_once,
                )
            sys.stdout.write(buf)
            sys.stdout.flush()

            if finished_once:
                time.sleep(0.2)
                continue

            sleep_for = frame_dt - (time.monotonic() - loop_start)
            if sleep_for > 0:
                time.sleep(sleep_for)

    except KeyboardInterrupt:
        return 0
    finally:
        sys.stdout.write(RESET + SHOW_CURSOR + ALT_EXIT)
        sys.stdout.flush()


if __name__ == "__main__":
    raise SystemExit(main())
