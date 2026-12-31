"""Compose Episode 28 (x25 · 2021年1月 八省联考 · 路边的牛皮纸袋) storyboard & scripts."""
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
    1: 'Shaking my head awkwardly',
    2: 'Moved by my weary look',
    3: 'It was beside that dusty road that',
    4: 'With warm laughter drifting in the breeze',
    5: 'did they climb into their truck and wave goodbye',
    6: 'Resting neatly beside two fresh apples was the folded twenty-dollar bill',
    7: 'that I had quietly slipped to the mother earlier',
    8: "So moving was the girl's short note saying they were happy to help",
    9: 'Not only did this selfless family rescue my stranded Jeep',
    10: 'Holding that simple paper bag tightly',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('Shaking my head awkwardly,', '句首分词写不好意思摇头'),
        ('I admitted that I had skipped lunch after waiting by the road for three hours.', '主句坦言苦等三小时未餐'),
    ],
    2: [
        ('Moved by my weary look,', '过去分词写被疲惫神情触动'),
        ('the kind mother fetched their warm homemade lunch, inviting me eagerly to eat.', '取来温热午饭热切相邀'),
    ],
    3: [
        ('It was beside that dusty road that', '强调句锁定尘土公路旁'),
        ('we shared delicious food and talked happily about their Oregon fruit farm.', '共享美食畅谈果园生活'),
    ],
    4: [
        ('With warm laughter drifting in the breeze,', '伴随结构写微风飘荡笑语'),
        ("the little girl cheerfully translated her parents' stories.", '小女孩欢快翻译父母故事'),
    ],
    5: [
        ('Only when the mother pressed a folded paper bag into my hands', '从句正常写塞来叠好纸袋'),
        ('did they climb into their truck and wave goodbye.', '主句部分倒装上车挥手别'),
    ],
    6: [
        ('Resting neatly beside two fresh apples was the folded twenty-dollar bill,', '完全倒装写苹果旁二十美元'),
        ('leaving me frozen in utter astonishment.', '现在分词写惊愕愣在原地'),
    ],
    7: [
        ('Under the bill that I had quietly slipped to the mother earlier,', '过去完成时写先前悄悄塞钱'),
        ('a neat handwritten note now caught my eye.', '一般过去时写此刻见纸条'),
    ],
    8: [
        ("So moving was the girl's short note saying they were happy to help", '表语前置倒装纸条动人'),
        ('that warm tears instantly blurred my eyes.', '结果从句写热泪模糊双眼'),
    ],
    9: [
        ('Not only did this selfless family rescue my stranded Jeep,', '部分倒装写解救抛锚吉普'),
        ('but they also restored my lost faith in strangers.', '后不倒写重燃陌生人信任'),
    ],
    10: [
        ('Holding that simple paper bag tightly,', '分词定格紧捧朴素纸袋'),
        ('I realized that true kindness is priceless and meant to be passed on.', '领悟善意无价注定传递'),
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
        heading = '路边共享温热午餐，临别递来叠好纸袋' if idx == 0 else '苹果旁惊现二十美元，暖心纸条重燃信任'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '就在我正要道别时，小女孩问我吃过午饭没有' if idx == 0 else '他们离开后，我坐进吉普车，打开了那个纸袋'
        detail = (
            '三步推进：先坦言三小时未餐、小女孩的妈妈热切邀饭；再以强调句写公路共餐、伴随结构写女儿翻译；最后部分倒装递来纸袋挥手告别。'
            if idx == 0 else
            '层层升华：先以完全倒装拍出苹果旁静卧的二十美元；再用过去完成时对照先前塞钱与此刻见纸条；接着倒装写热泪盈眶与重燃信任，捧袋收官。'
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
            cue['para2MarkAnchor'] = '他们离开后，我坐进吉普车，打开了那个纸袋'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '那我们第一段就可以稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然明确提到“他们离开后”与“打开了那个纸袋”，第一段必须写清共进路边午餐、小女孩的妈妈临别塞来纸袋并挥手告别。'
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
    review_heading = '写到这里，路边午餐、纸袋与善意全部闭环'
    review_detail = '从路边共餐、临别纸袋、苹果旁二十美元到暖心纸条与重燃信任，全篇严丝合缝。'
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
        ('老师', 'PERMANENT BAN: ZERO self-referential 老师 in Ep28!'),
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
