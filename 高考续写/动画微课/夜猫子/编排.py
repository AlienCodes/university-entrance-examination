"""Compose the unified Episode 2 (2026 New Curriculum II - Night Owl) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_set_alarm', 's1_phone_desk'],
    2: ['s2_reach_dark'],
    3: ['s3_recall_warning'],
    4: ['s4_sleep_calm'],
    5: ['s5_dawn_alarm', 's5_sunlit_study'],
    6: ['s6_clear_notes'],
    7: ['s7_library_done', 's7_walk_roommates'],
    8: ['s8_morning_energy'],
    9: ['s9_call_parents'],
    10: ['s10_dad_phone_smile', 's9_call_parents'],
    11: ['s11_bright_routine'],
}

FOCUS = {
    1: 'across the room',
    2: 'instinctively reached for it',
    3: 'Tempted to grab it',
    4: 'Taking a deep breath',
    5: 'to silence the alarm',
    6: 'after a single reading',
    7: 'Finishing assignments before closing time',
    8: 'Not only did the chest pain vanish',
    9: 'before breakfast',
    10: 'had been up for hours',
    11: 'not in sleepless nights',
}

BUILD_PARTS = {
    1: [
        ('That evening, I shut down my laptop early,', '先早早关掉电脑'),
        ('set a dawn alarm,', '再定好明早闹钟'),
        ('and placed my phone across the room.', '把手机放到够不着的地方'),
    ],
    2: [
        ('When the dorm fell silent,', '宿舍安静下来的时刻'),
        ('my hand instinctively reached for it', '手本能地伸向手机'),
        ('before I remembered where it was.', '伸出手后才想起来位置'),
    ],
    3: [
        ('Tempted to grab it,', '过去分词写出内心动摇'),
        ('I suddenly recalled the doctor’s stern warning', '立刻回想起医生的警告'),
        ('and that sharp pain in my chest.', '呼应胸口那阵尖锐剧痛'),
    ],
    4: [
        ('Taking a deep breath,', '现在分词伴随平复情绪'),
        ('I listened to my roommates’ steady breathing', '听着室友平稳的呼吸声'),
        ('until sleep finally came.', '直到睡意自然而然到来'),
    ],
    5: [
        ('At dawn, I rose to silence the alarm', '黎明起身去关掉闹钟'),
        ('and walked to the sunlit study room with my books.', '带着书走向阳光自习室'),
    ],
    6: [
        ('Within weeks, instead of racing past midnight,', '用对比甩开昔日熬夜赶工'),
        ('I understood my notes after a single reading.', '看一遍就懂，点出精力集中'),
    ],
    7: [
        ('Finishing assignments before closing time,', '现在分词交代提前完工'),
        ('I walked back from the library with my roommates.', '和室友们一起走回宿舍'),
    ],
    8: [
        ('Not only did the chest pain vanish,', '部分倒装强调胸痛消失'),
        ('but steady energy also filled my mornings.', '承接写出清晨充沛精力'),
    ],
    9: [
        ('One bright morning,', '点出明媚清晨的时间'),
        ('I called my parents before breakfast', '特意在早饭前拨通电话'),
        ('and heard my father laugh in surprise.', '爸爸惊喜的笑声呼应改变'),
    ],
    10: [
        ('“You’re already up?” he asked,', '爸爸脱口而出的惊喜发问'),
        ('and I told him I had been up for hours', '过去完成时写早已起床'),
        ('and had already finished my homework.', '并列交代作业也早已写完'),
    ],
    11: [
        ('True comfort, I realized,', '插入语自然引出感悟'),
        ('lay not in sleepless nights,', '否定昔日熬夜的虚假慰藉'),
        ('but in a healthy routine.', '落脚健康有序的新作息'),
    ],
}

BUILD_ACTIVE = {
    1: [0, 2],
    2: [1, 2],
    3: [0, 1],
    4: [0, 1],
    5: [0, 1],
    6: [0, 1],
    7: [0, 1],
    8: [0, 1],
    9: [1, 2],
    10: [0, 1],
    11: [0, 1],
}

EXTRA_PHRASE_ZH = {
    'lay not in sleepless nights, but in a healthy routine.': '并不藏在不眠的深夜里，而藏在健康有序的新作息中。',
}


def edition():
    source = json.loads((HERE / '题目.json').read_text(encoding='utf-8'))
    recap_scenes = json.loads((HERE / '原题回顾分镜.json').read_text(encoding='utf-8'))
    notes = json.loads((HERE / '原文照应.json').read_text(encoding='utf-8'))
    points = json.loads((HERE / '逐句要点.json').read_text(encoding='utf-8'))
    gloss = json.loads((HERE / '英汉对照.json').read_text(encoding='utf-8'))
    panels = json.loads((HERE / '逐句画面.json').read_text(encoding='utf-8'))
    marks = json.loads((HERE / '原句提示.json').read_text(encoding='utf-8'))
    scripts = json.loads((HERE / '配音稿.json').read_text(encoding='utf-8'))

    paragraphs = [re.split(r'(?<=[.!?])\s+', p) for p in source['原文']]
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
        heading = '医生的警告让我决定改变' if idx == 0 else '适应新作息的努力慢慢有了回报'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '医生的警告让我深受触动' if idx == 0 else '我为适应新作息所做的努力有了回报'
        detail = (
            '下定决心改掉熬夜：写清当晚如何动手、面对诱惑如何克制，直到次日清晨真正早起。'
            if idx == 0 else
            '几周后努力见效：从学习效率、室友日常、健康恢复到向父母报喜，层层兑现回报。'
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
        scene='s11_bright_routine',
        heading='写到这里，作息、健康与亲情全部闭环',
        detail='从放远手机、克制诱惑、黎明走进阳光自习室，到效率提升、胸痛消失、早饭前向父母报喜，每一处伏笔都有了回响。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
