"""Compose the unified Episode 13 (2021 New Gaokao I/II - 母亲节的惊喜早餐) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s01_dad_checks_hand'],
    2: ['s02_bandage_whisper'],
    3: ['s03_clean_and_stir'],
    4: ['s04a_golden_toast', 's04b_simmering_porridge'],
    5: ['s05_neatly_on_tray'],
    6: ['s06_wake_mother_surprise'],
    7: ['s07_mother_spots_bandage'],
    8: ['s08_tastiest_breakfast'],
    9: ['s09_warm_tight_hug'],
    10: ['s10_father_doorway_laughter'],
    11: ['s11_heartfelt_love_finale'],
}

FOCUS = {
    1: 'they had burned minutes earlier',
    2: 'save this surprise quietly',
    3: 'Relieved and encouraged',
    4: 'simmered without boiling over',
    5: 'eager to wake Mother',
    6: 'blinked open her sleepy eyes',
    7: 'what had happened downstairs',
    8: 'the tastiest breakfast ever',
    9: 'Touched beyond words',
    10: 'gentle laughter filled the room',
    11: 'Only then did they realize',
}

BUILD_PARTS = {
    1: [
        ('Spotting the blackened bread they had burned minutes earlier,', '先发生烤焦，过去完成时'),
        ('he stepped over quickly to check Jeff’s sore hand.', '然后发生察看，关切伤手'),
    ],
    2: [
        ('After dressing the minor burn with a bandage,', '承接冷水冲洗，包扎伤处'),
        ('Father smiled gently and whispered, “Let’s save this surprise quietly.”', '温和引语重启惊喜秘密'),
    ],
    3: [
        ('Relieved and encouraged, Jenna wiped the messy stove clean', '形容词写回暖，擦净灶台'),
        ('while Father guided Jeff to stir fresh eggs and milk gently.', '对比分工照应伤手与蛋液'),
    ],
    4: [
        ('Over low heat, the new French toast turned a crisp gold,', '小火慢煎反转烤黑吐司'),
        ('and the chicken porridge simmered without boiling over.', '慢熬不溢反转热粥灭炉'),
    ],
    5: [
        ('Soon, they placed the steaming breakfast neatly on a tray,', '整齐摆盘兑现早餐计划'),
        ('eager to wake Mother.', '形容词短语无缝衔下段'),
    ],
    6: [
        ('“Happy Mother’s Day!” they cheered softly', '欢快引语先声点亮惊喜'),
        ('as Mother blinked open her sleepy eyes in amazement.', '时间从句细腻写醒来神态'),
    ],
    7: [
        ('Seeing the golden toast, steaming porridge, and Jeff’s bandaged hand,', '现在分词并置美食与绷带'),
        ('she instantly guessed what had happened downstairs.', '宾语从句配过去完成显懂事'),
    ],
    8: [
        ('Taking a warm bite,', '现在分词简洁带出品尝'),
        ('she smiled brightly and called it the tastiest breakfast ever.', '最高级赞美回扣欣喜自豪'),
    ],
    9: [
        ('Touched beyond words,', '过去分词凝练铺垫感动'),
        ('she pulled both twins into a warm, tight hug.', '温暖拥抱推升亲情高潮'),
    ],
    10: [
        ('From the doorway, Father looked on proudly', '镜头拉远收拢爸爸人物线'),
        ('as gentle laughter filled the room.', '无灵主语笑声洒满卧室'),
    ],
    11: [
        ('Only then did they realize', '部分倒装结构压轴点睛'),
        ('that heartfelt love, not perfection, made the surprise shine.', '凝练对照升华真爱主旨'),
    ],
}

BUILD_ACTIVE = {n: [0, 1] for n in range(1, 12)}

EXTRA_PHRASE_ZH = {}


def edition():
    source = json.loads((HERE / '题目.json').read_text(encoding='utf-8'))
    recap_scenes = json.loads((HERE / '原题回顾分镜.json').read_text(encoding='utf-8'))
    notes = json.loads((HERE / '原文照应.json').read_text(encoding='utf-8'))
    points = json.loads((HERE / '逐句要点.json').read_text(encoding='utf-8'))
    gloss = json.loads((HERE / '英汉对照.json').read_text(encoding='utf-8'))
    panels = json.loads((HERE / '逐句画面.json').read_text(encoding='utf-8'))
    marks = json.loads((HERE / '原句提示.json').read_text(encoding='utf-8'))
    scripts = json.loads((HERE / '配音稿.json').read_text(encoding='utf-8'))

    paragraphs = [re.split(r'(?<!Dr\.)(?<!Mr\.)(?<!Mrs\.)(?<!Ms\.)(?<=[.!?])\s+|(?<=[.!?]["”])\s+(?=[A-Z"“])', p) for p in source['原文']]
    assert len(recap_scenes) == 12
    assert len(notes['sentences']) == len(points) == len(gloss) == len(panels) == len(scripts['builds']) == 11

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
        heading = '爸爸温暖出手包扎相助，小火重做挽救惊喜' if idx == 0 else '床边惊喜看懂缠绷小手，满屋欢笑悟得真爱'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '当这对双胞胎失望地环顾四周时，他们的爸爸出现了' if idx == 0 else '这对双胞胎把早餐端上楼，叫醒了他们的妈妈'
        detail = (
            '护伤与救场：爸爸见焦黑面包先查看包扎杰夫伤手、轻声提议挽救惊喜；随后珍娜擦净灶台、爸爸指导杰夫轻拌蛋奶液，小火煎出金黄吐司、熬好热粥摆盘上托。'
            if idx == 0 else
            '惊喜与升华：双胞胎轻呼母亲节快乐，妈妈醒来看到美食与杰夫缠绷带的手瞬间猜透波折，赞叹美味紧拥姐弟，爸爸在门旁微笑，全篇倒装点明真爱胜于完美。'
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
            cue['para2MarkAnchor'] = '这对双胞胎把早餐端上楼，叫醒了他们的妈妈'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开头就是双胞胎成功把早餐端上楼叫醒妈妈，第一段必须写爸爸包扎伤手、携手清理备料、小火重做并摆盘就绪。'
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
        quote_clean = quote.rstrip('….')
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

    # Paragraph 2 (Sentences 6-11)
    add_given(1)
    for n in range(6, 12):
        add_sentence(n)

    # Review & grounded methodology sign-off (Rule 16: <=19 chars heading, <=48 chars detail!)
    counts = [
        sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    review_heading = '写到这里，护伤、重做与真爱全部闭环'
    review_detail = '从爸爸包扎伤手、小火重做吐司和热粥，到妈妈看懂绷带含泪相拥，全篇每处伏笔严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s11_heartfelt_love_finale',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    # Permanent hard bans (Rules 13, 18, 21)
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    assert '习语' not in dump_all, 'PERMANENT BAN: 习语 detected!'
    assert not re.search(r'(?<![然先])后发生', dump_all), 'PERMANENT BAN: use 然后发生 instead of 后发生!'
    assert '原文里' not in dump_all, 'PERMANENT BAN: use 原文中 instead of 原文里!'
    assert '又有' not in dump_all, 'PERMANENT BAN: avoid 又有!'
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
