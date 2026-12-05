"""Checkpoint the question source, editing, and final page checks of one printed reading."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

from study_paper_inputs import PACK, PROJECT, outdated_questions, prepare, read
from illustrated_answers import check_reasoning
from study_editor import generate, invoke, obj, STR, write, write_detailed_question, write_grammar_entry

REVIEW = """Review the submitted teaching note against the printed question, the fixed Cambridge answer key and the passage. Write in the language that makes the correction clearest. Review only what the note actually says. For a heading, check the section named in the question, not the subject of another section or the entire passage. For a judgment check scope, negation and comparisons; for a gap check form and printed alternatives. For grammar verify clause roles, translation and the writing example. An official option can paraphrase the passage. Do not invent requirements such as independent peer review. For a sound note return the PASS verdict alone. Use MATERIAL_ERROR only when you can name the field in the submitted note and the specific source detail that contradicts it. The printed answer is fixed; if the reasoning contradicts it, name the faulty reasoning field. A stylistic preference or another valid example is not an error."""
def review_note(payload):
    note=payload.get('explanation',payload.get('teaching'))
    fields={k:v for k,v in note.items() if isinstance(v,str) and k!='answer'}
    fields.update({f"distractor_{d['option']}":d['why'] for d in note.get('distractors',[])})
    materials=dict(payload)
    if 'question' in payload:
        q=payload['question']
        if note.get('answer') != q['answer']:
            return f"Answer differs from the printed key: {q['answer']}"
        materials['cited_sentences']=[row for row in payload['passage'] if row['n'] in note['evidence']]
        materials['printed_answer']=q['answer']
    materials['reviewable_fields']=fields
    schema={'oneOf':[
        obj({'verdict':{'type':'string','enum':['PASS']}}),
        obj({'verdict':{'type':'string','enum':['MATERIAL_ERROR']},
             'field':{'type':'string','enum':list(fields)},
             'specific_error':{'type':'string','minLength':1,'maxLength':230}})
    ]}
    for attempt in range(2):
        result=invoke(REVIEW,materials,schema,max_tokens=550,seed=721+attempt)
        if result=={'verdict':'PASS'}:
            return ''
        field=result.get('field')
        error=result.get('specific_error','').strip()
        if result.get('verdict')=='MATERIAL_ERROR' and field in fields and error:
            return f'{fields[field]} — {error}'
    raise ValueError('Review must either pass the item or identify a disputed field and the source conflict')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def reuse_notes(pid,old_source,old_notes,inputs,local):
    if not old_source.is_file() or not old_notes.is_file():return
    old=read(old_source);draft=read(old_notes);current=read(inputs)
    if draft.get('input_sha256')!=digest(old_source) or draft.get('version')!=3 or old['sentences']!=current['sentences']:return
    saved=read(local) if local.is_file() else {}
    if saved.get('input_sha256')!=digest(inputs):
        saved=dict(lesson=pid,version=3,input_sha256=digest(inputs),questions={})
    previous={q['numbers'][0]:q for q in old['questions']}
    for q in current['questions']:
        n=q['numbers'][0];label=str(n)
        if previous.get(n)!=q or label not in draft['questions'] or label in saved['questions']:continue
        note=draft['questions'][label]
        try:check_reasoning(current,q,note)
        except (KeyError,TypeError,ValueError):continue
        saved['questions'][label]=note
    if not saved.get('grammar') and draft.get('grammar'):saved['grammar']=draft['grammar']
    write(local,saved)

def edit(pid,out):
    inputs=PACK/'题目与证据'/(pid+'.json')
    cache=PACK/'13-6/编写进度'
    checked=cache/(pid+'.paper.json')
    partial=out/checked.name
    if checked.is_file():shutil.copyfile(checked,partial)
    baseline=out/(pid+'.base-source.json')
    needs_update=not inputs.is_file()
    if not needs_update:
        paper=read(PACK/'13-6/逐题纸本'/(pid+'.json'))
        needs_update=bool(outdated_questions(read(inputs),paper))
        if needs_update:shutil.copyfile(inputs,baseline)
    if needs_update:
        prepare(pid,inputs,partial)
    shutil.copyfile(inputs,out/'source.json')
    drafts=out/'notes'
    drafts.mkdir(exist_ok=True)
    local=drafts/(pid+'.json')
    saved=PACK/'教学讲解'/local.name
    write(out/'starting-notes.json', {'sha256': digest(saved) if saved.is_file() else None})
    if saved.is_file() and (not local.is_file() or read(local).get('input_sha256')!=digest(inputs)):
        shutil.copyfile(saved,local)
    reuse_notes(pid,baseline,saved,inputs,local)
    reuse_notes(pid,cache/(pid+'.previous-source.json'),cache/(pid+'.previous-notes.json'),inputs,local)
    problems={}
    try:
        generate(pid,drafts)
    except ValueError as exc:
        if not local.is_file() or read(local).get('input_sha256')!=digest(inputs):
            raise
        # The generator saves usable items incrementally; review them even if a neighbour failed.
        problems['draft']=str(exc)
    lesson=read(inputs)
    notes=read(local)
    record=out/(pid+'.review.json')
    previous=cache/record.name
    accepted=read(previous) if previous.exists() else {}
    if record.is_file():
        accepted.update(read(record))
    def check(label,payload):
        signature=hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        if accepted.get(label)==signature:return ''
        error=review_note(payload)
        if error:return error
        accepted[label]=signature
        write(record,accepted)
        return ''
    context=[{'n':i,'en':s['en'],'paragraph':s['tag'] or s['p']} for i,s in enumerate(lesson['sentences'],1)]
    for q in lesson['questions']:
        n=str(q['numbers'][0])
        if n not in notes['questions']:
            problems[n]='Missing teaching note'
            continue
        try:
            payload=dict(question=q,explanation=notes['questions'][n],passage=context)
            error=check('q'+n,payload)
            if error:
                problems[n]=error
                replacement=write_detailed_question(lesson,q,feedback=error)
                payload['explanation']=replacement
                if not check('q'+n,payload):
                    notes['questions'][n]=replacement
                    write(local,notes)
                    del problems[n]
        except ValueError as exc:
            problems.setdefault(n,str(exc))
    for i, entry in enumerate(notes.get('grammar',[])):
        n = entry['sentence']
        label = 's' + str(n)
        original = lesson['sentences'][n - 1]
        try:
            error = check(label, dict(source=original, teaching=entry))
            if error:
                problems[label]=error
                other_topics = [row['task'] for row in notes['grammar'] if row['sentence'] != n]
                replacement = write_grammar_entry(lesson, n, other_topics, feedback=error)
                if not check(label, dict(source=original, teaching=replacement)):
                    notes['grammar'][i] = replacement
                    write(local, notes)
                    del problems[label]
        except ValueError as exc:
            problems.setdefault(label,str(exc))
    write(record,accepted)
    corrections=out/(pid+'.corrections.json')
    if problems:
        write(corrections,problems)
        raise ValueError(f'{pid}: material checks to resolve {list(problems)}')
    corrections.unlink(missing_ok=True)

def render(pid,out,slides):
    from playwright.sync_api import sync_playwright
    from build_study_pack import illustrated_inputs,inspect_guides
    from study_pdfs import render as print_guides
    from check_study_notes import audit
    source=read(out/'source.json')
    notes_path=out/'notes'/(pid+'.json')
    counts,warnings=audit(notes_path.parent,[pid])
    if warnings:
        write(out/(pid+'.corrections.json'),{'explicit_answer_reviews':warnings})
        raise ValueError(f'{pid}: review printed conclusions')
    audit_dir=PROJECT/'审校/Aiden/13-6'
    index=read(audit_dir/'第13至6册视频成品核验.json')
    entry=next(s for s in index['lessons'] if s['lesson']==pid)
    if entry['filename']!=source['display_title']+'.mp4':
        raise ValueError(f'{pid}: folder title differs from released video')
    slide,movie=illustrated_inputs(pid,entry,slides)
    screen=slides/(pid+'.pdf')
    if digest(screen)!=slide['sha256'] or screen.stat().st_size!=slide['bytes']:
        raise ValueError(f'{pid}: slide PDF checksum mismatch')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM_PATH'],args=['--no-sandbox','--disable-dev-shm-usage'])
        cover=print_guides(browser,pid,notes_path.parent,out/'printed',movie,screen)
        browser.close()
    folder=out/'printed'/source['display_title']
    pages=inspect_guides(folder,source,read(notes_path),movie)
    write(out/(pid+'.layout.json'),dict(lesson=pid,counts=counts,cover=cover,guide_pages=pages,
          source_sha256=digest(out/'source.json'),notes_sha256=digest(notes_path),
          files={f.name:dict(bytes=f.stat().st_size,sha256=digest(f)) for f in folder.glob('*.pdf')}))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['edit','render'])
    parser.add_argument('pid');parser.add_argument('output',type=Path)
    parser.add_argument('--slides',type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.action=='edit':edit(args.pid,args.output)
    else:render(args.pid,args.output,args.slides)
