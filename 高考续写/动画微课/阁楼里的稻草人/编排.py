"""Compose Episode 25 (x16 · 2023年12月 T8联考 · 阁楼里的稻草人) storyboard & scripts."""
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
    1: 'Dashing upstairs behind my imaginative brother',
    2: 'It was with two broken umbrellas that',
    3: 'With torn old sheets tied loosely to its worn-out sleeves',
    4: 'Delighted by our clever teamwork',
    5: 'did the three of us step back smiling',
    6: 'Flapping wildly in the breeze were those old sheets',
    7: 'greedy birds had ruined the year before',
    8: 'Instead of throwing away seemingly useless objects',
    9: 'Not only did the scarecrow bring us a rich harvest',
    10: 'Watching that fancy hat gleam above the golden corn',
}

# Rule 13: Every Chinese label <= 12 chars (zero orphan single-char wrap!)
BUILD_PARTS = {
    1: [
        ('Dashing upstairs behind my imaginative brother,', '句首分词紧随弟弟上楼'),
        ('I followed him straight into the dusty attic.', '主句直奔满屋旧物阁楼'),
    ],
    2: [
        ('It was with two broken umbrellas that', '强调句锁定两把坏雨伞'),
        ('Josh shaped the strong body the scarecrow needed.', '搭出稻草人结实身架'),
    ],
    3: [
        ('With torn old sheets tied loosely to its worn-out sleeves,', '伴随结构把旧床单系袖'),
        ('the ragged figure looked fierce enough to frighten any bird.', '破旧身影凶猛足以吓鸟'),
    ],
    4: [
        ('Delighted by our clever teamwork,', '过去分词写妈妈满心欢喜'),
        ('Mom set the straw bag and pretty hat right on top, beaming warmly.', '扣上草袋花帽笑容温暖'),
    ],
    5: [
        ('Only when we planted our creation firmly in the cornfield', '从句正常写稳插玉米地'),
        ('did the three of us step back smiling.', '主句部分倒装笑着退后'),
    ],
    6: [
        ('Flapping wildly in the breeze were those old sheets,', '完全倒装写旧床单狂舞'),
        ('driving stray birds away in an instant.', '现在分词写转眼吓跑鸟'),
    ],
    7: [
        ('The cornfield that greedy birds had ruined the year before', '过去完成时写去年遭毁'),
        ('now flourished with tall, golden stalks.', '一般过去时写今朝繁茂'),
    ],
    8: [
        ('Instead of throwing away seemingly useless objects,', '对比反差短语否定丢弃'),
        ('Mom turned forgotten clutter into a faithful guardian for our farm.', '把杂物变成农场守护者'),
    ],
    9: [
        ('Not only did the scarecrow bring us a rich harvest,', '部分倒装写来金黄丰收'),
        ("but it also made Mom's favorite saying come alive.", '后不倒写名言鲜活落地'),
    ],
    10: [
        ('Watching that fancy hat gleam above the golden corn,', '分词定格花帽金色闪耀'),
        ('Josh and I finally understood that true frugality turns waste into wonder.', '领悟真正节俭化废为奇'),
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
                    is_dlg_tag = ch == '”' and bool(re.match(r'(?:I|Mom|Josh|he|she|[A-Z][a-z]+)\s+(?:asked|exclaimed|said|replied|remarked|called|shouted|cried|whispered|murmured)\b', after))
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
        heading = '巧用阁楼旧物，齐心筑成稻草人' if idx == 0 else '稻草人守望丰收，节俭箴言化作现实'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '“跟我来！”乔什大声喊道' if idx == 0 else '在接下来的日子里，那个稻草人高高地矗立在田间'
        detail = (
            '三步推进：先紧随弟弟冲进阁楼，借强调句写用两把坏雨伞搭出结实身架；再系上旧床单破解不够吓人，妈妈欣喜扣上花帽草袋；最后借部分倒装稳插玉米地并无缝衔接下段。'
            if idx == 0 else
            '温暖闭环：先以完全倒装定格旧床单迎风驱鸟；再按时间先后用过去完成时对照今昔丰收；接着赞叹妈妈化废为宝，借部分倒装写丰收与箴言落地，花帽闪耀温暖收官。'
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
            cue['para2MarkAnchor'] = '在接下来的日子里，那个稻草人高高地矗立在田间'
            cue['para2HintAnchor'] = '这一句直接把第一段要写什么倒推得清清楚楚'
            cue['para2EndAnchor'] = '那我们第一段就可以稳稳走好三步'
            cue['para2Hint'] = '由第二段开头倒推：既然“稻草人高高地矗立在田间”，第一段必须用完阁楼里的坏雨伞、旧衣服与旧床单解决“身架”与“不够吓人”两大难题，由妈妈扣上花帽并稳稳立进玉米地。'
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
    review_heading = '写到这里，旧物、花帽与箴言全部闭环'
    review_detail = '从坏雨伞搭身架、旧床单驱鸟、今昔玉米对比，到金黄丰收与花帽夕阳定格，全篇严丝合缝。'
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
        ('老师', 'PERMANENT BAN: ZERO self-referential 老师 in Ep25!'),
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
