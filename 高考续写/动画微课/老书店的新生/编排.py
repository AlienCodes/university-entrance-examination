"""Compose Episode 20 (x07 · 2025年12月 T8联考 · 老书店的新生) storyboard & scripts."""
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
    1: 'tenth-birthday bookmark, first receipt, and summer photo',
    2: 'telling Sarah softly that this shelter had carried',
    3: 'Only when she touched the faded cover did Sarah realize',
    4: 'proposed keeping the bookshelves alongside a cozy coffee bar',
    5: 'leaving David grinning with relief',
    6: 'while workers carefully built the café counter',
    7: 'with the scent of old paper blending softly with fresh coffee',
    8: 'worry gone from their faces',
    9: 'Not only did the proud brick-red sign stay',
    10: 'what people truly treasure is never left behind',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('Taking a deep breath, David stepped forward', '现在分词起笔贴合安静人设'),
        ('and gently laid out his tenth-birthday bookmark, first receipt, and summer photo.', '并列动作呼应背包三件旧藏'),
    ],
    2: [
        ('Then he lifted the worn copy of Tom Sawyer,', '举起童书区破旧名著聚焦点'),
        ('telling Sarah softly that this shelter had carried the neighborhood’s childhood.', '现在分词伴随倾诉社区童年'),
    ],
    3: [
        ('Only when she touched the faded cover', '时间从句提前凸显触书转折'),
        ('did Sarah realize how deeply this quiet island had shaped young lives.', '部分倒装配过去完成时'),
    ],
    4: [
        ('Moved by his sincerity,', '过去分词作原因状语起笔'),
        ('Sarah put down her pen and proposed keeping the bookshelves alongside a cozy coffee bar.', '放下笔提双赢方案搭桥下段'),
    ],
    5: [
        ('Hope lit up Mr. Hopkins’ tired eyes as he nodded warmly,', '无灵主语回扣老人疲惫挫败'),
        ('leaving David grinning with relief.', '结果状语定格释然衔接下段'),
    ],
    6: [
        ('Throughout the renovation, David and neighbors volunteered to sort dusty books', '呼应落灰旧书与社区热忱'),
        ('while workers carefully built the café counter.', '对比连词勾勒双线忙碌画面'),
    ],
    7: [
        ('Weeks later, the shop reopened under warm light,', '简短主句回扣街道温暖灯光'),
        ('with the scent of old paper blending softly with fresh coffee.', '伴随复合结构写书香咖香'),
    ],
    8: [
        ('Children read happily in the cozy corner while neighbors chatted over steaming cups,', '童读邻谈并列展现温馨活力'),
        ('worry gone from their faces.', '极简独立主格反转满脸担忧'),
    ],
    9: [
        ('Not only did the proud brick-red sign stay above the door,', '部分倒装扣回门楣砖红木牌'),
        ('but the bookstore also welcomed new life.', '正常语序递进老书店新生'),
    ],
    10: [
        ('Watching pages turn beside Mr. Hopkins, David smiled,', '现在分词呼应开篇翻页时光'),
        ('knowing what people truly treasure is never left behind.', '温暖感悟回应叹息圆满收官'),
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
        heading = '摆旧物举名著诉童年，莎拉动容提共生老店主展颜' if idx == 0 else '齐心改造暖光重开，书香咖香交融老牌迎新生'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '他不能眼睁睁看着这一切发生——至少要试着让自己的声音被听见' if idx == 0 else '双方最终决定把书店和咖啡馆融为一个项目，改造工程随即开工'
        detail = (
            '三步推进：大卫深呼吸摆出旧物、举书诉说社区童年；莎拉轻触封面动容，放下笔提议书店配咖啡吧；希望点亮老人倦眼微笑点头，大卫展颜衔接下段。'
            if idx == 0 else
            '新生闭环：先写改造期邻里理书、工人筑吧台；再借伴随结构写暖光重开、书香咖香交融；接着童读邻谈、独立主格消担忧；最后倒装守老牌、翻页微笑收官。'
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
            cue['para2MarkAnchor'] = '双方最终决定把书店和咖啡馆融为一个项目，改造工程随即开工'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '说明第一段必须稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然双方决定把书店和咖啡馆合二为一，第一段必须写清大卫摆旧物举名著诉说社区童年、莎拉触书动容并主动提议保留书架配咖啡吧，以及霍普金斯重燃希望点头同意。'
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
                if gk.endswith('Anchor'):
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
    review_heading = '写到这里，守旧、共生与新生全部闭环'
    review_detail = '从摆旧物举名著打动莎拉、提议书店配咖啡吧，到暖光焕新开业、守住砖红招牌迎新生，伏笔严丝合缝。'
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
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars'
    assert all(len(row['logic']) <= 39 for row in notes['sentences']), 'Rule 31: logic > 39 chars'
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
        ('道桩', 'PERMANENT BAN: never leak private TTS hack 道桩 into UI/scripts'),
        ('咖啡八', 'PERMANENT BAN: never leak private TTS hack 咖啡八 into UI/scripts'),
        ('前道后不道', 'PERMANENT BAN: never leak private TTS hack 前道后不道 into UI/scripts'),
    ):
        assert banned not in dump_all, msg
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    for sp in lines:
        if isinstance(sp, list):
            for s_item in sp:
                if isinstance(s_item, str):
                    assert not re.search(r'[儿尔][。？！：，]?$', s_item), f'PERMANENT BAN (Rule 8): trailing 儿/尔 in {s_item}'
    return cues, lines
