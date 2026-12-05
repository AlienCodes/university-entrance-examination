"""Ordered captions and spoken lines shared by editorial review and video production."""
import re


def lines(t):
    # Leave punctuation inside each spoken breath group. Never add a recorded inhale at a join.
    groups=[]
    for m in re.finditer(r'.+?(?:[。？！!?]+[”’」』）】]*|$)', t, flags=re.S):
        sentence=m.group()
        # Long, multi-clause explanations can exceed a comfortable continuous take.
        # Keep each printed character and cut only at a natural clause boundary.
        while len(sentence)>80:
            marks=[b.end() for b in re.finditer(r'[，；：,;:][”’」』）】]*',sentence) if 18<=b.end()<len(sentence)]
            if not marks:
                break
            cut=max((n for n in marks if n<=70),default=marks[0])
            groups.append(sentence[:cut])
            sentence=sentence[cut:]
        groups.append(sentence)
    return groups
def storyboard(d):
    pages=[]
    def card(part,topic,label,en,zh,talk,scene,phrase=''):
        pages.append(dict(part=part,topic=topic,label=label,en=en,zh=zh,talk=talk,scene=scene,phrase=phrase))
    card('审题',d['title'],'原题留下的问题','','',[('zh',d['story']['intro'])],0)
    for p in (1,2):
        part=['第一段','第二段'][p-1]; start=d['starts'][p-1]
        card(part,'从题给段首接着写','题给段首',start['en'],start['zh'],[('zh',d['story'][['first','second'][p-1]])],p-1)
        for r in [r for r in d['rows'] if r['paragraph']==p]:
            where=part+' · 第'+str(r['number'])+'句'; ref=d['refs'][r['source']]
            par,num=r['source'].split('.')
            card(where,r['question'],f'原文第{par}段 · 第{num}句',ref['en'],ref['zh'],[('zh',r['why']),('zh',r.get('lead') or '那我们就可以这样写：')],p-1)
            card(where,'把这个动作写进续写','我们写的这句话',r['en'],r['zh'],[('en',r['en'])],p)
            card(where,'这几个词在句子里起什么作用','句子里的表达',r['phrase'],r['phrase_zh'],[('en',r['phrase']),('zh',r['craft'])],p)
            card(where,'写到这里，前后怎样接上了','回看我们写的这句话',r['en'],r['zh'],[('zh',r['credit'])],p,r['phrase'])
    e=d['ending']
    card('收笔','回到开头，看看事情走到了哪一步','回看故事','',e['problem'],[('zh',e['problem']),('zh',e['action'])],2)
    card('收笔','留给下一次续写的问题','写完想一想','',e['question'],[('zh',e['echo']),('zh',e['question'])],2)
    for page in pages:
        turns=[]
        for lang,t in page['talk']:
            values=lines(t) if lang=='zh' else [t]
            if ''.join(values)!=t:raise ValueError('Split discarded text: '+t)
            turns.extend((lang,v) for v in values if v.strip())
        page['talk']=turns
    return pages

