"""Compose the unified Episode 14 (2021 Zhejiang June - 第一份工钱里的成长) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_counting_bills'],
    2: ['s02_dread_grandpa_memory'],
    3: ['s03_enter_kitchen_clutch'],
    4: ['s04_mutter_unfair_table'],
    5: ['s05_parents_worried_glance'],
    6: ['s06_boy_realization_table'],
    7: ['s07_dad_rough_hands'],
    8: ['s08_dad_quiet_devotion'],
    9: ['s09_set_bills_contribute'],
    10: ['s10a_mom_relief_smile', 's10b_dad_slides_cash_back'],
    11: ['s11_warm_family_finale'],
}

FOCUS = {
    1: 'I had earned through two tiring weeks',
    2: 'Grandpa Albert had taken Dad’s wages',
    3: 'clutching the envelope tightly',
    4: 'giving up my pay felt unfair',
    5: 'exchanged a worried glance',
    6: 'avoiding family responsibility',
    7: 'Dad’s rough hands',
    8: 'Quiet as he was',
    9: 'I’ll contribute and return to the field',
    10: 'keeping a small share',
    11: 'Only then did I realize',
}

BUILD_PARTS = {
    1: [
        ('Counting the crisp bills I had earned through two tiring weeks of spraying weeds,', '先发生挣钱，过去完成时'),
        ('I smiled proudly.', '然后发生微笑，自豪感满溢'),
    ],
    2: [
        ('Yet recalling how Grandpa Albert had taken Dad’s wages,', '转折回扣爷爷收钱往事'),
        ('I dreaded losing my money to household expenses.', '动名词写出担忧贴补家用'),
    ],
    3: [
        ('That evening, I entered the kitchen where Dad and Mom sat,', '定语从句自然请出双亲'),
        ('clutching the envelope tightly.', '伴随分词写透戒备心理'),
    ],
    4: [
        ('When Dad asked about more farm work,', '时间从句接住续工伏笔'),
        ('I muttered that giving up my pay felt unfair.', '低声嘟囔道出心底不公'),
    ],
    5: [
        ('At my bitter words, Mom fell silent,', '介词短语触发母亲沉默'),
        ('while Dad sighed softly and exchanged a worried glance with her.', '对比轻叹对视无缝衔下段'),
    ],
    6: [
        ('They were not after my pay;', '地道表达干脆打破误解'),
        ('they feared I might grow up avoiding family responsibility.', '点破忧虑直扣成长担当'),
    ],
    7: [
        ('Seeing Dad’s rough hands from years of driving his livestock truck,', '现在分词聚焦卡车粗糙手'),
        ('I felt deeply ashamed.', '四词收束写出真切羞愧'),
    ],
    8: [
        ('Quiet as he was,', '让步倒装呼应沉默人设'),
        ('he had supported our household since fourteen without complaint.', '过去完成致敬半生坚守'),
    ],
    9: [
        ('Swallowing my pride, I set the bills down and said,', '放下倔强郑重放上工钱'),
        ('“I’ll contribute and return to the field.”', '真诚引语双收家用与农活'),
    ],
    10: [
        ('Mom smiled in relief;', '简洁明快写透母亲释怀'),
        ('Dad proudly slid most of the cash back, keeping a small share.', '推回大半只留成长纪念'),
    ],
    11: [
        ('Only then did I realize', '部分倒装结构压轴点睛'),
        ('that surpassing Dad meant not merely school success, but his quiet devotion.', '平行对照回扣超越伏笔'),
    ],
}

BUILD_ACTIVE = {n: [0, 1] for n in range(1, 12)}

EXTRA_PHRASE_ZH = {}


def _split_sentences(para):
    """Split English paragraph into sentences without splitting inside double-quoted dialogue."""
    out = []
    buf = []
    in_quote = False
    i = 0
    n = len(para)
    while i < n:
        ch = para[i]
        buf.append(ch)
        if ch in ('“', '"'):
            in_quote = not in_quote
        elif ch == '”':
            in_quote = False
        if not in_quote and ch in '.!?”':
            # Look ahead: sentence boundary if followed by whitespace + uppercase/opening quote
            if ch in '.!?' or (ch == '”' and len(buf) >= 2 and buf[-2] in '.!?'):
                j = i + 1
                while j < n and para[j] == ' ':
                    j += 1
                if j < n and j > i + 1 and (para[j].isupper() or para[j] in '“"'):
                    # Avoid abbreviations like Dr. / Mr. / Mrs. / Ms.
                    tail = ''.join(buf[-4:])
                    if not re.search(r'(?:Dr|Mr|Ms|Mrs)\.$', tail):
                        out.append(''.join(buf).strip())
                        buf = []
                        i = j
                        continue
        i += 1
    rem = ''.join(buf).strip()
    if rem:
        out.append(rem)
    return out


def edition():
    source = json.loads((HERE / '题目.json').read_text(encoding='utf-8'))
    recap_scenes = json.loads((HERE / '原题回顾分镜.json').read_text(encoding='utf-8'))
    notes = json.loads((HERE / '原文照应.json').read_text(encoding='utf-8'))
    points = json.loads((HERE / '逐句要点.json').read_text(encoding='utf-8'))
    gloss = json.loads((HERE / '英汉对照.json').read_text(encoding='utf-8'))
    panels = json.loads((HERE / '逐句画面.json').read_text(encoding='utf-8'))
    marks = json.loads((HERE / '原句提示.json').read_text(encoding='utf-8'))
    scripts = json.loads((HERE / '配音稿.json').read_text(encoding='utf-8'))

    paragraphs = [_split_sentences(p) for p in source['原文']]
    assert len(recap_scenes) == 12
    assert len(notes['sentences']) == len(points) == len(gloss) == len(panels) == len(scripts['builds']) == 11

    cues = []
    lines = []

    def add(cue, spoken):
        cues.append(cue)
        lines.append(spoken)

    # 1. Original-story illustrated scene-by-scene recap (6 two-row screens, 12 scenes)
    total_screens = len(recap_scenes) // 2
    for idx, sc in enumerate(recap_scenes):
        pair_no = idx // 2 + 1
        row_idx = idx % 2
        upper_scene = recap_scenes[idx - 1] if row_idx == 1 else None
        add(dict(
            chapter='原题剧情回顾',
            num=0,
            kind='recap',
            recapId=sc['id'],
            screen=pair_no,
            totalScreens=total_screens,
            row=row_idx,
            paragraph=sc['paragraph'],
            art=sc['art'],
            heading=sc['title'],
            detail=sc['detail'],
            upper=dict(
                paragraph=upper_scene['paragraph'],
                art=upper_scene['art'],
                heading=upper_scene['title'],
                detail=upper_scene['detail'],
            ) if upper_scene else None,
        ), sc['voice'])

    def add_given(idx):
        ch = '第一段' if idx == 0 else '第二段'
        heading = '手捧工钱自豪转忐忑，厨房怨言引发双亲担忧' if idx == 0 else '读懂父爱粗糙大手，放下倔强悟透真正超越'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '工钱终于发下来了' if idx == 0 else '我立刻明白了父母在担心什么'
        detail = (
            '护钱与心结：先写数着两周除草挣来的钞票满心自豪，却因想起爷爷收钱往事而不安；傍晚攥紧信封走进厨房请出双亲，借爸爸询问农活嘟囔不公，以妈妈沉默、爸爸轻叹对视收尾。'
            if idx == 0 else
            '醒悟与升华：点破父母并非图钱而是担忧逃避责任；望见爸爸开卡车磨得粗糙的双手深感羞愧，以让步倒装致敬其半生坚守，主动放钱续工，爸爸推回大半，倒装点明真正超越。'
        )
        cue = dict(
            chapter=ch,
            num=0,
            kind='given',
            heading=heading,
            detail=detail,
            locator=locator,
            sourcePairs=[(source['开头语'][idx], source['开头语译文'][idx])],
            marks=[dict(en=source['开头语'][idx], zh=source['开头语译文'][idx], anchor=anchor, at=1.2)],
            logic=detail,
        )
        if idx == 0:
            cue['para2Preview'] = (source['开头语'][1], source['开头语译文'][1])
            cue['para2Anchor'] = '看一下题目已经给出的第二段开头'
            cue['para2MarkAnchor'] = '我立刻明白了父母在担心什么'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场就是我立刻明白了父母在担心什么，第一段必须把爸爸妈妈请进同一画面，并用少年的怨言引出双亲担忧的眼神。'
        add(cue, scripts['given'][idx])

    def add_sentence(n):
        ch = '第一段' if n <= 5 else '第二段'
        d = gloss[n - 1]
        panel = panels[n - 1]
        row = notes['sentences'][n - 1]
        point = points[n - 1]
        en_full = ' '.join(e for e, _ in d['pairs'])
        zh_full = ''.join(z for _, z in d['pairs'])
        parts = [[e, w] for e, w in BUILD_PARTS[n]]
        phrase_zh = {e: z for (e, _), z in zip(parts, d['gloss'], strict=True)} | EXTRA_PHRASE_ZH

        p, s = row['p'], row['s']
        orig = paragraphs[p - 1][s - 1]
        quote = row.get('quote', orig)
        quote_clean = quote.rstrip('….')
        assert quote_clean in orig, (n, quote, orig)
        for anc in row.get('stepAnchors', []):
            assert anc in row['spoken'], (n, anc)
        locator = f'原文第{p}段 · 第{s}句' + (' · 节选' if quote != orig else '')
        mk_list = []
        for m_en, m_zh, m_anc in marks[str(n)]:
            assert m_en in quote and m_zh in row['zh'] and m_anc in row['spoken'], (n, m_en, m_zh, m_anc)
            mk_list.append(dict(en=m_en, zh=m_zh, anchor=m_anc, at=1.0))

        base = dict(
            chapter=ch,
            num=n,
            en=en_full,
            zh=zh_full,
            pairs=d['pairs'],
            gloss=d['gloss'],
            parts=parts,
            phraseZh=phrase_zh,
            focus=FOCUS[n],
            heading=panel['title'],
            detail=panel['detail'],
            scene=ART_SEQ[n][0],
        )

        # 1. evidence
        add(dict(
            base,
            kind='evidence',
            heading=row['q'],
            sourceEn=quote,
            sourceZh=row['zh'],
            sourceFull=orig,
            locator=locator,
            logic=row['logic'],
            steps=row['steps'],
            stepAnchors=row['stepAnchors'],
            marks=mk_list,
            para2Preview=(source['开头语'][1], source['开头语译文'][1]) if n == 5 else None,
        ), [row['spoken']])

        # 2. example
        add(dict(base, kind='example', artSeq=ART_SEQ[n]), '整句')

        # 3. build (2 focused craft cards)
        for act_idx, b_spoken in zip(BUILD_ACTIVE[n], scripts['builds'][n - 1], strict=True):
            for item in b_spoken:
                if isinstance(item, str) and re.search(r'[A-Za-z]', item):
                    assert item in phrase_zh, (n, item)
            add(dict(base, kind='build', active=act_idx), b_spoken)

        # 4. check
        for kw in point.get('whyHighlights', []):
            assert kw in point['why'], (n, kw)
        add(dict(
            base,
            kind='check',
            heading=point['title'],
            why=point['why'],
            whyHighlights=point.get('whyHighlights', []),
            chronology=bool(point.get('chronology')),
        ), point['spoken'])

    # Paragraph 1 (Sentences 1-5)
    add_given(0)
    for n in range(1, 6):
        add_sentence(n)

    # Paragraph 2 (Sentences 6-11)
    add_given(1)
    for n in range(6, 12):
        add_sentence(n)

    # Review & grounded methodology sign-off (Rule 16: <=19 chars heading, <=48 chars detail!)
    counts = [
        sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    review_heading = '写到这里，心结、醒悟与担当全部闭环'
    review_detail = '从手捧工钱生出怨气，到望见粗糙大手主动分担并悟透超越父亲，全篇伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s11_warm_family_finale',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    # Permanent hard bans (Rules 13, 18, 21)
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    assert '习语' not in dump_all, 'PERMANENT BAN: 习语 detected!'
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    assert '原文里' not in dump_all, 'PERMANENT BAN: use 原文中 instead of 原文里!'
    assert '又有' not in dump_all, 'PERMANENT BAN: avoid 又有!'
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
