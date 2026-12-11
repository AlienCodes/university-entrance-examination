"""Rebuild, publish and independently download-check the first-stage 72-essay release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile

import fitz
from 定稿核对 import BASELINE, ROOT, IDS, SOURCES, RUBRIC, inventory, load, require
from 排印范文 import cleaned

REPO='AlienCodes/university-entrance-examination'
TAG='ielts-writing-9-1-model-answers-v3'
STEM='Cambridge-IELTS-9-1'
ZIP=STEM+'-Manuscripts.zip'
NAMES={ZIP,STEM+'-Model-Answers.pdf',STEM+'-Marking-Reports.pdf',STEM+'-Checks.json',STEM+'-SHA256SUMS.txt'}
SIGNATURE=ROOT/'范文出版签名.json'
RENDER_SOURCES=['定稿核对.py','排印范文.py','稿本排印.css','原卷依据.json','评分依据.json','题号与页码.json','上版公开核查索引.json','核验出版.py']


def filehash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def signature():
    return {'rubric_sha256':RUBRIC['sha256'],'files':{n:filehash(ROOT/n) for n in RENDER_SOURCES},
            'lessons':inventory(IDS)}


def download(url, path):
    for attempt in range(4):
        try:
            with urlopen(Request(url,headers={'User-Agent':'IELTS-publication-verification'}),timeout=150) as response,path.open('wb') as local:
                shutil.copyfileobj(response,local,length=1048576)
            return
        except (OSError, URLError):
            if attempt==3: raise
            time.sleep(2**attempt)


def papers(dest):
    dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        previous=Path(tmp)/'published-manifest.json'
        download(BASELINE['manifest_url'],previous)
        require(filehash(previous)==BASELINE['manifest_sha256'],'previous public manifest checksum')
        previous_rows=load(previous)['lessons']
        require([r['id'] for r in previous_rows]==IDS and
                {r['id']:r['manuscript_sha256'] for r in previous_rows}==BASELINE['essays'],
                'current review is not based on the 72 released manuscripts')
        path=Path(tmp)/'originals.zip'
        download(SOURCES['source_url'],path)
        require(filehash(path)==SOURCES['source_archive_sha256'],'original paper archive hash')
        with ZipFile(path) as z:
            seen=set()
            for i in z.infolist():
                name=i.filename.rsplit('/',1)[-1]
                match=re.search(r'\d+',name);b=str(int(match[0])) if match else ''
                if not name.lower().endswith('.pdf') or b not in SOURCES['books']:continue
                require(b not in seen,(b,'ambiguous source volume'))
                dst=dest/(b+'.pdf')
                with z.open(i) as inf,dst.open('wb') as outf:shutil.copyfileobj(inf,outf,length=2**20)
                require(filehash(dst)==SOURCES['books'][b]['sha256'],(b,'original PDF hash'))
                seen.add(b)
            require(seen==set(SOURCES['books']),'all nine original volumes')
        # This edition was editorially checked against the published May 2023 PDF.
        # Use its verified bytes so a runner does not depend on the publisher's CDN.
        rubric=ROOT/'评分依据'/'IELTS-Writing-Band-Descriptors.pdf'
        require(filehash(rubric)==RUBRIC['sha256'],'archived official descriptors differ from reviewed version')


def gh(*args):
    return subprocess.check_output(['gh',*args],text=True).strip()


def asset_list(rid):
    rows=gh('api','--paginate',f'repos/{REPO}/releases/{rid}/assets?per_page=100','--jq','.[] | @json')
    return {a['name']:a for a in map(json.loads,rows.splitlines())}


def verify_pack(path,folder_checks):
    manifest=json.loads((path/(STEM+'-Checks.json')).read_text())
    require([r['id'] for r in manifest['lessons']]==IDS,'public manifest order')
    require(manifest['compared_with']==BASELINE['release'] and manifest['baseline_manifest_sha256']==BASELINE['manifest_sha256'],'edition provenance')
    signed={r['id']:r for r in json.loads(SIGNATURE.read_text())['lessons']}
    expected={}
    records={}
    for r in manifest['lessons']:
        require({k:v for k,v in r.items() if k not in ('folder','files')}==signed[r['id']],r['id'])
        require(set(r['files'])=={'中英范文.pdf','范文评分报告.pdf'},r['folder'])
        expected.update({r['folder']+'/'+n:v for n,v in r['files'].items()})
        records[r['folder']] = r
    require(len(expected)==144,'72 essay folders with two deliverables each')
    with ZipFile(path/ZIP) as z:
        combined=[STEM+'-Model-Answers.pdf',STEM+'-Marking-Reports.pdf',STEM+'-Checks.json']
        require(set(z.namelist())==set(expected)|set(combined) and len(z.namelist())==147,'archive inventory')
        for n,v in expected.items():
            raw=z.read(n)
            require(hashlib.sha256(raw).hexdigest()==v['sha256'] and len(raw)==v['bytes'],n)
            if folder_checks:
                with fitz.open(stream=raw,filetype='pdf') as d:
                    require(len(d)==v['pages'] and d.get_toc(),n)
                    folder, file = n.split('/',1)
                    item = records[folder]
                    ledger = item['reassessment']
                    essay = load(ROOT/'范文'/(item['id']+'.json'))
                    if file == '中英范文.pdf':
                        first,last=cleaned(d[0].get_text()),cleaned(d[-1].get_text())
                        require(cleaned(essay['prompt_en']) in first and cleaned(essay['prompt_zh']) in last,(n,'question text'))
                        for paragraph in essay['paragraphs']:
                            for pair in paragraph:
                                require(cleaned(pair['en']) in first and cleaned(pair['zh']) in last,(n,'published bilingual sentence',pair))
                    else:
                        summary=cleaned(d[-1].get_text())
                        require(cleaned(ledger['note']) in summary,(n,'missing current editorial conclusion'))
                        codes=['TA' if item['id'].endswith('-1') else 'TR','CC','LR','GRA']
                        rounds=[ledger['before']]
                        if 'intermediate' in ledger:
                            rounds.append(ledger['intermediate']['bands'])
                            require(cleaned(ledger['intermediate']['note']) in summary,(n,'intermediate judgement'))
                        rounds.append(ledger['after'])
                        for i,code in enumerate(codes):
                            printed=RUBRIC['criteria'][code]['name']+''.join(str(scores[i]) for scores in rounds)
                            require(cleaned(printed) in summary,(n,code,'printed grades'))
                        if ledger['changes']:
                            example=ledger['changes'][ledger['example']]
                            require(all(cleaned(s) in summary for s in (example['before_en'],' '.join(example['after_en']),example['reason'])),(n,'printed revision'))
                    if '小作文/中英范文.pdf' in n:
                        sourcepage=next((j for j in d if '原题核对页' in j.get_text()),None)
                        require(sourcepage is not None and sourcepage.get_xobjects(),(n,'visible original paper'))
        for n in combined:require(z.read(n)==(path/n).read_bytes(),n)
    return manifest


def publish(path):
    require(os.environ['GITHUB_REPOSITORY']==REPO,'target repository')
    commit=os.environ['GITHUB_SHA']
    require({p.name for p in path.iterdir()}==NAMES,'unknown release contents')
    verify_pack(path,True)
    stamps={n:(path.joinpath(n).stat().st_size,'sha256:'+filehash(path/n)) for n in NAMES}
    ep=f'repos/{REPO}/releases'
    cli=subprocess.run(['gh','api',ep+'/tags/'+TAG],capture_output=True,text=True)
    if cli.returncode==0:
        rel=json.loads(cli.stdout)
    else:
        require('404' in cli.stderr+cli.stdout,'release lookup error')
        drafts=json.loads(gh('api',ep+'?per_page=100'))
        rel=next((r for r in drafts if r['tag_name']==TAG),None)
        if rel is None:
            notes=('第9至第1册36篇小作文、36篇大作文，逐篇附中英范文和四项教学评分。以第二版实发原稿为比较依据，小作文复核原图的数值、时态与图例，大作文复核原题的限制、立场与论证。'
                   '评分报告列出第二版与第三版的逐项复评分数。修订过的篇目附原句、改写及理由，核查清单包括全部英文改动。正式考试由考官评定。\n\n'
                   '下载 Cambridge-IELTS-9-1-Manuscripts.zip 可一次取得72个按册和Test命名的文件夹、两本可检索的合订本与核查清单。')
            note_file=path.parent/'notes.json'
            note_file.write_text(json.dumps(dict(tag_name=TAG,target_commitish=commit,name='剑桥雅思学术写作 9–1册｜72篇范文与逐篇复评（第三版）',body=notes,draft=True,make_latest='false'),ensure_ascii=False))
            rel=json.loads(gh('api','--method','POST',ep,'--input',str(note_file)))
    require(rel['target_commitish']==commit,'tag belongs to a different commit')
    existing=asset_list(rel['id'])
    for n in sorted(NAMES):
        remote=existing.get(n)
        if remote and (remote['size'],remote['digest'])==stamps[n]:continue
        require(rel['draft'],n+' already published with different contents')
        gh('release','upload',TAG,str(path/n),'--repo',REPO,'--clobber')
    existing=asset_list(rel['id'])
    require(stamps=={n:(a['size'],a['digest']) for n,a in existing.items()},'remote sizes and SHA-256')
    if rel['draft']:gh('api','--method','PATCH',ep+'/'+str(rel['id']),'-F','draft=false','-f','make_latest=false')
    print(f'https://github.com/{REPO}/releases/tag/{TAG}',flush=True)


def public_readback(path):
    path.mkdir(parents=True,exist_ok=True)
    r=json.loads(gh('api',f'repos/{REPO}/releases/tags/{TAG}'));require(not r['draft'],'not published')
    assets=asset_list(r['id']);require(set(assets)==NAMES,'public release inventory')
    for n,a in assets.items():
        f=path/n;download(a['browser_download_url'],f)
        require(f.stat().st_size==a['size'] and 'sha256:'+filehash(f)==a['digest'],n)
    sums=(path/(STEM+'-SHA256SUMS.txt')).read_text().splitlines()
    require({n:d for d,n in (line.split('  ',1) for line in sums)}=={n:filehash(path/n) for n in NAMES if not n.endswith('SUMS.txt')},'public checksum listing')
    m=verify_pack(path,True)
    for name in [STEM+'-Model-Answers.pdf',STEM+'-Marking-Reports.pdf']:
        with fitz.open(path/name) as d:print(name,len(d),'pages',flush=True)
    print('PUBLIC: 72 essays, 144 individual PDFs, 36 original-question exhibits, 2 compiled PDFs',flush=True)
    return m


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['record','check','papers','publish','download']);p.add_argument('path',nargs='?',type=Path)
    args=p.parse_args()
    if args.mode=='record':SIGNATURE.write_text(json.dumps(signature(),ensure_ascii=False,indent=2)+'\n')
    elif args.mode=='check':require(signature()==json.loads(SIGNATURE.read_text()),'edition differs from confirmed review evidence')
    elif args.mode=='papers':papers(args.path)
    elif args.mode=='publish':publish(args.path)
    else:public_readback(args.path)
