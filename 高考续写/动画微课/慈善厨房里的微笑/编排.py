"""Compose the unified Episode 11 (2022 Zhejiang June - 慈善厨房里的微笑) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_serve_salad'],
    2: ['s2_warm_smiles'],
    3: ['s3_rough_man'],
    4: ['s4_lady_nods'],
    5: ['s5_shift_done'],
    6: ['s6_lesson_respect'],
    7: ['s7_wipe_tables'],
    8: ['s8_warm_neighbors'],
    9: ['s9_approach_lady', 's9_sign_next_week'],
    10: ['s10_glowing_windows'],
    11: ['s11_feel_like_home'],
}

FOCUS = {
    1: 'we had spent hours preparing',
    2: 'Far from showing the hatred I had feared',
    3: 'softened his gaze',
    4: 'nodded encouragingly',
    5: 'tired yet proud',
    6: 'What had begun merely as a graduation requirement',
    7: 'gentle eyes behind those worn coats',
    8: 'not strangers to fear, but ordinary neighbors',
    9: 'gladly signed up with the lady',
    10: 'looked back at the glowing windows',
    11: 'Never before had I realized',
}

BUILD_PARTS = {
    1: [
        ('Greeting each guest warmly, I served generous portions of hot soup and fresh salad', '然后发生：热情盛热汤沙拉'),
        ('that we had spent hours preparing.', '先发生：此前耗时备好餐食'),
    ],
    2: [
        ('Far from showing the hatred I had feared,', '介词短语干脆反转敌意顾虑'),
        ('people of all ages smiled back with sincere thanks.', '各龄来客微笑道谢照应原文'),
    ],
    3: [
        ('Even a rough-looking man in a torn coat softened his gaze,', '特写反转前文显凶悍的伏笔'),
        ('taking his bowl and wishing me well.', '并列现在分词作伴随状语'),
    ],
    4: [
        ('Noticing my nervousness fade,', '现在分词承接紧张悄然消散'),
        ('the kind lady beside me nodded encouragingly as we refilled the trays.', '回收身旁和善女士默契续餐'),
    ],
    5: [
        ('As everyone enjoyed a warm meal,', '时间从句回收原文热饭线索'),
        ('my friends and I finished our shift, tired yet proud.', '双形容词收束接住第二段'),
    ],
    6: [
        ('What had begun merely as a graduation requirement', '主语从句回扣开头毕业要求'),
        ('had become a lasting lesson in respect.', '过去完成时对照点明成长'),
    ],
    7: [
        ('While wiping tables with my friends,', '省略从句还原餐后收尾实景'),
        ('I recalled the gentle eyes behind those worn coats.', '细节交融回扣衣衫破旧伏笔'),
    ],
    8: [
        ('They were not strangers to fear,', '否定起笔打破初见发慌偏见'),
        ('but ordinary neighbors longing for warmth and dignity.', '对照收束配后置定语显共情'),
    ],
    9: [
        ('Before leaving, I gladly signed up with the lady for next weekend,', '具体行动回扣开头报名线索'),
        ('no longer for credit.', '四词收尾点明初心真正蜕变'),
    ],
    10: [
        ('Stepping into the cool evening breeze,', '现在分词带出步出大楼动作'),
        ('I looked back at the glowing windows.', '冷暖意境对照烘托温暖氛围'),
    ],
    11: [
        ('Never before had I realized', '否定副词前置触发部分倒装'),
        ('that a simple smile and warm food could make anywhere feel like home.', '微笑热饭融汇家味升华主题'),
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
        heading = '灿烂微笑化解隔阂，自豪完成志愿班次' if idx == 0 else '打破偏见主动续约，微笑热饭点亮家味'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '当他们朝我走来时，我露出了最灿烂、最开心的笑容' if idx == 0 else '我真高兴能以这样的方式修满我的社区服务时长'
        detail = (
            '互动与转暖：热情问候来客盛上热汤与新鲜沙拉，各龄客人们微笑道谢、粗犷男子柔和目光送上祝福；女士鼓励点头续餐，众人享用热饭，我与好友自豪结束班次。'
            if idx == 0 else
            '成长与升华：志愿经历化作尊重之课，擦桌回想温和眼神并打破偏见；临别主动报名下周末不再为学分，步入晚风回望暖窗，点明微笑与热饭带来家的温暖。'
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
            cue['para2MarkAnchor'] = '我真高兴能以这样的方式修满我的社区服务时长'
            cue['para2HintAnchor'] = '这一句直接把第一段的脉络倒推出来了'
            cue['para2EndAnchor'] = '那么第一段必须稳稳完成三个过渡'
            cue['para2Hint'] = '由第二段开头倒推：既然下段开场已满心欢喜地修满时长，第一段必须写热情盛热汤与沙拉收获微笑道谢、反转凶悍顾虑并获女士点头，最后圆满结束本班工作。'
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

    # Review & grounded methodology sign-off (Rule 16: <=19 chars heading, <=48 chars detail!)
    counts = [
        sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", c['en']))
            for c in cues if c['chapter'] == part and c['kind'] == 'example')
        for part in ('第一段', '第二段')
    ]
    assert all(75 <= cnt <= 98 for cnt in counts) and counts[0] != counts[1], counts
    review_heading = '写到这里，微笑、尊重与家的温暖全部闭环'
    review_detail = '从盛上热汤沙拉收获微笑、女士鼓励续餐，到打破偏见主动续约、晚风中回望暖窗，全篇照应严丝合缝。'
    assert len(review_heading) <= 19, len(review_heading)
    assert len(review_detail) <= 48, len(review_detail)
    add(dict(
        chapter='收笔自查',
        num=0,
        kind='review',
        scene='s11_feel_like_home',
        heading=review_heading,
        detail=review_detail,
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    assert all(len(w) <= 12 for ps in BUILD_PARTS.values() for _, w in ps), 'Rule 13: build label > 12 chars causes orphan wrap'
    # Permanent hard ban on 习语 and 7月/七月 (Rule 18 + user June requirement)
    dump_all = json.dumps(cues, ensure_ascii=False) + json.dumps(lines, ensure_ascii=False)
    assert '习语' not in dump_all, 'PERMANENT BAN: 习语 detected!'
    assert '7月' not in dump_all and '七月' not in dump_all, 'Must be 2022 Zhejiang June (6月), never 7月!'
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
