"""Save each complete or partial edition record without replacing checked PDFs with a draft."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from study_paper_inputs import PACK, read, paper_cache_valid, paper_checkpoint, outdated_questions
from study_editor import write

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def copy(source, dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,dest)

def preserve_notes(directory, pid, notes, dest):
    incoming = read(notes)
    if dest.is_file() and sha(dest) != sha(notes):
        start = directory/'starting-notes.json'
        if start.is_file():
            changed = sha(dest) != read(start)['sha256']
        else:
            # Older failed jobs saved partial notes but no starting hash or review.
            changed = not any((directory/(pid+suffix)).exists() for suffix in ('.review.json', '.layout.json'))
        current = read(dest)
        if changed and (current.get('input_sha256'), current.get('version')) == (
                incoming['input_sha256'], incoming['version']):
            for number, detail in incoming['questions'].items():
                current['questions'].setdefault(number, detail)
            grammar = current.setdefault('grammar', [])
            used = {row['sentence'] for row in grammar}
            for row in incoming.get('grammar', []):
                if len(grammar) < 3 and row['sentence'] not in used:
                    grammar.append(row)
                    used.add(row['sentence'])
            if current != incoming:
                if current != read(dest):
                    write(dest, current)
                return False
    copy(notes, dest)
    return True

def preserve(root):
    stage=PACK/'13-6'
    for directory in sorted(root.iterdir(),key=lambda p:int(p.name.rsplit('-',1)[1])):
        match=re.fullmatch(r'study-edition-(C(?:[6-9]|1[0-3])T[1-4]P[1-3])-\d+',directory.name)
        if not match:raise ValueError(directory.name)
        pid=match[1]
        finished=stage/'版式核验'/(pid+'-定稿.json')
        if finished.exists():continue
        src=directory/'source.json'
        source_dest=PACK/'题目与证据'/(pid+'.json')
        paper=stage/'逐题纸本'/(pid+'.json')
        paper_record=read(paper)
        partial=directory/(pid+'.paper.json')
        if partial.is_file():
            cached=read(partial)
            current_sha=sha(paper)
            dest=stage/'编写进度'/partial.name
            if cached['paper_sha256'] not in (current_sha, paper_record.get('previous_paper_sha256')):
                raise ValueError(pid+' paper changed')
            updated=paper_checkpoint(paper_record,current_sha,cached)
            if dest.is_file():
                # Jobs may finish after a more complete transcription has been committed.
                saved=paper_checkpoint(paper_record,current_sha,read(dest))['questions']
                for key in paper_record['official_answers']:
                    number=key['numbers'][0]
                    label=str(number)
                    if label not in saved:
                        continue
                    group=next(g for g in paper_record['groups'] if g['first']<=number<=g['last'])
                    scan='\n'.join(paper_record['original_question_pages'][str(i)] for i in group['pdf_pages'])
                    if paper_cache_valid(saved[label],key,group,scan=scan):
                        updated['questions'][label]=saved[label]
            dest.parent.mkdir(parents=True,exist_ok=True)
            write(dest,updated)
        if src.exists():
            source=read(src)
            if source['lesson']!=pid:raise ValueError(pid+' paper source changed')
            rejected=outdated_questions(source,paper_record)
            baseline=directory/(pid+'.base-source.json')
            concurrent_edit=(source_dest.exists() and sha(source_dest)!=sha(src) and
                             (not baseline.is_file() or sha(baseline)!=sha(source_dest)))
            if rejected or concurrent_edit:
                cache=stage/'编写进度'
                copy(src,cache/(pid+'.previous-source.json'))
                previous_notes=directory/'notes'/(pid+'.json')
                if previous_notes.is_file() and read(previous_notes)['input_sha256']==sha(src):
                    copy(previous_notes,cache/(pid+'.previous-notes.json'))
                write(cache/(pid+'.corrections.json'),{'printed_type':rejected,'source_sha256':sha(src)})
                continue
            copy(src,source_dest)
        notes=directory/'notes'/(pid+'.json')
        if notes.is_file():
            if not src.is_file() or read(notes)['input_sha256']!=sha(src):raise ValueError(pid+' notes source mismatch')
            if not preserve_notes(directory,pid,notes,PACK/'教学讲解'/notes.name):
                # A review or PDF from this job only certifies the exact draft it rendered.
                continue
        for suffix in ['review','corrections']:
            f=directory/(pid+'.'+suffix+'.json')
            if f.exists():copy(f,stage/'编写进度'/f.name)
        proof=directory/(pid+'.layout.json')
        if not proof.exists():continue
        report=read(proof)
        if report['source_sha256']!=sha(src) or report['notes_sha256']!=sha(notes):raise ValueError(pid+' layout mismatch')
        name=read(src)['display_title']
        files=report['files']
        if set(files)!={'逐题解析.pdf','长难句与写作句式.pdf'} or Path(name).name!=name:raise ValueError(pid+' filenames')
        for leaf,expected in files.items():
            pdf=directory/'printed'/name/leaf
            if pdf.stat().st_size!=expected['bytes'] or sha(pdf)!=expected['sha256']:raise ValueError(pid+' PDF checksum')
            copy(pdf,stage/'已排版'/name/leaf)
        copy(proof,finished)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('artifacts',type=Path)
    preserve(p.parse_args().artifacts)
