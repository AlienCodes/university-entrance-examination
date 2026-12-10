"""Compose the unified Episode 5 (2025 New Curriculum II - My Name Is Qiuyu) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_stand_pride'],
    2: ['s2_blackboard_share'],
    3: ['s3_autumn_harvest', 's3_gentle_rain'],
    4: ['s4_parents_wish'],
    5: ['s5_class_applause'],
    6: ['s6_desk_gather'],
    7: ['s7_chinese_teacher'],
    8: ['s8_write_names'],
    9: ['s9_clear_call'],
    10: ['s10_walk_confident'],
    11: ['s11_cultural_bridge'],
}

FOCUS = {
    1: 'had nearly let slip away',
    2: 'syllable by syllable',
    3: 'nourishes the earth',
    4: 'quiet warmth and steady growth',
    5: 'sparkling eyes and warm applause',
    6: 'determined to get the tones right',
    7: 'a “Chinese teacher” again',
    8: 'Chinese versions of their own names',
    9: 'a wave of genuine warmth',
    10: 'no longer felt awkward',
    11: 'a warm bridge for sharing my cultural identity',
}

BUILD_PARTS = {
    1: [
        ('Remembering the opportunity I had nearly let slip away,', '先发生：差点让宝贵机会溜走'),
        ('I stood up and decided to speak with pride.', '后发生：坚定起身决定自豪讲述'),
    ],
    2: [
        ('Walking to the blackboard,', '现在分词流畅衔接起立动作'),
        ('I wrote the two Chinese characters and pronounced “Qiuyu” clearly, syllable by syllable.', '写下汉字并逐音节清晰读出'),
    ],
    3: [
        ('I explained that “Qiu” means autumn, a season of harvest,', '同位语点明秋天的丰收意涵'),
        ('while “Yu” means gentle rain that nourishes the earth.', '对比连词加定语从句描绘细雨'),
    ],
    4: [
        ('My parents chose the name', '引出父母取名这一温情背景'),
        ('hoping I would bring quiet warmth and steady growth wherever I went.', '现在分词配状语从句道出期许'),
    ],
    5: [
        ('To my relief, instead of growing impatient,', '如释重负并反扣不耐烦担忧'),
        ('the thirty classmates listened with sparkling eyes and warm applause.', '眼神闪亮加温暖掌声衔接下段'),
    ],
    6: [
        ('Gathering around my desk,', '现在分词勾勒下课围拢画面'),
        ('they eagerly practiced saying “Qiuyu,” determined to get the tones right.', '热情练读并立志把声调读准'),
    ],
    7: [
        ('This time, I gladly became a “Chinese teacher” again,', '重拾“中文老师”回扣原文伏笔'),
        ('guiding their pronunciation patiently with a smile.', '现在分词伴随写出耐心与微笑'),
    ],
    8: [
        ('Several classmates even asked for Chinese versions of their own names,', '同学好奇自己名字的中文写法'),
        ('which I happily wrote down for them.', '非限制性定语从句写开心提笔'),
    ],
    9: [
        ('When a girl finally called out “Qiuyu” clearly,', '时间从句定格同学念准的一刻'),
        ('a wave of genuine warmth swept over me.', '无灵主语写出真挚暖流涌上心头'),
    ],
    10: [
        ('Leaving the classroom,', '现在分词轻巧推进走出教室'),
        ('I no longer felt awkward about how different my name sounded.', '心理释然彻底回收开篇难题'),
    ],
    11: [
        ('My name was never a barrier,', '否定起笔打破“名字是障碍”'),
        ('but a warm bridge for sharing my cultural identity.', '以温暖桥梁回扣文化身份升华'),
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

    paragraphs = [re.split(r'(?<=[.!?])\s+|(?<=[.!?]”)\s+(?=[A-Z“])', p) for p in source['原文']]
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
        heading = '受邀讲名字含义，迎来分享文化的良机' if idx == 0 else '同学满怀兴致围拢过来，交流升温'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '解释自己名字的含义' if idx == 0 else '纷纷走到我身边'
        detail = (
            '从躲避到自信：先写想起险些错失的机会而自豪起身，走上黑板写字清晰读音，拆解“秋雨”诗意与父母期许，赢得热烈掌声。'
            if idx == 0 else
            '从围拢到共鸣：同学热情练读声调，我欣然重当“中文老师”并替大家写中文名，听见清晰一声“秋雨”，感悟名字是文化桥梁。'
        )
        add(dict(
            chapter=ch,
            num=0,
            kind='given',
            heading=heading,
            detail=detail,
            locator=locator,
            sourcePairs=[(source['开头语'][idx], source['开头语译文'][idx])],
            marks=[dict(en=source['开头语'][idx], zh=source['开头语译文'][idx], anchor=anchor, at=1.2)],
            logic=detail,
        ), scripts['given'][idx])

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
        scene='s11_cultural_bridge',
        heading='写到这里，自信、交流与文化认同全部闭环',
        detail='从带着自豪起身、黑板写字讲透“秋雨”与父母期许赢得掌声，到课后重当“中文老师”、替同学写中文名并听见清晰唤名，伏笔环环相扣。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
