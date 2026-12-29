"""Synthesize, ASR-verify (100% Golden-Middle Warm Human Engine v4 + zero-breath/anti-falsetto/anti-robot), mix, verify, and export Episode 20 (x07 · 2025年12月 T8联考 · 老书店的新生)."""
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
# 100% of Episode 20 ZH clips clone the user's REAL warm lecture voice (`用户本人_2.json` / `prompt`),
# NEVER deadpan `STEADY_OPENING_REF`, with natural unhurried pacing (5.15–5.45 cps), rich 抑扬顿挫,
# moderate anti-falsetto, 100% 4th-tone 道装 on 倒装, and strict ZERO breath!
STEADY_BARITONE_CLIPS = set()
FORCE_RERECORD_SEEDS = {
    '下午两点整，莎拉分秒不差地准时赶到。她毫不耽搁，立刻直奔主题，和霍普金斯先生一起认真审阅起了收购合同。': (992011, 2),
    '然后我们再看我们写的这句话：被他的真诚深深打动，莎拉放下手中的笔，提议在保留书架的同时增设一处温馨的咖啡吧。': (992041, 3),
    '写完之后，我们一起回头看一眼整篇文章。第一段大卫深吸一口气走上前，摆出十岁生日书签、购书小票和暑期合影，再举起破旧的《汤姆·索亚历险记》轻声诉说社区童年记忆；莎拉轻触褪色封面恍然动容，放下签字笔提议保留书架并增设温馨咖啡吧，希望点亮霍普金斯先生疲惫的双眼，老人温暖点头、大卫如释重负展颜微笑。第二段改造期间大卫和邻里整理旧书、工人细心打造吧台，几周后新店在暖光下焕新开业，书香与咖啡香柔和交融；孩童静读、邻里畅谈，脸上担忧尽数消散，门上砖红老招牌不仅稳稳保留，书店更迎来新生；最后大卫静看书页翻动会心微笑，点明真正珍视之物永不被抛在身后，每一处伏笔都严丝合缝。': (992099, 3),
    '画面终于来到全篇最后一句收官！写结尾最怕生硬地喊口号，真正温暖又拿高分的收尾法叫做“精准首尾呼应”。我们同时回看原文两处关键伏笔：第一处是原文第一段第四句，书店原本就是一个只要翻开书页、时间就会变慢的永恒港湾；第二处是原文第四段，老店主霍普金斯先生曾经无奈叹息说“世界早就向前走了”，言下之意是老书店被时代抛在了身后。现在，老书店非但没有消失，反而以最美的姿态留了下来！所以最后这一个定格镜头，我们写大卫站在霍普金斯先生身旁，静静看着店里书页轻轻翻动，会心地笑了；再借现在分词带出心里朴实却深沉的感悟：人们真正珍视的东西，永远不会被时代抛在身后。咱们把全篇收官的“前后双分词＋真理升华”公式直接摆在屏幕上，一起来看看怎么稳稳收尾！先看屏幕最上面的收官公式：句首用现在分词再现开篇画面，中间主句定格微笑，逗号后面再接现在分词带出一般现在时的永恒感悟。先看屏幕左上角这个简洁动人的生活小例句：站在窗边，她会心一笑，明白真正的友谊永不褪色。你看，因为是永恒不变的道理，从句顺手用了一般现在时。记住右边这两条高分收官秘诀：第一，句首再现开篇画面完成呼应；第二，表达永恒道理时，从句改用一般现在时。看懂这个收尾套路之后，咱们直接看屏幕下面，一步步套进本题第十句！第一步，句首分词再现“站在霍普金斯先生身旁看着书页轻轻翻动，大卫会心一笑”；再看第二步，句尾用现在分词引出永恒道理：人们真正珍视的东西，永远不会被时代抛在身后！你看，这一句话既呼应了第一段“翻动书页”的静谧时光，又用“永远不会被抛在身后”温柔回答了老人当年那声“世界已经向前走了”的叹息，不喊半句套话，却把整篇故事画成了一个格外圆满、余韵悠长的句号！那第十句我们可以这样写：': (992105, 4),
}

# Natural breathing-pause markers on long narration clips + opening phrasing fix
PER_CLIP_VOICE_INPUT = {
    '今天我们来看二零二五年十二月八省联考的读后续写，我们先来回顾一下原题的剧情。': (
        ('二零二五年十二月八省联考的读后续写', '二零二五年十二月、八省联考的读后续写'),
    ),
    '在正式动笔构思第一段之前，咱们先用一条最管用的审题法：先看一下题目已经给出的第二段开头——双方最终决定把书店和咖啡馆融为一个项目，改造工程随即开工。你看，这一句直接把第一段要写什么倒推得清清楚楚！既然第二段双方决定把书店和咖啡馆合二为一，说明第一段必须稳稳走好三步：第一步，写大卫深吸一口气走上前，摆出背包里的书签、小票、合影，再举起破旧的《汤姆·索亚历险记》，轻声诉说书店承载着整个社区的童年；第二步，写莎拉指尖触碰褪色封面时才恍然醒悟，被他的真诚打动，放下签字笔并主动提议保留书架、增设温馨咖啡吧，给第二段搭好决定性的桥梁；第三步，写希望点亮霍普金斯先生疲惫的双眼，老人温暖点头同意，让大卫如释重负露出笑容，顺顺当当衔接到第二段开头。': (
        ('！既然第二段双方决定', '！…… 既然第二段双方决定'),
        ('；第二步，写莎拉指尖触碰', '。…… 第二步，写莎拉指尖触碰'),
        ('；第三步，写希望点亮', '。…… 第三步，写希望点亮'),
    ),
    '这句开头已经把第二段的脉络定得明明白白了：既然改造工程刚刚开工，第一句先写大卫和街坊邻居志愿整理落灰的旧书，工人们细心打造咖啡吧台，写出齐心忙碌的温暖合力；接着写几周后书店在温暖灯光下焕新开业，借伴随复合结构写出旧纸书香与鲜磨咖啡香柔和交融；然后写孩子们在温馨角落开心阅读、邻里捧着热杯畅谈，用极简独立主格宣告大家脸上的担忧彻底消散；再借句首部分倒装，这里写出门上方那块砖红招牌不仅留了下来，老书店也焕发出崭新的生机；最后写大卫在霍普金斯先生身旁看着书页轻翻微笑感悟，真正珍视的东西永远不会被抛在身后，让整篇故事的所有伏笔圆满闭环。': (
        ('温暖合力；接着写', '温暖合力。…… 接着写'),
        ('柔和交融；然后写', '柔和交融。…… 然后写'),
        ('彻底消散；再借', '彻底消散。…… 再借'),
        ('崭新的生机；最后写', '崭新的生机。…… 最后写'),
    ),
    '那接下来，我们先来构思第一段第一句话。动笔之前，我们不妨先来顺着最朴素的生活常理想一想：大卫的性格一向比较偏安静，此刻站在一旁，却心跳如鼓，第一段开头又说他决心让自己的声音被听见。那他迈出第一步时，拿出什么才既不莽撞、又能立刻吸引正在看合同的莎拉注意呢？千万别凭空乱编！我们回看原文第五段第一句，出题人早就替他准备好了最有说服力的道具——书包里装着三件珍藏多年的老物件：在十岁过生日的时候获得的书签，自己买的第一本书的小票，还有和霍普金斯先生在暑假一起读书的合影。原文花大篇幅写这三样东西，就是留给我们第一句立刻拿来用的！他性格内向，直接喊口号太突兀，必须先深吸一口气给自己打气，再走上前轻轻把三件宝贝摆上桌。英语怎么把这一连串动作写得既地道又不啰嗦呢？这一句咱们把句首现在分词的公式和使用步骤直接摆在屏幕上，大家一看就能明白！先看屏幕最上面的核心公式：句首放上先做动作的现在分词，打上逗号，后面接上主语和核心谓语动词。咱们先拿屏幕左上角这个超级好懂的生活小例句带大家看一遍：脱下外套，汤姆走进去坐了下来。你看，脱外套、走进去、坐下来都是汤姆主动做的，我们把“走进去并坐下”留作主句的并列谓语，把最先做的“脱下外套”直接变成现在分词放在句首。注意看右边这两条实用规则：一个简单句只保留核心谓语，前面铺垫动作只要和主语是主动关系，就改成现在分词放句首，顺手还能把大卫安静内向的性格托得特别真实。看懂这个规律之后，咱们直接看屏幕下面，一步步套进本题第一句！第一步，把最先发生的“深吸一口气”变成句首现在分词短语，贴合大卫安静的性格；再看第二步，写清主句里的两个并列谓语动作：大卫走上前去，轻轻摆出十岁生日书签、第一张购书小票和暑期合影。合起来就是：深吸一口气，大卫走上前去，轻轻摆出十岁生日书签、第一张购书小票和暑期合影。只需顺着原文道具加一条极简规则，是不是立刻就能写出来？那第一句我们可以这样写：': (
        ('读书的合影。原文花大篇幅', '读书的合影。…… 原文花大篇幅'),
        ('摆在屏幕上，大家一看', '摆在屏幕上，…… 大家一看'),
        ('实用规则：一个简单句', '实用规则：…… 一个简单句'),
        ('本题第一句！第一步', '本题第一句！…… 第一步'),
        ('合起来就是：深吸一口气', '…… 合起来就是：深吸一口气'),
    ),
    '书签、小票和合影都轻轻摆在桌上了。接下来第二句，我们不妨回看原文：第五段里，大卫手里，还藏着最关键的一样东西并没亮出来。对，就是他刚刚从儿童区抽出来的那本破旧的《汤姆·索亚历险记》！这一句，就要顺理成章写他把这本旧书举起来，亲口说出他想让莎拉听见的话。那他该说什么，才能真正打动一位眼里只有生意的开发公司代表呢？千万别讲空洞的大道理，我们回看原文第一段和第二段：第一段把书店称作爱书人的避风港，原文第二段第二句更写着，旧纸张的气味就是他童年的味道，整个社区的邻里都为关店满脸担忧。所以大卫最打动人心的台词其实特别朴实——他轻声告诉莎拉，这座避风港承载着整个社区的童年记忆！那这句话具体怎么用英语一步步写出来呢？这一句咱们把“主句配伴随分词再加过去完成时”的完整公式直接展现在屏幕上，一步步拆给大家看！先看屏幕最上面的核心公式：前面写清主句的核心动作，打上逗号，后面接上现在分词表示同时伴随的说话动作，再在宾语从句里用过去完成时写出更早发生的岁月积淀。我们先看屏幕左上角这个特别贴近生活的小例句：她举起卡片，轻声解释这是妈妈早就做好的。你看，举起卡片是主句谓语，轻声解释是同时发生的伴随动作，直接用现在分词；而妈妈做卡片发生在说话之前，所以用过去完成时。顺手记住右边这两条关键技巧：第一，主句已有谓语动词，逗号后直接用现在分词带出轻声诉说；第二，书店承载整个社区的童年发生在今天开口之前，从句用过去完成时，一下子就能把几十年的厚重感托出来。看懂之后，咱们直接看屏幕下面，一步步套进本题第二句！第一步，前面主句干脆利落写：接着他举起那本破旧的《汤姆·索亚历险记》；再看第二步，在逗号后面接上现在分词伴随动作和过去完成时宾语从句：轻声告诉莎拉，这座避风港早已承载着整个社区的童年记忆。合起来就是：接着他举起那本破旧的《汤姆·索亚历险记》，轻声告诉莎拉，这座避风港承载着整个社区的童年记忆。那第二句我们可以这样写：': (
        ('听见的话。那他该说什么', '听见的话。…… 那他该说什么'),
        ('展现在屏幕上，一步步拆', '展现在屏幕上，…… 一步步拆'),
        ('小例句：她举起卡片', '小例句：…… 她举起卡片'),
        ('本题第二句！第一步', '本题第二句！…… 第一步'),
        ('合起来就是：接着他举起', '…… 合起来就是：接着他举起'),
    ),
    '大卫摆出三件旧物、举起旧书诉说社区童年，接下来第三句，镜头切到莎拉身上！原文第三段说在她眼里这本是一笔普通生意，所以千万别写她立刻感动流泪，那样转折太生硬！必须要给她一个极其真实、细腻的触动瞬间——伸手轻触那张褪色书皮，指尖碰到封面那一刻，她才真正醒悟：我们回看原文第一段第一句，这座喧嚣都市中的宁静孤岛，多年来竟然如此深刻地滋养了一代代年轻的生命！这一句，咱们把公式和变化过程直接摆在屏幕上，再用最通俗的大白话，一步步带大家彻底吃透这两个最值钱的拿分点！第一个拿分点，是“直到……才……”的部分倒装。大家先看屏幕最上面的万能公式：句首放上“只有当”加上时间从句，后面主句不再用正常语序，而是接上“助动词加主语加动词原形”！我们先拿左边这个超级简单的生活小例句来练一遍手：原来正常语序是“他离开了”，现在把“只有当雨停了”放到句首，后面主句就要像变一般疑问句一样，把过去的助动词提出来放到主语前面，同时“离开”变回动词原形——直到雨停了，他才离开。你看，一提助动词、二变原形，一下子就懂了！看懂小例句之后，咱们立刻看右边，一步步套进本题第三句：先把“只有当她轻触褪色封面时”放句首；后面主句本来是正常语序“莎拉明白了”，照着刚才的规律，把过去的助动词提出来放到莎拉前面，再把“明白”变回动词原形，是不是一步就能写对？第二个拿分点更直观，大家直接看屏幕下面这条时间轴！先看左边亮起来的第一个节点：更早发生的，是过去几十年里这座宁静孤岛一直滋养着年轻生命，这属于在过去的某个时间点之前发生的事情，所以这里我们要用过去完成时，也就是“助动词加上过去分词”；再看中间亮起来的第二个节点：然后发生的，是此刻指尖轻触封面、莎拉恍然明白，用一般过去时就行！合起来就是：直到指尖轻触那张褪色的封面，莎拉才真正明白，这座宁静孤岛曾多么深刻地滋养着年轻的生命。那第三句我们可以这样写：': (
        ('年轻的生命！这一句，咱们', '年轻的生命！…… 这一句，咱们'),
        ('生活小例句来练一遍手：', '生活小例句来练一遍手：…… '),
        ('本题第三句：先把', '本题第三句：…… 先把'),
        ('一步就能写对？第二个拿分点', '一步就能写对？…… 第二个拿分点'),
        ('合起来就是：直到指尖', '…… 合起来就是：直到指尖'),
    ),
    '莎拉摸着褪色的书皮，终于明白老书店承载着无法用金钱衡量的情感价值。那第四句该写什么呢？记住这条反复强调的黄金解题法：写到第一段后半段，一定要提前抬头看一眼题目给出的第二段开头！第二段开头说：双方最终决定把书店和咖啡馆融为一个项目，改造工程随即开工。你看，如果第一段里谁都没提过“把书店和咖啡馆合二为一”，那第二段突然冒出这个决定就会特别突兀！而现在，莎拉正好被大卫的真诚深深打动，她既懂商业经营、又刚刚感受到了书店的温度，由她亲手放下正在签字的笔，把原文第三段第三句原本对立的两样东西——满架的书和时尚的咖啡馆——巧妙结合起来，提议保留老书架的同时，增设一处温馨的咖啡吧，这既保住了社区的文化记忆，又照顾到了开发公司的商业盈利，简直是神来之笔！那这句话怎么套用高分公式写出来呢？咱们直接把公式和例子展示在屏幕上，一步步看怎么套！大家先看屏幕最上面的核心公式：句首放上表示“被怎么怎么样”的过去分词短语，打上逗号，后面直接接上主语和两个连贯动作。先看屏幕左上角这个一目了然的生活小例句：被她的善意打动，他微笑着主动提出帮忙。你看，他不是主动去打动别人，而是“被”善意打动，所以省去主语和系动词，直接把过去分词短语放在句首。注意看右边这两条要点：第一，只要主语是“被打动”的被动关系，就直接用过去分词短语放句首作原因状语，又简练又高级；第二，后面主句用两个并列过去式动作顺畅衔接。看明白之后，咱们直接看屏幕下面，一步步套进本题第四句！第一步，把莎拉“被大卫的真诚深深打动”用过去分词短语放在句首；再看第二步，后面主句把“放下笔、再提议”这两个连贯动作一串，一气呵成，读起来特别顺！合起来就是：被他的真诚深深打动，莎拉放下手中的笔，提议在保留书架的同时增设一处温馨的咖啡吧。那第四句我们可以这样写：': (
        ('特别突兀！而现在', '特别突兀！…… 而现在'),
        ('展示在屏幕上，一步步看', '展示在屏幕上，…… 一步步看'),
        ('生活小例句：被她的善意', '生活小例句：…… 被她的善意'),
        ('本题第四句！第一步', '本题第四句！…… 第一步'),
        ('合起来就是：被他的真诚', '…… 合起来就是：被他的真诚'),
    ),
    '莎拉放下了笔，提出了保留书架并增设温馨咖啡吧的绝妙方案，接下来我们就要思考，第一段最后一句该怎么收尾，才能最自然顺畅地承接第二段。我们先看一下题目已经给出的第二段开头：双方最终决定把书店和咖啡馆融为一个项目，改造工程随即开工。你看，这句话把第一段的终点定得清清楚楚了——千万不能提前在第一段写工人开工，而是必须照应好第三位重要人物——霍普金斯先生！我们回看原文第四段第一句，老人如今年迈又疲惫，本来已经满心挫败、准备认命关店了。现在突然听到老书架可以全部保住，他是什么反应呢？这里不妨用一个既高级又好模仿的无灵主语句子：咱们把无灵主语搭配结果状语的公式直接展现在屏幕上，大家一起看看怎么把这份喜悦写出电影画面感！先看屏幕最上面的核心公式：别干巴巴写“某人很开心”，而是用“希望、喜悦”这类抽象情绪名词作主语，配上“点亮、充满”这样有画面感的动词，逗号后面再用现在分词自然带出结果。先看屏幕左上角这个一听就懂的生活小例句：喜悦充满了她的心头，让每个人都露出了温暖的笑容。你看，把抽象的“喜悦”请出来当主语，句尾再顺手接上结果状语，画面一下子就活了！顺手记住右边这两条高分秘诀：第一，用抽象情绪词当主语配生动动词，瞬间告别平淡；第二，逗号后用现在分词自然承接旁边人物的反应。掌握这个公式之后，咱们直接看屏幕下面，一步步套进本题第五句！第一步，让“希望”直接作主语，写希望点亮了霍普金斯先生疲惫的双眼，精准回扣前文的疲惫，紧接着用时间从句写当他温暖地点头时，代表老人同意了这个方案；再看第二步，逗号后面接上一个现在分词作结果状语，自然带出一直揪着心的大卫如释重负地露出灿烂笑容！这样收尾，三方意见一致、情绪推向高潮，第二段开头“决定融合并开工”接得水到渠成！那第五句我们可以这样写：': (
        ('霍普金斯先生！我们回看原文', '霍普金斯先生！…… 我们回看原文'),
        ('展现在屏幕上，大家一起', '展现在屏幕上，…… 大家一起'),
        ('生活小例句：喜悦充满了', '生活小例句：…… 喜悦充满了'),
        ('本题第五句！第一步', '本题第五句！…… 第一步'),
        ('这样收尾，三方意见一致', '…… 这样收尾，三方意见一致'),
    ),
    '现在我们正式进入第二段。第二段开头告诉我们：双方最终决定把书店和咖啡馆融为一个项目，改造工程随即开工。很多人写到这里容易一笔带过，直接跳到“几天后新店开张了”，这样中间就会显得很空！其实只要用一句话，就能把冷冰冰的施工写得满是人情味！咱们想一想，原文第二段写过，关店消息传开时整个社区的邻里都满脸担忧；原文第四段第二句还写过，老店里摆着落满灰尘的旧书。现在书店保住了、正在改造，大卫和热心的街坊邻居们肯定闲不住，纷纷主动跑来帮忙整理落灰的旧书；而另一边，工人们正细心地打造着崭新的咖啡吧台！你看，一边是守护旧记忆的居民，一边是打造新空间的工人，用一个小巧又高级的对比连词“而”把两组人同时忙碌的画面并排放在一起，老书店与新咖啡馆的融合感瞬间就跃然纸上了！咱们把这一句特别干净好用的双线并列公式直接展现在屏幕上，大家一眼就能学会怎么套用！先看屏幕最上面的核心公式：开头用介词短语点明整个时间段，前半句写第一组人的动作，中间用对比连词“而”一连，后半句写第二组人的动作。先看屏幕左上角这个超好理解的生活小例句：整个上午，学生们擦拭课桌，而老师们整理图书。你看，一个介词短语加一个对比连词，热火朝天的合作画面立刻就出来了。注意看右边这两条小技巧：开头用表示“在整个期间”的介词短语，比干巴巴写“然后”更有时间跨度；中间用对比连词工整并排两组分工，既稳妥又出彩。看明白之后，咱们直接看屏幕下面，一步步套进本题第六句！第一步，开头点明“在整个改造期间”，前半句写大卫和街坊邻居主动帮忙整理落灰的旧书；再看第二步，中间用对比连词顺畅连接，后半句写工人们细心打造咖啡吧台，句式工整、一眼就能看懂！合起来就是：整个改造期间，大卫和街坊邻居主动帮忙整理落灰的旧书，工人们则细心地打造起咖啡吧台。那第六句我们可以这样写：': (
        ('人情味！咱们想一想', '人情味！…… 咱们想一想'),
        ('展现在屏幕上，大家一眼', '展现在屏幕上，…… 大家一眼'),
        ('生活小例句：整个上午', '生活小例句：…… 整个上午'),
        ('本题第六句！第一步', '本题第六句！…… 第一步'),
        ('合起来就是：整个改造期间', '…… 合起来就是：整个改造期间'),
    ),
    '大家齐心协力忙碌了一阵，几周之后，改造终于顺利完工，新店要正式开门迎客了！这里要注意，写“焕新开业”千万别只干巴巴写一句“新书店非常漂亮”，而要把原文埋下的视觉和嗅觉细节全部请回来！我们回看原文第二段第二句和第三句：前面大卫说，旧纸张的气味就是他童年的味道，他根本无法想象这条街失去书店那片温暖明亮的灯光会是什么样子。所以这一句，我们先照应原文第二段第三句里大卫最舍不得的那片温暖灯光，写几周后书店在温暖的灯光下焕新开业！紧接着，既然书店和咖啡馆融合在了一起，空气里最迷人的味道是什么？那必然是旧书页的纸墨香与现磨咖啡的醇香，柔和地交融在一起！这里不妨再回顾一遍零基础也能直接套用的高考万能公式，也就是所谓的伴随复合结构：咱们把伴随复合结构的完整公式和套用步骤直接画在屏幕上，一目了然！先看屏幕最上面的万能公式：前面先写完整主句，打上逗号，后面直接套上“随着加事物加现在分词或者过去分词”的固定骨架。先看屏幕左上角这个特别好懂的生活小例句：我们开心地走回家，温暖的阳光洒在脸上。你看，阳光是主动在洒下来，所以用现在分词。记住右边这两条判断规则就不会出错：事物如果是主动发出动作，就用现在分词；如果处于被动状态，就用过去分词。看懂之后，咱们直接看屏幕下面，一步步套进本题第七句！第一步，前面主句简洁有力写：几周后，书店在温暖的灯光下焕新开业；再看第二步，逗号后面直接套上伴随复合结构——事物是“旧纸张的书香”，它主动与现磨咖啡“柔和交融”，所以用现在分词，把旧纸书香和咖啡香交融的画面一下子画了出来！合起来就是：几周后，书店在温暖的灯光下焕新开业，旧纸张的书香与现磨咖啡的醇香柔和地交融在一起。那第七句我们可以这样写：': (
        ('焕新开业！紧接着', '焕新开业！…… 紧接着'),
        ('直接画在屏幕上，一目了然', '直接画在屏幕上，…… 一目了然'),
        ('生活小例句：我们开心地', '生活小例句：…… 我们开心地'),
        ('本题第七句！第一步', '本题第七句！…… 第一步'),
        ('合起来就是：几周后', '…… 合起来就是：几周后'),
    ),
    '书香与咖啡香交织在一起，温暖的灯光再次亮起，接下来第八句，镜头自然要推进店里，写好店里热气腾腾的众生相！既然是书店加咖啡馆的融合空间，店里哪两种画面最能证明这次改造彻底成功了呢？一边呼应原文的儿童区和温馨角落，写孩子们开心地在温馨的角落里看书；另一边呼应咖啡馆和整个社区，写街坊邻里们捧着热气腾腾的咖啡畅谈！更妙的还在最后——大家还记得原文第二段第四句吗？当初听说书店要关门，每个人的脸上都写满了担忧。那现在，怎么用最少、最惊艳的词，写出“大家脸上的担忧早就烟消云散了”呢？这里我们来学习一个超级简单、一看就会的高考加分绝招，叫做独立主格：咱们把极简独立主格的公式和变身过程直接展现在屏幕上！先看屏幕最上面的核心公式：前面写完完整主句，打上逗号，后面直接放上“独立名词加上过去分词或形容词”，轻轻省去中间的系动词。先看屏幕左上角这个超级简单的小例句：她合上笔记本，心里所有的疑虑烟消云散。你看，原来完整句子是“她所有的疑虑都消失了”，把系动词一拿掉，瞬间凝练高级！记住右边这两步极简操作就能一次写对：先在心里想出“担忧已经从他们脸上消失了”这句完整的话，然后把中间的系动词轻轻删掉，直接保留“名词担忧加上消失从他们脸上”。看懂这个妙招之后，咱们直接看屏幕下面，一步步套进本题第八句！第一步，主句并列写出孩子们在温馨角落开心看书、邻里捧着热咖啡畅谈；再看第二步，句尾直接贴上极简独立主格：担忧从他们脸上烟消云散！这四个词一贴在句尾，不但绝对不会语法出错，还跟前文“脸上的担忧”形成绝妙对照，高级感瞬间拉满！合起来就是：孩子们在温馨的角落里开心看书，邻里们捧着热气腾腾的咖啡畅谈，脸上的担忧早已烟消云散。那第八句我们可以这样写：': (
        ('众生相！既然是书店', '众生相！…… 既然是书店'),
        ('展现在屏幕上！先看屏幕', '展现在屏幕上！…… 先看屏幕'),
        ('小例句：她合上笔记本', '小例句：…… 她合上笔记本'),
        ('本题第八句！第一步', '本题第八句！…… 第一步'),
        ('合起来就是：孩子们在温馨', '…… 合起来就是：孩子们在温馨'),
    ),
    '店里一片欢声笑语，接下来第九句，我们把镜头稍微往外拉一点，抬头看一眼书店门口！咱们千万别漏掉原文第一段第三句那个特别醒目的标志性意象：门上方那块饱经风霜却依然骄傲的木头招牌，上面用砖红色写着霍普金斯书店。现在新店开业了，有两层特别值得欣喜的变化：第一层，是传统守住了——那块骄傲的砖红色招牌稳稳留在了门上方；第二层，是未来点亮了——这座老书店也迎来了崭新的生机！像这样“不仅保住了老传统，而且迎来了新生命”的双层递进，最适合套用哪一个高考必背的加分句式呢？没错，就是“不仅……而且……”的句首部分倒装！咱们把“不仅……而且……”部分倒装的万能公式直接画在屏幕上，一步步看怎么套！先看屏幕最上面的万能公式：前半句把“不仅”放到句首，紧接着把助动词提到主语前面、后面的实义动词变回原形；后半句用回正常语序。先看屏幕左上角这个特别接地气的生活小例句：他不仅信守了诺言，而且也赢得了大家的信任。你看，前半句提了助动词、“信守”变原形，后半句正常语序、“赢得”照旧用过去式！记住右边这五个黄金字——“前倒后不倒”：前半句倒装，后半句绝不再倒装。看懂前倒后不倒之后，咱们直接看屏幕下面，一步步套进本题第九句！第一步，前半句把“不仅”放句首，助动词提到主语前面、动词变回原形，写出门上方那块骄傲的砖红色招牌稳稳留了下来；再看第二步，后半句老老实实用正常语序，写出“而且书店也迎来了崭新的生机”。你看，既把原文第一段的砖红老招牌稳稳扣了回来，又用最稳妥的部分倒装把双份喜悦层层托起！合起来就是：门上方那块骄傲的砖红色招牌不仅稳稳留了下来，这座老书店也迎来了崭新的生机。那第九句我们可以这样写：': (
        ('霍普金斯书店。现在新店开业了', '霍普金斯书店。…… 现在新店开业了'),
        ('直接画在屏幕上，一步步看', '直接画在屏幕上，…… 一步步看'),
        ('生活小例句：他不仅信守了', '生活小例句：…… 他不仅信守了'),
        ('本题第九句！第一步', '本题第九句！…… 第一步'),
        ('合起来就是：门上方那块', '…… 合起来就是：门上方那块'),
    ),
    '画面终于来到全篇最后一句收官！写结尾最怕生硬地喊口号，真正温暖又拿高分的收尾法叫做“精准首尾呼应”。我们同时回看原文两处关键伏笔：第一处是原文第一段第四句，书店原本就是一个只要翻开书页、时间就会变慢的永恒港湾；第二处是原文第四段，老店主霍普金斯先生曾经无奈叹息说“世界早就向前走了”，言下之意是老书店被时代抛在了身后。现在，老书店非但没有消失，反而以最美的姿态留了下来！所以最后这一个定格镜头，我们写大卫站在霍普金斯先生身旁，静静看着店里书页轻轻翻动，会心地笑了；再借现在分词带出心里朴实却深沉的感悟：人们真正珍视的东西，永远不会被时代抛在身后。咱们把全篇收官的“前后双分词＋真理升华”公式直接摆在屏幕上，一起来看看怎么稳稳收尾！先看屏幕最上面的收官公式：句首用现在分词再现开篇画面，中间主句定格微笑，逗号后面再接现在分词带出一般现在时的永恒感悟。先看屏幕左上角这个简洁动人的生活小例句：站在窗边，她会心一笑，明白真正的友谊永不褪色。你看，因为是永恒不变的道理，从句顺手用了一般现在时。记住右边这两条高分收官秘诀：第一，句首再现开篇画面完成呼应；第二，表达永恒道理时，从句改用一般现在时。看懂这个收尾套路之后，咱们直接看屏幕下面，一步步套进本题第十句！第一步，句首分词再现“站在霍普金斯先生身旁看着书页轻轻翻动，大卫会心一笑”；再看第二步，句尾用现在分词引出永恒道理：人们真正珍视的东西，永远不会被时代抛在身后！你看，这一句话既呼应了第一段“翻动书页”的静谧时光，又用“永远不会被抛在身后”温柔回答了老人当年那声“世界已经向前走了”的叹息，不喊半句套话，却把整篇故事画成了一个格外圆满、余韵悠长的句号！那第十句我们可以这样写：': (
        ('抛在了身后。现在', '抛在了身后。…… 现在'),
        ('直接摆在屏幕上，一起来看看', '直接摆在屏幕上，…… 一起来看看'),
        ('生活小例句：站在窗边', '生活小例句：…… 站在窗边'),
        ('本题第十句！第一步', '本题第十句！…… 第一步'),
        ('又用“永远不会被抛在身后”温柔回答了', '又用“永远不会被抛在身后”，温柔回答了'),
        ('余韵悠长的句号！那第十句', '余韵悠长的句号！…… 那第十句'),
    ),
    '写完之后，我们一起回头看一眼整篇文章。第一段大卫深吸一口气走上前，摆出十岁生日书签、购书小票和暑期合影，再举起破旧的《汤姆·索亚历险记》轻声诉说社区童年记忆；莎拉轻触褪色封面恍然动容，放下签字笔提议保留书架并增设温馨咖啡吧，希望点亮霍普金斯先生疲惫的双眼，老人温暖点头、大卫如释重负展颜微笑。第二段改造期间大卫和邻里整理旧书、工人细心打造吧台，几周后新店在暖光下焕新开业，书香与咖啡香柔和交融；孩童静读、邻里畅谈，脸上担忧尽数消散，门上砖红老招牌不仅稳稳保留，书店更迎来新生；最后大卫静看书页翻动会心微笑，点明真正珍视之物永不被抛在身后，每一处伏笔都严丝合缝。': (
        ('莎拉轻触褪色封面恍然动容', '莎拉轻触褪色封面，恍然动容'),
        ('最后大卫静看书页翻动会心微笑', '最后大卫静看书页翻动，会心微笑'),
        ('咖啡八', '咖啡芭'),
    ),
    '然后我们再看我们写的这句话：被他的真诚深深打动，莎拉放下手中的笔，提议在保留书架的同时增设一处温馨的咖啡吧。': (
        ('咖啡八', '咖啡芭'),
    ),
    '莎拉放下手中的笔，提议在保留书架的同时增设一处温馨的咖啡吧。巧妙化解书店与咖啡馆的对立，为第二段融合开工铺好了最关键的逻辑桥梁。': (
        ('咖啡八', '咖啡芭'),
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
    '第一段': '第一段 · 摆旧物诉真情，书店咖啡巧共生',
    '第二段': '第二段 · 齐改造暖光开，砖红老牌迎新生',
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
        initial_prompt='二零二五年十二月八省联考、读后续写、老书店的新生、霍普金斯先生、霍普金斯书店、大卫、莎拉、汤姆索亚历险记、十岁生日书签、购书小票、暑期阅读合影、砖红色招牌、宁静孤岛、避风港、温暖灯光、旧纸张、咖啡馆、咖啡吧台、部分倒装、过去完成时、一般过去时、伴随复合结构、独立主格、现在分词短语、过去分词短语、无灵主语、结果状语、原因状语、伴随状语、前倒后不倒、双线呼应、焕新开业、如释重负、烟消云散、清清楚楚、明明白白、余韵悠长、严丝合缝、题目已经给出的第二段开头。',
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

    if '读后续写' in expected_text and expected_text.startswith('今天我们来看'):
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
        res = check_span('现在分词短语', r'[现线先][在再代]分[词次此字辞][短端段][语于与雨玉]', 0.22, 225, (0.65, 2.05))
        if res is not None:
            _, e_i = res
            y_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['现在分词短语']['yu_dur'] = y_dur
            y_lim = 0.58 if '现在分词短语，' in expected_text else 0.44
            if y_dur > y_lim:
                cadence_ok = False

    if '才能最自然顺畅地承接第二段' in expected_text:
        res_cj = check_span('承接第二段', r'[承成城][接绩基]第二段', 0.08, 85, (0.55, 1.45))
        check_span('顺畅地承接第二段', r'顺畅[地的][承成城][接绩基]第二段', 0.12, 95, (0.90, 2.30))
        if res_cj is not None and res_cj[1] < len(char_spans):
            after_gap = round(char_spans[res_cj[1]][1] - char_spans[res_cj[1] - 1][2], 3)
            after_val = _max_valley_ms(samples, sr, char_spans[res_cj[1] - 1][1], char_spans[res_cj[1]][2], ref_db, -28.0)
            cadence_info['承接第二段']['after_gap'] = after_gap
            cadence_info['承接第二段']['after_val'] = after_val
            if after_gap < 0.10 and after_val < 120:
                cadence_ok = False

    # 倒装 (voiced via 道桩 for guaranteed 4th-tone dào + 1st-tone zhuāng) zero-split cadence gate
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
                if mg > 0.22 or val_ms > 180 or not (0.45 <= dur <= 1.45):
                    cadence_ok = False
    elif '倒装' in expected_text:
        check_span('倒装', r'[倒道到导盗岛][装庄状撞妆桩]', 0.14, 95, (0.24, 0.90))

    if '句首部分倒装' in expected_text:
        check_span('句首部分倒装', r'[句巨剧据聚举居具去][首手守]部分[倒道到导盗岛][装庄状撞妆桩]', 0.14, 155, (0.75, 2.20))

    if '咖啡吧' in expected_text and '咖啡吧台' not in expected_text:
        check_span('咖啡吧', r'[咖卡][啡非飞][吧八芭巴叭]', 0.08, 105, (0.35, 1.15))

    if '八省联考' in expected_text:
        check_span('八省联考', r'八省联考', 0.14, 115, (0.48, 1.35))

    if '前倒后不倒' in expected_text:
        check_span('前倒后不倒', r'前[倒道到导盗岛][后或候]不[倒道到导盗岛]', 0.26, 200, (0.50, 1.85))

    if '重现' in expected_text:
        check_span('重现', r'[重虫呈从][现先线显见]', 0.16, 145, (0.20, 0.95))
    if '重归' in expected_text:
        check_span('重归', r'[重虫呈从][归规龟贵]', 0.12, 85, (0.22, 0.85))
    if '随着加事物' in expected_text:
        check_span('随着加事物', r'[随虽][着这][加家佳][事是市][物无务]', 0.22, 115, (0.50, 1.85))
    if '温柔回答' in expected_text:
        res_wr = check_span('温柔回答', r'[温文][柔揉][回会][答达]', 0.16, 165, (0.45, 1.55))
        if res_wr is not None:
            s_i, e_i = res_wr
            w0 = max(0, int((char_spans[s_i][1] - 0.15) * 16000))
            w1 = min(len(audio_16k), int((char_spans[e_i - 1][2] + 0.25) * 16000))
            wr_segs, _ = model.transcribe(audio_16k[w0:w1], language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            wr_zh = ''.join(re.findall(r'[\u3400-\u9fff]', cc.convert(''.join(sg.text for sg in wr_segs))))
            wr_py = [_norm_py(p) for p in lazy_pinyin(wr_zh, style=Style.NORMAL)]
            cadence_info['温柔回答']['unbiased_zh'] = wr_zh
            cadence_info['温柔回答']['unbiased_py'] = wr_py
            if 'rou' not in wr_py:
                cadence_ok = False
    if '和霍普金斯先生一起' in expected_text:
        check_span('霍普金斯', r'霍[普浦谱][金今津][斯思丝]', 0.14, 100, (0.45, 1.35))

    if '余韵悠长' in expected_text:
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.14, 240, (0.55, 1.65))
        if res is not None:
            s_i, e_i = res
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.3, char_spans[s_i][1]))
            end_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_f0) >= 6 and len(end_f0) >= 5:
                er = round(float(np.median(end_f0) / np.median(base_f0)), 3)
                cadence_info['余韵悠长']['end_f0_ratio'] = er
                if er > 1.15:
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
    }
    try:
        runs = api('workflows/gaokao-old-bookstore-rebirth-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'old-bookstore-rebirth-'
    except Exception as exc:
        print('No prior old-bookstore-rebirth runs yet:', exc, flush=True)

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
            if units >= 400:
                min_warm_dur, target_warm_dur = units * 0.152, units * 0.180
            elif units >= 120:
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
            max_d2x_lim = 1.15 if units >= 400 else 0.98
            if max_dx > 0.78 or max_d2x > max_d2x_lim:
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
                        if h2_med < 108.0 or h2_iqr < 25.0 or h2_span < 48.0:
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
                        wm_lim = 178.0 if units >= 400 else 172.0
                        wp75_lim = 212.0 if units >= 400 else (205.0 if units >= 320 else 200.0)
                        if wm > wm_lim or wp75 > wp75_lim:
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
    doc.add_heading('老书店的新生 · 同步逐字稿（2025年12月 T8联考）', level=0)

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
    mp4 = work / '01-old-bookstore-rebirth-full.mp4'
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
    docx_path = work / '03-old-bookstore-rebirth-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x07',
        title='老书店的新生',
        paper='2025年12月 T8联考',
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
        series_edition='old-bookstore-rebirth-v4-4k-10boards-spotlight-gold',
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
