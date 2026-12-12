/* 2026 全国新课标Ⅰ卷 高考英语语法填空（第56—65题 · 大集）4K UHD Renderer */
'use strict';

const STEP_LABELS = ['① 读句译意', '② 审提示词', '③ 切主干推理', '④ 锁定答案', '⑤ 避坑口诀'];

function bgPaper() {
  rect(0, 0, 1280, 720, paper);
  g.fillStyle = grain;
  g.fillRect(0, 0, 1280, 720);
}

function drawHeader(c) {
  rect(54, 24, 6, 24, ember);
  type('高考英语  /  语法填空', 72, 43, 19, ink, sans, 700);

  if (c.q) {
    const startX = 362, chipW = 48, chipH = 29, gap = 8;
    for (let i = 0; i < 10; i++) {
      const qn = 56 + i;
      const x = startX + i * (chipW + gap);
      const isCur = qn === c.q;
      const isDone = qn < c.q;
      const bg = isCur ? ember : (isDone ? '#d4e6da' : '#e8e3d6');
      const fg = isCur ? '#ffffff' : (isDone ? '#21534b' : '#6c7e79');
      rounded(x, 22, chipW, chipH, 7, bg);
      g.textAlign = 'center';
      type(String(qn), x + chipW / 2, 42, 16, fg, sans, 700);
      g.textAlign = 'left';
    }
  } else {
    g.textAlign = 'center';
    const midLabel = c.kind === 'cover' ? '真题逐题精讲' : c.chapter;
    type(midLabel, 640, 43, 18, slate, sans, 650);
    g.textAlign = 'left';
  }

  g.textAlign = 'right';
  type('2026 全国新课标Ⅰ卷', 1226, 43, 19, slate, sans, 650);
  g.textAlign = 'left';
  line([[54, 65], [1226, 65]], '#a5b2aa', 1.2);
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
    font(fs * 0.78, sans, 700);
    return Math.max(82, g.measureText(String(tok.num)).width + 44);
  }
  if (tok.kind === 'blank_other') {
    return 56;
  }
  if (tok.kind === 'ans_cur') {
    font(fs, latin, 700);
    return g.measureText(tok.text).width + 18;
  }
  if (tok.kind === 'ans_prev') {
    font(fs, latin, 700);
    return g.measureText(tok.text).width + 14;
  }
  if (tok.kind === 'hint_cur' || tok.kind === 'hint_other') {
    font(fs * 0.92, latin, 600);
    return g.measureText(tok.text).width;
  }
  if (tok.kind === 'gloss') {
    font(fs * 0.80, sans, 500);
    return g.measureText(tok.text).width;
  }
  font(fs, latin, 550);
  return g.measureText(tok.text).width;
}

function layoutRichTokens(tokens, maxW, fs) {
  font(fs, latin, 550);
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
  const lh = Math.round(fs * 1.42);
  rows.forEach((row, rIdx) => {
    let cx = x;
    const cy = y + rIdx * lh;
    for (const item of row) {
      cx += item.gapBefore;
      const tok = item.tok;
      if (tok.kind === 'blank_cur') {
        const pulse = pulseBlank ? (0.55 + 0.45 * Math.sin(dt * 4.5)) : 0.8;
        rounded(cx, cy - fs * 0.86, item.w, fs * 1.12, 6, 'rgba(243,217,167,' + (0.52 + 0.28 * pulse).toFixed(2) + ')');
        rect(cx + 3, cy + 4, item.w - 6, 3, ember);
        g.textAlign = 'center';
        type(String(tok.num), cx + item.w / 2, cy - 1, fs * 0.78, ember, sans, 800);
        g.textAlign = 'left';
      } else if (tok.kind === 'blank_other') {
        rect(cx + 2, cy + 3, item.w - 4, 2.2, '#b0a998');
      } else if (tok.kind === 'ans_cur') {
        rounded(cx, cy - fs * 0.88, item.w, fs * 1.16, 6, '#f3d9a7');
        rect(cx + 4, cy + 5, item.w - 8, 3, ember);
        type(tok.text, cx + 9, cy, fs, ember, latin, 700);
      } else if (tok.kind === 'ans_prev') {
        rounded(cx, cy - fs * 0.86, item.w, fs * 1.12, 5, '#dce9df');
        type(tok.text, cx + 7, cy, fs, '#21534b', latin, 700);
      } else if (tok.kind === 'hint_cur') {
        type(tok.text, cx, cy, fs * 0.92, pine, latin, 700);
      } else if (tok.kind === 'hint_other') {
        type(tok.text, cx, cy, fs * 0.92, '#7d8a84', latin, 600);
      } else if (tok.kind === 'gloss') {
        type(tok.text, cx, cy, fs * 0.80, slate, sans, 500);
      } else {
        type(tok.text, cx, cy, fs, ink, latin, 550);
      }
      cx += item.w;
    }
  });
  return { rows: rows.length, fs, lh, endY: y + (rows.length - 1) * lh };
}

// ============================================================================
// SCREEN 1: COVER
// ============================================================================
function drawCover(c, dt) {
  rounded(92, 92, 1096, 466, 14, '#fcf9f2', '#ddd6c4', 1.5);
  rect(92, 92, 1096, 7, ember);

  const a1 = ease(dt / 0.55);
  g.save(); g.globalAlpha = a1;
  g.textAlign = 'center';
  rounded(470, 138, 340, 36, 18, '#e0e8de');
  type('高考英语真题 · 逐题通透精讲', 640, 162, 18, pine, sans, 700);

  type(c.heading, 640, 250, 52, ink, serif, 800);
  rect(596, 276, 88, 4, ember);
  type(c.subheading, 640, 336, 31, pine, sans, 700);

  // Feature badges row
  const badges = c.badges || [];
  const bw = 286, bgap = 22;
  const totalW = badges.length * bw + (badges.length - 1) * bgap;
  const startX = 640 - totalW / 2;
  badges.forEach((b, i) => {
    const bx = startX + i * (bw + bgap);
    rounded(bx, 384, bw, 46, 10, i === 1 ? '#f3e2bc' : '#eef3eb', i === 1 ? '#deb972' : '#cfdccb', 1.2);
    type(b, bx + bw / 2, 414, 18, i === 1 ? '#7d3616' : '#21534b', sans, 700);
  });

  type('先学考场做题总法  →  逐句精译切主干  →  十题复盘与全文带读', 640, 496, 20, slate, sans, 600);
  g.textAlign = 'left';
  g.restore();
}

// ============================================================================
// SCREEN 2: METHOD OVERVIEW (2x2 Progressive Decision Cards)
// ============================================================================
function drawMethod(c, dt) {
  type(c.heading, 54, 114, 34, ink, serif, 800);
  const cards = c.stepCards || [];
  const times = c.cardTimes || [0.5, 8.0, 18.0, 26.0];
  const coords = [
    { x: 54, y: 138, w: 574, h: 206, bg: '#f2eddf', bar: pine, badgeBg: '#dce8df', badgeFg: '#21534b' },
    { x: 652, y: 138, w: 574, h: 206, bg: '#f9eed5', bar: ember, badgeBg: '#f2d3a0', badgeFg: '#7c2f12' },
    { x: 54, y: 364, w: 574, h: 206, bg: '#e6ede2', bar: pine, badgeBg: '#cfe2d5', badgeFg: '#1f4f46' },
    { x: 652, y: 364, w: 574, h: 206, bg: '#f2eddf', bar: ember, badgeBg: '#f4dfd4', badgeFg: '#8d3618' },
  ];
  cards.forEach((sc, i) => {
    const spec = coords[i];
    const t0 = times[i] ?? 0;
    const active = dt >= t0;
    const isCurrent = active && (i === cards.length - 1 || dt < (times[i + 1] ?? 9999));
    const alpha = active ? (0.35 + 0.65 * ease((dt - t0) / 0.45)) : 0.24;
    g.save();
    g.globalAlpha = alpha;
    rounded(spec.x, spec.y, spec.w, spec.h, 10, spec.bg, isCurrent ? spec.bar : '#dad4c4', isCurrent ? 2.2 : 1.0);
    rect(spec.x, spec.y + 8, 6, spec.h - 16, spec.bar);
    pill(sc.badge, spec.x + 22, spec.y + 18, spec.badgeBg, spec.badgeFg, 16, 30);
    fitLine(sc.title, spec.x + 22, spec.y + 80, spec.w - 40, 22, ink, sans, 750, 17);
    textBlock(sc.body, spec.x + 22, spec.y + 116, spec.w - 42, 19, 28, '#2d4743', sans, 550);
    g.restore();
  });
}

// ============================================================================
// SCREEN 3: CONTEXT SENTENCE CARD (Non-blank transition sentences)
// ============================================================================
function drawContext(c, dt) {
  pill(c.paraLabel, 54, 78, '#e0e8de', pine, 16, 30);
  fitLine(c.heading, 54, 146, 1172, 31, ink, serif, 800, 22);

  // Top bilingual card
  rounded(54, 164, 1172, 194, 10, '#f2eddf', '#dcd5c3', 1.2);
  rect(54, 172, 6, 178, ember);
  type('原文原句与中文精译', 76, 194, 17, ember, sans, 700);
  let enFs = 26;
  font(enFs, latin, 600);
  let enLines = wrap(c.en, 1126, true);
  while (enLines.length > 3 && enFs > 20) { enFs -= 1; font(enFs, latin, 600); enLines = wrap(c.en, 1126, true); }
  enLines.forEach((l, i) => type(l, 76, 228 + i * (enFs + 8), enFs, ink, latin, 600));
  const zhStartY = 228 + enLines.length * (enFs + 8) + 8;
  textBlock(c.zh, 76, zhStartY, 1126, 21, 29, '#2e5149', sans, 600);

  // Bottom vocab + clue card
  rounded(54, 374, 1172, 198, 10, '#e6ede2', '#cddbcb', 1.2);
  rect(54, 382, 6, 182, pine);
  type('核心词汇与下文解题线索', 76, 405, 18, pine, sans, 700);
  (c.vocab || []).forEach(([w, m], idx) => {
    const vy = 438 + idx * 32;
    font(19, latin, 700);
    type(w, 76, vy, 19, '#19453e', latin, 700);
    const ww = g.measureText(w).width;
    fitLine('—  ' + m, 76 + ww + 12, vy, 1110 - ww - 12, 19, ink, sans, 550, 15);
  });
  rounded(74, 526, 1132, 34, 7, '#f3d9a7');
  fitLine('★ 语境线索：' + c.clue, 88, 549, 1104, 18, '#7a2f11', sans, 700, 14);
}

// ============================================================================
// SHARED TOP SENTENCE CARD + 5-STEP RIBBON FOR QUESTIONS
// ============================================================================
function drawQuestionTop(c, dt, showCurAnswer) {
  // Measure how many lines English + Chinese need so height adapts smoothly without clipping
  const tokens = tokenizeGrammarSentence(c.sentenceRaw, c.q, c.filledMap, showCurAnswer);
  let enFs = 24;
  let enRows = layoutRichTokens(tokens, 1128, enFs);
  while (enRows.length > 3 && enFs > 19) { enFs -= 1; enRows = layoutRichTokens(tokens, 1128, enFs); }
  const enLH = Math.round(enFs * 1.36);

  let zhFs = 19;
  font(zhFs, sans, 550);
  let zhRows = wrap(c.sentenceZh, 1128, false);
  if (zhRows.length > 2) { zhFs = 17.5; font(zhFs, sans, 550); zhRows = wrap(c.sentenceZh, 1128, false); }
  const zhLH = 24;

  const cardTop = 76;
  const enOffset = 64;
  const zhOffset = enOffset + (enRows.length - 1) * enLH + 28;
  const neededH = zhOffset + (zhRows.length - 1) * zhLH + 16;
  const cardH = Math.min(204, Math.max(138, neededH));

  rounded(54, cardTop, 1172, cardH, 10, '#fcf9f1', '#ddd6c4', 1.2);
  rect(54, cardTop + 8, 6, cardH - 16, ember);

  // Badges inside top of sentence card
  pill('第 ' + c.q + ' 题', 74, cardTop + 11, ember, '#ffffff', 16, 28);
  font(15, sans, 700);
  const tagW = g.measureText(c.tag).width + 24;
  rounded(1206 - tagW, cardTop + 11, tagW, 28, 6, '#e0e8de');
  type(c.tag, 1206 - tagW + 12, cardTop + 30, 15, pine, sans, 700);

  // Rich English sentence
  const enY = cardTop + enOffset;
  drawRichSentence(c.sentenceRaw, c.q, c.filledMap, showCurAnswer, 74, enY, 1128, 3, enFs, dt, !showCurAnswer);

  // Chinese translation right underneath
  const zhY = cardTop + zhOffset;
  zhRows.forEach((lineStr, i) => {
    type(lineStr, 74, zhY + i * zhLH, zhFs, '#32534b', sans, 550);
  });

  // 5-Step progress ribbon
  const ribY = cardTop + cardH + 10;
  const ribH = 30;
  const gap = 12;
  const stepW = (1172 - gap * 4) / 5;
  const activeSet = new Set(c.activeSteps || []);
  const maxActive = Math.max(...(c.activeSteps || [0]));
  STEP_LABELS.forEach((lbl, i) => {
    const sx = 54 + i * (stepW + gap);
    const isOn = activeSet.has(i);
    const isDone = !isOn && i < maxActive;
    const bg = isOn ? ember : (isDone ? '#d4e6da' : '#eae5d8');
    const fg = isOn ? '#ffffff' : (isDone ? '#21534b' : '#7a8a84');
    rounded(sx, ribY, stepW, ribH, 7, bg);
    g.textAlign = 'center';
    type(lbl, sx + stepW / 2, ribY + 21, 16, fg, sans, isOn ? 750 : 650);
    g.textAlign = 'left';
  });

  return ribY + ribH + 10;
}

// ============================================================================
// SCREEN 4A: QUESTION READ & HINT INSPECTION (q_read)
// ============================================================================
function drawQRead(c, dt) {
  const boardTop = drawQuestionTop(c, dt, false);
  const boardH = 574 - boardTop;

  // Left card: vocabulary & context meaning
  const leftW = 684;
  rounded(54, boardTop, leftW, boardH, 10, '#e6ede2', '#cddbcb', 1.2);
  rect(54, boardTop + 8, 6, boardH - 16, pine);
  type('核心词汇与句意抓手', 76, boardTop + 32, 20, pine, sans, 750);

  const vocabs = c.vocab || [];
  const itemGap = Math.min(62, Math.floor((boardH - 52) / Math.max(1, vocabs.length)));
  vocabs.forEach(([w, m], idx) => {
    const vy = boardTop + 64 + idx * itemGap;
    fitLine(w, 76, vy, leftW - 44, 20.5, '#16413a', latin, 700, 15.5);
    fitLine(m, 76, vy + 24, leftW - 44, 18.5, '#314944', sans, 550, 14.5);
  });

  // Right card: Hint word / No-hint decision card
  const rightX = 54 + leftW + 18;
  const rightW = 1226 - rightX;
  const hintAt = c.hintAt ?? 4.0;
  const shown = dt >= hintAt;
  const alpha = shown ? (0.3 + 0.7 * ease((dt - hintAt) / 0.45)) : 0.30;

  g.save();
  g.globalAlpha = alpha;
  const hasHint = Boolean(c.hintWord);
  rounded(rightX, boardTop, rightW, boardH, 10, hasHint ? '#f9eed5' : '#e4eef0', hasHint ? '#deb972' : '#b7cfd4', shown ? 2.0 : 1.2);
  rect(rightX, boardTop + 8, 6, boardH - 16, hasHint ? ember : pine);

  type('第二步 · 看空格后括号', rightX + 24, boardTop + 32, 19, hasHint ? ember : pine, sans, 750);
  if (hasHint) {
    g.textAlign = 'center';
    fitLine('(' + c.hintWord + ')', rightX + rightW / 2, boardTop + 92, rightW - 48, 42, ember, latin, 700, 26);
    g.textAlign = 'left';
  } else {
    g.textAlign = 'center';
    type('无提示词', rightX + rightW / 2, boardTop + 90, 36, pine, serif, 800);
    g.textAlign = 'left';
  }
  pill(c.hintPos, rightX + 24, boardTop + 112, hasHint ? '#f2d3a0' : '#cbe0e4', hasHint ? '#7a2f11' : '#1b4b53', 16.5, 30);
  textBlock(c.hintMean, rightX + 24, boardTop + 166, rightW - 46, 18.5, 26, ink, sans, 550);
  g.restore();
}

// ============================================================================
// SCREEN 4B: QUESTION SOLVE (3 Progressive Reasoning Steps + Trap Warning)
// ============================================================================
function drawQSolve(c, dt) {
  const boardTop = drawQuestionTop(c, dt, false);
  const availH = 574 - boardTop;
  const trapH = 54;
  const stepGap = 7;
  const stepH = Math.floor((availH - trapH - stepGap * 3) / 3);

  const steps = c.steps || [];
  const times = c.stepTimes || [0.4, 5.0, 10.0];
  steps.forEach(([title, desc], idx) => {
    const sy = boardTop + idx * (stepH + stepGap);
    const t0 = times[idx] ?? 0;
    const visible = dt >= t0;
    const isCur = visible && (idx === steps.length - 1 || dt < (times[idx + 1] ?? 9999));
    const alpha = visible ? (0.35 + 0.65 * ease((dt - t0) / 0.38)) : 0.16;

    g.save();
    g.globalAlpha = alpha;
    rounded(54, sy, 1172, stepH, 9, isCur ? '#f7e5bc' : '#f1eee4', isCur ? ember : '#dcd7c7', isCur ? 1.8 : 1.0);
    if (isCur) rect(54, sy + 6, 5, stepH - 12, ember);

    // Vertically centered number circle
    const cY = sy + Math.round((stepH - 28) / 2);
    rounded(72, cY, 28, 28, 14, isCur ? ember : pine);
    g.textAlign = 'center';
    type(String(idx + 1), 86, cY + 20, 17, '#ffffff', sans, 800);
    g.textAlign = 'left';

    const titleY = sy + Math.round(stepH * 0.40);
    const descY = sy + Math.round(stepH * 0.80);
    fitLine(title, 112, titleY, 1094, 19.5, isCur ? '#7d2f12' : pine, sans, 750, 15.5);
    fitLine(desc, 112, descY, 1094, 18, ink, sans, 550, 14);
    g.restore();
  });

  // Trap warning banner
  const trapY = boardTop + 3 * (stepH + stepGap);
  const trapT = c.trapTime ?? 12.0;
  const trapVis = dt >= trapT;
  const trapA = trapVis ? (0.35 + 0.65 * ease((dt - trapT) / 0.40)) : 0.18;
  g.save();
  g.globalAlpha = trapA;
  rounded(54, trapY, 1172, trapH, 9, '#fae6de', '#e2a38b', trapVis ? 1.8 : 1.0);
  rect(54, trapY + 6, 6, trapH - 12, ember);
  const pw = pill('避坑提醒', 72, trapY + 13, ember, '#ffffff', 16, 28);
  fitLine(c.trap, 72 + pw + 14, trapY + 33, 1172 - pw - 50, 18, '#6e230d', sans, 650, 14);
  g.restore();
}

// ============================================================================
// SCREEN 4C: QUESTION ANSWER LOCK + SPELLING CHECK + GOLDEN MNEMONIC
// ============================================================================
function drawQAnswer(c, dt) {
  const showAns = dt >= (c.answerAt ?? 0.5);
  const boardTop = drawQuestionTop(c, dt, showAns);
  const availH = 574 - boardTop;
  const topRowH = Math.min(124, Math.floor(availH * 0.47));
  const botRowY = boardTop + topRowH + 14;
  const botRowH = 574 - botRowY;

  // Top-left: Glowing Answer Lock Box
  const ansA = showAns ? (0.35 + 0.65 * ease((dt - (c.answerAt ?? 0.5)) / 0.35)) : 0.25;
  g.save();
  g.globalAlpha = ansA;
  rounded(54, boardTop, 428, topRowH, 10, '#f4dba5', ember, 2.2);
  rect(54, boardTop + 8, 6, topRowH - 16, ember);
  type('第 ' + c.q + ' 题 · 标准答案', 76, boardTop + 32, 18, '#7c2f12', sans, 750);
  g.textAlign = 'center';
  fitLine(c.answerText, 54 + 214, boardTop + topRowH - 28, 384, 44, ember, latin, 700, 26);
  g.textAlign = 'left';
  g.restore();

  // Top-right: Spelling / Capitalization verification card
  rounded(500, boardTop, 726, topRowH, 10, '#f2eddf', '#dad3c1', 1.2);
  rect(500, boardTop + 8, 6, topRowH - 16, pine);
  type('拼写与阅卷细节核查', 522, boardTop + 32, 19, pine, sans, 750);
  textBlock(c.spellingNote, 522, boardTop + 66, 684, 20, 29, ink, sans, 600);

  // Bottom: Golden Exam Mnemonic Card
  const mnAt = c.mnemonicAt ?? 6.0;
  const mnVis = dt >= mnAt;
  const mnA = mnVis ? (0.35 + 0.65 * ease((dt - mnAt) / 0.40)) : 0.28;
  g.save();
  g.globalAlpha = mnA;
  rounded(54, botRowY, 1172, botRowH, 10, '#e6ede2', mnVis ? pine : '#cddbcb', mnVis ? 2.0 : 1.2);
  rect(54, botRowY + 8, 6, botRowH - 16, pine);
  pill('★ 考场秒杀口诀', 76, botRowY + 18, pine, '#ffffff', 17, 30);
  textBlock(c.mnemonic, 76, botRowY + 78, 1126, 25, 36, ink, serif, 750);
  g.restore();
}

// ============================================================================
// SCREEN 5: 10-QUESTION SUMMARY & 7+3 EXAM BLUEPRINT
// ============================================================================
function drawSummary(c, dt) {
  type(c.heading, 54, 110, 31, ink, serif, 800);
  const rows = c.rows || [];

  // Left 2-column 10-answer grid (generous row height & vertical spacing)
  const colW = 406, colGap = 16, rowH = 78, rowGap = 10;
  rows.forEach(([qn, ans, tag, desc], idx) => {
    const col = idx < 5 ? 0 : 1;
    const r = idx % 5;
    const x = 54 + col * (colW + colGap);
    const y = 132 + r * (rowH + rowGap);
    const isHint = tag.startsWith('有词');
    rounded(x, y, colW, rowH, 8, '#fcf9f2', '#ddd6c4', 1.1);
    rect(x, y + 6, 5, rowH - 12, isHint ? ember : pine);

    // Question number + bold answer
    type(String(qn), x + 16, y + 34, 23, ember, sans, 800);
    fitLine(ans, x + 56, y + 34, 198, 23, ink, latin, 700, 17);

    // Small tag pill on top right
    font(13, sans, 700);
    const tw = g.measureText(tag).width + 16;
    rounded(x + colW - tw - 10, y + 11, tw, 24, 5, isHint ? '#f6e1b8' : '#d8e9e0');
    type(tag, x + colW - tw - 2, y + 28, 13, isHint ? '#7b3112' : '#1f4f46', sans, 700);

    // Concise grammar note
    fitLine(desc, x + 16, y + 63, colW - 28, 15.5, slate, sans, 550, 13);
  });

  // Right Exam Blueprint & Score-Saving Checklist
  const rx = 898, rw = 328, ry = 132, rh = 430;
  rounded(rx, ry, rw, rh, 10, '#e6ede2', '#cddbcb', 1.3);
  rect(rx, ry, rw, 6, pine);
  type('高考“7+3”命题密码', rx + 20, ry + 38, 21, pine, serif, 800);

  // Breakdown bars
  rounded(rx + 18, ry + 56, rw - 36, 86, 8, '#f9eed5');
  type('有提示词 · 7 题', rx + 30, ry + 84, 18, ember, sans, 750);
  textBlock('动词 4 题（56/59/62/64）\n名词 1 题（60）· 形容词 2 题（57/65）', rx + 30, ry + 110, rw - 56, 15, 22, ink, sans, 550);

  rounded(rx + 18, ry + 154, rw - 36, 76, 8, '#dce9df');
  type('无提示词 · 3 题', rx + 30, ry + 182, 18, pine, sans, 750);
  textBlock('冠词 1（58）· 介词 1（61）\n定语从句 1（63）', rx + 30, ry + 208, rw - 56, 15, 22, ink, sans, 550);

  // Final check checklist
  type('交卷前 4 处必查', rx + 20, ry + 264, 19, ember, sans, 750);
  const checks = [
    '56. held — 不规则过去分词',
    '57. frequency — 去 t 变 cy',
    '60. necessities — 改 y 变 i 加 es',
    '62. Drawn — 句首必须大写！',
  ];
  checks.forEach((chk, i) => {
    rounded(rx + 18, ry + 280 + i * 35, rw - 36, 29, 6, '#fcf9f2');
    fitLine(chk, rx + 28, ry + 300 + i * 35, rw - 56, 15.5, ink, sans, 650, 13.5);
  });
}

// ============================================================================
// SCREEN 6: FULL-PASSAGE BILINGUAL READ-THROUGH (Active Sentence Highlight)
// ============================================================================
function drawFullRead(c, dt) {
  const paraData = window.FULL_PARAGRAPHS[c.paraIdx];
  pill('全文带答案沉浸精读', 54, 78, pine, '#ffffff', 16, 30);
  type(paraData.title, 240, 100, 24, ink, serif, 800);

  // Determine active sentence index from sentTimes / sentEnds
  const sTimes = c.sentTimes || [];
  let activeIdx = -1;
  for (let i = 0; i < sTimes.length; i++) {
    if (dt >= sTimes[i] - 0.08) activeIdx = i;
  }

  const cardY = 122, cardH = 450;
  rounded(54, cardY, 1172, cardH, 12, '#fcf9f2', '#dad3c1', 1.3);
  rect(54, cardY + 10, 6, cardH - 20, pine);

  // Render each sentence stacked cleanly with auto-fit font size
  const sents = paraData.sentences;
  let fs = sents.length >= 5 ? 23 : 27;
  let blocks = [];
  function measureBlocks(size) {
    const lh = Math.round(size * 1.48);
    let total = 0;
    const out = sents.map(([enText, zhText, ansList]) => {
      font(size, latin, 550);
      const lines = wrap(enText, 1116, true);
      total += lines.length * lh + 16;
      return { enText, ansList, lines, lh };
    });
    return { out, total };
  }
  let res = measureBlocks(fs);
  while (res.total > cardH - 44 && fs > 18) { fs -= 1; res = measureBlocks(fs); }
  blocks = res.out;

  let curY = cardY + 26 + Math.max(0, Math.floor((cardH - 44 - res.total) / 2));
  blocks.forEach((blk, sIdx) => {
    const isAct = (activeIdx === -1) ? true : (sIdx === activeIdx);
    const colText = isAct ? ink : '#909c97';
    const colAns = isAct ? ember : '#c38b78';
    const blockPxH = blk.lines.length * blk.lh;

    if (sIdx === activeIdx) {
      rounded(70, curY - 4, 1140, blockPxH + 6, 8, '#f5ebd1');
      rect(70, curY, 4, blockPxH - 2, ember);
    }

    blk.lines.forEach((lineStr, lIdx) => {
      const ly = curY + lIdx * blk.lh + fs;
      // Draw line word-by-word to bold/highlight exact answer tokens
      const words = lineStr.split(' ');
      let wx = 84;
      font(fs, latin, isAct ? 600 : 500);
      const spW = g.measureText(' ').width;
      // Check multi-word answer 'to be held' directly on line
      if (blk.ansList.includes('to be held') && lineStr.includes('to be held')) {
        const idxT = lineStr.indexOf('to be held');
        const pre = lineStr.slice(0, idxT);
        const mid = 'to be held';
        const post = lineStr.slice(idxT + mid.length);
        type(pre, wx, ly, fs, colText, latin, isAct ? 600 : 500);
        wx += g.measureText(pre).width;
        font(fs, latin, 700);
        const mw = g.measureText(mid).width;
        if (isAct) rounded(wx - 3, ly - fs * 0.85, mw + 6, fs * 1.12, 4, '#f3d18d');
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
          if (hit && isAct) rounded(wx - 3, ly - fs * 0.85, ww + 6, fs * 1.12, 4, '#f3d18d');
          type(w, wx, ly, fs, hit ? colAns : colText, latin, hit ? 700 : (isAct ? 600 : 500));
          wx += ww + spW;
        });
      }
    });
    curY += blockPxH + 16;
  });
}

// ============================================================================
// SUBTITLE FOOTER BAR (y = 586 .. 720, deep teal ink #142f34)
// ============================================================================
function drawSubtitleFooter(c, localSec, frame, totalActive) {
  rect(0, 586, 1280, 134, ink);

  // Silent lead-in on cover: show clean progress bar only
  if (c.kind === 'cover' && localSec < (c.captions[0]?.at ?? 1.45)) {
    g.textAlign = 'center';
    type('准备开始 · 2026 全国新课标Ⅰ卷语法填空全篇精讲', 640, 650, 22, '#c8d6d1', sans, 500);
    g.textAlign = 'left';
    rect(54, 696, 1172, 2.5, '#466161');
    rect(54, 695, 1172 * (frame + 1) / totalActive, 3.5, '#e3b06d');
    return;
  }

  const sub = c.captions.filter(v => v.at <= localSec).at(-1) || c.captions[0];
  if (sub?.fullread) {
    // Fullread mode: big centered Chinese translation matching Aiden's active English sentence above
    g.textAlign = 'center';
    type('Aiden 全文带读 · 同步中文译文', 640, 616, 15, '#e3b06d', sans, 700);
    font(24, sans, 550);
    let rows = wrap(sub.text, 1140, false);
    const fs = rows.length > 2 ? 20 : 24;
    if (fs !== 24) { font(fs, sans, 550); rows = wrap(sub.text, 1140, false); }
    rows.forEach((s, n) => type(s, 640, rows.length === 1 ? 660 : 647 + n * 31, fs, '#fff8ea', sans, 550));
    g.textAlign = 'left';
  } else if (sub?.meaning) {
    // Bilingual Aiden subtitle: crisp English on top + Chinese translation right underneath
    g.textAlign = 'center';
    fitLine(sub.text, 640, 628, 1164, 27, '#fff7e3', latin, 600, 17);
    fitLine(sub.meaning, 640, 670, 1164, 23, '#d7e7d4', sans, 550, 16);
    g.textAlign = 'left';
  } else {
    const txt = sub?.text || '';
    font(25, sans, 500);
    let rows = wrap(txt, 1140, false);
    const fs = rows.length > 2 ? 21 : 25;
    if (fs !== 25) { font(fs, sans, 500); rows = wrap(txt, 1140, false); }
    g.textAlign = 'center';
    rows.forEach((s, n) => type(s, 640, rows.length === 1 ? 652 : 636 + n * 34, fs, '#fff7e9', sans, 500));
    g.textAlign = 'left';
  }

  rect(54, 696, 1172, 2.5, '#466161');
  rect(54, 695, 1172 * (frame + 1) / totalActive, 3.5, '#e3b06d');
}

window.draw = function (frame, tl) {
  const c = tl.find(v => v.first <= frame && frame < v.first + v.frames) || tl.at(-1);
  const dtFrame = frame - c.first;
  const dt = dtFrame / 24.0;
  g.setTransform(3, 0, 0, 3, 0, 0);
  g.textAlign = 'left';

  bgPaper();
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
