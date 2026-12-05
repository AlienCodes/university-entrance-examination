"""Spoken-only corrections and listening targets for the Mandarin teacher."""
import re

# In 这几个词一加, 一 precedes the first-tone verb 加. A number or a brand needs
# its own reading, so leave literal arithmetic and names outside this pattern.
ADD_WORDS = re.compile(r'(这?几个词|这?几个字|这个词|这些词)(?:[，、]?[ \t]*)一加')
NECESSITY = re.compile(r'续写得从|(?:我们|咱们|你|我)得(?:从|把|先|想|看|说|写|交代|回答)|还得你往下写')
OTHER_MODAL = re.compile(r'(?:还|就|也|先|又|都|那|她|他)得(?=从|有|把|先|想|看|说|写|让|去|靠|等|问|想办法|交代|回答)|(?:^|(?<=[，。；：！？]))得(?=先|从|把)|准得(?=跑|去|来|赶|等|问|看|靠|花|住|输|赢|挨)|现在得(?=先|从|回|去|把|问|想|看|靠|等|写)')
COMPLEMENT = re.compile(r'(?:写|讲|说|读|看|想|记|听|做|描绘|描写|交代|表达|安排|过)得(?=好|清|明|懂|见|出|到|住|更|很|最|真|太|自|通|多|有|像|不|[一二三四五六七八九十]分)')

# The same 地 can start a noun, e.g. 自然地理. Limit overrides to common
# adverbs and protect place/geography words.
ADVERBS = '轻轻|静静|慢慢|悄悄|焦急|温暖|认真|激动|耐心|坚定|小心翼翼|紧紧|默默|平静|自然|缓缓|偷偷|轻声|温和|清楚|清晰|真诚|主动|轻快|紧张|连贯|深深|轻柔|安静|迅速|亲切|小声|热情|平稳|高兴|仔细|清清楚楚'
# “慢慢地下车” contains the adverbial 地, while “地下室” is a place.
NOUN_START = '地理|地形|地震|地区|地质|地带|地貌|地面|地方|地点|地下(?:室|水|铁|通道)|地球|地图|地毯|地板|地址|地产|地位|地层|地主|地处|地表'
PARTICLE = re.compile(rf'(?P<adv>{ADVERBS})(?!(?:{NOUN_START}))地')
PLACE = re.compile(r'目的地|原地|当地|实地|土地|大地|(?:' + NOUN_START + ')')
LEGACY_SNOW_ADVERBS = ('轻轻地', '温暖地', '静静地', '焦急地')


def _legacy_tones(text):
    text = text.replace('续写得从这个难处往下讲', '续写，我们得从这个难处往下讲')
    return ADD_WORDS.sub(r'\1意加', text)


def _targets(pattern, text, character, pinyin, tone):
    return [dict(text=match.group(), character=character, pinyin=pinyin, tone=tone)
            for match in pattern.finditer(text)]


def pronunciation_targets(text):
    """Target actual takes for listening. Tone 0 denotes an unstressed neutral syllable."""
    return (_targets(NECESSITY, text, '得', 'děi', 3)
            + _targets(ADD_WORDS, text, '一', 'yì', 4)
            + _targets(OTHER_MODAL, text, '得', 'děi', 3)
            + _targets(COMPLEMENT, text, '得', 'de', 0)
            + _targets(PARTICLE, text, '地', 'de', 0)
            + _targets(PLACE, text, '地', 'dì', 4))


def teaching_tones(text):
    """Only alter the private synthesis input; transcripts keep their original wording."""
    return PARTICLE.sub(r'\g<adv>的', _legacy_tones(text))


def take_text(text):
    """Keep the identity of approved takes that already used this pronunciation.

    The archived snow recording applied the four neutral 地 overrides *after*
    computing its key. New listening annotations alone don't require a retake.
    """
    original = _legacy_tones(text)
    old_targets = (_targets(NECESSITY, text, '得', 'děi', 3)
                   + _targets(ADD_WORDS, text, '一', 'yì', 4))
    key = text
    if old_targets:
        key += '\nspoken: ' + original + '\ntones: ' + ' '.join(t['pinyin'] for t in old_targets)
    previous_input = original
    for word in LEGACY_SNOW_ADVERBS:
        previous_input = previous_input.replace(word, word[:-1] + '的')
    spoken = teaching_tones(text)
    if spoken != previous_input:
        key += '\nspoken-context: ' + spoken
    return key
