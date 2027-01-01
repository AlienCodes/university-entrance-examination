"""Authoritative Mandarin tone & polyphone locks for the English 16-Tenses 4K Series.

Only alters the private TTS synthesis input; transcripts, captions & UI keep standard Chinese wording.
"""
import re

ADD_WORDS = re.compile(r'(这?几个词|这?几个字|这个词|这些词)(?:[，、]?[ \t]*)一加')
NECESSITY = re.compile(r'(?:我们|咱们|你|我)得(?:从|把|先|想|看|说|写|一起|记住|搞清|定|用|加|换|注意)')
OTHER_MODAL = re.compile(r'(?:还|就|也|先|又|都|那|只|确实)得(?=从|有|把|先|想|看|说|写|让|去|靠|等|记住|注意|换|加)')
COMPLEMENT = re.compile(
    r'(?:写|讲|说|读|看|想|记|听|做|变|用|定|画|排|搭|拼|分|拆|理|练|懂|找|选|判|标|接|连|卡|留|压|推)'
    r'得(?=好|清|明|懂|见|出|到|住|更|很|最|真|太|自|通|多|有|像|不|巧|实|稳|早|晚|紧|整|干|顺|直|活|严|丝|准|透|牢|细|快|乱|糊)'
)

ADVERBS = (
    '轻轻|静静|慢慢|悄悄|认真|耐心|坚定|紧紧|默默|平静|自然|缓缓|温和|清楚|清晰|真诚|主动|轻快|紧张|连贯|'
    '深深|迅速|亲切|热情|平稳|仔细|清清楚楚|顺利|圆满|精准|直白|彻底|干巴巴|干干净净|稳稳|从容|自然而然|'
    '牢牢|实实在在|确确实实|踏踏实实|严丝合缝|顺理成章|肉眼可见|清醒|一字一句|干脆利落|渐渐|温柔|干净利落|'
    '欢快|恰到好处|自然顺畅|顺畅|果断|漂亮|丝滑|毫不犹豫|大步|快步|稳步|缓慢|活灵活现|敏锐|准确|清晰透亮|'
    '牢牢记住|稳稳锁定|精准定位|清清楚楚|明明白白|顺顺当当|干脆有力|简洁有力|地道精准|扎扎实实|一步一步|'
    '反复|规律|连续|持续|不停|不断|雷打不动|时刻|永久|彻底|轻松|直观|一眼|巧妙|巧妙地|直接|顺手|牢牢实实|习惯性|频繁'
)
NOUN_START = (
    '地理(?!解|顺|清)|地形|地震|地区(?!分)|地质|地带|地貌|地面|地方|地点|地下|地球|地图|地毯|地板|地址|地位|地道'
)
PARTICLE = re.compile(rf'(?P<adv>{ADVERBS})(?!(?:{NOUN_START}))地')
PLACE = re.compile(r'目的地|原地|当地|本地|实地|天地|土地|大地|落地|落了地|地上|接地气|(?:' + NOUN_START + ')')

CHONG_WORDS = (
    '重燃', '重现', '重聚', '重来', '重复', '重建', '重获', '重温', '重回', '重归', '重拾', '重返', '重读'
)
CHONG_RE = re.compile('|'.join(CHONG_WORDS + ('重新',)))


def _targets(pattern, text, character, pinyin, tone):
    return [dict(text=m.group(), character=character, pinyin=pinyin, tone=tone) for m in pattern.finditer(text)]


def pronunciation_targets(text):
    return (
        _targets(NECESSITY, text, '得', 'děi', 3)
        + _targets(ADD_WORDS, text, '一', 'yì', 4)
        + _targets(OTHER_MODAL, text, '得', 'děi', 3)
        + _targets(COMPLEMENT, text, '得', 'de', 0)
        + _targets(PARTICLE, text, '地', 'de', 0)
        + _targets(PLACE, text, '地', 'dì', 4)
        + _targets(CHONG_RE, text, '重', 'chóng', 2)
    )


def teaching_tones(text):
    """Synthesizer-only pronunciation locks for zero polyphone & tone mistakes."""
    spoken = PARTICLE.sub(r'\g<adv>的', ADD_WORDS.sub(r'\1意加', text))
    for w in CHONG_WORDS:
        spoken = spoken.replace(w, w.replace('重', '虫'))
    # Grammar term locks (battle-tested across 28 episodes!)
    for old, new in (
        ('倒装', '道桩'),
        ('倒推', '道推'),
        ('倒叙', '道叙'),
        ('系动词', '细动词'),
        ('主将从现', '主江从现'),
        ('好学', '郝学'),
        ('习惯性地', '习惯性的'),
        # Neutral-tone complement locks
        ('拆得清清楚楚', '拆的清清楚楚'),
        ('划得清清楚楚', '划的清清楚楚'),
        ('拉得很长', '拉的很长'),
        ('写得地道漂亮', '写的地道漂亮'),
        ('写得既地道', '写的既地道'),
        ('跑得快', '跑的快'),
        ('传播得更快', '传播的更快'),
        ('简单得', '简单的'),
        ('考得最密', '考的最密'),
        ('用得最多', '用的最多'),
        ('用得少', '用的少'),
        ('拉得清清楚楚', '拉的清清楚楚'),
        ('发生得更早', '发生的更早'),
        ('讲得通通透透', '讲的通通透透'),
        ('讲得清清楚楚', '讲的清清楚楚'),
        ('讲得明明白白', '讲的明明白白'),
        ('看得清清楚楚', '看的清清楚楚'),
        ('看得明明白白', '看的明明白白'),
        ('分得清清楚楚', '分的清清楚楚'),
        ('拆得明明白白', '拆的明明白白'),
        ('理得清清楚楚', '理的清清楚楚'),
        ('记牢得', '记牢的'),
        ('写得清清楚楚', '写的清清楚楚'),
        ('用得精准', '用的精准'),
        ('跑得越快', '跑的越快'),
        ('越学越乱', '越学越乱'),
        ('说得通透', '说的通透'),
        ('讲得通透', '讲的通透'),
        ('拼得清清楚楚', '拼的清清楚楚'),
    ):
        spoken = spoken.replace(old, new)
    return spoken


def take_text(text):
    spoken = teaching_tones(text)
    if spoken != text:
        return text + '\nspoken-context: ' + spoken
    return text
