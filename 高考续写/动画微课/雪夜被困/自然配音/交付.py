"""Publish the validated full video and an excerpt taken from its master."""
import hashlib
import json
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

def run(*args):
    return subprocess.check_output(args, text=True)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def deliver(work, verified=False, polished=False, model_lesson=False):
    tag='gaokao-continuation-snow-night-source-final' if verified else 'gaokao-continuation-snow-night-evidence-v3'
    if polished:
        tag='gaokao-continuation-snow-night-polished-final'
    if model_lesson:
        tag='gaokao-snow-night-model-lesson'
    video=work/'snow-dual-male.mp4'
    sample=work/'snow-dual-male-sample.mp3'
    assets=[video,sample]
    if polished:
        assets += [work/'snow-source-highlight.mp4',work/'snow-lesson-transcript.pdf',work/'snow-source-reference.pdf']
    q=json.loads((work/'timeline.json').read_text())
    probe=json.loads(run('ffprobe','-v','error','-show_streams','-show_chapters','-of','json',str(video)))
    v=next(s for s in probe['streams'] if s['codec_type']=='video')
    a=next(s for s in probe['streams'] if s['codec_type']=='audio')
    frames=sum(c['frames'] for c in q)
    assert int(v['nb_frames'])==frames and v['avg_frame_rate']=='24/1' and (v['width'],v['height'])==(1920,1080)
    assert abs(float(a['duration'])-frames/24)<.06
    assert [c['num'] for c in q if c['kind']=='evidence']==list(range(1,12))
    if model_lesson:
        assert sum(c['kind']=='given' for c in q)==2
    else:
        assert sum(c['kind']=='sourceOverview' for c in q)==3
    expected_chapters = [c for i,c in enumerate(q) if i==0 or c['chapter']!=q[i-1]['chapter']]
    assert len(probe['chapters'])==len(expected_chapters)
    if model_lesson:
        examples = {c['num']:(c['en'], c['zh']) for c in q if c['kind']=='example'}
        checks = {c['num']:(c['en'], c['zh']) for c in q if c['kind']=='check'}
        assert checks==examples and set(checks)==set(range(1,12))
        assert not any(c['kind']=='contrast' or 'before' in c for c in q)
        assert next(c['wordCounts'] for c in q if 'wordCounts' in c)==[88,88]
    summary=(work/'decode.log').read_text().rsplit('Summary:',1)[-1]
    loud=float(re.search(r'I:\s+(-?[\d.]+) LUFS',summary).group(1))
    peak=float(re.search(r'Peak:\s+(-?[\d.]+) dBFS',summary).group(1))
    assert -16.7<=loud<=-15.3 and peak<=-1,(loud,peak)
    if polished:
        assert sum(len(c.get('marks',[])) for c in q)==(11 if model_lesson else 15)
        assert all(.08<=m['at']<c['frames']/24 for c in q for m in c.get('marks',[]))
    notes=work/'release-notes.md'
    notes.write_text('2026 新课标Ⅰ卷《雪夜被困》双语动画详讲。中文沿用原讲解男老师，所有英文短语和范句由雅思精读的 Aiden 示范。\n\n全课逐句拆解 11 句续写，新增 3 个读题画面与 11 组「原文或题给段首—续写范句」英汉对照，逐一说明哪条线索需要解决、哪些细节可以自行设计。试听取自正课「轻轻地补一句」。\n\n'+ '\n'.join(f"- {int(float(c['start_time']))//60:02d}:{int(float(c['start_time']))%60:02d} {c['tags']['title']}" for c in probe['chapters'])+'\n\n'+ '\n'.join(f"- {p.name}，{p.stat().st_size} 字节，SHA-256 `{sha(p)}`" for p in assets)+'\n')
    if polished:
        notes.write_text('中文讲稿逐段润色版。附完整讲解逐字稿、原文与续写逐句对照讲义，以及车站告别这一段的双语原句提示样片。\n\n'+notes.read_text())
    if model_lesson:
        notes.write_text('两段续写各88词，题给段首另计。视频逐句讲清原文留下什么问题、人物接下来怎么做，以及范文怎样用英语写出这个动作。附逐句写作详解和中文讲解逐字稿。\n\n'+notes.read_text())
    remote=subprocess.run(['gh','release','view',tag,'--json','isDraft'],capture_output=True,text=True)
    if remote.returncode:
        run('gh','release','create',tag,'--target',os.environ['GITHUB_SHA'],'--draft','--title','雪夜被困｜从审题到收笔 · 原文对照 · 原男老师与 Aiden 双语详讲','--notes-file',str(notes))
    if remote.returncode or json.loads(remote.stdout)['isDraft']:
        run('gh','release','upload',tag,*[str(p) for p in assets],'--clobber')
    with tempfile.TemporaryDirectory() as temp:
        run('gh','release','download',tag,'--dir',temp)
        for p in assets:
            copy=Path(temp)/p.name
            assert p.stat().st_size==copy.stat().st_size and sha(p)==sha(copy)
    if remote.returncode or json.loads(remote.stdout)['isDraft']:
        run('gh','release','edit',tag,'--draft=false','--notes-file',str(notes))
    print(run('gh','release','view',tag,'--json','url,assets,isDraft','--jq','{url,isDraft,assets:[.assets[]|{name,size,url}]}'))

if __name__=='__main__':
    deliver(Path(sys.argv[1]), '--verified' in sys.argv[2:], '--polished' in sys.argv[2:], '--model-lesson' in sys.argv[2:])
