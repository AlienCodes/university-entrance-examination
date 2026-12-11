"""Build both Cambridge 9 Test 1 sample folders from the production data and hosted video pages."""
import argparse, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
from sources import FILES, HERE, folder, load, require, sha

def create(work, out):
    req=json.loads((HERE/'样本发布.json').read_text())
    out.mkdir(parents=True,exist_ok=True)
    work.mkdir(parents=True,exist_ok=True)
    repo=os.environ['GITHUB_REPOSITORY']
    run=str(req['pages_run'])
    manifest={}
    bundle=out/'Cambridge-IELTS-9-Test-1-Five-Handouts.zip'
    with ZipFile(bundle,'w',ZIP_STORED) as archive:
        for key,sig in req['signatures'].items():
            d=load(key); root=work/'lessons'; profile=work/key
            rec=work/(key+'-book.json')
            subprocess.run([sys.executable,str(HERE/'build.py'),'--id',key,'--out',str(root),'--receipt',str(rec)],check=True)
            subprocess.run(['gh','run','download',run,'-R',repo,'-n',f'ielts91-pages-{key}-{sig}','-D',str(profile)],check=True)
            pages=json.loads((profile/(key+'-pages.json')).read_text())
            pdf=profile/(key+'.pdf')
            require(pages['content_sha256']==sig and pages['id']==key and pages['pdf_sha256']==sha(pdf)
                    and pages['question_sha256']==d['question_sha256'],key+' video pages')
            lesson=root/folder(d);shutil.copyfile(pdf,lesson/FILES[0])
            require({p.name for p in lesson.iterdir()}==set(FILES),key+' five documents')
            for filename in FILES:
                path=lesson/filename
                archive.write(path,lesson.name+'/'+filename)
            manifest[key]=dict(question=d['question'],title=d['title'],run=int(run),signature=sig,
                               documents={n:sha(lesson/n) for n in FILES})
    (out/'lesson-index.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path);parser.add_argument('out',type=Path)
    a=parser.parse_args();create(a.work,a.out)
