"""Compose the unified Episode 15 (2021 Zhejiang Jan - 大南瓜里的万圣节) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_dad_hurries_mom_filming'],
    2: ['s02_dad_calms_boy'],
    3: ['s03_dad_jason_steady_angle'],
    4: ['s04a_head_pops_free_pulp', 's04b_kitchen_relieved_laughter'],
    5: ['s05_mom_pats_joking_share'],
    6: ['s06_video_spreads_smiles'],
    7: ['s07_blushing_teased_school'],
    8: ['s08_halloween_porch_glowing'],
    9: ['s09_jason_grins_true_winner'],
    10: ['s10_family_porch_warm_finale'],
}

FOCUS = {
    1: 'had kept filming the comical scene',
    2: 'relax rather than pull blindly',
    3: 'until my nose cleared the rim',
    4: 'popped free like a cork',
    5: 'deserved to go online',
    6: 'quickly drawing hundreds of views',
    7: 'my muffled shout inside the pumpkin',
    8: 'glowing on the steps',
    9: 'with no scale needed',
    10: 'Only then did I realize',
}

BUILD_PARTS = {
    1: [
        ('Hearing my panicked shout, Dad hurried into the kitchen,', '现在分词引出爸爸赶进厨房'),
        ('where Mom had kept filming the comical scene.', '定语从句写出妈妈一直在拍'),
    ],
    2: [
        ('Holding back a laugh,', '现在分词写活忍俊不禁神态'),
        ('he calmly urged me to relax rather than pull blindly.', '冷静劝导对比破解盲目硬拔'),
    ],
    3: [
        ('With Dad and Jason steadying the heavy pumpkin,', '复合结构展现父子合力稳住'),
        ('I lowered my chin and turned until my nose cleared the rim.', '连贯动作转角避开鼻梁阻碍'),
    ],
    4: [
        ('At last, my head popped free like a cork,', '巧用软木塞比喻前后呼应'),
        ('leaving my hair messy with pulp as everyone burst into relieved laughter.', '满头果肉引爆全屋释怀大笑'),
    ],
    5: [
        ('Still chuckling, Mom patted my shoulder', '现在分词承接欢笑温情拍肩'),
        ('and joked that this priceless clip deserved to go online.', '宾语从句无缝托起下段发片'),
    ],
    6: [
        ('Within hours, it spread among relatives and classmates,', '时间短语交代亲友同学传开'),
        ('quickly drawing hundreds of views and cheerful comments.', '结果状语带出观看欢快留言'),
    ],
    7: [
        ('At first, my cheeks burned', '五词落笔还原少年脸红羞涩'),
        ('whenever friends playfully teased me about my muffled shout inside the pumpkin.', '时间从句回收密闭大喊笑点'),
    ],
    8: [
        ('Yet on Halloween night, neighbors gathered by our porch,', '转折切入万圣夜门廊热潮'),
        ('eagerly snapping photos beside the famous pumpkin glowing on the steps.', '双现在分词绘出暖光合影图'),
    ],
    9: [
        ('Even Jason grinned and admitted that my pumpkin was the true winner,', '宾语从句圆满收束兄弟比赛'),
        ('with no scale needed.', '复合结构幽默回收忘了称重'),
    ],
    10: [
        ('Only then did I realize', '部分倒装结构压轴点睛收官'),
        ('that our family tradition was never about the biggest pumpkin, but about the laughter and warmth we shared.', '否定对照回扣开篇家庭传统'),
    ],
}

BUILD_ACTIVE = {n: [0, 1] for n in range(1, 11)}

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
            if ch in '.!?' or (ch == '”' and len(buf) >= 2 and buf[-2] in '.!?'):
                j = i + 1
                while j < n and para[j] == ' ':
                    j += 1
                if j < n and j > i + 1 and (para[j].isupper() or para[j] in '“"'):
                    tail = ''.join(buf[-4:])
                    if ch == '”' and re.match(r'^I\s+(?:said|shouted|asked|cried|whispered|replied|muttered|yelled|called|exclaimed)\b', para[j:]):
                        i += 1
                        continue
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
    assert len(notes['sentences']) == len(points) == len(gloss) == len(panels) == len(scripts['builds']) == 10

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
        heading = '父子齐心巧解南瓜困局，妈妈拍下珍贵一幕打趣上传' if idx == 0 else '爆笑视频走红邻里门廊，欢笑温暖悟透家庭传统真谛'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '其实只过了五六分钟，但感觉却漫长得像过了好久' if idx == 0 else '这段视频在万圣节前的那个星期一发到了网上'
        detail = (
            '脱困与铺垫：先写爸爸闻声冲进厨房、妈妈一直开着镜头拍摄；再写爸爸强忍笑意劝我放松，与杰森合力稳住大南瓜助我转角脱困；最后妈妈打趣说珍贵片段值得发上网，顺接第二段。'
            if idx == 0 else
            '走红与升华：写视频在亲友与同学间迅速传开，起初被朋友调侃羞红了脸；万圣夜邻居聚在门廊与明星南瓜合影，杰森笑着认输无需称重，倒装点明家庭传统贵在共享欢笑与温暖。'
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
            cue['para2MarkAnchor'] = '这段视频在万圣节前的那个星期一发到了网上'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场就是这段视频在万圣节前的星期一发到了网上，第一段必须写清妈妈一直录像、父子齐心脱困，并交代决定上传视频的由来。'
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

    # Paragraph 2 (Sentences 6-10)
    add_given(1)
    for n in range(6, 11):
        add_sentence(n)

    # Review & grounded methodology sign-off (Rule 16: <=19 chars heading, <=48 chars detail!)
    counts = [
        sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    review_heading = '写到这里，脱困、走红与家风全部闭环'
    review_detail = '从父子齐心解困、视频传开，到门廊合影、杰森认输并悟透家风真谛，全篇伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s10_family_porch_warm_finale',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 11))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    # Permanent hard bans (Rules 13, 18, 21, 29)
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    assert '习语' not in dump_all, 'PERMANENT BAN: 习语 detected!'
    assert '先声夺人' not in dump_all, 'PERMANENT BAN: 先声夺人 detected!'
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    assert '原文里' not in dump_all, 'PERMANENT BAN: use 原文中 instead of 原文里!'
    assert '又有' not in dump_all, 'PERMANENT BAN: avoid 又有!'
    return cues, lines
