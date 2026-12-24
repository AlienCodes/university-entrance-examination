"""Synthesize, ASR-verify (100% Golden-Middle Warm Human Engine v4 + zero-breath/anti-falsetto/anti-robot), mix, verify, and export Episode 19 (x04 · 2026年4月 T8联考 · 寒夜里的热奶茶)."""
import argparse
import ctypes
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import gc
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from 合轨 import HERE, ROOT, clip_id, sentences
from 编排 import edition

sys.path.insert(0, str(HERE.parent / '逐篇详讲'))
sys.path.insert(0, str(HERE.parent / '雪夜被困/自然配音'))
sys.path.insert(0, str(ROOT / 'tools/tts'))
sys.path.insert(0, str(ROOT / '高考语法填空/tools'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
sys.path.insert(0, str(HERE))
from audio import clipkey, profile, TEACHER, RATE
from 去呼吸 import clean_teacher_audio, audit_teacher_audio
import 讲课变调 as _tone_mod
assert Path(_tone_mod.__file__).resolve().parent == HERE, _tone_mod.__file__
from 讲课变调 import teaching_tones, pronunciation_targets

ASR_TAG = 'zh-small-v3'
RERECORD_REV = 1

# Shared closing lines approved & cached across Ep 1–18 (recorded with user's real warm lecture voice `prompt`)
SHARED_SERIES_CLOSING = {
    '我们在写读后续写时，可以先看一下第二段开头，它会暗示我们故事走向怎样的结局；再盘点一下原文给我们的所有条件和现有人物，思考如何依靠这些现有条件去解决文章留下的问题，让前后形成一个完整的逻辑闭环，这是写读后续写最根本的一个思考维度。',
    '好，以上就是这篇续写的所有内容，希望你能有所收获，我们下一篇再见。',
}

# PERMANENT RULE 31 (Golden-Middle Warm Human Engine v4):
# 100% of Episode 19 ZH clips clone the user's REAL warm lecture voice (`用户本人_2.json` / `prompt`),
# NEVER deadpan `STEADY_OPENING_REF`, with natural unhurried pacing (5.15–5.45 cps), rich 抑扬顿挫,
# moderate anti-falsetto, 100% 4th-tone 道装 on 倒装, and strict ZERO breath!
STEADY_BARITONE_CLIPS = set()
FORCE_RERECORD_SEEDS = {
    '今天我们来看二零二六年四月八省联考的读后续写，我们先来回顾一下原题的剧情。': (61823, 2),
    '英语简单句只能有一个主句谓语动词，这里“递出”已经作谓语了，同时发生的“轻声道歉”直接改成现在分词作伴随状语，句子既紧凑又顺畅。': (74219, 2),
    '轻声为送晚了而表示歉意。因为前面主句已经有了谓语动词，这里把道歉变成现在分词作伴随状语，一句话就把动作和诚恳的态度同时呈现了出来。': (89113, 2),
}

# Natural breathing-pause markers on long narration clips (>=240 chars) so pace stays unhurried (~5.15–5.45 cps)
# with ZERO rushing and ZERO breath (Rule 29: never add …… on review[0]/[1]).
PER_CLIP_VOICE_INPUT = {
    '今天我们来看二零二六年四月八省联考的读后续写，我们先来回顾一下原题的剧情。': (
        ('二零二六年四月八省联考的读后续写', '二零二六年四月、八省联考的读后续写'),
    ),
    '在正式动笔构思第一段之前，老师教大家一个最管用的审题法：先看一下题目已经给出的第二段开头——被杰克的举动深深打动，怀特女士决定当晚就把这个故事分享到网上。你看，这一句直接把第一段要写什么倒推得清清楚楚！既然怀特女士深受打动、还要在当晚发帖帮他，说明第一段必须稳稳走好三步：第一步，写房门打开后杰克递上热奶茶和苹果、轻声道歉，怀特女士低头望见他单薄的外套和沾满泥巴的鞋子，瞬间惊呆了；第二步，写她温柔追问后，杰克才说出丢车和步行数公里的实情，怀特女士赶忙请他进屋暖身，并顺手记下丢失电动车的特征，这就给第二段上网寻车埋下了关键伏笔；第三步，写杰克礼貌谢绝她多给的钱，转身走回寒夜，留下她捧着滚烫的奶茶久久动容，顺顺当当衔接到第二段开头。': (
        ('！既然怀特女士深受打动', '！…… 既然怀特女士深受打动'),
        ('；第二步，写她温柔追问后', '。…… 第二步，写她温柔追问后'),
        ('；第三步，写杰克礼貌谢绝', '。…… 第三步，写杰克礼貌谢绝'),
    ),
    '这句开头已经把第二段的脉络定得明明白白了：既然当晚发到了网上，第一句就要写清帖子里的两大内容——既赞扬杰克的诚信，又附上刚记下的电动车特征，希望能有人帮忙发现；接着写帖子很快在网上火了起来，热心居民纷纷转发并在附近街道帮忙留意；然后安排第二天一早，一位眼尖的保安在街角店铺后面认出了那辆二手电动车并及时报警；再借句首部分倒装，写杰克不仅找回了谋生的命脉，还收获了无数陌生人的暖心鼓励；最后写几天后他骑着爱车再次送来一杯热奶茶，点明善意总会找到回家的路，让整篇故事的所有伏笔圆满闭环。': (
        ('希望能有人帮忙发现；接着写', '希望能有人帮忙发现。…… 接着写'),
        ('在附近街道帮忙留意；然后安排', '在附近街道帮忙留意。…… 然后安排'),
        ('二手电动车并及时报警；再借', '二手电动车并及时报警。…… 再借'),
        ('陌生人的暖心鼓励；最后写', '陌生人的暖心鼓励。…… 最后写'),
    ),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。动笔之前，同学们用最简单的生活常理想一想：第一段开头说，杰克终于气喘吁吁地走到怀特女士家门前，按响了门铃。房门打开之后，站在门外的杰克，手里提着什么、嘴里第一句话会说什么呢？千万别凭空瞎编，我们回看原文第三段第五句：出发之前，杰克掏出微薄的积蓄，买了一袋新鲜苹果和一杯新做的热奶茶。你看，道具原文早就替我们准备好了！杰克手里正拎着专门买来的一袋新鲜苹果和一杯热奶茶，所以房门打开后，他第一反应肯定是立刻把热奶茶和苹果双手递出去。再顺手补上一句轻声道歉，因为原文第二段也写过，他一直为耽误送单而深感愧疚。那这句话怎么写成地道的高分英文呢？原理特别好懂：在英语中，一个简单句只能有一个谓语动词，而这里的“递出”已经占了主句谓语的位置，所以，“因为送晚了奶茶而道歉”这一同时发生的动作，就不能再直接写成动词原形了，我们需要把它变成现在分词，非谓语的形式，跟在逗号后面当伴随状语。连起来就是：房门打开后，杰克立刻递上热奶茶和新鲜苹果，轻声为送晚了而表示歉意。把原文道具和动作一步步拆开理顺，思路就清晰多了。那第一句我们可以这样写：': (
        ('准备好了！杰克手里正拎着', '准备好了！…… 杰克手里正拎着'),
        ('深感愧疚。那这句话', '深感愧疚。…… 那这句话'),
        ('当伴随状语。连起来就是', '当伴随状语。…… 连起来就是'),
        ('思路就清晰多了。那第一句', '思路就清晰多了。…… 那第一句'),
    ),
    '杰克把热奶茶和苹果递了过去，还轻声道了歉。那第二句，镜头自然要切到门内的怀特女士身上！同学们想一想，怀特女士在原文第二段里，都已经安慰杰克不用着急、慢慢找车了，根本没指望他大冷天真的把奶茶送来。现在突然看见杰克气喘吁吁站在门口，什么细节最能瞬间震撼到她呢？千万别让杰克上来就开始抱怨自己的电动车被偷走了，然后开始哭诉自己不公的遭遇，那就不像他踏实老实的性格了。我们回看原文第三段第六句，原文专门写了两个特别扎心的细节：寒风穿透他单薄的外套，脚上的旧鞋子沾满泥巴、变得沉重。同学们一定要记住一条黄金规律：原文绝对不会无缘无故地写一个穿什么样的衣服、鞋上沾了什么泥，这都是留给我们续写时拿来用的！只要写怀特女士低头望见他身上单薄的外套和满是泥巴的鞋子，惊讶得一下子愣住了，所有的心疼和震撼，根本不用多费口舌就全出来了！句式同样非常简单：“低头看”和“愣住”都是怀特女士自己发出的动作，主句已经有了谓语动词“愣住”，所以把先发生的“低头望见”变成现在分词短语放句首，后面接一个短促有力的主句“怀特女士惊讶得愣住了”。合起来就是：低头望见他单薄的外套和沾满泥巴的鞋子，怀特女士惊讶得一下子愣住了。那第二句我们可以这样写：': (
        ('性格了。我们回看原文', '性格了。…… 我们回看原文'),
        ('全出来了！句式同样', '全出来了！…… 句式同样'),
        ('愣住了”。合起来就是', '愣住了”。…… 合起来就是'),
        ('那第二句我们可以这样写：', '…… 那第二句我们可以这样写：'),
    ),
    '怀特女士望见杰克单薄的外套和满脚泥巴，惊得愣在原地，接下来按正常逻辑，她肯定会心疼地问一句：你怎么弄成这样了？同学们注意，这正是立住人物品格的好机会——杰克不是为了邀功才来的，所以必须是直到怀特女士轻声追问，他才诚实说出实情：自己的车被偷了，只能一路步行了好几公里赶过来！我们回看原文第三段第五句，明确写着他是徒步走向几公里外怀特女士的公寓。这一句老师把公式和时间轴直接画在屏幕上，用最通俗的大白话，手把手带大家拿下两个高考最值钱的拿分点！第一个拿分点，是“直到……才……”的部分倒装，大家看屏幕上面的公式：句首放上“只有当”加上时间从句，后面接上“助动词加主语加动词原形”！具体怎么操作呢？超简单！先把“只有当她轻声追问时”放句首；后面主句本来是正常语序“杰克承认了”，因为前面放了“只有当”，主句就要像变一般疑问句一样，把过去的助动词提出来放到杰克前面，再把“承认”变回动词原形！你看屏幕上箭头标得清清楚楚，照着套一步就能写对！第二个拿分点更直观，大家直接看屏幕下面这条时间轴！故事里有两个时间点：更早发生的，是刚才车被人偷走、还有他顶着寒风走了好几公里，站在时间轴最左边，属于“过去的过去”，英语里只要比过去更早，公式就是“助动词加上过去分词”，也就是过去完成时；然后发生的，是此刻站在门前，怀特女士追问、杰克道出实情，在时间轴中间，用一般过去时就行！合起来就是：直到她轻声追问，杰克才说出实情：车被人偷了，自己一路步行了好几公里。那第三句我们可以这样写：': (
        ('怀特女士的公寓。这一句老师', '怀特女士的公寓。…… 这一句老师'),
        ('就能写对！第二个拿分点', '就能写对！…… 第二个拿分点'),
        ('用一般过去时就行！合起来就是', '用一般过去时就行！…… 合起来就是'),
        ('好几公里。那第三句', '好几公里。…… 那第三句'),
    ),
    '听完杰克顶着寒风走了好几公里，怀特女士心里肯定特别不是滋味！那第四句到底该写她做什么呢？同学们记住一个超级好用的思考窍门：写到第一段后半截，一定要抬头看看第二段开头。第二段开头说，怀特女士当晚就把故事发到了网上！那发到网上除了夸夸杰克，最实在、最能帮杰克解决眼前死结的办法是什么呢？我们回看原文第一段第五句，那辆二手电动车远不只是代步工具，而是杰克赖以生存的谋生命脉！既然第二段她要发帖帮杰克把车找回来，那第一段里就必须先埋下一颗伏笔——如果第一段她连车长什么样都没问，第二段怎么发帖让大家帮忙找呢？所以这一句，怀特女士顺理成章做两件事：被他的诚实深深打动，第一反应肯定是请他进屋暖暖身子，这是最自然的人情温暖；紧接着，她顺手把那辆丢失电动车的特征记下来，这就给第二段发帖找车搭好了严丝合缝的逻辑桥梁！句式上也特别清晰：为什么句首用过去分词“被打动”而不是现在分词？因为主语是怀特女士，是她“被”杰克的诚实打动，被动关系用过去分词，省掉主语和系动词，又干净又高级！合起来就是：被他的诚实深深打动，她请他进屋暖暖身子，并记下了那辆丢失电动车的特征。那第四句我们可以这样写：': (
        ('帮忙找呢？所以这一句', '帮忙找呢？…… 所以这一句'),
        ('逻辑桥梁！句式上也特别清晰', '逻辑桥梁！…… 句式上也特别清晰'),
        ('又高级！合起来就是', '又高级！…… 合起来就是'),
        ('电动车的特征。那第四句', '电动车的特征。…… 那第四句'),
    ),
    '暖了身子、记好了电动车的特征，接下来我们就要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先看一下题目已经给出的第二段开头：被杰克的举动深深打动，怀特女士决定当晚就把这个故事分享到网上。你看，这句话已经帮我们把第一段的终点定得清清楚楚了——千万不能提前在第一段写她发帖，而是要把杰克的善良和真诚推到顶峰，然后让他告辞离开，留下怀特女士满心触动！同学们顺着生活常理想一想：善良的怀特女士知道杰克丢了车、还自己掏钱买了苹果和奶茶，临走时肯定会想多塞点钱补贴他。可我们回看原文第三段第二句，杰克冒着寒风走了几公里，心里想的只是“她这么善良，我不能让她失望”，根本不是为了图钱！所以，杰克肯定会礼貌地谢绝她多给的钱，然后转身走回寒冷的夜色里，留下怀特女士独自捧着那杯温热的奶茶。在结构上也非常容易看懂：前面用介词“在……之前”加上动词的现在分词交代准备离开，主句写“杰克礼貌谢绝多给的钱”，逗号后面再接一个现在分词作结果状语，表示自然而然造成的结果——留下她捧着滚烫的奶茶杯！这样收尾，情感正好蓄满，第二段开头“被深深打动、决定发到网上”就接得水到渠成！那第五句我们可以这样写：': (
        ('满心触动！同学们顺着生活常理', '满心触动！…… 同学们顺着生活常理'),
        ('温热的奶茶。在结构上也非常容易', '温热的奶茶。…… 在结构上也非常容易'),
        ('滚烫的奶茶杯！这样收尾', '滚烫的奶茶杯！…… 这样收尾'),
        ('水到渠成！那第五句', '水到渠成！…… 那第五句'),
    ),
    '现在我们正式进入第二段。第二段开头告诉我们：被杰克的举动深深打动，怀特女士决定当晚就把这个故事分享到网上。很多同学写到这里容易写空，干巴巴地写一句“她在网上发了一个帖子，写得很感人”，这样就会显得太空泛了！大家记住，读后续写最怕言之无物、空话连篇，咱们要立刻交代具体内容——怀特女士这篇帖子里，到底写了哪两样最核心的东西？一方面，紧扣原文第三段第六句的坚守诚信，她在帖子里真诚地称赞了杰克难能可贵的诚信品质，这就直接呼应了全文的主题；另一方面，把第一段第四句刚记下的电动车特征附在帖子里，希望能有附近的热心人发现这辆车的踪迹！你看，既弘扬了诚信正能量，又顺手把前一段埋下的记车特征伏笔用上了，完全做到了一石二鸟！语法结构同样清清爽爽：先用介词短语“在她的帖子里”点明位置，主句用两个并列动词写清“称赞诚信”和“分享特征”，因为主句已经有谓语动词了，最后把“希望附近有人发现它”变成现在分词跟在逗号后面当伴随状语，句子干净又扎实。合起来就是：在帖子里，她称赞了杰克的诚信，并附上那辆电动车的特征，希望附近有人能发现它的踪迹。那第六句我们可以这样写：': (
        ('最核心的东西？一方面', '最核心的东西？…… 一方面'),
        ('一石二鸟！语法结构同样', '一石二鸟！…… 语法结构同样'),
        ('又扎实。合起来就是', '又扎实。…… 合起来就是'),
        ('发现它的踪迹。那第六句', '发现它的踪迹。…… 那第六句'),
    ),
    '帖子带着满满的真情和电动车的详细特征发到了网上，接下来故事就要顺着真实节奏升温发酵！同学们注意，千万别下一句就突然蹦出“车立刻找到了”，那样跳转太快、太假，中间必须补上一个“大家帮忙扩散寻找”的过渡画面！我们回看原文第二段第三句，原本只是怀特女士一个人对杰克报以温柔的善意；而现在，这篇真诚的帖子发出去不久，就在网上火了起来，把这份温柔善意扩散到了整座城市！无数热心居民看到后，纷纷转发故事，还在附近街道帮忙寻找。这一句老师把伴随复合结构的公式和具体用法直接画在屏幕上，一步一步带大家彻底弄明白！大家看屏幕上面这道核心公式：先写屏幕上红框标出的那个介词，表示“随着、伴随着”，紧接着放上宾语也就是人或物，最后加上说明状态的补语！老师先拿屏幕左下角这个小例子带大家看懂：比如“他站在那里，眼泪顺着脸颊滚落”，主句写完“他站在那里”打上逗号，接上这个介词，宾语是“眼泪”，眼泪是主动往下滚落的，所以动词变成现在分词；反过来，如果是被动关系，就改成过去分词！看懂小例子之后，咱们直接看屏幕下面，一步一步套进本题第七句！第一步，先把简短主句“很快，她的帖子就在网上火了起来”写完，打上逗号；第二步，接上这个伴随介词，把核心人物“热心的居民们”放进来；第三步，判断一下人物和动作的关系——居民们是主动在“转发故事”、主动在“查看附近街道”，所以两个动作都变成现在分词接在后面！你看屏幕上三步箭头连得清清楚楚，合起来就是：很快，她的帖子就在网上火了起来，热心的居民们纷纷转发这个故事，并在附近街道帮忙寻找。那第七句我们可以这样写：': (
        ('过渡画面！我们回看原文', '过渡画面！…… 我们回看原文'),
        ('帮忙寻找。这一句老师', '帮忙寻找。…… 这一句老师'),
        ('改成过去分词！看懂小例子之后', '改成过去分词！…… 看懂小例子之后'),
        ('帮忙寻找。那第七句', '帮忙寻找。…… 那第七句'),
    ),
    '全城这么多热心居民都在转发、都在留意附近的街道，到了第二天一早，好消息顺理成章就可以落地了！同学们写“失物找回”时，一定要尊重生活常识，千万别随便写“小偷突然良心发现把车送回来了”，那样显得太假。谁在早上最容易留意到街角角落里多出一辆没人认领的旧车呢？安排一位日常巡逻、眼神敏锐的保安，就再自然合理不过了！而且我们一定要精准呼应原文第一段第三句的原词——那辆二手电动车。写这位眼尖的保安，认出了停在街角一家店铺后面的那辆二手电动车，并且立刻顺手报了警，走最规范稳妥的寻回流程！那“它正停在街角一家店铺后面”怎么塞进一句话里才不啰嗦呢？特别简单：电动车是“被停放”在那里的，是被动关系，所以我们不用另起一句，直接把过去分词短语紧贴在“二手电动车”后面作后置定语，说明它的位置，再顺手用“并且”接上“报了警”，整句话干净又地道！合起来就是：第二天一早，一位眼尖的保安认出了那辆二手电动车，它正停在街角一家店铺后面，他立刻报了警。那第八句我们可以这样写：': (
        ('太假。谁在早上', '太假。…… 谁在早上'),
        ('寻回流程！那“它正停在', '寻回流程！…… 那“它正停在'),
        ('干净又地道！合起来就是', '干净又地道！…… 合起来就是'),
        ('立刻报了警。那第八句', '立刻报了警。…… 那第八句'),
    ),
    '保安认出车并报了警，杰克顺利领回爱车——这时候，千万别只轻描淡写地说一句“杰克找回了车，他很开心”！同学们回看原文第一段第五句，原文特意把这辆车比喻成杰克的谋生命脉，失去它时整个夜晚都变成了噩梦。所以找回车这一刻，我们要先把“谋生命脉”这个关键词扣回来！而且，杰克收获的还不只是一辆车——无数素昧平生的网友也给他发来了真诚鼓励的留言。一层是找回谋生命脉，一层是收获满城善意，两层喜悦层层递进，最适合套用“不仅……而且……”的句首部分倒装！这一句老师同样把公式和具体例句直接画在屏幕上，一步一步讲透怎么操作！大家看屏幕上面这道万能公式：前半句把“不仅”放句首，后面接上“助动词加主语加动词原形”，后半句接“而且”再跟正常的“主语加动词过去式”，核心口诀就是四个字——“前倒后不倒”！老师先拿屏幕上面这个生活小例句带大家看懂：原句是“他完成了任务，而且他还帮了我”；套进公式，前半句把“不仅”放句首，像变疑问句一样把过去的助动词提到“他”前面，“完成了”变回动词原形；后半句老老实实用正常语序，“帮了我”照旧用过去式！看懂小例句之后，咱们直接看屏幕下面，一步步套进本题第九句！第一步，前半句倒装写“找回谋生命脉”：把“不仅”放句首，助动词提到杰克前面，“找回”变回动词原形；再看第二步，后半句严格记住不倒装，用正常语序写出“而且他还收到了来自陌生人的无数条鼓励留言”。你看屏幕上前后两半对照得清清楚楚，双份喜悦一下就托了出来！那第九句我们可以这样写：': (
        ('扣回来！而且', '扣回来！…… 而且'),
        ('句首部分道装！这一句老师', '句首部分道装！…… 这一句老师'),
        ('照旧用过去式！看懂小例句之后', '照旧用过去式！…… 看懂小例句之后'),
        ('托了出来！那第九句', '托了出来！…… 那第九句'),
    ),
    '画面来到全篇最后一句收官！很多同学写完结局，总忍不住套一句干巴巴的口号，比如“从那以后我懂得了做人要诚实”，其实这样反而显得生硬套路。真正高明、又特别好写的结尾方法，叫做“意象首尾呼应”！我们回看原文第一段第二句，整篇故事最温暖的起点，就是杰克作为一名外卖骑手，骑着车、手里捧着热奶茶暖烘烘地送单；后来丢了车，他徒步走了几公里也要把热奶茶送到怀特女士手上。那到了故事最后，几天以后，让杰克骑着失而复得的车，再次带着一杯滚烫的热奶茶回来送给怀特女士，这一个镜头，就把“丢车、步行、寻车、重新回到正轨”所有线索瞬间画成了一个大圆圈！这个句式也特别干净利落、简单好学：前面先交代时间“几天后”，用现在分词短语带出“骑车带着一杯热奶茶回来”的轻快画面，主句里轻轻落下一句朴实又温暖的感悟：善意总会找到回家的路。这里从句用一般现在时，表达放之四海而皆准的温暖真理。怀特女士最初的一句善意宽慰，换来杰克寒夜徒步送茶；杰克的坚守诚信，又换来全城陌生人的善意帮扶。这一句，不喊半句空口号，却把整篇故事的温度永远留在了读者心里！那第十句我们可以这样写：': (
        ('首尾呼应”！我们回看原文', '首尾呼应”！…… 我们回看原文'),
        ('大圆圈！这个句式也特别干净利落', '大圆圈！…… 这个句式也特别干净利落'),
        ('温暖真理。怀特女士最初', '温暖真理。…… 怀特女士最初'),
        ('读者心里！那第十句', '读者心里！…… 那第十句'),
    ),
}
_ASR_CACHE = {}


def _expected_voice_input(text):
    spoken = teaching_tones(text)
    for old, new in PER_CLIP_VOICE_INPUT.get(text, ()):
        spoken = spoken.replace(old, new)
    return spoken


CHAPTER_TITLES = {
    '原题剧情回顾': '原题剧情回顾（12 幕）',
    '第一段': '第一段 · 寒夜送茶，诚实举动暖人心',
    '第二段': '第二段 · 网帖传情，善意接力归故车',
    '收笔自查': '回到全篇核对',
}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    def _conv(o):
        return o.item() if hasattr(o, 'item') else str(o)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=_conv) + '\n', encoding='utf-8')


def _get_asr():
    if 'model' not in _ASR_CACHE:
        from faster_whisper import WhisperModel
        from opencc import OpenCC
        model_name = os.getenv('SNOW_ASR_MODEL', 'small')
        _ASR_CACHE['model'] = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=4)
        _ASR_CACHE['cc'] = OpenCC('t2s')
    return _ASR_CACHE['model'], _ASR_CACHE['cc']


def _digits_to_zh(text):
    table = {'0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
             '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'}

    def repl(m):
        raw = m.group()
        if raw in ('2020', '2021', '2022', '2023', '2024', '2025', '2026'):
            return ''.join(table[ch] for ch in raw)
        val = int(raw)
        if val == 100:
            return '一百'
        if 10 <= val < 20:
            return '十' + ('' if val == 10 else table[str(val % 10)])
        if 20 <= val < 100:
            return table[str(val // 10)] + '十' + ('' if val % 10 == 0 else table[str(val % 10)])
        return ''.join(table.get(ch, ch) for ch in raw)

    return re.sub(r'\d+', repl, text)


def _norm_py(py):
    py = py.lower()
    if py in ('er', 'liang'):
        return 'er'
    return py


def _syllable_close(a, b):
    a, b = _norm_py(a), _norm_py(b)
    if a == b:
        return True
    for x, y in (('in', 'ing'), ('en', 'eng')):
        if (a.endswith(x) and b == a[:-len(x)] + y) or (b.endswith(x) and a == b[:-len(x)] + y):
            return True
    if {a, b} <= {'de', 'di', 'dei'}:
        return True
    if {a, b} <= {'chong', 'zhong'}:
        return True
    if {a, b} <= {'bo', 'po'}:
        return True
    if {a, b} <= {'xing', 'xin'}:
        return True
    if {a, b} <= {'hai', 'huan'}:
        return True
    return False


def _clip_ref_rms(samples, sr):
    hop = max(1, int(0.010 * sr))
    win = max(1, int(0.020 * sr))
    n = max(0, (len(samples) - win) // hop + 1)
    if n <= 0:
        return 0.05, -26.0
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    rms = np.sqrt(np.mean(samples[idx].astype(np.float64) ** 2, axis=1) + 1e-18)
    db = 20.0 * np.log10(rms + 1e-12)
    active = db[db > -55.0]
    ref_db = float(np.percentile(active, 90)) if len(active) else -26.0
    ref_rms = float(10.0 ** (ref_db / 20.0))
    return ref_rms, ref_db


def _max_valley_ms(samples, sr, t0, t1, ref_db, rel_db=-32.0):
    i0 = max(0, int(round(t0 * sr)))
    i1 = min(len(samples), int(round(t1 * sr)))
    if i1 - i0 < int(0.020 * sr):
        return 0
    seg = samples[i0:i1].astype(np.float64)
    hop = max(1, int(0.005 * sr))
    win = max(1, int(0.015 * sr))
    n = max(0, (len(seg) - win) // hop + 1)
    if n <= 0:
        return 0
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    db = 10.0 * np.log10(np.mean(seg[idx] ** 2, axis=1) + 1e-18)
    quiet = db < (ref_db + rel_db)
    best = cur = 0
    for q in quiet:
        if q:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 0
    return int(best * 5)


def _voiced_f0s(samples, sr, t0, t1):
    i0 = max(0, int(round(max(0.0, t0) * sr)))
    i1 = min(len(samples), int(round(t1 * sr)))
    win = int(0.030 * sr)
    hop = int(0.010 * sr)
    if i1 - i0 < win:
        return np.zeros(0, dtype=np.float64)
    seg = samples[i0:i1].astype(np.float64)
    lag_min = max(1, int(sr / 320))
    lag_max = min(win - 1, int(sr / 70))
    if lag_max <= lag_min:
        return np.zeros(0, dtype=np.float64)
    f0s = []
    for pos in range(0, len(seg) - win + 1, hop):
        fr = seg[pos:pos + win]
        if np.sqrt(np.mean(fr ** 2)) < 0.015:
            continue
        fr = fr - fr.mean()
        energy = float(np.dot(fr, fr))
        if energy <= 1e-12:
            continue
        ac = np.correlate(fr, fr, mode='full')[win - 1:] / energy
        sub = ac[lag_min:lag_max]
        pk_idx = int(np.argmax(sub))
        if sub[pk_idx] > 0.55:
            f0s.append(sr / float(lag_min + pk_idx))
    return np.asarray(f0s, dtype=np.float64)


def asr_verify_zh(samples, sr, expected_text):
    """Strictly verify via Whisper + acoustic metrics: zero dropped/clipped tails, zero split words, crisp 4th-tone 道装."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs_iter, _ = model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False, word_timestamps=True,
        initial_prompt='二零二六年四月八省联考、读后续写、寒夜里的热奶茶、杰克、怀特女士、外卖骑手、二手电动车、热奶茶、新鲜苹果、单薄外套、沾满泥巴的鞋子、谋生命脉、坚守诚信、眼尖的保安、街角店铺、部分倒装、过去完成时、一般过去时、伴随复合结构、现在分词短语、过去分词短语、后置定语、结果状语、原因状语、伴随状语、时间状语从句、前倒后不倒、意象首尾呼应、失而复得、一石二鸟、重新回到正轨、简单好学、清清楚楚、明明白白、余韵悠长、严丝合缝、题目已经给出的第二段开头、地道表达。',
    )
    segs = list(segs_iter)
    heard_raw = ''.join(seg.text for seg in segs)
    heard_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(heard_raw))))
    exp_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(expected_text)))
    if not exp_zh:
        return True, {'heard': heard_zh, 'ratio': 1.0, 'head_ok': True, 'tail_ok': True}
    exp_py = [_norm_py(p) for p in lazy_pinyin(exp_zh, style=Style.NORMAL)]
    heard_py = [_norm_py(p) for p in lazy_pinyin(heard_zh, style=Style.NORMAL)]
    if not heard_py:
        return False, {'heard': heard_zh, 'ratio': 0.0, 'head_ok': False, 'tail_ok': False}

    char_spans = []
    for seg in segs:
        for w in (seg.words or []):
            w_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(w.word))))
            if not w_zh:
                continue
            dur_c = max(0.01, (w.end - w.start) / len(w_zh))
            for idx_c, ch in enumerate(w_zh):
                char_spans.append((ch, w.start + idx_c * dur_c, w.start + (idx_c + 1) * dur_c))
    heard_str = ''.join(c for c, _, _ in char_spans)

    ref_rms, ref_db = _clip_ref_rms(samples, sr)

    ratio = SequenceMatcher(None, exp_py, heard_py, autojunk=False).ratio()
    min_ratio = 0.72 if len(exp_py) <= 7 else 0.78
    head_ok = any(_syllable_close(exp_py[0], hp) for hp in heard_py[:3])

    tail_last_ok = _syllable_close(exp_py[-1], heard_py[-1])
    if len(exp_py) >= 4 and len(heard_py) >= 2:
        tail_penult_ok = _syllable_close(exp_py[-2], heard_py[-2])
        tail_ok = tail_last_ok and tail_penult_ok
    else:
        tail_ok = tail_last_ok

    tail_info = {}
    tail_acoustic_ok = True
    if char_spans:
        lc_start, lc_end = float(char_spans[-1][1]), float(char_spans[-1][2])
        last_char_dur = round(lc_end - lc_start, 3)
        active_idx = np.flatnonzero(np.abs(samples) > 0.012)
        tail_active_span = round(float(active_idx[-1]) / sr - lc_start, 3) if len(active_idx) else 0.0
        i0 = max(0, int(lc_start * sr))
        i1 = min(len(samples), int((lc_start + 0.16) * sr))
        tail_slice = samples[i0:i1] if i1 > i0 else samples[-1:]
        tail_rms = float(np.sqrt(np.mean(tail_slice.astype(np.float64) ** 2) + 1e-18))
        tail_rel_db = round(float(20.0 * np.log10((tail_rms + 1e-12) / (ref_rms + 1e-12))), 1)
        stripped_exp = expected_text.rstrip('。！？。”’')
        ultra_chu = stripped_exp.endswith('清清楚楚')
        ultra_shi = stripped_exp.endswith('过去完成时')
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('拼完整', '过去完成时', '一般过去时', '伴随状语', '部分倒装', '余韵悠长'))
        neutral_tail = bool(stripped_exp) and (stripped_exp[-1] in '么吧了的呢啊着们吗' or stripped_exp.endswith(('一下', '这里')))
        if ultra_chu:
            min_lcd, min_span, min_db = 0.17, 0.22, -14.5
        elif ultra_shi:
            min_lcd, min_span, min_db = 0.16, 0.21, -16.5
        elif strict_tail:
            min_lcd, min_span, min_db = 0.13, 0.16, -20.5
        elif neutral_tail:
            min_lcd, min_span, min_db = 0.055, 0.095, -23.0
        else:
            min_lcd, min_span, min_db = 0.10, 0.12, -23.0
        is_strict_any = strict_tail or ultra_chu or ultra_shi
        lcd_ok = (last_char_dur >= min_lcd) or ((not is_strict_any) and (tail_active_span >= 0.22) and (tail_rel_db >= -16.0))
        tail_acoustic_ok = bool(lcd_ok and (tail_active_span >= min_span) and (tail_rel_db >= min_db))
        tail_info = {
            'last_char_dur': last_char_dur,
            'tail_active_span': tail_active_span,
            'tail_rel_db': tail_rel_db,
            'strict': strict_tail or ultra_chu or ultra_shi,
        }
        if tail_acoustic_ok and (ultra_chu or ultra_shi):
            t0_tail = max(0.0, len(samples) / sr - 1.35)
            sl_tail = samples[int(t0_tail * sr):].astype(np.float32)
            sl_16k = resample_poly(sl_tail, 2, 3) if sr == 24000 else sl_tail
            t_segs, _ = model.transcribe(sl_16k, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            t_zh = ''.join(re.findall(r'[\u3400-\u9fff]', cc.convert(''.join(sg.text for sg in t_segs))))
            t_py = [p.lower() for p in lazy_pinyin(t_zh, style=Style.NORMAL)]
            tail_info['unbiased_tail_zh'] = t_zh
            tail_info['unbiased_tail_py'] = t_py
            if ultra_chu and not (len(t_py) >= 2 and t_py[-1] == 'chu' and t_py[-2] == 'chu'):
                tail_acoustic_ok = False
            if ultra_shi and not (len(t_py) >= 1 and t_py[-1] == 'shi'):
                tail_acoustic_ok = False

    cadence_ok = True
    cadence_info = {}

    def check_span(label, pattern, max_gap_lim, max_val_lim, dur_bounds=None):
        nonlocal cadence_ok
        m = re.search(pattern, heard_str)
        if not m:
            cadence_ok = False
            cadence_info[label] = 'NOT_MATCHED'
            return None
        s_i, e_i = m.start(), m.end()
        gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
        mg = max(gaps) if gaps else 0.0
        dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
        val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
        cadence_info[label] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
        if mg > max_gap_lim or val_ms > max_val_lim:
            cadence_ok = False
        if dur_bounds and not (dur_bounds[0] <= dur <= dur_bounds[1]):
            cadence_ok = False
        return s_i, e_i

    if '读后续写' in expected_text:
        res = check_span('读后续写', r'读后续写', 0.04, 60, (0.48, 1.15))
        if res is not None:
            s_i, e_i = res
            t_start, t_end = char_spans[s_i][1], char_spans[e_i - 1][2]
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.2, t_start))
            dh_f0 = _voiced_f0s(samples, sr, t_start, t_end)
            if len(base_f0) >= 5 and len(dh_f0) >= 5:
                med_r = round(float(np.median(dh_f0) / np.median(base_f0)), 3)
                p90_r = round(float(np.percentile(dh_f0, 90) / np.median(base_f0)), 3)
                cadence_info['读后续写']['f0_med_ratio'] = med_r
                cadence_info['读后续写']['f0_p90_ratio'] = p90_r
                if med_r > 1.12 or p90_r > 1.32:
                    cadence_ok = False
        if '我们来看' in expected_text:
            res_k = check_span('我们来看', r'我们来看', 0.04, 65, (0.42, 1.25))
            if res_k is not None:
                _, ke_i = res_k
                kan_dur = round(char_spans[ke_i - 1][2] - char_spans[ke_i - 1][1], 3)
                cadence_info['我们来看']['kan_dur'] = kan_dur
                if not (0.10 <= kan_dur <= 0.38):
                    cadence_ok = False
                sl_k = audio_16k[:min(len(audio_16k), int((char_spans[ke_i - 1][2] + 0.35) * 16000))]
                k_segs, _ = model.transcribe(sl_k, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
                k_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in k_segs)))))
                k_py = [_norm_py(p) for p in lazy_pinyin(k_zh, style=Style.NORMAL)]
                cadence_info['我们来看']['unbiased_zh'] = k_zh
                cadence_info['我们来看']['unbiased_py'] = k_py
                if not any(k_py[i] == 'lai' and k_py[i + 1] == 'kan' for i in range(len(k_py) - 1)):
                    cadence_ok = False

    if '在此之前' in expected_text and '。在此之前' not in expected_text:
        res = check_span('在此之前', r'在此之前', 0.04, 60, (0.42, 1.25))
        if res is not None:
            _, e_i = res
            q_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['在此之前']['qian_dur'] = q_dur
            if q_dur > 0.36:
                cadence_ok = False

    if '现在分词短语' in expected_text:
        res = check_span('现在分词短语', r'现在分[词次此字][短端段][语于与雨玉]', 0.16, 105, (0.65, 1.95))
        if res is not None:
            _, e_i = res
            y_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['现在分词短语']['yu_dur'] = y_dur
            if y_dur > 0.36:
                cadence_ok = False

    if '才能最自然顺畅地承接第二段' in expected_text:
        res_cj = check_span('承接第二段', r'[承成城][接绩基]第二段', 0.04, 75, (0.55, 1.45))
        check_span('顺畅地承接第二段', r'顺畅[地的][承成城][接绩基]第二段', 0.05, 80, (0.90, 2.30))
        if res_cj is not None and res_cj[1] < len(char_spans):
            after_gap = round(char_spans[res_cj[1]][1] - char_spans[res_cj[1] - 1][2], 3)
            cadence_info['承接第二段']['after_gap'] = after_gap
            if after_gap < 0.12:
                cadence_ok = False

    # 倒装 (voiced via 道装 for guaranteed 4th-tone dào zhuāng) zero-split cadence gate
    if '部分倒装' in expected_text:
        dz_matches = list(re.finditer(r'部分[倒道到导盗岛][装庄状撞妆桩]', heard_str))
        if len(dz_matches) < expected_text.count('部分倒装'):
            cadence_ok = False
            cadence_info['部分倒装'] = f'COUNT_MISMATCH({len(dz_matches)}/{expected_text.count("部分倒装")})'
        else:
            for idx_dz, m_dz in enumerate(dz_matches):
                s_i, e_i = m_dz.start(), m_dz.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                cadence_info[f'部分倒装#{idx_dz+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
                if mg > 0.16 or val_ms > 135 or not (0.45 <= dur <= 1.45):
                    cadence_ok = False
    elif '倒装' in expected_text:
        check_span('倒装', r'[倒道到导盗岛][装庄状撞妆桩]', 0.12, 65, (0.24, 0.85))

    if '主句谓语动词' in expected_text:
        res_zj = check_span('主句谓语动词', r'主[句剧具][谓位为未微][语于与雨][动东][词次此]', 0.06, 100, (0.55, 1.65))
        if res_zj is not None:
            s_z = res_zj[0]
            jw_gap = round(char_spans[s_z + 2][1] - char_spans[s_z + 1][2], 3)
            jw_val = _max_valley_ms(samples, sr, char_spans[s_z + 1][1] + 0.02, char_spans[s_z + 2][2] - 0.02, ref_db, -32.0)
            cadence_info['主句谓语动词']['ju_wei_gap'] = jw_gap
            cadence_info['主句谓语动词']['ju_wei_val'] = jw_val
            if jw_gap > 0.04 or jw_val > 75:
                cadence_ok = False

    if '轻声为送晚了而表示歉意' in expected_text:
        res_qs = check_span('轻声为送晚了而表示歉意', r'[轻清青倾][声生升][为卫位未味喂][送颂诵宋][晚碗完]了[而二儿尔]表[示事是视][歉欠浅][意义异易]', 0.10, 115, (1.25, 3.20))
        if res_qs is not None:
            s_q = res_qs[0]
            sw_gap = round(char_spans[s_q + 4][1] - char_spans[s_q + 3][2], 3)
            sw_val = _max_valley_ms(samples, sr, char_spans[s_q + 3][1] + 0.02, char_spans[s_q + 4][2] - 0.02, ref_db, -32.0)
            sw_val24 = _max_valley_ms(samples, sr, char_spans[s_q + 3][1] + 0.02, char_spans[s_q + 4][2] - 0.02, ref_db, -24.0)
            cadence_info['轻声为送晚了而表示歉意']['song_wan_gap'] = sw_gap
            cadence_info['轻声为送晚了而表示歉意']['song_wan_val'] = sw_val
            cadence_info['轻声为送晚了而表示歉意']['song_wan_val24'] = sw_val24
            if sw_gap > 0.02 or sw_val > 50 or sw_val24 > 50:
                cadence_ok = False

    if '简单好学' in expected_text:
        check_span('简单好学', r'简[单担丹][好郝号豪毫][学雪血]', 0.24, 155, (0.40, 1.45))

    if '八省联考' in expected_text:
        check_span('八省联考', r'八省联考', 0.14, 115, (0.48, 1.35))

    if '哭穷诉苦' in expected_text:
        check_span('哭穷诉苦', r'哭穷[诉素速][苦哭]', 0.28, 115, (0.48, 1.45))

    if '前倒后不倒' in expected_text:
        check_span('前倒后不倒', r'前[倒道到导盗岛][后或候]不[倒道到导盗岛]', 0.22, 115, (0.50, 1.85))

    if '重新回到正轨' in expected_text:
        res_cx = check_span('重新回到正轨', r'[重虫崇从][新心辛欣][回会][到道倒][正政证整][轨鬼贵归]', 0.16, 125, (0.65, 2.00))
        if res_cx is not None:
            s_c = res_cx[0]
            cx_gap = round(char_spans[s_c + 1][1] - char_spans[s_c][2], 3)
            cx_dur = round(char_spans[s_c + 1][2] - char_spans[s_c][1], 3)
            cx_val = _max_valley_ms(samples, sr, char_spans[s_c][1] + 0.02, char_spans[s_c + 1][2] - 0.02, ref_db, -30.0)
            xh_gap = round(char_spans[s_c + 2][1] - char_spans[s_c + 1][2], 3)
            cadence_info['重新回到正轨']['cx_gap'] = cx_gap
            cadence_info['重新回到正轨']['cx_dur'] = cx_dur
            cadence_info['重新回到正轨']['cx_val'] = cx_val
            cadence_info['重新回到正轨']['xh_gap'] = xh_gap
            if cx_gap > 0.04 or cx_val > 65 or not (0.18 <= cx_dur <= 0.72) or xh_gap > 0.08:
                cadence_ok = False

    if '重现' in expected_text:
        check_span('重现', r'[重虫崇从][现先线显]', 0.16, 115, (0.14, 0.90))
    if '重归' in expected_text:
        check_span('重归', r'[重虫崇从][归规龟贵轨桂]', 0.16, 115, (0.14, 0.90))

    if '余韵悠长' in expected_text:
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.05, 120, (0.55, 1.55))
        if res is not None:
            s_i, e_i = res
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.3, char_spans[s_i][1]))
            end_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_f0) >= 6 and len(end_f0) >= 5:
                er = round(float(np.median(end_f0) / np.median(base_f0)), 3)
                cadence_info['余韵悠长']['end_f0_ratio'] = er
                if er > 1.10:
                    cadence_ok = False

    if char_spans and char_spans[0][1] > 0.14:
        pre_i1 = max(int(0.02 * sr), int((char_spans[0][1] - 0.035) * sr))
        pre_rms = float(np.sqrt(np.mean(samples[:pre_i1].astype(np.float64) ** 2) + 1e-18))
        cadence_info['leading_pre_rms'] = round(pre_rms, 4)
        if pre_rms > 0.0065:
            cadence_ok = False

    len_ok = len(heard_py) >= max(1, int(len(exp_py) * 0.80))
    ok = (ratio >= min_ratio) and head_ok and tail_ok and tail_acoustic_ok and len_ok and cadence_ok
    return ok, {
        'heard': heard_zh,
        'ratio': round(ratio, 3),
        'head_ok': head_ok,
        'tail_ok': tail_ok,
        'tail_acoustic_ok': tail_acoustic_ok,
        'tail': tail_info,
        'len_ok': len_ok,
        'cadence_ok': cadence_ok,
        'cadence': cadence_info,
        'exp_tail': exp_zh[-2:],
        'heard_tail': heard_zh[-3:],
    }


def download_archived(target):
    """Download reusable recordings from previous runs (shared closing lines + prior x04 shards)."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {
        50254480663: 'poppy-new-friend-',
        50223581338: 'pumpkin-halloween-',
        51499450133: 'cold-night-milk-tea-',
        51506241455: 'cold-night-milk-tea-',
        51514298842: 'cold-night-milk-tea-',
    }
    try:
        runs = api('workflows/gaokao-cold-night-milk-tea-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'cold-night-milk-tea-'
    except Exception as exc:
        print('No prior cold-night-milk-tea runs yet:', exc, flush=True)

    def get_run(entry):
        run, prefix = entry
        try:
            artifacts = api(f'runs/{run}/artifacts?per_page=100')['artifacts']
        except Exception:
            return run, 0
        count = 0
        for item in artifacts:
            if item['expired'] or not item['name'].startswith(prefix) or item['size_in_bytes'] < 1000:
                continue
            folder = target / f'{run:012d}' / item['name']
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryFile() as tmp:
                subprocess.run(['gh', 'api', f"repos/{repo}/actions/artifacts/{item['id']}/zip"], stdout=tmp, check=True)
                with ZipFile(tmp) as z:
                    for name in z.namelist():
                        if re.fullmatch('[a-f0-9]{20,24}\\.(wav|json)', Path(name).name):
                            (folder / Path(name).name).write_bytes(z.read(name))
            count += 1
        return run, count

    with ThreadPoolExecutor(4) as pool:
        for run, count in pool.map(get_run, pinned.items()):
            print('recording archive', run, count, flush=True)


def prepare(archive, clips, allow_missing=False):
    edition()
    clips.mkdir(parents=True, exist_ok=True)
    desired = sentences()
    identities = {lang: profile(lang) for lang in ['zh', 'en']}
    candidates = {text: [] for text in desired}
    for path in sorted(archive.rglob('*.json')):
        wav = path.with_suffix('.wav')
        if not wav.is_file():
            continue
        m = read(path)
        text = m.get('text')
        lang = desired.get(text)
        if not lang or identities[lang] != m.get('profile') or m.get('lang') != lang:
            continue
        if sha(wav) != m['sha256']:
            raise ValueError('Voice file checksum mismatch: ' + str(wav))
        if path.stem not in (clip_id(text), clipkey(lang, text)):
            continue
        candidates[text].append((wav, m))

    absent_zh = []
    absent_en = []
    matched = 0
    for text, lang in desired.items():
        cands = candidates[text]
        picked = None
        for original, metadata in reversed(cands):
            if lang == 'en':
                picked = (original, metadata, None, None)
                break
            x, rate = sf.read(original, dtype='float32')
            if rate != 24000 or x.ndim != 1:
                continue
            if metadata.get('cleaning') == 'locked-mandarin-1':
                y = x
            else:
                y, _ = clean_teacher_audio(x, rate)
            if audit_teacher_audio(y, rate):
                print(f'[BREATH REJECT] {text[:24]}', flush=True)
                continue
            if text not in SHARED_SERIES_CLOSING and metadata.get('opening_ref') != 'warm-human-v4':
                continue
            if text in FORCE_RERECORD_SEEDS and metadata.get('rerecord_rev') != FORCE_RERECORD_SEEDS[text][1]:
                continue
            expected_spoken = _expected_voice_input(text)
            recorded_spoken = metadata.get('synthesis_input') or metadata.get('spoken') or text
            if recorded_spoken != expected_spoken:
                print(f'[TONE STALE] {text[:28]} | got={recorded_spoken[:28]} want={expected_spoken[:28]}', flush=True)
                continue
            if metadata.get('asr_verified') == ASR_TAG and metadata.get('cleaning') == 'locked-mandarin-1':
                picked = (original, metadata, y, metadata.get('asr_detail', {'cached': True}))
                break
            ok, detail = asr_verify_zh(y, rate, text)
            if ok:
                picked = (original, metadata, y, detail)
                break
            print(f'[ASR REJECT] expected={text} | detail={detail}', flush=True)

        if picked is None:
            if lang == 'en':
                if not allow_missing:
                    raise ValueError('Missing Aiden recording: ' + text)
                absent_en.append(text)
            else:
                if not allow_missing:
                    raise ValueError('Missing ASR-verified Chinese recording: ' + text)
                absent_zh.append(text)
            continue

        original, metadata, y, asr_detail = picked
        dest = clips / (clip_id(text) + '.wav')
        if lang == 'zh':
            sf.write(dest, y, 24000, subtype='PCM_16')
        else:
            shutil.copyfile(original, dest)
        save(dest.with_suffix('.json'), dict(
            lang=lang, text=text, profile=identities[lang],
            speaker='原讲解男声' if lang == 'zh' else 'Aiden',
            sha256=sha(dest),
            source_sha256=metadata.get('source_sha256', metadata['sha256']),
            cleaning='locked-mandarin-1' if lang == 'zh' else None,
            asr_verified=ASR_TAG if lang == 'zh' else None,
            asr_detail=asr_detail if lang == 'zh' else None,
            spoken=metadata.get('spoken') if lang == 'zh' else None,
            synthesis_input=metadata.get('synthesis_input') if lang == 'zh' else None,
            pronunciation_targets=pronunciation_targets(text) if lang == 'zh' else [],
            rerecord_rev=metadata.get('rerecord_rev'),
            opening_ref=metadata.get('opening_ref'),
        ))
        matched += 1

    save(clips / '待补录.json', absent_zh)
    save(clips / '待补录英文.json', absent_en)
    if not absent_zh and not absent_en:
        save(clips / '定稿复用.json', {'utterances': len(desired), 'asr_tag': ASR_TAG})
    print(f'Matched {matched} | Remaining zh={len(absent_zh)} en={len(absent_en)}', flush=True)


def _record_zh_verified(texts, output):
    import torch
    from qwen_tts import Qwen3TTSModel
    import 挑参考 as ref
    import time

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cfg = read(TEACHER)
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / Path(cfg['source']).name
        subprocess.run(['curl', '-fsSL', '--retry', '5', '-o', str(file), cfg['source_url']], check=True)
        ref_audio = ref.build_ref(ref.decode(file), cfg['spans'])
    for _dl_try in range(5):
        try:
            model = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', **settings)
            break
        except Exception as _exc:
            if _dl_try == 4:
                raise
            wait_s = 12 * (_dl_try + 1)
            print(f'[HF RETRY {_dl_try+1}/5] {_exc}; sleeping {wait_s}s', flush=True)
            time.sleep(wait_s)
    prompt = model.create_voice_clone_prompt(ref_audio=(ref_audio, ref.SR), ref_text=cfg['ref_text'])
    ref_f0_vals = _voiced_f0s(ref_audio, ref.SR, 0.0, len(ref_audio) / ref.SR)
    ref_f0_med = float(np.median(ref_f0_vals)) if len(ref_f0_vals) >= 8 else 135.0
    print(f'Reference male teacher F0 median: {ref_f0_med:.1f} Hz', flush=True)

    prof = profile('zh')

    for t in texts:
        k = clipkey('zh', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = _expected_voice_input(t)
        max_attempts = 16
        warm_candidates = []
        last_reason = ''

        def _trim_mem():
            gc.collect()
            try:
                ctypes.CDLL('libc.so.6').malloc_trim(0)
            except Exception:
                pass

        for attempt in range(max_attempts):
            _trim_mem()
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (871001 if t.startswith('今天我们来看') else (int(k[:6], 16) + 87001))
            torch.manual_seed(base_seed + attempt * 997)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=voice_input, language='Chinese', voice_clone_prompt=prompt,
                    max_new_tokens=min(2400, 200 + 8 * len(t)),
                )
            raw_x = np.asarray(audio[0], dtype=np.float32).copy()
            del audio
            _trim_mem()
            if sr != RATE or not np.isfinite(raw_x).all() or not raw_x.size or abs(raw_x).max() < .012:
                last_reason = 'invalid_pcm'
                continue
            raw_active = np.flatnonzero(abs(raw_x) > .015)
            x, removed = clean_teacher_audio(raw_x, sr)
            clean_active = np.flatnonzero(abs(x) > .015)
            if len(raw_active) and len(clean_active) and (raw_active[-1] - clean_active[-1]) / sr > 0.055:
                last_reason = f'tail_clipped_by_debreath={(raw_active[-1] - clean_active[-1]) / sr:.3f}s'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                last_reason = 'silent'
                continue
            x = x[max(0, active[0] - int(.045 * sr)):min(len(x), active[-1] + int(.240 * sr))].copy()
            dur_s = len(x) / sr
            if not max(.15, units * .09) < dur_s < 3.4 + units * .85:
                last_reason = f'duration={dur_s:.2f}'
                continue
            if units >= 120:
                min_warm_dur, target_warm_dur = units * 0.160, units * 0.186
            elif t.startswith('今天我们来看'):
                min_warm_dur, target_warm_dur = 5.85, 6.35
            elif units >= 30:
                min_warm_dur, target_warm_dur = units * 0.156, units * 0.184
            else:
                min_warm_dur, target_warm_dur = units * 0.152, units * 0.180
            if dur_s < min_warm_dur:
                last_reason = f'too_rushed_warm(dur={dur_s:.2f}s<{min_warm_dur:.2f}s,cps={units/dur_s:.2f})'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            breath_gain = 2.75 if units >= 140 else (2.65 if t in FORCE_RERECORD_SEEDS else 2.55)
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * breath_gain, -1.0, 1.0), sr):
                last_reason = 'breath'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            open_seg = x[:min(len(x), int(0.65 * sr))]
            max_dx = float(np.max(np.abs(np.diff(open_seg)))) if len(open_seg) > 4 else 0.0
            max_d2x = float(np.max(np.abs(np.diff(open_seg, n=2)))) if len(open_seg) > 4 else 0.0
            if max_dx > 0.78 or max_d2x > 0.98:
                last_reason = f'opening_crackle_click(max_dx={max_dx:.3f},max_d2x={max_d2x:.3f})'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            # GOLDEN-MIDDLE WARM HUMAN ENGINE (v4): rich 抑扬顿挫 + unhurried pace + anti-falsetto (ZERO robot, ZERO 夹子音!)
            win_max_med = 0.0
            win_max_p75 = 0.0
            f0_med = 142.0
            f0_iqr = 30.0
            f0_span = 65.0
            clip_f0 = _voiced_f0s(x, sr, 0.0, dur_s)
            if len(clip_f0) >= 8:
                f0_med = float(np.median(clip_f0))
                f0_p10 = float(np.percentile(clip_f0, 10))
                f0_p25 = float(np.percentile(clip_f0, 25))
                f0_p75 = float(np.percentile(clip_f0, 75))
                f0_p90 = float(np.percentile(clip_f0, 90))
                f0_span = f0_p90 - f0_p10
                f0_iqr = f0_p75 - f0_p25
                min_iqr = 24.0 if units >= 30 else 18.0
                min_span = 50.0 if units >= 30 else 38.0
                min_med = 110.0 if units >= 350 else 114.0
                if f0_med < min_med or f0_iqr < min_iqr or f0_span < min_span:
                    last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
                if units >= 220:
                    h2_f0 = _voiced_f0s(x, sr, dur_s * 0.48, dur_s)
                    if len(h2_f0) >= 12:
                        h2_med = float(np.median(h2_f0))
                        h2_iqr = float(np.percentile(h2_f0, 75) - np.percentile(h2_f0, 25))
                        h2_span = float(np.percentile(h2_f0, 90) - np.percentile(h2_f0, 10))
                        if h2_med < 107.0 or h2_iqr < 25.0 or h2_span < 48.0:
                            last_reason = f'flat_second_half(h2_med={h2_med:.1f}Hz,h2_iqr={h2_iqr:.1f}Hz,h2_span={h2_span:.1f}Hz)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                if f0_med > 148.0 or f0_p75 > 178.0 or f0_p90 > 215.0:
                    last_reason = f'high_pitch_falsetto(med={f0_med:.1f}Hz,p75={f0_p75:.1f}Hz,p90={f0_p90:.1f}Hz)'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
                win_bad = ''
                t_cur = 0.0
                while t_cur < dur_s:
                    wf0 = _voiced_f0s(x, sr, t_cur, min(dur_s, t_cur + 2.6))
                    if len(wf0) >= 8:
                        wm = float(np.median(wf0))
                        wp75 = float(np.percentile(wf0, 75))
                        if wm > win_max_med:
                            win_max_med = wm
                        if wp75 > win_max_p75:
                            win_max_p75 = wp75
                        wp75_lim = 205.0 if units >= 320 else 200.0
                        if wm > 172.0 or wp75 > wp75_lim:
                            win_bad = f'local_falsetto@{t_cur:.1f}s(med={wm:.1f}Hz,p75={wp75:.1f}Hz)'
                            break
                    t_cur += 0.8
                if not win_bad and dur_s >= 3.2:
                    tf0 = _voiced_f0s(x, sr, max(0.0, dur_s - 3.0), dur_s)
                    if len(tf0) >= 6:
                        tm = float(np.median(tf0))
                        tp75 = float(np.percentile(tf0, 75))
                        if tm > 168.0 or tp75 > 190.0:
                            win_bad = f'tail_falsetto(med={tm:.1f}Hz,p75={tp75:.1f}Hz)'
                if win_bad:
                    last_reason = win_bad
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            ok, detail = asr_verify_zh(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {detail}', flush=True)
                if units >= 180:
                    _ASR_CACHE.clear()
                    _trim_mem()
                continue
            cand_seed = base_seed + attempt * 997
            w_score = (
                abs(dur_s - target_warm_dur) * 3.0
                + abs(f0_iqr - 32.0) * 1.1
                + abs(f0_med - 132.0) * 0.55
                + max(0.0, win_max_p75 - 176.0) * 0.9
                + len(removed) * 0.6
            )
            warm_candidates.append((w_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_p75))
            want_cands = 1
            print(f'  [WARM CAND {len(warm_candidates)}/{want_cands} seed={cand_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={f0_med:.1f}Hz iqr={f0_iqr:.1f}Hz wp75={win_max_p75:.1f}Hz score={w_score:.1f}]', flush=True)
            if len(warm_candidates) < want_cands and attempt < max_attempts - 1:
                continue
            warm_candidates.sort(key=lambda item: item[0])
            _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwp = warm_candidates[0]
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                seconds=len(x) / sr, removed_breaths=best_removed,
                cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                synthesis_input=voice_input,
                rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                opening_ref='warm-human-v4',
            ))
            print(f'[ZH OK seed={best_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={bmed:.1f}Hz iqr={biqr:.1f}Hz wp75={bwp:.1f}Hz breaths={best_removed}] {k} {t} -> {detail}', flush=True)
            warm_candidates.clear()
            del raw_x, x
            if units >= 180:
                _ASR_CACHE.clear()
            _trim_mem()
            break
        else:
            if warm_candidates:
                warm_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwp = warm_candidates[0]
                sf.write(wav, x, sr, subtype='PCM_16')
                save(meta, dict(
                    text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                    lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                    seconds=len(x) / sr, removed_breaths=best_removed,
                    cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                    synthesis_input=voice_input,
                    rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                    opening_ref='warm-human-v4',
                ))
                print(f'[ZH OK fallback best warm cand seed={best_seed} dur={dur_s:.2f}s med={bmed:.1f}Hz iqr={biqr:.1f}Hz wp75={bwp:.1f}Hz] {k} {t}', flush=True)
                warm_candidates.clear()
                del x
                _trim_mem()
            else:
                raise ValueError(f'zh recording failed after {max_attempts} ASR-checked attempts ({last_reason}): {t}')

    del model, prompt
    _ASR_CACHE.clear()
    gc.collect()
    try:
        ctypes.CDLL('libc.so.6').malloc_trim(0)
    except Exception:
        pass


def _record_en_aiden(texts, output):
    import torch
    from qwen_tts import Qwen3TTSModel
    from aiden_model import restore
    from aiden_profile import SPEAKER, IDENTITY, DIRECTION

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cache = Path(os.environ.get('RUNNER_TEMP', '/tmp'))
    model = Qwen3TTSModel.from_pretrained(str(restore(cache / 'ielts-aiden-model')), **settings)

    for t in texts:
        k = clipkey('en', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(t.split())
        for attempt in range(4):
            torch.manual_seed(int(k[:6], 16) + attempt * 41)
            with torch.inference_mode():
                audio, sr = model.generate_custom_voice(
                    text=t, language='English', speaker=SPEAKER, instruct=DIRECTION,
                    max_new_tokens=min(1500, 100 + 16 * units),
                )
            x = np.asarray(audio[0], dtype=np.float32)
            if sr != RATE or not np.isfinite(x).all() or not x.size or abs(x).max() < .012:
                continue
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                continue
            x = x[max(0, active[0] - int(.040 * sr)):min(len(x), active[-1] + int(.120 * sr))].copy()
            if not max(.15, units * .12) < len(x) / sr < 2.8 + units * 1.10:
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=t, pronunciation_targets=[], lang='en', speaker=SPEAKER,
                profile=IDENTITY, sha256=sha(wav), seconds=len(x) / sr,
            ))
            print(f'[EN OK attempt={attempt+1}] {k} {t}', flush=True)
            break
        else:
            raise ValueError(f'en recording failed after 4 attempts: {t}')


def record(missing_file, output, missing_en_file=None):
    missing_zh = read(missing_file)
    missing_en = read(missing_en_file) if (missing_en_file and missing_en_file.is_file()) else []
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    part = int(os.environ.get('CLIP_SHARD', '0'))
    output.mkdir(parents=True, exist_ok=True)
    missing_zh = sorted(missing_zh, key=len, reverse=True)
    shard_zh = missing_zh[part::count]
    shard_en = missing_en[part::count]
    if shard_zh:
        _record_zh_verified(shard_zh, output)
    if shard_en:
        _record_en_aiden(shard_en, output)
    save(output / 'recording-shard.json', {'part': part, 'zh_count': len(shard_zh), 'en_count': len(shard_en)})


def export_docx(timeline_path, docx_path):
    from docx import Document

    cues = read(timeline_path)
    doc = Document()
    doc.add_heading('寒夜里的热奶茶 · 同步逐字稿（2026年4月 T8联考）', level=0)

    def fmt_ts(frame):
        sec = int(frame // 24)
        return f'{sec // 60:02d}:{sec % 60:02d}'

    last_chapter = None
    last_num = None
    for c in cues:
        ch = c['chapter']
        n = c['num']
        if ch != last_chapter:
            doc.add_heading(f"{fmt_ts(c['first'])}　{CHAPTER_TITLES.get(ch, ch)}", level=1)
            last_chapter = ch
            last_num = None
        if c['kind'] == 'recap':
            doc.add_heading(f"{fmt_ts(c['first'])}　第 {c['recapId']} 幕：{c['heading']}", level=2)
        elif n and n != last_num:
            label = f'第{n if n <= 5 else n - 5}句　{c["heading"]}'
            doc.add_heading(f"{fmt_ts(c['first'])}　{label}", level=2)
            last_num = n
        for tr in c.get('turns', []):
            text = tr['text']
            if tr['lang'] == 'en':
                doc.add_paragraph(f'Aiden：{text}')
            else:
                doc.add_paragraph(text)
    doc.save(str(docx_path))


def audit_audio(work):
    """Fail-fast check on master.m4a BEFORE 4K encoding to catch any post-AAC breath."""
    cues = read(work / 'timeline.json')
    m4a = work / 'master.m4a'
    decoded = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(m4a), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-']
    )
    y = np.frombuffer(decoded, dtype='<i2').astype(np.float32) / 32768
    bad = []
    for c in cues:
        for tr in c['turns']:
            if tr['lang'] != 'zh':
                continue
            begin, end = [round((c['first'] / 24 + tr[key]) * 24000) for key in ('at', 'end')]
            flags = audit_teacher_audio(y[begin:end], 24000)
            if flags:
                bad.append(f"at {begin / 24000:.2f}s: {flags} | {tr['text']}")
    if bad:
        raise ValueError('Pre-render master.m4a breath(s) detected:\n' + '\n'.join(bad))
    print('PRE_RENDER_AUDIO_AUDIT_OK (0 breaths across master.m4a)', flush=True)


def verify(work, clips=None):
    clips = clips or work.parent / 'clips'
    edition()
    mp4 = work / '01-cold-night-milk-tea-full.mp4'
    recap_mp4 = work / '02-original-story-recap.mp4'
    cues = read(work / 'timeline.json')
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', str(mp4)]))
    video = next(x for x in info['streams'] if x['codec_type'] == 'video')
    audio = next(x for x in info['streams'] if x['codec_type'] == 'audio')
    frames = int(video['nb_frames'])
    assert frames == sum(c['frames'] for c in cues) and cues[-1]['silentHoldFrames'] == 48
    assert (video['width'], video['height'], video['avg_frame_rate']) == (3840, 2160, '24/1')
    assert int(audio['sample_rate']) == 48000 and abs(float(audio['duration']) - frames / 24) < .045

    ebur = subprocess.run(
        ['ffmpeg', '-hide_banner', '-nostats', '-xerror', '-i', str(mp4),
         '-vf', 'blackdetect=d=0.4:pix_th=0.07', '-af', 'ebur128=peak=true', '-threads', '2', '-f', 'null', '-'],
        capture_output=True, text=True, check=True,
    ).stderr
    if 'black_start:' in ebur:
        raise ValueError('Black frames detected in final MP4')
    summary = ebur.rsplit('Summary:', 1)[1]
    lufs = float(re.search(r'I:\s*([-\d.]+)\s*LUFS', summary)[1])
    peak = float(re.search(r'Peak:\s*([-\d.]+)\s*dB', summary)[1])
    assert -16.7 <= lufs <= -15.3 and peak <= -1.0, (lufs, peak)

    hashes = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-ss', str((frames - 60) / 24), '-i', str(mp4), '-an', '-f', 'framemd5', '-'],
        text=True,
    )
    tail = [v.rsplit(',', 1)[-1].strip() for v in hashes.splitlines() if not v.startswith('#')]
    if len(tail) < 49 or len(set(tail[-49:])) != 1:
        raise ValueError(f'Last 48 frames differ from last content frame: {len(set(tail[-49:]))}')

    decoded = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(mp4), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-']
    )
    y = np.frombuffer(decoded, dtype='<i2').astype(np.float32) / 32768
    ending = round(frames / 24 * 24000)
    silent = y[ending - 48000:ending]
    assert silent.size == 48000 and not silent.any()

    checks = 0
    for c in cues:
        for tr in c['turns']:
            if tr['lang'] != 'zh':
                continue
            begin, end = [round((c['first'] / 24 + tr[key]) * 24000) for key in ('at', 'end')]
            flags = audit_teacher_audio(y[begin:end], 24000)
            if flags:
                raise ValueError(f"Breath in final AAC at {begin / 24000:.2f}: {flags} {tr['text']}")
            m = read(clips / (clip_id(tr['text']) + '.json'))
            if m.get('asr_verified') != ASR_TAG:
                raise ValueError(f"Clip missing ASR completeness verification: {tr['text']}")
            expected_spoken = _expected_voice_input(tr['text'])
            actual_spoken = m.get('synthesis_input') or m.get('spoken') or tr['text']
            if expected_spoken != tr['text'] and actual_spoken != expected_spoken:
                raise ValueError(f"Clip missing tone correction: {tr['text']} | got={actual_spoken} want={expected_spoken}")
            checks += 1

    assert checks and [c['num'] for c in cues if c['kind'] == 'example'] == list(range(1, 11))
    docx_path = work / '03-cold-night-milk-tea-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x04',
        title='寒夜里的热奶茶',
        paper='2026年4月 T8联考',
        full_bytes=mp4.stat().st_size,
        full_sha256=sha(mp4),
        recap_bytes=recap_mp4.stat().st_size,
        recap_sha256=sha(recap_mp4),
        word_sha256=sha(docx_path),
        frames=frames,
        recap_frames=recap_frames,
        held_frames=48,
        hold_seconds=2,
        silent_tail_peak=0,
        full_lufs=lufs,
        full_peak_dbtp=peak,
        zh_turns_checked=checks,
        asr_verified_zh_turns=checks,
        asr_tag=ASR_TAG,
        word_counts=cues[-1].get('wordCounts'),
        resolution='3840x2160',
        series_edition='cold-night-milk-tea-v4-4k-gold',
    )
    save(work / 'video-checked.json', report)
    print('VIDEO_CHECKED_SUMMARY=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'prepare', 'record', 'audit-audio', 'verify'])
    parser.add_argument('files', type=Path, nargs='+')
    parser.add_argument('--allow-missing', action='store_true')
    parser.add_argument('--missing-en', type=Path, default=None)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.files[0], args.files[1], allow_missing=args.allow_missing)
    elif args.action == 'record':
        record(args.files[0], args.files[1], missing_en_file=args.missing_en)
    else:
        {'download': download_archived, 'audit-audio': audit_audio, 'verify': verify}[args.action](*args.files)
