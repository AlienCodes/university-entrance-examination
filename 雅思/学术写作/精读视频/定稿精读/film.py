"""Film a signed bilingual lesson using the two approved graduate-exam layouts and Aiden."""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from edition import HERE, RULES, check_lesson, lexicon_spans, require, sha, verify

ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))


def screens(row, script):
    sys.path.insert(0, str(ROOT/'专八/tools'))
    import make_video as theme
    task = row['task']
    theme.PJ = dict(theme.PROJECTS['考研作文' if task == 1 else '考研'],
                    tag=f'IELTS · ACADEMIC WRITING · TASK {task}', top='IELTS WRITING', badge=r'雅思\A精读')
    theme.set_style('2' if task == 1 else '1')
    theme.POS = re.compile(r'^((?:[a-z]+\.|搭配|短语))\s+(.*)$')
    groups = [s for group in script['paragraphs'] for s in group]
    metadata = dict(id=row['id'], title=row['title'], paper=f"剑桥雅思 {row['book']} · Test {row['test']}",
                    passage=f'Writing Task {task}', genre='小作文' if task == 1 else '大作文',
                    words=len(re.findall(r"\b[\w]+(?:[’'–-][\w]+)*\b", ' '.join(row['en']))))
    cards = [('cover', theme.title_slide(metadata), metadata), ('prompt', prompt(theme, metadata, row, script), row)]
    for k, s in enumerate(groups, 1):
        sentence = dict(en=s['en'], zh=''.join(p['zh'] for p in s['parts']), w=[])
        offset = 0
        pages = []
        for i, part in enumerate(s['parts'], 1):
            end = offset + len(part['en'])
            for a, b, term, pos, meaning in lexicon_spans(part):
                phrase = pos in ('短语', '搭配', 'phr.')
                sentence['w'].append(dict(h=term, t='phr' if phrase or ' ' in term else 'word',
                                          m=pos + ' ' + meaning, sp=[[offset+a, offset+b]]))
            label = f' · PART {i}/{len(s["parts"])}' if len(s['parts']) > 1 else ''
            pages.append((part, (offset, end, part['zh'], label)))
            offset = end + 1
        for part, bounds in pages:
            cards.append(('body', theme.sentence_slide(metadata, sentence, k, len(groups), bounds),
                          dict(part=part, sentence=k, offset=bounds[0])))
    return theme, cards


def prompt(theme, meta, row, script):
    escape = html.escape
    rule, translation, minutes, length = RULES[row['task']]
    chart = f'<figure><img src="{row["chart"].as_uri()}" alt="{escape(row["title"])}"></figure>' if 'chart' in row else ''
    en = (f'You should spend about {minutes} minutes on this task.', row['question'], rule, f'Write at least {length} words.')
    zh = (f'建议用时约{minutes}分钟。', script['question_zh'], translation, f'至少写{length}词。')
    def paragraphs(lines, lang):
        return f'<div lang="{lang}">' + ''.join(f'<p>{escape(line)}</p>' for line in lines) + '</div>'
    style = """<style>
    .question{position:absolute;left:5%;right:5%;top:14%;bottom:6%;display:grid;gap:2%;padding:38px 46px;
      border-radius:12px;background:#fffefa;color:#203534;box-shadow:0 3px 15px #46391d19;align-items:center}
    .question.chart{grid-template-columns:43% 55%}.question.plain{grid-template-columns:1fr 1fr;gap:4%}
    .question .copy{display:flex;flex-direction:column;gap:26px}.question.plain .copy{display:contents}
    .question p{font-family:'Nunito','ZH Regular',sans-serif;font-size:var(--qfs,38px);font-weight:700;line-height:1.28;margin:0 0 .25em}
    .question p:first-child,.question p:last-child{font-size:.78em;color:#344c50}.question [lang=en],.question [lang=zh-CN]{font-size:var(--qfs,38px)}
    .question [lang=zh-CN] p{font-family:'ZH Regular',sans-serif;font-weight:400}
    .question figure{display:flex;height:100%;min-height:0;align-items:center;justify-content:center}
    .question img{width:100%;height:100%;object-fit:contain;display:block}
    .question .qtag{position:absolute;top:-19px;left:3%;padding:4px 20px;background:#f5de89;border-radius:3px;font:700 24px 'ZH Bold'}
    </style>"""
    return theme.page(style + f'<div class="top"><b>IELTS WRITING</b><span>{theme.head(meta)}　{escape(row["title"])}</span></div>'
                      + f'<div class="question {"chart" if chart else "plain"}"><span class="qtag">原题与译文</span>'
                      + '<div class="copy">' + paragraphs(en,'en') + paragraphs(zh,'zh-CN') + '</div>' + chart + '</div>')


def flat(text):
    return re.sub(r'[\s\u00ad\u200b]', '', text).replace('’', "'").replace('‘', "'")


@contextmanager
def local_assets():
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *unused):
            pass
    with ThreadingHTTPServer(('127.0.0.1',0), partial(Handler,directory=str(ROOT))) as server:
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            worker.join()


def paint(row, script, work, *, save, sample=None):
    from playwright.sync_api import sync_playwright
    theme, cards = screens(row, script)
    if sample is not None:
        number, part = sample
        pages = [c for c in cards if c[0] == 'body' and c[2]['sentence'] == number]
        require(1 <= part <= len(pages), f'No such sentence or part: {sample}')
        cards = [pages[part-1]]
    stills = work/'stills'
    if save:
        stills.mkdir(parents=True, exist_ok=True)
    info = []
    with local_assets() as base, sync_playwright() as api:
        browser = api.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('google-chrome') or shutil.which('chromium'),
                                      args=['--allow-file-access-from-files','--disable-dev-shm-usage','--no-sandbox'])
        page = browser.new_page(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2)
        page.goto(base + '/')
        def load(source):
            page.set_content(source.replace(ROOT.as_uri(),base),wait_until='load')
            page.evaluate('document.fonts.ready')
        sizes = {}
        for i, (kind, source, meta) in enumerate(cards):
            if kind == 'body':
                load(source)
                fs, vs, fits = page.evaluate(theme.FIT, None)
                while vs > theme.MIN_VS and page.evaluate(theme.HBOX):
                    fs, vs, fits = page.evaluate(theme.FIT, [fs, vs-1])
                require(fits and fs >= theme.MIN_FS and vs >= theme.MIN_VS, f'{row["id"]} screen {i}: {fs}/{vs} fails layout')
                k = meta['sentence']
                x,y = sizes.get(k, (fs,vs))
                sizes[k] = (min(x,fs), min(y,vs))
        for i, (kind, source, meta) in enumerate(cards):
            load(source)
            if kind == 'cover':
                page.evaluate(theme.TITLE_JS)
                for target in [meta['paper'], meta['passage'], meta['title'],meta['genre']]:
                    require(target in page.inner_text('.ttl'), f'Missing cover identity: {target}')
                require(not page.evaluate(theme.TH.COVER, False)[2], f'{row["id"]}: cover layout')
            elif kind == 'prompt':
                fs = page.evaluate("""() => {let q=document.querySelector('.question'), r=q.getBoundingClientRect();
                    for(let n=q.classList.contains('chart')?39:49;n>=28;n--){q.style.setProperty('--qfs',n+'px');
                      if([...q.querySelectorAll('p')].every(p=>{let b=p.getBoundingClientRect();return b.top>=r.top+14&&b.bottom<=r.bottom-12&&p.scrollWidth<=p.clientWidth+1}))return n;}return 0;}""")
                require(fs and page.locator('.question [lang=en] p').nth(1).inner_text() == row['question'] and
                        page.locator('.question [lang=zh-CN] p').nth(1).inner_text() == script['question_zh'], 'Incomplete bilingual prompt')
                if row['task'] == 1:
                    require(page.locator('figure img').evaluate('e=>e.complete && e.naturalWidth>0 && e.naturalHeight>0'), 'Chart failed to load')
            else:
                fs, vs, fits = page.evaluate(theme.FIT, list(sizes[meta['sentence']]))
                require(fits and (fs,vs) == sizes[meta['sentence']], f'{row["id"]}: inconsistent split sizes')
                overflow = page.evaluate(theme.HBOX)
                require(not overflow, f'{row["id"]} screen {i} horizontal overflow: {overflow}')
                text = page.locator('.en').evaluate("""e=>{let c=e.cloneNode(true);c.querySelectorAll('sup,.cont').forEach(n=>n.remove());return c.textContent}""")
                part = meta['part']
                require(flat(text) == flat(part['en']) and flat(page.locator('.zh').inner_text()) == flat(part['zh']), f'Screen {i} differs from bilingual manuscript')
                require(page.locator('.v').count() == len(part['words']), f'Incomplete vocabulary on screen {i}')
                for j,(term,pos,meaning) in enumerate(part['words']):
                    entry = page.locator('.v').nth(j)
                    require(flat(entry.locator('b').inner_text()) == flat(term) and flat(pos) in flat(entry.inner_text()) and
                            flat(entry.locator('.g').inner_text()) == flat(meaning), f'Wrong vocabulary on screen {i}: {term}')
            require(not page.evaluate("() => [...document.fonts].filter(f=>f.status==='error').map(f=>f.family)"), f'{row["id"]} screen {i}: missing font')
            if save:
                page.screenshot(path=str(stills/f'{i:03}.png'))
            info.append(dict(kind=kind, **({k:meta[k] for k in ('sentence','offset')} if kind=='body' else {})))
        browser.close()
    return theme, info


def make(row, script, proof, work, target):
    import writing_video as production
    from word_cuts import cut_time
    from aiden_profile import confirm
    from aiden_encoded_audio import check
    timing = json.loads((work/'audio.json').read_text())
    confirm(timing)
    require(timing["lesson"] == production.voice_id(row), "Recorded lesson ID differs from picture")
    spoken = timing['sentences']
    expected = [s['en'] for g in script['paragraphs'] for s in g]
    require([s['text'] for s in spoken] == expected, 'Recorded words differ from approved manuscript')
    require(abs(spoken[0]['start']-production.LEAD) < .002 and abs(timing['duration']-spoken[-1]['end']-2) < .04, 'Opening or ending silence differs')
    mp3 = work/timing['file']
    theme, cards = paint(row, script, work, save=True)
    boundaries = [0, production.TITLE]
    cut_evidence = []
    for card in cards[2:]:
        k = card['sentence']-1
        if card['offset']:
            start, anchor = cut_time(theme, mp3, spoken[k], expected[k], card['offset'])
            cut_evidence.append(anchor)
        elif k:
            start = max(spoken[k-1]['end'], spoken[k]['start']-.3)
        else:
            start = (production.TITLE+production.PROMPT)/production.FPS
        boundaries.append(round(start*production.FPS))
    boundaries.append(math.ceil(timing['duration']*production.FPS))
    require(boundaries[:3] == [0,45,105] and all(x<y for x,y in zip(boundaries,boundaries[1:])), 'Invalid page timing')
    aac = work/'narration.m4a'
    production.encode_certified_track(mp3, timing, aac)
    video = production.encode_stills(work,work/'stills',boundaries)
    target.mkdir(parents=True,exist_ok=True)
    name = f"剑桥雅思{row['book']} Test {row['test']} Writing Task {row['task']} {row['title']}.mp4"
    movie = target/name
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(video),'-i',str(aac),'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',str(movie)],check=True)
    production.verify_frames(movie,work/'stills',boundaries)
    sound = check(movie,timing,mp3)
    record = dict(**proof, file=name, recorded_lesson=timing['lesson'], sha256=sound['sha256'], bytes=movie.stat().st_size, voice=timing['narrator'],
                  verified_phrases=len(timing['phrase_audio_check']['checks']), audio_sha256=sound['reference_mp3_sha256'],
                  chart_sha256=row.get('chart_sha256'), frames=boundaries, word_aligned_cuts=cut_evidence, source_revision=os.environ.get('GITHUB_SHA'),
                  look=theme.LOOKS[theme.STYLE], width=3840,height=2160,fps=30)
    (target/(row['id']+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['layout','record','film','sample'])
    parser.add_argument('lesson')
    parser.add_argument('work', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--sentence', type=int)
    parser.add_argument('--part', type=int, default=1)
    args = parser.parse_args()
    rows, _ = verify()  # All 96 translations and word panels must be signed before media work.
    row = rows[args.lesson]
    data, proof = check_lesson(args.lesson, row)
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=True)
    os.environ.update(IELTS_LESSON=f"W{row['book']}T{row['test']}A{row['task']}", IELTS_WORK=str(args.work), IELTS_NARRATOR='Aiden')
    row['aligned'] = [[(s['en'], ''.join(p['zh'] for p in s['parts'])) for s in g] for g in data['paragraphs']]
    if args.action == 'sample':
        require(args.output is not None and args.output.suffix.lower()=='.png' and args.sentence, 'Please specify a sentence and a PNG output file')
        paint(row, data, args.work, save=True, sample=(args.sentence,args.part))
        args.output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(args.work/'stills/000.png',args.output)
    elif args.action == 'layout':
        paint(row, data, args.work, save=False)
    elif args.action == 'record':
        import writing_video as production
        production.record(row, args.work)
    else:
        require(args.output is not None, 'Output folder required')
        make(row, data, proof, args.work, args.output)
