"""Compose the unified Episode 10 (2022 New Gaokao I/II - 站上起跑线的大卫) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_pat_shoulder'],
    2: ['s2_whisper_fear'],
    3: ['s3_warm_reassurance'],
    4: ['s4_courage_eyes'],
    5: ['s5_rise_to_run'],
    6: ['s6_whistle_start'],
    7: ['s7_trip_and_rise'],
    8: ['s8_emerge_pines'],
    9: ['s9_cheers_erupt', 's9_final_push'],
    10: ['s10_break_tape'],
    11: ['s11_proud_tears'],
}

FOCUS = {
    1: 'had never missed a single practice',
    2: 'kids from other schools might laugh at him',
    3: 'always finish what you start',
    4: 'steady courage replaced his doubt',
    5: 'heading toward the trail',
    6: 'rocked bravely forward',
    7: 'rose without hesitation',
    8: 'emerged from the tall pines',
    9: 'thunderous cheers erupted from all seven schools',
    10: 'flashed his usual big toothy smile',
    11: 'it was his determination, not speed',
}

BUILD_PARTS = {
    1: [
        ('Patting his shoulder gently, I reminded him', '然后发生：轻拍肩膀提醒'),
        ('that he had never missed a single practice.', '先发生：赛前从未缺席训练'),
    ],
    2: [
        ('Looking down at his shoes,', '现在分词呼应低头回避神态'),
        ('he whispered that kids from other schools might laugh at him.', '轻声倾诉引出害怕嘲笑心结'),
    ],
    3: [
        ('“It doesn’t matter how long it takes,” I said warmly,', '形式主语温和拆解速度焦虑'),
        ('“because you always finish what you start.”', '原因从句回扣每次完赛底气'),
    ],
    4: [
        ('Slowly lifting his eyes to mine,', '现在分词化解段首回避僵局'),
        ('David drew a deep breath as steady courage replaced his doubt.', '无灵主语写活勇气取代迟疑'),
    ],
    5: [
        ('“I’m going to run,” he declared, rising to his feet', '坚定引语与起身交还决定权'),
        ('and heading toward the trail as the coach nodded in relief.', '迈向赛道教练释怀接住下段'),
    ],
    6: [
        ('At the whistle, the crowd surged into the evergreen forest', '介词短语开跑还原松林赛道'),
        ('while David rocked bravely forward.', '对比连词刻画摇晃勇敢前行'),
    ],
    7: [
        ('Halfway along the uneven path, he tripped over a root', '贴合森林泥路设计绊倒波折'),
        ('yet rose without hesitation.', '转折衔接果断起身凸显韧劲'),
    ],
    8: [
        ('Long after the others had finished,', '过去完成时照应落后规律'),
        ('his small figure finally emerged from the tall pines.', '小小身影走出松林蓄足期待'),
    ],
    9: [
        ('Instead of laughter, thunderous cheers erupted from all seven schools,', '否定对比反转心结回收七校'),
        ('urging him toward the finish.', '现在分词伴随营造全场助威'),
    ],
    10: [
        ('Breaking the red tape,', '现在分词定格冲破红线瞬间'),
        ('David flashed his usual big toothy smile, breathless yet beaming.', '回收露齿大笑配双形容词'),
    ],
    11: [
        ('With proud tears, I knew it was his determination, not speed,', '老师视角引出经典强调句'),
        ('that made him a true winner.', '铿锵收官点明毅力成就赢家'),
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

    paragraphs = [re.split(r'(?<=[.!?])\s+|(?<=[.!?]["”])\s+(?=[A-Z"“])', p) for p in source['原文']]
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
        heading = '温暖疏导化解心结，大卫决定站上赛道' if idx == 0 else '七校欢呼治愈顾虑，顽强毅力成就赢家'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '我们并排坐了下来，但大卫不愿看我' if idx == 0 else '我看着大卫和其他选手一起走上了起跑线'
        detail = (
            '疏导与转身：轻拍肩膀提醒赛前从未缺席训练，引导大卫吐露害怕嘲笑的心结；用每次完赛的底气鼓励他，助他抬眼重拾勇气并决定参赛。'
            if idx == 0 else
            '奔跑与升华：哨声响起后大卫摇晃前行、绊倒树根立刻爬起，远远落后走出松林却迎来七校雷鸣欢呼；冲线露齿一笑，点明毅力成就真正赢家。'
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
            cue['para2Anchor'] = '瞄一眼题目已经给出的第二段开头'
            cue['para2MarkAnchor'] = '我看着大卫和其他选手一起走上了起跑线'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场大卫已走上起跑线，第一段必须先写温柔唤醒训练付出、引导说出担忧，再鼓励他重拾勇气并宣布参赛。'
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
        assert quote in orig, (n, quote, orig)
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
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s11_proud_tears',
        heading='写到这里，鼓气、冲线与成长全部闭环',
        detail='从轻拍肩膀化解心结、绊倒起身坚持奔跑，到七校欢呼助威、露齿大笑冲过红线，全篇照应严丝合缝。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
