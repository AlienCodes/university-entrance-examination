"""Compose the unified Episode 18 (2020 Zhejiang January - 小狗波比的新伙伴) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_sniff_tiny_newcomer'],
    2: ['s02_share_favorite_toy'],
    3: ['s03_tumble_across_rug'],
    4: ['s04a_happy_dinner_bowls', 's04b_autumn_daily_walk'],
    5: ['s05_sofa_curl_evening'],
    6: ['s06_front_door_double_welcome'],
    7: ['s07_kneel_hug_both_dogs'],
    8: ['s08_parents_explain_idea'],
    9: ['s09_shoelace_tug_relief'],
    10: ['s10_golden_family_finale'],
}

FOCUS = {
    1: 'whose soft whimpers',
    2: 'fetched her favorite toy',
    3: 'exchanged relieved smiles',
    4: 'regained her cheerful spirit',
    5: 'Sharing peanut butter treats',
    6: 'Barely had he stepped',
    7: 'Eyes widening in delight',
    8: 'had cheered Poppy up',
    9: 'tugged at his shoelace',
    10: 'Gone was the empty silence',
}

BUILD_PARTS = {
    1: [
        ('Freezing briefly, Poppy leaned in to sniff the newcomer,', '现在分词定格初见轻嗅'),
        ('whose soft whimpers instantly set her tail wagging wildly.', '定语从句推进尾巴狂摇'),
    ],
    2: [
        ('Nudging the shy puppy out,', '现在分词轻拱羞怯小狗'),
        ('the old girl fetched her favorite toy and placed it between those tiny paws.', '并列动词送出最爱玩具'),
    ],
    3: [
        ('Watching them tumble across the rug,', '现在分词切回客厅父母'),
        ('Mom and Dad exchanged relieved smiles as playful barks filled the quiet room.', '父母宽慰配吠声破沉寂'),
    ],
    4: [
        ('Soon, Poppy regained her cheerful spirit,', '主句呼应重拾欢快状态'),
        ('finishing her dinner and leading her energetic partner on every daily walk.', '并列分词扣回晚餐散步'),
    ],
    5: [
        ('Sharing peanut butter treats nightly,', '现在分词回扣花生酱零食'),
        ('they curled up on the sofa as joyful days slipped by.', '沙发入眠配时光顺滑过渡'),
    ],
    6: [
        ('Barely had he stepped through the front door when Poppy bounded over,', '部分倒装定格推门惊喜'),
        ('with a fluffy shadow tumbling eagerly at her heels.', '复合结构俏皮引出小狗'),
    ],
    7: [
        ('Eyes widening in delight,', '独立主格定格惊喜神情'),
        ('the teenager dropped his bag and knelt to gather both wriggling dogs into his arms.', '放包跪拥镜像呼应开篇'),
    ],
    8: [
        ('Laughing warmly,', '现在分词定下愉悦基调'),
        ("his parents explained how Mom's crazy idea had cheered Poppy up during his weeks away.", '过去完成时理清先后时态'),
    ],
    9: [
        ('Stroking Poppy as the puppy tugged at his shoelace,', '轻抚扯鞋带满溢生活气'),
        ('the boy grinned, knowing she would never feel lonely again.', '伴随状语落地深沉宽慰'),
    ],
    10: [
        ('Gone was the empty silence;', '完全倒装干脆告别冷清'),
        ('alive with laughter and two devoted friends, home felt fuller than ever.', '形容词短语对照丰盈收官'),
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
        heading = '波比见新伙伴欢喜破冰，饮食散步与沙发时光皆暖' if idx == 0 else '推门双犬惊喜飞扑迎归，笑谈巧思与丰盈暖家收官'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '爸爸打开盒子，一只可爱的小狗出现在眼前' if idx == 0 else '几周之后，少年从大学回到了家里'
        detail = (
            '破冰过渡：先写波比从微微一愣到嗅闻狂摇尾巴，轻拱小狗出箱并衔来最爱玩具；再写双犬嬉闹、父母宽慰相视、吠声破沉寂；最后写重拾晚餐散步与每晚沙发零食时光，顺接下段。'
            if idx == 0 else
            '重逢收官：写少年刚迈进前门迎双犬惊喜飞扑，放包跪地齐拥双犬；再写父母笑谈妈妈疯狂主意哄好波比的先后时态；最后借轻抚扯鞋带落地宽慰，用表语前置完全倒装定格丰盈暖家。'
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
            cue['para2MarkAnchor'] = '几周之后，少年从大学回到了家里'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个层层推进的过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然几周后少年回家时波比已走出低落、与小狗亲密作伴，第一段必须写清初见破冰、双犬嬉闹打破沉寂，以及重拾日常后欢乐日子悄然滑过。'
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
    review_heading = '写到这里，陪伴、惊喜与伏笔全部闭环'
    review_detail = '从箱中迎新、双犬嬉闹、重拾日常与沙发时光，到推门双犬飞扑与完全倒装告别冷清，伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s10_golden_family_finale',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 11))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    assert all(len(row['logic']) <= 39 for row in notes['sentences']), 'Rule 31: logic > 39 chars risks 2-line wrap clipping'
    # Permanent hard bans (Rules 8, 13, 18, 21, 28, 29, 30, 31)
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
    assert '男孩' not in dump_all, 'PERMANENT BAN (Rule 28): use 少年 instead of 男孩 (implicit erhua risk)!'
    assert '干活' not in dump_all, 'PERMANENT BAN (Rule 28): avoid 干活 (implicit erhua risk)!'
    assert '并重' not in dump_all, 'PERMANENT BAN (Rule 28): avoid 并重 pypinyin trap!'
    for sp in lines:
        if isinstance(sp, list):
            for s_item in sp:
                if isinstance(s_item, str):
                    assert not re.search(r'儿[。？！：，]?$', s_item), f'PERMANENT BAN (Rule 8): sentence-end 儿 in {s_item}'
    return cues, lines
