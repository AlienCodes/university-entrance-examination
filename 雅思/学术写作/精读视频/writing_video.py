"""Render the final bilingual IELTS writing edition with the approved Aiden narration."""
import argparse
import base64
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from fractions import Fraction

from translations import EDITION, apply, lessons, store
from writing_words import WORDS, load_words, spans

READING = EDITION.parents[2] / '学术阅读/tools'
sys.path.insert(0,str(READING))
FPS = 30
TITLE = 45
PROMPT = 60
LEAD = (TITLE+PROMPT)/FPS + .3
PILOTS = ['21-1-1','12-8-2']


def load_lesson(key):
    book,test,task = map(int,key.split('-'))
    rows = lessons(book)
    row = next(r for r in rows if (r['test'],r['task'])==(test,task))
    paragraphs = [' '.join(en for en,_ in p) for p in row['aligned']]
    if hashlib.sha256('\n\n'.join(paragraphs).encode()).hexdigest()!=row['final']['sha256']:
        raise ValueError('The recording script differs from the final assessed essay')
    return row


def voice_id(row):
    return f"W{row['book']}T{row['test']}A{row['task']}"


def spoken_script(original, key):
    from textnorm import spoken_currency
    text = spoken_currency(original)
    text = re.sub(r'(?<=\d)–(?=\d)', ' to ', text)
    # This compass compound describes one road. An em dash would split it into two takes.
    text = text.replace('east–west', 'east-west')
    text = re.sub(r'\bUS\b', 'U.S.', text)
    if key == 'W21T1A1:6':
        # The year 2000 ends one observation; 13 million begins the next.
        text = text.replace('2000 and 13 million', '2000 — and 13 million')
    if key == 'W20T3A1:1':
        text = text.replace('Chalfont Library and the items', 'Chalfont Library — and the items')
    if key == 'W17T1A1:2':
        # Let the speaker hear the plural antecedent of "lie" in the same take.
        text = text.replace('factories, which now lie', 'factories which now lie')
    if key == 'W16T2A1:7':
        # Keep the harvest and the sugar-cane stalks in the same spoken phrase.
        text = text.replace('form of harvesting, the stalks', 'form of harvesting the stalks')
    if key == 'W21T3A2:8':
        # Separate the long subject and its two predicates, keeping all the printed words.
        text = text.replace('country may encounter', 'country — may encounter')
        text = text.replace('sources and learn', 'sources — and learn')
    if key == 'W18T2A1:8':
        # The millions count households. Each following dollar amount describes their income.
        text = text.replace('28 million below', '28 million — below')
        text = text.replace('dollars and 29 million in the', 'dollars — and 29 million — in the')
    if key == 'W18T4A1:3':
        # The three changes in price are parallel predicates in a single printed sentence.
        text = text.replace('January, fell', 'January — fell').replace('June and recorded', 'June — and recorded')
    if key == 'W16T1A2:10':
        text = text.replace('look for in planning applications', 'look for — in planning applications')
    if key == 'W10T4A1:6':
        # End the source verb on /v/ before the following word's initial /d/.
        # The final MP4 still has to pass both word checks with 'move'.
        text = text.replace('The fry move downstream', 'The fry move — downstream')
    if key == 'W11T2A2:8':
        text = text.replace('facilities would penalise', 'facilities — would penalise')
    return text


def record(row, work, *, tail=2.0):
    os.environ['IELTS_LESSON']=voice_id(row)
    os.environ['IELTS_WORK']=str(work)
    from audio_lesson import Reader, cet, certified_aiden
    from aiden_profile import confirm
    from gaokao_tts import certificate_problems
    class WritingReader(Reader):
        def read_text(self, original, key=None):
            return super().read_text(spoken_script(original, key), key)
    source = [[en for en,_ in g] for g in row['aligned']]
    receipt=work/'audio.json'
    if receipt.exists():
        timing=json.loads(receipt.read_text())
        if (timing.get('lesson')==voice_id(row) and [s['text'] for s in timing['sentences']]==sum(source,[])
                and abs(timing['duration'] - timing['sentences'][-1]['end'] - tail) < .04
                and not certificate_problems(timing,work/timing['file'])):
            confirm(timing)
            return
    reader=WritingReader()
    # The shared dictionary supplies name cues without regard to case. In these
    # essays "it" is a pronoun and "drawing" is an ordinary English word.
    for term in ('IT', 'drawing'):
        reader.lexicon.pop(term, None)
    for i,en in enumerate(sum(source,[]),1):
        reader.read_text(en,voice_id(row)+':'+str(i))
    config=json.loads((cet.G.HERE/'voices.json').read_text())[cet.VOICE]
    config.update(lead_in=LEAD, tail=tail, gapless_mp3=True)
    passage=dict(id=voice_id(row),paper='IELTS Writing',passage=row['id'],sents=source)
    timing=certified_aiden(passage,config,reader,work)
    errors=certificate_problems(timing,work/timing['file'])
    if errors or [s['text'] for s in timing['sentences']]!=sum(source,[]):
        raise ValueError(errors or 'Voice script mismatch')
    if abs(timing['duration'] - timing['sentences'][-1]['end'] - tail) >= .04:
        raise ValueError('Recorded ending differs from the requested silence')
    store(receipt,timing)


STYLE = """
*{box-sizing:border-box}html,body{margin:0;width:1920px;height:1080px;overflow:hidden}
body{background:#f8f6f0;color:#132d34;font-family:'Noto Sans CJK SC',sans-serif}
main{height:100%;padding:60px 84px 76px;display:flex;flex-direction:column}
header{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #184b56;padding-bottom:17px;font-size:31px;font-weight:650;color:#184b56}
.title{margin:auto 50px}.title h1{font-size:112px;line-height:1.28;margin:18px 0 42px;max-width:1560px}.title p{font-size:47px;color:#366960}
.kicker{font-size:34px;color:#397264;font-weight:700;margin:0 0 16px}
.columns{flex:1;min-height:0;display:grid;grid-template-columns:1.65fr 1fr;gap:56px;align-items:center}
.chart{grid-template-columns:1fr 1.15fr}.compact .en{font-size:40px}.compact .zh{font-size:32px}.compact .rules{font-size:23px}.pane{min-width:0}
.en{font:54px/1.33 'Liberation Serif',serif;overflow-wrap:break-word}.zh{font-size:39px;line-height:1.48;margin-top:35px}
mark{background:#ffe3a0;color:inherit}
.notes{background:#e3ece5;padding:36px 38px;border-left:6px solid #52816b}
.notes h2{font-size:29px;color:#30634e;margin:0 0 16px}
.notes p{font-size:35px;line-height:1.5;margin:0}.notes p+h2{margin-top:30px}
img{width:100%;height:814px;object-fit:contain;background:white}.question{max-width:1660px;margin:auto 0}
.question .en,.chart:not(.compact) .en{font-size:47px}.question .zh,.chart:not(.compact) .zh{font-size:36px;line-height:1.42;margin-top:18px}
.rules{border-top:2px solid #a4b5a8;margin-top:22px;padding-top:18px;font-size:26px;line-height:1.45;color:#3d544e}
.en sup{font:650 15px/1 sans-serif;vertical-align:super;color:#375b4a;margin-left:2px}
.columns.reading{grid-template-columns:minmax(0,1.36fr) minmax(0,1fr);column-gap:44px}
.words{padding:23px 29px}.words h2{font-size:39px;line-height:1.18;letter-spacing:.015em;margin:0 0 12px}
.words ol{margin:0;padding:0;list-style:none}.words li{display:grid;grid-template-columns:35px minmax(0,1fr);column-gap:10px;padding:9px 0}
.words li+li{border-top:1px solid #a7beb0}.num{color:#315741;font:650 32px/1.38 sans-serif}
.term{font:650 50px/1.08 'Liberation Serif',serif;overflow-wrap:break-word}
.meaning{font:500 44px/1.23 'Noto Sans CJK SC',sans-serif;margin-top:4px}
.pos{font:550 32px/1.15 'Noto Sans CJK SC',sans-serif;color:#315741;margin-right:10px}
.reading.tight .words{padding:15px 21px}.reading.tight .words li{padding:4px 0}
.reading.tight .words h2{margin-bottom:5px}
.reading.wide{grid-template-columns:minmax(0,1.13fr) minmax(0,1fr);column-gap:32px}
.reading.inline .term,.reading.inline .meaning{display:inline}.reading.inline .meaning{margin-left:12px}
"""


def page(row, content, label):
    esc=html.escape
    header=f"剑桥雅思 {row['book']}　·　Test {row['test']}　·　Writing Task {row['task']}"
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>'+STYLE+'</style><main><header><span>'+
            esc(header)+'</span><span>'+esc(label)+'</span></header>'+content+'</main></html>')


def cards(row, vocabulary):
    esc=html.escape
    task=row['task']
    kind='小作文' if task==1 else '大作文'
    yield page(row,f'<section class="title"><p>{kind} · 范文精读</p><h1>{esc(row["title"])}</h1></section>','雅思学术写作')
    instruction=('You should spend about 20 minutes on this task. Summarise the information by selecting and reporting the main features, and make comparisons where relevant. Write at least 150 words.' if task==1 else
                 'You should spend about 40 minutes on this task. Give reasons for your answer and include any relevant examples from your own knowledge or experience. Write at least 250 words.')
    zh=('建议用时20分钟。选取并报告主要特征，在适当处作比较。至少写150词。' if task==1 else
        '建议用时40分钟。说明理由，并举出自己所知或亲身经历的相关例子。至少写250词。')
    prompt=f'<p class="kicker">写作原题</p><div class="en">{esc(row["question"])}</div><div class="zh">{esc(row["question_zh"])}</div><div class="rules">{instruction}<br>{zh}</div>'
    if task==1:
        chart=EDITION/row['chart']
        mime='image/png' if chart.suffix.lower()=='.png' else 'image/jpeg'
        image=base64.b64encode(chart.read_bytes()).decode()
        layout='columns chart compact' if len(row['question'])>170 else 'columns chart'
        prompt=f'<div class="{layout}"><section class="pane">{prompt}</section><img alt="原题图表" src="data:{mime};base64,{image}"></div>'
    else:
        prompt=f'<section class="question">{prompt}</section>'
    yield page(row,prompt,'题目与中译')
    for i,group in enumerate(row['aligned'],1):
        for j,(en,cn) in enumerate(group,1):
            item=vocabulary[f'{i}.{j}']
            pieces, entries, last = [], [], 0
            for index, (start,end,word) in enumerate(spans(en,item['entries']),1):
                pieces.extend([esc(en[last:start]), f'<mark>{esc(en[start:end])}</mark><sup>{index}</sup>'])
                entries.append(f'<li><span class="num">{index}</span><div><div class="term">{esc(word["term"])}</div>'
                               f'<div class="meaning"><span class="pos">{esc(word["pos"])}</span>'
                               f'<span class="sense">{esc(word["meaning"])}</span></div></div></li>')
                last=end
            pieces.append(esc(en[last:]))
            body=('<div class="columns reading"><section class="pane"><div class="en">'+''.join(pieces)+'</div>'
                  f'<div class="zh">{esc(item["zh"])}</div></section><aside class="notes words"><h2>本句词汇与搭配</h2>'
                  '<ol>'+''.join(entries)+'</ol></aside></div>')
            yield page(row,body,f'第 {i} 段 · 第 {j} 句')


def pictures(row,work,snapshot=True,vocabulary=None):
    from playwright.sync_api import sync_playwright
    folder=work/'stills'
    folder.mkdir(parents=True,exist_ok=True)
    if vocabulary is None:
        vocabulary=load_words(row, WORDS/(row['id']+'.json'))
    text_rows=[vocabulary[f'{i}.{j}'] for i,g in enumerate(row['aligned'],1) for j in range(1,len(g)+1)]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),
                                   args=['--no-sandbox','--disable-dev-shm-usage'])
        tab=browser.new_page(viewport={'width':1920,'height':1080}, device_scale_factor=2 if snapshot else 1)
        for index,body in enumerate(cards(row,vocabulary)):
            tab.set_content(body,wait_until='load')
            tab.evaluate('document.fonts.ready')
            if index>=2:
                tab.evaluate("""() => {
                    const grid=document.querySelector('.reading'), panel=grid.querySelector('.words');
                    for (const mode of ['tight','wide','inline']) {
                        if (panel.offsetHeight <= grid.clientHeight-4) break;
                        grid.classList.add(mode);
                    }
                    const px=s=>parseFloat(getComputedStyle(panel.querySelector(s)).fontSize);
                    if (px('.term')!==50 || px('.sense')!==44 || px('.pos')!==32 || px('.num')!==32)
                        throw Error('Right-column vocabulary below the approved display size');
                }""")
            issues=tab.evaluate("""() => [...document.querySelectorAll('header,.title,.pane,.notes,.question,img,.words li,.term,.meaning')].flatMap(e=>{
              const r=e.getBoundingClientRect(), h=document.querySelector('header').getBoundingClientRect();
              return (r.right>1920||r.left<0||r.bottom>1060||e.scrollWidth>e.clientWidth+2||
                (e.tagName!=='HEADER' && r.top<h.bottom-1)||(e.tagName==='IMG'&&!e.naturalWidth)) ? [e.className||e.tagName]:[]})""")
            if issues:
                raise ValueError(f"{row['id']} frame {index} overflow: {issues}")
            if index>=2:
                observed=tab.evaluate("""() => {
                    const en=document.querySelector('.en').cloneNode(true);
                    en.querySelectorAll('sup').forEach(el=>el.remove());
                    const texts=s=>[...document.querySelectorAll(s)].map(el=>el.textContent);
                    return [en.textContent,document.querySelector('.zh').textContent,texts('mark'),
                            texts('.term'),texts('.sense'),texts('.pos'),texts('.en sup'),texts('.words .num')];
                }""")
                item=text_rows[index-2]
                terms=[w['term'] for w in item['entries']]
                numbers=[str(n) for n in range(1,len(terms)+1)]
                if observed!=[item['en'],item['zh'],terms,terms,[w['meaning'] for w in item['entries']],
                              [w['pos'] for w in item['entries']],numbers,numbers]:
                    raise ValueError(f"{row['id']} slide {index}: text, vocabulary or matching numbers differ")
            if snapshot:
                tab.screenshot(path=folder/f'{index:03}.png',animations='disabled')
        browser.close()


def encode_certified_track(mp3, timing, output, *, end_frame=None):
    from aiden_encoded_audio import RATE, WaveformMismatch, compare_waveforms, pcm, sha

    certificate = timing['phrase_audio_check']
    if sha(mp3) != certificate['sha256']:
        raise ValueError('The narration master differs from its certificate')
    if not certificate['checks'] or len(certificate['checks']) != certificate['phrases']:
        raise ValueError('Incomplete narration certificate')
    source = pcm(mp3)
    clock_options = []
    if end_frame is not None:
        if type(end_frame) is not int or end_frame < math.ceil(Fraction(str(timing['sentences'][-1]['end'])) * FPS):
            raise ValueError('The AAC must cover the last spoken sentence')
        # Finish on the exact video frame. The two sample clocks meet every 1600 samples.
        end_sample = end_frame * (48000 // FPS)
        clock_options = ['-af', f'aresample=48000,apad,atrim=end_sample={end_sample}', '-ac', '1',
                         '-movie_timescale', '48000']
    encoders = [
        ['-b:a', '256k'],
        ['-ar', '48000', '-b:a', '280k', '-aac_pns', '0', '-aac_tns', '0'],
        ['-ar', '48000', '-b:a', '280k', '-aac_pns', '0', '-aac_coder', 'fast'],
    ]
    for attempt, settings in enumerate(encoders, 1):
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-y', '-i', str(mp3),
                        '-map', '0:a:0', '-c:a', 'aac', *settings, *clock_options, str(output)], check=True)
        encoded = pcm(output)
        try:
            for phrase in certificate['checks']:
                start, end = (round(phrase[k] * RATE) for k in ('start', 'end'))
                if not 0 <= start < end <= min(len(source), len(encoded)):
                    raise ValueError('Encoded audio does not cover the complete certified phrase')
                compare_waveforms(source[start:end], encoded[start:end])
        except WaveformMismatch as error:
            where = f"{timing['lesson']} sentence {phrase['sentence']}, phrase {phrase['phrase']}"
            if attempt == len(encoders):
                raise ValueError(f'{where}: {error}') from error
            print(f'{where}: retrying only the AAC encoding of the same master', flush=True)
        else:
            return


def samples_48k(media, start, stop):
    from array import array
    raw = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(media), '-map', '0:a:0',
        '-af', f'aresample=48000,atrim=start_sample={start}:end_sample={stop}', '-ac', '1',
        '-ar', '48000', '-f', 's16le', '-'
    ])
    samples = array('h')
    samples.frombytes(raw)
    if sys.byteorder != 'little':
        samples.byteswap()
    if len(samples) != stop - start:
        raise ValueError(f'{media}: incomplete tail ({len(samples)} of {stop-start} samples)')
    return samples


def measured_speech_end(master, aac, nominal):
    """Preserve the final phoneme and measure the hold from its decoded ending."""
    start = math.ceil(Fraction(str(nominal)) * 48000)
    # At 48 kHz one 24 kHz MPEG-2 Layer III frame spans 1152 samples.
    # AAC-LC adds one 1024-sample transform window.
    window = 1152 + 1024
    ends = []
    for path in (master, aac):
        samples = samples_48k(path, start-window, start+window+1)
        active = [i-window for i,sample in enumerate(samples) if abs(sample)>100]
        extension = max(0, active[-1]+1) if active else 0
        if extension:
            before = [i for i in active if i<0]
            after = [i for i in active if i>=0]
            if (extension>window or not before
                    or any(b-a>1024 for a,b in zip([before[-1], *after], after))):
                raise ValueError(f'{path}: a separate sound follows the final phrase')
        ends.append(extension)
    if abs(ends[0]-ends[1]) > 1024:
        raise ValueError('The AAC ending differs from the verified master by more than one codec window')
    return Fraction(start+max(ends), 48000)


def verify_silent_tail(media, speech_end, end_frame):
    """Check the AAC clock and every decoded sample after the measured final phoneme."""
    streams = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
        'stream=codec_name,sample_rate,channels,start_time,duration_ts,time_base', '-of', 'json', str(media)
    ]))['streams']
    rate = 48000
    if len(streams) != 1:
        raise ValueError(f'{media}: missing AAC stream')
    stream = streams[0]
    start = math.ceil(Fraction(str(speech_end)) * rate)
    stop = end_frame * (rate // FPS)
    duration = int(stream['duration_ts']) * Fraction(stream['time_base'])
    if (stream['codec_name'] != 'aac' or int(stream['sample_rate']) != rate or stream['channels'] != 1
            or Fraction(stream['start_time']) != 0 or duration != Fraction(end_frame, FPS) or start >= stop):
        raise ValueError(f'{media}: AAC does not cover the complete film at 48 kHz')
    samples = samples_48k(media, start, stop)
    peak = max(map(abs, samples), default=0)
    if peak > 100:
        raise ValueError(f'{media}: audible tail ({len(samples)} samples, peak {peak})')
    return dict(rate=rate, silent_samples=len(samples), peak_pcm16=peak, duration_frames=end_frame)


def encode_stills(work,imgdir,boundaries):
    counts=[b-a for a,b in zip(boundaries,boundaries[1:])]
    listing=['ffconcat version 1.0']
    for i,count in enumerate(counts):
        listing.extend([f"file '{i:03}.png'",'option framerate 30',f'duration {count/FPS:.9f}'])
    listing.extend([f"file '{len(counts)-1:03}.png'",'option framerate 30'])
    concat=imgdir/'frames.ffconcat';concat.write_text('\n'.join(listing)+'\n')
    movie=work/'visual.mp4'
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','concat','-safe','0','-i',str(concat),
                    '-vf','fps=30','-frames:v',str(boundaries[-1]),'-c:v','libx264','-preset','veryfast',
                    '-tune','stillimage','-threads','3','-crf','16','-pix_fmt','yuv420p',str(movie)],check=True)
    return movie


def mux(row, work, output, art_dir):
    import closing_frames
    from aiden_profile import confirm
    from aiden_encoded_audio import check
    timing=json.loads((work/'audio.json').read_text())
    confirm(timing)
    sentences=timing['sentences']
    if [s['text'] for s in sentences]!=[en for g in row['aligned'] for en,_ in g]:
        raise ValueError('Decoded text and pictures refer to different essays')
    if abs(sentences[0]['start']-LEAD)>.001 or abs(timing['duration']-sentences[-1]['end']-2)>.04:
        raise ValueError('Incorrect opening or closing silence')
    mp3 = work / timing['file']
    aac = work / 'narration.m4a'
    encode_certified_track(mp3, timing, aac)
    speech_end=math.ceil(sentences[-1]['end']*FPS)
    boundaries=[0,TITLE,TITLE+PROMPT]+[round((s['start']-.3)*FPS) for s in sentences[1:]]
    boundaries.extend([speech_end,speech_end+closing_frames.BLANK,speech_end+closing_frames.BLANK+closing_frames.ART])
    counts=[b-a for a,b in zip(boundaries,boundaries[1:])]
    if min(counts)<=0 or len(counts)!=len(sentences)+4:
        raise ValueError('Frame count differs from the bilingual edition')
    pictures(row,work)
    imgdir=work/'stills'
    blank=imgdir/f'{len(counts)-2:03}.png'
    art=imgdir/f'{len(counts)-1:03}.png'
    closing=closing_frames.slides(art_dir,row,blank,art)
    movie=encode_stills(work,imgdir,boundaries)
    output.mkdir(parents=True,exist_ok=True)
    final=output/(row['id']+' '+row['title']+'.mp4')
    temp=work/'muxed.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(movie),'-i',str(aac),'-map','0:v:0','-map','1:a:0',
                    '-c','copy','-movflags','+faststart',str(temp)],check=True)
    verify_frames(temp,imgdir,boundaries)
    closing_frames.verify(temp,speech_end,blank,art)
    proof=check(temp,timing,mp3)
    temp.replace(final)
    store(output/(row['id']+'.json'),dict(essay=row['id'],file=final.name,bytes=final.stat().st_size,
          sha256=proof['sha256'],english_sha256=row['sha256'],narrator=timing['narrator'],
          frames=boundaries,sentences=len(sentences),verified_phrases=proof['phrases'] if 'phrases' in proof else len(timing['phrase_audio_check']['checks']),
          aac=proof['reference_mp3_sha256'],closing=closing))


def verify_frames(movie, folder, bounds, *, vocabulary=False, ending_from=None):
    from PIL import Image, ImageStat, ImageChops, ImageOps
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(movie)]))
    v,a=probe['streams']
    if (v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']),a['codec_name'])!=(3840,2160,'30/1',bounds[-1],'aac'):
        raise ValueError('Stream structure or number of decoded frames differs')
    targets=sorted(set(bounds[:-1])|{n-1 for n in bounds[1:]})
    expr='+'.join(f'eq(n\\,{n})' for n in targets)
    if ending_from is not None:
        if not 0 <= ending_from < bounds[-1]:
            raise ValueError('Invalid start frame for the ending')
        end = Fraction(bounds[-1], FPS)
        if (v['codec_name'] != 'h264' or Fraction(v['start_time']) != 0
                or Fraction(v['time_base']) * int(v['duration_ts']) != end
                or abs(Fraction(probe['format']['duration']) - end) > Fraction(1, 1000000)):
            raise ValueError('The MP4 clock or video track differs from the 30 fps ending')
        # Decode to actual EOF. Extra frames, a shortened hold, or a different final picture fail.
        targets = sorted(set(targets) | set(range(ending_from, bounds[-1])))
        expr += f'+gte(n\\,{ending_from})'
    size=(480,270) if vocabulary else (240,135)
    raw=subprocess.check_output(['ffmpeg','-v','error','-threads','2','-i',str(movie),'-an','-vf',
                                 f'select={expr},format=rgb24,scale={size[0]}:{size[1]}:flags=area,format=rgb24','-fps_mode','passthrough',
                                 '-threads','1','-f','rawvideo','-'])
    stride=size[0]*size[1]*3
    if len(raw)!=stride*len(targets):
        raise ValueError('Missing decoded frames')
    previous_index = None
    for j,n in enumerate(targets):
        index=next(i for i,end in enumerate(bounds[1:]) if n<end)
        if index != previous_index:
            with Image.open(folder/f'{index:03}.png') as src:
                ref=src.convert('RGB').resize(size,Image.Resampling.BOX)
            previous_index = index
        actual=Image.frombytes('RGB',size,raw[j*stride:(j+1)*stride])
        if sum(ImageStat.Stat(ImageChops.difference(ref,actual)).mean)/3 > 4.0:
            raise ValueError(f'Encoded frame {n} does not match slide {index}')
        if vocabulary and 2 <= index < len(bounds)-3:
            box=(300,28,464,254)
            want, seen=ref.crop(box),actual.crop(box)
            ink=ImageOps.grayscale(ImageChops.darker(want,seen)).point(lambda v: 255 if v<182 else 0)
            if not ink.getbbox() or max(ImageStat.Stat(ImageChops.difference(want,seen), ink).mean)>15:
                raise ValueError(f'Encoded vocabulary panel differs at frame {n}, slide {index}')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['plan','record','video','layout'])
    p.add_argument('key',nargs='?');p.add_argument('work',nargs='?',type=Path)
    p.add_argument('--review',type=Path); p.add_argument('--output',type=Path); p.add_argument('--art',type=Path)
    a=p.parse_args()
    if a.mode=='plan':
        keys=[r['id'] for b in range(21,9,-1) for r in lessons(b)]
        assert len(set(keys))==len(keys)==96
        print(json.dumps([k for k in keys if k not in PILOTS],separators=(',',':')))
    else:
        r=load_lesson(a.key);a.work.mkdir(parents=True,exist_ok=True)
        os.environ['IELTS_LESSON']=voice_id(r)
        if a.mode=='record':record(r,a.work)
        elif a.mode=='layout':pictures(r,a.work)
        else:
            if not a.review or not a.output or not a.art: p.error('video needs audited translations, illustration and output directory')
            apply(r,a.review/(r['id']+'.json'))
            mux(r,a.work,a.output,a.art)
