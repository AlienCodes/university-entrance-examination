"""Compose the unified Episode 8 (2023 New Curriculum I/II - 一匹马写出的奇迹) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_first_prize_news'],
    2: ['s2_share_with_sister'],
    3: ['s3_stage_pride'],
    4: ['s4_applause_hall'],
    5: ['s5_hold_certificate', 's5_teacher_audience'],
    6: ['s6_office_laugh'],
    7: ['s7_thank_teacher'],
    8: ['s8_pat_shoulder'],
    9: ['s9_playful_wink'],
    10: ['s10_sunlight_bridge'],
    11: ['s11_joy_writing'],
}

FOCUS = {
    1: "Paul Revere's horse had won first prize",
    2: 'who had patiently fixed my grammar',
    3: 'my heart pounding with pride rather than fear',
    4: "told straight from the horse's mouth",
    5: 'my social studies teacher beaming proudly',
    6: 'the same hearty laugh',
    7: 'trusting my stories',
    8: 'turned doubts into confidence',
    9: 'keep writing, again and again',
    10: 'from a barrier into a joyful bridge',
    11: 'awakened a lasting joy in writing',
}

BUILD_PARTS = {
    1: [
        ('Hardly able to believe my ears,', '然后发生：句首写意外惊喜'),
        ("I learned that my essay about Paul Revere's horse had won first prize.", '先发生：小马文章夺一等奖'),
    ],
    2: [
        ('Overjoyed, I rushed home to share the triumph with my older sister,', '形容词起笔飞奔回家报喜'),
        ('who had patiently fixed my grammar.', '定语从句回扣姐姐改语法'),
    ],
    3: [
        ('At the award presentation, I stepped onto the bright stage,', '扣住典礼场景走上明亮舞台'),
        ('my heart pounding with pride rather than fear.', '独立主格写自豪而非恐惧'),
    ],
    4: [
        ("As the host praised my funny story told straight from the horse's mouth,", '过去分词回扣原文地道表达'),
        ('warm applause filled the hall.', '无灵主语立住热烈现场感'),
    ],
    5: [
        ('Holding the shining certificate,', '现在分词定格手捧证书画面'),
        ('I spotted my social studies teacher beaming proudly in the audience.', '望见恩师微笑丝滑转入下段'),
    ],
    6: [
        ('Inside, he greeted me with the same hearty laugh', '抓住爽朗大笑立住恩师形象'),
        ('that had once welcomed my Titanic play.', '定语从句跨段回扣泰坦尼克'),
    ],
    7: [
        ('Deeply moved, I thanked him for trusting my stories', '过去分词起笔致谢昔日信任'),
        ('when writing in English felt painful.', '时间从句拉出前后反差分量'),
    ],
    8: [
        ('Patting my shoulder, he smiled and said', '伴随动作勾勒温暖慈爱神态'),
        ('applying myself had turned doubts into confidence.', '动名词主语回扣努力化自信'),
    ],
    9: [
        ('Then, with a playful wink, he added,', '介词短语捕捉风趣眨眼细节'),
        ('“Great, now keep writing, again and again.”', '幽默化用原文经典重写叮嘱'),
    ],
    10: [
        ('Stepping into the warm sunlight,', '现在分词切出暖阳融情于景'),
        ('I felt English transform from a barrier into a joyful bridge.', '妙喻英语由障碍化为桥梁'),
    ],
    11: [
        ('Not only had the contest brought a prize,', '句首部分倒装提升结尾质感'),
        ('but it had also awakened a lasting joy in writing.', '自然回扣长久写作之乐收官'),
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

    paragraphs = [re.split(r'(?<=[.!?])\s+|(?<=[.!?]["”])\s+(?=[A-Z"“])', p) for p in source['原文']]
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
        heading = '喜讯骤降惊觉夺冠，登台领奖望见恩师' if idx == 0 else '推门重逢爽朗笑声，英文由障碍化为桥梁'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '几乎忘了这场作文比赛时，消息传来了' if idx == 0 else '颁奖典礼结束后，我来到了老师的办公室'
        detail = (
            '报喜与登台：惊觉小马文章夺得一等奖、飞奔回家与改语法的姐姐分享喜悦；典礼上自豪登台赢得掌声，手捧证书望见台下微笑的恩师。'
            if idx == 0 else
            '致谢与升华：推门重逢老师爽朗大笑，真诚感谢昔日的信任，聆听他肯定努力并幽默寄语，步入暖阳感受英语变桥梁，收获长久写作之乐。'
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
            cue['para2Anchor'] = '瞄一眼题目已经给出的第二段开头'
            cue['para2MarkAnchor'] = '颁奖典礼结束后，我来到了老师的办公室'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段一开场就已经是颁奖典礼结束之后，第一段必须先写惊觉夺冠与向姐姐报喜，再写自豪登台获奖与望见台下恩师。'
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
        assert quote in orig, (n, quote, orig)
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

    # Review & grounded methodology sign-off
    counts = [
        sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s11_joy_writing',
        heading='写到这里，小马、恩师与写作之乐全部闭环',
        detail='从惊觉小马文章夺冠、与姐姐报喜并自信登台，到重逢恩师笑声、英语化作桥梁，全篇照应严丝合缝。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'BUILD_PARTS left label exceeds 12 chars'
    assert '习语' not in json.dumps({'cues': cues, 'lines': lines}, ensure_ascii=False), 'Forbidden word 习语 detected'
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
