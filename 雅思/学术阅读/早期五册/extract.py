"""Transform only after binding unmodified source and draft, before both slides and speech."""
HISTORY=(1,2,3,4,5,6,7,8,14,15,16,17,18,19,20,21,22,23,25,26,27,28,29)
# The essay is stored with OCR slips in the uploaded book and its online transcript.
# Preserve the source in 原稿. The book page break does not terminate sentence 26.
ERRATA={
    # C2 PDF 17 cuts off after "temporarily". Full quotation and provenance in 交接.md.
    'C2T2P1':[(24,'departments can temporarily.','departments can temporarily fill in.')],
    'C5T3P3':[(4,'of Al,','of AI,'),(5,'about Al,','about AI,'),(28,'be Al,','be AI,'),(31,'as Al.','as AI.')],
    'C3T2P2':[(41,'human health, Every','human health. Every')],
    'C3T2P3':[(9,'occupationally denned,','occupationally defined,'),(32,'Role ambiguity Role ambiguity','Role ambiguity — Role ambiguity')],
    'C3T4P1':[(33,'destructive power the old and ill; however,','destructive power. The old and ill, however,')],
    'C3T4P3':[(1,'supervision, which increases','supervision which increases')],
    'C4T4P2':[(2,'Middle-East','Middle East'),(13,'1871 as‘','1871 as ‘'),
               (20,'material remains—','material remains —'),(28,'If, then archaeology','If, then, archaeology')],
    'C3T3P1':[(2,'If is concerned','It is concerned'),
        (11,'reed boars','reed boats'),(13,'or on Arabian farmer','or an Arabian farmer'),
        (15,'if nor the earliest','if not the earliest'),
        (30,'Within this context trade and exchange, attitudes','Within this context, trade and exchange attitudes'),
        (33,'nor merely','not merely'),(33,'bur for people','but for people')],
    'C1T2P2':[(36,'frames are lilted out','frames are lifted out')],
    'C4T3P3':[(24,'what is-said','what is said')],
}
def select(pid,rows):
    if pid=='C3T1P1':
        assert len(rows)==29 and [r['n'] for r in rows]==list(range(1,30))
        return [dict(rows[number-1],n=i,source_no=number) for i,number in enumerate(HISTORY,1)]
    if pid not in ERRATA:return rows
    out=[dict(r,source_no=r['n']) for r in rows]
    for n,a,b in ERRATA[pid]:
        r=out[n-1]
        assert r['n']==n and r['en'].count(a)==1,(pid,n,a)
        r['en']=r['en'].replace(a,b)
    if pid=='C3T3P1':
        r=out[25];q=out.pop(26)
        assert r['p']==q['p']==5 and r['en'].endswith('adapt.') and q['en'].startswith('In spite of')
        r.update(en=r['en'][:-1]+' in'+q['en'][2:],source_end=q['n'])
        for j,row in enumerate(out,1):row['n']=j
    return out
