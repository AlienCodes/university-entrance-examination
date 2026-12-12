from lesson import *
def course():
    papers=data()
    notes=blocks('讲解.txt')
    assert list(papers)==list(notes)
    for k,t in papers.items():
        intro,*lines=notes[k];assert len(lines)==20
        t['start'],t['end']=intro.split('|')
        q=t['text']
        if k=='2022b':
            # Typesetting slips in the extracted text. No blank or choice is edited.
            q=q.replace(' Some of your',' some of your').replace(' Something you can',' something you can').replace('prioritising out activities','prioritising our activities')
        t['questions']=[]
        for i,(a,b,c,y,r) in enumerate(zip(t['answers'],t['key'],t['opts'],t['read'],lines,strict=True),1):
            clue,d,h,reason=r.split('|')
            foil=d[0];assert foil in 'ABCD' and foil!=b and len(d)>1
            before,after=q.split('{'+str(i)+'}')
            assert clue.lower() in (before+'___'+after).lower(),(k,i,clue)
            assert all(10<=len(w)<=46 and not re.search('[A-Za-z0-9]',w) for w in (h,reason)),(k,i,h,reason)
            q=before+a+after
            t['questions'].append(dict(i=i,choice=c,word=a,key=b,foil=foil,wrong=c['ABCD'.index(foil)],gloss=d[1:],hint=h,why=reason,clue=clue,cue=y,before=before,after=after))
    return papers
def signature(t):return hashlib.sha256(json.dumps(t,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
if __name__=='__main__':
    for k,t in course().items():
        print(k,t['key'],t['title'])
