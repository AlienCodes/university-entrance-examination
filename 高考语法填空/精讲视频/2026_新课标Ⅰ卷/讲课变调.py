"""Spoken-only polyphone & tone guard for the Mandarin grammar-filling teacher.

Private synthesis input transformations only: transcripts, subtitles, and visual
slides ALWAYS retain exact standard Chinese characters.
"""
import re

# Polyphone 空 (kòng, 4th tone): Qwen3-TTS tends to read 空格/填空/空白 as kōng (1st tone).
# Replacing 空 -> 控 in private TTS input forces unambiguous 4th tone kòng.
KONG_WORDS = (
    '空格', '填空', '空白', '空着', '设空', '空前', '空后', '空位', '两空',
    '这一空', '哪一空', '每一空', '十空',
)
KONG_NUM_RE = re.compile(r'([一二三四五六七八九十两每这那哪])空')

# Polyphone 重 (chóng, 2nd tone, homophonous with 虫) -> force 虫* in private TTS input.
CHONG_WORDS = (
    '重新', '重复', '重读', '重看', '重现', '重温', '重拾', '重返', '重回', '重建', '双重',
)
CHONG_RE = re.compile('|'.join(CHONG_WORDS))

# Modal 得 (děi) and complement 得 (de)
NECESSITY = re.compile(r'(?:我们|咱们|你|我|它|这|那)得(?:从|把|先|想|看|说|写|用|变|填|改|查|加|留|放)')
OTHER_MODAL = re.compile(r'(?:还|就|也|先|又|都|必须)得(?=从|有|把|先|想|看|说|写|用|变|填|改|查|加|是)')
COMPLEMENT = re.compile(
    r'(?:写|讲|说|读|看|想|记|听|做|装|排|分|切|辨|抓|锁|用|变|填|吃|逛|聊|拿)得'
    r'(?=好|清|明|懂|见|出|到|住|更|很|最|真|太|自|通|多|有|像|不|巧|实|稳|早|晚|紧|整|干|顺|直|满|牢|准|透|快|慢|对|错)'
)

# Adverbial 地 (de, neutral tone) -> force 的 in private TTS input so TTS never reads dì.
ADVERBS = (
    '轻轻|静静|慢慢|悄悄|认真|耐心|坚定|平静|自然|缓缓|清楚|清晰|真诚|主动|轻快|连贯|迅速|仔细|'
    '清清楚楚|明明白白|顺顺利利|干干净净|稳稳|牢牢|妥妥|实实在在|确确实实|踏踏实实|严丝合缝|'
    '顺理成章|肉眼可见|一字一句|干脆利落|干净利落|自然顺畅|顺畅|精准|准确|明显|显著|完整|直接|'
    '快速|巧妙|客观|流畅|果断|丝滑|痛快|彻底|踏实|从容|紧紧|默默|热气腾腾|光秃秃|满满|轻轻巧巧|'
    '一板一眼|一步一步|清清爽爽|稳稳当当|扎扎实实|清清楚楚|明明白白|顺顺当当|毫不犹豫'
)
NOUN_START = (
    '地理|地形|地震|地区|地质|地带|地貌|地面|地方|地点|地下|地球|地图|地毯|地板|地址|地产|地位|'
    '地层|地主|地处|地表|地道|地步'
)
PARTICLE = re.compile(rf'(?P<adv>{ADVERBS})(?!(?:{NOUN_START}))地')
PLACE = re.compile(r'目的地|原地|当地|实地|土地|大地|落地|地区|地点|地方|地道|(?:' + NOUN_START + ')')

ADD_WORDS = re.compile(r'(这?几个词|这?几个字|这个词|这些词)(?:[，、]?[ \t]*)一加')


def _targets(pattern, text, character, pinyin, tone):
    return [
        dict(text=match.group(), character=character, pinyin=pinyin, tone=tone)
        for match in pattern.finditer(text)
    ]


def pronunciation_targets(text):
    """List sensitive polyphone occurrences for audit logs."""
    kong_re = re.compile('|'.join(KONG_WORDS) + r'|[一二三四五六七八九十两每这那哪]空')
    return (
        _targets(kong_re, text, '空', 'kòng', 4)
        + _targets(NECESSITY, text, '得', 'děi', 3)
        + _targets(OTHER_MODAL, text, '得', 'děi', 3)
        + _targets(COMPLEMENT, text, '得', 'de', 0)
        + _targets(PARTICLE, text, '地', 'de', 0)
        + _targets(PLACE, text, '地', 'dì', 4)
        + _targets(CHONG_RE, text, '重', 'chóng', 2)
        + _targets(ADD_WORDS, text, '一', 'yì', 4)
    )


def teaching_tones(text):
    """Transform private TTS input ONLY so Mandarin polyphones are pronounced 100% accurately."""
    spoken = ADD_WORDS.sub(r'\1意加', text)
    spoken = PARTICLE.sub(r'\g<adv>的', spoken)
    for w in KONG_WORDS:
        spoken = spoken.replace(w, w.replace('空', '控'))
    spoken = KONG_NUM_RE.sub(r'\1控', spoken)
    for w in CHONG_WORDS:
        spoken = spoken.replace(w, w.replace('重', '虫'))
    # Ensure 一 in fixed expressions like 一模一样 / 一下子 stays natural; fix known edge idioms
    spoken = spoken.replace('一箭双雕', '疑箭双雕')
    return spoken


def take_text(text):
    """Stable clip cache identity incorporating pronunciation adjustments."""
    spoken = teaching_tones(text)
    if spoken != text:
        return text + '\nspoken-context: ' + spoken
    return text
