"""Compose the unified Episode 3 (2026 Zhejiang Jan - Cow Rescue) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_police_crowd'],
    2: ['s2_plan_rope'],
    3: ['s3_approach_side'],
    4: ['s4_pat_neck'],
    5: ['s5_slip_rope', 's5_guide_tree'],
    6: ['s6_ear_tag', 's6_place_call'],
    7: ['s7_farmer_truck'],
    8: ['s8_load_cow', 's8_farmer_thanks'],
    9: ['s9_pickup_emma'],
    10: ['s10_emma_hug'],
    11: ['s11_warm_walk'],
}

FOCUS = {
    1: 'to give the frightened animal space',
    2: 'from their patrol car',
    3: 'in a calm, steady voice',
    4: 'lowered its guard',
    5: 'toward a sturdy roadside tree',
    6: 'the cow’s ear tag',
    7: 'had escaped through a broken fence',
    8: 'before heading home',
    9: 'how scared I had felt',
    10: 'helped it get home',
    11: 'even when fear strikes',
}

BUILD_PARTS = {
    1: [
        ('Seeing my panic,', '现在分词承接我的慌乱'),
        ('the officers quickly pushed the noisy crowd back', '警察迅速疏散嘈杂人群'),
        ('to give the frightened animal space.', '用不定式交代疏散目的'),
    ],
    2: [
        ('Taking a deep breath,', '深吸一口气平复恐惧'),
        ('I shared my farm experience', '分享童年农场经历'),
        ('and suggested using the rope from their patrol car.', '自然引出警车里的绳子'),
    ],
    3: [
        ('While one officer gently held the cow’s attention,', '警察在前方温和稳住注意力'),
        ('I approached from its side in a calm, steady voice.', '我从侧面用沉稳声音靠近'),
    ],
    4: [
        ('Gradually, the animal stopped trembling and lowered its guard', '渐进写出不再发抖、放下戒备'),
        ('as I softly patted its warm neck.', '轻拍温热脖颈，细腻安抚'),
    ],
    5: [
        ('Seizing that quiet moment,', '现在分词紧扣安静契机'),
        ('I slipped the rope around its neck', '轻轻套上绳索不惊动它'),
        ('and guided it toward a sturdy roadside tree.', '引向路边大树衔接下段'),
    ],
    6: [
        ('Remembering the local farmers from my plant,', '回收牛肉加工厂工作伏笔'),
        ('I checked the cow’s ear tag and placed a call.', '查看耳标并立刻拨打电话'),
    ],
    7: [
        ('Soon, a worried farmer arrived in his truck,', '后发生：农场主开卡车赶到'),
        ('explaining that the cow had escaped through a broken fence.', '先发生：牛早先破篱笆逃出'),
    ],
    8: [
        ('With our help, he guided the cow safely aboard', '在大家协助下安全把牛领上车'),
        ('and thanked us before heading home.', '道谢启程，兑现送它回家'),
    ],
    9: [
        ('When I picked Emma up,', '游泳课后去接埃玛回家'),
        ('I admitted honestly how scared I had felt at first.', '用过去完成时坦承先前的害怕'),
    ],
    10: [
        ('Emma hugged me tightly and grinned,', '紧紧拥抱与灿烂微笑'),
        ('“You still helped it get home, Dad!”', '童真真心话回扣救牛约定'),
    ],
    11: [
        ('Hearing her words, I knew', '现在分词承接女儿的话'),
        ('true courage means doing what is right even when fear strikes.', '首尾回扣做正确的事，沉静收束'),
    ],
}

BUILD_ACTIVE = {
    1: [0, 1, 2],
    2: [0, 2],
    3: [0, 1],
    4: [0, 1],
    5: [0, 2],
    6: [0, 1],
    7: [0, 1],
    8: [0, 1],
    9: [0, 1],
    10: [0, 1],
    11: [0, 1],
}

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

    paragraphs = [re.split(r'(?<=[.!?])\s+', p) for p in source['原文']]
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
        heading = '两名警察及时赶到，局势迎来转机' if idx == 0 else '牛已拴在树上，商量送它回家'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '两名警察赶到了现场' if idx == 0 else '开始商量怎么处置它'
        detail = (
            '警察到场解围：先疏散围观人群，再凭农场经验与绳子默契配合，安抚母牛并牵向路边大树。'
            if idx == 0 else
            '闭环寻主与父女线：借加工厂人脉查耳标联系农场主、送牛上车，再接埃玛下课点明真正勇气。'
        )
        add(dict(
            chapter=ch,
            num=0,
            kind='given',
            heading=heading,
            detail=detail,
            locator=locator,
            sourcePairs=[(source['开头语'][idx], source['开头语译文'][idx])],
            marks=[dict(en=source['开头语'][idx], zh=source['开头语译文'][idx], anchor=anchor, at=1.2)],
            logic=detail,
        ), scripts['given'][idx])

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
            para2Preview=(source['开头语'][1], source['开头语译文'][1]) if n in (2, 5) else None,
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
        scene='s11_warm_walk',
        heading='写到这里，救牛、寻主与父女线全部闭环',
        detail='从警察清场、农场经验配合安抚套绳，到加工厂人脉查耳标送牛回家，再接埃玛下课点明真正勇气，伏笔环环相扣。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
