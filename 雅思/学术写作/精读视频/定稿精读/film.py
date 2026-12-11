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

from edition import HERE, check_lesson, lexicon_spans, require, sha, sources, verify
import chart_page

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
    if row['task'] == 1:
        return chart_page.page(theme, meta, row, script)
    escape = html.escape
    en, zh = chart_page.question_lines(row, script)
    def paragraphs(lines, lang):
        blocks = ['<br>'.join(escape(item) for item in line.split('\n')) for line in lines]
        return f'<div lang="{lang}">' + ''.join(f'<p>{block}</p>' for block in blocks) + '</div>'
    style = """<style>
    .question{position:absolute;left:5%;right:5%;top:14%;bottom:6%;display:grid;gap:2%;padding:38px 46px;
      border-radius:12px;background:#fffefa;color:#203534;box-shadow:0 3px 15px #46391d19;align-items:center}
    .question.plain{grid-template-columns:1fr 1fr;gap:4%}
    .question .copy{display:flex;flex-direction:column;gap:26px}.question.plain .copy{display:contents}
    .question p{font-family:'Nunito','ZH Regular',sans-serif;font-size:var(--qfs,38px);font-weight:700;line-height:1.28;margin:0 0 .25em}
    .question p:first-child,.question p:last-child{font-size:.78em;color:#344c50}.question [lang=en],.question [lang=zh-CN]{font-size:var(--qfs,38px)}
    .question [lang=zh-CN] p{font-family:'ZH Regular',sans-serif;font-weight:400}
    .question .qtag{position:absolute;top:-19px;left:3%;padding:4px 20px;background:#f5de89;border-radius:3px;font:700 24px 'ZH Bold'}
    </style>"""
    return theme.page(style + f'<div class="top"><b>IELTS WRITING</b><span>{theme.head(meta)}　{escape(row["title"])}</span></div>'
                      + '<div class="question plain"><span class="qtag">原题与译文</span>'
                      + '<div class="copy">' + paragraphs(en,'en') + paragraphs(zh,'zh-CN') + '</div></div>')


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


# Dense vocabulary cards retain the approved type sizes and can trade column space
# or line spacing before a line would be clipped. Regular cards keep the book template.
COMPACT = '''
.en .ph{white-space:normal!important;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.en{line-height:1.29}.zh{line-height:1.31}
#list{gap:calc(var(--vs)*.27)}.v{line-height:1.18}
.side{padding:20px 28px}.side h3{margin-bottom:9px}
'''


def fit_body(page, theme, start=None):
    fs, vs, fits = page.evaluate(theme.FIT,start)
    overflow = page.evaluate(theme.HBOX)
    while overflow and vs>theme.MIN_VS:
        fs,vs,fits=page.evaluate(theme.FIT,[fs,vs-1])
        overflow = page.evaluate(theme.HBOX)
    return fs,vs,fits and not overflow and fs>=theme.MIN_FS and vs>=theme.MIN_VS


def column_style(task, variant):
    if variant<2:
        return COMPACT if variant else ''
    panels = '.side::before{left:1168px;width:672px}.main::before{width:1060px}' if task==2 else ''
    return COMPACT + '.side{width:660px}.main{width:1000px}' + panels


def paint(row, script, work, *, save, sample=None):
    from playwright.sync_api import sync_playwright
    theme, cards = screens(row, script)
    if sample == 'prompt':
        cards = cards[1:2]
    elif sample is not None:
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
        variants = {}
        for i, (kind, source, meta) in enumerate(cards):
            if kind == 'body':
                load(source)
                for mode in range(3):
                    if mode:
                        page.add_style_tag(content=column_style(row['task'],mode))
                    fs,vs,fits=fit_body(page,theme)
                    if fits:
                        break
                require(fits, f'{row["id"]} screen {i}: {fs}/{vs} fails layout')
                variants[i]=mode
                k = meta['sentence']
                x,y = sizes.get(k, (fs,vs))
                sizes[k] = (min(x,fs), min(y,vs))
        for i, (kind, source, meta) in enumerate(cards):
            prompt_info = {}
            load(source)
            if kind == 'cover':
                page.evaluate(theme.TITLE_JS)
                for target in [meta['paper'], meta['passage'], meta['title'],meta['genre']]:
                    require(target in page.inner_text('.ttl'), f'Missing cover identity: {target}')
                require(not page.evaluate(theme.TH.COVER, False)[2], f'{row["id"]}: cover layout')
            elif kind == 'prompt' and row['task'] == 1:
                prompt_info['prompt_layout'] = chart_page.check(page, row, script)
            elif kind == 'prompt':
                fs = page.evaluate("""() => {let q=document.querySelector('.question'), r=q.getBoundingClientRect();
                    for(let n=49;n>=28;n--){q.style.setProperty('--qfs',n+'px');
                      if([...q.querySelectorAll('p')].every(p=>{let b=p.getBoundingClientRect();return b.top>=r.top+14&&b.bottom<=r.bottom-12&&p.scrollWidth<=p.clientWidth+1}))return n;}return 0;}""")
                require(fs, row['id']+' bilingual question overflows')
                for language, lines in zip(('en','zh-CN'), chart_page.question_lines(row,script)):
                    require(page.locator(f'.question [lang="{language}"] p').all_inner_texts()==list(lines),
                            row['id']+' incomplete bilingual question')
            else:
                if variants[i]:
                    page.add_style_tag(content=column_style(row['task'],variants[i]))
                fs,vs,fits=fit_body(page,theme,list(sizes[meta['sentence']]))
                require(fits and (fs,vs)==sizes[meta['sentence']], f'{row["id"]} screen {i}: inconsistent word or subtitle layout')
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
            info.append(dict(kind=kind, **prompt_info, **({k:meta[k] for k in ('sentence','offset')} if kind=='body' else {})))
        browser.close()
    return theme, info


def make(row, script, proof, work, target, *, prepared=None):
    import writing_video as production
    from ending import END_FRAMES, render_ending
    from fractions import Fraction
    from word_cuts import cut_time
    from aiden_profile import confirm
    from aiden_encoded_audio import check
    timing = json.loads((work/'audio.json').read_text())
    confirm(timing)
    require(timing["lesson"] == production.voice_id(row), "Recorded lesson ID differs from picture")
    spoken = timing['sentences']
    expected = [s['en'] for g in script['paragraphs'] for s in g]
    require([s['text'] for s in spoken] == expected, 'Recorded words differ from approved manuscript')
    end_hold_frames, art_frames = END_FRAMES[row['task']]
    tail = (end_hold_frames + art_frames) / production.FPS
    speech_end = spoken[-1]['end']
    speech_end_frame = math.ceil(Fraction(str(speech_end)) * production.FPS)
    require(abs(spoken[0]['start']-production.LEAD) < .002
            and abs(timing['duration'] - speech_end - tail) < .04, 'Opening or ending silence differs')
    mp3 = work/timing['file']
    theme, cards = paint(row, script, work, save=True) if prepared is None else prepared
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
    ending_image_sha256 = None
    read_until = speech_end_frame + end_hold_frames
    if art_frames:
        if prepared is None:
            photo = render_ending(row, work/'stills'/f'{len(cards):03}.png')
        else:
            from ending import verified_art
            photo = verified_art(row)
        ending_image_sha256 = photo['sha256']
        boundaries.append(read_until)
    boundaries.append(read_until + art_frames)
    require(boundaries[:3] == [0,45,105] and all(x<y for x,y in zip(boundaries,boundaries[1:])), 'Invalid page timing')
    aac = work/'narration.m4a'
    production.encode_certified_track(mp3, timing, aac, end_frame=boundaries[-1])
    measured_end = production.measured_speech_end(mp3, aac, speech_end)
    measured_frame = math.ceil(measured_end * production.FPS)
    if measured_frame > speech_end_frame:
        extra = measured_frame - speech_end_frame
        boundaries[-1] += extra
        if art_frames:
            boundaries[-2] += extra
        production.encode_certified_track(mp3, timing, aac, end_frame=boundaries[-1])
    speech_end_frame = measured_frame
    aac_tail = production.verify_silent_tail(aac, measured_end, boundaries[-1])
    video = production.encode_stills(work,work/'stills',boundaries)
    target.mkdir(parents=True,exist_ok=True)
    name = f"剑桥雅思{row['book']} Test {row['test']} Writing Task {row['task']} {row['title']}.mp4"
    movie = target/(row['id']+'.pending.mp4')
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(video),'-i',str(aac),'-map','0:v:0','-map','1:a:0',
                    '-c','copy','-movflags','+faststart','-movie_timescale','48000',str(movie)],check=True)
    production.verify_frames(movie,work/'stills',boundaries,ending_from=speech_end_frame)
    mp4_tail = production.verify_silent_tail(movie, measured_end, boundaries[-1])
    sound = check(movie,timing,mp3)
    record = dict(**proof, file=name, recorded_lesson=timing['lesson'], sha256=sound['sha256'], bytes=movie.stat().st_size, voice=timing['narrator'],
                  verified_phrases=len(timing['phrase_audio_check']['checks']), audio_sha256=sound['reference_mp3_sha256'],
                  chart_sha256=row.get('chart_sha256'), frames=boundaries, word_aligned_cuts=cut_evidence, source_revision=os.environ.get('GITHUB_SHA'),
                  look=theme.LOOKS[theme.STYLE], width=3840,height=2160,fps=production.FPS,
                  speech_end_frame=speech_end_frame, end_hold_frames=end_hold_frames, art_frames=art_frames,
                  ending_image_sha256=ending_image_sha256, ending_audio_check=dict(aac=aac_tail, mp4=mp4_tail,
                      certified_end_sample=math.ceil(Fraction(str(speech_end))*48000),
                      measured_end_sample=int(measured_end*48000)))
    if row['task'] == 1:
        record['prompt_layout'] = cards[1]['prompt_layout']
    if 'prompt_blocks' in script:
        record['encoded_audio_review'] = sound
    movie.replace(target/name)
    production.store(target/(row['id']+'.json'),record)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['layout','record','film','sample','prompt'])
    parser.add_argument('lesson')
    parser.add_argument('work', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--sentence', type=int)
    parser.add_argument('--part', type=int, default=1)
    args = parser.parse_args()
    rows = sources() if args.action == 'prompt' else verify()[0]
    row = rows[args.lesson]
    data, proof = check_lesson(args.lesson, row)
    args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=True)
    os.environ.update(IELTS_LESSON=f"W{row['book']}T{row['test']}A{row['task']}", IELTS_WORK=str(args.work), IELTS_NARRATOR='Aiden')
    row['aligned'] = [[(s['en'], ''.join(p['zh'] for p in s['parts'])) for s in g] for g in data['paragraphs']]
    if args.action == 'prompt':
        require(args.output is not None and args.output.suffix.lower()=='.png', 'A PNG output is required')
        _, metadata = paint(row, data, args.work, save=True, sample='prompt')
        args.output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(args.work/'stills/000.png',args.output)
        print(json.dumps(metadata[0],ensure_ascii=False))
    elif args.action == 'sample':
        require(args.output is not None and args.output.suffix.lower()=='.png' and args.sentence, 'Please specify a sentence and a PNG output file')
        paint(row, data, args.work, save=True, sample=(args.sentence,args.part))
        args.output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(args.work/'stills/000.png',args.output)
    elif args.action == 'layout':
        paint(row, data, args.work, save=False)
    elif args.action == 'record':
        import writing_video as production
        from ending import END_FRAMES
        production.record(row, args.work, tail=sum(END_FRAMES[row['task']]) / production.FPS)
    else:
        require(args.output is not None, 'Output folder required')
        make(row, data, proof, args.work, args.output)
