"""Package only reviewed question/grammar PDFs and verify their printed text and source slides."""
import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_STORED
from check_study_notes import audit
from build_study_pack import inspect_guides
from study_shared_choices import audit as shared_choices

PROJECT = Path(__file__).resolve().parents[1]
PACK = PROJECT / '配套讲义'
STAGE = PACK / '13-6'
SLIDES = '视频逐屏讲义.pdf'
GUIDES = ('逐题解析.pdf', '长难句与写作句式.pdf')

def read(path):
    return json.loads(path.read_text())

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main(old_path, output):
    output.mkdir(parents=True,exist_ok=True)
    inventory=shared_choices()
    if any(row['findings'] for row in inventory['lessons']):
        raise ValueError('A shared printed answer bank needs editorial review.')
    result={}
    with ZipFile(old_path) as baseline:
        members=[p for p in baseline.namelist() if p.endswith('.pdf')]
        folders={str(PurePosixPath(p).parent) for p in members}
        if len(members)!=130 or len(folders)!=96:
            raise ValueError('The original 13–6 release has changed.')
        by_title={PurePosixPath(f).name:f for f in folders}
        for receipt in sorted((STAGE/'逐篇内容复核').glob('*.json')):
            pid=receipt.stem
            review=read(receipt)
            sp=PACK/'题目与证据'/f'{pid}.json'
            np=PACK/'教学讲解'/f'{pid}.json'
            if sha(sp.read_bytes())!=review['source_sha256'] or sha(np.read_bytes())!=review['notes_sha256']:
                raise ValueError(f'{pid} manuscript changed after review')
            source=read(sp); note=read(np)
            data=read(STAGE/'逐题纸本'/f'{pid}.json')
            official={tuple(q['numbers']):q['key'] for q in data['official_answers']}
            if set(official)!={tuple(q['numbers']) for q in source['questions']}:
                raise ValueError(pid+' missing or duplicate question group')
            for q in source['questions']:
                answers=official[tuple(q['numbers'])]
                if all(re.fullmatch(r'[A-K]|YES|NO|TRUE|FALSE|NOT GIVEN',v) for v in answers) and q['answer']!='、'.join(answers):
                    raise ValueError(f"{pid} {q['numbers']}: disagrees with printed key")
            measured,warnings=audit(np.parent,[pid])
            if warnings or measured!=review['counts']:raise ValueError((pid,measured,warnings))
            title=source['display_title'];folder=STAGE/'已排版'/title; arc=by_title[title]
            movie=read(PROJECT/'审校/Aiden/13-6/篇目'/pid/'插图成片核验.json')
            if list(inspect_guides(folder,source,note,movie))!=review['pages']:raise ValueError(pid+' PDF text/pages differ')
            materials={n:(folder/n).read_bytes() for n in GUIDES}
            materials[SLIDES]=baseline.read(f'{arc}/{SLIDES}')
            if {n:sha(v) for n,v in materials.items()}!=review['files']:raise ValueError(pid+' PDF checksum mismatch')
            result[pid]={'folder':arc,'files':materials}
        bundle=output/'reviewed-reading-handouts.zip'
        with ZipFile(bundle,'w',compression=ZIP_STORED) as z:
            for r in sorted(result.values(),key=lambda v:v['folder']):
                for name,content in r['files'].items():z.writestr(r['folder']+'/'+name,content)
        with ZipFile(bundle) as z:
            if z.testzip() or len(z.namelist())!=3*len(result):raise ValueError('Damaged supplement')
        full_folders={a for a in folders if all(a+'/'+g in members for g in GUIDES)}
        full_folders.update(v['folder'] for v in result.values())
        report={'reviewed_this_round':sorted(result),'all_passages':len(folders),'complete_passages':len(full_folders),'outstanding':len(folders-full_folders),'bundle_sha256':sha(bundle.read_bytes()),'printed_key_count':inventory['counts']['questions']}
        (output/'reviewed-reading-progress.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        if len(full_folders)==96:
            by_folder={r['folder']:r['files'] for r in result.values()}
            complete=output/'Cambridge-IELTS-13-6-Reading-288-PDFs.zip'
            with ZipFile(complete,'w',compression=ZIP_STORED) as z:
                for folder in sorted(folders):
                    for name in (SLIDES,*GUIDES):
                        key=folder+'/'+name
                        content=by_folder[folder][name] if folder in by_folder else baseline.read(key)
                        z.writestr(key,content)
            with ZipFile(complete) as z:
                if z.testzip() or len(z.namelist())!=288:raise ValueError('Incomplete final release')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('old',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args();main(args.old,args.out)
