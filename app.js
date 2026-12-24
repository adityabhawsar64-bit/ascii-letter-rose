(() => {
  'use strict';

  // Logical art stage dimensions (upper ~81% of 9:16 portrait frame)
  const STAGE_W = 540;
  const STAGE_H = 780;
  const TOTAL_DURATION = 17.0; // 510 frames @ 30 fps
  const FPS = 30;
  const TOTAL_FRAMES = 510;

  // Grid resolution tuned so envelope ~4,800 chars, open paper ~6,900 chars, rose ~2,650 chars
  const CELL_W = 4.0;
  const CELL_H = 5.0;
  const COLS = Math.floor(STAGE_W / CELL_W);
  const ROWS = Math.floor(STAGE_H / CELL_H);

  // Uniform-width alphanumeric/symbol character sets for clean high-density matrix texture
  const GLYPH_SPARSE = '.:-+=*';
  const GLYPH_MID = 'acemnosruvwxz1234567890+=*#';
  const GLYPH_BRIGHT = '0123456789ABCDEFGHKMNOPQRSTUVWXYZ@#$%8BWM';

  // Default customizable text
  const DEFAULT_MSG = {
    line1: 'My dear nikkaa,',
    line2: 'some words fade,',
    line3: 'but a rose',
    line4: 'blooms for you',
    credit: 'letter.py · 2026',
  };

  // Simulated Python source lines (lines 48–71)
  const CODE_LINES = [
    { num: 48, text: 'def envelope(t):', start: 0.0, end: 0.75 },
    { num: 49, text: '    """Sealed letter with a wax heart."""', start: 0.75, end: 1.95 },
    { num: 50, text: '    u = (x - cx) / hw', start: 1.95, end: 2.55 },
    { num: 51, text: '    v = (y - cy) / hh', start: 2.55, end: 3.15 },
    { num: 52, text: '    flap = -1 + 1.25 * np.cos(angle)', start: 3.15, end: 3.9 },
    { num: 53, text: '    seal = np.hypot(x - cx, y - tip) < 54', start: 3.9, end: 4.7 },
    { num: 54, text: '    lum[seal] = 0.68 + 0.2 * glow', start: 4.7, end: 5.35 },
    { num: 55, text: '', start: 5.35, end: 5.45 },
    { num: 56, text: 'def paper(rise):', start: 5.45, end: 5.95 },
    { num: 57, text: '    top = cy + 10 - 520 * rise', start: 5.95, end: 6.6 },
    { num: 58, text: '    lum[inside] = 0.62     # cream page', start: 6.6, end: 7.45 },
    { num: 59, text: '    ink = "My dear nikkaa, a rose blooms for you"', start: 7.45, end: 8.35 },
    { num: 60, text: '', start: 8.35, end: 8.5 },
    { num: 61, text: 'def rose(bloom):', start: 8.5, end: 9.1 },
    { num: 62, text: '    for k in range(6):', start: 9.1, end: 9.75 },
    { num: 63, text: '        edge = r[k] * (1 + 0.1 * np.cos(m[k] * theta))', start: 9.75, end: 11.1 },
    { num: 64, text: '        petal = rho <= edge', start: 11.1, end: 11.8 },
    { num: 65, text: '        lum[petal] = 0.3 + 0.55 * (rho / edge) ** 2', start: 11.8, end: 12.95 },
    { num: 66, text: '    lum[rho < 0.2] += 0.25 * np.sin(8 * theta + 22 * rho)', start: 12.95, end: 13.9 },
    { num: 67, text: '', start: 13.9, end: 14.0 },
    { num: 68, text: 'for frame in range(510):', start: 14.0, end: 14.5 },
    { num: 69, text: '    scene(frame / 30)', start: 14.5, end: 15.0 },
    { num: 70, text: '    glow = blur(frame, sigma=12)', start: 15.0, end: 15.5 },
    { num: 71, text: '    write(frame + glow)', start: 15.5, end: 16.25 },
  ];

  // Rose geometry parameters (6 distinct concentric ruffled petal layers)
  const PETAL_LAYERS = [
    { r: 0.23, m: 3, amp: 0.12, phase: 0.55, base: 0.08, rim: 0.96 },
    { r: 0.38, m: 4, amp: 0.11, phase: 1.45, base: 0.07, rim: 0.94 },
    { r: 0.54, m: 5, amp: 0.10, phase: 2.15, base: 0.06, rim: 0.92 },
    { r: 0.70, m: 5, amp: 0.095, phase: 0.75, base: 0.07, rim: 0.94 },
    { r: 0.85, m: 6, amp: 0.10, phase: 2.55, base: 0.08, rim: 0.96 },
    { r: 1.00, m: 6, amp: 0.085, phase: 1.2,  base: 0.10, rim: 0.98 },
  ];

  // Math helpers
  const clamp = (v, lo = 0, hi = 1) => (v < lo ? lo : v > hi ? hi : v);
  const lerp = (a, b, t) => a + (b - a) * t;
  const smoothstep = (e0, e1, x) => {
    const t = clamp((x - e0) / (e1 - e0));
    return t * t * (3 - 2 * t);
  };
  const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t), 3);
  const easeInOutCubic = (t) => {
    const x = clamp(t);
    return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  };
  const easeOutQuart = (t) => 1 - Math.pow(1 - clamp(t), 4);

  function hash2(x, y) {
    let n = Math.imul(x, 374761393) + Math.imul(y, 668265263);
    n = (n ^ (n >>> 13)) >>> 0;
    n = Math.imul(n, 1274126177) >>> 0;
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
  }

  function hash1(i) {
    let n = Math.imul(i + 1, 2654435761) >>> 0;
    n = Math.imul(n ^ (n >>> 15), 2246822519) >>> 0;
    return ((n ^ (n >>> 13)) >>> 0) / 4294967296;
  }

  // Signed distance to a line segment (for clean envelope fold creases)
  function distToSeg(px, py, ax, ay, bx, by) {
    const vx = bx - ax;
    const vy = by - ay;
    const wx = px - ax;
    const wy = py - ay;
    const lenSq = vx * vx + vy * vy;
    const t = lenSq > 0 ? clamp((wx * vx + wy * vy) / lenSq) : 0;
    return Math.hypot(px - (ax + t * vx), py - (ay + t * vy));
  }

  // Point-in-triangle
  function inTriangle(px, py, ax, ay, bx, by, cx, cy) {
    const d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by);
    const d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy);
    const d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay);
    const hasNeg = d1 < 0 || d2 < 0 || d3 < 0;
    const hasPos = d1 > 0 || d2 > 0 || d3 > 0;
    return !(hasNeg && hasPos);
  }

  // Heart SDF approximation (centered at 0,0, ~1 unit radius)
  function heartField(x, y) {
    // Flip y so heart points downward
    const px = x * 1.12;
    const py = -y * 1.12 + 0.16;
    const a = px * px + py * py - 0.56;
    return a * a * a - px * px * py * py * py * 1.45;
  }

  // Color helpers (fast string formatting using quantized integer cache)
  const colorCache = new Map();
  function rgbStr(r, g, b, a = 1) {
    const ri = clamp(Math.round(r), 0, 255);
    const gi = clamp(Math.round(g), 0, 255);
    const bi = clamp(Math.round(b), 0, 255);
    if (a >= 0.99) {
      const key = (ri << 16) | (gi << 8) | bi;
      let s = colorCache.get(key);
      if (!s) {
        s = `rgb(${ri},${gi},${bi})`;
        if (colorCache.size < 4096) colorCache.set(key, s);
      }
      return s;
    }
    return `rgba(${ri},${gi},${bi},${a.toFixed(2)})`;
  }

  function goldColor(lum) {
    const l = clamp(lum, 0, 1.2);
    const t = clamp(l);
    return [
      lerp(56, 248, Math.pow(t, 0.78)),
      lerp(42, 224, Math.pow(t, 0.88)),
      lerp(18, 152, Math.pow(t, 1.18)),
    ];
  }

  function paperColor(lum) {
    const t = clamp(lum);
    return [
      lerp(46, 238, Math.pow(t, 0.82)),
      lerp(36, 212, Math.pow(t, 0.9)),
      lerp(22, 162, Math.pow(t, 1.05)),
    ];
  }

  function crimsonSealColor(lum) {
    const t = clamp(lum);
    return [
      lerp(60, 255, Math.pow(t, 0.65)),
      lerp(10, 118, Math.pow(t, 1.55)),
      lerp(14, 112, Math.pow(t, 1.65)),
    ];
  }

  function rosePetalColor(lum, rimBoost = 0) {
    const t = clamp(lum);
    const r = lerp(52, 255, Math.pow(t, 0.72)) + rimBoost * 18;
    const g = lerp(6, 128, Math.pow(t, 1.85)) + rimBoost * 78;
    const b = lerp(10, 126, Math.pow(t, 1.92)) + rimBoost * 74;
    return [r, g, b];
  }

  function greenLeafColor(lum) {
    const t = clamp(lum);
    return [
      lerp(18, 146, Math.pow(t, 1.2)),
      lerp(56, 236, Math.pow(t, 0.74)),
      lerp(28, 158, Math.pow(t, 1.1)),
    ];
  }

  // Rose outer organic crown radius as a function of angle
  function roseCrownRadius(theta) {
    // Classic lush cupped rose silhouette (rounded broad crown, soft side ruffles, tapered base)
    const topBump = 0.06 * Math.exp(-Math.pow(Math.sin((theta + Math.PI * 0.5) * 0.5), 2) * 8.0);
    const wave =
      0.048 * Math.cos(5 * theta + 1.05) +
      0.032 * Math.sin(3 * theta - 0.35) +
      0.018 * Math.cos(8 * theta + 1.9);
    const bottomTaper = -0.16 * Math.pow(Math.max(0, Math.sin(theta)), 2.0);
    return 0.98 + wave + topBump + bottomTaper;
  }

  // Precompute subtle twinkling stars
  const STARS = Array.from({ length: 135 }, (_, i) => ({
    x: hash1(i * 3 + 1) * STAGE_W,
    y: hash1(i * 3 + 2) * STAGE_H,
    size: 0.6 + hash1(i * 7 + 5) * 1.15,
    baseAlpha: 0.06 + hash1(i * 11 + 3) * 0.24,
    speed: 0.7 + hash1(i * 13 + 9) * 1.8,
    phase: hash1(i * 17 + 7) * Math.PI * 2,
    tint: hash1(i * 19 + 11),
  }));

  // Precompute falling crimson petals (spread across lower rose head & along the stem)
  const FALLING_PETALS = [
    { offsetX: -34, startY: 360, speedY: 22, swayAmp: 9, swayFreq: 0.9, phase: 0.4, rotSpeed: 0.6, rx: 2.6, ry: 5.2, delay: 0.1 },
    { offsetX: 18,  startY: 372, speedY: 26, swayAmp: 12, swayFreq: 0.8, phase: 1.7, rotSpeed: -0.5, rx: 3.0, ry: 6.0, delay: 0.3 },
    { offsetX: 52,  startY: 392, speedY: 24, swayAmp: 10, swayFreq: 1.1, phase: 2.4, rotSpeed: 0.7, rx: 2.4, ry: 4.8, delay: 0.5 },
    { offsetX: -58, startY: 410, speedY: 20, swayAmp: 11, swayFreq: 0.75, phase: 0.9, rotSpeed: -0.6, rx: 2.8, ry: 5.4, delay: 0.8 },
    { offsetX: 34,  startY: 428, speedY: 25, swayAmp: 13, swayFreq: 1.0, phase: 3.1, rotSpeed: 0.5, rx: 3.2, ry: 6.2, delay: 0.2 },
    { offsetX: -12, startY: 455, speedY: 28, swayAmp: 9, swayFreq: 0.85, phase: 1.2, rotSpeed: -0.7, rx: 2.5, ry: 5.0, delay: 0.7 },
    { offsetX: 68,  startY: 472, speedY: 21, swayAmp: 14, swayFreq: 0.7, phase: 2.0, rotSpeed: 0.8, rx: 2.8, ry: 5.6, delay: 1.0 },
    { offsetX: -40, startY: 492, speedY: 23, swayAmp: 10, swayFreq: 1.05, phase: 4.0, rotSpeed: -0.4, rx: 2.6, ry: 5.2, delay: 0.4 },
    { offsetX: 22,  startY: 515, speedY: 27, swayAmp: 12, swayFreq: 0.92, phase: 0.6, rotSpeed: 0.5, rx: 3.0, ry: 5.8, delay: 1.2 },
    { offsetX: -72, startY: 530, speedY: 19, swayAmp: 8, swayFreq: 0.8, phase: 2.8, rotSpeed: -0.5, rx: 2.4, ry: 4.6, delay: 0.6 },
    { offsetX: 48,  startY: 548, speedY: 24, swayAmp: 11, swayFreq: 0.95, phase: 1.5, rotSpeed: 0.6, rx: 2.7, ry: 5.4, delay: 0.9 },
    { offsetX: -4,  startY: 572, speedY: 22, swayAmp: 9, swayFreq: 1.15, phase: 3.6, rotSpeed: -0.6, rx: 2.9, ry: 5.6, delay: 1.4 },
    { offsetX: 84,  startY: 425, speedY: 23, swayAmp: 12, swayFreq: 0.88, phase: 0.3, rotSpeed: 0.4, rx: 2.5, ry: 5.0, delay: 1.1 },
    { offsetX: -88, startY: 455, speedY: 21, swayAmp: 10, swayFreq: 0.9, phase: 2.2, rotSpeed: -0.7, rx: 2.7, ry: 5.2, delay: 1.5 },
  ];

  // Precompute dissolve particles sampled across the open envelope area
  const DISSOLVE_PARTICLES = Array.from({ length: 340 }, (_, i) => {
    const u = hash1(i * 11 + 3) - 0.5;
    const v = hash1(i * 13 + 5) - 0.5;
    const sx = STAGE_W * 0.5 + u * 365;
    const sy = 365 + v * 330;
    const angle = Math.atan2(sy - 335, sx - STAGE_W * 0.5) + (hash1(i * 17 + 2) - 0.5) * 0.8;
    const spread = 35 + hash1(i * 19 + 7) * 175;
    const isCrimson = hash1(i * 29 + 1) > 0.62;
    return {
      sx,
      sy,
      tx: STAGE_W * 0.5 + Math.cos(angle) * spread * 0.45,
      ty: 295 + Math.sin(angle) * spread * 0.55 - hash1(i * 23 + 4) * 50,
      ch: GLYPH_BRIGHT[Math.floor(hash1(i * 31 + 9) * GLYPH_BRIGHT.length)],
      lifeStart: hash1(i * 37 + 1) * 0.45,
      isCrimson,
      size: 0.85 + hash1(i * 41 + 2) * 0.5,
    };
  });

  // Precompute static seeded character indices for envelope/rose texture
  const CELL_SEED = new Float32Array(COLS * ROWS);
  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      CELL_SEED[r * COLS + c] = hash2(c, r);
    }
  }

  // DOM refs
  const canvas = document.getElementById('art-canvas');
  const ctx = canvas.getContext('2d');
  const hudPhase = document.getElementById('hud-phase');
  const hudCount = document.getElementById('hud-count');
  const hudCredit = document.getElementById('hud-credit');
  const codeBody = document.getElementById('code-body');
  const statusDot = document.getElementById('status-dot');
  const statusText = document.getElementById('status-text');
  const btnPlay = document.getElementById('btn-play');
  const iconPause = document.getElementById('icon-pause');
  const iconPlay = document.getElementById('icon-play');
  const btnReplay = document.getElementById('btn-replay');
  const btnLoop = document.getElementById('btn-loop');
  const btnEdit = document.getElementById('btn-edit');
  const btnCinema = document.getElementById('btn-cinema');
  const timelineTrack = document.getElementById('timeline-track');
  const timelineFill = document.getElementById('timeline-fill');
  const editModal = document.getElementById('edit-modal');
  const editForm = document.getElementById('edit-form');
  const btnCloseModal = document.getElementById('btn-close-modal');
  const btnResetMsg = document.getElementById('btn-reset-msg');
  const btnCopyLink = document.getElementById('btn-copy-link');
  const toastEl = document.getElementById('toast');

  const inputLine1 = document.getElementById('input-line1');
  const inputLine2 = document.getElementById('input-line2');
  const inputLine3 = document.getElementById('input-line3');
  const inputLine4 = document.getElementById('input-line4');
  const inputCredit = document.getElementById('input-credit');

  // Offscreen canvases for crisp ASCII pass + optical bloom pass
  const glyphCanvas = document.createElement('canvas');
  const glyphCtx = glyphCanvas.getContext('2d');
  const bloomCanvas = document.createElement('canvas');
  const bloomCtx = bloomCanvas.getContext('2d');
  const bloomWideCanvas = document.createElement('canvas');
  const bloomWideCtx = bloomWideCanvas.getContext('2d');

  // DPR-aware sizing
  let dpr = 1;
  function configureCanvases() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(STAGE_W * dpr);
    canvas.height = Math.round(STAGE_H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    glyphCanvas.width = Math.round(STAGE_W * dpr);
    glyphCanvas.height = Math.round(STAGE_H * dpr);
    glyphCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    glyphCtx.textBaseline = 'middle';
    glyphCtx.textAlign = 'center';

    // Downsampled bloom layers (smooth Gaussian-like optical glow across every engine)
    bloomCanvas.width = Math.round(STAGE_W * 0.25);
    bloomCanvas.height = Math.round(STAGE_H * 0.25);
    bloomWideCanvas.width = Math.round(STAGE_W * 0.125);
    bloomWideCanvas.height = Math.round(STAGE_H * 0.125);
  }
  configureCanvases();
  window.addEventListener('resize', configureCanvases);

  // Load message from URL hash if present
  function loadMessage() {
    const msg = { ...DEFAULT_MSG };
    if (window.location.hash && window.location.hash.length > 1) {
      try {
        const params = new URLSearchParams(window.location.hash.slice(1));
        for (const key of ['line1', 'line2', 'line3', 'line4', 'credit']) {
          const val = params.get(key);
          if (val !== null) msg[key] = val.slice(0, 36);
        }
      } catch {
        // ignore invalid hash
      }
    }
    return msg;
  }

  let message = loadMessage();
  hudCredit.textContent = message.credit;

  // Animation state
  const urlParams = new URLSearchParams(window.location.search);
  const initialT = parseFloat(urlParams.get('t'));
  let currentTime = Number.isFinite(initialT) ? clamp(initialT, 0, TOTAL_DURATION) : 0;
  let playing = urlParams.get('paused') !== '1';
  let looping = true;
  let lastTimestamp = null;
  let lastRenderedCodeKey = '';
  let lastPhaseLabel = '';
  let lastCountStr = '';
  let scrubbing = false;
  let toastTimer = null;

  function showToast(text) {
    toastEl.textContent = text;
    toastEl.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.add('hidden'), 2000);
  }

  // Pick a crisp, visually uniform ASCII glyph matched to luminance tier (no random dark blotches)
  function pickGlyph(lum, seed, flickerBucket) {
    const set = lum < 0.16 ? GLYPH_SPARSE : lum < 0.58 ? GLYPH_MID : GLYPH_BRIGHT;
    const idx = Math.floor(hash1(Math.floor(seed * 9973) + flickerBucket) * set.length);
    return set[idx];
  }

  // Syntax highlight a slice of a Python line
  function escapeHtml(s) {
    return s
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function highlightPython(fullLine, visibleLen) {
    const raw = fullLine.slice(0, visibleLen);
    if (!raw) return '';

    const tokenRe = /("""[^"]*"""|"[^"]*"|#.*|\b(?:def|for|in|range|return|if|else)\b|\b\d+(?:\.\d+)?\b|[=+\-*/<>:()[\],.]+)/g;
    let out = '';
    let last = 0;
    let match;
    while ((match = tokenRe.exec(raw)) !== null) {
      if (match.index > last) {
        out += escapeHtml(raw.slice(last, match.index));
      }
      const tok = match[0];
      let cls = '';
      if (tok.startsWith('"""')) cls = 'tok-doc';
      else if (tok.startsWith('"')) cls = 'tok-str';
      else if (tok.startsWith('#')) cls = 'tok-com';
      else if (/^(def|for|in|range|return|if|else)$/.test(tok)) cls = 'tok-kw';
      else if (/^\d/.test(tok)) cls = 'tok-num';
      else cls = 'tok-op';

      out += `<span class="${cls}">${escapeHtml(tok)}</span>`;
      last = match.index + tok.length;
    }
    if (last < raw.length) {
      out += escapeHtml(raw.slice(last));
    }
    // Slight tint for function name after `def `
    out = out.replace(
      /(<span class="tok-kw">def<\/span>\s+)([a-zA-Z_]\w*)/,
      '$1<span class="tok-fn">$2</span>'
    );
    return out;
  }

  function updateCodePanel(t) {
    let activeIdx = 0;
    for (let i = 0; i < CODE_LINES.length; i++) {
      if (t >= CODE_LINES[i].start) activeIdx = i;
    }
    const line = CODE_LINES[activeIdx];
    const progress = clamp((t - line.start) / Math.max(0.05, line.end - line.start));
    const typedChars = t >= line.end ? line.text.length : Math.floor(line.text.length * progress);

    const key = `${activeIdx}:${typedChars}`;
    if (key === lastRenderedCodeKey) return;
    lastRenderedCodeKey = key;

    // Show 4 lines scrolling naturally (like the reel's compact editor pane)
    const maxVisible = 4;
    const startIdx = Math.max(0, Math.min(CODE_LINES.length - maxVisible, activeIdx - (maxVisible - 1)));
    let html = '';
    for (let i = startIdx; i < Math.min(CODE_LINES.length, startIdx + maxVisible); i++) {
      const item = CODE_LINES[i];
      if (i > activeIdx) {
        html += `<div class="code-row"><span class="line-num"></span><span class="line-content"></span></div>`;
        continue;
      }
      const len = i < activeIdx ? item.text.length : typedChars;
      const showCursor = i === activeIdx;
      const highlighted = highlightPython(item.text, len);
      html += `<div class="code-row"><span class="line-num">${item.num}</span><span class="line-content">${highlighted}${showCursor ? '<span class="code-cursor"></span>' : ''}</span></div>`;
    }
    codeBody.innerHTML = html;
  }

  // Draw the starfield directly onto the main stage canvas
  function drawStars(targetCtx, t) {
    targetCtx.fillStyle = '#020203';
    targetCtx.fillRect(0, 0, STAGE_W, STAGE_H);

    // Subtle deep atmospheric vignette
    const bgGrad = targetCtx.createRadialGradient(
      STAGE_W * 0.5, STAGE_H * 0.44, 20,
      STAGE_W * 0.5, STAGE_H * 0.48, STAGE_H * 0.65
    );
    bgGrad.addColorStop(0, 'rgba(20, 14, 18, 0.28)');
    bgGrad.addColorStop(1, 'rgba(0, 0, 0, 0)');
    targetCtx.fillStyle = bgGrad;
    targetCtx.fillRect(0, 0, STAGE_W, STAGE_H);

    for (let i = 0; i < STARS.length; i++) {
      const s = STARS[i];
      const twinkle = 0.65 + 0.35 * Math.sin(t * s.speed + s.phase);
      const a = s.baseAlpha * twinkle;
      targetCtx.fillStyle = s.tint > 0.72
        ? `rgba(255,214,200,${a.toFixed(3)})`
        : `rgba(220,224,235,${a.toFixed(3)})`;
      targetCtx.fillRect(s.x, s.y, s.size, s.size);
    }
  }

  // Draw the envelope + wax seal + rising paper onto the glyph layer
  function renderEnvelopeScene(gCtx, t, alpha) {
    if (alpha <= 0.01) return { count: 0, glowSpots: [], paperRect: null, textAlpha: 0 };

    const cx = STAGE_W * 0.5;
    // Envelope starts centered around y = 390 and shifts slightly down as paper rises
    const openProgress = easeInOutCubic((t - 2.65) / 1.45);
    const riseProgress = easeInOutCubic((t - 3.65) / 2.2);
    const cy = lerp(388, 438, riseProgress);

    const hw = 186;
    const hh = 114;
    const left = cx - hw;
    const right = cx + hw;
    const top = cy - hh;
    const bottom = cy + hh;
    const tipY = cy + 28; // inner flap triangle tip

    // Flap folds upward using cosine angle (slightly elongated so tip peeks above rising paper)
    const flapAngle = openProgress * Math.PI;
    const cosA = Math.cos(flapAngle);
    const flapTipY = top + (tipY - top + 34 * (openProgress > 0.5 ? 1 : 0)) * cosA;
    const flapOpen = openProgress > 0.5;

    // Paper sheet rising inside envelope
    const paperW = hw * 1.66;
    const paperH = 262;
    const paperLeft = cx - paperW * 0.5;
    const paperRight = cx + paperW * 0.5;
    const paperTop = lerp(top + 28, top - 134, riseProgress);
    const paperBottom = paperTop + paperH;

    // Wax seal fades softly as flap begins opening
    const sealVis = clamp(1 - smoothstep(2.45, 3.05, t));
    const sealPulse = 0.9 + 0.1 * Math.sin(t * 3.4);
    const sealX = cx;
    const sealY = tipY;
    const sealR = 26;

    const flickerBucket = Math.floor(t * 5.0);
    gCtx.font = '500 5.4px "JetBrains Mono", monospace';

    let count = 0;
    const glowSpots = [];

    if (sealVis > 0.04) {
      glowSpots.push({
        x: sealX,
        y: sealY,
        r: 72 * sealPulse,
        color: `rgba(215, 42, 54, ${(0.24 * sealVis * alpha).toFixed(3)})`,
      });
    }
    glowSpots.push({
      x: cx,
      y: lerp(cy, cy - 30, riseProgress),
      r: 235,
      color: `rgba(212, 174, 102, ${(0.08 * alpha).toFixed(3)})`,
    });

    const minCol = Math.max(0, Math.floor((left - 8) / CELL_W));
    const maxCol = Math.min(COLS - 1, Math.ceil((right + 8) / CELL_W));
    const minRow = Math.max(0, Math.floor((Math.min(top, flapTipY, paperTop) - 8) / CELL_H));
    const maxRow = Math.min(ROWS - 1, Math.ceil((bottom + 8) / CELL_H));

    // Precompute text fade-in alpha so we can softly darken the ASCII directly behind the serif text
    const textAlpha = riseProgress > 0.25 ? smoothstep(0.32, 0.88, riseProgress) * alpha : 0;

    for (let r = minRow; r <= maxRow; r++) {
      const y = (r + 0.5) * CELL_H;
      const rowStripe = 0.9 + 0.1 * Math.sin(r * 1.45);
      for (let c = minCol; c <= maxCol; c++) {
        const x = (c + 0.5) * CELL_W;
        const seed = CELL_SEED[r * COLS + c];

        let drawn = false;
        let lum = 0;
        let col = null;

        // 1. Wax heart seal on top (when sealed)
        if (sealVis > 0.05) {
          const dx = x - sealX;
          const dy = y - sealY;
          const d = Math.hypot(dx, dy);
          if (d <= sealR) {
            const nx = dx / sealR;
            const ny = dy / sealR;
            const hVal = heartField(nx * 1.15, ny * 1.15);
            const rim = smoothstep(0.72, 1.0, d / sealR);
            const innerEmboss = hVal < 0 ? 0.28 + 0.45 * (1 - clamp(Math.abs(hVal) * 2)) : 0;
            const waxShade = 0.46 + 0.22 * (1 - d / sealR) + 0.16 * (-nx * 0.5 - ny * 0.6);
            lum = clamp(waxShade + rim * 0.28 + innerEmboss * 0.35) * sealPulse;
            col = crimsonSealColor(lum);
            if (hVal < 0.03) {
              // brighten heart rim inside seal
              col = [
                Math.min(255, col[0] + 45),
                Math.min(255, col[1] + 24),
                Math.min(255, col[2] + 22),
              ];
            }
            drawn = true;
            // Fade seal cleanly when opening
            if (sealVis < 0.99 && seed > sealVis) drawn = false;
          }
        }

        // 2. Front envelope pocket (lower half + side triangles)
        if (!drawn && x >= left && x <= right && y >= top && y <= bottom) {
          const dLeftEdge = Math.abs(x - left);
          const dRightEdge = Math.abs(x - right);
          const dBottomEdge = Math.abs(y - bottom);
          const dTopEdge = Math.abs(y - top);
          const dDiagBL = distToSeg(x, y, left, bottom, cx, cy - 2);
          const dDiagBR = distToSeg(x, y, right, bottom, cx, cy - 2);
          const dDiagTL = distToSeg(x, y, left, top, cx, flapTipY);
          const dDiagTR = distToSeg(x, y, right, top, cx, flapTipY);

          const inTopFlap = !flapOpen && inTriangle(x, y, left, top, right, top, cx, flapTipY);
          const inBottomTri = inTriangle(x, y, left, bottom, right, bottom, cx, cy - 2);
          const inSideTri = inTriangle(x, y, left, top, left, bottom, cx, cy - 2)
            || inTriangle(x, y, right, top, right, bottom, cx, cy - 2);

          // Is this inside the visible rising paper window above the envelope pocket?
          const onPaperX = x >= paperLeft && x <= paperRight;
          const onPaperY = y >= paperTop && y <= paperBottom;
          const occludedByPocket = inBottomTri || inSideTri;

          if (inTopFlap) {
            // Closed or folding-down front flap
            const u = (x - cx) / hw;
            const v = (y - top) / Math.max(12, tipY - top);
            const bevel = Math.min(dDiagTL, dDiagTR, dTopEdge);
            const edgeGlow = bevel < 6 ? (1 - bevel / 6) * 0.62 : 0;
            lum = (0.34 + 0.2 * (1 - v) + 0.14 * (1 - Math.abs(u)) + edgeGlow) * rowStripe;
            col = goldColor(lum);
            drawn = true;
          } else if (riseProgress > 0.02 && onPaperX && onPaperY && !occludedByPocket && y < Math.max(top + 8, cy - 2)) {
            // Paper sheet peeking up inside the open envelope
            const dPaperBorder = Math.min(
              Math.abs(x - paperLeft),
              Math.abs(x - paperRight),
              Math.abs(y - paperTop)
            );
            const borderGlow = dPaperBorder < 5 ? (1 - dPaperBorder / 5) * 0.52 : 0;
            lum = 0.42 + 0.12 * rowStripe + borderGlow;
            lum *= 0.88 + 0.12 * Math.sin(y * 0.52);
            col = paperColor(lum);
            drawn = true;
          } else if (occludedByPocket || (!flapOpen && y >= top)) {
            // Envelope body pocket (smooth champagne gold shading with crisp glowing creases)
            const border = Math.min(dLeftEdge, dRightEdge, dBottomEdge);
            const borderGlow = border < 5.5 ? (1 - border / 5.5) * 0.62 : 0;
            const foldGlow = Math.min(dDiagBL, dDiagBR) < 5.5 ? (1 - Math.min(dDiagBL, dDiagBR) / 5.5) * 0.54 : 0;
            const innerShade = inBottomTri ? 0.38 : 0.29;
            const centerVignette = 1 - Math.hypot((x - cx) / hw, (y - cy) / hh) * 0.2;
            lum = (innerShade * centerVignette + borderGlow + foldGlow) * rowStripe;
            if (!inBottomTri && !inSideTri && dTopEdge < 4.5) lum = 0.62;
            col = goldColor(lum);
            drawn = true;
          } else if (flapOpen) {
            // Dark warm inner envelope lining visible behind rising paper
            lum = 0.18 + 0.04 * rowStripe;
            col = [lum * 165, lum * 72, lum * 68];
            drawn = true;
          }
        }

        // 3. Rising paper above the envelope top edge
        if (!drawn && riseProgress > 0.02 && x >= paperLeft && x <= paperRight && y >= paperTop && y <= top) {
          const dPaperBorder = Math.min(
            Math.abs(x - paperLeft),
            Math.abs(x - paperRight),
            Math.abs(y - paperTop)
          );
          const borderGlow = dPaperBorder < 5 ? (1 - dPaperBorder / 5) * 0.58 : 0;
          const paperShade = 0.40 + 0.12 * (1 - (y - paperTop) / paperH);
          const lined = 0.87 + 0.13 * Math.sin(y * 0.54);
          lum = paperShade * lined + borderGlow;

          // Slightly dim ASCII behind the glowing serif message lines for crystal readability
          if (textAlpha > 0.05) {
            const relY = y - paperTop;
            if (relY > 28 && relY < 185) {
              lum *= lerp(1.0, 0.58, textAlpha);
            }
          }
          col = paperColor(lum);
          drawn = true;
        }

        // 4. Open top flap peeking behind the rising paper
        if (!drawn && flapOpen && inTriangle(x, y, left, top, right, top, cx, flapTipY)) {
          const dEdge = Math.min(
            distToSeg(x, y, left, top, cx, flapTipY),
            distToSeg(x, y, right, top, cx, flapTipY)
          );
          const edgeGlow = dEdge < 5.5 ? (1 - dEdge / 5.5) * 0.68 : 0;
          if (dEdge < 6) {
            lum = 0.44 + edgeGlow;
            col = goldColor(lum);
          } else {
            lum = 0.30 + 0.08 * rowStripe;
            col = [lum * 168, lum * 72, lum * 68];
          }
          drawn = true;
        }

        if (!drawn) continue;

        const ch = pickGlyph(lum, seed, flickerBucket);
        if (ch === ' ') continue;

        gCtx.fillStyle = rgbStr(col[0], col[1], col[2], alpha);
        gCtx.fillText(ch, x, y);
        count++;
      }
    }

    return {
      count,
      glowSpots,
      paperRect: { x: paperLeft, y: paperTop, w: paperW, h: paperH },
      textAlpha,
    };
  }

  // Render the glowing italic serif message on top of the rising paper
  function drawLetterMessage(targetCtx, paperRect, textAlpha, t) {
    if (!paperRect || textAlpha <= 0.02) return;

    const lines = [
      { text: message.line1, yOff: 56, size: 28, align: 'left', xPad: 22, delay: 4.15 },
      { text: message.line2, yOff: 108, size: 22.5, align: 'center', xPad: 0, delay: 4.55 },
      { text: message.line3, yOff: 144, size: 22.5, align: 'center', xPad: 0, delay: 4.9 },
      { text: message.line4, yOff: 180, size: 22.5, align: 'center', xPad: 0, delay: 5.25 },
    ];

    targetCtx.save();
    for (const item of lines) {
      if (!item.text) continue;
      const fade = smoothstep(item.delay, item.delay + 0.65, t) * textAlpha;
      if (fade <= 0.01) continue;

      const x = item.align === 'left' ? paperRect.x + item.xPad : paperRect.x + paperRect.w * 0.5;
      const y = paperRect.y + item.yOff + (1 - fade) * 5;

      targetCtx.font = `italic 500 ${item.size}px "Cormorant Garamond", Georgia, serif`;
      targetCtx.textAlign = item.align;
      targetCtx.textBaseline = 'middle';

      // Soft dark halo so serif letters stay razor-sharp against the golden ASCII
      targetCtx.shadowColor = 'rgba(0, 0, 0, 0.92)';
      targetCtx.shadowBlur = 12;
      targetCtx.fillStyle = `rgba(255, 248, 232, ${fade.toFixed(3)})`;
      targetCtx.fillText(item.text, x, y);

      // Gentle warm cream glow
      targetCtx.shadowColor = 'rgba(255, 232, 185, 0.65)';
      targetCtx.shadowBlur = 8;
      targetCtx.fillText(item.text, x, y);
    }
    targetCtx.restore();
  }

  // Render dissolve transition particles (gold & crimson scattering)
  function renderDissolveParticles(gCtx, t) {
    if (t < 8.15 || t > 10.6) return { count: 0, glowSpots: [] };

    const p = clamp((t - 8.15) / 2.25);
    let count = 0;
    gCtx.font = '500 5.8px "JetBrains Mono", monospace';

    for (let i = 0; i < DISSOLVE_PARTICLES.length; i++) {
      const pt = DISSOLVE_PARTICLES[i];
      const local = clamp((p - pt.lifeStart * 0.45) / 0.72);
      if (local <= 0 || local >= 1) continue;

      const eased = easeInOutCubic(local);
      const x = lerp(pt.sx, pt.tx, eased) + Math.sin(t * 2.5 + i) * 6 * (1 - local);
      const y = lerp(pt.sy, pt.ty, eased) + Math.cos(t * 2.1 + i * 0.7) * 5;
      const a = Math.sin(local * Math.PI);
      if (a < 0.08) continue;

      const col = pt.isCrimson ? [242, 92, 102] : [232, 198, 128];
      gCtx.fillStyle = rgbStr(col[0], col[1], col[2], a * 0.9);
      gCtx.fillText(pt.ch, x, y);
      count++;
    }

    const glowSpots = [
      {
        x: STAGE_W * 0.5,
        y: 300,
        r: 170,
        color: `rgba(195, 48, 60, ${(0.12 * Math.sin(p * Math.PI)).toFixed(3)})`,
      },
    ];
    return { count, glowSpots };
  }

  // Render the blooming & bloomed ASCII rose + green sepals + stem
  function renderRoseScene(gCtx, t) {
    if (t < 9.15) return { count: 0, glowSpots: [] };

    const bloomRaw = clamp((t - 9.45) / 4.15);
    const bloom = easeOutCubic(bloomRaw);
    const stemProgress = easeOutQuart((t - 9.25) / 2.2);
    const sepalProgress = smoothstep(0.45, 0.85, bloomRaw);
    const sway = t > 13.0 ? Math.sin((t - 13.0) * 0.95) * 4.5 : 0;

    const headCx = STAGE_W * 0.5 + sway;
    const headCy = 296;
    const maxR = 132;

    const glowSpots = [
      {
        x: headCx,
        y: headCy,
        r: lerp(65, 225, bloom),
        color: `rgba(218, 44, 58, ${(lerp(0.08, 0.24, bloom) * (0.94 + 0.06 * Math.sin(t * 2.1))).toFixed(3)})`,
      },
      {
        x: headCx - 6,
        y: headCy + 145,
        r: 110,
        color: `rgba(62, 185, 98, ${(0.09 * stemProgress).toFixed(3)})`,
      },
    ];

    const flickerBucket = Math.floor(t * 4.2);
    gCtx.font = '500 5.4px "JetBrains Mono", monospace';

    let count = 0;
    const stemTopY = headCy + 108;
    const stemMaxLen = 195;
    const stemBotY = stemTopY + stemMaxLen * stemProgress;

    const minCol = Math.max(0, Math.floor((headCx - maxR - 25) / CELL_W));
    const maxCol = Math.min(COLS - 1, Math.ceil((headCx + maxR + 25) / CELL_W));
    const minRow = Math.max(0, Math.floor((headCy - maxR - 20) / CELL_H));
    const maxRow = Math.min(ROWS - 1, Math.ceil((stemBotY + 12) / CELL_H));

    // Gentle initial mist fade-in before dense petals unfurl
    const mistAlpha = smoothstep(9.15, 10.1, t);

    for (let r = minRow; r <= maxRow; r++) {
      const y = (r + 0.5) * CELL_H;
      for (let c = minCol; c <= maxCol; c++) {
        const x = (c + 0.5) * CELL_W;
        const seed = CELL_SEED[r * COLS + c];

        let drawn = false;
        let lum = 0;
        let col = null;
        let localAlpha = mistAlpha;

        // 1. Rose head (6 concentric ruffled petal layers)
        const dx = x - headCx;
        const dy = (y - headCy) * 0.96;
        const dist = Math.hypot(dx, dy);
        const theta = Math.atan2(dy, dx);
        const crownMod = roseCrownRadius(theta);
        const rho = dist / (maxR * crownMod);

        if (rho <= 1.04 && bloom > 0.01) {
          // Slight rotational unfurl as rose blooms
          const twist = (1 - bloom) * 0.55;
          const tRot = theta + twist;

          // Determine petal layer from innermost outward
          const visibleRadius = lerp(0.18, 1.02, bloom);
          if (rho <= visibleRadius) {
            let foundLayer = null;
            for (let k = 0; k < PETAL_LAYERS.length; k++) {
              const L = PETAL_LAYERS[k];
              const layerGrowth = clamp((bloom - k * 0.085) / 0.52);
              if (layerGrowth <= 0.02) continue;

              const scaledR = L.r * lerp(0.35, 1.0, easeOutCubic(layerGrowth));
              const edge = scaledR * (1 + L.amp * Math.cos(L.m * tRot + L.phase));
              if (rho <= edge) {
                foundLayer = { L, edge, k, frac: clamp(rho / Math.max(0.001, edge)) };
                break;
              }
            }

            if (foundLayer) {
              const { L, frac, k } = foundLayer;
              // Crisp dark valley inside each petal -> glowing bright blush-pink rim at edge!
              let petalLum = L.base + (L.rim - L.base) * Math.pow(frac, 2.35);

              // Subtle crease shadow right near the start of each outer petal ring
              const innerValley = smoothstep(0.0, 0.32, frac);
              petalLum *= 0.42 + 0.58 * innerValley;

              // Sharp bright highlight along every concentric petal rim
              const edgeLine = smoothstep(0.82, 0.99, frac);
              petalLum += edgeLine * 0.28;

              // Hypnotic center spiral swirl
              if (rho < 0.36) {
                const swirlWave = Math.sin(7 * tRot + 26 * rho - t * 0.45);
                petalLum += 0.28 * Math.max(-0.4, swirlWave) * (1 - rho / 0.36);
              }

              // Soft directional top-left sheen
              const lightDir = clamp(0.92 - (dx / maxR) * 0.12 - (dy / maxR) * 0.18, 0.66, 1.18);
              petalLum *= lightDir;

              // Blush-white rim glow on crisp petal contours
              const rimBoost = edgeLine * (k === 5 ? 0.95 : 0.72);

              // Outer edge feathering so silhouette glows smoothly
              if (k === 5 && frac > 0.94) {
                localAlpha *= smoothstep(1.0, 0.91, frac);
              }

              // Slightly sparser during early blooming mist
              if (bloomRaw < 0.35 && seed > 0.38 + bloomRaw * 1.8) {
                drawn = false;
              } else {
                lum = clamp(petalLum, 0.08, 1.0);
                col = rosePetalColor(lum, rimBoost);
                drawn = true;
              }
            }
          }
        }

        // 2. Green sepals/leaves flaring beneath the rose head
        if (!drawn && sepalProgress > 0.02 && y >= headCy + 82 && y <= headCy + 148) {
          const inLeftSepal =
            x >= headCx - 74 * sepalProgress &&
            x <= headCx - 2 &&
            Math.abs(y - (headCy + 116 - Math.pow((x - headCx) / 52, 2) * 10)) < 13 * (1 - Math.abs(x - headCx) / 92);
          const inRightSepal =
            x >= headCx + 2 &&
            x <= headCx + 62 * sepalProgress &&
            Math.abs(y - (headCy + 118 - Math.pow((x - headCx) / 48, 2) * 11)) < 14 * (1 - Math.abs(x - headCx) / 80);

          if (inLeftSepal || inRightSepal) {
            const distFromStem = Math.abs(x - headCx);
            const leafShade = 0.42 + 0.36 * (1 - clamp(distFromStem / 72)) + 0.18 * (seed - 0.5);
            lum = clamp(leafShade, 0.2, 0.95);
            col = greenLeafColor(lum);
            localAlpha = sepalProgress;
            drawn = true;
          }
        }

        // 3. Green vertical stem with gentle natural curve and tapering fade
        if (!drawn && stemProgress > 0.02 && y >= stemTopY - 8 && y <= stemBotY) {
          const v = (y - stemTopY) / stemMaxLen; // 0 top .. 1 bottom
          const stemCurveX = headCx - 8 + Math.sin(v * Math.PI * 1.05) * 6 + sway * (1 - v) * 0.45;
          const halfW = lerp(19, 3.8, Math.pow(clamp(v), 0.72));
          const distX = Math.abs(x - stemCurveX);
          if (distX <= halfW) {
            const cyl = Math.cos((distX / halfW) * Math.PI * 0.48);
            const highlight = Math.exp(-Math.pow((x - (stemCurveX - halfW * 0.25)) / (halfW * 0.6), 2));
            const fadeTip = 1 - smoothstep(0.66, 1.0, v);
            if (seed < fadeTip + 0.28) {
              lum = clamp((0.24 + 0.36 * cyl + 0.28 * highlight) * (0.45 + 0.55 * fadeTip), 0.12, 0.96);
              col = greenLeafColor(lum);
              localAlpha = mistAlpha * clamp(fadeTip * 1.35, 0.18, 1);
              drawn = true;
            }
          }
        }

        if (!drawn || localAlpha <= 0.05) continue;

        const ch = pickGlyph(lum, seed, flickerBucket);
        if (ch === ' ') continue;

        gCtx.fillStyle = rgbStr(col[0], col[1], col[2], localAlpha);
        gCtx.fillText(ch, x, y);
        count++;
      }
    }

    return { count, glowSpots };
  }

  // Draw small elongated glowing crimson falling petals once rose is blooming/bloomed
  function drawFallingPetals(targetCtx, t) {
    if (t < 12.2) return;
    const globalFade = smoothstep(12.2, 13.6, t);

    targetCtx.save();
    for (let i = 0; i < FALLING_PETALS.length; i++) {
      const p = FALLING_PETALS[i];
      const elapsed = t - 12.2 - p.delay * 0.45;
      if (elapsed < 0) continue;

      const cycleLen = 280;
      const dist = (elapsed * p.speedY) % cycleLen;
      const progress = dist / cycleLen;
      const x = STAGE_W * 0.5 + p.offsetX * 0.68 + Math.sin(elapsed * p.swayFreq + p.phase) * p.swayAmp;
      const y = p.startY + dist - 30;
      if (y > STAGE_H - 35) continue;

      const alpha = Math.sin(progress * Math.PI) * globalFade * 0.92;
      if (alpha < 0.05) continue;

      const rot = p.phase + elapsed * p.rotSpeed + Math.cos(elapsed * p.swayFreq) * 0.35;

      targetCtx.save();
      targetCtx.translate(x, y);
      targetCtx.rotate(rot);
      targetCtx.shadowColor = `rgba(255, 42, 68, ${(0.8 * alpha).toFixed(3)})`;
      targetCtx.shadowBlur = 10;
      targetCtx.fillStyle = `rgba(244, 48, 66, ${alpha.toFixed(3)})`;
      targetCtx.beginPath();
      targetCtx.ellipse(0, 0, p.rx, p.ry, 0, 0, Math.PI * 2);
      targetCtx.fill();

      // tiny bright inner highlight
      targetCtx.fillStyle = `rgba(255, 168, 174, ${(alpha * 0.55).toFixed(3)})`;
      targetCtx.beginPath();
      targetCtx.ellipse(-p.rx * 0.25, -p.ry * 0.22, p.rx * 0.35, p.ry * 0.4, 0, 0, Math.PI * 2);
      targetCtx.fill();
      targetCtx.restore();
    }
    targetCtx.restore();
  }

  function getPhaseLabel(t) {
    if (t < 2.65) return 'sealed';
    if (t < 8.55) return 'opening';
    if (t < 13.55) return 'blooming';
    return 'bloomed';
  }

  function renderFrame(t) {
    // 1. Background stars
    drawStars(ctx, t);

    // 2. Clear offscreen crisp glyph buffer
    glyphCtx.clearRect(0, 0, STAGE_W, STAGE_H);

    // Envelope alpha fades out during dissolve transition
    const envAlpha = t < 8.0 ? 1 : 1 - smoothstep(8.0, 9.05, t);
    let totalGlyphs = 0;
    const allGlows = [];

    const envRes = renderEnvelopeScene(glyphCtx, t, envAlpha);
    totalGlyphs += envRes.count;
    allGlows.push(...envRes.glowSpots);

    const dissolveRes = renderDissolveParticles(glyphCtx, t);
    totalGlyphs += dissolveRes.count;
    allGlows.push(...dissolveRes.glowSpots);

    const roseRes = renderRoseScene(glyphCtx, t);
    totalGlyphs += roseRes.count;
    allGlows.push(...roseRes.glowSpots);

    // 3. Soft radial atmospheric halos behind the art
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    for (const spot of allGlows) {
      const grad = ctx.createRadialGradient(spot.x, spot.y, 0, spot.x, spot.y, spot.r);
      grad.addColorStop(0, spot.color);
      grad.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = grad;
      ctx.fillRect(spot.x - spot.r, spot.y - spot.r, spot.r * 2, spot.r * 2);
    }
    ctx.restore();

    // 4. Dual-pass additive bloom glow derived directly from the crisp glyph layer
    bloomCtx.clearRect(0, 0, bloomCanvas.width, bloomCanvas.height);
    bloomCtx.drawImage(glyphCanvas, 0, 0, bloomCanvas.width, bloomCanvas.height);

    bloomWideCtx.clearRect(0, 0, bloomWideCanvas.width, bloomWideCanvas.height);
    bloomWideCtx.drawImage(bloomCanvas, 0, 0, bloomWideCanvas.width, bloomWideCanvas.height);

    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.globalAlpha = 0.68;
    ctx.drawImage(bloomCanvas, 0, 0, STAGE_W, STAGE_H);
    ctx.globalAlpha = 0.48;
    ctx.drawImage(bloomWideCanvas, 0, 0, STAGE_W, STAGE_H);
    ctx.restore();

    // 5. Crisp ASCII glyphs on top
    ctx.drawImage(glyphCanvas, 0, 0, STAGE_W, STAGE_H);

    // 6. Glowing italic serif letter message on top of rising paper
    if (envRes.textAlpha > 0.01 && envAlpha > 0.05) {
      drawLetterMessage(ctx, envRes.paperRect, envRes.textAlpha * envAlpha, t);
    }

    // 7. Falling glowing crimson petals in blooming/bloomed phase
    drawFallingPetals(ctx, t);

    // 8. Update HUD readouts
    const phase = getPhaseLabel(t);
    if (phase !== lastPhaseLabel) {
      lastPhaseLabel = phase;
      hudPhase.textContent = phase;
    }
    const countStr = totalGlyphs.toLocaleString('en-US');
    if (countStr !== lastCountStr) {
      lastCountStr = countStr;
      hudCount.textContent = countStr;
    }

    // 9. Update code panel & timeline bar
    updateCodePanel(t);
    if (!scrubbing) {
      const pct = (t / TOTAL_DURATION) * 100;
      timelineFill.style.width = `${pct.toFixed(2)}%`;
      timelineTrack.setAttribute('aria-valuenow', t.toFixed(1));
    }
  }

  function updatePlayUI() {
    iconPause.classList.toggle('hidden', !playing);
    iconPlay.classList.toggle('hidden', playing);
    statusDot.classList.toggle('paused', !playing);
    statusText.textContent = playing ? `running · ${FPS} fps` : 'paused';
  }

  function togglePlay() {
    if (!playing && currentTime >= TOTAL_DURATION - 0.02) {
      currentTime = 0;
    }
    playing = !playing;
    lastTimestamp = null;
    updatePlayUI();
  }

  function replay() {
    currentTime = 0;
    playing = true;
    lastTimestamp = null;
    updatePlayUI();
    renderFrame(currentTime);
  }

  function tick(timestamp) {
    if (lastTimestamp === null) lastTimestamp = timestamp;
    const dt = Math.min((timestamp - lastTimestamp) / 1000, 0.1);
    lastTimestamp = timestamp;

    if (playing && !scrubbing) {
      currentTime += dt;
      if (currentTime >= TOTAL_DURATION) {
        if (looping) {
          currentTime = currentTime % TOTAL_DURATION;
        } else {
          currentTime = TOTAL_DURATION;
          playing = false;
          updatePlayUI();
        }
      }
    }

    renderFrame(currentTime);
    requestAnimationFrame(tick);
  }

  // Controls wiring
  btnPlay.addEventListener('click', togglePlay);
  btnReplay.addEventListener('click', replay);
  btnLoop.addEventListener('click', () => {
    looping = !looping;
    btnLoop.classList.toggle('active', looping);
    showToast(looping ? 'Loop on' : 'Loop off');
  });
  btnCinema.addEventListener('click', () => {
    document.body.classList.toggle('cinema-mode');
  });

  // Timeline scrubbing
  function seekFromPointer(clientX) {
    const rect = timelineTrack.getBoundingClientRect();
    const frac = clamp((clientX - rect.left) / rect.width);
    currentTime = frac * TOTAL_DURATION;
    timelineFill.style.width = `${(frac * 100).toFixed(2)}%`;
    renderFrame(currentTime);
  }

  timelineTrack.addEventListener('pointerdown', (e) => {
    scrubbing = true;
    timelineTrack.setPointerCapture(e.pointerId);
    seekFromPointer(e.clientX);
  });
  timelineTrack.addEventListener('pointermove', (e) => {
    if (scrubbing) seekFromPointer(e.clientX);
  });
  timelineTrack.addEventListener('pointerup', () => {
    scrubbing = false;
    lastTimestamp = null;
  });

  // Keyboard shortcuts
  window.addEventListener('keydown', (e) => {
    if (!editModal.classList.contains('hidden')) {
      if (e.key === 'Escape') editModal.classList.add('hidden');
      return;
    }
    if (e.code === 'Space') {
      e.preventDefault();
      togglePlay();
    } else if (e.key === 'r' || e.key === 'R') {
      replay();
    } else if (e.key === 'h' || e.key === 'H') {
      document.body.classList.toggle('cinema-mode');
    } else if (e.key === 'ArrowRight') {
      currentTime = clamp(currentTime + 1.0, 0, TOTAL_DURATION);
      renderFrame(currentTime);
    } else if (e.key === 'ArrowLeft') {
      currentTime = clamp(currentTime - 1.0, 0, TOTAL_DURATION);
      renderFrame(currentTime);
    }
  });

  // Customize modal wiring
  function openModal() {
    inputLine1.value = message.line1;
    inputLine2.value = message.line2;
    inputLine3.value = message.line3;
    inputLine4.value = message.line4;
    inputCredit.value = message.credit;
    editModal.classList.remove('hidden');
  }

  btnEdit.addEventListener('click', openModal);
  btnCloseModal.addEventListener('click', () => editModal.classList.add('hidden'));
  editModal.addEventListener('click', (e) => {
    if (e.target === editModal) editModal.classList.add('hidden');
  });

  function syncHash() {
    const params = new URLSearchParams();
    for (const key of ['line1', 'line2', 'line3', 'line4', 'credit']) {
      if (message[key] !== DEFAULT_MSG[key]) params.set(key, message[key]);
    }
    const qs = params.toString();
    history.replaceState(null, '', qs ? `#${qs}` : window.location.pathname);
  }

  editForm.addEventListener('submit', (e) => {
    e.preventDefault();
    message = {
      line1: inputLine1.value.trim(),
      line2: inputLine2.value.trim(),
      line3: inputLine3.value.trim(),
      line4: inputLine4.value.trim(),
      credit: inputCredit.value.trim(),
    };
    hudCredit.textContent = message.credit;
    syncHash();
    editModal.classList.add('hidden');
    replay();
  });

  btnResetMsg.addEventListener('click', () => {
    inputLine1.value = DEFAULT_MSG.line1;
    inputLine2.value = DEFAULT_MSG.line2;
    inputLine3.value = DEFAULT_MSG.line3;
    inputLine4.value = DEFAULT_MSG.line4;
    inputCredit.value = DEFAULT_MSG.credit;
  });

  btnCopyLink.addEventListener('click', async () => {
    message = {
      line1: inputLine1.value.trim(),
      line2: inputLine2.value.trim(),
      line3: inputLine3.value.trim(),
      line4: inputLine4.value.trim(),
      credit: inputCredit.value.trim(),
    };
    hudCredit.textContent = message.credit;
    syncHash();
    try {
      await navigator.clipboard.writeText(window.location.href);
      showToast('Share link copied');
    } catch {
      showToast('Updated URL hash');
    }
  });

  // Expose tiny helper for frame inspection/testing
  window.__LETTER_APP__ = {
    seek(seconds) {
      currentTime = clamp(seconds, 0, TOTAL_DURATION);
      renderFrame(currentTime);
    },
    pause() {
      playing = false;
      updatePlayUI();
    },
    play() {
      playing = true;
      lastTimestamp = null;
      updatePlayUI();
    },
    duration: TOTAL_DURATION,
    totalFrames: TOTAL_FRAMES,
  };

  updatePlayUI();
  renderFrame(currentTime);
  requestAnimationFrame(tick);
})();
