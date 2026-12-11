"""Build the four student PDFs for a named Cambridge Academic Writing task."""
import argparse
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unicodedata

import fitz
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('WRITING_SOURCE_ROOT', HERE.parents[2])).resolve()
FILM = ROOT / '雅思/学术写作/精读视频/定稿精读'
sys.path.insert(0, str(FILM))
from edition import IDS, RULES, check_lesson, read, require, sources
from video_pdf import build_video_pdf
from question_chart import embed as embed_question_chart

spec = importlib.util.spec_from_file_location('assessments', ROOT/'雅思/学术写作/范文/逐篇精评/制作精评.py')
assess = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assess)

from catalog import FILES, EDITION_FILES, revised_files, student_folder
from planning import load_plan

CSS = (HERE/'handouts.css').read_text()
e = html.escape


def artifact_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def label(row):
    return f"剑桥雅思 {row['book']} · Test {row['test']} · Writing Task {row['task']}"


def zh(sentence):
    return ''.join(part['zh'] for part in sentence['parts'])


def header(row, name):
    return f'<header><div class="nameplate">{e(label(row))}</div><h1>{e(name)}</h1><p class="topic">{e(row["title"])}</p></header>'


def prompt(row, script):
    rule, translated, minutes, minimum = RULES[row['task']]
    return (f'<section class="prompt"><p class="en" lang="en">{e(row["question"])}</p>'
            f'<p>{e(script["question_zh"])}</p><p class="en" lang="en">{e(rule)}</p>'
            f'<p>{e(translated)}</p><p class="note">建议用时 {minutes} 分钟　·　至少 {minimum} 词</p></section>')


def bilingual(script, new_page):
    blocks = []
    for i, group in enumerate(script['paragraphs'], 1):
        blocks.append(f'<section class="pair"><h3>第 {i} 段</h3><p class="en" lang="en">'
                      + e(' '.join(s['en'] for s in group)) + '</p><p>' + e(''.join(zh(s) for s in group)) + '</p></section>')
    page = ' class="page"' if new_page else ''
    return f'<section{page}><h2>范文与中文对照</h2>' + ''.join(blocks) + '</section>'


def body_unit(i, j, s):
    return (f'<h3>第 {i} 段 · 第 {j} 句</h3><div class="original"><p lang="en" class="en">{e(s["en"])}</p>'
            f'<p>{e(zh(s))}</p></div>')


def checked_data(key, script, folder):
    src = read(HERE/folder/f'{key}.json')
    require(src['id'] == key and
            [[x['en'] for x in gp] for gp in src['paragraphs']] ==
            [[x['en'] for x in gp] for gp in script['paragraphs']], (key, folder, 'sentence text, order or count'))
    return src['paragraphs']


def writing(row, script):
    key = row['id']
    plan = read(HERE/'写作教学'/f'{row["book"]}.json')[key]
    patterns = checked_data(key, script, '句式示例')
    require(3 <= len(plan['steps']) <= 5 and list(map(len, plan['sentences'])) ==
            list(map(len, script['paragraphs'])), (key, 'teaching sequence'))
    has_chart = row['task'] == 1
    parts = [header(row, '分步写作讲义'), prompt(row, script)]
    if has_chart:
        parts.append('<p class="note">原题图</p>')
    parts.append(('<h2 class="page">' if has_chart else '<h2>')+'从审题到落笔</h2><ol>')
    parts.extend('<li>' + e(step) + '</li>' for step in plan['steps'])
    parts.extend(['</ol>', bilingual(script, not has_chart), '<section class="page"><h2>跟着范文逐句写</h2>'])
    expected = list(plan['steps'])
    for i, group in enumerate(script['paragraphs']):
        for j, s in enumerate(group):
            teach = plan['sentences'][i][j]
            p = patterns[i][j]
            expected.extend([s['en'], zh(s), teach, p['pattern'], p['use'], p['example'], p['zh']])
            require(all(isinstance(v, str) and v.strip() for v in expected[-7:]) and
                    p['example'].casefold() != s['en'].casefold(), (key, i, j, 'incomplete teaching example'))
            source = str(p.get('from') or '').strip()
            parts.append('<section class="lesson keep">' + body_unit(i + 1, j + 1, s) +
                         '<h4>这一句怎样写</h4><p>' + e(teach) + '</p><div class="usage"><b>' +
                         e(p['pattern']) + '</b><p>' + e(p['use']) + '</p></div><div class="example">' +
                         '<b>同句式例句</b>' + (f'　<span class="loc">{e(source)}</span>' if source else '') +
                         '<p class="en" lang="en">' + e(p['example']) + '</p><p>' + e(p['zh']) + '</p></div></section>')
    return ''.join(parts) + '</section>', expected


def grammar(row, script):
    key = row['id']
    data = checked_data(key, script, '句法数据')
    parts = [header(row, '逐句语法分析'), bilingual(script, False),
             '<section class="page"><h2>按分句拆解</h2>']
    expected = []
    for i, group in enumerate(script['paragraphs']):
        for j, s in enumerate(group):
            unit = data[i][j]
            require(unit['clauses'] and unit['details'], (key, i, j, 'missing syntax'))
            expected.extend([s['en'], zh(s)])
            parts.append('<section class="lesson"><div class="keep">' + body_unit(i + 1, j + 1, s) + '</div>')
            parts.append('<table class="struct"><thead><tr><th>分句与作用</th><th>主语</th><th>谓语</th><th>时态、语态或形式</th></tr></thead><tbody>')
            for clause in unit['clauses']:
                entries = [clause[n] for n in ('role', 'subject', 'predicate', 'tense')]
                require(all(v.strip() for v in entries), (key, i, j, clause))
                expected.extend(entries)
                parts.append('<tr>' + ''.join('<td>' + e(v) + '</td>' for v in entries) + '</tr>')
            parts.append('</tbody></table>')
            for role, phrase, use in unit['details']:
                require(phrase and role and use, (key, i, j, role, phrase))
                expected.extend([phrase, use])
                parts.append(f'<p class="detail"><b>{e(role)}</b>　<q lang="en">{e(phrase)}</q>　{e(use)}</p>')
            parts.append('</section>')
    return ''.join(parts) + '</section>', expected


def planning(row, script):
    plan = load_plan(row['id'],script)
    text = [header(row,'构思步骤讲义'), prompt(row,script)]
    if row['task']==1:
        text.append('<p class="note">原题图</p><h2 class="page">从题意出发</h2>')
    else:
        text.append('<h2>从题意出发</h2>')
    text.extend(['<h3>空白答卷上，先确定什么？</h3><p>',e(plan['read']),'</p>',
                 '<h3>哪些材料值得写，怎样取舍？</h3><p>',e(plan['choose']),'</p>',
                 '<h2>先把全文的顺序想清楚</h2><ol class="roadmap">'])
    expected = [plan['read'],plan['choose']]
    for g in plan['paragraphs']:
        text.extend(['<li>',e(g['aim']),'</li>'])
        expected.append(g['aim'])
    text.append('</ol>')
    for i,(group,reasoning) in enumerate(zip(script['paragraphs'],plan['paragraphs'],strict=True),1):
        text.extend([f'<section class="page"><h2>逐句构思 · 第 {i} 段</h2>',
                     '<p class="why-paragraph">',e(reasoning['turn']),'</p>'])
        expected.append(reasoning['turn'])
        for j,(s,(ask,why)) in enumerate(zip(group,reasoning['sentences'],strict=True),1):
            text.extend([f'<section class="lesson keep decision"><p class="loc">第 {i} 段 · 第 {j} 句</p>',
                         '<h3>',e(ask),'</h3><p>',e(why),'</p>',
                         '<div class="original"><b class="loc">这样落笔</b><p class="en" lang="en">',
                         e(s['en']),'</p><p>',e(zh(s)),'</p></div></section>'])
            expected.extend([ask,why,s['en'],zh(s)])
        text.append('</section>')
    text.append(bilingual(script,True))
    return ''.join(text),expected


# Retain the grammatical and argumentative evidence, phrased for a reader opening the final model.
CURRENT = {
    ('20-2-2','T4'): '这个让步明确限定了假期分散所能带来的好处。暑期项目若要求预付，连续六周的费用可能挤在一个工资周期；假期分散以后，家长可以在几个发薪日分别付款。这里解释的是支付压力。',
    ('19-3-2','L1'): '句中权衡的是现在购买其他物品与等待更久才能买电脑。waiting longer for 准确表达储蓄所需的额外时间。',
    ('18-3-2','T3'): '入学人数下降威胁学校的存续，家庭为稳定就学而迁走，在校生又进一步减少。这条因果链在学校仍然营业时就能发生，关校是段末推导出的风险。',
    ('17-3-1','C3'): '衣服与鞋作为图中的一个类别独立成句，紧接着的 Personal goods 另起一项。句子的边界与统计类别对应，两个项目的归属清晰。',
    ('16-2-1','T2'): '图中可以确认收割机后方有接住甘蔗的容器，container 准确交代这一可见部件。后文对照编号依次写出过滤和离心分离，设备与步骤均有图示依据。',
}


def cite(script, quote):
    places = []
    for i, gp in enumerate(script['paragraphs'], 1):
        texts = [s['en'] for s in gp]
        full = ' '.join(texts)
        start = full.find(quote)
        if start < 0:
            continue
        end = start + len(quote)
        offset = 0
        matches = []
        for j, t in enumerate(texts, 1):
            if offset < end and offset + len(t) > start:
                matches.append(j)
            offset += len(t) + 1
        short = str(matches[0]) if len(matches) == 1 else f'{matches[0]}–{matches[-1]}'
        places.append(f'第 {i} 段第 {short} 句')
    require(places, ('missing quotation', quote))
    return '、'.join(places)


def evidence(script, quote, why):
    return (f'<div class="evidence"><div class="loc">{e(cite(script, quote))}</div>'
            f'<p class="en" lang="en">{e(quote)}</p><p>{e(why)}</p></div>')


def assessment(row, script):
    key = row['id']
    peer = row['independent']
    scores = [p['band'] for p in row['primary']]
    require(row['sha256'] == peer['sha256'] and scores == peer['bands'] and not peer['unresolved'],
            (key, 'score not corroborated for this manuscript'))
    names = assess.key_names(row)
    desc = assess.rubric(row['task'])
    require(set(desc) == set(peer['clauses']), (key, 'incomplete descriptor evidence'))
    parts = [header(row, '范文评分报告'), prompt(row, script), '<h2>整篇评定</h2>',
             '<p>依据 IELTS Academic Writing 公开评分描述作教学估分。四项各占本篇评分的四分之一。</p>',
             f'<p>本篇教学估分　<strong class="rating">{sum(scores)/4:g} / 9</strong></p>',
             '<table class="marks"><thead><tr><th>评分项</th><th>英文名称</th><th>教学估分</th></tr></thead><tbody>']
    for (cn, en), band in zip(names, scores, strict=True):
        parts.append(f'<tr><td>{e(cn)}</td><td>{e(en)}</td><td>{band} / 9</td></tr>')
    parts.append('</tbody></table><h3>' + ('与题图逐项对照' if row['task'] == 1 else '论点与题目要求') + '</h3>')
    expected = list(row['task_checks'])
    parts.extend('<p>' + e(x) + '</p>' for x in row['task_checks'])
    parts.append(f'<p class="note"><a href="{e(assess.OFFICIAL)}">IELTS 官方写作评分描述</a>　·　'
                 f'<a href="{e(assess.WEIGHTS)}">IELTS 官方分数说明</a></p>')
    for k, ((cn, en), prefix, primary) in enumerate(zip(names, 'TCLG', row['primary'], strict=True)):
        parts.append(f'<section class="page"><h2>{e(cn)}　{scores[k]} / 9</h2><p class="sc">{e(en)}</p>'
                     + evidence(script, primary['quote'], primary['why']))
        expected.extend([primary['quote'], primary['why']])
        for code, meaning in desc.items():
            if not code.startswith(prefix):
                continue
            quote, original_why = peer['clauses'][code]
            why = CURRENT.get((key, code), original_why)
            parts.append('<div class="keep"><h3>' + e(meaning) + '</h3>' + evidence(script, quote, why) + '</div>')
            expected.extend([meaning, quote, why])
        parts.append('</section>')
    return ''.join(parts), expected


def clean(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text).replace('\u00ad', '').replace('\u200b', '')
                  .translate(str.maketrans({'‘':"'", '’':"'", '“':'"', '”':'"', '−':'-'})))


def print_pdf(page, path, name, row, body, expected):
    title = row['title'] + ' · ' + name
    page.set_content(f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>{e(title)}</title>'
                     f'<style>{CSS}</style></head><body>{body}</body></html>', wait_until='load')
    page.evaluate('document.fonts.ready')
    footer = ('<div style="width:100%;margin:0 17mm;font:8px Arial,sans-serif;color:#566d73;'
              'display:flex;justify-content:space-between;border-top:1px solid #c8d8d8;padding-top:4px">'
              f'<span>CAMBRIDGE IELTS {row["book"]}　/　TEST {row["test"]}　/　TASK {row["task"]}</span>'
              '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')
    page.pdf(path=path, prefer_css_page_size=True, print_background=True, display_header_footer=True,
             header_template='<span></span>', footer_template=footer, tagged=True, outline=True)
    with fitz.open(path) as doc:
        text_pages = []
        for pg in doc:
            # Re-check the ink in the PDF and remove the running footer from content comparisons.
            words = pg.get_text('words')
            require(len(words) > 6 and all(-.75 <= w[0] and -.75 <= w[1] and
                    w[2] <= pg.rect.width + .75 and w[3] <= pg.rect.height + .75 for w in words),
                    (row['id'], name, pg.number + 1, 'blank page or ink outside page'))
            text_pages.append(pg.get_text(clip=fitz.Rect(0,0,pg.rect.width,pg.rect.height-35)))
        lines = clean(''.join(text_pages))
        require(clean(row['title']) in lines and clean(name) in lines, (row['id'], name, 'PDF identity'))
        for snippet in expected:
            require(clean(snippet) in lines, (row['id'], name, 'missing PDF text', snippet))
        return len(doc)


def build_one(row, out, scratch, only):
    key = row['id']
    script, proof = check_lesson(key, row)
    dest = out/student_folder(row)
    dest.mkdir(parents=True, exist_ok=True)
    pages = {}
    chart_receipts = {}
    if '1' in only:
        pages[FILES[0]] = build_video_pdf(row, dest/FILES[0], scratch)
    if any(n in only for n in '2345'):
        with sync_playwright() as api:
            exe = os.environ.get('CHROMIUM') or shutil.which('google-chrome') or shutil.which('chromium')
            browser = api.chromium.launch(executable_path=exe, args=['--disable-dev-shm-usage','--no-sandbox'])
            page = browser.new_page()
            for index, factory in enumerate((writing, grammar, assessment, planning), 1):
                if str(index + 1) not in only:
                    continue
                filename = EDITION_FILES[index]
                name = filename[3:-4]
                body, expected = factory(row, script)
                pages[filename] = print_pdf(page, dest/filename, name, row, body, expected)
                if row['task'] == 1 and factory in (writing, planning):
                    heading = '从题意出发' if factory is planning else '从审题到落笔'
                    chart_receipts[filename] = embed_question_chart(page, dest/filename, row, heading)
            browser.close()
    result = dict(id=key, folder=dest.name, manuscript_sha256=row['sha256'], display_sha256=proof['reviewed_sha256'],
                sentences=proof['sentences'], parts=proof['parts'],
                files={f:dict(pages=n, bytes=(dest/f).stat().st_size, sha256=artifact_sha(dest/f)) for f,n in pages.items()})
    for filename, receipt in chart_receipts.items():
        result['files'][filename]['chart'] = receipt
    return result


def main():
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--book', type=int)
    group.add_argument('--id')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--receipt', type=Path, required=True)
    ap.add_argument('--only', default='1234', choices=['1234','12345','1','2','3','4','5','25','234','2345','update'])
    args = ap.parse_args()
    rows = sources()
    which = [k for k in IDS if (k == args.id if args.id else rows[k]['book'] == args.book)]
    require(len(which) == (1 if args.id else 8), 'unknown book or essay')
    args.out.mkdir(parents=True, exist_ok=True)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as tmp:
        for key in which:
            only = ''.join(str(int(n[:2])) for n in revised_files(key)) if args.only=='update' else args.only
            results.append(build_one(rows[key], args.out, Path(tmp), only))
            print(key, {n:i['pages'] for n,i in results[-1]['files'].items()}, flush=True)
    args.receipt.write_text(json.dumps(results,ensure_ascii=False,indent=2) + '\n')


if __name__ == '__main__':
    main()
