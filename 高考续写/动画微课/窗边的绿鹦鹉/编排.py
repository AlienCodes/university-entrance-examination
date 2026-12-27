"""Compose Episode 26 (x20 · 2022年12月 T8联考 · 窗边的绿鹦鹉) storyboard & scripts."""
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
    1: 'Exchanging a worried glance with Mrs Dodds',
    2: 'Encouraged by her quick nod',
    3: 'It was at a small pet shop downtown that',
    4: 'With the bright-eyed bird settled safely inside',
    5: 'did Mrs Dodds and I sigh in relief',
    6: 'Hopping happily around the sunlit cage by the window was the little green bird',
    7: 'where silence had lingered for years',
    8: 'So thrilled was Mrs Tompkin that she laughed softly',
    9: 'Not only did this cheerful companion chase away her loneliness',
    10: 'Watching the old lady smile warmly at her singing friend',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('Exchanging a worried glance with Mrs Dodds,', '句首分词写焦急交换眼神'),
        ('I whispered my bold plan to buy a matching budgie.', '主句低声说出买鸟计划'),
    ],
    2: [
        ('Encouraged by her quick nod,', '过去分词写受邻居鼓舞'),
        ('I told Mrs Tompkin I would treat Peter at my clinic, hurrying out with the cage.', '说善意借口提笼匆匆出门'),
    ],
    3: [
        ('It was at a small pet shop downtown that', '强调句锁定镇中心宠物店'),
        ('I spotted a healthy green budgie almost identical to Peter.', '偶遇一模一样健康绿鹦鹉'),
    ],
    4: [
        ('With the bright-eyed bird settled safely inside,', '伴随结构写新鸟稳稳入笼'),
        ('I sped back and hung the cage by the window.', '飞快赶回把笼挂回窗边'),
    ],
    5: [
        ('Only when Mrs Tompkin smiled at my calm reassurance', '从句正常写老人安心微笑'),
        ('did Mrs Dodds and I sigh in relief.', '主句部分倒装齐齐松口气'),
    ],
    6: [
        ('Hopping happily around the sunlit cage by the window was the little green bird,', '完全倒装写窗边绿鸟欢跳'),
        ('chirping without pause.', '现在分词写清脆鸣叫不停'),
    ],
    7: [
        ('Inside the cramped little room where silence had lingered for years,', '过去完成时写多年寂静'),
        ('bright birdsong now filled every corner.', '一般过去时写鸟鸣满屋'),
    ],
    8: [
        ('So thrilled was Mrs Tompkin that she laughed softly,', '表语前置倒装写老人喜悦'),
        ('praising how one quick snip had turned Peter into a new bird.', '伴随分词夸一剪脱胎换骨'),
    ],
    9: [
        ('Not only did this cheerful companion chase away her loneliness,', '部分倒装写赶走独居孤单'),
        ('but it also brought fresh warmth to her quiet days.', '后不倒写宁静日子添暖意'),
    ],
    10: [
        ('Watching the old lady smile warmly at her singing friend,', '分词定格窗边温暖微笑'),
        ('I realized that thoughtful kindness can gently protect a fragile heart.', '领悟细腻善意守护人心'),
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
        heading = '善意借口奔赴宠物店，重挂窗边绿鹦鹉' if idx == 0 else '久后重访鸟鸣满屋，细腻善意温暖人心'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '我决定为她做点什么，而不是把真相告诉她' if idx == 0 else '过了很久，我才再次登门，想看看汤普金太太和我为她买的那只小鸟相处得怎么样'
        detail = (
            '三步推进：先与多兹太太定计、借诊所理由提笼出门；再以强调句写宠物店偶遇同款绿鹦鹉、伴随结构写重挂窗边；最后部分倒装写老人笑颜并平稳衔接下段。'
            if idx == 0 else
            '温暖闭环：先以完全倒装推镜阳光绿鸟欢唱；再用过去完成时对照往日寂静与如今鸟鸣满屋；接着倒装写老人喜夸一剪、赶走孤单添暖意，窗边暖笑收官。'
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
            cue['para2MarkAnchor'] = '过了很久，我才再次登门，想看看汤普金太太和我为她买的那只小鸟相处得怎么样'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '那我们第一段就可以稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然明确提到“我为她买的那只小鸟”，第一段必须写清与多兹太太配合、找借口出门买到同款健康绿鹦鹉，赶回挂回窗边并安抚好老太太。'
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
    review_heading = '写到这里，小鸟、暖笑与善意全部闭环'
    review_detail = '从善意借口买鸟、鸟笼重挂窗边、今昔鸟鸣对比，到老人喜夸一剪与窗边暖笑，全篇严丝合缝。'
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
        ('老师', 'PERMANENT BAN: ZERO self-referential 老师 in Ep26!'),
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
        ('喙', 'PERMANENT BAN: avoid rare char 喙, use 鸟嘴'),
        ('啁啾', 'PERMANENT BAN: avoid rare word 啁啾'),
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
