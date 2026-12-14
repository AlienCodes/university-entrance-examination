"""Spoken-only corrections and listening targets for the Mandarin teacher.

Authoritative tone module for Episode 12 (2022 Zhejiang Jan - 病房里的并肩答卷).
Every episode's 合轨.py and 定稿合成.py MUST keep HERE at sys.path[0] and assert this module loads from HERE.
"""
import re

ADD_WORDS = re.compile(r'(这?几个词|这?几个字|这个词|这些词)(?:[，、]?[ \t]*)一加')
NECESSITY = re.compile(r'续写得从|(?:我们|咱们|你|我)得(?:从|把|先|想|看|说|写|交代|回答|至少|反复)|还得你往下写')
OTHER_MODAL = re.compile(r'(?:还|就|也|先|又|都|那|她|他)得(?=从|有|把|先|想|看|说|写|让|去|靠|等|问|想办法|交代|回答|至少|反复)|(?:^|(?<=[，。；：！？]))得(?=先|从|把)|准得(?=跑|去|来|赶|等|问|看|靠|花|住|输|赢|挨)|现在得(?=先|从|回|去|把|问|想|看|靠|等|写)')
COMPLEMENT = re.compile(r'(?:写|讲|说|读|看|想|记|听|做|摸|松动|描绘|描写|交代|表达|安排|过|留|睡|困|埋|拉|抓|扣|立|收|念|接|化解|理)得(?=好|清|明|懂|见|出|到|住|更|很|最|真|太|自|通|多|有|像|不|巧|实|稳|早|晚|紧|整|干|顺|直|栩|磕|走|从|如|活|生|淋|格|严|丝|克|着|[一二三四五六七八九十]分)')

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
    '空泛|扎实|出人意料|干脆凝练|艰难|扎扎实实|温柔有力|煞费苦心|认认真真|毫不迟疑'
)
NOUN_START = (
    '地理(?!解|顺|清)|地形|地震|地区(?!分)|地质|地带|地貌|地面(?!对|向|朝)|地方|地点(?!了?点?头)|'
    '地下(?:室|水|铁|通道)|地球|地图|地毯|地板|地址|地产|地位|地层|地主(?!动|持|导)|'
    '地处(?!理|置)|地表(?!达|示|现|露|明|演)|地道(?!谢|歉|别|出|破|来)|地步(?!入|行)'
)
PARTICLE = re.compile(rf'(?P<adv>{ADVERBS})(?!(?:{NOUN_START}))地')
PLACE = re.compile(r'目的地|原地|当地|实地|土地|大地|落地|设身处地|(?:' + NOUN_START + ')')
LEGACY_SNOW_ADVERBS = ('轻轻地', '温暖地', '静静地', '焦急地')

# Polyphone 重 (chóng, 2nd tone, homophonous with 虫) -> force 虫* on low-frequency words Qwen3-TTS may misread as zhòng.
CHONG_WORDS = (
    '重当', '重拾', '重逢', '重返', '重说', '重回', '重温',
    '重燃', '重现', '重聚', '重来', '重复', '重建', '重获', '双重',
    '重访', '重演', '重游',
)
CHONG_RE = re.compile('|'.join(CHONG_WORDS + ('重新',)))

# Polyphone & rare-pronunciation locks discovered in Ep 11 ear-audit:
# - 盛 (chéng = scoop/serve food, 2nd tone, homophonous with 成) vs shèng
# - 供餐 (gōngcān = serve meals, 1st tone, homophonous with 工餐) vs gòngcān
# - 压轴 (yāzhòu = finale, 4th tone, homophonous with 压骤) vs yāzhóu
# - 污渍 (wūzì = stains, 4th tone, homophonous with 污字) vs wūzi
# - 粗犷 (cūguǎng = rough/rugged, 3rd tone, homophonous with 粗广) vs cūkuáng
SHENG_CHENG_WORDS = ('盛沙拉', '盛上', '盛菜', '盛好', '盛满', '盛起', '盛出', '盛饭', '盛汤')
SHENG_CHENG_RE = re.compile('|'.join(SHENG_CHENG_WORDS))
GONG_CAN_RE = re.compile(r'供餐')
YA_ZHOU_RE = re.compile(r'压轴')
WU_ZI_RE = re.compile(r'污渍')
CU_GUANG_RE = re.compile(r'粗犷')
ZHI_SHI_RE = re.compile(r'只是')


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
            + _targets(CHONG_RE, text, '重', 'chóng', 2)
            + _targets(SHENG_CHENG_RE, text, '盛', 'chéng', 2)
            + _targets(GONG_CAN_RE, text, '供', 'gōng', 1)
            + _targets(YA_ZHOU_RE, text, '轴', 'zhòu', 4)
            + _targets(WU_ZI_RE, text, '渍', 'zì', 4)
            + _targets(CU_GUANG_RE, text, '犷', 'guǎng', 3)
            + _targets(ZHI_SHI_RE, text, '只', 'zhǐ', 3))


def teaching_tones(text):
    """Only alter the private synthesis input; transcripts keep their original wording."""
    spoken = PARTICLE.sub(r'\g<adv>的', _legacy_tones(text))
    for w in CHONG_WORDS:
        spoken = spoken.replace(w, w.replace('重', '虫'))
    for w in SHENG_CHENG_WORDS:
        spoken = spoken.replace(w, w.replace('盛', '成'))
    spoken = spoken.replace('供餐', '工餐')
    spoken = spoken.replace('压轴', '压骤')
    spoken = spoken.replace('污渍', '污字')
    spoken = spoken.replace('粗犷', '粗广')
    spoken = spoken.replace('只是', '止是')
    spoken = spoken.replace('粘在', '沾在')
    spoken = spoken.replace('粘稠', '年稠')
    spoken = spoken.replace('再添一丝', '再添忆丝')
    spoken = spoken.replace('一箭双雕', '疑箭双雕')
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
