"""Compose the unified Episode 9 (2023 Zhejiang Jan - 赴约的蜂鸟) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_fixed_window'],
    2: ['s2_clean_interior'],
    3: ['s3_blackberry_search'],
    4: ['s4_afternoon_hosts'],
    5: ['s5_walk_back_car'],
    6: ['s6_hover_reunion'],
    7: ['s7_bright_eyes_tilt'],
    8: ['s8_open_palm_circle'],
    9: ['s9_squeak_call', 's9_soar_sky'],
    10: ['s10_watch_warmth'],
    11: ['s11_nature_bond'],
}

FOCUS = {
    1: 'had kept their promise to fix the window',
    2: 'ensuring no small bird would ever be trapped',
    3: 'the blackberry-lined path',
    4: 'no familiar emerald wings appeared',
    5: 'walked back to my car',
    6: 'hovered inches from my face',
    7: 'tilted her head side to side',
    8: 'raised my open palm',
    9: 'let out a cheerful squeaking call',
    10: 'a quiet warmth filling my heart',
    11: 'Never had I imagined',
}

BUILD_PARTS = {
    1: [
        ('Walking past the old milking house,', '然后发生：重返旧挤奶房'),
        ('I saw with relief that my friends had kept their promise to fix the window.', '先发生：老友早已履约修窗'),
    ],
    2: [
        ('No sticky spider-webs remained inside,', '否定主语交代粘稠蛛网已清'),
        ('ensuring no small bird would ever be trapped there again.', '结果状语消除小鸟受困隐患'),
    ],
    3: [
        ('Strolling along the blackberry-lined path,', '现在分词回扣经典黑莓小径'),
        ('I scanned the sunlit bushes, secretly hoping to spot the hummingbird.', '伴随状语写重游暗藏的期盼'),
    ],
    4: [
        ('Though I enjoyed a warm afternoon with my hosts,', '让步从句带过与老友相聚'),
        ('no familiar emerald wings appeared.', '翠翼暂未现身为下段蓄势'),
    ],
    5: [
        ('Wishing her well in the wild,', '现在分词寄托心底温柔祝福'),
        ('I thanked my friends and walked back to my car.', '告别走回车旁无缝衔接下段'),
    ],
    6: [
        ('With a soft hum,', '介词短语轻柔嗡鸣先声夺人'),
        ('she hovered inches from my face like an old friend.', '复现悬停细节并借老友作喻'),
    ],
    7: [
        ('Locking her bright eyes onto mine,', '现在分词回扣清澈明亮双眼'),
        ('she tilted her head side to side in greeting.', '复现左右偏头神态传神问好'),
    ],
    8: [
        ('Deeply moved, I raised my open palm', '过去分词定调抬掌回扣托举'),
        ('as she circled lightly above my fingers.', '指尖轻盈盘旋展现温柔信任'),
    ],
    9: [
        ('Then she let out a cheerful squeaking call', '精准复现标志性的吱吱鸣叫'),
        ('and darted into the sunlit trees.', '干脆动词勾勒飞入树林身姿'),
    ],
    10: [
        ('Watching her vanish into the sky,', '现在分词舒缓承接目送画面'),
        ('I smiled, a quiet warmth filling my heart.', '独立主格细腻留住宁静暖意'),
    ],
    11: [
        ('Never had I imagined that a small act of kindness', '否定副词句首倒装提升格调'),
        ('could forge such a tender bond with nature.', '自然升华善意缔结自然深情'),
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

    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Build label > 12 chars'
    assert '习语' not in json.dumps([notes, points, scripts], ensure_ascii=False), 'Banned word 习语 found'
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
        heading = '重返农场欣见修窗，寻鸟未遇暂别老友' if idx == 0 else '临别悬停温柔重逢，善意缔结自然深情'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '我又一次来到了这座农场' if idx == 0 else '我正准备离开时，那只蜂鸟突然出现了'
        detail = (
            '履约与寻觅：走过旧挤奶房欣见窗户修好、蛛网尽除，漫步黑莓小径暗暗期盼；午后与老友畅聊却未见翠影，怀着祝福告别走回车旁。'
            if idx == 0 else
            '重逢与升华：轻柔嗡鸣中蜂鸟悬停脸前、亮眸偏头问好，抬掌看她盘旋鸣叫飞入晴空，微笑目送并以倒装升华善意与自然的深情。'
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
            cue['para2MarkAnchor'] = '我正准备离开时，那只蜂鸟突然出现了'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场是正准备离开时蜂鸟才现身，第一段必须先写修窗清网、黑莓小径期盼，再写午后未遇、告别回汽车旁。'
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
        scene='s11_nature_bond',
        heading='写到这里，修窗、重逢与自然深情全部闭环',
        detail='从欣见老友履约修窗、漫步黑莓小径，到临别蜂鸟悬停问好、清脆鸣叫飞入晴空，全篇照应严丝合缝。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
