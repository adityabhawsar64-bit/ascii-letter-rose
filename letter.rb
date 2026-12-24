#!/usr/bin/env ruby
# frozen_string_literal: true

# letter.rb — Zero-dependency 24-bit ANSI terminal animation (pure Ruby 2.6+ stdlib).
# Works out of the box on macOS using the built-in /usr/bin/ruby with zero installs!
#
# Run:
#   ruby letter.rb
#
# Options:
#   ruby letter.rb --once
#   ruby letter.rb --at 6.8
#   ruby letter.rb --fps 24 --speed 1.0
#   ruby letter.rb --line1 "My dear nikkaa," --line2 "some words fade,"
#   ruby letter.rb --ascii
#   ruby letter.rb --no-code

require 'optparse'
require 'io/console'

TOTAL_DURATION = 17.0
RESET       = "\e[0m"
HIDE_CURSOR = "\e[?25l"
SHOW_CURSOR = "\e[?25h"
ALT_ENTER   = "\e[?1049h"
ALT_EXIT    = "\e[?1049l"
HOME        = "\e[H"
CLEAR       = "\e[2J"

GLYPH_SPARSE = '.:-+=*'
GLYPH_MID    = 'acemnosruvwxz1234567890+=*#'
GLYPH_BRIGHT = '0123456789ABCDEFGHKMNOPQRSTUVWXYZ@#$%8BWM'

DEFAULT_LINES = [
  'My dear nikkaa,',
  'some words fade,',
  'but a rose',
  'blooms for you'
].freeze
DEFAULT_CREDIT = 'letter.rb · 2026'

# [radius, m, amp, phase, base_lum, rim_lum]
PETAL_LAYERS = [
  [0.23, 3, 0.12,  0.55, 0.08, 0.96],
  [0.38, 4, 0.11,  1.45, 0.07, 0.94],
  [0.54, 5, 0.10,  2.15, 0.06, 0.92],
  [0.70, 5, 0.095, 0.75, 0.07, 0.94],
  [0.85, 6, 0.10,  2.55, 0.08, 0.96],
  [1.00, 6, 0.085, 1.20, 0.10, 0.98]
].freeze

def build_code_lines(line1)
  ink_text = line1.empty? ? 'a rose blooms for you' : "#{line1} a rose blooms for you"
  [
    [48, 'def envelope(t):', 0.00, 0.75],
    [49, '    """Sealed letter with a wax heart."""', 0.75, 1.95],
    [50, '    u = (x - cx) / hw', 1.95, 2.55],
    [51, '    v = (y - cy) / hh', 2.55, 3.15],
    [52, '    flap = -1 + 1.25 * math.cos(angle)', 3.15, 3.90],
    [53, '    seal = math.hypot(x - cx, y - tip) < 54', 3.90, 4.70],
    [54, '    lum[seal] = 0.68 + 0.2 * glow', 4.70, 5.35],
    [55, '', 5.35, 5.45],
    [56, 'def paper(rise):', 5.45, 5.95],
    [57, '    top = cy + 10 - 520 * rise', 5.95, 6.60],
    [58, '    lum[inside] = 0.62     # cream page', 6.60, 7.45],
    [59, "    ink = \"#{ink_text}\"", 7.45, 8.35],
    [60, '', 8.35, 8.50],
    [61, 'def rose(bloom):', 8.50, 9.10],
    [62, '    for k in range(6):', 9.10, 9.75],
    [63, '        edge = r[k] * (1 + 0.1 * cos(m[k] * theta))', 9.75, 11.10],
    [64, '        petal = rho <= edge', 11.10, 11.80],
    [65, '        lum[petal] = 0.3 + 0.55 * (rho / edge) ** 2', 11.80, 12.95],
    [66, '    lum[rho < 0.2] += 0.25 * sin(8 * theta + 22 * rho)', 12.95, 13.90],
    [67, '', 13.90, 14.00],
    [68, 'for frame in range(510):', 14.00, 14.50],
    [69, '    scene(frame / 30)', 14.50, 15.00],
    [70, '    glow = blur(frame, sigma=12)', 15.00, 15.50],
    [71, '    write(frame + glow)', 15.50, 16.25]
  ]
end

# ---------------------------------------------------------------------------
# Math & color helpers
# ---------------------------------------------------------------------------

def clamp(v, lo = 0.0, hi = 1.0)
  return lo if v < lo
  return hi if v > hi

  v
end

def clamp_byte(v)
  n = v.round
  return 0 if n < 0
  return 255 if n > 255

  n
end

def lerp(a, b, t)
  a + (b - a) * t
end

def smoothstep(e0, e1, x)
  return 0.0 if e1 == e0

  t = clamp((x - e0) / (e1 - e0))
  t * t * (3.0 - 2.0 * t)
end

def ease_out_cubic(t)
  x = clamp(t)
  1.0 - (1.0 - x)**3
end

def ease_out_quart(t)
  x = clamp(t)
  1.0 - (1.0 - x)**4
end

def ease_in_out_cubic(t)
  x = clamp(t)
  x < 0.5 ? 4.0 * x * x * x : 1.0 - ((-2.0 * x + 2.0)**3) / 2.0
end

def hash1(i)
  n = ((i + 1) * 2_654_435_761) & 0xFFFFFFFF
  n = ((n ^ (n >> 15)) * 2_246_822_519) & 0xFFFFFFFF
  ((n ^ (n >> 13)) & 0xFFFFFFFF) / 4_294_967_296.0
end

def hash2(x, y)
  n = (x * 374_761_393 + y * 668_265_263) & 0xFFFFFFFF
  n = ((n ^ (n >> 13)) * 1_274_126_177) & 0xFFFFFFFF
  ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4_294_967_296.0
end

def pick_glyph(lum, seed, flicker_bucket)
  charset = if lum < 0.16
              GLYPH_SPARSE
            elsif lum < 0.58
              GLYPH_MID
            else
              GLYPH_BRIGHT
            end
  idx = (hash1((seed * 9973).to_i + flicker_bucket) * charset.length).to_i
  charset[idx % charset.length]
end

def dist_to_seg(px, py, ax, ay, bx, by)
  vx = bx - ax
  vy = by - ay
  wx = px - ax
  wy = py - ay
  len_sq = vx * vx + vy * vy
  t = len_sq > 0.0 ? clamp((wx * vx + wy * vy) / len_sq) : 0.0
  Math.hypot(px - (ax + t * vx), py - (ay + t * vy))
end

def in_triangle(px, py, ax, ay, bx, by, cx, cy)
  d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
  d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
  d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
  has_neg = d1 < 0.0 || d2 < 0.0 || d3 < 0.0
  has_pos = d1 > 0.0 || d2 > 0.0 || d3 > 0.0
  !(has_neg && has_pos)
end

def heart_field(x, y)
  px = x * 1.12
  py = -y * 1.12 + 0.16
  a = px * px + py * py - 0.56
  a * a * a - px * px * (py**3) * 1.45
end

def rose_crown_radius(theta)
  top_bump = 0.06 * Math.exp(-((Math.sin((theta + Math::PI * 0.5) * 0.5))**2) * 8.0)
  wave =
    0.048 * Math.cos(5.0 * theta + 1.05) +
    0.032 * Math.sin(3.0 * theta - 0.35) +
    0.018 * Math.cos(8.0 * theta + 1.9)
  s = Math.sin(theta)
  bottom_taper = -0.16 * ((s > 0.0 ? s : 0.0)**2.0)
  0.98 + wave + top_bump + bottom_taper
end

def quantize_rgb(r, g, b)
  [
    (clamp_byte(r) >> 2) << 2,
    (clamp_byte(g) >> 2) << 2,
    (clamp_byte(b) >> 2) << 2
  ]
end

def scale_rgb(rgb, alpha)
  a = clamp(alpha)
  quantize_rgb(rgb[0] * a, rgb[1] * a, rgb[2] * a)
end

def gold_color(lum)
  t = clamp(lum)
  quantize_rgb(
    lerp(56, 250, t**0.78),
    lerp(42, 226, t**0.88),
    lerp(18, 154, t**1.18)
  )
end

def paper_color(lum)
  t = clamp(lum)
  quantize_rgb(
    lerp(46, 240, t**0.82),
    lerp(36, 214, t**0.90),
    lerp(22, 164, t**1.05)
  )
end

def seal_color(lum, heart_boost = false)
  t = clamp(lum)
  r = lerp(68, 255, t**0.65)
  g = lerp(12, 122, t**1.55)
  b = lerp(16, 116, t**1.65)
  if heart_boost
    r += 42
    g += 28
    b += 24
  end
  quantize_rgb(r, g, b)
end

def rose_petal_color(lum, rim_boost = 0.0)
  t = clamp(lum)
  r = lerp(52, 255, t**0.72) + rim_boost * 18
  g = lerp(8, 128, t**1.85) + rim_boost * 78
  b = lerp(12, 126, t**1.92) + rim_boost * 74
  quantize_rgb(r, g, b)
end

def leaf_color(lum)
  t = clamp(lum)
  quantize_rgb(
    lerp(18, 146, t**1.20),
    lerp(56, 236, t**0.74),
    lerp(28, 158, t**1.10)
  )
end

def phase_label(t)
  return 'sealed' if t < 2.65
  return 'opening' if t < 8.55
  return 'blooming' if t < 13.55

  'bloomed'
end

def terminal_size
  if $stdout.tty?
    rows, cols = IO.console.winsize
    return [cols, rows] if rows && cols && rows > 0 && cols > 0
  end
  [88, 36]
rescue StandardError
  [88, 36]
end

# ---------------------------------------------------------------------------
# Precomputed stars, dissolve particles, falling petals & cell seeds
# ---------------------------------------------------------------------------

class Precomputed
  attr_reader :stars, :dissolve, :petals

  def initialize
    @stars = Array.new(95) do |i|
      [
        hash1(i * 3 + 1),
        hash1(i * 3 + 2),
        0.08 + hash1(i * 11 + 3) * 0.34,
        0.7 + hash1(i * 13 + 9) * 1.9,
        hash1(i * 17 + 7) * Math::PI * 2.0,
        hash1(i * 19 + 11) > 0.72
      ]
    end

    @dissolve = Array.new(210) do |i|
      u = hash1(i * 11 + 3) - 0.5
      v = hash1(i * 13 + 5) - 0.5
      sx = u * 0.68
      sy = v * 0.62
      angle = Math.atan2(sy, sx) + (hash1(i * 17 + 2) - 0.5) * 0.8
      spread = 0.08 + hash1(i * 19 + 7) * 0.30
      [
        sx,
        sy,
        Math.cos(angle) * spread * 0.5,
        Math.sin(angle) * spread * 0.6 - hash1(i * 23 + 4) * 0.08,
        GLYPH_BRIGHT[(hash1(i * 31 + 9) * GLYPH_BRIGHT.length).to_i],
        hash1(i * 37 + 1) * 0.45,
        hash1(i * 29 + 1) > 0.60
      ]
    end

    @petals = [
      [-0.14, 0.06, 0.055, 0.025, 0.90, 0.4, 0.1],
      [ 0.08, 0.09, 0.065, 0.032, 0.80, 1.7, 0.3],
      [ 0.20, 0.14, 0.058, 0.028, 1.10, 2.4, 0.5],
      [-0.22, 0.16, 0.050, 0.030, 0.75, 0.9, 0.8],
      [ 0.14, 0.20, 0.062, 0.034, 1.00, 3.1, 0.2],
      [-0.05, 0.25, 0.070, 0.024, 0.85, 1.2, 0.7],
      [ 0.26, 0.28, 0.052, 0.036, 0.70, 2.0, 1.0],
      [-0.16, 0.32, 0.056, 0.026, 1.05, 4.0, 0.4],
      [ 0.09, 0.37, 0.068, 0.032, 0.92, 0.6, 1.2],
      [-0.28, 0.38, 0.048, 0.022, 0.80, 2.8, 0.6],
      [ 0.18, 0.42, 0.060, 0.028, 0.95, 1.5, 0.9],
      [-0.02, 0.46, 0.055, 0.024, 1.15, 3.6, 1.4]
    ].freeze

    @seed_size = [0, 0]
    @seeds = []
  end

  def seeds(w, h)
    if @seed_size != [w, h]
      @seed_size = [w, h]
      @seeds = Array.new(w * h) { |idx| hash2(idx % w, idx / w) }
    end
    @seeds
  end
end

def put_cell(chars, fg, bg, w, h, x, y, ch, color, bg_color = nil)
  return unless x >= 0 && x < w && y >= 0 && y < h

  idx = y * w + x
  chars[idx] = ch
  fg[idx] = color
  bg[idx] = bg_color unless bg_color.nil?
end

def write_text_row(chars, fg, bg, w, h, x, y, text, color, bg_color = nil)
  return unless y >= 0 && y < h

  text.each_char.with_index do |ch, i|
    px = x + i
    next unless px >= 0 && px < w

    idx = y * w + px
    chars[idx] = ch
    fg[idx] = color
    bg[idx] = bg_color unless bg_color.nil?
  end
end

def render_frame(t, term_w, term_h, lines, credit, code_lines, pre, fps, ascii_only, show_code, paused)
  use_code = show_code && term_h >= 28
  code_rows = use_code ? 4 : 0
  header_rows = use_code ? 1 : 0
  art_h = [14, term_h - code_rows - header_rows - 1].max
  art_w = [36, term_w - 1].max

  total_cells = art_w * art_h
  chars = Array.new(total_cells, ' ')
  fg = Array.new(total_cells)
  bg = Array.new(total_cells)
  seeds = pre.seeds(art_w, art_h)

  # 1. Background starfield
  star_ch = ascii_only ? '.' : '·'
  pre.stars.each do |sx, sy, base_a, spd, ph, warm|
    gx = (sx * art_w).to_i
    gy = (sy * art_h).to_i
    tw = 0.55 + 0.45 * Math.sin(t * spd + ph)
    a = base_a * tw
    col = warm ? quantize_rgb(255 * a, 210 * a, 196 * a) : quantize_rgb(215 * a, 222 * a, 236 * a)
    put_cell(chars, fg, bg, art_w, art_h, gx, gy, star_ch, col)
  end

  glyph_count = 0
  cx = art_w * 0.5
  aspect = 2.0
  unit = [art_w * 0.92, art_h * aspect * 0.92].min
  flicker_bucket = (t * 4.5).to_i

  # 2. Envelope, wax heart seal, and rising paper
  env_alpha = t < 8.0 ? 1.0 : 1.0 - smoothstep(8.0, 9.05, t)
  if env_alpha > 0.02
    open_p = ease_in_out_cubic((t - 2.65) / 1.45)
    rise_p = ease_in_out_cubic((t - 3.65) / 2.20)

    cy = art_h * lerp(0.49, 0.59, rise_p)
    longest_line = lines.map(&:length).max || 14
    min_hw = [art_w * 0.44, ((longest_line + 6) / 1.66) * 0.5].min
    hw = [min_hw, [art_w * 0.38, unit * 0.34].min].max
    hh = [hw * 0.62 / aspect, art_h * 0.25].min
    left = cx - hw
    right = cx + hw
    top = cy - hh
    bottom = cy + hh
    tip_y = cy + hh * 0.24

    flap_angle = open_p * Math::PI
    cos_a = Math.cos(flap_angle)
    flap_open = open_p > 0.5
    flap_tip_y = top + ((tip_y - top) + (flap_open ? hh * 0.32 : 0.0)) * cos_a

    paper_w = hw * 1.66
    paper_h = hh * 2.30
    paper_left = cx - paper_w * 0.5
    paper_right = cx + paper_w * 0.5
    paper_top = lerp(top + hh * 0.22, top - hh * 1.24, rise_p)
    paper_bottom = paper_top + paper_h

    seal_vis = clamp(1.0 - smoothstep(2.45, 3.05, t))
    seal_pulse = 0.90 + 0.10 * Math.sin(t * 3.4)
    seal_r = [2.2, hw * 0.145].max
    text_alpha = rise_p > 0.25 ? smoothstep(0.32, 0.88, rise_p) * env_alpha : 0.0

    min_x = [0, (left - 2).to_i].max
    max_x = [art_w - 1, (right + 2).to_i].min
    min_y = [0, ([top, flap_tip_y, paper_top].min - 2).to_i].max
    max_y = [art_h - 1, (bottom + 2).to_i].min

    (min_y..max_y).each do |y|
      row_stripe = 0.90 + 0.10 * Math.sin(y * 1.6)
      py = y + 0.5
      (min_x..max_x).each do |x|
        px = x + 0.5
        seed = seeds[y * art_w + x]

        drawn = false
        lum = 0.0
        col = [0, 0, 0]
        cell_bg = nil

        if seal_vis > 0.05
          dx = px - cx
          dy = (py - tip_y) * aspect
          d = Math.hypot(dx, dy)
          if d <= seal_r
            nx = dx / seal_r
            ny = dy / seal_r
            hv = heart_field(nx * 1.15, ny * 1.15)
            rim = smoothstep(0.70, 1.0, d / seal_r)
            emboss = hv < 0.0 ? 0.28 + 0.42 * (1.0 - clamp(hv.abs * 2.0)) : 0.0
            shade = 0.46 + 0.22 * (1.0 - d / seal_r) + 0.14 * (-nx * 0.5 - ny * 0.6)
            lum = clamp(shade + rim * 0.28 + emboss * 0.34) * seal_pulse
            col = seal_color(lum, hv < 0.03)
            cell_bg = scale_rgb([82, 12, 18], seal_vis * env_alpha)
            drawn = !(seal_vis < 0.99 && seed > seal_vis)
          end
        end

        if !drawn && px >= left && px <= right && py >= top && py <= bottom
          d_left = (px - left).abs
          d_right = (px - right).abs
          d_bottom = (py - bottom).abs
          d_top = (py - top).abs
          d_bl = dist_to_seg(px, py * aspect, left, bottom * aspect, cx, (cy - 0.1) * aspect)
          d_br = dist_to_seg(px, py * aspect, right, bottom * aspect, cx, (cy - 0.1) * aspect)
          d_tl = dist_to_seg(px, py * aspect, left, top * aspect, cx, flap_tip_y * aspect)
          d_tr = dist_to_seg(px, py * aspect, right, top * aspect, cx, flap_tip_y * aspect)

          in_top_flap = !flap_open && in_triangle(px, py, left, top, right, top, cx, flap_tip_y)
          in_bot_tri = in_triangle(px, py, left, bottom, right, bottom, cx, cy - 0.1)
          in_side_tri =
            in_triangle(px, py, left, top, left, bottom, cx, cy - 0.1) ||
            in_triangle(px, py, right, top, right, bottom, cx, cy - 0.1)
          on_paper =
            rise_p > 0.02 &&
            px >= paper_left && px <= paper_right &&
            py >= paper_top && py <= paper_bottom
          occluded = in_bot_tri || in_side_tri

          if in_top_flap
            u = (px - cx) / [1.0, hw].max
            v = (py - top) / [1.0, tip_y - top].max
            bevel = [d_tl, d_tr, d_top * aspect].min
            edge_glow = bevel < 1.45 ? (1.0 - bevel / 1.45) * 0.62 : 0.0
            lum = (0.34 + 0.20 * (1.0 - clamp(v)) + 0.14 * (1.0 - u.abs) + edge_glow) * row_stripe
            col = gold_color(lum)
            drawn = true
          elsif on_paper && !occluded && py < [top + 0.5, cy - 0.1].max
            d_pb = [(px - paper_left).abs, (px - paper_right).abs, (py - paper_top).abs * aspect].min
            b_glow = d_pb < 1.35 ? (1.0 - d_pb / 1.35) * 0.52 : 0.0
            lum = (0.42 + 0.12 * row_stripe + b_glow) * (0.88 + 0.12 * Math.sin(py * 0.9))
            col = paper_color(lum)
            drawn = true
          elsif occluded || (!flap_open && py >= top)
            border = [d_left, d_right, d_bottom * aspect].min
            b_glow = border < 1.45 ? (1.0 - border / 1.45) * 0.62 : 0.0
            f_min = [d_bl, d_br].min
            f_glow = f_min < 1.45 ? (1.0 - f_min / 1.45) * 0.54 : 0.0
            inner = in_bot_tri ? 0.38 : 0.29
            vig = 1.0 - Math.hypot((px - cx) / [1.0, hw].max, (py - cy) / [1.0, hh].max) * 0.20
            lum = (inner * vig + b_glow + f_glow) * row_stripe
            lum = 0.62 if !in_bot_tri && !in_side_tri && d_top * aspect < 1.2
            col = gold_color(lum)
            drawn = true
          elsif flap_open
            lum = 0.20 + 0.05 * row_stripe
            col = quantize_rgb(lum * 168, lum * 72, lum * 68)
            drawn = true
          end
        end

        if !drawn && rise_p > 0.02 && px >= paper_left && px <= paper_right && py >= paper_top && py <= top
          d_pb = [(px - paper_left).abs, (px - paper_right).abs, (py - paper_top).abs * aspect].min
          b_glow = d_pb < 1.35 ? (1.0 - d_pb / 1.35) * 0.58 : 0.0
          p_shade = 0.40 + 0.12 * (1.0 - (py - paper_top) / [1.0, paper_h].max)
          lined = 0.87 + 0.13 * Math.sin(py * 0.9)
          lum = p_shade * lined + b_glow
          if text_alpha > 0.05
            rel_y = (py - paper_top) / [1.0, paper_h].max
            lum *= lerp(1.0, 0.56, text_alpha) if rel_y > 0.12 && rel_y < 0.72
          end
          col = paper_color(lum)
          drawn = true
        end

        if !drawn && flap_open && in_triangle(px, py, left, top, right, top, cx, flap_tip_y)
          d_edge = [
            dist_to_seg(px, py * aspect, left, top * aspect, cx, flap_tip_y * aspect),
            dist_to_seg(px, py * aspect, right, top * aspect, cx, flap_tip_y * aspect)
          ].min
          if d_edge < 1.5
            lum = 0.48 + (1.0 - d_edge / 1.5) * 0.55
            col = gold_color(lum)
          else
            lum = 0.30 + 0.08 * row_stripe
            col = quantize_rgb(lum * 172, lum * 74, lum * 70)
          end
          drawn = true
        end

        next unless drawn

        ch = pick_glyph(lum, seed, flicker_bucket)
        put_cell(chars, fg, bg, art_w, art_h, x, y, ch, scale_rgb(col, env_alpha), cell_bg)
        glyph_count += 1
      end
    end

    if text_alpha > 0.08
      p_top_i = paper_top.round
      p_left_i = paper_left.round
      p_w_i = [1, paper_w.round].max
      p_h_i = [1, paper_h.round].max

      msg_specs = [
        [lines[0], 0.21, :left,   4.15],
        [lines[1], 0.41, :center, 4.55],
        [lines[2], 0.55, :center, 4.90],
        [lines[3], 0.69, :center, 5.25]
      ]
      msg_specs.each do |msg_text, frac_y, align, delay|
        next if msg_text.empty?

        fade = smoothstep(delay, delay + 0.65, t) * text_alpha
        next if fade <= 0.05

        ty = p_top_i + [1, (p_h_i * frac_y).round].max
        tx = if align == :left
               p_left_i + [2, (p_w_i * 0.08).to_i].max
             else
               p_left_i + [0, (p_w_i - msg_text.length) / 2].max
             end
        text_col = scale_rgb([255, 248, 232], fade)
        text_bg = scale_rgb([22, 18, 12], fade * 0.85)
        write_text_row(chars, fg, bg, art_w, art_h, tx - 1, ty, " #{msg_text} ", text_col, text_bg)
      end
    end
  end

  # 3. Dissolve transition particles
  if t >= 8.15 && t <= 10.60
    p = clamp((t - 8.15) / 2.25)
    span_x = art_w * 0.86
    span_y = art_h * 0.86
    pre.dissolve.each do |sx, sy, tx, ty, ch, life_start, is_crimson|
      local = clamp((p - life_start * 0.45) / 0.72)
      next if local <= 0.0 || local >= 1.0

      eased = ease_in_out_cubic(local)
      px = cx + lerp(sx, tx, eased) * span_x + Math.sin(t * 2.5 + life_start * 20.0) * 0.8
      py = art_h * 0.44 + lerp(sy, ty, eased) * span_y
      a = Math.sin(local * Math::PI)
      next if a < 0.08

      col = scale_rgb(is_crimson ? [246, 94, 106] : [238, 202, 130], a)
      put_cell(chars, fg, bg, art_w, art_h, px.round, py.round, ch, col)
      glyph_count += 1
    end
  end

  # 4. Blooming & bloomed ASCII rose + sepals + stem
  if t >= 9.15
    bloom_raw = clamp((t - 9.45) / 4.15)
    bloom = ease_out_cubic(bloom_raw)
    stem_p = ease_out_quart((t - 9.25) / 2.20)
    sepal_p = smoothstep(0.45, 0.85, bloom_raw)
    sway = t > 13.0 ? Math.sin((t - 13.0) * 0.95) * 0.75 : 0.0

    head_cx = cx + sway
    head_cy = art_h * 0.36
    max_r = [art_w * 0.25, art_h * aspect * 0.255].min
    stem_top = head_cy + (max_r * 0.82) / aspect
    stem_len = [4.0, (art_h - stem_top - 4.0) * 0.94].max
    stem_bot = stem_top + stem_len * stem_p
    mist_a = smoothstep(9.15, 10.10, t)

    min_x = [0, (head_cx - max_r - 3).to_i].max
    max_x = [art_w - 1, (head_cx + max_r + 3).to_i].min
    min_y = [0, (head_cy - (max_r / aspect) - 2).to_i].max
    max_y = [art_h - 1, (stem_bot + 2).to_i].min

    (min_y..max_y).each do |y|
      py = y + 0.5
      (min_x..max_x).each do |x|
        px = x + 0.5
        seed = seeds[y * art_w + x]

        drawn = false
        lum = 0.0
        col = [0, 0, 0]
        local_a = mist_a

        dx = px - head_cx
        dy = (py - head_cy) * aspect * 0.96
        dist = Math.hypot(dx, dy)
        theta = Math.atan2(dy, dx)
        crown = rose_crown_radius(theta)
        rho = dist / [0.001, max_r * crown].max

        if rho <= 1.04 && bloom > 0.01
          t_rot = theta + (1.0 - bloom) * 0.55
          if rho <= lerp(0.18, 1.02, bloom)
            found = nil
            PETAL_LAYERS.each_with_index do |(lr, lm, lamp, lphase, lbase, lrim), k|
              lg = clamp((bloom - k * 0.085) / 0.52)
              next if lg <= 0.02

              scaled_r = lr * lerp(0.35, 1.0, ease_out_cubic(lg))
              edge = scaled_r * (1.0 + lamp * Math.cos(lm * t_rot + lphase))
              if rho <= edge
                found = [k, lbase, lrim, clamp(rho / [0.001, edge].max)]
                break
              end
            end

            if found
              k, lbase, lrim, frac = found
              p_lum = lbase + (lrim - lbase) * (frac**2.35)
              p_lum *= 0.42 + 0.58 * smoothstep(0.0, 0.32, frac)
              edge_line = smoothstep(0.80, 0.99, frac)
              p_lum += edge_line * 0.30
              if rho < 0.36
                swirl = Math.sin(7.0 * t_rot + 26.0 * rho - t * 0.45)
                p_lum += 0.28 * [swirl, -0.4].max * (1.0 - rho / 0.36)
              end
              light_dir = clamp(0.92 - (dx / max_r) * 0.12 - (dy / max_r) * 0.18, 0.66, 1.18)
              p_lum *= light_dir
              rim_boost = edge_line * (k == 5 ? 0.95 : 0.72)
              local_a *= smoothstep(1.0, 0.91, frac) if k == 5 && frac > 0.94
              unless bloom_raw < 0.35 && seed > 0.38 + bloom_raw * 1.8
                lum = clamp(p_lum, 0.08, 1.0)
                col = rose_petal_color(lum, rim_boost)
                drawn = true
              end
            end
          end
        end

        if !drawn && sepal_p > 0.02
          sep_y_base = head_cy + (max_r * 0.87) / aspect
          dy_sep = (py - sep_y_base) * aspect
          if dy_sep >= -2.5 && dy_sep <= 3.0
            adx = (px - head_cx).abs
            span_l = max_r * 0.58 * sepal_p
            span_r = max_r * 0.50 * sepal_p
            in_l = px <= head_cx && adx <= span_l &&
                   (dy_sep + (adx / [1.0, span_l].max)**2 * 1.4).abs < 1.65 * (1.0 - adx / [1.0, span_l * 1.25].max)
            in_r = px >= head_cx && adx <= span_r &&
                   (dy_sep + (adx / [1.0, span_r].max)**2 * 1.4).abs < 1.65 * (1.0 - adx / [1.0, span_r * 1.25].max)
            if in_l || in_r
              lum = clamp(0.46 + 0.34 * (1.0 - adx / [1.0, max_r * 0.6].max) + 0.14 * (seed - 0.5), 0.2, 0.95)
              col = leaf_color(lum)
              local_a = sepal_p
              drawn = true
            end
          end
        end

        if !drawn && stem_p > 0.02 && py >= stem_top - 0.5 && py <= stem_bot
          v = clamp((py - stem_top) / [1.0, stem_len].max)
          stem_x = head_cx - 0.8 + Math.sin(v * Math::PI * 1.05) * 0.8 + sway * (1.0 - v) * 0.45
          half_w = lerp([1.8, max_r * 0.14].max, 0.75, v**0.72)
          dist_x = (px - stem_x).abs
          if dist_x <= half_w
            cyl = Math.cos((dist_x / half_w) * Math::PI * 0.48)
            hl = Math.exp(-(((px - (stem_x - half_w * 0.25)) / [0.3, half_w * 0.6].max)**2))
            fade_tip = 1.0 - smoothstep(0.68, 1.0, v)
            if seed < fade_tip + 0.30
              lum = clamp((0.24 + 0.36 * cyl + 0.28 * hl) * (0.45 + 0.55 * fade_tip), 0.14, 0.96)
              col = leaf_color(lum)
              local_a = mist_a * clamp(fade_tip * 1.35, 0.20, 1.0)
              drawn = true
            end
          end
        end

        next if !drawn || local_a <= 0.05

        ch = pick_glyph(lum, seed, flicker_bucket)
        put_cell(chars, fg, bg, art_w, art_h, x, y, ch, scale_rgb(col, local_a))
        glyph_count += 1
      end
    end

    if t >= 12.2
      gf = smoothstep(12.2, 13.6, t)
      petal_ch = ascii_only ? 'o' : '•'
      scale = [art_w, art_h * 2.0].min
      pre.petals.each do |ox, sy, spd, sway_amp, sway_freq, ph, delay|
        elapsed = t - 12.2 - delay * 0.45
        next if elapsed < 0.0

        cycle = 0.55
        dist = (elapsed * spd) % cycle
        prog = dist / cycle
        px = head_cx + (ox + Math.sin(elapsed * sway_freq + ph) * sway_amp) * scale
        py = art_h * (0.44 + sy * 0.65) + dist * art_h * 0.62
        next if py >= art_h - 2

        a = Math.sin(prog * Math::PI) * gf
        next if a < 0.12

        put_cell(chars, fg, bg, art_w, art_h, px.round, py.round, petal_ch, scale_rgb([255, 58, 76], a))
      end
    end
  end

  # 5. Bottom-left HUD overlay
  phase = phase_label(t)
  hud_y = art_h - 3
  if hud_y >= 1
    formatted_count = glyph_count.to_s.reverse.gsub(/(\d{3})(?=\d)/, '\\1,').reverse
    write_text_row(chars, fg, bg, art_w, art_h, 2, hud_y, credit[0, [1, art_w - 4].max], [108, 108, 114])
    write_text_row(chars, fg, bg, art_w, art_h, 2, hud_y + 1, 'letter   ', [92, 92, 98])
    write_text_row(chars, fg, bg, art_w, art_h, 11, hud_y + 1, phase, [220, 214, 206])
    write_text_row(chars, fg, bg, art_w, art_h, 2, hud_y + 2, 'letters  ', [92, 92, 98])
    write_text_row(chars, fg, bg, art_w, art_h, 11, hud_y + 2, formatted_count, [220, 214, 206])
  end

  # 6. Serialize with run-length deduplicated 24-bit ANSI codes
  out = []
  art_h.times do |y|
    row_start = y * art_w
    parts = []
    cur_fg = nil
    cur_bg = nil
    art_w.times do |x|
      idx = row_start + x
      ch = chars[idx]
      cf = ch == ' ' ? nil : fg[idx]
      cb = bg[idx]
      if cf != cur_fg || cb != cur_bg
        if cf.nil? && cb.nil?
          parts << RESET
        else
          codes = []
          codes << "38;2;#{cf[0]};#{cf[1]};#{cf[2]}" unless cf.nil?
          if !cb.nil?
            codes << "48;2;#{cb[0]};#{cb[1]};#{cb[2]}"
          elsif !cur_bg.nil?
            codes << '49'
          end
          parts << "\e[#{codes.join(';')}m"
        end
        cur_fg = cf
        cur_bg = cb
      end
      parts << ch
    end
    parts << RESET unless cur_fg.nil? && cur_bg.nil?
    out << parts.join
  end

  # 7. Compact simulated `rb letter.rb` footer panel
  if use_code
    sep = ascii_only ? '-' : '─'
    dot = ascii_only ? '*' : '●'
    cursor = ascii_only ? '|' : '█'
    out << "\e[38;2;48;48;56m#{sep * art_w}#{RESET}"

    status_label = paused ? 'paused' : "running · #{fps} fps"
    dot_col = paused ? '217;160;91' : '92;230;154'
    left_hdr = ' rb letter.rb'
    right_hdr = "#{dot} #{status_label} "
    gap = [1, art_w - left_hdr.length - right_hdr.length].max
    out << "\e[38;2;165;165;172m#{left_hdr}#{' ' * gap}\e[38;2;#{dot_col}m#{dot} \e[38;2;125;125;132m#{status_label} #{RESET}"

    active_idx = 0
    code_lines.each_with_index { |(_, _, st, _), i| active_idx = i if t >= st }
    _, full_text, st, en = code_lines[active_idx]
    prog = clamp((t - st) / [0.05, en - st].max)
    typed = t >= en ? full_text.length : (full_text.length * prog).to_i
    max_vis = 3
    start_idx = [0, [code_lines.length - max_vis, active_idx - (max_vis - 1)].min].max

    (start_idx...(start_idx + max_vis)).each do |i|
      if i > active_idx || i >= code_lines.length
        out << (' ' * art_w)
        next
      end
      lnum, ltxt, _, _ = code_lines[i]
      visible = i < active_idx ? ltxt : ltxt[0, typed]
      max_txt = [1, art_w - 7].max
      visible = visible[0, max_txt] if visible.length > max_txt
      show_cur = i == active_idx && ((t * 2.5).to_i.even?)
      cur_str = show_cur ? "\e[38;2;255;91;110m#{cursor}#{RESET}" : ''
      pad = [0, art_w - 5 - visible.length - (show_cur ? 1 : 0)].max
      out << format("\e[38;2;88;88;96m %2d  \e[38;2;222;214;206m%s%s%s%s", lnum, visible, cur_str, ' ' * pad, RESET)
    end
  end

  HOME + out.join("\r\n")
end

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

options = {
  fps: 24,
  speed: 1.0,
  once: false,
  at: nil,
  line1: DEFAULT_LINES[0],
  line2: DEFAULT_LINES[1],
  line3: DEFAULT_LINES[2],
  line4: DEFAULT_LINES[3],
  credit: DEFAULT_CREDIT,
  ascii: false,
  show_code: true
}

OptionParser.new do |opts|
  opts.banner = 'Usage: ruby letter.rb [options]'
  opts.on('--fps N', Integer, 'Target frames per second (default: 24)') { |v| options[:fps] = v }
  opts.on('--speed X', Float, 'Playback speed multiplier (default: 1.0)') { |v| options[:speed] = v }
  opts.on('--once', 'Play once and hold on the bloomed rose') { options[:once] = true }
  opts.on('--at SEC', Float, 'Freeze on a specific timestamp (0..17)') { |v| options[:at] = v }
  opts.on('--line1 TEXT', String, 'Salutation line') { |v| options[:line1] = v }
  opts.on('--line2 TEXT', String, 'Message line 2') { |v| options[:line2] = v }
  opts.on('--line3 TEXT', String, 'Message line 3') { |v| options[:line3] = v }
  opts.on('--line4 TEXT', String, 'Message line 4') { |v| options[:line4] = v }
  opts.on('--credit TEXT', String, 'HUD watermark line') { |v| options[:credit] = v }
  opts.on('--ascii', 'Use pure ASCII characters only') { options[:ascii] = true }
  opts.on('--no-code', 'Hide the simulated bottom code panel') { options[:show_code] = false }
end.parse!

fps = [[options[:fps], 5].max, 60].min
speed = [[options[:speed], 0.1].max, 5.0].min
frame_dt = 1.0 / fps
lines = [options[:line1], options[:line2], options[:line3], options[:line4]]
code_lines = build_code_lines(options[:line1])
pre = Precomputed.new

$stdout.sync = true
$stdout.write(ALT_ENTER + HIDE_CURSOR + CLEAR)

begin
  if options[:at]
    t_hold = clamp(options[:at], 0.0, TOTAL_DURATION)
    loop do
      cols, rows = terminal_size
      $stdout.write(render_frame(t_hold, cols, rows, lines, options[:credit], code_lines, pre, fps, options[:ascii], options[:show_code], true))
      sleep 0.25
    end
  end

  start_mono = Process.clock_gettime(Process::CLOCK_MONOTONIC)
  loop do
    loop_start = Process.clock_gettime(Process::CLOCK_MONOTONIC)
    elapsed = (loop_start - start_mono) * speed

    if options[:once] && elapsed >= TOTAL_DURATION
      t = TOTAL_DURATION
      finished_once = true
    else
      t = elapsed % TOTAL_DURATION
      finished_once = false
    end

    cols, rows = terminal_size
    $stdout.write(render_frame(t, cols, rows, lines, options[:credit], code_lines, pre, fps, options[:ascii], options[:show_code], finished_once))

    if finished_once
      sleep 0.2
      next
    end

    sleep_for = frame_dt - (Process.clock_gettime(Process::CLOCK_MONOTONIC) - loop_start)
    sleep(sleep_for) if sleep_for > 0.0
  end
rescue Interrupt
  # Clean exit on Ctrl+C
ensure
  $stdout.write(RESET + SHOW_CURSOR + ALT_EXIT)
end
