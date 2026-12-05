"""Apply the teacher's recording-language corrections to the effective video/handout manuscript."""
from copy import deepcopy

from editorial import digest
from lesson_storyboard import lines, storyboard


def spoken_fields(d):
    for name in ('intro','first','second'):
        yield 'story.'+name,d['story'],name
    for row in d['rows']:
        for name in ('why','lead','craft','credit'):
            yield f"{row['paragraph']}.{row['number']}.{name}",row,name
    for name in ('problem','action','echo','question'):
        yield 'ending.'+name,d['ending'],name


def revise(original,manifest):
    pid=original['id'];proof=original['editorial'];base=proof['binding']
    if (manifest['id']!=pid or manifest['reviewed_script_sha256']!=base['script_sha256'] or
            proof['sha256']!=base['script_sha256']):
        raise ValueError(f'{pid}: 录音用词表与已签原稿不对应')
    d=deepcopy(original)
    notes={(item['field'],item['old']):item for item in manifest['lines']}
    if len(notes)!=len(manifest['lines']):raise ValueError(f'{pid}: 重复的用词修订位置')
    for address,obj,name in spoken_fields(d):
        pieces=lines(obj[name])
        for index,old in enumerate(pieces):
            if '得' not in old:continue
            entry=notes.pop((address,old),None)
            if not entry:raise ValueError(f'{pid} {address}: 原句已变化或缺少逐句决定')
            if ('keep' in entry)==('new' in entry):raise ValueError(f'{pid} {address}: 须有一项明确的编辑决定')
            if 'new' in entry:
                new=entry['new']
                if not isinstance(new,str) or not new.strip() or new==old or any('A'<=c<='Z' or 'a'<=c<='z' for c in new):
                    raise ValueError(f'{pid} {address}: 修订必须是完整的中文口播')
                pieces[index]=new
            elif not entry['keep'].strip():raise ValueError(f'{pid} {address}: 缺少保留原因')
        obj[name]=''.join(pieces)
    if notes:raise ValueError(f'{pid}: 有修订未匹配到真实口播')
    pages=storyboard(d)
    # Peter is the name of the budgie in the printed x20 prompt.
    for page in pages:
        for lang,text in page['talk']:
            if lang=='zh' and '得' in (text.replace('彼得','') if pid=='x20' else text):
                raise ValueError(f'{pid}: 新口播中仍有未经核准的“得”')
    current=d['editorial'];updated=digest({k:v for k,v in d.items() if k!='editorial'})
    video=digest(dict(pages=pages,scenes=d['story']['scenes'],silent_tail_seconds=2))
    if updated!=manifest['recording_script_sha256'] or video!=manifest['recording_video_sha256']:
        raise ValueError(f'{pid}: 实际修订稿或分镜与已复核的录音版本不同')
    current['reviewed_binding']=dict(base)
    current['binding']=dict(base,script_sha256=updated,video_sha256=video)
    current['sha256']=updated
    current['wording_revision']=dict(scope='中文录音措辞',manifest_sha256=digest(manifest),
                source_receipt_sha256=proof['human_receipt_sha256'],changed_lines=sum('new' in e for e in manifest['lines']))
    return d
