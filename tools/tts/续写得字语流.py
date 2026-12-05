"""Mark every 得 in a spoken turn for contextual listening; report lexical and surface tone separately."""
import hashlib
import json
import re
import wave

from 讲课变调 import pronunciation_targets


# Longer lexical verbs take precedence over a coincidental following 把, 有 or 先.
NEUTRAL_WORD = re.compile(r'觉得|记得|显得|懂得|认得|晓得|舍不得|巴不得|恨不得|怪不得')
LEXICAL_VERB = re.compile(r'(?:获|取|赢|博|习)得|得(?:以|知|分|奖|胜|益|失|意|逞|罪|来不易)')
COMPLEMENT = re.compile(r'(?:找|赶|追|顾|跑|等|拿|吃|站|坐|躲|逃|容|忍|猜|够|比|称|配|来|抓|回|听|写|读|见|看|说|做|装|攥|握|忙|急|累|接|过)得(?=到|起|上|住|下|过|紧|开|见|出|了|很|快|直|慢|清|稳|满|慌|哭|笑|简|这|温)')
MODAL = re.compile(r'(?:非|总|还|准|也|都|才|又|就|今年|现在|一家人|两人|我们|咱们|我)得(?=先|把|有|起身|想|赶|找|往|跑|从|写|问|等|看|去|由|靠|再|你)|得亏')
PUNCT = '。？！；\n'


def prosody_context(text, index):
    """Only consecutive printed syllables belong to a third-tone run; semantic grouping still matters."""
    from pypinyin import lazy_pinyin, Style
    following = re.match(r'[\u3400-\u9fff]{1,3}', text[index + 1:])
    if not following:
        return 'phrase_edge'
    syllables = lazy_pinyin(following[0], style=Style.TONE3, neutral_tone_with_five=True)
    if not syllables[0].endswith('3'):
        return 'other_tone'
    if len(syllables) > 1 and syllables[1].endswith('3'):
        return 'third_tone_chain'
    return 'third_tone_pair'


def contexts(text):
    if '得' not in text:
        return []
    readings = {}
    proper_names = {m.end()-1 for m in re.finditer('彼得', text)}
    for target in pronunciation_targets(text):
        if target['character'] != '得':
            continue
        for match in re.finditer(re.escape(target['text']), text):
            readings[match.start() + target['text'].index('得')] = target['pinyin']
    # As in 看得到, the 得 may be a complement even though 得到 is also a verb.
    for pattern, reading in ((NEUTRAL_WORD, 'de'), (COMPLEMENT, 'de'), (LEXICAL_VERB, 'dé'),
                             (MODAL, 'děi'), (re.compile('得到'), 'dé')):
        for match in pattern.finditer(text):
            readings.setdefault(match.start() + match[0].index('得'), reading)
    found = []
    for match in re.finditer('得', text):
        i = match.start()
        a = max((text.rfind(ch, 0, i) for ch in PUNCT), default=-1) + 1
        b = min((p for ch in PUNCT if (p := text.find(ch, i+1)) >= 0), default=len(text))
        reading = readings.get(i)
        found.append(dict(index=i, clause=text[a:b].strip(), lexical='dé' if i in proper_names else reading,
                          use='专名彼得（bǐ dé），按整词听读' if i in proper_names else None,
                          context=prosody_context(text, i) if reading == 'děi' else None,
                          review='待整句复听'))
    return found


def write_turn(directory, number, pcm, sr, text, start, checks=()):
    """Save the whole teacher turn at the original level, once for all occurrences."""
    targets = contexts(text)
    if not targets:
        return None
    import numpy as np
    by_index = {item['index']: item for item in checks if 'index' in item}
    for target in targets:
        evidence = by_index.get(target['index'])
        if evidence is None:
            continue
        target['lexical_matched'] = evidence.get('matched')
        for key in ('start', 'stop', 'measured_contour', 'phrase_listen', 'phrase_review_priority'):
            if key in evidence:
                target[key] = evidence[key]
    directory.mkdir(parents=True, exist_ok=True)
    samples = np.asarray(pcm)
    if np.issubdtype(samples.dtype, np.floating):
        samples = np.clip(np.rint(samples*32768), -32768, 32767)
    name = f'de-{number:03}.wav'
    with wave.open(str(directory / name), 'wb') as out:
        out.setparams((1, 2, sr, 0, 'NONE', 'not compressed'))
        out.writeframes(samples.astype('<i2', copy=False).tobytes())
    return dict(start=round(start, 4), stop=round(start+len(samples)/sr, 4),
                text=text, file=name, occurrences=targets)


def write_manifest(directory, media, turns):
    with media.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    report = dict(media=media.name, sha256=digest, turns=turns,
                  occurrences=sum(len(turn['occurrences']) for turn in turns))
    (directory/'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    return report
