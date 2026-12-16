/* 2026 全国新课标Ⅰ卷 高考英语语法填空（第56—65题 · 大集）4K UHD Renderer
 * Theme: Mist Academy (清岚学院) — Ultra-clean ice-mist porcelain, sapphire/amber/teal/violet
 * semantic grammar color-coding, elevated soft-shadow cards & floating twilight-navy subtitle dock.
 */
'use strict';

const STEP_LABELS = ['① 读句抓框架', '② 看括号提示', '③ 主干三步推', '④ 锁定标准答案', '⑤ 避坑与口诀'];

function bgMist() {
  const grad = g.createLinearGradient(0, 0, 1280, 720);
  grad.addColorStop(0, T.bgTop);
  grad.addColorStop(1, T.bgBot);
  g.fillStyle = grad;
  g.fillRect(0, 0, 1280, 720);

  // Subtle atmospheric sky-mist glows for soft depth
  const r1 = g.createRadialGradient(180, 80, 20, 180, 80, 540);
  r1.addColorStop(0, T.glow1);
  r1.addColorStop(1, 'transparent');
  g.fillStyle = r1;
  g.fillRect(0, 0, 1280, 720);

  const r2 = g.createRadialGradient(1120, 560, 20, 1120, 560, 520);
  r2.addColorStop(0, T.glow2);
  r2.addColorStop(1, 'transparent');
  g.fillStyle = r2;
  g.fillRect(0, 0, 1280, 720);
}

function drawHeader(c) {
  const barGrad = g.createLinearGradient(44, 21, 44, 47);
  barGrad.addColorStop(0, T.primary);
  barGrad.addColorStop(1, T.teal);
  rounded(44, 21, 6, 26, 3, barGrad);
  type('高考英语 · 语法填空', 60, 41, 20, T.ink, sans, 800);

  if (c.q) {
    const startX = 368, cw = 48, ch = 28, gap = 7;
    for (let i = 0; i < 10; i++) {
      const qn = 56 + i;
      const x = startX + i * (cw + gap);
      const isCur = qn === c.q;
      const isDone = qn < c.q;
      g.save();
      if (isCur) {
        g.shadowColor = 'rgba(37, 99, 235, 0.32)';
        g.shadowBlur = 24;
        g.shadowOffsetY = 6;
      }
      rounded(x, 20, cw, ch, 14, isCur ? T.primary : (isDone ? T.tealSoft : T.chipIdle));
      g.restore();
      g.textAlign = 'center';
      type(String(qn), x + cw / 2, 39.5, 14.5, isCur ? '#ffffff' : (isDone ? T.tealInk : T.chipIdleText), sans, 700);
      g.textAlign = 'left';
    }
  } else {
    g.textAlign = 'center';
    const midLabel = c.kind === 'cover' ? '真题逐题通透精讲' : c.chapter;
    type(midLabel, 640, 41, 17.5, T.subInk, sans, 650);
    g.textAlign = 'left';
  }

  g.textAlign = 'right';
  type('2026 全国新课标Ⅰ卷', 1236, 41, 17.5, T.subInk, sans, 650);
  g.textAlign = 'left';
}

// ============================================================================
// Rich inline sentence tokenizer & renderer for ___N___ (hint) & Chinese gloss
// ============================================================================
function tokenizeGrammarSentence(raw, curQ, filledMap, showCurAnswer) {
  const tokens = [];
  const re = /___(\d+)___(?:\s*\(([^()]*)\))?|\(([^()]*[\u3400-\u9fff][^()]*)\)|(\S+)/g;
  let m;
  while ((m = re.exec(raw)) !== null) {
    if (m[1]) {
      const n = parseInt(m[1], 10);
      const hint = m[2] || null;
      const isCur = (n === curQ);
      const hasFilled = filledMap && Object.prototype.hasOwnProperty.call(filledMap, String(n))
        ? filledMap[String(n)]
        : (filledMap && Object.prototype.hasOwnProperty.call(filledMap, n) ? filledMap[n] : null);
      if (isCur && showCurAnswer && hasFilled) {
        tokens.push({ kind: 'ans_cur', text: hasFilled });
      } else if (isCur) {
        tokens.push({ kind: 'blank_cur', num: n });
      } else if (hasFilled) {
        tokens.push({ kind: 'ans_prev', text: hasFilled });
      } else {
        tokens.push({ kind: 'blank_other', num: n });
      }
      if (hint) {
        tokens.push({ kind: isCur ? 'hint_cur' : 'hint_other', text: '(' + hint + ')' });
      }
    } else if (m[3]) {
      tokens.push({ kind: 'gloss', text: '(' + m[3] + ')' });
    } else if (m[4]) {
      tokens.push({ kind: 'word', text: m[4] });
    }
  }
  return tokens;
}

function measureToken(tok, fs) {
  if (tok.kind === 'blank_cur') {
    font(fs * 0.78, sans, 800);
    return Math.max(76, g.measureText(String(tok.num)).width + 40);
  }
  if (tok.kind === 'blank_other') {
    return 56;
  }
  if (tok.kind === 'ans_cur') {
    font(fs, latin, 700);
    return g.measureText(tok.text).width + 22;
  }
  if (tok.kind === 'ans_prev') {
    font(fs, latin, 700);
    return g.measureText(tok.text).width + 18;
  }
  if (tok.kind === 'hint_cur') {
    font(fs * 0.88, latin, 700);
    return g.measureText(tok.text).width + 16;
  }
  if (tok.kind === 'hint_other') {
    font(fs * 0.88, latin, 600);
    return g.measureText(tok.text).width;
  }
  if (tok.kind === 'gloss') {
    font(fs * 0.78, sans, 500);
    return g.measureText(tok.text).width;
  }
  font(fs, latin, 600);
  return g.measureText(tok.text).width;
}

function layoutRichTokens(tokens, maxW, fs) {
  font(fs, latin, 600);
  const spaceW = g.measureText(' ').width;
  const rows = [];
  let row = [], w = 0;
  for (let i = 0; i < tokens.length; i++) {
    const tok = tokens[i];
    const tw = measureToken(tok, fs);
    const isPunctOnly = tok.kind === 'word' && /^[,.;:!?]+$/.test(tok.text);
    const addSpace = (row.length > 0 && !isPunctOnly) ? spaceW : 0;
    if (row.length > 0 && w + addSpace + tw > maxW) {
      rows.push(row);
      row = [{ tok, w: tw, gapBefore: 0 }];
      w = tw;
    } else {
      row.push({ tok, w: tw, gapBefore: addSpace });
      w += addSpace + tw;
    }
  }
  if (row.length) rows.push(row);
  return rows;
}

function drawRichSentence(raw, curQ, filledMap, showCurAnswer, x, y, maxW, maxRows, startFs, dt, pulseBlank = true) {
  const tokens = tokenizeGrammarSentence(raw, curQ, filledMap, showCurAnswer);
  let fs = startFs;
  let rows = layoutRichTokens(tokens, maxW, fs);
  while (rows.length > maxRows && fs > 19) {
    fs -= 1;
    rows = layoutRichTokens(tokens, maxW, fs);
  }
  const lh = Math.round(fs * 1.44);
  rows.forEach((row, rIdx) => {
    let cx = x;
    const cy = y + rIdx * lh;
    for (const item of row) {
      cx += item.gapBefore;
      const tok = item.tok;
      if (tok.kind === 'blank_cur') {
        const pulse = pulseBlank ? (0.55 + 0.45 * Math.sin(dt * 4.5)) : 0.85;
        rounded(
          cx, cy - fs * 0.88, item.w, fs * 1.18, 8,
          'rgba(254, 243, 199, ' + (0.68 + 0.32 * pulse).toFixed(2) + ')',
          T.amber, 1.6
        );
        g.textAlign = 'center';
        type(String(tok.num), cx + item.w / 2, cy - 1, fs * 0.78, T.amber, sans, 800);
        g.textAlign = 'left';
      } else if (tok.kind === 'blank_other') {
        rounded(cx + 2, cy + 2, item.w - 4, 2.5, 1.2, '#b6c5d8');
      } else if (tok.kind === 'ans_cur') {
        rounded(cx, cy - fs * 0.90, item.w, fs * 1.22, 8, T.amberSoft, T.amber, 1.6);
        type(tok.text, cx + 11, cy, fs, T.amber, latin, 700);
      } else if (tok.kind === 'ans_prev') {
        rounded(cx, cy - fs * 0.88, item.w, fs * 1.18, 8, T.tealSoft, T.tealBorder, 1.1);
        type(tok.text, cx + 9, cy, fs, T.tealInk, latin, 700);
      } else if (tok.kind === 'hint_cur') {
        rounded(cx, cy - fs * 0.86, item.w, fs * 1.14, 8, T.primarySoft, T.primaryBorder, 1.0);
        type(tok.text, cx + 8, cy, fs * 0.88, T.primaryText, latin, 700);
      } else if (tok.kind === 'hint_other') {
        type(tok.text, cx, cy, fs * 0.88, T.muted, latin, 600);
      } else if (tok.kind === 'gloss') {
        type(tok.text, cx, cy, fs * 0.78, T.subInk, sans, 500);
      } else {
        type(tok.text, cx, cy, fs, T.ink, latin, 600);
      }
      cx += item.w;
    }
  });
  return { rows: rows.length, fs, lh, endY: y + (rows.length - 1) * lh };
}

// ============================================================================
// SCREEN 1: COVER (Mist Academy Hero Porcelain Sheet)
// ============================================================================
function drawCover(c, dt) {
  card(86, 82, 1108, 486, 22, T.cardBg, T.cardBorder, 1.4, T.cardShadow);

  const rg = g.createLinearGradient(86, 82, 1194, 82);
  rg.addColorStop(0, T.primary);
  rg.addColorStop(0.55, T.teal);
  rg.addColorStop(1, T.amber);
  rounded(86, 82, 1108, 7, [22, 22, 0, 0], rg);

  const a1 = ease(dt / 0.55);
  g.save();
  g.globalAlpha = a1;
  g.textAlign = 'center';

  const topTag = '高考英语真题 · 逐题通透精讲';
  font(17, sans, 700);
  const tw = g.measureText(topTag).width + 36;
  rounded(640 - tw / 2, 130, tw, 36, 18, T.primarySoft, T.primaryBorder, 1.2);
  type(topTag, 640, 154, 17, T.primaryText, sans, 700);

  type(c.heading, 640, 246, 52, T.ink, sans, 800);

  const ug = g.createLinearGradient(584, 272, 696, 272);
  ug.addColorStop(0, T.primary);
  ug.addColorStop(1, T.amber);
  rounded(584, 270, 112, 5, 3, ug);

  type(c.subheading, 640, 332, 30, T.tealInk, sans, 700);

  const badges = c.badges || [];
  const styles = [
    [T.primarySoft, T.primaryBorder, T.primaryText],
    [T.amberCard, T.amberBorder, T.amberInk],
    [T.tealCard, T.tealBorder, T.tealInk],
  ];
  const bw = 296, bgap = 22;
  const totalW = badges.length * bw + (badges.length - 1) * bgap;
  const startX = 640 - totalW / 2;
  badges.forEach((b, i) => {
    const bx = startX + i * (bw + bgap);
    const [bg, bd, fg] = styles[i % styles.length];
    card(bx, 380, bw, 52, 12, bg, bd, 1.3);
    type(b, bx + bw / 2, 413, 18, fg, sans, 700);
  });

  type('黄金做题总法  →  零剧透拆句主干  →  大白话讲透主动/被动与单复数', 640, 498, 19.5, T.subInk, sans, 600);
  g.textAlign = 'left';
  g.restore();
}

// ============================================================================
// SCREEN 2: METHOD OVERVIEW (2x2 Elevated Semantic Decision Cards)
// ============================================================================
function drawMethod(c, dt) {
  type(c.heading, 44, 108, 32, T.ink, sans, 800);
  const cards = c.stepCards || [];
  const times = c.cardTimes || [0.5, 8.0, 18.0, 26.0];
  const coords = [
    { x: 44,  y: 132, w: 584, h: 212, bar: T.teal,    soft: T.tealCard,    bd: T.tealBorder,    bBg: T.tealSoft,    bFg: T.tealInk },
    { x: 652, y: 132, w: 584, h: 212, bar: T.primary, soft: T.primarySoft, bd: T.primaryBorder, bBg: T.primarySoft, bFg: T.primaryText },
    { x: 44,  y: 364, w: 584, h: 212, bar: T.violet,  soft: T.violetCard,  bd: T.violetBorder,  bBg: T.violetSoft,  bFg: T.violetInk },
    { x: 652, y: 364, w: 584, h: 212, bar: T.amber,   soft: T.amberCard,   bd: T.amberBorder,   bBg: T.amberSoft,   bFg: T.amberInk },
  ];
  cards.forEach((sc, i) => {
    const sp = coords[i];
    const t0 = times[i] ?? 0;
    const active = dt >= t0;
    const isCur = active && (i === cards.length - 1 || dt < (times[i + 1] ?? 9999));
    const alpha = active ? (0.42 + 0.58 * ease((dt - t0) / 0.45)) : 0.28;
    g.save();
    g.globalAlpha = alpha;
    card(
      sp.x, sp.y, sp.w, sp.h, 16,
      isCur ? sp.soft : T.cardBg,
      isCur ? sp.bar : T.cardBorder,
      isCur ? 2.0 : 1.2,
      T.cardShadow
    );
    rounded(sp.x, sp.y + 14, 5, sp.h - 28, 3, sp.bar);
    pill(sc.badge, sp.x + 22, sp.y + 18, sp.bBg, sp.bFg, 15.5, 30, 14, sp.bd);
    fitLine(sc.title, sp.x + 22, sp.y + 80, sp.w - 42, 21.5, T.ink, sans, 750, 16.5);
    textBlock(sc.body, sp.x + 22, sp.y + 116, sp.w - 44, 18.5, 28, T.subInk, sans, 550);
    g.restore();
  });
}

// ============================================================================
// SCREEN 3: CONTEXT SENTENCE CARD (Non-blank transition sentences)
// ============================================================================
function drawContext(c, dt) {
  pill(c.paraLabel, 44, 72, T.tealSoft, T.tealInk, 15.5, 30, 14, T.tealBorder);
  fitLine(c.heading, 44, 138, 1192, 30, T.ink, sans, 800, 22);

  // Top bilingual porcelain card
  card(44, 156, 1192, 198, 16, T.cardBg, T.cardBorder, 1.2, T.cardShadow);
  rounded(44, 170, 5, 170, 3, T.primary);
  type('原文原句与中文精译', 68, 188, 16.5, T.primaryText, sans, 750);
  let enFs = 25.5;
  font(enFs, latin, 600);
  let enLines = wrap(c.en, 1142, true);
  while (enLines.length > 3 && enFs > 20) { enFs -= 1; font(enFs, latin, 600); enLines = wrap(c.en, 1142, true); }
  enLines.forEach((l, i) => type(l, 68, 224 + i * (enFs + 8), enFs, T.ink, latin, 600));
  const zhStartY = 224 + enLines.length * (enFs + 8) + 10;
  textBlock(c.zh, 68, zhStartY, 1142, 20, 28, T.tealInk, sans, 600);

  // Bottom vocab + clue porcelain card
  card(44, 370, 1192, 208, 16, T.cardBg, T.cardBorder, 1.2, T.cardShadow);
  rounded(44, 384, 5, 180, 3, T.teal);
  type('核心词汇与下文解题线索', 68, 404, 17.5, T.tealInk, sans, 750);
  (c.vocab || []).forEach(([w, m], idx) => {
    const vy = 438 + idx * 33;
    font(19, latin, 700);
    type(w, 68, vy, 19, T.primaryText, latin, 700);
    const ww = g.measureText(w).width;
    fitLine('—  ' + m, 68 + ww + 12, vy, 1126 - ww - 12, 18.5, T.ink, sans, 550, 14.5);
  });
  rounded(66, 526, 1148, 36, 10, T.amberCard, T.amberBorder, 1.2);
  fitLine('★ 语境线索：' + c.clue, 82, 550, 1116, 17.5, T.amberInk, sans, 700, 14);
}

// ============================================================================
// SHARED TOP SENTENCE CARD + SLEEK 5-STAGE STEPPER FOR QUESTIONS
// ============================================================================
function drawQuestionTop(c, dt, showCurAnswer) {
  const tokens = tokenizeGrammarSentence(c.sentenceRaw, c.q, c.filledMap, showCurAnswer);
  let enFs = 24;
  let enRows = layoutRichTokens(tokens, 1146, enFs);
  while (enRows.length > 3 && enFs > 19) { enFs -= 1; enRows = layoutRichTokens(tokens, 1146, enFs); }
  const enLH = Math.round(enFs * 1.40);

  let zhFs = 18.5;
  font(zhFs, sans, 550);
  const zhPrefix = showCurAnswer
    ? (c.sentenceZh.includes('[ ____ ]') ? '已解句意对照：' : '完整中文精译：')
    : '已知句意框架：';
  const zhDisplay = zhPrefix + c.sentenceZh;
  let zhRows = wrap(zhDisplay, 1146, false);
  if (zhRows.length > 2) { zhFs = 17; font(zhFs, sans, 550); zhRows = wrap(zhDisplay, 1146, false); }
  const zhLH = 24;

  const cardTop = 66;
  const enOffset = 68;
  const zhOffset = enOffset + (enRows.length - 1) * enLH + 31;
  const neededH = zhOffset + (zhRows.length - 1) * zhLH + 18;
  const cardH = Math.min(208, Math.max(142, neededH));

  const isNoHint = (c.tag || '').startsWith('无提示词');
  const barColor = showCurAnswer ? T.amber : (isNoHint ? T.violet : T.primary);

  card(44, cardTop, 1192, cardH, 16, T.cardBg, T.cardBorder, 1.2, T.cardShadow);
  rounded(44, cardTop + 14, 5, cardH - 28, 3, barColor);

  // Badges inside top of sentence card
  pill('第 ' + c.q + ' 题', 66, cardTop + 13, barColor, '#ffffff', 15, 28, 14);
  font(14.5, sans, 700);
  const tagW = g.measureText(c.tag).width + 26;
  const tagBg = showCurAnswer ? T.tealSoft : (isNoHint ? T.violetSoft : T.primarySoft);
  const tagFg = showCurAnswer ? T.tealInk : (isNoHint ? T.violetInk : T.primaryText);
  const tagBd = showCurAnswer ? T.tealBorder : (isNoHint ? T.violetBorder : T.primaryBorder);
  pill(c.tag, 1216 - tagW, cardTop + 13, tagBg, tagFg, 14.5, 28, 13, tagBd);

  // Rich English sentence
  const enY = cardTop + enOffset;
  drawRichSentence(c.sentenceRaw, c.q, c.filledMap, showCurAnswer, 66, enY, 1146, 3, enFs, dt, !showCurAnswer);

  // Chinese scaffold / full translation right underneath
  const zhY = cardTop + zhOffset;
  const zhColor = showCurAnswer ? T.tealInk : T.subInk;
  zhRows.forEach((lineStr, i) => {
    type(lineStr, 66, zhY + i * zhLH, zhFs, zhColor, sans, showCurAnswer ? 600 : 550);
  });

  // 5-Stage Capsule Stepper
  const ribY = cardTop + cardH + 11;
  const ribH = 32;
  const gap = 14;
  const stepW = (1192 - gap * 4) / 5;
  const activeSet = new Set(c.activeSteps || []);
  const maxActive = Math.max(...(c.activeSteps || [0]));
  STEP_LABELS.forEach((lbl, i) => {
    const sx = 44 + i * (stepW + gap);
    const isOn = activeSet.has(i);
    const isDone = !isOn && i < maxActive;
    rounded(
      sx, ribY, stepW, ribH, 16,
      isOn ? T.primary : (isDone ? T.tealSoft : T.cardBg),
      isOn ? null : (isDone ? T.tealBorder : T.cardBorder),
      1.0
    );
    g.textAlign = 'center';
    type(lbl, sx + stepW / 2, ribY + 21.5, 15, isOn ? '#ffffff' : (isDone ? T.tealInk : T.muted), sans, isOn ? 750 : 600);
    g.textAlign = 'left';
  });

  return ribY + ribH + 11;
}

// ============================================================================
// SCREEN 4A: QUESTION READ & HINT INSPECTION (q_read)
// ============================================================================
function drawQRead(c, dt) {
  const boardTop = drawQuestionTop(c, dt, false);
  const boardH = 580 - boardTop;

  // Left card: vocabulary & context anchors
  const leftW = 696;
  card(44, boardTop, leftW, boardH, 16, T.cardBg, T.cardBorder, 1.2, T.cardShadow);
  rounded(44, boardTop + 14, 5, boardH - 28, 3, T.teal);
  type('核心词汇与句意抓手', 68, boardTop + 34, 19.5, T.tealInk, sans, 750);

  const vocabs = c.vocab || [];
  const itemGap = Math.min(64, Math.floor((boardH - 54) / Math.max(1, vocabs.length)));
  vocabs.forEach(([w, m], idx) => {
    const vy = boardTop + 68 + idx * itemGap;
    fitLine(w, 68, vy, leftW - 44, 20.5, T.primaryText, latin, 700, 15.5);
    fitLine(m, 68, vy + 24, leftW - 44, 18, T.subInk, sans, 550, 14.5);
  });

  // Right card: Hint word / No-hint decision spotlight
  const rightX = 44 + leftW + 18;
  const rightW = 1236 - rightX;
  const hintAt = c.hintAt ?? 4.0;
  const shown = dt >= hintAt;
  const alpha = shown ? (0.35 + 0.65 * ease((dt - hintAt) / 0.45)) : 0.30;

  g.save();
  g.globalAlpha = alpha;
  const hasHint = Boolean(c.hintWord);
  card(
    rightX, boardTop, rightW, boardH, 16,
    hasHint ? T.amberCard : T.violetCard,
    shown ? (hasHint ? T.amber : T.violet) : (hasHint ? T.amberBorder : T.violetBorder),
    shown ? 2.0 : 1.2,
    T.cardShadow
  );
  rounded(rightX, boardTop + 14, 5, boardH - 28, 3, hasHint ? T.amber : T.violet);

  type('第二步 · 看空格后括号', rightX + 24, boardTop + 34, 18.5, hasHint ? T.amberInk : T.violetInk, sans, 750);
  if (hasHint) {
    g.textAlign = 'center';
    fitLine('(' + c.hintWord + ')', rightX + rightW / 2, boardTop + 96, rightW - 48, 44, T.amber, latin, 700, 26);
    g.textAlign = 'left';
  } else {
    g.textAlign = 'center';
    type('无提示词', rightX + rightW / 2, boardTop + 94, 36, T.violet, sans, 800);
    g.textAlign = 'left';
  }
  pill(
    c.hintPos, rightX + 24, boardTop + 118,
    hasHint ? T.amberSoft : T.violetSoft,
    hasHint ? T.amberInk : T.violetInk,
    15.5, 30, 14,
    hasHint ? T.amberBorder : T.violetBorder
  );
  textBlock(c.hintMean, rightX + 24, boardTop + 174, rightW - 46, 18.5, 26, T.ink, sans, 550);
  g.restore();
}

// ============================================================================
// SCREEN 4B: QUESTION SOLVE (3 Progressive Reasoning Steps + Trap Banner)
// ============================================================================
function drawQSolve(c, dt) {
  const boardTop = drawQuestionTop(c, dt, false);
  const availH = 580 - boardTop;
  const trapH = 52;
  const stepGap = 8;
  const stepH = Math.floor((availH - trapH - stepGap * 3) / 3);

  const steps = c.steps || [];
  const times = c.stepTimes || [0.4, 5.0, 10.0];
  steps.forEach(([title, desc], idx) => {
    const sy = boardTop + idx * (stepH + stepGap);
    const t0 = times[idx] ?? 0;
    const visible = dt >= t0;
    const isCur = visible && (idx === steps.length - 1 || dt < (times[idx + 1] ?? 9999));
    const alpha = visible ? (0.40 + 0.60 * ease((dt - t0) / 0.38)) : 0.18;

    g.save();
    g.globalAlpha = alpha;
    card(
      44, sy, 1192, stepH, 13,
      isCur ? T.primarySoft : T.cardBg,
      isCur ? T.primary : T.cardBorder,
      isCur ? 1.8 : 1.1,
      isCur ? T.cardShadow : null
    );
    if (isCur) rounded(44, sy + 10, 5, stepH - 20, 3, T.primary);

    const cY = sy + Math.round((stepH - 30) / 2);
    rounded(64, cY, 30, 30, 15, isCur ? T.primary : T.teal);
    g.textAlign = 'center';
    type(String(idx + 1), 79, cY + 21, 16, '#ffffff', sans, 800);
    g.textAlign = 'left';

    const titleY = sy + Math.round(stepH * 0.40);
    const descY = sy + Math.round(stepH * 0.80);
    fitLine(title, 108, titleY, 1108, 19, isCur ? T.primaryText : T.ink, sans, 750, 15.5);
    fitLine(desc, 108, descY, 1108, 17.5, isCur ? T.ink : T.subInk, sans, 550, 14);
    g.restore();
  });

  // Trap warning banner
  const trapY = boardTop + 3 * (stepH + stepGap);
  const trapT = c.trapTime ?? 12.0;
  const trapVis = dt >= trapT;
  const trapA = trapVis ? (0.38 + 0.62 * ease((dt - trapT) / 0.40)) : 0.20;
  g.save();
  g.globalAlpha = trapA;
  card(44, trapY, 1192, trapH, 12, T.roseSoft, T.roseBorder, trapVis ? 1.6 : 1.1);
  const pw = pill('避坑提醒', 62, trapY + 12, T.rose, '#ffffff', 14.5, 28, 13);
  fitLine(c.trap, 62 + pw + 14, trapY + 32, 1192 - pw - 48, 17.5, T.roseInk, sans, 650, 14);
  g.restore();
}

// ============================================================================
// SCREEN 4C: QUESTION ANSWER LOCK + SPELLING CHECK + GOLDEN MNEMONIC
// ============================================================================
function drawQAnswer(c, dt) {
  const showAns = dt >= (c.answerAt ?? 0.5);
  const boardTop = drawQuestionTop(c, dt, showAns);
  const availH = 580 - boardTop;
  const topRowH = Math.min(134, Math.floor(availH * 0.48));
  const botRowY = boardTop + topRowH + 14;
  const botRowH = 580 - botRowY;

  // Top-left: Glowing Hero Answer Box
  const ansA = showAns ? (0.35 + 0.65 * ease((dt - (c.answerAt ?? 0.5)) / 0.35)) : 0.25;
  g.save();
  g.globalAlpha = ansA;
  card(44, boardTop, 434, topRowH, 16, T.amberCard, T.amberBorder, 2.0, T.cardShadow);
  rounded(44, boardTop + 14, 6, topRowH - 28, 3, T.amber);
  type('第 ' + c.q + ' 题 · 标准答案', 68, boardTop + 34, 17.5, T.amberInk, sans, 750);
  g.textAlign = 'center';
  fitLine(c.answerText, 44 + 217, boardTop + topRowH - 30, 390, 48, T.amber, latin, 700, 26);
  g.textAlign = 'left';
  g.restore();

  // Top-right: Spelling / Capitalization verification card
  card(498, boardTop, 738, topRowH, 16, T.cardBg, T.cardBorder, 1.2, T.cardShadow);
  rounded(498, boardTop + 14, 6, topRowH - 28, 3, T.primary);
  type('拼写与阅卷细节核查', 522, boardTop + 34, 18.5, T.primaryText, sans, 750);
  textBlock(c.spellingNote, 522, boardTop + 68, 694, 19.5, 29, T.ink, sans, 550);

  // Bottom: Golden Exam Mnemonic Card
  const mnAt = c.mnemonicAt ?? 6.0;
  const mnVis = dt >= mnAt;
  const mnA = mnVis ? (0.38 + 0.62 * ease((dt - mnAt) / 0.40)) : 0.28;
  g.save();
  g.globalAlpha = mnA;
  card(44, botRowY, 1192, botRowH, 16, T.tealCard, mnVis ? T.teal : T.tealBorder, mnVis ? 2.0 : 1.2, T.cardShadow);
  rounded(44, botRowY + 14, 6, botRowH - 28, 3, T.teal);
  pill('★ 考场秒杀口诀', 68, botRowY + 18, T.teal, '#ffffff', 16, 30, 14);
  textBlock(c.mnemonic, 68, botRowY + 80, 1142, 24.5, 36, T.ink, sans, 750);
  g.restore();
}

// ============================================================================
// SCREEN 5: 10-QUESTION SUMMARY & 7+3 EXAM BLUEPRINT
// ============================================================================
function drawSummary(c, dt) {
  type(c.heading, 44, 106, 30, T.ink, sans, 800);
  const rows = c.rows || [];

  const colW = 414, colGap = 16, rowH = 80, rowGap = 10;
  rows.forEach(([qn, ans, tag, desc], idx) => {
    const col = idx < 5 ? 0 : 1;
    const r = idx % 5;
    const x = 44 + col * (colW + colGap);
    const y = 126 + r * (rowH + rowGap);
    const isHint = tag.startsWith('有词');
    card(x, y, colW, rowH, 12, T.cardBg, T.cardBorder, 1.1, T.cardShadow);
    rounded(x, y + 10, 5, rowH - 20, 3, isHint ? T.primary : T.violet);

    type(String(qn), x + 18, y + 35, 22, isHint ? T.primary : T.violet, sans, 800);
    fitLine(ans, x + 56, y + 35, 198, 22, T.ink, latin, 700, 17);

    font(12.5, sans, 700);
    const tw = g.measureText(tag).width + 18;
    pill(
      tag, x + colW - tw - 12, y + 12,
      isHint ? T.primarySoft : T.violetSoft,
      isHint ? T.primaryText : T.violetInk,
      12.5, 24, 9
    );

    fitLine(desc, x + 18, y + 64, colW - 32, 15, T.subInk, sans, 550, 12.5);
  });

  // Right Exam Blueprint & Score-Saving Checklist
  const rx = 906, rw = 330, ry = 126, rh = 440;
  card(rx, ry, rw, rh, 16, T.cardBg, T.cardBorder, 1.3, T.cardShadow);
  rounded(rx, ry, rw, 6, [16, 16, 0, 0], T.teal);
  type('高考“7+3”命题密码', rx + 20, ry + 40, 21, T.ink, sans, 800);

  card(rx + 18, ry + 58, rw - 36, 86, 11, T.primarySoft, T.primaryBorder, 1.0);
  type('有提示词 · 7 题', rx + 32, ry + 84, 17.5, T.primaryText, sans, 750);
  textBlock('动词 4 题（56/59/62/64）\n名词 1 题（60）· 形容词 2 题（57/65）', rx + 32, ry + 110, rw - 58, 14.5, 22, T.ink, sans, 550);

  card(rx + 18, ry + 156, rw - 36, 82, 11, T.violetSoft, T.violetBorder, 1.0);
  type('无提示词 · 3 题', rx + 32, ry + 182, 17.5, T.violetInk, sans, 750);
  textBlock('冠词 1（58）· 介词 1（61）\n定语从句 1（63）', rx + 32, ry + 208, rw - 58, 14.5, 22, T.ink, sans, 550);

  type('交卷前 4 处必查', rx + 20, ry + 272, 18.5, T.rose, sans, 750);
  const checks = [
    '56. held — 不规则过去分词',
    '57. frequency — 去 t 变 cy',
    '60. necessities — 改 y 变 i 加 es',
    '62. Drawn — 句首必须大写！',
  ];
  checks.forEach((chk, i) => {
    card(rx + 18, ry + 288 + i * 36, rw - 36, 30, 8, '#f8fafc', T.cardBorder, 0.9);
    fitLine(chk, rx + 30, ry + 308 + i * 36, rw - 58, 14.5, T.ink, sans, 650, 13);
  });
}

// ============================================================================
// SCREEN 6: FULL-PASSAGE BILINGUAL READ-THROUGH (Active Sentence Highlight)
// ============================================================================
function drawFullRead(c, dt) {
  const paraData = window.FULL_PARAGRAPHS[c.paraIdx];
  pill('全文带答案沉浸精读', 44, 70, T.teal, '#ffffff', 15.5, 30, 14);
  type(paraData.title, 228, 92, 23, T.ink, sans, 800);

  const sTimes = c.sentTimes || [];
  let activeIdx = -1;
  for (let i = 0; i < sTimes.length; i++) {
    if (dt >= sTimes[i] - 0.08) activeIdx = i;
  }

  const cardY = 114, cardH = 466;
  card(44, cardY, 1192, cardH, 16, T.cardBg, T.cardBorder, 1.3, T.cardShadow);
  rounded(44, cardY + 14, 6, cardH - 28, 3, T.teal);

  const sents = paraData.sentences;
  let fs = sents.length >= 5 ? 23 : 27;
  function measureBlocks(size) {
    const lh = Math.round(size * 1.48);
    let total = 0;
    const out = sents.map(([enText, zhText, ansList]) => {
      font(size, latin, 600);
      const lines = wrap(enText, 1134, true);
      total += lines.length * lh + 16;
      return { enText, ansList, lines, lh };
    });
    return { out, total };
  }
  let res = measureBlocks(fs);
  while (res.total > cardH - 46 && fs > 18) { fs -= 1; res = measureBlocks(fs); }
  const blocks = res.out;

  let curY = cardY + 26 + Math.max(0, Math.floor((cardH - 46 - res.total) / 2));
  blocks.forEach((blk, sIdx) => {
    const isAct = (activeIdx === -1) ? true : (sIdx === activeIdx);
    const colText = isAct ? T.ink : '#8fa1b5';
    const colAns = isAct ? T.amber : '#d49a52';
    const blockPxH = blk.lines.length * blk.lh;

    if (sIdx === activeIdx) {
      rounded(62, curY - 4, 1156, blockPxH + 6, 10, T.primarySoft, T.primaryBorder, 1.1);
      rounded(62, curY + 2, 4, blockPxH - 6, 2, T.primary);
    }

    blk.lines.forEach((lineStr, lIdx) => {
      const ly = curY + lIdx * blk.lh + fs;
      const words = lineStr.split(' ');
      let wx = 78;
      font(fs, latin, isAct ? 600 : 500);
      const spW = g.measureText(' ').width;
      if (blk.ansList.includes('to be held') && lineStr.includes('to be held')) {
        const idxT = lineStr.indexOf('to be held');
        const pre = lineStr.slice(0, idxT);
        const mid = 'to be held';
        const post = lineStr.slice(idxT + mid.length);
        type(pre, wx, ly, fs, colText, latin, isAct ? 600 : 500);
        wx += g.measureText(pre).width;
        font(fs, latin, 700);
        const mw = g.measureText(mid).width;
        if (isAct) rounded(wx - 4, ly - fs * 0.86, mw + 8, fs * 1.14, 6, T.amberSoft, T.amberBorder, 1.0);
        type(mid, wx, ly, fs, colAns, latin, 700);
        wx += mw;
        type(post, wx, ly, fs, colText, latin, isAct ? 600 : 500);
      } else {
        words.forEach((w, wi) => {
          const bare = w.replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '');
          const isAns = blk.ansList.includes(bare) && bare !== 'the';
          const isTheHan = (bare === 'the' && words[wi + 1] && words[wi + 1].startsWith('Han'));
          const hit = isAns || isTheHan;
          font(fs, latin, hit ? 700 : (isAct ? 600 : 500));
          const ww = g.measureText(w).width;
          if (hit && isAct) rounded(wx - 4, ly - fs * 0.86, ww + 8, fs * 1.14, 6, T.amberSoft, T.amberBorder, 1.0);
          type(w, wx, ly, fs, hit ? colAns : colText, latin, hit ? 700 : (isAct ? 600 : 500));
          wx += ww + spW;
        });
      }
    });
    curY += blockPxH + 16;
  });
}

// ============================================================================
// FLOATING TWILIGHT-NAVY SUBTITLE DOCK (x=36..1244, y=594..702, r=18)
// ============================================================================
function drawSubtitleFooter(c, localSec, frame, totalActive) {
  const dx = 36, dy = 594, dw = 1208, dh = 108;
  card(dx, dy, dw, dh, 18, T.dockBg, T.dockBorder, 1.3, 'rgba(15, 23, 42, 0.24)');

  const px = dx + 34, py = dy + dh - 17, pw = dw - 68;
  const ratio = Math.min(1, Math.max(0, (frame + 1) / Math.max(1, totalActive)));

  if (c.kind === 'cover' && localSec < (c.captions[0]?.at ?? 1.45)) {
    g.textAlign = 'center';
    type('准备开始 · 4K 精讲微课', 640, dy + 28, 14, T.dockSub, sans, 700);
    type('2026 全国新课标Ⅰ卷语法填空（《大集 · Daji》）全篇通透精讲', 640, dy + 66, 23, T.dockText, sans, 550);
    g.textAlign = 'left';
  } else {
    const sub = c.captions.filter(v => v.at <= localSec).at(-1) || c.captions[0];
    if (sub?.fullread) {
      g.textAlign = 'center';
      type('Aiden 全文带读 · 同步中文译文', 640, dy + 27, 14, T.dockSub, sans, 700);
      font(23, sans, 550);
      let rows = wrap(sub.text, 1136, false);
      const fs = rows.length > 2 ? 19.5 : 23;
      if (fs !== 23) { font(fs, sans, 550); rows = wrap(sub.text, 1136, false); }
      rows.forEach((s, n) => type(s, 640, rows.length === 1 ? dy + 64 : dy + 50 + n * 27, fs, T.dockText, sans, 550));
      g.textAlign = 'left';
    } else if (sub?.meaning) {
      g.textAlign = 'center';
      fitLine(sub.text, 640, dy + 37, 1148, 25, T.dockEn, latin, 600, 14.5);
      fitLine(sub.meaning, 640, dy + 72, 1148, 21.5, T.dockZh, sans, 550, 14.5);
      g.textAlign = 'left';
    } else {
      const txt = sub?.text || '';
      font(24.5, sans, 500);
      let rows = wrap(txt, 1136, false);
      const fs = rows.length > 2 ? 20.5 : 24.5;
      if (fs !== 24.5) { font(fs, sans, 500); rows = wrap(txt, 1136, false); }
      g.textAlign = 'center';
      rows.forEach((s, n) => type(s, 640, rows.length === 1 ? dy + 56 : dy + 42 + n * 31, fs, T.dockText, sans, 500));
      g.textAlign = 'left';
    }
  }

  // Sleek gradient progress bar inside dock
  rounded(px, py, pw, 4, 2, T.progBg);
  if (ratio > 0) {
    const pg = g.createLinearGradient(px, py, px + pw * ratio, py);
    pg.addColorStop(0, T.progFrom);
    pg.addColorStop(1, T.progTo);
    rounded(px, py, Math.max(6, pw * ratio), 4, 2, pg);
  }
}

window.draw = function (frame, tl) {
  const c = tl.find(v => v.first <= frame && frame < v.first + v.frames) || tl.at(-1);
  const dtFrame = frame - c.first;
  const dt = dtFrame / 24.0;
  g.setTransform(3, 0, 0, 3, 0, 0);
  g.textAlign = 'left';

  bgMist();
  drawHeader(c);

  if (c.kind === 'cover') drawCover(c, dt);
  else if (c.kind === 'method') drawMethod(c, dt);
  else if (c.kind === 'context') drawContext(c, dt);
  else if (c.kind === 'q_read') drawQRead(c, dt);
  else if (c.kind === 'q_solve') drawQSolve(c, dt);
  else if (c.kind === 'q_answer') drawQAnswer(c, dt);
  else if (c.kind === 'summary') drawSummary(c, dt);
  else if (c.kind === 'fullread') drawFullRead(c, dt);

  const totalActive = tl.at(-1).first + tl.at(-1).frames - (tl.at(-1).silentHoldFrames || 0);
  drawSubtitleFooter(c, dt, Math.min(frame, totalActive - 1), totalActive);
};
