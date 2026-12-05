"""Bind independent human sentence-level reviews to the exact teaching material and storyboard."""
from hashlib import sha256
import re

import editorial
import writing
from lesson_storyboard import storyboard


def draft(src,source,frozen,paragraph_ok,wordcount):
    if frozen:
        d={k:v for k,v in source.items() if k!='editorial'}
        d.update(refs=src['refs'],starts=src['starts'],input_sha256=editorial.digest(source))
        d['story']=dict(d['story'],intro=src['recap'])
    else:
        if source.get('id')!=src['id']:
            raise ValueError('逐篇底稿篇号不一致')
        rows=[];teacher=source.get('teaching',{})
        for p,paragraph in enumerate(source['paragraphs'],1):
            for i,en in enumerate(paragraph,1):
                row=teacher.get(f'{p}.{i}',{})
                if not set(writing.FIELDS)<=row.keys():
                    raise ValueError(f"{src['id']} {p}.{i}: 待人工编写的教学字段未齐")
                rows.append(dict({k:row[k] for k in writing.FIELDS},en=en,paragraph=p,number=i))
        d=dict(id=src['id'],title=src['title'],paper=src['paper'],refs=src['refs'],starts=src['starts'],
               rows=rows,story=dict(source['story'],intro=src['recap']),ending=source['ending'],
               word_counts=[wordcount(' '.join(para)) for para in source['paragraphs']],
               input_sha256=editorial.digest(source),planning_note=source['notes'])
    groups=editorial.count_parts(d)
    if (not all(paragraph_ok([r['en'] for r in g],src['starts']) for g in groups) or
            d['rows']!=groups[0]+groups[1] or d['word_counts']!=[wordcount(' '.join(r['en'] for r in g)) for g in groups]):
        raise ValueError('原文段首、新增句数或字数需要校订')
    if d['id']!=src['id'] or d['story']['intro']!=src['recap'] or editorial.opening_problem(d['story']['intro']):
        raise ValueError('开场与最新手写原题回顾不一致')
    if (not writing.scenes_ok(d['story'].get('scenes')) or
            not all(writing.section_ok(d['story'].get(k),src['recap'],editorial.natural_speech) for k in ('first','second')) or
            not all(editorial.natural_speech(d['ending'].get(k)) for k in editorial.ENDING)):
        raise ValueError('段首、场景或结束语需要校订')
    for group in groups:
        for i,r in enumerate(group,1):
            issues=[writing.field_issue(k,r.get(k),r['en'],src['refs'],editorial.natural_speech) for k in writing.FIELDS]
            reason=editorial.row_problem(r,src['refs']) or next((s for s in issues if s),'')
            if i!=r['number'] or reason:raise ValueError(f"{d['id']} {r['paragraph']}.{i}: {reason}")
    return d


def binding(d,source,paper,style_file):
    digest=editorial.digest
    return dict(source_sha256=digest(source),paper_sha256=digest(paper),sample_sha256=sha256(style_file.read_bytes()).hexdigest(),
                script_sha256=digest(d),video_sha256=digest(dict(pages=storyboard(d),scenes=d['story']['scenes'],silent_tail_seconds=2)))


def form_for(d,hashes,roles):
    return dict(id=d['id'],**roles,binding=hashes,paragraphs=[dict(paragraph=p,link='',rows=[dict(number=r['number'],
            source=r['source'],evidence='') for r in group]) for p,group in enumerate(editorial.count_parts(d),1)])


def validate(d,receipt,hashes,roles):
    if receipt.get('binding')!=hashes or receipt.get('id')!=d['id']:
        raise ValueError('人工复核绑定的原题、样章、逐字稿或视频内容已经变化，需要重新审读')
    def role(name):return name.strip('/').split('/')[-1] if isinstance(name,str) else ''
    if any(role(receipt.get(k))!=roles[k] for k in ('writer','reviewer')) or roles['writer']==roles['reviewer']:
        raise ValueError('编写与审核须由该篇分工表中的两位不同编辑完成')
    parts=receipt.get('paragraphs',[])
    if len(parts)!=2:raise ValueError('需要两段独立审校意见')
    reports=[];comments=set()
    for p,(part,group) in enumerate(zip(parts,editorial.count_parts(d)),1):
        records=part.get('rows',[]);link=part.get('link','').strip()
        if part.get('paragraph')!=p or len(records)!=len(group) or not specific(link):
            raise ValueError(f'{p}: 缺少段落衔接和收束的实际审校意见')
        evidence={}
        for row,note in zip(group,records):
            text=note.get('evidence','').strip()
            if note.get('number')!=row['number'] or note.get('source')!=row['source'] or not specific(text) or text in comments:
                raise ValueError(f"{p}.{row['number']}: 逐句意见需指向实际引用、完整且确定的本句审读依据")
            evidence[str(row['number'])]=text;comments.add(text)
        reports.append(dict(link=link,evidence=evidence,fixes=[]))
    return reports


def specific(text):
    return bool(re.search(r'[一-龥]',text)) and len(text)>=10 and not re.fullmatch(r'(?:审核|核验|没有问题|通过|已核实|正确|无误|合格|符合要求|[，。；、\s])+',text)


def signed_result(d,receipt,hashes,roles,src,sample):
    reports=validate(d,receipt,hashes,roles)
    proof=dict(edition=editorial.EDITION,mode='independent-human',sha256=editorial.digest(d),
               sample_sha256=editorial.digest(sample),paper_sha256=editorial.digest(src['passage']),
               recap_sha256=editorial.digest(src['recap']),reports=reports,human_receipt_sha256=editorial.digest(receipt),binding=hashes)
    return dict(d,editorial=proof)
