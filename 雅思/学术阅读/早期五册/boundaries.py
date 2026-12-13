"""Retake only where a sentence boundary or section heading was lost by OCR."""
from extract import select
from pathlib import Path
import json,hashlib
CUTS={'C1T4P2':(5,'Dr Elisabeth Marx',.49),'C1T1P1':(11,'In Arctic North America',.52),'C3T2P2':(41,'Every year some',.49),'C3T2P3':(32,'Role ambiguity results',.55),'C3T4P1':(33,'The old and ill',.49)}
RECRUITMENT={
    5:'83f8ac7ff636a6885dd46236efec388020e211b1e7a1e62278ad13229fb74ba5',
    9:'c4b57a9e91d2244596a189fd10dd1b3693b19af6fe6474c2f6ab85cea9e619b7',
    12:'63d299cf25855df33afbb1b5e15ef0c4aa5eb7d57b5caa0873df1a02484c9f08',
}
HOTEL_LETTERS={
    2:'d4b49a996f74e17344fb4c96765ff336e5fbac8aeb1930870b724257419150d1',
    5:'05ea8e97c8ab6b760ebe1bc7086a790f60ec1aec5b8229f37c261beba681336f',
    14:'80d3bd13b20aabb476ee8cf6b283c4315f886d4729db4408e1660024972f38ae',
    26:'675535e5d3aa3a832828756c40dd8c06302ffb2891144e3a8725fd430d609870',
    29:'ecd169b63ae4de88ea4c6cafda6b2ce3552f5b0f9854a19bdccaf42fe28a8c78',
    41:'8a654d70b2533537cf87dd7245fd4752bd7e12c0e9c7afcab8c8ba83663455f3',
}
# C1, printed pp. 28 and 29. Preserve the two inflections in the actual recording.
ARCHITECTURE={
    23:'2e95b608c7fe6f8361f8563756214769377dd108b8f6fcfd8d15810aab65b76e',
    35:'89f1cd4e271caed51cd2b3629069aeb15f071a8bae95d9075a5bc2238592ce38',
}
AI_RETAKES=(4,5,28,31,43)
def split(pid,rows):
    n,anchor,gap=CUTS[pid]
    r=select(pid,rows)[n-1]
    text=r['en']
    assert r['n']==n and text.count(anchor)==1
    a,b=text.split(anchor)
    assert a.endswith(('. ','— '))
    return r,[a.strip().removesuffix(' —').rstrip('.')+'.',anchor+b],gap

def accepted(pid,n,diff,heard=''):
    # The English ASR tokenizer strips é. Require the complete proper name
    # in the raw transcription, rejecting actual missing or changed words.
    if (pid,n)==('C1T4P2',12):
        import re
        if not re.search(r'(?i)\b(?:Korn|Corn)[, /]+Ferry[, /]+Carr?é[, /]+Orban International[.!]?$',
                         heard.strip()):
            if diff and any(pair[1] in ('carr','car') for pair in diff):return False
        elif diff:
            return all(tuple(x) in {('korn','corn'),('carre','car'),('carre','carr')} for x in diff)
    if (pid,n)==('C2T2P2',24):
        # Check the whole sentence. Keep spelling variants of the two names
        # for a subsequent listening pass, never the extra syllable "Aroundtree".
        import re
        a=re.sub(r"[^a-z ]"," ",heard.lower())
        a=' '.join(a.split())
        return bool(re.fullmatch(r'many firms now have their own translation services to take just one example in britain (?:rowntree|rountree|roundtree|round tree|rown tree|roun tree) mack?intosh now publish their documents in six languages english french german dutch italian and (?:xhosa|khosa|kosa|kawsa|cosa|ko sa)',a))
    if (pid,n)==('C1T3P3',25):
        import re
        if not re.match(r'(?i)^(?:lotte|lotta|lota|lata|ladda|lottah|lottie)[ -](?:bailyn|balin|bailin|baylin|baylen|baylyn|baylynn|baileyn)\b',heard.strip()):return False
        # A spelling variant of the proper name still requires listening.
        return not diff or (len(diff)==1 and diff[0][0] in ('lotte','bailyn','lotte bailyn') and
                            len(diff[0][1].split())==len(diff[0][0].split()))
    if not diff:return True
    if (pid,n)==('C2T3P3',6):
        # ASR fuses day-care and normally uses American spelling.
        return len(diff)==1 and tuple(diff[0]) in {('day care centres','daycare centers'),
                ('day care centres','daycare centres'),('centres','centers'),('day care','daycare')}
    if pid=='C1T4P2':
        # ASR cannot distinguish these homophones. Never accept Mark for Marx.
        equivalences={5:{('elisabeth marx','elizabeth marks'),('elisabeth','elizabeth'),('marx','marks')},
                      9:{('marx','marks')},
                      12:{('korn','corn'),('carre','caray'),('carre','carré'),('carre','carry'),('carre','carey'),('carre','carray')}}
        return all(tuple(x) in equivalences.get(n,set()) for x in diff)
    if (pid,n)==('C1T1P1',11):return diff==[['sulphur','sulfur']]
    if (pid,n)==('C1T2P3',21):return diff in ([['boorstin','borstin']], [['boorstin','boorstein']], [['boorstin','borston']])
    if (pid,n)==('C1T1P3',35):return diff==[['favours','favors']]
    if (pid,n)==('C2T2P1',5):return diff==[['organisation','organization']]
    if (pid,n)==('C5T2P2',8):return diff==[['hah','ha']]
    if (pid,n)==('C2T1P2',13):return diff==[['behaviours','behaviors']]
    if (pid,n)==('C4T4P2',13):return diff==[['summarised','summarized']]
    if (pid,n)==('C5T3P3',28):return diff==[['characterises','characterizes']]
    # Homophones in the isolated heading and the term repeated in the body.
    if (pid,n)==('C3T2P3',32):return len(diff)<=2 and all(d==['role','roll'] for d in diff)
    return False
def hotel_five(text):
    # AHI is the subject of "decided". Treating the final I as a pronoun
    # changes the meaning, even if the normalised transcript matches.
    import re
    return bool(re.search(r'(?i)\bAHI decided\b',text) and re.search(r'(?i)\bat SAH[.!]?$',text.strip()))

def pickup(pid,only=None):
    from read import B,v,np,spell
    rows=json.loads((B/'备选'/f'{pid}.json').read_text())
    assert [r['en'] for r in rows]==sum(json.loads((B.parent/'原稿'/f'{pid}.json').read_text())['paragraphs'],[])
    if only is None:
        row,clauses,gap=split(pid,rows)
    else:
        assert (pid=='C1T4P2' and only in (9,12)) or (pid=='C1T2P3' and only in (21,22)) or (pid=='C1T1P3' and only in ARCHITECTURE) or (pid=='C2T2P1' and only in HOTEL_LETTERS) or (pid=='C5T3P3' and only in AI_RETAKES) or (pid,only) in {('C3T4P2',3),('C3T4P2',28),('C2T3P3',6),('C4T2P2',20),('C1T4P3',8),('C1T4P3',32),('C2T2P2',24),('C2T2P1',24),('C3T2P3',9),('C4T4P2',13),('C1T1P2',13),('C1T1P2',14),('C2T3P1',7),('C4T1P3',29),('C5T2P2',14),('C2T1P3',17),('C2T1P3',29),('C2T1P2',13)}
        row=select(pid,rows)[only-1];gap=0
        clauses=[row['en'].replace('AI','A I').replace('HAL-like','Hal-like')]
        if (pid,only)==('C1T4P2',12):
            clauses=[row['en'].replace('Korn/Ferry/Carre/Orban','Korn, Ferry, Carre, Orban')]
        if pid=='C2T2P1' and only in HOTEL_LETTERS:
            from read import reading_cue
            clauses=[reading_cue(pid,row['en'])]
            if only==5:clauses[0]=clauses[0].replace('A H I decided','AHI decided')
            assert clauses[0]!=row['en']
        if (pid,only)==('C4T1P3',29):
            assert row['en']=='For example, we asked: What goes with soft?'
            clauses=['For example, we asked, “What goes with ‘soft’?”']
        if pid=='C1T2P3':
            assert (only==21 and row['en'].endswith('(1964),')) or (only==22 and 'contemporary Americans' in row['en'])
            clauses=[row['en'].replace('(1964),',', 1964.')]
        if pid=='C1T1P3':
            assert ('high-rises seemed to offer' if only==23 else 'design that reflects a growing') in row['en']
            clauses=[row['en'].replace('Mass produced,','Mass-produced,').replace('smaller scale building','smaller-scale building')]
        if pid=='C1T1P2':
            clauses=[row['en'].replace('(AAZPA)','(A A Z P A)').replace('the UK','the U K')]
    n=row['n'];expected=spell(row['en']);key=f'{pid}-{n}'
    assert not v.diff(expected,' '.join(map(spell,clauses)))
    waves=[];notes=[]
    for j,c in enumerate(clauses):
        cue=spell(c)
        best=None
        order=(1,0,2) if (pid,n)==('C1T4P2',12) else range(8 if pid=='C1T4P2' else 5)
        for a in order:
            if (pid,n)==('C2T2P2',24):
                cue=expected.replace('Rowntree',('Rountree','Rountree','Rowntree','Rown Tree','Rountree')[a]).replace('Xhosa',('Khosa','Kawsa','Kosa','Khosa','Kosa')[a])
                assert accepted(pid,n,v.diff(expected,cue),cue)
            if (pid,n)==('C1T4P2',9) and a>=3:
                cue=expected.replace('Marx said','Marx, said')
                assert not v.diff(expected,cue)
            if (pid,n)==('C5T2P2',14):
                assert expected.startswith('Kant and Freud felt')
                cue=expected.replace('Kant and Freud',('Kant, and Freud','Kant and Freud','Kant — and Freud','Kant, and Freud','Kant and Freud')[a])
                assert not v.diff(expected,cue)
            seed=int(hashlib.sha256(('boundary-v1/'+key+cue).encode()).hexdigest()[:7],16)+a
            x=v.record(cue,key,seed,pad_short=False)
            wps=len(cue.split())/(len(x)/v.HZ)
            words=v.hear(x)
            print(pid,n,j,a,words,wps,v.diff(cue,words),flush=True)
            diff=v.diff(cue,words)
            if not words or v.breath_check(x,v.HZ):continue
            if not accepted(pid,n,diff,words):continue
            if (pid,n)==('C2T2P1',5) and not hotel_five(words):continue
            if not (1.1<wps<3.9) or not np.isfinite(x).all():continue
            cost=abs(wps-2.75)
            if best is None or cost<best[0]:best=(cost,x,dict(cue=cue,seed=seed,wps=wps,asr=words))
            if cost<.65:break
        assert best,(pid,n,j,cue)
        waves.append(best[1]);notes.append(best[2])
    y=waves[0] if not gap else np.concatenate([waves[0],np.zeros(round(gap*v.HZ),dtype=np.float32),waves[1]])
    f=Path('boundaries')/pid/f'{n:03}.flac'
    f.parent.mkdir(parents=True,exist_ok=True)
    v.cache_take(f,y)
    y,hz=v.sf.read(f,dtype='float32')
    text=v.hear(y)
    diff=v.diff(expected,text)
    assert hz==v.HZ and text and accepted(pid,n,diff,text) and not v.breath_check(y,hz),(pid,n,text)
    if (pid,n)==('C2T2P1',5):assert hotel_five(text)
    m=dict(n=n,k=key,p=row['p'],text=row['en'],read=expected,asr=text,diff=diff,gap=gap,clips=notes,
           profile=v.IDENTITY,speaker=v.SPEAKER,sha=v.sha(f))
    f.with_suffix('.json').write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')

if __name__=='__main__':
    import traceback
    errors=[]
    import sys
    targets=[('C5T3P3',n) for n in AI_RETAKES] if sys.argv[1:]==['ai'] else [(p,None) for p in CUTS if p not in ('C1T1P1','C1T4P2')]
    if sys.argv[1:]==['scanners']:targets=[('C2T3P3',6)]
    if sys.argv[1:]==['suffrage']:targets=[('C3T4P2',3),('C3T4P2',28)]
    if sys.argv[1:]==['clinics']:targets=[('C4T2P2',20)]
    if sys.argv[1:]==['population']:targets=[('C1T4P3',8),('C1T4P3',32)]
    if sys.argv[1:]==['languages']:targets=[('C2T2P2',24)]
    if sys.argv[1:]==['recruitment']:targets=[('C1T4P2',12)]
    if sys.argv[1:]==['heading']:targets=[('C3T2P3',None)]
    if sys.argv[1:]==['hotel']:targets=[('C2T2P1',24)]
    if sys.argv[1:]==['role']:targets=[('C3T2P3',9)]
    if sys.argv[1:]==['laugh']:targets=[('C5T2P2',8),('C5T2P2',14)]
    if sys.argv[1:]==['letters']:targets=[('C2T2P1',n) for n in HOTEL_LETTERS]
    if sys.argv[1:]==['hotel-five']:targets=[('C2T2P1',5)]
    if sys.argv[1:]==['fire']:targets=[('C1T1P1',None)]
    if sys.argv[1:]==['tourism']:targets=[('C1T2P3',21),('C1T2P3',22)]
    if sys.argv[1:]==['architecture']:targets=[('C1T1P3',n) for n in ARCHITECTURE]
    if sys.argv[1:]==['health']:targets=[('C2T1P2',13)]
    if sys.argv[1:]==['children']:targets=[('C2T1P3',17),('C2T1P3',29)]
    if sys.argv[1:]==['soft']:targets=[('C4T1P3',29)]
    if sys.argv[1:]==['nursing']:targets=[('C2T3P1',7)]
    if sys.argv[1:]==['zoo']:targets=[('C1T1P2',n) for n in (13,14)]
    if sys.argv[1:]==['tylor']:targets=[('C4T4P2',13)]
    for pid,n in targets:
        try:
            if (pid,n)==('C5T2P2',8):
                from joke_take import retake
                retake()
            else:pickup(pid,n)
        except Exception:
            traceback.print_exc()
            errors.append((pid,n))
    if errors:raise SystemExit(errors)
