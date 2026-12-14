"""Compose the unified Episode 12 (2022 Zhejiang Jan - 病房里的并肩答卷) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_strict_outline'],
    2: ['s02_vow_quiet'],
    3: ['s03_questionnaires'],
    4: ['s04_welcoming_ideas'],
    5: ['s05_missed_meetings'],
    6: ['s06_hurry_to_ward'],
    7: ['s07_pale_apology'],
    8: ['s08_reassure_bedside'],
    9: ['s09_grateful_smile'],
    10: ['s10a_presentation', 's10b_professor_nod'],
    11: ['s11_mutual_trust'],
}

FOCUS = {
    1: 'he had drafted beforehand',
    2: 'Unwilling to make things worse',
    3: "teenagers' psychological well-being",
    4: 'stopped brushing me off',
    5: 'missed two meetings in a row',
    6: 'Shocked by the news',
    7: 'Pale against white pillows',
    8: 'handle the statistical analysis with you',
    9: 'softened into a grateful smile',
    10: 'earning an A for us both',
    11: 'Only then did I realize',
}

BUILD_PARTS = {
    1: [
        ('At our first meeting, he handed me a strict outline he had drafted beforehand,', '先发生拟稿，然后发生递交'),
        ('insisting he could handle the hypothesis alone.', '现在分词伴随扣单干性格'),
    ],
    2: [
        ('Unwilling to make things worse,', '形容词短语呼应怕搞糟心态'),
        ('I stayed quiet and vowed never to hold him back.', '并列动词写克制与坚定骨气'),
    ],
    3: [
        ("Over the following weeks, I researched teenagers' psychological well-being carefully", '扣原文研究主题，扎实投入'),
        ('and designed clear questionnaires for our experiment.', '并列动词落地实验问卷设计'),
    ],
    4: [
        ('Noticing my solid effort,', '现在分词交代破冰真实前提'),
        ('he stopped brushing me off and began welcoming my fresh suggestions.', '反转敷衍冷落，自然有分寸'),
    ],
    5: [
        ('Just as we prepared for statistical analysis, however,', '时间从句推进至统计分析'),
        ('he unexpectedly missed two meetings in a row.', '意外连续缺席，衔住院悬念'),
    ],
    6: [
        ('Shocked by the news,', '过去分词短语凝练写出震惊'),
        ('I packed our experiment notes and hurried to his ward.', '连贯动作带笔记奔赴病房'),
    ],
    7: [
        ('Pale against white pillows, the fiercely competitive classmate apologized softly,', '洁白枕旁衬苍白，反差强烈'),
        ('fearing he might ruin our shared grade.', '现在分词作伴随扣共享成绩'),
    ],
    8: [
        ('"Focus on recovering," I reassured him gently,', '贴心直接引语温和安抚搭档'),
        ('"I\'ll handle the statistical analysis with you."', '并肩接过任务破除单干执念'),
    ],
    9: [
        ('His guarded face softened into a grateful smile', '细腻神态变化定格破冰瞬间'),
        ('as we reviewed our findings together.', '时间从句描绘病床并肩核对'),
    ],
    10: [
        ('Weeks later, I presented our findings clearly before Dr. Henderson,', '清晰展示成果回扣授课教授'),
        ('earning an A for us both.', '现在分词作结果共赢优等'),
    ],
    11: [
        ('Only then did I realize why Dr. Henderson had deliberately paired us:', '部分倒装加过去完成解悬念'),
        ('genuine success grows from trust.', '凝练点睛升华合作信任主旨'),
    ],
}

BUILD_ACTIVE = {n: [0, 1] for n in range(1, 12)}

EXTRA_PHRASE_ZH = {}


def edition():
    source = json.loads((HERE / '题目.json').read_text(encoding='utf-8'))
    recap_scenes = json.loads((HERE / '原题回顾分镜.json').read_text(encoding='utf-8'))
    notes = json.loads((HERE / '原文照应.json').read_text(encoding='utf-8'))
    points = json.loads((HERE / '逐句要点.json').read_text(encoding='utf-8'))
    gloss = json.loads((HERE / '英汉对照.json').read_text(encoding='utf-8'))
    panels = json.loads((HERE / '逐句画面.json').read_text(encoding='utf-8'))
    marks = json.loads((HERE / '原句提示.json').read_text(encoding='utf-8'))
    scripts = json.loads((HERE / '配音稿.json').read_text(encoding='utf-8'))

    paragraphs = [re.split(r'(?<!Dr\.)(?<!Mr\.)(?<!Mrs\.)(?<!Ms\.)(?<=[.!?])\s+|(?<=[.!?]["”])\s+(?=[A-Z"“])', p) for p in source['原文']]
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
        heading = '踏实破冰赢得认可，临近统计却突生变故' if idx == 0 else '病房并肩卸下心防，共赢优等领悟信任'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '我们开始定期见面，商量制定我们的研究计划' if idx == 0 else '有一天，我得到消息说，他因为一场重病住院了'
        detail = (
            '磨合与转折：搭档初见递来大纲坚持单干，我保持沉默誓不拖后腿；随后认真钻研主题设计问卷赢得初步认可，正待统计分析时他却连续缺席。'
            if idx == 0 else
            '担当与升华：惊闻住院立刻带笔记赶赴病房，安抚脸色苍白致歉的搭档、主动分担统计分析，病床并肩核对终获微笑，清晰展示共赢优等并领悟信任。'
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
            cue['para2Anchor'] = '看一下第二段题目已经给出的开头'
            cue['para2MarkAnchor'] = '有一天，我得到消息说，他因为一场重病住院了'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开头就是他突然住院的消息，第一段必须写初见冷淡、踏实准备赢得初步破冰，最后在统计分析前意外连续缺席。'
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
        # Allow ellipsis-trimmed quote matching prefix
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
    review_heading = '写到这里，破冰、并肩与信任全部闭环'
    review_detail = '从递来大纲坚持单干、踏实付出赢得认可，到病房并肩完成统计、展示共赢优等，全篇照应严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s11_mutual_trust',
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
