"""Compose Episode 21 (x08 · 2025年1月 八省联考 · 影院里的机车手) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01'],
    2: ['s02'],
    3: ['s03'],
    4: ['s04'],
    5: ['s05'],
    6: ['s06'],
    7: ['s07'],
    8: ['s08a', 's08b'],
    9: ['s09'],
    10: ['s10a', 's10b'],
}

FOCUS = {
    1: 'With my heart pounding wildly',
    2: 'Clutching my wallet and room key tightly',
    3: 'Seated just rows ahead were several massive bikers',
    4: 'ready to rush back to my hotel',
    5: 'the theater lights faded and the big screen lit up',
    6: 'had gently rescued abandoned dogs',
    7: 'with tough-looking bikers quietly wiping tears',
    8: 'Not only did I donate from my wallet',
    9: 'insisted on walking me safely back through the dark streets',
    10: 'the toughest appearances often hide the gentlest hearts',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('With my heart pounding wildly,', '伴随结构承接心跳如鼓'),
        ('I quickly slipped into a quiet corner seat in the back row.', '溜进后排角落降低存在感'),
    ],
    2: [
        ('Clutching my wallet and room key tightly,', '现在分词呼应钱包与房卡'),
        ('I kept my head down, praying no one would notice me.', '低头祈祷伴随状语收束'),
    ],
    3: [
        ('Seated just rows ahead were several massive bikers,', '完全倒装致敬原文笔法'),
        ('all wearing strange club insignia under the dim lights.', '陌生徽章暗埋下段伏笔'),
    ],
    4: [
        ('Regretting my decision to come alone,', '现在分词起笔点明后悔'),
        ('I eyed the exit anxiously, ready to rush back to my hotel.', '紧盯出口呼应逃回酒店'),
    ],
    5: [
        ('Before I could slip away, however,', '时间从句制造欲走未走'),
        ('the theater lights faded and the big screen lit up.', '熄灯亮幕无缝衔接下段'),
    ],
    6: [
        ('The documentary showed the same club insignia on screen,', '银幕现同款徽章兑现伏笔'),
        ('revealing how these big men had gently rescued abandoned dogs.', '过去完成时写清此前救助'),
    ],
    7: [
        ('As the touching stories unfolded, my fear melted away,', '感人故事融化心中恐惧'),
        ('with tough-looking bikers quietly wiping tears from their cheeks.', '伴随复合结构写硬汉拭泪'),
    ],
    8: [
        ('Not only did I donate from my wallet after the film,', '部分倒装捐款呼应钱包'),
        ('but I also apologized warmly for misjudging them.', '后半句不倒装真诚致歉'),
    ],
    9: [
        ('Hearing my hotel was five blocks away,', '现在分词回扣五个街区'),
        ('two smiling bikers insisted on walking me safely back through the dark streets.', '微笑护送化解暗夜担忧'),
    ],
    10: [
        ('Waving goodbye at the hotel entrance,', '酒店门前挥手定格告别'),
        ('I realized that the toughest appearances often hide the gentlest hearts.', '粗犷外表暗藏温柔真心'),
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
        heading = '溜进角落攥紧钱包房卡，倒装埋伏笔待开映' if idx == 0 else '银幕徽章揭晓救援队，拭泪致歉护送圆满'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '我匆忙走进影院，却发现里面竟有更多的机车手' if idx == 0 else '当电影开始播放时，我才恍然大悟，原来这些机车手是一支动物救援组织'
        detail = (
            '三步推进：先写心跳狂跳溜进后排角落，紧紧攥着钱包房卡低头祈祷；再仿写原文完全倒装聚焦前排大汉与陌生俱乐部徽章埋好伏笔；最后写满心后悔紧盯出口欲逃，却在未及抽身时熄灯开映衔接下段。'
            if idx == 0 else
            '温暖闭环：先让同款俱乐部徽章登上银幕、以过去完成时揭晓救助流浪狗善举；再借伴随复合结构写恐惧消融、硬汉拭泪；接着用部分倒装掏钱包捐款并诚挚致歉；最后写护送五个街区与挥别悟真情收官。'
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
            cue['para2MarkAnchor'] = '当电影开始播放时，我才恍然大悟，原来这些机车手是一支动物救援组织'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '说明第一段必须稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然要等电影开始才恍然大悟他们是动物救援组织，第一段绝不能提前剧透，必须写清溜进后排攥紧钱包房卡、仿写完全倒装聚焦陌生徽章，再于欲逃未逃时熄灯开映。'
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
                if gk not in ('type', 'spec'):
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
    review_heading = '写到这里，徽章、募捐与护送全部闭环'
    review_detail = '从后排攥紧钱包房卡、昏灯徽章与欲逃开映，到银幕揭秘拭泪、捐款致歉与护送回酒店，伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s10b',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 11))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    assert all(len(row['logic']) <= 39 for row in notes['sentences']), 'Rule 31: logic > 39 chars risks 2-line wrap clipping'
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
