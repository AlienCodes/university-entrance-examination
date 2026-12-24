"""Compose Episode 19 (x04 · 2026年4月 T8联考 · 寒夜里的热奶茶) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01'],
    2: ['s02'],
    3: ['s03'],
    4: ['s04a', 's04b'],
    5: ['s05'],
    6: ['s06'],
    7: ['s07'],
    8: ['s08'],
    9: ['s09a', 's09b'],
    10: ['s10'],
}

FOCUS = {
    1: 'apologizing softly for the delay',
    2: 'thin jacket and muddy shoes',
    3: 'Only when she asked gently did Jack admit',
    4: 'noted down details of the missing electric bike',
    5: 'leaving her holding the warm cup',
    6: 'praised his integrity and shared the bike’s details',
    7: 'with warm-hearted residents forwarding the story',
    8: 'parked behind a corner shop',
    9: 'Not only did Jack recover his lifeline',
    10: 'kindness always finds its way home',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('When the door opened, Jack held out the hot milk tea and fresh apples,', '时间从句呼应买好的道具'),
        ('apologizing softly for the delay.', '现在分词作伴随状语致歉'),
    ],
    2: [
        ('Glancing down at his thin jacket and muddy shoes,', '现在分词呼应薄衣与泥鞋'),
        ('Ms. White froze in disbelief.', '极简短句定格震惊神态'),
    ],
    3: [
        ('Only when she asked gently', '时间从句提前凸显朴实'),
        ('did Jack admit that his bike had been stolen and he had walked several kilometers.', '部分倒装配过去完成时'),
    ],
    4: [
        ('Touched by his honesty,', '过去分词作原因状语起笔'),
        ('she invited him in to warm up and noted down details of the missing electric bike.', '暖身并记特征暗铺伏笔'),
    ],
    5: [
        ('Before stepping back into the chilly night,', '介词加动名词推进告别'),
        ('Jack politely refused her extra payment, leaving her holding the warm cup.', '结果状语无缝衔接下段'),
    ],
    6: [
        ('In her post, she praised his integrity and shared the bike’s details,', '一赞诚信一附车况寻车'),
        ('hoping someone nearby might spot it.', '现在分词寄托寻车心愿'),
    ],
    7: [
        ('Soon her post went viral,', '简短主句交代热帖传开'),
        ('with warm-hearted residents forwarding the story and checking nearby streets.', '伴随复合结构写全城接力'),
    ],
    8: [
        ('The next morning, a sharp-eyed guard recognized the second-hand electric bike', '精准复现原文二手电动车'),
        ('parked behind a corner shop and called the police.', '过去分词定车位及时报警'),
    ],
    9: [
        ('Not only did Jack recover his lifeline,', '部分倒装回扣谋生命脉'),
        ('but he also received countless encouraging messages from strangers.', '正常语序递进满城暖意'),
    ],
    10: [
        ('Days later, riding back with a cup of hot milk tea,', '骑车重送热茶首尾呼应'),
        ('Jack knew kindness always finds its way home.', '善意归途自然点题收官'),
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
        heading = '寒夜递茶显真诚，追问实情记车况并婉拒酬金' if idx == 0 else '网帖传情全城寻，保安认车归命脉再送暖茶'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '杰克气喘吁吁地走到怀特女士家门前，按响了门铃' if idx == 0 else '被杰克的举动深深打动，怀特女士决定当晚就把这个故事分享到网上'
        detail = (
            '三步推进：先写门开递上热奶茶苹果并道歉，怀特女士望见薄衣泥鞋愣住；再写追问得知丢车步行实情，请入暖身并记下电动车特征埋下伏笔；最后写谢绝多给的钱走回寒夜，留她捧杯动容衔接下段。'
            if idx == 0 else
            '善意闭环：先写帖中赞扬诚信并附车况寻车；再借伴随复合结构写热帖火遍全城、邻里转发寻车；接着写次晨保安认出街角二手电动车报警；最后以部分倒装写找回命脉获鼓励、骑车再送热奶茶收官。'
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
            cue['para2MarkAnchor'] = '被杰克的举动深深打动，怀特女士决定当晚就把这个故事分享到网上'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '说明第一段必须稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然怀特女士深受打动、当晚发帖帮他，第一段必须写清递茶道歉与薄衣泥鞋冲击、追问得知丢车步行后邀入暖身并记下电动车特征，以及婉拒多给的钱留她捧杯动容。'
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

        if row.get('grammarBoard'):
            for gk, gv in row['grammarBoard'].items():
                if gk != 'type':
                    assert gv in row['spoken'], (n, gk, gv)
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
            grammarBoard=row.get('grammarBoard'),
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
        sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    review_heading = '写到这里，守信、寻车与善意全部闭环'
    review_detail = '从寒夜徒步送茶、暖身记车况与婉拒酬金，到全城转发寻回命脉、骑车再送热奶茶，伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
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
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    assert all(len(row['logic']) <= 39 for row in notes['sentences']), 'Rule 31: logic > 39 chars risks 2-line wrap clipping'
    # Permanent hard bans (All 36 rules!)
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    for banned, msg in (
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
        ('前道后不道', 'PERMANENT BAN: never leak private TTS hack 前道后不道 into UI/scripts'),
        ('郝学', 'PERMANENT BAN: never leak private TTS hack 郝学 into UI/scripts'),
    ):
        assert banned not in dump_all, msg
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    for sp in lines:
        if isinstance(sp, list):
            for s_item in sp:
                if isinstance(s_item, str):
                    assert not re.search(r'[儿尔][。？！：，]?$', s_item), f'PERMANENT BAN (Rule 8): trailing 儿/尔 in {s_item}'
    return cues, lines
