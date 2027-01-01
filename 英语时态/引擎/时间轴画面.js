/* 英语十六大时态 · 4K 动态时间轴教学引擎 (3840x2160 native 4K @ 24fps, logical 1280x720 x3) */
'use strict';

const plates = {};
window.loadLessonPlates = async function(files) {
  await Promise.all(Object.entries(files).map(async ([name, url]) => {
    const im = new Image();
    im.src = url;
    await im.decode();
    plates[name] = im;
  }));
};

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function smoothstep(v) { const u = clamp01(v); return u * u * (3 - 2 * u); }

function fitWords(s, x, y, maxW, base, col, family = sans, weight = 600, minFs = 11) {
  let fs = base;
  font(fs, family, weight);
  while (g.measureText(s).width > maxW && fs > minFs) { fs -= 0.5; font(fs, family, weight); }
  type(s, x, y, fs, col, family, weight);
  return fs;
}

function fitWordsCentered(s, cx, y, maxW, base, col, family = sans, weight = 600, minFs = 11) {
  g.save();
  g.textAlign = 'center';
  const fs = fitWords(s, cx, y, maxW, base, col, family, weight, minFs);
  g.restore();
  return fs;
}

function badgePill(txt, x, y, bg, fg = '#fff', fs = 14, h = 25, pad = 20, maxW = 0) {
  let useFs = fs;
  font(useFs, sans, 700);
  if (maxW > 0) {
    while (g.measureText(txt).width + pad > maxW && useFs > 10.5) { useFs -= 0.5; font(useFs, sans, 700); }
  }
  const w = Math.ceil(g.measureText(txt).width) + pad;
  rounded(x, y, w, h, h / 2, bg);
  type(txt, x + pad / 2, y + Math.round(h * 0.72), useFs, fg, sans, 700);
  return w;
}

function badgePillCentered(txt, cx, y, bg, fg = '#fff', fs = 13.5, h = 24, pad = 18, maxW = 0) {
  let useFs = fs;
  font(useFs, sans, 700);
  if (maxW > 0) {
    while (g.measureText(txt).width + pad > maxW && useFs > 10) { useFs -= 0.5; font(useFs, sans, 700); }
  }
  const w = Math.ceil(g.measureText(txt).width) + pad;
  rounded(cx - w / 2, y, w, h, h / 2, bg);
  g.save();
  g.textAlign = 'center';
  type(txt, cx, y + Math.round(h * 0.72), useFs, fg, sans, 700);
  g.restore();
  return w;
}

/* Draw English sentence with highlighted target tense span (e.g. "I [[have written]] ten pages.") */
function drawHighlightedEn(rawText, x, y, maxW, baseFs, baseCol = ink, hlCol = ember, weight = 600, lh = 0) {
  const segs = [];
  const re = /\[\[([^\]]+)\]\]/g;
  let last = 0, m;
  while ((m = re.exec(rawText)) !== null) {
    if (m.index > last) segs.push({ t: rawText.slice(last, m.index), hl: false });
    segs.push({ t: m[1], hl: true });
    last = m.index + m[0].length;
  }
  if (last < rawText.length) segs.push({ t: rawText.slice(last), hl: false });
  const plain = segs.map(s => s.t).join('');

  // Fit single line if possible, else wrap cleanly to 2 lines
  let fs = baseFs;
  font(fs, latin, weight);
  if (g.measureText(plain).width <= maxW) {
    let cx = x;
    for (const seg of segs) {
      font(fs, latin, seg.hl ? 750 : weight);
      const sw = g.measureText(seg.t).width;
      if (seg.hl) {
        rounded(cx - 3, y - fs * 0.84, sw + 6, fs * 1.12, 4, 'rgba(173,73,45,0.14)');
        rect(cx, y + 3, sw, 2.5, hlCol);
      }
      type(seg.t, cx, y, fs, seg.hl ? hlCol : baseCol, latin, seg.hl ? 750 : weight);
      cx += sw;
    }
    return y;
  }
  // Shrink moderately first before wrapping
  while (g.measureText(plain).width > maxW && fs > Math.max(15, baseFs - 5)) {
    fs -= 0.5;
    font(fs, latin, weight);
  }
  if (g.measureText(plain).width <= maxW) {
    let cx = x;
    for (const seg of segs) {
      font(fs, latin, seg.hl ? 750 : weight);
      const sw = g.measureText(seg.t).width;
      if (seg.hl) {
        rounded(cx - 3, y - fs * 0.84, sw + 6, fs * 1.12, 4, 'rgba(173,73,45,0.14)');
        rect(cx, y + 3, sw, 2.5, hlCol);
      }
      type(seg.t, cx, y, fs, seg.hl ? hlCol : baseCol, latin, seg.hl ? 750 : weight);
      cx += sw;
    }
    return y;
  }
  // Word-level 2-line wrap preserving highlight tokens
  const words = [];
  for (const seg of segs) {
    for (const tok of seg.t.split(/(\s+)/)) {
      if (tok) words.push({ t: tok, hl: seg.hl });
    }
  }
  const lines = [[]];
  let curW = 0;
  for (const w of words) {
    font(fs, latin, w.hl ? 750 : weight);
    const ww = g.measureText(w.t).width;
    if (curW > 0 && w.t.trim() && curW + ww > maxW) {
      lines.push([w]);
      curW = ww;
    } else {
      lines[lines.length - 1].push(w);
      curW += ww;
    }
  }
  const stepH = lh || Math.round(fs * 1.32);
  lines.forEach((ln, idx) => {
    let cx = x;
    const ly = y + idx * stepH;
    for (const w of ln) {
      if (cx === x && !w.t.trim()) continue;
      font(fs, latin, w.hl ? 750 : weight);
      const sw = g.measureText(w.t).width;
      if (w.hl && w.t.trim()) {
        rounded(cx - 2, ly - fs * 0.84, sw + 4, fs * 1.12, 4, 'rgba(173,73,45,0.14)');
        rect(cx, ly + 3, sw, 2.5, hlCol);
      }
      type(w.t, cx, ly, fs, w.hl ? hlCol : baseCol, latin, w.hl ? 750 : weight);
      cx += sw;
    }
  });
  return y + (lines.length - 1) * stepH;
}

function drawPlateBox(name, x, y, w, h, p, t, caption = '') {
  const im = plates[name];
  rounded(x, y, w, h, 12, '#e6dfd0');
  if (im) {
    g.save();
    g.beginPath();
    g.roundRect(x, y, w, h, 12);
    g.clip();
    const zoom = 1.0 + 0.04 * smoothstep(p);
    const ir = im.width / im.height, br = w / h;
    let dw, dh;
    if (ir > br) { dh = h * zoom; dw = dh * ir; }
    else { dw = w * zoom; dh = dw / ir; }
    const dx = x + (w - dw) / 2;
    const dy = y + (h - dh) / 2;
    g.drawImage(im, dx, dy, dw, dh);
    if (caption) {
      const grad = g.createLinearGradient(0, y + h - 54, 0, y + h);
      grad.addColorStop(0, 'rgba(16,35,39,0)');
      grad.addColorStop(1, 'rgba(16,35,39,0.78)');
      g.fillStyle = grad;
      g.fillRect(x, y + h - 54, w, 54);
      fitWords(caption, x + 16, y + h - 16, w - 32, 16, '#fff7e8', sans, 600);
    }
    g.restore();
  }
  strokeRounded(x, y, w, h, 12, 'rgba(20,47,52,0.16)', 1.5);
}

/* ============================================================================
   CORE 4K ANIMATED TIMELINE ENGINE
   Draws mathematically exact, 24fps animated English tense timelines!
   ============================================================================ */
function drawArrowHead(x, y, angle, size, color) {
  g.save();
  g.translate(x, y);
  g.rotate(angle);
  g.fillStyle = color;
  g.beginPath();
  g.moveTo(0, 0);
  g.lineTo(-size, -size * 0.56);
  g.lineTo(-size * 0.78, 0);
  g.lineTo(-size, size * 0.56);
  g.closePath();
  g.fill();
  g.restore();
}

function drawFlowingWave(x0, x1, y, amp, freq, phase, color, lw, prog) {
  if (prog <= 0 || x1 <= x0) return;
  const endX = x0 + (x1 - x0) * clamp01(prog);
  const steps = Math.max(24, Math.ceil((endX - x0) / 3));
  // Soft ribbon backdrop
  g.save();
  g.strokeStyle = color;
  g.globalAlpha = 0.16;
  g.lineWidth = lw * 3.4;
  g.lineCap = 'round';
  g.beginPath();
  for (let i = 0; i <= steps; i++) {
    const px = x0 + (endX - x0) * (i / steps);
    const py = y + Math.sin((px - x0) * freq - phase) * amp;
    if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
  }
  g.stroke();
  g.restore();

  // Crisp primary wave
  g.save();
  g.strokeStyle = color;
  g.lineWidth = lw;
  g.lineCap = 'round';
  g.beginPath();
  for (let i = 0; i <= steps; i++) {
    const px = x0 + (endX - x0) * (i / steps);
    const py = y + Math.sin((px - x0) * freq - phase) * amp;
    if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
  }
  g.stroke();
  g.restore();
}

function drawTimeline(spec, bx, by, bw, bh, localT, globalT, compact = false) {
  const bg = spec.bg || '#fbf7ee';
  rounded(bx, by, bw, bh, compact ? 10 : 12, bg);
  strokeRounded(bx, by, bw, bh, compact ? 10 : 12, 'rgba(20,47,52,0.14)', 1.5);

  const padX = compact ? 34 : 58;
  const ax0 = bx + padX;
  const ax1 = bx + bw - padX;
  const aw = ax1 - ax0;
  const nowU = spec.nowU ?? 0.50;
  const nowX = ax0 + nowU * aw;
  const axisY = by + bh * (spec.axisRatio ?? (compact ? 0.62 : 0.62));
  const U = u => ax0 + u * aw;

  // Soft Past / Future atmospheric tint bands inside timeline box
  g.save();
  g.beginPath();
  g.roundRect(bx + 2, by + 2, bw - 4, bh - 4, compact ? 9 : 11);
  g.clip();
  rect(bx, by, nowX - bx, bh, 'rgba(30, 96, 122, 0.048)');
  rect(nowX, by, bx + bw - nowX, bh, 'rgba(199, 133, 28, 0.058)');
  g.restore();

  // Subtle zone labels in top corners
  if (!spec.hideZoneLabels) {
    const zfs = compact ? 12.5 : 14.5;
    const zy = by + (compact ? 20 : 25);
    type('◀ 过去 PAST', ax0, zy, zfs, 'rgba(30,96,122,0.68)', sans, 700);
    g.save();
    g.textAlign = 'right';
    type('将来 FUTURE ▶', ax1, zy, zfs, 'rgba(180,112,18,0.78)', sans, 700);
    g.restore();
  }

  // Optional title pill top-left inside timeline
  if (spec.title) {
    badgePill(spec.title, bx + 16, by + 10, spec.titleBg || '#e4ede6', spec.titleFg || ink, compact ? 12 : 14, compact ? 22 : 26, 18);
  }

  // Subtle reference ticks along axis
  for (const tu of [0.10, 0.25, 0.38, 0.62, 0.75, 0.90]) {
    line([[U(tu), axisY - 5], [U(tu), axisY + 5]], 'rgba(20,47,52,0.16)', 1.5);
  }

  // Main horizontal Time Axis Rail (animated draw-in during first 0.5s)
  const railProg = spec.staticRail ? 1 : easeOutCubic(localT / 0.55);
  const curEnd = ax0 + aw * railProg;
  line([[ax0, axisY], [curEnd, axisY]], ink, compact ? 2.6 : 3.2);
  if (railProg > 0.85) {
    drawArrowHead(curEnd + 4, axisY, 0, compact ? 11 : 14, ink);
  }

  // Vertical NOW Meridian & Glowing Diamond Anchor
  const nowProg = spec.staticRail ? 1 : smoothstep((localT - 0.15) / 0.35);
  if (nowProg > 0) {
    g.save();
    g.globalAlpha = nowProg;
    line([[nowX, by + (compact ? 24 : 34)], [nowX, by + bh - (compact ? 26 : 34)]], 'rgba(173,73,45,0.42)', 1.8, [5, 5]);
    // Diamond on axis
    const dr = compact ? 7 : 9;
    g.fillStyle = ember;
    g.beginPath();
    g.moveTo(nowX, axisY - dr);
    g.lineTo(nowX + dr, axisY);
    g.lineTo(nowX, axisY + dr);
    g.lineTo(nowX - dr, axisY);
    g.closePath();
    g.fill();
    g.fillStyle = '#fff8ee';
    g.beginPath();
    g.arc(nowX, axisY, dr * 0.34, 0, Math.PI * 2);
    g.fill();
    // NOW badge below axis
    badgePillCentered(compact ? '现在 NOW' : '现在 NOW', nowX, by + bh - (compact ? 27 : 33), ember, '#fff', compact ? 11.5 : 13.5, compact ? 21 : 25, 16);
    g.restore();
  }

  // Render all timeline primitives in order!
  for (const item of (spec.items || [])) {
    const startAt = item.at ?? 0.35;
    const dt = localT - startAt;
    if (dt < 0) continue;
    const col = item.color || teal;

    if (item.type === 'point') {
      const sp = easeOutBack(dt / 0.42);
      const px = U(item.u);
      const r = (compact ? 7.5 : 10) * Math.max(0.1, sp);
      // Soft halo
      g.save();
      g.fillStyle = col; g.globalAlpha = 0.20 * clamp01(dt / 0.35);
      g.beginPath(); g.arc(px, axisY, r * 2.0, 0, Math.PI * 2); g.fill();
      g.restore();
      // Solid dot
      g.fillStyle = col;
      g.beginPath(); g.arc(px, axisY, r, 0, Math.PI * 2); g.fill();
      g.fillStyle = '#fff';
      g.beginPath(); g.arc(px, axisY, r * 0.38, 0, Math.PI * 2); g.fill();

      const stemH = item.stemH ?? (compact ? 36 : 56);
      const a = smoothstep(dt / 0.30);
      g.save(); g.globalAlpha = a;
      if (item.verb) {
        const py = Math.max(by + 5, axisY - stemH - (compact ? 24 : 28));
        line([[px, axisY - r - 2], [px, py + (compact ? 24 : 28)]], col, 2.2);
        badgePillCentered(item.verb, px, py, col, '#fff', compact ? 13 : 16, compact ? 24 : 28, 20);
      }
      if (item.label) {
        const nearNow = compact && Math.abs(px - nowX) < 30;
        const ly = item.labelAbove ? (axisY - stemH - (compact ? 32 : 38)) : (axisY + (nearNow ? 20 : (compact ? 24 : 30)));
        fitWordsCentered(item.label, px, ly, compact ? 220 : 260, compact ? 12 : 15, col, sans, 700);
      }
      g.restore();
    }

    else if (item.type === 'habit_dots') {
      const us = item.us || [0.16, 0.29, 0.42, 0.58, 0.71, 0.84];
      const rBase = compact ? 6.5 : 8.5;
      // Subtle connecting cadence rail
      const lineP = easeOutCubic(dt / 0.65);
      const xStart = U(us[0]), xEnd = U(us[us.length - 1]);
      line([[xStart, axisY], [xStart + (xEnd - xStart) * lineP, axisY]], col, compact ? 3.5 : 4.5, [6, 6]);
      us.forEach((u, idx) => {
        const ld = dt - idx * 0.08;
        if (ld < 0) return;
        const sc = easeOutBack(ld / 0.32);
        const px = U(u);
        const pulse = 1 + 0.14 * Math.sin(globalT * 3.8 - idx * 0.8);
        g.save();
        g.fillStyle = col; g.globalAlpha = 0.20;
        g.beginPath(); g.arc(px, axisY, rBase * 1.9 * pulse * sc, 0, Math.PI * 2); g.fill();
        g.restore();
        g.fillStyle = col;
        g.beginPath(); g.arc(px, axisY, rBase * sc, 0, Math.PI * 2); g.fill();
        g.fillStyle = '#fff';
        g.beginPath(); g.arc(px, axisY, rBase * 0.38 * sc, 0, Math.PI * 2); g.fill();
      });
      const a = smoothstep((dt - 0.25) / 0.35);
      g.save(); g.globalAlpha = a;
      const midX = item.verbU !== undefined ? U(item.verbU) : (xStart + xEnd) / 2;
      if (item.verb) badgePillCentered(item.verb, midX, Math.max(by + 6, axisY - (compact ? 54 : 74)), col, '#fff', compact ? 13 : 16, compact ? 24 : 28, 22);
      if (item.label) fitWordsCentered(item.label, midX, axisY - (compact ? 17 : 26), aw * 0.86, compact ? 12.5 : 15.5, col, sans, 700);
      g.restore();
    }

    else if (item.type === 'eternal_bar') {
      const p = easeOutCubic(dt / 0.7);
      const x0 = U(item.u0 ?? 0.06), x1 = U(item.u1 ?? 0.94);
      const mid = (x0 + x1) / 2;
      const half = ((x1 - x0) / 2) * p;
      rounded(mid - half, axisY - (compact ? 6 : 8), half * 2, compact ? 12 : 16, 8, 'rgba(199,133,28,0.28)');
      line([[mid - half, axisY], [mid + half, axisY]], col, compact ? 4 : 5.5);
      if (p > 0.85) {
        drawArrowHead(mid - half - 2, axisY, Math.PI, compact ? 10 : 12, col);
        drawArrowHead(mid + half + 2, axisY, 0, compact ? 10 : 12, col);
      }
      g.save(); g.globalAlpha = smoothstep((dt - 0.2) / 0.35);
      const vx = item.verbU !== undefined ? U(item.verbU) : mid;
      if (item.verb) badgePillCentered(item.verb, vx, Math.max(by + 6, axisY - (compact ? 54 : 74)), col, '#fff', compact ? 13 : 16, compact ? 24 : 28, 22);
      if (item.label) fitWordsCentered(item.label, vx, axisY - (compact ? 17 : 26), aw * 0.86, compact ? 12.5 : 15.5, col, sans, 700);
      g.restore();
    }

    else if (item.type === 'state_plateau') {
      const p = easeOutCubic(dt / 0.55);
      const x0 = U(item.u0 ?? 0.30), x1 = U(item.u1 ?? 0.70);
      const pw = (x1 - x0) * p;
      const ph = compact ? 24 : 36;
      rounded(x0, axisY - ph / 2, pw, ph, 10, 'rgba(45,94,82,0.18)');
      strokeRounded(x0, axisY - ph / 2, pw, ph, 10, col, 2.2);
      g.save(); g.globalAlpha = smoothstep((dt - 0.2) / 0.3);
      const mid = item.verbU !== undefined ? U(item.verbU) : (x0 + x1) / 2;
      if (item.verb) badgePillCentered(item.verb, mid, Math.max(by + 6, axisY - (compact ? 54 : 78)), col, '#fff', compact ? 13 : 16, compact ? 24 : 28, 20);
      if (item.label) fitWordsCentered(item.label, mid, axisY - ph / 2 - 7, aw * 0.7, compact ? 12 : 15, col, sans, 700);
      g.restore();
    }

    else if (item.type === 'wave_shutter') {
      const x0 = U(item.u0), x1 = U(item.u1);
      const cx = U(item.centerU ?? ((item.u0 + item.u1) / 2));
      const waveP = easeOutCubic(dt / 0.55);
      drawFlowingWave(x0, x1, axisY, compact ? 8 : 11, compact ? 0.14 : 0.10, globalT * 5.2, col, compact ? 3.2 : 4.2, waveP);
      // Camera shutter frame dropping onto centerU
      const shutP = smoothstep((dt - 0.22) / 0.35);
      if (shutP > 0) {
        g.save(); g.globalAlpha = shutP;
        const veryCompact = bh <= 112;
        const sh = veryCompact ? 17 : (compact ? 25 : 38);
        const sw = veryCompact ? 18 : (compact ? 22 : 30);
        line([[cx, axisY - sh - 4], [cx, axisY + sh - 4]], gold, 2.2, [4, 3]);
        // Camera viewfinder brackets ⌜ ⌝ ⌞ ⌟
        const br = veryCompact ? 6 : (compact ? 7 : 9);
        line([[cx - sw, axisY - sh + br], [cx - sw, axisY - sh], [cx - sw + br, axisY - sh]], gold, 2.6);
        line([[cx + sw - br, axisY - sh], [cx + sw, axisY - sh], [cx + sw, axisY - sh + br]], gold, 2.6);
        line([[cx - sw, axisY + sh - br], [cx - sw, axisY + sh], [cx - sw + br, axisY + sh]], gold, 2.6);
        line([[cx + sw - br, axisY + sh], [cx + sw, axisY + sh], [cx + sw, axisY + sh - br]], gold, 2.6);
        if (item.verb) {
          const vy = Math.max(by + 5, axisY - sh - (veryCompact ? 26 : (compact ? 29 : 38)));
          badgePillCentered(item.verb, cx, vy, col, '#fff', veryCompact ? 12.5 : (compact ? 13 : 16), veryCompact ? 22 : (compact ? 24 : 28), 18);
        }
        if (item.label) fitWordsCentered(item.label, cx, Math.min(by + bh - 8, axisY + sh + (compact ? 14 : 18)), compact ? 240 : 320, compact ? 12.5 : 15, col, sans, 700);
        g.restore();
      }
    }

    else if (item.type === 'interrupt_bolt') {
      const x0 = U(item.u0), x1 = U(item.u1), hx = U(item.hitU);
      drawFlowingWave(x0, x1, axisY, compact ? 8 : 10, 0.11, globalT * 5.0, teal, compact ? 3.2 : 4, easeOutCubic(dt / 0.5));
      g.save(); g.globalAlpha = smoothstep(dt / 0.3);
      if (item.bgVerb) badgePillCentered(item.bgVerb, Math.max(ax0 + 48, x0 + (hx - x0) * 0.25), axisY - (compact ? 40 : 62), teal, '#fff', compact ? 11.5 : 14.5, compact ? 21 : 26, 14);
      g.restore();
      const hitDt = localT - (item.hitAt ?? (startAt + 0.9));
      if (hitDt >= 0) {
        const hp = easeOutBack(hitDt / 0.35);
        g.save(); g.globalAlpha = clamp01(hitDt / 0.2);
        const topY = Math.max(by + 28, axisY - (compact ? 40 : 64));
        line([[hx + 8, topY], [hx - 3, topY + (axisY - topY) * 0.48], [hx + 5, topY + (axisY - topY) * 0.52], [hx, axisY - 6]], ember, compact ? 2.8 : 3.8);
        g.fillStyle = ember;
        g.beginPath(); g.arc(hx, axisY, (compact ? 6.5 : 9) * Math.max(0.2, hp), 0, Math.PI * 2); g.fill();
        if (item.hitVerb) badgePillCentered(item.hitVerb, hx + (compact ? 24 : 26), Math.max(by + 5, topY - (compact ? 22 : 28)), ember, '#fff', compact ? 11.5 : 14.5, compact ? 21 : 26, 14);
        if (item.label) fitWordsCentered(item.label, (x0 + x1) / 2, axisY + (compact ? 22 : 32), aw * 0.7, compact ? 12.5 : 15, ember, sans, 700);
        g.restore();
      }
    }

    else if (item.type === 'perfect_bridge') {
      const x0 = U(item.u0), x1 = U(item.u1);
      const archH = item.archH ?? (compact ? 48 : 74);
      const p = easeOutCubic(dt / 0.65);
      // Start anchor dot
      g.fillStyle = col;
      g.beginPath(); g.arc(x0, axisY, compact ? 5.5 : 7, 0, Math.PI * 2); g.fill();
      // Shaded area under bridge
      const steps = 40;
      const nDraw = Math.max(2, Math.floor(steps * p));
      g.save();
      g.strokeStyle = col;
      g.lineWidth = compact ? 3.2 : 4.2;
      g.lineCap = 'round';
      g.beginPath();
      let lastX = x0, lastY = axisY, prevX = x0, prevY = axisY;
      for (let i = 0; i <= nDraw; i++) {
        const s = i / steps;
        const px = x0 + (x1 - x0) * s;
        const py = axisY - Math.sin(Math.PI * s) * archH;
        if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
        prevX = lastX; prevY = lastY; lastX = px; lastY = py;
      }
      g.stroke();
      // Arrow head at tip of arch
      if (nDraw >= 3) {
        drawArrowHead(lastX, lastY, Math.atan2(lastY - prevY, lastX - prevX), compact ? 10 : 13, col);
      }
      g.restore();

      // Concentric Impact Ripples right at landing anchor x1!
      if (p > 0.72) {
        const ripT = (globalT * 1.4) % 1;
        for (const off of [0, 0.5]) {
          const rp = (ripT + off) % 1;
          g.save();
          g.strokeStyle = col;
          g.globalAlpha = (1 - rp) * 0.65;
          g.lineWidth = 2.2;
          g.beginPath();
          g.arc(x1, axisY, (compact ? 6 : 8) + rp * (compact ? 18 : 26), 0, Math.PI * 2);
          g.stroke();
          g.restore();
        }
        g.fillStyle = col;
        g.beginPath(); g.arc(x1, axisY, compact ? 6.5 : 8.5, 0, Math.PI * 2); g.fill();
      }
      const a = smoothstep((dt - 0.15) / 0.35);
      g.save(); g.globalAlpha = a;
      const midX = (x0 + x1) / 2;
      const verbX = item.verbU !== undefined ? U(item.verbU) : midX;
      if (item.verb) badgePillCentered(item.verb, verbX, Math.max(by + 5, axisY - archH - (compact ? 25 : 34)), col, '#fff', compact ? 12.5 : 16, compact ? 23 : 28, 18);
      if (item.label) fitWordsCentered(item.label, midX, axisY - archH * 0.42, Math.max(180, x1 - x0 + 60), compact ? 12 : 14.5, col, sans, 700);
      if (item.rippleLabel) {
        const nearNow = Math.abs(x1 - nowX) < 36;
        if (compact && nearNow) {
          fitWordsCentered(item.rippleLabel, midX, axisY - archH * 0.34, Math.max(130, x1 - x0 - 12), 11.5, col, sans, 750);
        } else {
          fitWordsCentered(item.rippleLabel, x1, axisY + (compact ? 20 : 30), 210, compact ? 11.5 : 14, col, sans, 700);
        }
      }
      g.restore();
    }

    else if (item.type === 'perfect_cont_wave') {
      const x0 = U(item.u0), x1 = U(item.u1), xShoot = U(item.shootTo ?? Math.min(0.92, item.u1 + 0.16));
      const p = easeOutCubic(dt / 0.65);
      g.fillStyle = col;
      g.beginPath(); g.arc(x0, axisY, compact ? 5.5 : 7, 0, Math.PI * 2); g.fill();
      drawFlowingWave(x0, x1, axisY, compact ? 8 : 11, compact ? 0.14 : 0.10, globalT * 5.6, col, compact ? 3.2 : 4.2, p);
      // Glowing node at u1
      if (p > 0.78) {
        g.fillStyle = col;
        g.beginPath(); g.arc(x1, axisY, compact ? 6.5 : 8.5, 0, Math.PI * 2); g.fill();
        // Dashed pulsing continuation arrow shooting PAST u1!
        const shootP = easeOutCubic((dt - 0.42) / 0.45);
        const sxEnd = x1 + (xShoot - x1) * shootP;
        line([[x1 + 6, axisY], [sxEnd, axisY]], col, compact ? 3 : 4, [7, 5]);
        if (shootP > 0.5) drawArrowHead(sxEnd + 4, axisY, 0, compact ? 10 : 13, col);
      }
      g.save(); g.globalAlpha = smoothstep((dt - 0.15) / 0.35);
      const midX = (x0 + x1) / 2;
      const verbX = item.verbU !== undefined ? U(item.verbU) : midX;
      const verbY = item.verbBelow ? (axisY + (compact ? 14 : 20)) : Math.max(by + 5, axisY - (compact ? 46 : 66));
      if (item.verb) badgePillCentered(item.verb, verbX, verbY, col, '#fff', compact ? 12.5 : 16, compact ? 23 : 28, 18);
      if (item.label) fitWordsCentered(item.label, (x0 + xShoot) / 2, axisY + (compact ? 22 : 32), aw * 0.72, compact ? 12 : 14.5, col, sans, 700);
      g.restore();
    }

    else if (item.type === 'past_of_past') {
      const xA = U(item.uA), xB = U(item.uB);
      const bDt = localT - (item.bAt ?? startAt);
      // Event B (Simple Past)
      if (bDt >= 0) {
        const bp = easeOutBack(bDt / 0.38);
        g.fillStyle = teal;
        g.beginPath(); g.arc(xB, axisY, (compact ? 7.5 : 9.5) * Math.max(0.1, bp), 0, Math.PI * 2); g.fill();
        g.save(); g.globalAlpha = smoothstep(bDt / 0.25);
        line([[xB, axisY - 10], [xB, axisY - (compact ? 32 : 46)]], teal, 2);
        if (item.verbB) badgePillCentered(item.verbB, xB, axisY - (compact ? 56 : 74), teal, '#fff', compact ? 12 : 14.5, compact ? 22 : 26, 16);
        if (item.labelB) fitWordsCentered(item.labelB, xB, axisY + (compact ? 24 : 30), 200, compact ? 11.5 : 14, teal, sans, 700);
        g.restore();
      }
      // Event A (Past Perfect - earlier!) + Bridge to B
      const aDt = localT - (item.aAt ?? (startAt + 0.65));
      if (aDt >= 0) {
        const ap = easeOutCubic(aDt / 0.55);
        g.fillStyle = ember;
        g.beginPath(); g.arc(xA, axisY, compact ? 7.5 : 9.5, 0, Math.PI * 2); g.fill();
        const archH = compact ? 34 : 56;
        const steps = 32, nDraw = Math.max(2, Math.floor(steps * ap));
        g.save(); g.strokeStyle = ember; g.lineWidth = compact ? 3 : 4; g.beginPath();
        let lx = xA, ly = axisY, px = xA, py = axisY;
        for (let i = 0; i <= nDraw; i++) {
          const s = i / steps;
          const cx = xA + (xB - xA) * s;
          const cy = axisY - Math.sin(Math.PI * s) * archH;
          if (i === 0) g.moveTo(cx, cy); else g.lineTo(cx, cy);
          px = lx; py = ly; lx = cx; ly = cy;
        }
        g.stroke();
        if (nDraw >= 3) drawArrowHead(lx, ly, Math.atan2(ly - py, lx - px), compact ? 9 : 12, ember);
        g.globalAlpha = smoothstep(aDt / 0.3);
        const vyA = Math.max(by + 6, axisY - (compact ? 56 : 80));
        if (item.verbA) badgePillCentered(item.verbA, xA, vyA, ember, '#fff', compact ? 11.5 : 15, compact ? 22 : 26, 14);
        if (item.labelA) fitWordsCentered(item.labelA, xA, axisY + (compact ? 22 : 30), 210, compact ? 11.5 : 14, ember, sans, 700);
        // Place "过去的过去" cleanly below the bridge where there is open white space!
        const tagY = (item.labelA || item.labelB) ? (axisY - archH * 0.34) : (axisY + (compact ? 21 : 28));
        fitWordsCentered('过去的过去', (xA + xB) / 2, tagY, Math.max(96, xB - xA + 16), compact ? 11.5 : 14, ember, sans, 750);
        g.restore();
      }
    }

    else if (item.type === 'past_future_anchor') {
      // Iconic sliding camera anchor from NOW -> past anchorU, then projecting a golden future cone rightward!
      const slideP = easeOutCubic(dt / 0.70);
      const anchorX = U(nowU + (item.anchorU - nowU) * slideP);
      const coneEnd = U(item.coneEndU ?? 0.68);
      const targetX = U(item.targetU ?? 0.42);
      // Golden horizon cone projected rightward from anchorX
      if (slideP > 0.55) {
        const coneA = smoothstep((dt - 0.38) / 0.40);
        g.save();
        g.globalAlpha = coneA;
        const grad = g.createLinearGradient(anchorX, 0, coneEnd, 0);
        grad.addColorStop(0, 'rgba(199,133,28,0.24)');
        grad.addColorStop(1, 'rgba(199,133,28,0.02)');
        g.fillStyle = grad;
        g.beginPath();
        g.moveTo(anchorX, axisY - (compact ? 26 : 38));
        g.lineTo(coneEnd, axisY - (compact ? 42 : 66));
        g.lineTo(coneEnd, axisY + (compact ? 18 : 26));
        g.lineTo(anchorX, axisY + (compact ? 14 : 20));
        g.closePath();
        g.fill();
        g.restore();
      }
      // Vertical golden anchor bar at anchorX
      line([[anchorX, by + (compact ? 24 : 34)], [anchorX, by + bh - (compact ? 28 : 36)]], gold, 2.5, [5, 4]);
      g.fillStyle = gold;
      g.beginPath(); g.arc(anchorX, axisY, compact ? 7.5 : 9.5, 0, Math.PI * 2); g.fill();
      g.fillStyle = '#fff';
      g.beginPath(); g.arc(anchorX, axisY, compact ? 3 : 3.8, 0, Math.PI * 2); g.fill();
      badgePillCentered(item.anchorLabel || '立足点：过去某刻', anchorX, by + (compact ? 8 : 12), gold, '#fff', compact ? 11.5 : 13.5, compact ? 22 : 26, 16);

      // Action inside the Past-Future horizon
      const actDt = dt - 0.55;
      if (actDt > 0) {
        const mode = item.mode || 'point';
        const ac = item.actionColor || '#8d3b22';
        if (mode === 'point') {
          const ap = easeOutCubic(actDt / 0.45);
          line([[anchorX + 8, axisY], [anchorX + 8 + (targetX - anchorX - 14) * ap, axisY]], ac, 3.2, [6, 4]);
          if (ap > 0.7) {
            drawArrowHead(targetX - 4, axisY, 0, compact ? 9 : 11, ac);
            g.fillStyle = ac;
            g.beginPath(); g.arc(targetX, axisY, compact ? 7 : 9, 0, Math.PI * 2); g.fill();
            if (item.verb) badgePillCentered(item.verb, targetX, axisY - (compact ? 42 : 58), ac, '#fff', compact ? 12.5 : 15, compact ? 22 : 26, 18);
          }
        } else if (mode === 'wave') {
          drawFlowingWave(targetX - 38, targetX + 38, axisY, compact ? 7 : 9, 0.14, globalT * 5.2, ac, 3.2, easeOutCubic(actDt / 0.5));
          if (item.verb) badgePillCentered(item.verb, targetX, axisY - (compact ? 42 : 58), ac, '#fff', compact ? 12.5 : 15, compact ? 22 : 26, 18);
        } else if (mode === 'bridge') {
          const ap = easeOutCubic(actDt / 0.55);
          const x0 = anchorX + 12, x1 = targetX;
          const ah = compact ? 34 : 52;
          g.save(); g.strokeStyle = ac; g.lineWidth = 3.2; g.beginPath();
          for (let i = 0; i <= Math.floor(28 * ap); i++) {
            const s = i / 28;
            const px = x0 + (x1 - x0) * s, py = axisY - Math.sin(Math.PI * s) * ah;
            if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
          }
          g.stroke(); g.restore();
          if (ap > 0.8) { g.fillStyle = ac; g.beginPath(); g.arc(x1, axisY, 6.5, 0, Math.PI * 2); g.fill(); }
          if (item.verb) badgePillCentered(item.verb, (x0 + x1) / 2, axisY - ah - (compact ? 24 : 30), ac, '#fff', compact ? 12.5 : 15, compact ? 22 : 26, 18);
        } else if (mode === 'cont_wave') {
          const x0 = anchorX + 12, x1 = targetX;
          drawFlowingWave(x0, x1, axisY, compact ? 7 : 9, 0.14, globalT * 5.4, ac, 3.2, easeOutCubic(actDt / 0.5));
          line([[x1 + 5, axisY], [x1 + 48, axisY]], ac, 3, [6, 4]);
          drawArrowHead(x1 + 52, axisY, 0, 9, ac);
          if (item.verb) badgePillCentered(item.verb, (x0 + x1) / 2, axisY - (compact ? 42 : 58), ac, '#fff', compact ? 12.5 : 15, compact ? 22 : 26, 18);
        }
        if (item.targetLabel) {
          fitWordsCentered(item.targetLabel, Math.max(targetX, (anchorX + coneEnd) / 2), axisY + (compact ? 22 : 30), 280, compact ? 12 : 14.5, ac, sans, 700);
        }
      }
    }

    else if (item.type === 'trigger_pair') {
      const xA = U(item.uA ?? 0.62), xB = U(item.uB ?? 0.84);
      const p = easeOutCubic(dt / 0.55);
      const vy = Math.max(by + 6, axisY - (compact ? 50 : 66));
      g.fillStyle = forest; g.beginPath(); g.arc(xA, axisY, compact ? 7 : 9, 0, Math.PI * 2); g.fill();
      if (item.verbA) badgePillCentered(item.verbA, xA, vy, forest, '#fff', compact ? 12 : 14.5, compact ? 22 : 26, 16);
      line([[xA + 10, axisY - 12], [xA + 10 + (xB - xA - 20) * p, axisY - 12]], ember, 3);
      if (p > 0.75) {
        drawArrowHead(xB - 6, axisY - 12, 0, 10, ember);
        g.fillStyle = ember; g.beginPath(); g.arc(xB, axisY, compact ? 7 : 9, 0, Math.PI * 2); g.fill();
        if (item.verbB) badgePillCentered(item.verbB, xB, vy, ember, '#fff', compact ? 12 : 14.5, compact ? 22 : 26, 16);
      }
      if (item.label) fitWordsCentered(item.label, (xA + xB) / 2, axisY + (compact ? 23 : 30), Math.max(260, xB - xA + 120), compact ? 12 : 14.5, ember, sans, 700);
    }

    else if (item.type === 'timetable_ticks') {
      const us = item.us || [0.64, 0.76, 0.88];
      const labels = item.ticks || ['08:30', '14:00', '19:30'];
      const veryCompact = bh <= 112;
      const boxH = veryCompact ? 18 : 22;
      const boxTop = axisY - (veryCompact ? 23 : 29);
      us.forEach((u, i) => {
        const ld = dt - i * 0.14;
        if (ld < 0) return;
        const px = U(u);
        g.save(); g.globalAlpha = smoothstep(ld / 0.25);
        rounded(px - 30, boxTop, 60, boxH, 5, '#e8efe9');
        strokeRounded(px - 30, boxTop, 60, boxH, 5, forest, 1.5);
        fitWordsCentered(labels[i] || '', px, boxTop + Math.round(boxH * 0.72), 54, veryCompact ? 11.5 : 12.5, forest, sans, 750);
        g.fillStyle = forest; g.beginPath(); g.arc(px, axisY, veryCompact ? 5 : 6, 0, Math.PI * 2); g.fill();
        g.restore();
      });
      const midU = (us[0] + us[us.length - 1]) / 2;
      const vx = item.verbU !== undefined ? U(item.verbU) : U(midU);
      if (item.verb) {
        g.save(); g.globalAlpha = smoothstep((dt - 0.18) / 0.3);
        const vy = veryCompact ? (by + 4) : Math.max(by + 6, axisY - (compact ? 58 : 76));
        badgePillCentered(item.verb, vx, vy, forest, '#fff', veryCompact ? 11.5 : (compact ? 12.5 : 15.5), veryCompact ? 20 : (compact ? 23 : 27), 16);
        g.restore();
      }
      if (item.label) fitWordsCentered(item.label, vx, axisY + (compact ? 23 : 30), 340, compact ? 12 : 14.5, forest, sans, 700);
    }
  }
}

/* Miniature geometric glyph inside each 4x4 matrix cell */
function drawMiniTimelineGlyph(x, y, w, h, rowIdx, colIdx, active, globalT) {
  const cy = y + h * 0.58;
  const x0 = x + 6, x1 = x + w - 6, aw = x1 - x0;
  const nowX = x0 + aw * 0.50;
  line([[x0, cy], [x1, cy]], active ? 'rgba(20,47,52,0.55)' : 'rgba(20,47,52,0.25)', 1.4);
  line([[nowX, y + 3], [nowX, y + h - 3]], active ? 'rgba(173,73,45,0.55)' : 'rgba(173,73,45,0.22)', 1.2, [2, 2]);
  const c = active ? (colIdx === 0 ? forest : colIdx === 1 ? teal : colIdx === 2 ? ember : '#b8451e') : '#6e807d';

  // Anchor x by time row: 0=Present(0.50), 1=Past(0.26), 2=Future(0.76), 3=PastFuture(anchor 0.22 -> target 0.42)
  const anchorU = [0.50, 0.27, 0.76, 0.42][rowIdx];
  const ax = x0 + aw * anchorU;
  if (rowIdx === 3) {
    const pfX = x0 + aw * 0.20;
    line([[pfX, y + 4], [pfX, y + h - 4]], active ? gold : 'rgba(199,133,28,0.4)', 1.6);
    g.fillStyle = active ? gold : 'rgba(199,133,28,0.45)';
    g.beginPath(); g.arc(pfX, cy, 2.8, 0, Math.PI * 2); g.fill();
  }

  if (colIdx === 0) { // Simple
    if (rowIdx === 0) {
      for (const du of [-0.26, -0.13, 0, 0.13, 0.26]) {
        g.fillStyle = c; g.beginPath(); g.arc(nowX + aw * du, cy, 2.7, 0, Math.PI * 2); g.fill();
      }
    } else {
      g.fillStyle = c; g.beginPath(); g.arc(ax, cy, 4.2, 0, Math.PI * 2); g.fill();
    }
  } else if (colIdx === 1) { // Continuous
    drawFlowingWave(ax - 16, ax + 16, cy, 3.8, 0.42, active ? globalT * 5.0 : 0, c, 2.0, 1);
    line([[ax, cy - 8], [ax, cy + 8]], active ? gold : 'rgba(199,133,28,0.4)', 1.5);
  } else if (colIdx === 2) { // Perfect
    const sx = rowIdx === 3 ? (x0 + aw * 0.22) : Math.max(x0 + 4, ax - aw * 0.24);
    g.save(); g.strokeStyle = c; g.lineWidth = 2.0; g.beginPath();
    for (let i = 0; i <= 16; i++) {
      const s = i / 16, px = sx + (ax - sx) * s, py = cy - Math.sin(Math.PI * s) * 11;
      if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
    }
    g.stroke(); g.restore();
    g.fillStyle = c; g.beginPath(); g.arc(ax, cy, 3.4, 0, Math.PI * 2); g.fill();
  } else { // Perfect Continuous
    const sx = rowIdx === 3 ? (x0 + aw * 0.22) : Math.max(x0 + 4, ax - aw * 0.24);
    drawFlowingWave(sx, ax, cy, 3.5, 0.45, active ? globalT * 5.2 : 0, c, 2.0, 1);
    line([[ax + 2, cy], [Math.min(x1 - 2, ax + 14), cy]], c, 1.8, [3, 2]);
    drawArrowHead(Math.min(x1, ax + 16), cy, 0, 5.5, c);
  }
}

/* ============================================================================
   CHROME: PAPER BACKGROUND + TOP BAR + BOTTOM SUBTITLE DOCK
   ============================================================================ */
function deepTop() {
  rect(0, 0, 1280, 720, paper);
  g.fillStyle = grain;
  g.fillRect(0, 0, 1280, 720);
}

function header(c) {
  const meta = window.courseMeta || {};
  rect(58, 24, 5, 22, ember);
  type('英语语法  /  十六大时态', 74, 41, 17, ink, sans, 700);
  type(meta.episodeTitle || '第00集 · 4×4 动态时间轴总览', 292, 41, 17, slate, sans, 550);
  g.save();
  g.textAlign = 'right';
  type(c.chapter || '', 1222, 41, 17, forest, sans, 700);
  g.restore();
  rect(58, 58, 1164, 1.2, '#b9c3bc');
}

function subtitleFooter(c, local, frame, total) {
  rect(0, 587, 1280, 133, ink);
  const sub = (c.captions || []).filter(v => v.at <= local).at(-1) || (c.captions || [])[0];
  if (sub?.meaning) {
    g.save();
    g.textAlign = 'center';
    fitWords(sub.text, 640, 629, 1160, 30, '#fff8e5', latin, 600);
    fitWords(sub.meaning, 640, 670, 1160, 24, '#e2eada', sans, 550);
    g.restore();
  } else {
    const txt = sub?.text || '';
    font(25, sans, 500);
    let rows = wrap(txt, 1145, false);
    const size = rows.length > 2 ? 22 : 25;
    if (size !== 25) { font(size, sans, 500); rows = wrap(txt, 1145, false); }
    g.save();
    g.textAlign = 'center';
    rows.forEach((s, n) => type(s, 640, rows.length === 1 ? 654 : 636 + n * 36, size, '#fff7e9', sans, 500));
    g.restore();
  }
  rect(58, 693, 1164, 2, '#5b7674');
  rect(58, 692, 1164 * clamp01((frame + 1) / Math.max(1, total)), 3.2, '#e3b06d');
}

/* ============================================================================
   8 SCENE RENDERERS
   ============================================================================ */
function sceneCoverTitle(c, localT, globalT, p) {
  pill(c.badge || '全18集 · 底层总览先导篇', 58, 84, '#e8dfd0', ember, 15, 29, 26);
  const titleEnd = textBlock(c.heading, 58, 166, 560, 40, 56, ink, serif, 850);
  rect(58, titleEnd + 22, 54, 4.5, ember);
  textBlock(c.subtitle || '', 58, titleEnd + 60, 555, 22, 34, slate, sans, 550);

  // 3 punchy preview tags below subtitle
  let ty = Math.min(410, titleEnd + 150);
  (c.bullets || []).forEach((b, i) => {
    const a = smoothstep((localT - 0.6 - i * 0.55) / 0.35);
    if (a <= 0) return;
    g.save(); g.globalAlpha = a;
    rounded(58, ty + i * 44, 540, 35, 7, i === 0 ? '#e4ede6' : (i === 1 ? '#f2ead8' : '#f5e4dc'));
    badgePill(b.tag, 68, ty + i * 44 + 5, i === 0 ? forest : (i === 1 ? gold : ember), '#fff', 13, 24, 16);
    fitWords(b.text, 168, ty + i * 44 + 24, 420, 16.5, ink, sans, 600);
    g.restore();
  });

  // Right side: bespoke warm watercolor art + live teaser timeline below
  if (c.scene) drawPlateBox(c.scene, 636, 84, 586, 336, p, globalT, c.plateCaption || '');
  if (c.miniTimeline) {
    drawTimeline(c.miniTimeline, 636, 434, 586, 136, localT, globalT, true);
  }
}

function sceneTimelineDeep(c, localT, globalT, p) {
  pill(c.badge || '动态时间轴', 58, 76, '#e4ede6', forest, 14.5, 27, 22);
  fitWords(c.heading, 58, 138, 1164, 30, ink, serif, 850);
  // Hero full-width animated timeline
  const tlH = c.insightCards ? 286 : 330;
  drawTimeline(c.timeline, 58, 154, 1164, tlH, localT, globalT, false);

  // Bottom insight cards (2 or 3 crisp takeaways revealed in sync!)
  const cards = c.insightCards || [];
  if (cards.length) {
    const cy = 154 + tlH + 14;
    const ch = 574 - cy;
    const gap = 14;
    const cw = (1164 - gap * (cards.length - 1)) / cards.length;
    cards.forEach((card, i) => {
      const ct = (c.cardTimes && c.cardTimes[i] !== undefined) ? c.cardTimes[i] : (card.at ?? (0.8 + i * 1.4));
      const a = smoothstep((localT - ct) / 0.35);
      if (a <= 0) return;
      g.save(); g.globalAlpha = a;
      const cx = 58 + i * (cw + gap);
      rounded(cx, cy, cw, ch, 10, card.bg || '#efe9da');
      rect(cx, cy + 8, 5, ch - 16, card.color || forest);
      badgePill(card.tag, cx + 16, cy + 12, card.color || forest, '#fff', 13, 23, 16, cw - 30);
      textBlock(card.text, cx + 16, cy + 56, cw - 28, 17, 25, ink, sans, 600);
      g.restore();
    });
  }
}

function sceneCompareTracks(c, localT, globalT, p) {
  pill(c.badge || '多轨时间轴同屏对比', 58, 74, '#f5e4dc', ember, 14, 26, 20);
  fitWords(c.heading, 58, 130, 1164, 28, ink, serif, 850);

  const tracks = c.tracks || [];
  const topY = 144;
  const availH = 574 - topY;
  const gap = tracks.length >= 4 ? 10 : 14;
  const th = (availH - gap * (tracks.length - 1)) / Math.max(1, tracks.length);
  const leftW = 304;
  const tlX = 58 + leftW + 14;
  const tlW = 1164 - leftW - 14;

  // Shared vertical NOW meridian across ALL tracks!
  const sharedNowU = c.nowU ?? 0.50;
  const sharedNowX = tlX + 34 + sharedNowU * (tlW - 68);

  tracks.forEach((tr, i) => {
    const startAt = (c.trackTimes && c.trackTimes[i] !== undefined) ? c.trackTimes[i] : (tr.at ?? (0.3 + i * 1.6));
    const a = smoothstep((localT - startAt) / 0.35);
    if (a <= 0) return;
    const ty = topY + i * (th + gap);
    g.save(); g.globalAlpha = a;

    // Left info card
    rounded(58, ty, leftW, th, 10, tr.bg || '#f2ebdc');
    rect(58, ty + 8, 5.5, th - 16, tr.color || forest);
    badgePill(tr.badge || tr.name, 72, ty + 10, tr.color || forest, '#fff', 13.5, 24, 16, leftW - 24);
    if (tr.formula) {
      fitWords(tr.formula, 74, ty + 54, leftW - 26, 17, ink, latin, 750);
    }
    if (tr.desc) {
      textBlock(tr.desc, 74, ty + (tracks.length >= 4 ? 76 : 84), leftW - 26, tracks.length >= 4 ? 14 : 16, tracks.length >= 4 ? 19 : 23, slate, sans, 600);
    }
    if (tr.en && tracks.length <= 3) {
      drawHighlightedEn(tr.en, 74, ty + th - 16, leftW - 26, 14.5, ink, ember, 600);
    }

    // Right synchronized compact timeline
    const tlSpec = Object.assign({ nowU: sharedNowU, hideZoneLabels: i > 0, staticRail: true }, tr.timeline);
    // Offset primitive times relative to track reveal
    tlSpec.items = (tr.timeline.items || []).map(it => Object.assign({}, it, { at: (it.at ?? 0.25) }));
    drawTimeline(tlSpec, tlX, ty, tlW, th, Math.max(0, localT - startAt), globalT, true);
    g.restore();
  });

  // Draw crisp vertical alignment hairline linking all tracks' NOW!
  if (localT > 0.3) {
    line([[sharedNowX, topY - 4], [sharedNowX, 576]], 'rgba(173,73,45,0.28)', 1.5, [4, 4]);
  }
}

function sceneFormulaBoard(c, localT, globalT, p) {
  pill(c.badge || '万能拼装公式', 58, 76, '#f2ead8', gold, 14.5, 27, 22);
  fitWords(c.heading, 58, 136, 1164, 29, ink, serif, 850);

  // Top visual LEGO equation card
  rounded(58, 150, 1164, 108, 12, '#faf5e8');
  strokeRounded(58, 150, 1164, 108, 12, '#d8ccb2', 1.6);
  rect(58, 158, 6, 92, ember);
  type(c.eqTitle || '一句话口诀：时间只决定第一个助动词，状态决定后面的动词骨架！', 80, 180, 18, ember, sans, 750);

  // Capsules row
  let cx = 80;
  const eqParts = c.equation || [];
  eqParts.forEach((pt, idx) => {
    const a = smoothstep((localT - 0.3 - idx * 0.25) / 0.3);
    g.save(); g.globalAlpha = a;
    if (pt.op) {
      type(pt.op, cx + 6, 229, 24, ember, sans, 800);
      cx += 38;
    } else {
      const w = badgePill(pt.text, cx, 198, pt.bg || ink, pt.fg || '#fff', 19, 42, 32);
      cx += w + 10;
    }
    g.restore();
  });

  // Two side-by-side structured tables: Left = 4 Time Blocks, Right = 4 Aspect Blocks
  const cols = c.columns || [];
  const topY = 274;
  const colW = 570;
  const colH = 298;
  cols.forEach((col, ci) => {
    const bx = 58 + ci * (colW + 24);
    const ct = (c.colTimes && c.colTimes[ci] !== undefined) ? c.colTimes[ci] : (0.8 + ci * 2.0);
    const a = smoothstep((localT - ct) / 0.35);
    if (a <= 0) return;
    g.save(); g.globalAlpha = a;
    rounded(bx, topY, colW, colH, 12, col.bg || '#ecf2ec');
    strokeRounded(bx, topY, colW, colH, 12, 'rgba(20,47,52,0.14)', 1.4);
    badgePill(col.title, bx + 18, topY + 14, col.color || forest, '#fff', 15, 28, 22);
    const rows = col.rows || [];
    const rh = (colH - 64) / Math.max(1, rows.length);
    rows.forEach((r, ri) => {
      const ry = topY + 54 + ri * rh;
      rounded(bx + 16, ry, colW - 32, rh - 8, 8, '#fffdf8');
      badgePill(r.name, bx + 26, ry + (rh - 8 - 25) / 2, r.color || col.color || forest, '#fff', 13.5, 25, 16);
      fitWords(r.form, bx + 146, ry + (rh - 8) * 0.65, 175, 17, ember, latin, 750);
      fitWords(r.note, bx + 328, ry + (rh - 8) * 0.65, colW - 354, 14.5, slate, sans, 600);
    });
    g.restore();
  });
}

function sceneMatrix4x4(c, localT, globalT, p) {
  pill(c.badge || '4×4 十六大时态总图', 58, 72, '#e4ede6', forest, 14, 25, 20);
  fitWords(c.heading, 58, 126, 1164, 27, ink, serif, 850);

  const matrix = window.courseMeta?.matrix4x4 || c.matrix;
  const gx = 58, gy = 138, gw = 1164, gh = 286;
  const rowHdrW = 124;
  const colHdrH = 34;
  const cw = (gw - rowHdrW) / 4;
  const rh = (gh - colHdrH) / 4;

  const colNames = ['一般态 ●', '进行态 〰', '完成态 ⌒', '完成进行态 〰⇢'];
  const colCols = [forest, teal, ember, '#b8451e'];
  const rowNames = ['现在系', '过去系', '将来系', '过去将来系'];
  const rowCols = [forest, teal, gold, '#8d3b22'];

  // Determine currently focused cell index (0..3 inside focusRow) based on cellTimes
  const focusRow = c.focusRow; // 0..3 or null (all active)
  let activeCol = -1;
  if (c.cellTimes && c.cellTimes.length) {
    for (let i = 0; i < c.cellTimes.length; i++) {
      if (localT >= c.cellTimes[i]) activeCol = i;
    }
  } else if (c.examples && c.examples.length) {
    const frac = clamp01(localT / Math.max(4, c.frames / 24));
    activeCol = Math.min(c.examples.length - 1, Math.floor(frac * c.examples.length));
  }

  // Matrix container
  rounded(gx, gy, gw, gh, 10, '#faf6ec');
  strokeRounded(gx, gy, gw, gh, 10, '#cfc7b5', 1.5);

  // Corner header
  rounded(gx + 2, gy + 2, rowHdrW - 4, colHdrH - 4, 7, ink);
  fitWordsCentered('时间 \\ 状态', gx + rowHdrW / 2, gy + 23, rowHdrW - 10, 13.5, '#fff8ea', sans, 700);

  // Column headers
  colNames.forEach((cn, ci) => {
    const cx = gx + rowHdrW + ci * cw;
    const isHlCol = (activeCol === ci);
    rounded(cx + 3, gy + 3, cw - 6, colHdrH - 6, 6, isHlCol ? colCols[ci] : '#ece5d4');
    fitWordsCentered(cn, cx + cw / 2, gy + 23, cw - 12, 14, isHlCol ? '#fff' : ink, sans, 750);
  });

  // Rows & 16 Cells
  for (let ri = 0; ri < 4; ri++) {
    const ry = gy + colHdrH + ri * rh;
    const isRowActive = (focusRow === null || focusRow === undefined || focusRow === ri);
    rounded(gx + 3, ry + 3, rowHdrW - 6, rh - 6, 6, isRowActive ? rowCols[ri] : '#e6e0d2');
    fitWordsCentered(rowNames[ri], gx + rowHdrW / 2, ry + rh * 0.60, rowHdrW - 12, 14.5, isRowActive ? '#fff' : '#73827f', sans, 750);

    for (let ci = 0; ci < 4; ci++) {
      const cx = gx + rowHdrW + ci * cw;
      const cell = matrix[ri][ci];
      const isSpotlight = (focusRow === ri && activeCol === ci);
      const cellBg = isSpotlight ? '#fff7e0' : (isRowActive ? '#fffdf8' : '#f1ece0');
      rounded(cx + 3, ry + 3, cw - 6, rh - 6, 7, cellBg);
      if (isSpotlight) {
        strokeRounded(cx + 3, ry + 3, cw - 6, rh - 6, 7, ember, 2.8);
      } else {
        strokeRounded(cx + 3, ry + 3, cw - 6, rh - 6, 7, isRowActive ? 'rgba(20,47,52,0.16)' : 'rgba(20,47,52,0.07)', 1.1);
      }
      g.save();
      g.globalAlpha = isRowActive ? 1.0 : 0.42;
      fitWords(cell.zh, cx + 10, ry + 22, 134, 13.5, isSpotlight ? ember : ink, sans, 750);
      fitWords(cell.form, cx + 10, ry + 42, 148, 12.5, isSpotlight ? ink : slate, latin, 700);
      // Mini timeline glyph on right side of cell!
      drawMiniTimelineGlyph(cx + cw - 92, ry + 9, 82, rh - 18, ri, ci, isRowActive, globalT);
      g.restore();
    }
  }

  // Bottom Active Spotlight Card (y = 434..576): Left = Live Animated Timeline, Right = Bilingual Example!
  const exList = c.examples || [];
  const exIdx = Math.max(0, Math.min(exList.length - 1, activeCol >= 0 ? activeCol : 0));
  const curEx = exList[exIdx];
  if (curEx) {
    const spotY = 434, spotH = 142;
    const exStart = (c.cellTimes && c.cellTimes[exIdx] !== undefined) ? c.cellTimes[exIdx] : 0;
    const exLocalT = Math.max(0, localT - exStart);

    // Left: live compact animated timeline for this exact tense!
    drawTimeline(curEx.timeline, 58, spotY, 534, spotH, exLocalT, globalT, true);

    // Right: Bilingual benchmark card
    const rx = 606, rw = 616;
    rounded(rx, spotY, rw, spotH, 10, '#fffdf7');
    strokeRounded(rx, spotY, rw, spotH, 10, ember, 2.0);
    rect(rx, spotY + 10, 6, spotH - 20, ember);
    const pw = badgePill(curEx.tenseName, rx + 18, spotY + 12, ember, '#fff', 14, 25, 18);
    badgePill(curEx.sceneTag, rx + 26 + pw, spotY + 12, '#e4ede6', forest, 13.5, 25, 18, rw - pw - 48);
    drawHighlightedEn(curEx.en, rx + 18, spotY + 68, rw - 36, 21.5, ink, ember, 650, 26);
    fitWords(curEx.zh, rx + 18, spotY + 114, rw - 36, 17, slate, sans, 600);
  }
}

function sceneUsageScenario(c, localT, globalT, p) {
  pill(c.badge || '核心使用场景', 58, 72, '#e4ede6', forest, 14, 25, 20);
  fitWords(c.heading, 58, 126, 1164, 27, ink, serif, 850);

  // Top full-width dedicated live timeline for THIS EXACT usage scenario
  drawTimeline(c.timeline, 58, 138, 1164, 152, localT, globalT, true);

  // Bottom-left: bespoke scenario watercolor plate OR structured Logic & Signals Card!
  const botY = 302, botH = 272;
  const hasLeft = Boolean(c.scene || c.logicBox);
  const leftW = 414;
  if (c.scene) {
    drawPlateBox(c.scene, 58, botY, leftW, botH, p, globalT, c.plateCaption || '');
  } else if (c.logicBox) {
    const lb = c.logicBox;
    rounded(58, botY, leftW, botH, 11, '#faf5e8');
    strokeRounded(58, botY, leftW, botH, 11, '#d8ccb2', 1.6);
    rect(58, botY + 10, 6, botH - 20, lb.color || forest);
    let cy = botY + 12;
    if (lb.logicTitle || lb.logicText) {
      badgePill(lb.logicTitle || '底层使用逻辑', 76, cy, lb.color || forest, '#fff', 12.5, 22, 16);
      cy = textBlock(lb.logicText || '', 76, cy + 40, leftW - 32, 14.5, 20, ink, sans, 600) + 14;
    }
    if (lb.signals) {
      badgePill(lb.signalTitle || '高频信号 / 触发词', 76, cy, teal, '#fff', 12.5, 22, 16);
      cy = textBlock(lb.signals, 76, cy + 39, leftW - 32, 13.5, 18.5, ink, latin, 700) + 12;
    }
    if (lb.warning) {
      const wy = Math.min(Math.max(cy, botY + botH - 62), botY + botH - 58);
      const wh = botY + botH - wy - 10;
      rounded(74, wy, leftW - 30, wh, 8, '#f7e5dd');
      rect(74, wy + 6, 4.5, Math.max(12, wh - 12), ember);
      textBlock(lb.warning, 86, wy + 20, leftW - 48, 13.5, 18.5, ember, sans, 700);
    }
  }

  // Bottom-right: 2 Bilingual Example Cards (① 生活日常 + ② 高考升级)
  const exs = c.examples || [];
  const rx = hasLeft ? (58 + leftW + 14) : 58;
  const rw = hasLeft ? (1164 - leftW - 14) : 1164;
  const gap = 12;
  const eh = (botH - gap * (exs.length - 1)) / Math.max(1, exs.length);
  exs.forEach((ex, i) => {
    const et = (c.exampleTimes && c.exampleTimes[i] !== undefined) ? c.exampleTimes[i] : (ex.at ?? (1.2 + i * 3.5));
    const a = smoothstep((localT - et) / 0.35);
    if (a <= 0) return;
    const ey = botY + i * (eh + gap);
    g.save(); g.globalAlpha = a;
    rounded(rx, ey, rw, eh, 10, i === 0 ? '#faf5e8' : '#edf3ee');
    rect(rx, ey + 8, 5.5, eh - 16, i === 0 ? gold : forest);
    const tw = badgePill(ex.tag || (i === 0 ? '① 日常高频例句' : '② 高考/续写升级句'), rx + 16, ey + 10, i === 0 ? gold : forest, '#fff', 13, 23, 16);
    if (ex.notePill) {
      badgePill(ex.notePill, rx + 24 + tw, ey + 10, '#f5e4dc', ember, 12.5, 23, 14, rw - tw - 42);
    }
    drawHighlightedEn(ex.en, rx + 16, ey + 58, rw - 32, 19.5, ink, ember, 650, 24);
    fitWords(ex.zh, rx + 16, ey + (ex.why ? eh - 36 : eh - 16), rw - 32, 16, slate, sans, 600);
    if (ex.why) {
      fitWords('拆解：' + ex.why, rx + 16, ey + eh - 12, rw - 32, 14, forest, sans, 650);
    }
    g.restore();
  });
}

function scenePracticeDrill(c, localT, globalT, p) {
  pill(c.badge || '实战定位带练', 58, 74, '#f5e4dc', ember, 14.5, 26, 22);
  fitWords(c.heading, 58, 130, 1164, 28, ink, serif, 850);

  const items = c.drills || [];
  const topY = 146;
  const gap = 14;
  const dh = (574 - topY - gap * (items.length - 1)) / Math.max(1, items.length);

  items.forEach((d, i) => {
    const qAt = (c.drillTimes && c.drillTimes[i]?.qAt !== undefined) ? c.drillTimes[i].qAt : (d.qAt ?? (0.4 + i * 6.0));
    const aAt = (c.drillTimes && c.drillTimes[i]?.aAt !== undefined) ? c.drillTimes[i].aAt : (d.aAt ?? (qAt + 3.0));
    const qa = smoothstep((localT - qAt) / 0.35);
    if (qa <= 0) return;
    const revealed = localT >= aAt;
    const dy = topY + i * (dh + gap);
    g.save(); g.globalAlpha = qa;

    // Left prompt & answer card
    const lw = 720;
    rounded(58, dy, lw, dh, 10, revealed ? '#eef4ee' : '#faf5e8');
    strokeRounded(58, dy, lw, dh, 10, revealed ? forest : '#d8ccb2', revealed ? 2.0 : 1.4);
    rect(58, dy + 8, 6, dh - 16, revealed ? forest : gold);

    const pw = badgePill(d.tag, 74, dy + 10, revealed ? forest : gold, '#fff', 13, 23, 16);
    fitWords(d.zhPrompt, 84 + pw, dy + 27, lw - pw - 42, 16, slate, sans, 650);

    const enShow = revealed ? d.enAnswer : d.enBlank;
    drawHighlightedEn(enShow, 74, dy + 68, lw - 32, 21, ink, revealed ? ember : ink, 650, 26);

    if (revealed) {
      const ra = smoothstep((localT - aAt) / 0.30);
      g.save(); g.globalAlpha = ra;
      badgePill('解析', 74, dy + dh - 31, ember, '#fff', 12.5, 22, 14);
      fitWords(d.why, 134, dy + dh - 15, lw - 90, 15.5, ink, sans, 650);
      g.restore();
    } else {
      fitWords('思路：先在右侧时间轴定“时间坐标”，再定“动作状态”……', 74, dy + dh - 15, lw - 32, 14.5, '#8a7a5c', sans, 550);
    }

    // Right live mini-timeline for this drill!
    drawTimeline(d.timeline, 58 + lw + 14, dy, 1164 - lw - 14, dh, Math.max(0, localT - (revealed ? aAt : qAt)), globalT, true);
    g.restore();
  });
}

function sceneSummaryCard(c, localT, globalT, p) {
  pill(c.badge || '全篇收束 · 学习路线图', 58, 76, '#e4ede6', forest, 14.5, 27, 22);
  const titleEnd = textBlock(c.heading, 58, 148, 540, 35, 48, ink, serif, 850);
  rect(58, titleEnd + 16, 52, 4, ember);

  const pts = c.points || [];
  let py = titleEnd + 34;
  pts.forEach((pt, i) => {
    const a = smoothstep((localT - 0.5 - i * 0.7) / 0.35);
    if (a <= 0) return;
    g.save(); g.globalAlpha = a;
    rounded(58, py, 548, 54, 9, i % 2 === 0 ? '#efe9da' : '#e5eee7');
    badgePill(pt.num, 70, py + 15, i % 2 === 0 ? ember : forest, '#fff', 13, 24, 15);
    textBlock(pt.text, 132, py + 23, 462, 15.5, 21, ink, sans, 600);
    g.restore();
    py += 61;
  });

  if (c.nextPreview) {
    rounded(58, 520, 548, 50, 9, '#142f34');
    badgePill('下一集预告', 72, 533, ember, '#fff', 13, 24, 15);
    fitWords(c.nextPreview, 180, 551, 412, 16.5, '#fff8e8', sans, 700);
  }

  if (c.scene) drawPlateBox(c.scene, 634, 78, 588, 350, p, globalT, c.plateCaption || '');
  if (c.miniTimeline) {
    drawTimeline(c.miniTimeline, 634, 442, 588, 128, localT, globalT, true);
  }
}

/* ============================================================================
   MASTER 24FPS DRAW DISPATCHER
   ============================================================================ */
window.draw = function(frame, tl) {
  const c = tl.find(v => v.first <= frame && frame < v.first + v.frames) || tl.at(-1);
  const dtFrame = frame - c.first;
  const localT = dtFrame / 24;
  const globalT = frame / 24;
  const p = Math.min(1, dtFrame / Math.max(1, c.frames - (c.silentHoldFrames || 0) - 1));

  g.setTransform(3, 0, 0, 3, 0, 0);
  g.textAlign = 'left';
  deepTop();
  header(c);

  if (c.kind === 'cover_title') sceneCoverTitle(c, localT, globalT, p);
  else if (c.kind === 'timeline_deep') sceneTimelineDeep(c, localT, globalT, p);
  else if (c.kind === 'compare_tracks') sceneCompareTracks(c, localT, globalT, p);
  else if (c.kind === 'formula_board') sceneFormulaBoard(c, localT, globalT, p);
  else if (c.kind === 'matrix_4x4') sceneMatrix4x4(c, localT, globalT, p);
  else if (c.kind === 'usage_scenario') sceneUsageScenario(c, localT, globalT, p);
  else if (c.kind === 'practice_drill') scenePracticeDrill(c, localT, globalT, p);
  else sceneSummaryCard(c, localT, globalT, p);

  const totalActive = tl.at(-1).first + tl.at(-1).frames - (tl.at(-1).silentHoldFrames || 0);
  subtitleFooter(c, localT, Math.min(frame, totalActive - 1), totalActive);
};
