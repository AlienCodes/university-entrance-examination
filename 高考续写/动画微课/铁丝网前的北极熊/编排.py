"""Compose the unified Episode 17 (2020 Zhejiang July - 铁丝网前的北极熊) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_bear_charging_back_wet'],
    2: ['s02_pounding_post_wire_snap'],
    3: ['s03_empty_pepper_spray_hiss'],
    4: ['s04_pulling_elli_post_cracking'],
    5: ['s05_bear_head_gap_sky_roar'],
    6: ['s06_helicopter_swooping_wind'],
    7: ['s07_bear_startled_bolting_lake'],
    8: ['s08a_elli_husband_relieved_hug', 's08b_camp_manager_checking_safe'],
    9: ['s09_reviewing_camera_striking_photos'],
    10: ['s10_telephoto_humor_finale'],
}

FOCUS = {
    1: 'Eyes red and fur dripping',
    2: 'pounded a wooden post',
    3: 'only to hear a faint hiss',
    4: 'felt my heart race',
    5: 'shook the autumn sky',
    6: 'filled the air with deafening noise',
    7: 'backed out of the fence',
    8: 'With a sigh of relief',
    9: 'I had captured',
    10: 'Amazing as those photos were',
}

BUILD_PARTS = {
    1: [
        ('Eyes red and fur dripping from the lake,', '独立主格紧接湖边洗眼细节'),
        ('he charged straight back, even fiercer than before.', '比较级凸显危机全面升级'),
    ],
    2: [
        ('Rearing onto his back legs,', '现在分词呼应后腿直立姿态'),
        ('he pounded a wooden post with his massive paws until the wire began to snap.', '动词升级配时间从句拉紧'),
    ],
    3: [
        ('I pressed the pepper spray again,', '主谓宾紧扣胡椒喷雾伏笔'),
        ('only to hear a faint hiss as the can ran dry.', '意外结果写最后防线失灵'),
    ],
    4: [
        ('Pulling Elli backward, I felt my heart race', '护妻后退配感官动词心跳'),
        ('as the wooden post cracked loudly under his weight.', '时间从句定格木桩裂响'),
    ],
    5: [
        ('Just as the bear shoved his head through the widening gap,', '时间从句锁死千钧一发'),
        ('a sudden thunderous roar shook the autumn sky.', '先闻其声无缝引出直升机'),
    ],
    6: [
        ('Swooping low above our camp,', '现在分词勾勒低空俯冲'),
        ('it whipped up a fierce wind and filled the air with deafening noise.', '并列动词写足狂风巨响'),
    ],
    7: [
        ('Startled by the roaring blades,', '过去分词交代受惊退却'),
        ('the bear froze, backed out of the fence, and bolted toward the lake.', '三连动一气呵成奔向湖边'),
    ],
    8: [
        ('With a sigh of relief, Elli and I hugged tightly', '介词短语落地劫后相拥'),
        ('as the camp manager hurried over to check on us.', '请回管理员圆满人物线'),
    ],
    9: [
        ('Later, checking my camera,', '时间副词衔接翻看相机'),
        ('we marveled at the striking photos I had captured during that close encounter.', '过去完成时理清先后时态'),
    ],
    10: [
        ('Amazing as those photos were,', '表语前置让步倒装亮眼'),
        ('I vowed to stick to my telephoto lens and never cook garlic bread near polar bears again.', '幽默誓言双扣核心伏笔'),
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
        heading = '北极熊滴水冲回猛砸围栏，喷雾用空千钧一发闻轰鸣' if idx == 0 else '救援直升机俯冲解围退熊，翻看大片幽默回扣巧收官'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '几分钟后，那头北极熊又折返回我们的营地' if idx == 0 else '就在那一刻，救援直升机赶到了'
        detail = (
            '危机升级：先写北极熊眼红滴水更加凶猛冲回，直立猛砸木桩至铁丝绷断；再写喷雾用空，我拉着艾莉后退、木桩裂开；最后大熊挤头刹那秋空响起雷鸣，顺接下段。'
            if idx == 0 else
            '解围收官：写直升机低空俯冲以狂风巨响逼退北极熊；警报解除后夫妻相拥、管理员关切；事后翻看相机惊叹近距大片，最后用表语前置让步倒装幽默回扣长焦与蒜香面包。'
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
            cue['para2MarkAnchor'] = '就在那一刻，救援直升机赶到了'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个层层逼近的过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场就是救援直升机在那一刻赶到，第一段必须写清大熊凶猛折返、喷雾用空、木桩裂开，并在挤进缺口刹那用轰鸣声巧设悬念。'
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
        quote_clean = quote.strip('….')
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
    review_heading = '写到这里，险情、救援与伏笔全部闭环'
    review_detail = '从北极熊滴水冲回、喷雾用空、直升机解围，到翻看大片并幽默回扣长焦与蒜香面包，伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s10_telephoto_humor_finale',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 11))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    assert all(len(row['logic']) <= 39 for row in notes['sentences']), 'Rule 31: logic > 39 chars risks 2-line wrap clipping'
    # Permanent hard bans (Rules 13, 18, 21, 29, 30, 31)
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    assert '习语' not in dump_all, 'PERMANENT BAN: 习语 detected!'
    assert '先声夺人' not in dump_all, 'PERMANENT BAN: 先声夺人 detected!'
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    assert '原文里' not in dump_all, 'PERMANENT BAN: use 原文中 instead of 原文里!'
    assert '又有' not in dump_all, 'PERMANENT BAN: avoid 又有!'
    assert '寥寥' not in dump_all, 'PERMANENT BAN: use 仅仅简单的X个词 instead of 寥寥!'
    assert '回收' not in dump_all, 'PERMANENT BAN: use 呼应/照应/扣回 instead of 回收!'
    assert '来选时态' not in dump_all, 'PERMANENT BAN: use 来选择时态 instead of 来选时态!'
    assert '压轴' not in dump_all, 'PERMANENT BAN: avoid 压轴 polyphone risk!'
    assert '写活' not in dump_all, 'PERMANENT BAN: avoid 写活!'
    assert '后半句主句' not in dump_all, 'PERMANENT BAN: use 后半句的主句!'
    return cues, lines
