"""Compose the unified Episode 6 (2024 New Curriculum I/II - 维也纳雨夜的约定) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_anxious_promise'],
    2: ['s2_warm_receipt'],
    3: ['s3_press_note'],
    4: ['s4_firm_handshake'],
    5: ['s5_board_bus', 's5_clutch_receipt'],
    6: ['s6_sunny_return'],
    7: ['s7_settle_fare'],
    8: ['s8_prague_gift'],
    9: ['s9_gunter_laugh'],
    10: ['s10_airport_ride'],
    11: ['s11_trust_sunset'],
}

FOCUS = {
    1: 'upon returning in four days',
    2: 'that familiar warm smile',
    3: "call me when you're back",
    4: 'Gratitude instantly replacing my helplessness',
    5: 'like a sacred promise',
    6: 'had dropped me off',
    7: 'finally settling my fare',
    8: 'saving my conference that stormy night',
    9: 'helping a stranded traveler',
    10: 'into lasting friendship',
    11: 'the trust between strangers',
}

BUILD_PARTS = {
    1: [
        ('Seeing only a few passengers left,', '现在分词渲染队列将尽'),
        ('I anxiously asked if I could repay him upon returning in four days.', '宾语从句提四日后还款'),
    ],
    2: [
        ("Without a moment's hesitation,", '介词短语凸显爽快信任'),
        ('Gunter flashed that familiar warm smile and scribbled his phone number on a receipt.', '微笑并在收据写下号码'),
    ],
    3: [
        ('Pressing the slip into my hand, he urged,', '现在分词写塞纸条温度'),
        ("“Hurry and catch your bus, and call me when you're back.”", '质朴直接引语定格四日之约'),
    ],
    4: [
        ('Gratitude instantly replacing my helplessness,', '独立主格反转前文无助感'),
        ('I shook his hand firmly and vowed to keep my word.', '紧握双手郑重发誓信守承诺'),
    ],
    5: [
        ('I sprinted aboard just before the doors closed,', '踩点飞奔登车交代赶上末班'),
        ('clutching that little receipt like a sacred promise.', '伴随状语配比喻攥收据'),
    ],
    6: [
        ('Hearing my voice, Gunter sounded delighted', '然后发生：接电话欣喜赶来'),
        ('and soon pulled up where he had dropped me off.', '先发生：四天前大巴站下车'),
    ],
    7: [
        ('Greeting him warmly,', '现在分词自然带出重逢问候'),
        ('I pressed the crisp banknotes into his palm, finally settling my fare.', '对称递纸币结清车费'),
    ],
    8: [
        ('I also offered him a Prague souvenir,', '送布拉格纪念品添人情'),
        ('thanking him for saving my conference that stormy night.', '伴随状语回收会议雨夜'),
    ],
    9: [
        ('Accepting it with a laugh,', '现在分词勾勒爽朗开怀神态'),
        ('Gunter said helping a stranded traveler needed no extra thanks.', '动名词作主语尽显朴实胸怀'),
    ],
    10: [
        ('On the ride to the airport,', '返程机场路线首尾温暖呼应'),
        ('our lively chat turned a brief encounter into lasting friendship.', '无灵主语写活萍水化作友谊'),
    ],
    11: [
        ('That cold Vienna evening stayed unforgettable not for the storm,', '否定起笔回扣开篇寒冷雨夜'),
        ('but for the trust between strangers.', '并列对照点明陌生信任'),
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
        heading = '取款机也故障，千钧一发怎样破局？' if idx == 0 else '四日后重返维也纳，如约致电履约'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '把这个坏消息告诉了他' if idx == 0 else '我信守承诺给冈特打了电话'
        detail = (
            '结合第二段开头“四天后回来如约致电”倒推剧情：我焦急提出四天后回来还钱，冈特体谅我赶车心切、在收据写下电话催我上车，我郑重立誓并赶上大巴。'
            if idx == 0 else
            '重逢履约升华：冈特欣喜回到原车站，我亲手塞上纸币结清车费并送上布拉格纪念品，一路畅谈去机场，点明信任主旨。'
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
            cue['para2Anchor'] = '先去认认真真地看一下第二段题目给出的开头'
            cue['para2MarkAnchor'] = '四天后，当我回到维也纳时，我信守承诺给冈特打了电话'
            cue['para2HintAnchor'] = '这句话直接帮我们锁定了第一段的剧情走向'
            cue['para2EndAnchor'] = '既然此刻身无分文'
            cue['para2Hint'] = '由第二段开头倒推：四天后能回到维也纳致电，说明我肯定顺利赶上了大巴去开会，且提前拿到了冈特的电话号码。'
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
        scene='s11_trust_sunset',
        heading='写到这里，赶车、履约与双向信任全部闭环',
        detail='从队列将尽时以信破局、收据留号踩点登车，到四日后回到原车站结清车费、赠送布拉格纪念品并畅谈返程，首尾呼应无一落空。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
