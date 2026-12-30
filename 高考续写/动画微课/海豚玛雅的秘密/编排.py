"""Compose Episode 24 (x13 · 2024年1月 九省联考 · 海豚玛雅的秘密) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01'],
    2: ['s02a', 's02b'],
    3: ['s03'],
    4: ['s04'],
    5: ['s05'],
    6: ['s06'],
    7: ['s07'],
    8: ['s08'],
    9: ['s09a', 's09b'],
    10: ['s10'],
}

FOCUS = {
    1: 'Spreading the wet items along the pool edge',
    2: 'Maya had secretly hidden stray objects behind it',
    3: 'It was from that hidden spot that',
    4: 'With her eyes widening in disbelief',
    5: 'did the whole mystery finally become clear',
    6: 'Filled with regret',
    7: 'Bobbing playfully at the pool edge was Maya',
    8: 'Instead of scolding the cheeky dolphin',
    9: 'Not only did the incident deepen their trust',
    10: 'Watching Maya leap across the sunlit pool',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('Spreading the wet items along the pool edge,', '句首分词摊开湿漉小物件'),
        ('she pointed toward the filter box at the back.', '主句直指水池后方过滤箱'),
    ],
    2: [
        ('She explained that Maya had secretly hidden stray objects behind it', '过去完成时写早就偷偷藏物'),
        ('so that she could trade them for fish.', '目的从句写换取小鱼奖赏'),
    ],
    3: [
        ('It was from that hidden spot that', '强调句牢牢锁定隐秘藏点'),
        ('the clever dolphin pulled both the candy wrapper and the comb.', '糖纸与梳子双伏笔齐闭环'),
    ],
    4: [
        ('With her eyes widening in disbelief,', '伴随结构定格震惊的眼神'),
        ('Katherine leaned closer and asked how Hilda had uncovered the trick.', '凑近追问如何识破小把戏'),
    ],
    5: [
        ("Only when Hilda described diving back after Maya's sudden stop", '时间从句正常写重潜经过'),
        ('did the whole mystery finally become clear.', '主句部分倒装写谜团解开'),
    ],
    6: [
        ('Filled with regret,', '过去分词短语浓缩满心愧疚'),
        ('she apologized sincerely for wrongly blaming Hilda the day before and praised her sharp eyes.', '真诚致歉并夸赞敏锐双眼'),
    ],
    7: [
        ('Bobbing playfully at the pool edge was Maya,', '分词完全倒装切回池边玛雅'),
        ('whistling softly as if proud of her bright idea.', '轻吹口哨仿佛洋洋得意'),
    ],
    8: [
        ('Instead of scolding the cheeky dolphin,', '对比反差短语否定责怪'),
        ('Katherine laughed warmly and turned this smart habit into a fun training game.', '温暖大笑巧设训练新游戏'),
    ],
    9: [
        ('Not only did the incident deepen their trust,', '部分倒装写彼此信任加深'),
        ('but it also made Maya the brightest star at the park.', '后不倒写玛雅成公园明星'),
    ],
    10: [
        ('Watching Maya leap across the sunlit pool,', '分词定格阳光泳池飞跃'),
        ('Hilda realized that patient observation can turn misunderstandings into joyful discoveries.', '耐心观察化误解为喜悦'),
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
        heading = '摊开湿物指向箱后，揭晓海豚藏宝秘密' if idx == 0 else '真诚致歉化解前嫌，巧设游戏信任升温'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '“这就是玛雅的秘密，”希尔达露出一抹灿烂的笑容说道' if idx == 0 else '现在，凯瑟琳终于明白一直发生着什么了'
        detail = (
            '三步推进：先摊开湿物件指向过滤箱，用过去完成时说明玛雅藏物换鱼；再用强调句坐实糖纸与梳子同源；最后写凯瑟琳追问，借部分倒装交代重潜真相并无缝衔接下段。'
            if idx == 0 else
            '温暖闭环：先以过去分词浓缩愧疚写凯瑟琳真诚道歉；再借完全倒装定格池边得意玛雅；然后用反差句巧设训练游戏，借部分倒装写信任与明星风采，阳光一跃温暖收官。'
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
            cue['para2Anchor'] = '先看一下题目已经给出的第二段开头'
            cue['para2MarkAnchor'] = '现在，凯瑟琳终于明白一直发生着什么了'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '那我们第一段就可以稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然“凯瑟琳终于明白一直发生着什么了”，第一段必须由希尔达摊开湿物件、指认过滤箱后的藏宝点，串联糖纸与梳子并讲清重潜发现，让谜团水落石出。'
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
        assert len(row.get('stepAnchors', [])) == 3, (n, row.get('stepAnchors'))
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

        gb = row.get('grammarBoard')
        assert gb and gb.get('type') == 'universal', f'Every sentence S01-S10 must have a visual formula board! Missing on S{n}'
        for gk in ('boardAnchor', 'exampleAnchor', 'step1Anchor', 'step2Anchor'):
            assert gb[gk] in row['spoken'], (n, gk, gb[gk])
        if len(gb['spec']['steps']) == 3:
            assert gb['step3Anchor'] in row['spoken'], (n, 'step3Anchor', gb.get('step3Anchor'))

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
            grammarBoard=gb,
            marks=mk_list,
            para2Preview=(source['开头语'][1], source['开头语译文'][1]) if n == 5 else None,
        ), [row['spoken']])

        add(dict(base, kind='example', artSeq=ART_SEQ[n]), '整句')

        for act_idx, b_spoken in zip(BUILD_ACTIVE[n], scripts['builds'][n - 1], strict=True):
            for item in b_spoken:
                if isinstance(item, str) and re.search(r'[A-Za-z]', item):
                    assert item in phrase_zh, (n, item)
            add(dict(base, kind='build', active=act_idx), b_spoken)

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

    add_given(0)
    for n in range(1, 6):
        add_sentence(n)

    add_given(1)
    for n in range(6, 11):
        add_sentence(n)

    counts = [
        sum(len(re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    review_heading = '写到这里，糖纸、梳子与信任全部闭环'
    review_detail = '从摊开湿物指认过滤箱、坐实双证与重潜解谜，到真诚致歉、巧设游戏与阳光一跃，全篇严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 50, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s10',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 11))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars'
    assert all(len(row['logic']) <= 39 for row in notes['sentences']), 'Rule 31: logic > 39 chars'
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    for banned, msg in (
        ('老师', 'PERMANENT BAN: ZERO self-referential 老师 in Ep24!'),
        ('老老实实', 'PERMANENT BAN: preachy 老老实实'),
        ('千万别', 'PERMANENT BAN: preachy 千万别'),
        ('千万不要', 'PERMANENT BAN: preachy 千万不要'),
        ('铁律', 'PERMANENT BAN: preachy 铁律'),
        ('手把手教', 'PERMANENT BAN: preachy 手把手教'),
        ('四个字', 'PERMANENT BAN: 前倒后不倒 is FIVE chars 这五个字!'),
        ('顺接', 'PERMANENT BAN: TTS misreads 顺接 as 瞬间/瞬结'),
        ('礼让', 'PERMANENT BAN: TTS splits 礼/让'),
        ('习语', 'PERMANENT BAN: 习语'),
        ('先声夺人', 'PERMANENT BAN: 先声夺人'),
        ('原文里', 'PERMANENT BAN: use 原文中'),
        ('又有', 'PERMANENT BAN: avoid 又有'),
        ('寥寥', 'PERMANENT BAN: use 仅仅简单的X个词'),
        ('回收', 'PERMANENT BAN: use 呼应/照应/扣回'),
        ('来选时态', 'PERMANENT BAN: use 来选择时态'),
        ('压轴', 'PERMANENT BAN: avoid 压轴 polyphone'),
        ('写活', 'PERMANENT BAN: avoid 写活'),
        ('后半句主句', 'PERMANENT BAN: use 后半句的主句'),
        ('男孩', 'PERMANENT BAN: avoid 男孩'),
        ('干活', 'PERMANENT BAN: avoid 干活'),
        ('并重', 'PERMANENT BAN: avoid 并重'),
        ('动弹', 'PERMANENT BAN: avoid 动弹 polyphone'),
        ('道装', 'PERMANENT BAN: never leak private TTS hack 道装 into UI/scripts'),
        ('道桩', 'PERMANENT BAN: never leak private TTS hack 道桩 into UI/scripts'),
        ('观查', 'PERMANENT BAN: never leak private TTS hack 观查 into UI/scripts'),
        ('前道后不道', 'PERMANENT BAN: never leak private TTS hack 前道后不道 into UI/scripts'),
        ('郝学', 'PERMANENT BAN: never leak private TTS hack 郝学 into UI/scripts'),
        ('细动词', 'PERMANENT BAN: never leak private TTS hack 细动词 into UI/scripts'),
    ):
        assert banned not in dump_all, msg
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    for sp in lines:
        if isinstance(sp, list):
            for s_item in sp:
                if isinstance(s_item, str):
                    assert not re.search(r'[儿尔][。？！：，]?$', s_item), f'PERMANENT BAN (Rule 8): trailing 儿/尔 in {s_item}'
    return cues, lines
