"""Compose the unified Episode 7 (2024 Zhejiang Jan - 化整为零的闯关记) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_finish_surprise'],
    2: ['s2_warm_pride'],
    3: ['s3_small_steps'],
    4: ['s4_look_building'],
    5: ['s5_hallway_hope'],
    6: ['s6_one_route'],
    7: ['s7_find_cafeteria', 's7_find_library'],
    8: ['s8_bulletin_landmarks'],
    9: ['s9_familiar_campus'],
    10: ['s10_confident_stride'],
    11: ['s11_steady_steps'],
}

FOCUS = {
    1: 'had finished the whole mile',
    2: 'a warm rush of pride',
    3: 'into small steps',
    4: 'the towering six-story school building',
    5: 'untangle those endless, confusing hallways',
    6: 'learn one route each day',
    7: 'found the library',
    8: 'bright bulletin boards as landmarks',
    9: "stopped pretending other floors didn't exist",
    10: 'keep her head above water',
    11: 'once broken into small steps',
}

BUILD_PARTS = {
    1: [
        ('Catching her breath, she glanced back and realized', '然后发生：终点回头惊觉'),
        ('she had finished the whole mile without coming in last.', '先发生：跑完一英里未垫底'),
    ],
    2: [
        ('Though her legs still trembled,', '让步从句留住体力疲惫'),
        ('a warm rush of pride quietly replaced her earlier panic.', '无灵主语写自豪取代恐慌'),
    ],
    3: [
        ("By focusing on the oak's shadow and the curve,", '方式状语回扣树影与弯道'),
        ('she had turned a frightening mile into small steps.', '点透把长距离拆成小步'),
    ],
    4: [
        ('Suddenly, a bright idea struck her', '无灵主语写出灵光一闪'),
        ('as her eyes wandered toward the towering six-story school building.', '目光落回大楼自然转场'),
    ],
    5: [
        ('If small steps could tame a mile,', '条件类比写出战胜底气'),
        ('perhaps they could also untangle those endless, confusing hallways.', '推及理顺走廊衔接下段'),
    ],
    6: [
        ('Instead of memorizing six floors at once,', '介词短语打破死记旧法'),
        ('she chose to learn one route each day.', '落地每天一路由难化易'),
    ],
    7: [
        ('First, she mastered the path to the cafeteria,', '首日熟记食堂迈出首步'),
        ('and the next day she found the library.', '次日顺利找到图书馆'),
    ],
    8: [
        ('Using bright bulletin boards as landmarks,', '借布告栏作校园路标'),
        ("she gradually mapped out the laboratories, teachers' offices, and gym.", '全量回收大楼剩余场所'),
    ],
    9: [
        ('Within two weeks, that daunting maze turned familiar,', '两周跨度写出迷宫变熟'),
        ("and she stopped pretending other floors didn't exist.", '精准反转回避其余楼层'),
    ],
    10: [
        ('Striding confidently down the hallways,', '现在分词勾勒自信步态'),
        ('Eva no longer struggled to keep her head above water.', '回扣开篇习语首尾呼应'),
    ],
    11: [
        ('She realized that even the biggest challenge becomes manageable', '宾语从句道出挑战可控'),
        ('once broken into small steps.', '省略结构凝练收官升华'),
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
        heading = '意外冲线获夸奖，悟出拆解小步的奥秘' if idx == 0 else '活学活用同一窍门，逐一攻克六层大楼'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '伊娃感到十分惊讶' if idx == 0 else '用同样的小窍门来应对这座教学楼'
        detail = (
            '复盘跑道突破：回头惊觉完赛未垫底，自豪取代恐慌，悟出把一英里拆成橡树影与弯道的窍门，望向六层教学楼灵光一闪。'
            if idx == 0 else
            '逐日攻克大楼：不再一口气死记六层，每天只熟一条路线，先食堂后图书馆，借布告栏摸清全楼，两周自信融入高中。'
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
            cue['para2MarkAnchor'] = '伊娃决定用同样的小窍门来应对这座教学楼'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段一开场就要把跑步小窍门搬进教学楼，第一段必须先写完赛惊喜、复盘窍门，再望向教学楼灵光一闪。'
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

    # Review & grounded methodology sign-off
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
        scene='s11_steady_steps',
        heading='写到这里，跑道、教学楼与成长感悟全部闭环',
        detail='从终点线惊觉完赛、复盘橡树影与弯道拆步法，到每天熟记一条路、借布告栏摸清全楼并告别焦头烂额，首尾照应严丝合缝。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
