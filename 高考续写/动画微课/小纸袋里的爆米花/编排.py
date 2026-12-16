"""Compose the unified Episode 16 (2020 New Gaokao I/II - 小纸袋里的爆米花) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_opening_corn_box_kitchen'],
    2: ['s02a_popping_golden_corn', 's02b_packing_basket_teamwork'],
    3: ['s03_visiting_bernard_sharing_plan'],
    4: ['s04_bernard_beaming_mom_tears'],
    5: ['s05_teaching_greet_handing_basket'],
    6: ['s06_bernard_door_to_door_smile'],
    7: ['s07_townspeople_buying_every_bag'],
    8: ['s08a_running_home_coins', 's08b_handing_coins_mom'],
    9: ['s09_steady_popcorn_business'],
    10: ['s10_true_kindness_finale'],
}

FOCUS = {
    1: 'Uncle John had sent',
    2: 'filled paper bags eagerly',
    3: 'where Bernard lived',
    4: 'wiping away grateful tears',
    5: 'handing him the basket',
    6: 'won neighbors over',
    7: 'supporting his sick father',
    8: 'buy food and medicine',
    9: 'make ends meet',
    10: 'Only then did the children realize',
}

BUILD_PARTS = {
    1: [
        ('Opening the big box of corn Uncle John had sent,', '现在分词配过去完成时开篇'),
        ('Mrs. Meredith led the children into the kitchen.', '一般过去时带出全家进厨房'),
    ],
    2: [
        ('As she popped golden corn, Clara filled paper bags eagerly', '妈妈爆玉米克拉拉热切装袋'),
        ('while John and Harry packed them into a basket.', '兄弟俩默契协作码进竹篮里'),
    ],
    3: [
        ('Soon they reached the modest house where Bernard lived', '地点定语从句交代简朴居所'),
        ("and shared John's plan with him and his mother.", '并列动作传递暖心挣钱计划'),
    ],
    4: [
        ('Hearing he could earn money, Bernard beamed with hope,', '现在分词引出男孩满怀希望'),
        ('his mother wiping away grateful tears.', '独立主格定格母亲感激拭泪'),
    ],
    5: [
        ('Mrs. Meredith then taught him to greet neighbors politely,', '临行细致教导礼貌问候邻里'),
        ('handing him the basket of popcorn.', '伴随状语递篮无缝承接下段'),
    ],
    6: [
        ('Going from house to house, he felt shy at first,', '现在分词照应挨家挨户起步'),
        ('yet his smile and fresh popcorn won neighbors over.', '转折配地道表达赢邻里喜爱'),
    ],
    7: [
        ('Touched by the boy supporting his sick father,', '过去分词配后置定语点明缘由'),
        ('kind townspeople bought every single bag before noon.', '呼应小镇互助午前全部售罄'),
    ],
    8: [
        ('Clutching the coins he had earned, Bernard hurried home', '紧攥硬币快步回家跃然纸上'),
        ('and cried, "Mom, we can buy food and medicine!"', '真挚直引照应买食物与药品'),
    ],
    9: [
        ('With their steady support, Bernard kept selling popcorn', '介词短语交代长久暖心扶持'),
        ('and helped his family make ends meet.', '沿用固定表达稳妥维持生计'),
    ],
    10: [
        ('Only then did the children realize', '部分倒装结构拉升全篇格调'),
        ('that true kindness lay not in giving food, but in helping others stand on their own feet.', '并列对照地道表达助人自立'),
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
                    if ch == '”' and re.match(r'^(?:I|she|he|said|John|Clara|Harry)\s+', para[j:]):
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
        heading = '全家齐心爆香玉米装袋，登门送计交篮助伯纳德起步' if idx == 0 else '纸袋爆米花赢得小镇温情，靠己自立悟透真正善良'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '梅瑞狄斯太太听说约翰的主意后，也觉得这是个好点子' if idx == 0 else '一切准备就绪后，伯纳德开始了他的新买卖'
        detail = (
            '筹备与交付：先写打开叔叔寄来的玉米箱、全家分工爆米花装纸袋码进竹篮；再写登门把计划分享给伯纳德母子，母子俩欣喜落泪；最后妈妈细心教他礼貌问候并递上竹篮，顺接第二段。'
            if idx == 0 else
            '售卖与升华：写伯纳德起初害羞但微笑与爆米花赢得邻里喜爱，善良镇民午前买光；他攥紧硬币跑回家高呼能买食物和药，在持续支持下帮家维持生计，倒装点明真善贵在助人自立。'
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
            cue['para2MarkAnchor'] = '一切准备就绪后，伯纳德开始了他的新买卖'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场就是一切准备就绪后伯纳德开始新买卖，第一段必须写清全家做爆米花装袋、登门告知伯纳德母子，以及临行教导并交上竹篮。'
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
    review_heading = '写到这里，筹备、售卖与真善全部闭环'
    review_detail = '从全家齐心爆香装袋、伯纳德卖光买药，到持续扶持维持生计并悟透助人自立，全篇伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s10_true_kindness_finale',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 11))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    # Permanent hard bans (Rules 13, 18, 21, 29, 30)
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
    return cues, lines
