"""Spoken-only corrections and listening targets for the Mandarin teacher.

Authoritative tone module for Episode 20 (x07 · 2025年12月 T8联考 · 老书店的新生).
Every episode's 合轨.py and 定稿合成.py MUST keep HERE at sys.path[0] and assert this module loads from HERE.
"""
import re

ADD_WORDS = re.compile(r'(这?几个词|这?几个字|这个词|这些词)(?:[，、]?[ \t]*)一加')
NECESSITY = re.compile(r'续写得从|(?:我们|咱们|你|我)得(?:从|把|先|想|看|说|写|交代|回答|至少|反复)|还得你往下写')
OTHER_MODAL = re.compile(r'(?:还|就|也|先|又|都|那|她|他|只)得(?=从|有|把|先|想|看|说|写|让|去|靠|等|问|想办法|交代|回答|至少|反复|一把)|(?:^|(?<=[，。；：！？]))得(?=先|从|把)|准得(?=跑|去|来|赶|等|问|看|靠|花|住|输|赢|挨)|现在得(?=先|从|回|去|把|问|想|看|靠|等|写)')
COMPLEMENT = re.compile(r'(?:写|讲|说|读|看|想|记|听|做|吃|摸|变|磨|松动|感动|擦|煎|烫|疼|描绘|描写|交代|刻画|衬托|呈现|开启|衔接|真实|表达|安排|过|留|睡|困|埋|拉|抓|扣|立|收|念|接|化解|理|忙|滑稽|漫长|羞|显|卖|吆喝|渲染|吓|寂静|清扫|倒推|惊讶|惊|标|定|传神|托)得(?=好|清|明|懂|见|出|到|住|更|很|最|真|太|自|通|多|有|像|不|巧|实|稳|早|晚|紧|整|干|顺|直|栩|磕|走|从|如|活|生|淋|格|严|丝|克|着|酥|恰|难|叫|忍|把|过|焦|粗|合|十|水|就|让|热|脸|发|极|温|踏|那|天|一|暖|比|愣|扎|沉|既|特|[一二三四五六七八九十]分)')

ADVERBS = (
    '轻轻|静静|慢慢|悄悄|焦急|温暖|认真|激动|耐心|坚定|小心翼翼|紧紧|默默|平静|自然|缓缓|偷偷|轻声|温和|'
    '清楚|清晰|真诚|主动|轻快|紧张|连贯|深深|轻柔|安静|安安静静|迅速|亲切|小声|热情|平稳|高兴|仔细|'
    '清清楚楚|顺利|放心|开心|圆满|精准|直白|彻底|干巴巴|云淡风轻|干干净净|素昧平生|本能|匆匆忙忙|'
    '斩钉截铁|直截了当|惊喜|稳稳|从容|自然而然|牢牢|实实在在|确确实实|踏踏实实|手忙脚乱|猛|空洞|刻意|'
    '严丝合缝|顺理成章|肉眼可见|清醒|毫无来由|一字一句|神情严肃|严肃|惊讶|坦诚|灿烂|自信|直勾勾|'
    '干脆利落|渐渐|温柔|公正|干净利落|诚挚|嘴硬|固执|欣慰|欢快|冷冰冰|坦荡|恰到好处|自然顺畅|顺畅|'
    '久违|果断|漂亮|一遍又一遍|赞许|一个音节一个音节|贴心|兴致勃勃|发自内心|满心欢喜|满怀深情|'
    '满怀热情|礼貌|巧妙|谦逊|专注|生硬|丝滑|一个不落|欣然|从容不迫|毫不犹豫|迫不及待|不由自主|'
    '情不自禁|心满意足|愧疚|感激|诚恳|勇敢|坦然|大方|大步|快步|稳步|缓慢|活灵活现|'
    '不假思索|难以置信|欣喜若狂|骄傲|自豪|俏皮|笃定|'
    '严严实实|合乎情理|释怀|细腻|轻快灵动|暗暗|深受感动|'
    '不安|微微|竭尽所能|由衷|干脆有力|简洁有力|地道精准|'
    '鼓励|默契|一针见血|有画面感|'
    '空泛|扎实|出人意料|干脆凝练|艰难|扎扎实实|温柔有力|煞费苦心|认认真真|毫不迟疑|'
    '不声张|恰如其分|满怀期待|轻手轻脚|细心|干脆深情|简洁利落|简洁温暖|失望|'
    '惊喜万分|满脸惊喜|机灵|满心兴奋|满怀憧憬|无声胜有声|满怀自豪|简洁地道|体面|整整齐齐|'
    '同样|如释重负|郑重其事|无忧无虑|毫无怨言|满怀成就感|关切|'
    '短暂|盲目|冷静|善意|传神|干脆|真实|悄悄地|悄无声息|'
    '热切|整齐|满怀希望|满怀感激|全神贯注|兴奋|夸张|稳妥|务实|熟门熟路|踏实|心疼|体贴|满怀信心|'
    '长长|凶猛|泛泛|火辣辣|一气呵成|怒气冲冲|'
    '深情|极其缓慢|好奇|垂头丧气|发愁|剧烈|顺滑|精神抖擞|美滋滋|欢蹦乱跳|跌跌撞撞|兴冲冲|动情|孤零零|明明白白|由衷欢喜|调皮|流畅|'
    '想当然|爽快|安安稳稳|悄无声息|一尘不染|干脆利落|毫无保留|柔声|轻柔|层层递进|完好无损|自然柔和|利落|'
    '呼呼|直直|气喘吁吁|轻描淡写|暖烘烘|合情合理|克制温暖|分秒不差|会心|深刻|柔和|轻松'
)
NOUN_START = (
    '地理(?!解|顺|清)|地形|地震|地区(?!分)|地质|地带|地貌|地面(?!对|向|朝)|地方|地点(?!了?点?头|明|出|破|亮|燃|题|播|评)|'
    '地下(?:室|水|铁|通道)|地球|地图|地毯|地板|地址|地产|地位|地层|地主(?!动|持|导)|'
    '地处(?!理|置)|地表(?!达|示|现|露|明|演)|地道(?!谢|歉|别|出|破|来)|地步(?!入|行)'
)
PARTICLE = re.compile(rf'(?P<adv>{ADVERBS})(?!(?:{NOUN_START}))地')
PLACE = re.compile(r'目的地|原地|当地|本地|实地|雪地|天地|土地|大地|落地|营地|地上|跪地|设身处地|接地气|铺天盖地|(?:' + NOUN_START + ')')
LEGACY_SNOW_ADVERBS = ('轻轻地', '温暖地', '静静地', '焦急地')

CHONG_WORDS = (
    '重当', '重拾', '重逢', '重返', '重说', '重回', '重温',
    '重燃', '重现', '重聚', '重来', '重复', '重建', '重获', '双重',
    '重访', '重演', '重游', '重临', '重归',
)
CHONG_RE = re.compile('|'.join(CHONG_WORDS + ('重新',)))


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
            + _targets(PLACE, text, '地', 'dì', 4)
            + _targets(CHONG_RE, text, '重', 'chóng', 2))


# Exact S03 build[1] clip praised by user (image15) — preserve its approved v3 recording byte-for-byte!
KEEP_LEGACY_DAOZHUANG = {
    '莎拉才真正明白，这座宁静孤岛曾多么深刻地滋养着年轻的生命。主句把助动词提到主语前构成部分倒装；从句中多年的滋养发生在更早之前，用过去完成时把时间先后交代得清清楚楚。',
}


def teaching_tones(text):
    """Only alter the private synthesis input; transcripts & UI keep their standard wording."""
    spoken = PARTICLE.sub(r'\g<adv>的', _legacy_tones(text)).replace('·', '')
    for w in CHONG_WORDS:
        spoken = spoken.replace(w, w.replace('重', '虫'))
    # Strictly lock 4th-tone dào + 1st-tone zhuāng ("道桩") on 倒装 (user-mandated!), preserving praised S03 build[1]
    if text in KEEP_LEGACY_DAOZHUANG:
        spoken = spoken.replace('倒装', '道装')
    else:
        spoken = spoken.replace('倒装', '道桩')
    spoken = spoken.replace('前倒后不倒', '前道后不道')
    # Strictly lock 1st-tone bā ("八") on every standalone 咖啡吧 (NOT 咖啡吧台 which is naturally bā tái)
    spoken = re.sub(r'咖啡吧(?!台)', '咖啡八', spoken)
    # Neutral-tone complement locks so Qwen3-TTS never misreads complement 得 as 2nd-tone dé
    for old, new in (
        ('标得清清楚楚', '标的清清楚楚'),
        ('接得水到渠成', '接的水到渠成'),
        ('倒推得清清楚楚', '倒推的清清楚楚'),
        ('交代得明明白白', '交代的明明白白'),
        ('交代得清清楚楚', '交代的清清楚楚'),
        ('惊讶得一下子愣', '惊讶的一下子愣'),
        ('惊讶得愣住了', '惊讶的愣住了'),
        ('惊得愣在原地', '惊的愣在原地'),
        ('写得很感人', '写的很感人'),
        ('写得扎实又周全', '写的扎实又周全'),
        ('写得生动又饱满', '写的生动又饱满'),
        ('写得格外传神', '写的格外传神'),
        ('写得扎实又饱满', '写的扎实又饱满'),
        ('写得满是人情味', '写的满是人情味'),
        ('写得立体诱人', '写的立体诱人'),
        ('写得既地道又不啰嗦', '写的既地道又不啰嗦'),
        ('托得特别真实', '托的特别真实'),
        ('终点定得清清楚楚', '终点定的清清楚楚'),
        ('脉络定得明明白白', '脉络定的明明白白'),
        ('传神得多', '传神的多'),
        ('逻辑理得清清楚楚', '逻辑理的清清楚楚'),
        ('呈现得格外真切', '呈现的格外真切'),
        ('衔接得天衣无缝', '衔接的天衣无缝'),
        ('变得更重了', '变的更重了'),
        ('变得沉重', '变的沉重'),
    ):
        spoken = spoken.replace(old, new)
    return spoken


def take_text(text):
    """Keep the identity of approved takes that already used this pronunciation."""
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
