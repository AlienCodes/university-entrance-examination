"""Compose the unified Episode 4 (2025 New Curriculum I - Knock After the Rainy Night) storyboard & scripts."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

ART_SEQ = {
    1: ['s1_realize_fault'],
    2: ['s2_tell_wife'],
    3: ['s3_bake_biscuits'],
    4: ['s4_dog_treats'],
    5: ['s5_drive_sincere'],
    6: ['s6_door_surprise', 's6_toby_bounds'],
    7: ['s7_hand_apologize'],
    8: ['s8_forgiving_hug'],
    9: ['s9_tea_and_toby'],
    10: ['s10_invite_home'],
    11: ['s11_relaxed_smile'],
}

FOCUS = {
    1: 'needed Toby’s comfort',
    2: 'apologize to him in person',
    3: 'he had always loved',
    4: 'as a peace offering',
    5: 'with a sincere heart',
    6: 'wagging his tail',
    7: 'for leaving him no choice',
    8: 'a tight, forgiving hug',
    9: 'rested peacefully beside his chair',
    10: 'rain or shine',
    11: 'making room for what matters most',
}

BUILD_PARTS = {
    1: [
        ('I had cared so much about keeping my new house clean', '过去完成时回望雨夜私心'),
        ('that I forgot how deeply my brother needed Toby’s comfort.', '结果从句对照弟弟对托比的依赖'),
    ],
    2: [
        ('Setting aside my stubborn pride,', '现在分词写出放下固执自尊'),
        ('I told my wife I wanted to apologize to him in person.', '表明想亲自当面道歉的决心'),
    ],
    3: [
        ('Relieved and smiling,', '形容词短语写出妻子的欣慰'),
        ('she immediately baked a batch of warm biscuits', '后发生：立刻烤出热腾腾的饼干'),
        ('he had always loved.', '先发生：弟弟一直以来最爱吃'),
    ],
    4: [
        ('Before leaving,', '点出临出门前的小心思'),
        ('I also picked up a bag of dog treats for Toby', '特意为托比买一袋狗狗零食'),
        ('as a peace offering.', '点明这是一份和解小礼物'),
    ],
    5: [
        ('Though nervous about whether he would shut me out,', '省略从句呼应曾被拒绝的忐忑'),
        ('I drove straight to his house with a sincere heart.', '怀着真诚的心驱车直奔他家'),
    ],
    6: [
        ('When he opened the door, surprise flashed across his face', '弟弟开门瞬间脸上闪过惊讶'),
        ('while Toby bounded over, wagging his tail.', '托比热情蹦跳摇尾自然破冰'),
    ],
    7: [
        ('Handing him the warm biscuits and treats,', '现在分词写出边递礼物边开口'),
        ('I apologized sincerely for leaving him no choice that rainy evening.', '坦诚为雨夜没留选择致歉'),
    ],
    8: [
        ('After a quiet moment,', '片刻安静留出真实情感缓冲'),
        ('his eyes softened and he pulled me into a tight, forgiving hug.', '眼神柔和并给予紧紧的谅解拥抱'),
    ],
    9: [
        ('Over tea and biscuits, we talked for hours', '介词短语勾勒喝茶聊天的温馨画面'),
        ('while Toby rested peacefully beside his chair.', '托比安静伏伴，呼应不离不弃'),
    ],
    10: [
        ('Before saying goodbye,', '点出临走告别的时机'),
        ('I warmly invited them both back to my new home, rain or shine.', '邀请他们俩再来新家，无论晴天还是下雨'),
    ],
    11: [
        ('Seeing his relaxed smile, I knew', '现在分词承接弟弟的轻松笑容'),
        ('family means making room for what matters most.', '点明为珍贵之事留出空间，首尾呼应'),
    ],
}

BUILD_ACTIVE = {
    1: [0, 1],
    2: [0, 1],
    3: [0, 1],
    4: [1, 2],
    5: [0, 1],
    6: [0, 1],
    7: [0, 1],
    8: [0, 1],
    9: [0, 1],
    10: [0, 1],
    11: [0, 1],
}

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
        heading = '良心触动，终于认清错在自己' if idx == 0 else '带着热饼干，站上弟弟家门前'
        locator = '题给第一段段首' if idx == 0 else '题给第二段段首'
        anchor = '错的是我自己' if idx == 0 else '来到了弟弟家门口'
        detail = (
            '反思雨夜对弟弟做得过分而深感后悔，向支持自己的妻子说出当面道歉的想法，引出热饼干与狗狗零食，诚意拜访弟弟。'
            if idx == 0 else
            '先写门开后弟弟惊讶、托比欢快迎客，再递上礼物真诚致歉、相拥品茶畅聊，最后诚邀他们无论晴天还是下雨都随时再来新家。'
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
            para2Preview=(source['开头语'][1], source['开头语译文'][1]) if n in (3, 5) else None,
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
        scene='s11_relaxed_smile',
        heading='写到这里，反思、道歉与亲情全部闭环',
        detail='从反思雨夜私心、妻子现烤热饼干、添上狗狗零食，到托比破冰、递礼致歉、相拥品茶并诚邀无论晴天还是下雨都再来新家，伏笔环环相扣。',
        wordCounts=counts,
    ), scripts['review'])

    examples = [i for i, c in enumerate(cues) if c['kind'] == 'example']
    assert [cues[i]['num'] for i in examples] == list(range(1, 12))
    assert all(cues[i - 1]['kind'] == 'evidence' and cues[i - 1]['num'] == cues[i]['num'] for i in examples)
    return cues, lines


if __name__ == '__main__':
    cues, lines = edition()
    print('Cues:', len(cues), 'Word counts:', cues[-1]['wordCounts'])
