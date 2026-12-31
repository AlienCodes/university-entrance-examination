"""Compose Episode 27 (x24 · 2021年12月 T8联考 · 难忘的绕桶赛) storyboard & scripts."""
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
    7: ['s07a', 's07b'],
    8: ['s08'],
    9: ['s09a', 's09b'],
    10: ['s10'],
}

FOCUS = {
    1: 'Taking a deep breath at the gate',
    2: 'Spurred by the quiet snickers around the fence',
    3: "It was at the starter's sharp whistle that",
    4: 'With golden dust rising beneath his steady hooves',
    5: 'did I dare to exhale',
    6: 'Hanging heavy over the entire arena was a stunned silence',
    7: 'where we had practiced endlessly for a month',
    8: 'So shocked was Becky that her proud smirk vanished at once',
    9: 'Not only did my ugly old horse win the blue ribbon',
    10: "Hugging Cowboy's sweaty red neck with tears of joy",
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('Taking a deep breath at the gate,', '句首分词写门前深呼吸'),
        ("I patted Cowboy's warm neck to steady both of our nerves.", '主句轻拍脖颈稳住心情'),
    ],
    2: [
        ('Spurred by the quiet snickers around the fence,', '过去分词写受窃笑刺激'),
        ('I guided Cowboy into the arena, keeping my eyes firmly ahead.', '牵马步入赛场目光坚定'),
    ],
    3: [
        ("It was at the starter's sharp whistle that", '强调句锁定发令哨声响'),
        ('we burst forward and whipped cleanly around the first barrel.', '猛然冲出利落绕第一桶'),
    ],
    4: [
        ('With golden dust rising beneath his steady hooves,', '伴随结构写金色尘土起'),
        ('Cowboy rounded the second barrel and thundered toward the third.', '绕过二桶如雷奔向三桶'),
    ],
    5: [
        ('Only when we raced around the final bend and crossed the finish line', '从句正常写越弯冲过线'),
        ('did I dare to exhale.', '主句部分倒装敢呼口气'),
    ],
    6: [
        ('Hanging heavy over the entire arena was a stunned silence,', '完全倒装写寂静笼赛场'),
        ('leaving every rider staring in disbelief.', '现在分词写骑手皆震惊'),
    ],
    7: [
        ('Across the dusty arena where we had practiced endlessly for a month,', '过去完成时写苦练一月'),
        ("the announcer's voice now declared us the winners.", '一般过去时写宣告夺冠'),
    ],
    8: [
        ('So shocked was Becky that her proud smirk vanished at once,', '表语前置倒装冷笑骤消'),
        ('while thunderous applause suddenly erupted from the stands.', '对比看台爆发雷鸣掌声'),
    ],
    9: [
        ('Not only did my ugly old horse win the blue ribbon,', '部分倒装写赢下蓝丝带'),
        ("but he also earned everyone's genuine respect.", '后不倒写赢得由衷尊重'),
    ],
    10: [
        ("Hugging Cowboy's sweaty red neck with tears of joy,", '分词定格含泪紧抱红马'),
        ('I realized that true winners are shaped by heart and tireless effort.', '领悟热爱努力铸真赢家'),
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
                    after = para[j:j + 30]
                    is_dlg_tag = ch == '”' and bool(re.match(r'(?:I|Mrs|Mr|he|she|[A-Z][a-z]+)\s+(?:asked|exclaimed|said|replied|remarked|called|shouted|cried|whispered|murmured|wheedled)\b', after))
                    if not re.search(r'(?:Dr|Mr|Ms|Mrs)\.$', tail) and not is_dlg_tag:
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
        heading = '深呼吸昂首入场，连闯三桶疾驰冲线' if idx == 0 else '惊愕寂静化掌声，老马夺冠赢得尊重'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '终于轮到我上场了' if idx == 0 else '当我完成比赛冲过终点时，赛场上并没有响起欢呼声'
        detail = (
            '三步推进：先在门前轻拍安抚、顶住窃笑坚定入场；再以强调句写哨响绕一桶、伴随结构写金尘连闯二三桶；最后部分倒装冲线呼气衔接下段。'
            if idx == 0 else
            '先抑后扬：先以完全倒装拍出惊愕寂静；再用过去完成时对照一月苦练与此刻夺冠；接着倒装写贝基失色、老马夺蓝丝带，含泪紧抱暖心收官。'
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
            cue['para2MarkAnchor'] = '当我完成比赛冲过终点时，赛场上并没有响起欢呼声'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '那我们第一段就可以稳稳地走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然明确提到“完成比赛冲过终点”且全场寂静，第一段必须写清镇定入场、发挥苦练实力以惊人速度连绕三桶并冲过终点。'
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
    review_heading = '写到这里，老马、苦练与蓝丝带全部闭环'
    review_detail = '从门前安抚、金尘连闯三桶、惊愕寂静到逆袭夺冠与含泪紧抱，全篇严丝合缝。'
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
        ('老师', 'PERMANENT BAN: ZERO self-referential 老师 in Ep27!'),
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
        ('活儿', 'PERMANENT BAN: avoid 活儿'),
        ('并重', 'PERMANENT BAN: avoid 并重'),
        ('动弹', 'PERMANENT BAN: avoid 动弹 polyphone'),
        ('借前倒后不倒', 'PERMANENT BAN: Whisper hears 借前 as 借钱! Use 用“前倒后不倒”'),
        ('道装', 'PERMANENT BAN: never leak private TTS hack 道装 into UI/scripts'),
        ('前道后不道', 'PERMANENT BAN: never leak private TTS hack 前道后不道 into UI/scripts'),
        ('郝学', 'PERMANENT BAN: never leak private TTS hack 郝学 into UI/scripts'),
        ('细动词', 'PERMANENT BAN: never leak private TTS hack 细动词 into UI/scripts'),
        ('变音成', 'TYPO BAN: use 变成'),
    ):
        assert banned not in dump_all, msg
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    for sp in lines:
        if isinstance(sp, list):
            for s_item in sp:
                if isinstance(s_item, str):
                    assert not re.search(r'[儿尔][。？！：，]?$', s_item), f'PERMANENT BAN (Rule 8): trailing 儿/尔 in {s_item}'
    return cues, lines
