"""Transform only after binding unmodified source and draft, before both slides and speech."""
HISTORY=(1,2,3,4,5,6,7,8,14,15,16,17,18,19,20,21,22,23,25,26,27,28,29)
# The essay is stored with OCR slips in the uploaded book and its online transcript.
# Preserve the source in 原稿. The book page break does not terminate sentence 26.
ERRATA={
    # PDF page 34 prints no preposition. Flag the editorial "with" on the
    # screen and explain it in the notes. Preserve the original PDF and source.
    'C1T1P3':[(7,'concrete strengthened steel bars','concrete strengthened with steel bars')],
    # C2 T4 P3. The native blocks on PDF pp.43-44 contain all three complete lines.
    'C2T4P3':[(10,'as varied as to whether','as varied as whether'),
               (19,'characteristic the red','characteristic red'),
               (33,'Yet many – people','Yet many people')],
    # C4 Test 4: separate the team name and the attribution from punctuation.
    'C4T4P1':[(5,'U.S.team','U.S. team'),(27,'’Yessis','’ Yessis')],
    # Highs & Lows. Keep the 46 source screens. Restore the missing stop
    # between the observations and close the gap inside the month range.
    'C3T3P3':[(22,'sunny However,','sunny. However,'),(29,'February/ March.', 'February/March.')],
    # C1 Test 2, printed pp.40–41. Repair quotation marks and hyphenation.
    'C1T2P1':[(8,'It”s','It’s'),(8,'ambiguous.’','ambiguous.”'),
              (12,'will be left handed.','will be left-handed.'),
              (18,'right sided language','right-sided language')],
    # C5, Test 2, p.49 of the PDF, space before the life dates.
    'C5T2P3':[(8,'Copernicus(1473-1543)','Copernicus (1473-1543)')],
    # C3, printed pp.88–89. Title on a separate line. Restore the book's
    # bills of enfranchisement and the closing dash of the parenthesis.
    'C3T4P2':[(3,'1906 – 14.','1906–14.'),
              (26,'the vote -depicting','the vote – depicting'),
              (28,'the bills of the enfranchisement','the bills of enfranchisement')],
    # C4, pp.47–48. Restore the spacing at quotations and two printed pauses.
    'C4T2P2':[(3,'of‘Qi’','of ‘Qi’'),(7,'worked‘hand','worked ‘hand'),
              (18,'‘ The bottom','‘The bottom'),(27,'complaints, 12%','complaints; 12%'),
              (31,'an adjunct sought','an adjunct, sought')],
    # C1, PDF 93–94. Supply the missing stop before Whether. The last
    # line prints "loaded". Editorial emendation from "logging occurs",
    # "more forests are logged" and the key to question 38, disclosed in the guide.
    'C1T4P3':[(8,'uncertainty whether','uncertainty. Whether'),
              (32,'the area that is loaded','the area that is logged')],
    # C1 PDF pp.90–91. The second independent sentence starts at Dr.
    # Preserve the count of screens and all the source words.
    'C1T4P2':[(5,'public sectors Dr','public sectors. Dr'),
              (25,'shortlists -there','shortlists — there'),(25,'barriers.’','barriers.”'),
              (26,'among employers until','among employers, until')],
    # C4 PDF 98. Retain the separation between verb and parenthesis.
    'C4T4P3':[(2,'decide(either','decide (either')],
    # C3 PDF pp.28–29. Remove the stray comma between verb and subject
    # and pair the dashes around the list before the comparison.
    'C3T1P3':[(14,'Where is, your','Where is your'),(23,'component -than','component — than')],
    # C2 PDF pp.39–40. Restore unmatched opening quotes, the unbroken
    # spelling of percentage and the transposed 'it if' in the supplied text.
    'C2T4P1':[(1,'that green consumers’','that ‘green consumers’'),
              (7,'per centage','percentage'),(12,'has not gone off the boil’','has not ‘gone off the boil’'),
              (20,'a product it if had','a product if it had'),(20,'animals -followed','animals – followed')],
    # C1 PDF 67, paragraph E. Close the phrase at "of", not within the contraction.
    'C1T3P1':[(23,'“it”s a question of crops','“it’s a question of” crops')],
    # C1 printed pp.20–21. The run-on joins two distinct historical statements.
    'C1T1P1':[(11,'about 5000 years ago In Arctic','about 5000 years ago. In Arctic'),
               (28,'smoldering','smouldering')],
    # C1 printed pp.48–49. The transcription lost sentence breaks and split
    # "contemporary Americans". The two linked screens keep the full relative clause.
    'C1T2P3':[(14,'practices new','practices. New'),
               (15,'anticipation especially through daydreaming and fantasy of','anticipation, especially through daydreaming and fantasy, of'),
               (16,'films, TV literature, magazines records and videos','films, TV, literature, magazines, records and videos'),
               (20,'photographs postcards films and so on which','photographs, postcards, films and so on, which'),
               (21,'Boorstins analysis of the pseudo event (1964) where he argues that contemporary.',"Boorstin’s analysis of the pseudo event (1964),"),
               (22,'Americans cannot','where he argues that contemporary Americans cannot'),
               (23,'the local people the mass','the local people, the mass'),
               (23,'inauthentic contrived attractions gullibly','inauthentic, contrived attractions, gullibly'),
               (25,'made says Boorstin,','made, says Boorstin,'),
               (25,'environmental bubble of','“environmental bubble” of'),
               (28,'on the other hand changing','on the other hand, changing')],

    # Cambridge 2 PDF p.9, section D has no article before 'risk'.
    'C2T1P2':[(13,'increase the risk of disease','increase risk of disease'),
               (22,'requirements (WHO, 1986).','requirements. (WHO, 1986)'),
               (32,'harmful to it (WHO, 1986).','harmful to it. (WHO, 1986)')],
    # Book 2 PDF 10–11. Keep both clauses on screen 17. The line-broken
    # 'five-year- / olds' in print has no intervening article.
    'C2T1P3':[(17,'different, Now','different. Now'),(17,'objects, and it','objects; and it'),
               (29,'five-year, the olds','five-year-olds')],
    # Printed pp. 42–43 in C4 and p. 20 in C3. These changes restore punctuation only.
    # Cambridge 4, printed pp.18–19. Restore the spaces, comma and line-end hyphen.
    'C4T1P1':[(5,'‘pure’,curriculum','‘pure’, curriculum'),(17,'Africa(given','Africa (given'),
               (39,'appreciate value','appreciate, value'),(40,'decision –makers','decision-makers')],
    'C4T2P1':[(11,'difficult to know.','difficult to know.’'),(22,'the old traditions.','the old traditions.’'),
               (26,'Linguistics department','Linguistics Department'),(37,'of our community.','of our community.’'),
               (44,'California,‘','California, ‘')],
    'C4T3P1':[(32,'relationship building','relationship-building')],
    'C3T1P2':[(22,'life giving oxygen','life-giving oxygen')],
    # Book 2 PDF page 29 prints the source note as a separate paragraph.
    'C2T3P1':[(39,'[“This article','This article'),(41,'in this way.”]','in this way.')],
    # C2 PDF 6 uses "diameter". Keep the wording of the two other unusual phrases.
    'C2T1P1':[(38,'in diametre.', 'in diameter.'),(43,'–granite','– granite')],
    # C2 PDF 17 cuts off after "temporarily". Full quotation and provenance in 交接.md.
    'C2T2P1':[(24,'departments can temporarily.','departments can temporarily fill in.')],
    'C5T3P3':[(4,'of Al,','of AI,'),(5,'about Al,','about AI,'),(28,'be Al,','be AI,'),(31,'as Al.','as AI.')],
    'C3T2P2':[(15,'farmland as losing','farmland was losing'),
               # Editorial emendation documented in 交付/剑3环境管理CD段复核.json.
               (36,'But they die rarely competitive','But they are rarely competitive'),
               (41,'human health, Every','human health. Every'),
               # See 交付/剑3环境管理F段复核.json for the independent page and its checksum.
               (48,'will be undoubtedly mean','will undoubtedly mean'),
               (51,'grown p the environments','grown in the environments'),
               (52,'countries wilt have','countries will have')],
    'C4T2P3':[(17,'signs-tail-wagging','signs—tail-wagging'),
               (38,'period’-a brief','period’—a brief'),
               (39,'children-but not infants or adults-absorb','children—but not infants or adults—absorb'),
               (41,'play,’says','play,’ says'),(45,'contexts-- predation','contexts—predation'),
               (48,'cognitive, involvement','cognitive involvement')],
    'C3T2P3':[(9,'occupationally denned,','occupationally defined,'),(32,'Role ambiguity Role ambiguity','Role ambiguity — Role ambiguity')],
    # Corroborated transcription readings, see 交付/末三篇底本校读.json.
    'C1T3P2':[(14,'land -such','land — such'),(14,'libraries -have','libraries — have'),
               (32,'house/ hotel','house/hotel'),(34,'Patnzia Vallecchi','Patrizia Vallecchi'),
               (43,'windows by rabbits.','windows by rabbits.”')],
    'C3T4P1':[(2,'proposed, Mailed and','proposed, trialled and'),
               (5,'“Zero Emission Vehicles’','“Zero Emission Vehicles”'),
               (13,'annual stationary rest','annual stationary test'),
               (34,'death, so it did','death, as it did'),
               (33,'destructive power the old and ill; however,','destructive power. The old and ill, however,')],
    'C3T4P3':[(1,'supervision, which increases','supervision which increases'),
                 (22,'‘participative programme!','‘participative programme’.'),
                 (31,'Changes in Productivity Figure 1','Changes in Productivity. Figure 1'),
                 (42,'Changes in Attitudes Although','Changes in Attitudes. Although')],
    'C4T4P2':[(2,'Middle-East','Middle East'),(13,'1871 as‘','1871 as ‘'),
               (20,'material remains—','material remains —'),(28,'If, then archaeology','If, then, archaeology')],
    'C3T3P1':[(2,'If is concerned','It is concerned'),
        (11,'reed boars','reed boats'),(13,'or on Arabian farmer','or an Arabian farmer'),
        (15,'if nor the earliest','if not the earliest'),
        (30,'Within this context trade and exchange, attitudes','Within this context, trade and exchange attitudes'),
        (33,'nor merely','not merely'),(33,'bur for people','but for people')],
    # C1, pp. 24–25. The second predicate was separated from its subject by a page turn.
    'C1T1P2':[(13,', and in the UK the Federation of Zoological Gardens of Great Britain and Ireland has',','),
               (14,'Occasionally had','and in the UK the Federation of Zoological Gardens of Great Britain and Ireland has occasionally had'),
               (20,'“if the world”s','‘if the world’s'),(21,'zoo industry the man','zoo industry — the man')],
    'C1T2P2':[(36,'frames are lilted out','frames are lifted out')],
    # The digital reprint has two mismatched closing quotes on p.69.
    'C1T3P3':[(24,'negative signal’ about','negative signal about'),(24,'the firm.’','the firm.”')],
    'C4T3P3':[(14,'‘difficult’pieces','‘difficult’ pieces'),(24,'what is-said','what is said')],
}
def supplement(pid,rows):
    # The website checked through "double figures" but omitted the last
    # paragraph of the second column. C5 PDF p.91 (printed p.90).
    if pid!='C5T4P2':return rows
    from pathlib import Path
    import hashlib
    raw=Path(__file__).with_name('补齐玻璃末段.txt').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='924e234a956d69fffb00a2ac47936df333b7ee4d5c85c2087244404816d3c014'
    assert len(rows) in (37,46) and rows[36]['en'].endswith('failures into double figures.')
    lines=raw.decode().splitlines()
    assert len(lines)==9
    if len(rows)==46:
        assert [r['en'] for r in rows[37:]]==lines
        return rows
    return rows+[dict(n=n,p=10,en=line,source_page=91) for n,line in enumerate(lines,38)]

def select(pid,rows):
    if pid=='C5T4P2':return supplement(pid,rows)
    if pid=='C3T1P1':
        assert len(rows)==29 and [r['n'] for r in rows]==list(range(1,30))
        return [dict(rows[number-1],n=i,source_no=number) for i,number in enumerate(HISTORY,1)]
    if pid not in ERRATA:return rows
    out=[dict(r,source_no=r['n']) for r in rows]
    for n,a,b in ERRATA[pid]:
        r=out[n-1]
        assert r['n']==n and r['en'].count(a)==1,(pid,n,a)
        r['en']=r['en'].replace(a,b)
    if pid=='C1T2P3':
        import re
        def words(v):
            return re.sub('[^a-z0-9]', '', ''.join(r['en'] for r in v).casefold())
        assert words(rows)==words(out) and out[20]['p']==out[21]['p']==5
    if pid=='C1T1P2':
        original=rows[12]['en']+' '+rows[13]['en'].replace('Occasionally','occasionally')
        assert out[12]['en']+' '+out[13]['en']==original
        for k in range(13,len(out)):out[k]['p']-=1
        assert out[12]['p']==out[13]['p']==4
    if pid=='C3T3P1':
        r=out[25];q=out.pop(26)
        assert r['p']==q['p']==5 and r['en'].endswith('adapt.') and q['en'].startswith('In spite of')
        r.update(en=r['en'][:-1]+' in'+q['en'][2:],source_end=q['n'])
        for j,row in enumerate(out,1):row['n']=j
    return out
