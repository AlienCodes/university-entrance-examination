"""Coordinate existing editorial checkpoints and native, verified media for books 10–1."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import zipfile

from editions import PRODUCTION_BOOKS, lesson_ids
from release_assets import fetch, inventory, upload

STAGE='ielts-academic-cache-10-1'
NOTES='ielts-academic-editorial-10-1'
REPO=Path(__file__).resolve().parents[3]
PROJECT=REPO/'雅思/学术阅读'
SPEC=REPO/'.github/ielts-early-production.json'

def load(path):
    return json.loads(path.read_text())

def valid_master(pid,fingerprint,teaching,record,masters,folder):
    from early_editor import edition_pos_conflicts, screen_alignment, scope_gaps
    from material import source_key
    paper=load(PROJECT/'原稿'/(pid+'.json'));prep=load(PROJECT/'备课'/(pid+'.json'))
    with zipfile.ZipFile(fetch(teaching,folder)) as z:
        proof=json.loads(z.read('content-review.json'))
        text=z.read('双语精读.tsv').decode()
        meta=json.loads(z.read('篇目信息.json'));cuts=json.loads(z.read('分屏.json'))[pid]
    rows=[line.split('\t') for line in text.splitlines() if line]
    if ([r[0] for r in rows]!=[r['en'] for r in prep['rows']] or any(scope_gaps(r[0],r[1]) for r in rows)
            or screen_alignment(rows,cuts)['flags'] or edition_pos_conflicts(rows,prep)):
        return False
    source=source_key(text,meta,cuts,paper.get('printed_test',paper['test']))
    master=masters.get(pid+'-'+source[:16]+'.zip')
    return bool(proof['checked'] and proof['key']==fingerprint and record['lesson']==pid
                and record['content_sha256']==proof['text_sha256'] and record['material_sha256']==source
                and master and master.get('digest'))

def missing_editions(ids):
    from early_editor import key_for
    notes=inventory(NOTES);masters=inventory(STAGE)
    missing=[]
    with tempfile.TemporaryDirectory() as td:
        for pid in ids:
            fingerprint=key_for(PROJECT,pid)
            teaching=notes.get(fingerprint+'-reviewed.zip');receipt=masters.get(pid+'-receipt.json')
            if teaching and receipt and teaching.get('digest') and receipt.get('digest'):
                record=load(fetch(receipt,td))
                if valid_master(pid,fingerprint,teaching,record,masters,td):continue
            missing.append(pid)
    return missing

def plan():
    spec=load(SPEC)
    published=load(PROJECT/'配套讲义/公开发布核验.json');filename=published['url'].rsplit('/',1)[-1]
    handouts=inventory('ielts-academic-study-21-14').get(filename,{})
    official=json.loads(subprocess.check_output(['gh','release','view','ielts-academic-study-21-14','--json','isDraft,isPrerelease,publishedAt']))
    if official['isDraft'] or official['isPrerelease'] or not official['publishedAt'] or (handouts.get('size'),handouts.get('digest'))!=(published['size'],'sha256:'+published['sha256']):
        raise ValueError('The teaching handouts must be verified and published first')
    all_ids=lesson_ids(PRODUCTION_BOOKS['10-1'])
    ids=spec.get('lessons',all_ids)
    if not ids or len(ids)!=len(set(ids)) or not set(ids)<=set(all_ids):raise ValueError('Out-of-range or duplicate lesson')
    for pid in ids:
        paper=load(PROJECT/'原稿'/(pid+'.json'));prep=load(PROJECT/'备课'/(pid+'.json'))
        if not paper['source_status'].startswith('已逐篇') or [s for g in paper['paragraphs'] for s in g]!=[r['en'] for r in prep['rows']]:
            raise ValueError(pid+' is not tied to the verified academic paper')
    samples=spec.get('samples',[spec.get('sample',ids[0])])
    if not samples or len(set(samples))!=len(samples) or not set(samples)<=set(ids):raise ValueError('Missing or repeated sample')
    if spec.get('only_missing'):
        outstanding=set(missing_editions(ids))
        print(f'{len(outstanding)} of {len(ids)} lessons still need this paper and glossary edition.')
        ids=[pid for pid in ids if pid in outstanding or pid in samples]
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:
        print('current_tools='+('true' if spec.get('only_missing') else 'false'),file=out)
        print('samples='+json.dumps(samples),file=out)
        print('lessons='+json.dumps([i for i in all_ids if i in ids and i not in samples]),file=out)

def wait_previous():
    for rid in load(SPEC).get('after_runs',[]):
        while True:
            p=subprocess.run(['gh','run','view',str(int(rid)),'--json','status','--jq','.status'],text=True,stdout=subprocess.PIPE,check=True)
            if p.stdout.strip()=='completed':break
            time.sleep(50)

def divide_pool(lessons,busy,active_lessons):
    early_limit=max(0,20-busy);late_limit=20-early_limit
    if not busy:return lessons,[],20,1
    if not early_limit:return [],lessons,1,20
    # Give the two groups proportional work once the older jobs finish.
    # Leave passages whose first vocabulary draft is still running to the later group.
    goal=(len(lessons)*early_limit+19)//20
    immediate=[p for p in lessons if p not in active_lessons][:goal]
    selected=set(immediate)
    return immediate,[p for p in lessons if p not in selected],early_limit,late_limit

def admit():
    lessons=json.loads(os.environ['IELTS_REMAINING'])
    active=[];busy=0
    for rid in load(SPEC).get('after_runs',[]):
        prior=json.loads(subprocess.check_output(['gh','run','view',str(int(rid)),'--json','status,jobs']))
        if prior['status']=='completed':continue
        drafts=[j for j in prior['jobs'] if re.search(r'\(C\d+T\dP\d\)',j['name'])]
        if not drafts:
            busy=20;continue
        for job in drafts:
            if job['status']!='completed':
                busy+=1;active.append(re.search(r'C\d+T\dP\d',job['name'])[0])
    lanes=divide_pool(lessons,min(20,busy),set(active))
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:
        for field,value in zip(('immediate','deferred','immediate_limit','deferred_limit'),lanes):
            print(field+'='+json.dumps(value),file=out)
    print(f'{busy} earlier lesson jobs active. Starting up to {min(len(lanes[0]),lanes[2])} more now; up to 20 after that group finishes.')

def sync_notes():
    from lesson import PID,save
    import hashlib
    branch='codex/ielts-academic-reading'
    subprocess.run(['git','fetch','--quiet','--no-tags','--filter=blob:none','--depth=1','origin',branch],check=True)
    revision=subprocess.check_output(['git','rev-parse','FETCH_HEAD'],text=True).strip()
    def at_revision(path):
        return subprocess.check_output(['git','show',revision+':'+path.relative_to(REPO).as_posix()])
    summary=json.loads(at_revision(PROJECT/'审校/第10至1册正文与选词核对.json'))
    evidence=next(r for r in summary['lessons'] if r['lesson']==PID)
    paper_path=PROJECT/'原稿'/(PID+'.json');prep_path=PROJECT/'备课'/(PID+'.json')
    paper_data=at_revision(paper_path);prep_data=at_revision(prep_path)
    if (hashlib.sha256(paper_data).hexdigest(),hashlib.sha256(prep_data).hexdigest())!=(evidence['source_sha256'],evidence['vocabulary_prep_sha256']):
        raise ValueError('Paper or vocabulary source differs from the stored print collation for '+PID)
    paper=json.loads(paper_data);prep=json.loads(prep_data)
    sentences=[s for group in paper['paragraphs'] for s in group]
    if (paper['id']!=PID or prep['lesson']!=PID or not paper['source_status'].startswith('已逐篇') or
            not sentences or sentences!=[r['en'] for r in prep['rows']]):
        raise ValueError('The corrected source and teaching vocabulary do not refer to the same printed lesson')
    current_paper=load(paper_path)
    if current_paper.get('edition_scope') and current_paper['paragraphs']!=paper['paragraphs']:
        raise ValueError('An edited excerpt needs its own reviewed revision')
    if paper_path.read_bytes()!=paper_data:paper_path.write_bytes(paper_data)
    if prep_path.read_bytes()!=prep_data:prep_path.write_bytes(prep_data)
    for filename in ('早期册语境校订.json','逐篇语境重点-10至1.json'):
        path=PROJECT/'审校'/filename
        current=load(path)
        remote=json.loads(at_revision(path))
        if current.get(PID)==remote.get(PID):continue
        entry=remote.get(PID)
        if entry is None:
            current.pop(PID,None)
        else:
            anchors=((int(n),v['en']) for n,v in entry.items()) if isinstance(entry,dict) else ((v['sentence'],v['scope_en']) for v in entry)
            if not all(1<=n<=len(sentences) and sentences[n-1]==en for n,en in anchors):
                raise ValueError('New paper annotations refer to a different printed edition of '+PID)
            current[PID]=entry
        save(path,current)
    if os.getenv('GITHUB_ENV'):
        with open(os.environ['GITHUB_ENV'],'a') as out:print('IELTS_NOTES_REVISION='+revision,file=out)

def cached():
    from early_editor import key
    from lesson import PID
    masters=inventory(STAGE);reviewed=inventory(NOTES).get(key()+'-reviewed.zip')
    receipt=masters.get(PID+'-receipt.json')
    if not receipt or not reviewed:return False
    folder=Path(os.environ['IELTS_WORK'])/PID
    row=load(fetch(receipt,folder))
    return valid_master(PID,key(),reviewed,row,masters,folder)

def diagnostics():
    from early_editor import key,work
    from lesson import LESSON,PID
    wp=work()
    reports=[PROJECT/'样片/review.json',LESSON/'分屏.json',LESSON/'visual-review.json',
             LESSON/'content-review.json',LESSON/'分屏核对.json',LESSON/'双语精读.tsv',wp.parent/'editor.log',
             wp.parent/'native-layout.log',wp.parent/'native-reflow.log',wp.parent/'native-video.log',wp.parent/'native-audio.log',wp.parent/'native-package.log']
    pronunciation = wp.parent/'native-pronunciation.json'
    is_later_book = os.getenv('IELTS_AIDEN_BATCH') == '13-6' and int(PID.split('T')[0][1:]) > 10
    if is_later_book:
        name=wp/(PID+'-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']+'-diagnosis.zip')
    else:
        name=wp/(key()+'-diagnosis.zip')
    for subdir in ('成品核查','语音复检'):
        reports+=list((PROJECT/'样片'/subdir).rglob('*.json'))
    with zipfile.ZipFile(name,'w',compression=zipfile.ZIP_DEFLATED) as out:
        for p in reports:
            if p.is_file():
                member=str(p.relative_to(PROJECT)) if p.is_relative_to(PROJECT) else p.name
                out.writestr(member,p.read_bytes()[-1_600_000:])
        if pronunciation.is_file():
            out.write(pronunciation,pronunciation.name)
            check = json.loads(pronunciation.read_bytes())
            if check.get('lesson') == PID:
                rows = check['phrases']
                pending = [dict(sentence=int(r['key'].rsplit(':', 1)[1]), phrase=r['position']+1,
                                printed=r['text'], issue=r['issue'])
                           for r in rows if r.get('status') == 'needs rereading']
                verified = sum(r.get('status') == 'source verified' for r in rows)
                if pending:
                    out.writestr('returned-phrases.json', json.dumps(
                        dict(lesson=PID, run=os.getenv('GITHUB_RUN_ID'), total=len(rows),
                             source_verified=verified, returned=pending), ensure_ascii=False))
                    if summary := os.getenv('GITHUB_STEP_SUMMARY'):
                        with open(summary, 'a') as stream:
                            print(f'{PID} 已核对 {verified}/{len(rows)} 个原声意群。待复核的意群如下。', file=stream)
                            for row in pending:
                                print(f"- 第{row['sentence']}句第{row['phrase']}段 · {row['printed']}", file=stream)
        clips = wp.parent/'native-master-phrases'
        for clip in sorted(clips.glob('*')):
            if clip.suffix in ('.npy', '.wav', '.json'):
                out.write(clip, 'native-master-phrases/' + clip.name)
        returned = wp.parent/'native-aac-retakes.json'
        if returned.is_file():
            out.write(returned,returned.name)
        out.writestr('run.txt',os.getenv('GITHUB_RUN_ID','')+' '+PID)
    upload('ielts-academic-aiden-cache-13-6' if is_later_book else NOTES,name,replace=not is_later_book)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('stage',choices=['plan','wait','admit','sync-notes','cached','diagnosis']);a=ap.parse_args()
    if a.stage=='plan':plan()
    elif a.stage=='wait':wait_previous()
    elif a.stage=='admit':admit()
    elif a.stage=='sync-notes':sync_notes()
    elif a.stage=='cached':print(str(cached()).lower())
    else:diagnostics()
