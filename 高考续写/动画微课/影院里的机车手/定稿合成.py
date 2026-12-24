"""Synthesize, ASR-verify (100% Golden-Middle Warm Human Engine v4 + zero-breath/anti-falsetto/anti-robot), mix, verify, and export Episode 21 (x08 · 2025年1月 八省联考 · 影院里的机车手)."""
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

# Shared closing lines approved & cached across Ep 1–20 (recorded with user's real warm lecture voice `prompt`)
SHARED_SERIES_CLOSING = {
    '我们在写读后续写时，可以先看一下第二段开头，它会暗示我们故事走向怎样的结局；再盘点一下原文给我们的所有条件和现有人物，思考如何依靠这些现有条件去解决文章留下的问题，让前后形成一个完整的逻辑闭环，这是写读后续写最根本的一个思考维度。',
    '好，以上就是这篇续写的所有内容，希望你能有所收获，我们下一篇再见。',
}

# PERMANENT RULE 31 (Golden-Middle Warm Human Engine v4):
# 100% of Episode 21 ZH clips clone the user's REAL warm lecture voice (`用户本人_2.json` / `prompt`),
# NEVER deadpan `STEADY_OPENING_REF`, with natural unhurried pacing (5.15–5.45 cps), rich 抑扬顿挫,
# moderate anti-falsetto, 100% 4th-tone 道装 on 倒装, 3rd-tone 郝学 on 好学, 4th-tone 卫 on prep 为, and strict ZERO breath!
STEADY_BARITONE_CLIPS = set()
FORCE_RERECORD_SEEDS = {
    '今天我们来看二零二五年一月八省联考的读后续写，我们先来回顾一下原题的剧情。': (62189, 1),
    '那接下来，我们先来构思第一段第一句话该怎么写。题给第一段开头说，我匆忙走进影院，却发现里面竟有更多的机车手。同学们顺着生活常理想一想：我本来以为躲进影院就能安全，可一进去发现人更多，这时候心里是什么感觉？身体第一反应会往哪儿走？我们回看原文第四段第三句，在门外看见他们时，我早已脑中警铃大作、心跳怦怦直跳。现在推门一看影厅里的机车手反而更多，我的心肯定狂跳得更剧烈了！而在这种紧张状态下，一个孤身在陌生城市看电影的女性，第一反应肯定是尽量降低存在感，赶紧往最不起眼的后排角落躲过去！那这句话怎么写得既地道又好学呢？前半句用“伴随介词加宾语加现在分词”，把“我的心狂跳不止”这个伴随状态轻轻挂在句首；因为“心脏”是主动在剧烈跳动，所以用现在分词；后半句写明清晰的主句动作——我迅速溜进了后排一个安静的角落座位！连起来就是：我的心狂跳不止，我迅速溜进了后排一个安静的角落座位。把原文的情绪和最真实的动作一步步理顺，第一句立刻就立住了。那第一句我们可以这样写：': (91423, 1),
    '只见那群面相凶悍的机车手正悄悄擦去脸颊上的泪水。套用“随着加人物加现在分词”的公式，把铁汉柔情的温暖细节定格得淋漓尽致。': (49173, 1),
}

# Natural breathing-pause markers on long narration clips (>=240 chars) so pace stays unhurried (~5.15–5.45 cps)
# with ZERO rushing and ZERO breath (Rule 29: never add …… on review[0]/[1]).
PER_CLIP_VOICE_INPUT = {
    '今天我们来看二零二五年一月八省联考的读后续写，我们先来回顾一下原题的剧情。': (
        ('二零二五年一月八省联考的读后续写', '二零二五年一月、八省联考的读后续写'),
    ),
    '就在前几排坐着好几个身材魁梧的机车手。把位置状态短语提到句首、系动词紧跟在后，直接致敬原文门前倒装，气势十足。': (
        ('系动词紧跟在后', '细动词紧跟在后'),
    ),
    '在正式动笔构思第一段之前，老师教大家一个最管用的审题法：先看一下题目已经给出的第二段开头——当电影开始播放时，我才恍然大悟，原来这些机车手是一支动物救援组织。你看，这一句直接把第一段要写什么倒推得清清楚楚！既然要等到电影开始才揭晓真相，说明第一段必须稳稳走好三步：第一步，顺承原文心跳如鼓的紧张感，写我迅速溜进后排角落座位，紧紧攥着出门带的钱包和房卡，低头暗暗祈祷别被人发现；第二步，直接仿写原文门前的完全倒装，聚焦前几排身材魁梧的机车手和昏暗灯光下神秘的俱乐部徽章，为第二段银幕揭秘埋好伏笔；第三步，写我后悔独自跑来、焦急盯着出口随时想跑回酒店，却在还没来得及溜走时影院熄灯、大银幕亮起，严丝合缝衔接到第二段开头。': (
        ('！既然要等到电影开始', '！…… 既然要等到电影开始'),
        ('；第二步，直接仿写原文', '。…… 第二步，直接仿写原文'),
        ('；第三步，写我后悔独自', '。…… 第三步，写我后悔独自'),
    ),
    '这句开头已经把第二段的脉络定得明明白白了：既然电影一开始就恍然大悟，第一句就要兑现前文伏笔，写纪录片银幕上呈现出那枚一模一样的俱乐部徽章，展现这些大汉此前温柔救助流浪狗的画面；接着用强烈反差，写感人故事展开后我的恐惧烟消云散，身旁面相凶悍的机车手正悄悄擦拭眼泪；然后写散场后套用句首部分倒装，我不仅掏出钱包踊跃捐款，还热情真诚地为先前的误解向他们致歉；再回扣原文五个街区和暗夜独行的担忧，写两位微笑的机车手坚持护送我穿过暗街安全返回酒店；最后在酒店门口挥手道别，点明最粗犷的外表下往往藏着最温柔的心，让整篇故事的所有伏笔圆满闭环。': (
        ('救助流浪狗的画面；接着用', '救助流浪狗的画面。…… 接着用'),
        ('悄悄擦拭眼泪；然后写散场后', '悄悄擦拭眼泪。…… 然后写散场后'),
        ('向他们致歉；再回扣原文', '向他们致歉。…… 再回扣原文'),
        ('安全返回酒店；最后在酒店门口', '安全返回酒店。…… 最后在酒店门口'),
    ),
    '那接下来，我们先来构思第一段第一句话该怎么写。题给第一段开头说，我匆忙走进影院，却发现里面竟有更多的机车手。同学们顺着生活常理想一想：我本来以为躲进影院就能安全，可一进去发现人更多，这时候心里是什么感觉？身体第一反应会往哪儿走？我们回看原文第四段第三句，在门外看见他们时，我早已脑中警铃大作、心跳怦怦直跳。现在推门一看影厅里的机车手反而更多，我的心肯定狂跳得更剧烈了！而在这种紧张状态下，一个孤身在陌生城市看电影的女性，第一反应肯定是尽量降低存在感，赶紧往最不起眼的后排角落躲过去！那这句话怎么写得既地道又好学呢？前半句用“伴随介词加宾语加现在分词”，把“我的心狂跳不止”这个伴随状态轻轻挂在句首；因为“心脏”是主动在剧烈跳动，所以用现在分词；后半句写明清晰的主句动作——我迅速溜进了后排一个安静的角落座位！连起来就是：我的心狂跳不止，我迅速溜进了后排一个安静的角落座位。把原文的情绪和最真实的动作一步步理顺，第一句立刻就立住了。那第一句我们可以这样写：': (
        ('心跳怦怦直跳。现在推门一看', '心跳怦怦直跳。…… 现在推门一看'),
        ('后排角落躲过去！那这句话', '后排角落躲过去！…… 那这句话'),
        ('安静的角落座位！连起来就是', '安静的角落座位！…… 连起来就是'),
        ('立刻就立住了。那第一句', '立刻就立住了。…… 那第一句'),
    ),
    '溜进后排角落坐下之后，第二句我们继续把这份紧张感写实、写细！很多同学写到害怕，习惯干巴巴写一句“我非常害怕”，这样画面太平淡了。怎么让阅卷老师一眼看到你的真功夫？去原文找道具！我们回看原文第二段第四句，原文特意交待了我出门前的动作：我拿起钱包和房卡，出发了。同学们要牢记一条非常实用的写作规律：原文绝对不会平白无故交代她带了哪两样随身小物，这些细节就是留给我们续写时顺手呼应的！人在陌生环境里感到不安时，最本能的小动作是什么？就是把随身仅有的贵重物品——钱包和房卡——紧紧攥在手里，同时一直低着头，心里暗暗祈祷千万别有人注意到自己！在英语中，一个简单句只能有一个谓语动词，这里“低着头”已经占了主句谓语的位置，所以同时发生的“紧紧攥着钱包和房卡”放在句首变成现在分词短语，而心里同时在“暗暗祈祷”放在句尾也变成现在分词短语作伴随状语，前后呼应、紧凑又生动！合起来就是：我紧紧攥着钱包和房卡，一直低着头，暗暗祈祷别有人注意到我。那第二句我们可以这样写：': (
        ('顺手呼应的！人在陌生环境里', '顺手呼应的！…… 人在陌生环境里'),
        ('注意到自己！在英语中', '注意到自己！…… 在英语中'),
        ('紧凑又生动！合起来就是', '紧凑又生动！…… 合起来就是'),
        ('注意到我。那第二句', '注意到我。…… 那第二句'),
    ),
    '低着头坐了一会儿，按正常人的心理，肯定还是会忍不住悄悄抬眼打量一下前面到底什么情况。那么第三句，我们既要写出满厅机车手带来的压迫感，更要为第二段揭开他们是动物救援组织的真相埋下一颗最关键的伏笔！是什么伏笔呢？就是原文第四段写到的——他们身上全都佩戴着某种俱乐部的徽章！同时，我们回看原文第三段第三句，你会发现一个宝藏句型：影院门前站着一群身材魁梧、面相凶悍的机车手。原来作者自己在原文中就已经把高分模板送给我们了——地点前置完全倒装！这一句老师把完全倒装的公式和仿写步骤直接画在屏幕上，一步一步带大家彻底学会怎么套用！大家看屏幕上面这道核心公式：当表示位置或状态的过去分词、现在分词或介词短语放到句首时，后面主语和系动词直接调换顺序，写成“状态或地点词加系动词加主语”！老师先拿屏幕左下角这个超级简单的生活小例句带大家看懂：正常语序是“一位高个子年轻人正站在门边”；套进完全倒装公式，把“站在门边”提到句首，系动词紧跟在后面，最后再亮出真正的主语“一位高个子年轻人”，画面重心一下子就落到人物身上！看懂小例句之后，咱们直接看屏幕下面，一步一步仿写进本题第三句！第一步，先把“坐在就在前几排”这个位置短语提到句首；第二步，紧跟表示复数过去的系动词；第三步，再把真正的主语“好几个身材魁梧的机车手”放在后面，逗号之后再顺手用现在分词短语补出关键伏笔——在昏暗的灯光下全都佩戴着陌生的俱乐部徽章！你看屏幕上三步连得清清楚楚，既精准致敬了原文句式，又把神秘徽章悄悄推到镜头前！合起来就是：就在前几排坐着好几个身材魁梧的机车手，在昏暗的灯光下全都佩戴着陌生的俱乐部徽章。那第三句我们可以这样写：': (
        ('地点前置完全道装！这一句老师', '地点前置完全道装！…… 这一句老师'),
        ('系动词加主语”！老师先拿屏幕', '系动词加主语”！…… 老师先拿屏幕'),
        ('落到人物身上！看懂小例句之后', '落到人物身上！…… 看懂小例句之后'),
        ('推到镜头前！合起来就是', '推到镜头前！…… 合起来就是'),
        ('俱乐部徽章。那第三句', '俱乐部徽章。…… 那第三句'),
    ),
    '前几排全都是身材魁梧、佩戴着陌生徽章的机车手，这个时候我心里会怎么想呢？同学们顺着原文脉络往下推！我们回看原文第五段第二句：进影院前她就一直犹豫要不要赶紧跑回酒店，而不是穿过那群机车手。如今咬牙进来了，结果里面的人比外面还多，心里那股后悔劲儿肯定一下就涌了上来——早知道就不该一个人大晚上硬着头皮跑过来了！于是最自然的动作和心理就是：后悔自己决定独自前来，我焦急地紧盯着出口，随时准备拔腿跑回酒店！这句话的句式同样非常干净利落、简单好学：前半句用现在分词短语“后悔自己决定独自前来”作原因状语，直接交代心里为什么这么坐立难安；主句简短有力地写“我焦急地紧盯着出口”；逗号后面再用一个形容词短语“随时准备跑回酒店”作伴随状态，把那种一只脚随时要迈出去逃跑的紧绷感写得活灵活现！合起来就是：后悔自己决定独自前来，我焦急地紧盯着出口，随时准备跑回酒店。那第四句我们可以这样写：': (
        ('硬着头皮跑过来了！于是最自然', '硬着头皮跑过来了！…… 于是最自然'),
        ('拔腿跑回酒店！这句话的句式', '拔腿跑回酒店！…… 这句话的句式'),
        ('写的活灵活现！合起来就是', '写的活灵活现！…… 合起来就是'),
        ('跑回酒店。那第四句', '跑回酒店。…… 那第四句'),
    ),
    '紧盯着出口、随时准备跑回酒店，接下来我们就要考虑，第一段最后一句怎么收尾，才能最自然顺畅地承接第二段。我们先看一下题目已经给出的第二段开头：当电影开始播放时，我才恍然大悟，原来这些机车手是一支动物救援组织。同学们你看，这一句把第一段的终点定得清清楚楚！第一段千万不能提前剧透这群机车手的真实身份，也不能让我真的逃回酒店——因为我们回看原文第五段第四句，我原本还寄希望于安安稳稳看完电影、散场时他们已经走了；而且第二段明确是从“电影开始播放”切入的！所以最巧妙的收尾，就是把悬念正好停在“欲走未走、电影开演”的那一秒：然而我还没来得及悄悄溜走，影院的灯光便渐渐暗了下来，大银幕随即亮起！句式上非常简练干脆：前面用“在……之前”引导时间状语从句，中间加一个转折副词“然而”，写出计划被突然打断的紧迫感；后面主句用两个并列动词“灯光暗下”和“银幕亮起”，画面像拉开幕布一样，严丝合缝地过渡到第二段开头！合起来就是：然而我还没来得及悄悄溜走，影院的灯光便渐渐暗了下来，大银幕随即亮起。那第五句我们可以这样写：': (
        ('定的清清楚楚！第一段千万不能', '定的清清楚楚！…… 第一段千万不能'),
        ('大银幕随即亮起！句式上非常简练', '大银幕随即亮起！…… 句式上非常简练'),
        ('过渡到第二段开头！合起来就是', '过渡到第二段开头！…… 合起来就是'),
        ('大银幕随即亮起。那第五句', '大银幕随即亮起。…… 那第五句'),
    ),
    '现在我们正式进入第二段！第二段开头告诉我们：当电影开始播放时，我才恍然大悟，原来这些机车手是一支动物救援组织。同学们写第二段第一句时，千万别泛泛地重复一句“原来他们都是好人”，一定要回答一个最关键的问题：电影才刚一开始，我凭什么一眼就认出他们就是动物救援组织的呢？答案就在我们自己刚才埋下的伏笔里！把前面埋下的“俱乐部徽章”伏笔直接兑现——纪录片画面一展开，银幕上赫然出现了那枚和前排机车手马甲上一模一样的俱乐部徽章！同时我们回看原文第一段第二句，这部纪录片讲的正是当地动物收容所救助全国各地流浪狗的故事，银幕上的镜头清清楚楚展现了这些高大魁梧的汉子此前是如何温柔地救助流浪狗的！在语法上这里藏着一个非常值钱的时态细节：放映纪录片是“此刻”的一般过去时，而这些机车手去救助流浪狗发生在拍摄纪录片之前，属于“过去的过去”，所以从句必须精准用上过去完成时！句尾再搭配一个现在分词短语“展现着……”，一气呵成把视觉揭秘和感人真相全讲透！合起来就是：纪录片在银幕上清晰地呈现出那枚一模一样的俱乐部徽章，展现了这些高大魁梧的汉子此前是如何温柔地救助流浪狗的。那第六句我们可以这样写：': (
        ('刚才埋下的伏笔里！把前面埋下', '刚才埋下的伏笔里！…… 把前面埋下'),
        ('流浪狗的！在语法上这里藏着', '流浪狗的！…… 在语法上这里藏着'),
        ('真相全讲透！合起来就是', '真相全讲透！…… 合起来就是'),
        ('救助流浪狗的。那第六句', '救助流浪狗的。…… 那第六句'),
    ),
    '银幕上揭晓了他们温柔救助流浪狗的真相，接下来电影继续往下放，影厅里的氛围必然发生一百八十度大反转！同学们回看原文第三段第三句，原文一开头特意强调他们是一群“面相凶悍的机车手”。前面作者把他们写得越凶悍，此刻的反差就越戳人心——当银幕上一个个救助流浪狗的感人故事徐徐展开时，我的恐惧渐渐烟消云散，再转头一看，身边那些原本面相凶悍的大汉，居然正拿着粗糙的大手悄悄擦去脸颊上的泪水！这一句老师把伴随复合结构的公式和具体用法直接画在屏幕上，一步一步带大家彻底弄明白！大家看屏幕上面这道核心公式：先写屏幕上红框标出的那个介词，表示“随着、伴随着”，紧接着放上宾语也就是人或物，最后加上说明状态的补语！老师先拿屏幕左下角这个生活小例子带大家看懂：比如“她走回家，凉风拂过她的头发”，主句写完“她走回家”打上逗号，接上这个介词，宾语是“凉风”，凉风是主动吹拂的，所以动词变成现在分词；反过来，如果是被动关系，就改成过去分词！看懂小例子之后，咱们直接看屏幕下面，一步一步套进本题第七句！第一步，先把主句“随着一个个感人的故事徐徐展开，我的恐惧渐渐烟消云散”写完，打上逗号；第二步，接上这个伴随介词，把核心人物“面相凶悍的机车手”放进来；第三步，判断一下人物和动作的关系——机车手们是主动在“悄悄擦去脸颊上的泪水”，所以“擦去”变成现在分词接在后面！你看屏幕上三步箭头连得清清楚楚，一秒就把铁汉柔情的温暖画面立了出来！合起来就是：随着一个个感人的故事徐徐展开，我的恐惧渐渐烟消云散，只见那群面相凶悍的机车手正悄悄擦去脸颊上的泪水。那第七句我们可以这样写：': (
        ('脸颊上的泪水！这一句老师', '脸颊上的泪水！…… 这一句老师'),
        ('改成过去分词！看懂小例子之后', '改成过去分词！…… 看懂小例子之后'),
        ('温暖画面立了出来！合起来就是', '温暖画面立了出来！…… 合起来就是'),
        ('脸颊上的泪水。那第七句', '脸颊上的泪水。…… 那第七句'),
    ),
    '看完整场感人至深的纪录片，电影散场灯一亮，我此时此刻最应该做哪两件事呢？千万别忘了原文最初的线索！我们回看原文第一段第三句：我深爱小动物，迫切想去参加这场募捐活动。我冒着黑夜走五个街区过来，本心就是为了参加这场募捐活动；而且第一段里我一路紧紧攥着的那个钱包，现在正好顺理成章派上用场——从钱包里掏钱踊跃捐款！而第二件事，是面对刚才被我当成坏人防备的善良大汉，我心里肯定既愧疚又敬佩，理应热情真诚地为自己先前的误解向他们道个歉！一层是踊跃捐款兑现爱心，一层是真诚道歉化解偏见，最适合套用“不仅……而且……”的句首部分倒装！这一句老师同样把万能公式和具体例句直接画在屏幕上，一步一步讲透怎么操作！大家看屏幕上面这道万能公式：前半句把“不仅”放句首，后面接上“助动词加主语加动词原形”，后半句接“而且”再跟正常的“主语加动词过去式”，核心口诀就是四个字——“前倒后不倒”！老师先拿屏幕上面这个生活小例句带大家看懂：原句是“她唱了一首歌，而且她还为我们跳了舞”；套进公式，前半句把“不仅”放句首，像变疑问句一样把过去的助动词提到“她”前面，“唱了”变回动词原形；后半句老老实实用正常语序，“跳了舞”照旧用过去式！看懂小例句之后，咱们直接看屏幕下面，一步步套进本题第八句！第一步，前半句倒装写“电影结束后从钱包里掏钱捐款”：把“不仅”放句首，助动词提到主语前面，“捐款”变回动词原形；再看第二步，后半句严格记住不倒装，用正常语序写出“而且我还真诚热情地为自己先前的误解向他们道了歉”。你看屏幕上前后两半对照得清清楚楚，既圆满了募捐和钱包伏笔，又显出坦诚可爱的品格！合起来就是：电影结束后，我不仅从钱包里掏钱踊跃捐款，还真诚热情地为自己先前的误解向他们道了歉。那第八句我们可以这样写：': (
        ('向他们道个歉！一层是踊跃捐款', '向他们道个歉！…… 一层是踊跃捐款'),
        ('句首部分道装！这一句老师同样', '句首部分道装！…… 这一句老师同样'),
        ('照旧用过去式！看懂小例句之后', '照旧用过去式！…… 看懂小例句之后'),
        ('坦诚可爱的品格！合起来就是', '坦诚可爱的品格！…… 合起来就是'),
        ('向他们道了歉。那第八句', '向他们道了歉。…… 那第八句'),
    ),
    '捐完款、也真诚道了歉，大家聊得热热闹闹。此时千万别急着草草收尾，还有一颗贯穿全文的最大悬念没闭环呢！同学们想一想，文章一开头我为什么差点不敢来？又为什么在第五段祈祷散场时他们都走了？我们回看原文第二段第二句：影院距离酒店有五个街区，而第一段里我最担心的就是晚上一个人走在昏暗的街头！之前我最害怕的是晚上一个人走这五个街区、更怕碰上这群机车手；那现在真相大白、彼此成了同爱小动物的朋友，最温暖也最让人拍案叫绝的情节是什么？就是听说我的酒店还在五个街区之外，两位面带微笑的机车手立刻热心地坚持穿过昏暗的街道，一路把我安全送回酒店！你看，昔日让我心跳加速、恨不得躲开的彪悍大汉，此刻成了夜晚街头最让人安心的守护者，这份反转既有温度又完全合乎情理！在句式上也十分干净利落：句首用现在分词短语“听说我的酒店还在五个街区之外”交代触发原因，主句用“坚持做某事”这一地道固定搭配，精准带出“微笑护送穿过昏暗街道”的温馨画面！合起来就是：听说我的酒店还在五个街区之外，两位面带微笑的机车手坚持穿过昏暗的街道，一路把我安全送回酒店。那第九句我们可以这样写：': (
        ('昏暗的街头！之前我最害怕', '昏暗的街头！…… 之前我最害怕'),
        ('完全合乎情理！在句式上也十分', '完全合乎情理！…… 在句式上也十分'),
        ('温馨画面！合起来就是', '温馨画面！…… 合起来就是'),
        ('安全送回酒店。那第九句', '安全送回酒店。…… 那第九句'),
    ),
    '画面来到全篇最后一句收官！很多同学写结尾总忍不住拔高拔过头，或者喊一句干巴巴的口号，反而显得生硬做作。真正高明、又特别耐读的收尾，是把最后一个镜头自然定格在酒店门口挥手道别的温馨瞬间，顺着亲身经历，轻轻落下一句水到渠成的真切感悟！我们回看原文第四段第一句，我本来就说过，认识的摩托车爱好者大多都是很友善的人；可今晚在陌生黑夜里，我还是差点被他们粗犷强硬的外表给吓退了。经历了银幕揭秘、硬汉拭泪、再到一路护送回酒店，此时在酒店门口挥手告别，心里最真实也最深刻的体悟自然浮现出来：最粗犷强硬的外表下，往往藏着最温柔善良的心！这个句式也特别干净利落、简单好学：前面用现在分词短语“在酒店门口挥手告别时”定格告别动作，主句顺势接“我深深明白”，宾语从句里用一般现在时表达放之四海而皆准的温暖真理，以“最粗犷”和“最温柔”两个最高级形成鲜明对称！这一句，既精准回应了全文“不可貌相”的核心主旨，又温暖克制、余韵悠长！合起来就是：在酒店门口挥手告别时，我深深明白，最粗犷强硬的外表下，往往藏着最温柔善良的心。那第十句我们可以这样写：': (
        ('真切感悟！我们回看原文第四段', '真切感悟！…… 我们回看原文第四段'),
        ('最温柔善良的心！这个句式也特别', '最温柔善良的心！…… 这个句式也特别'),
        ('温暖克制、余韵悠长！合起来就是', '温暖克制、余韵悠长！…… 合起来就是'),
        ('最温柔善良的心。那第十句', '最温柔善良的心。…… 那第十句'),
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
    '第一段': '第一段 · 溜进后排，昏灯徽章暗埋伏笔',
    '第二段': '第二段 · 银幕揭秘，铁汉柔情护送圆满',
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
        initial_prompt='二零二五年一月八省联考、读后续写、影院里的机车手、费城、酒店、纪录片、动物收容所、动物救援组织、流浪狗、募捐活动、五个街区、钱包和房卡、俱乐部徽章、后排角落、完全倒装、部分倒装、前倒后不倒、伴随复合结构、过去完成时、一般过去时、现在分词短语、形容词短语、时间状语从句、原因状语、伴随状语、铁汉柔情、简单好学、清清楚楚、明明白白、余韵悠长、严丝合缝、题目已经给出的第二段开头、地道表达。',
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

    sm_py = SequenceMatcher(None, exp_py, heard_py, autojunk=False)
    ratio = sm_py.ratio()
    max_del_py = max((i2 - i1 for tag, i1, i2, j1, j2 in sm_py.get_opcodes() if tag == 'delete'), default=0)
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
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('拼完整', '过去完成时', '一般过去时', '伴随状语', '部分倒装', '完全倒装', '余韵悠长'))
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
    if max_del_py >= 7:
        cadence_ok = False
        cadence_info['dropped_clause_py'] = max_del_py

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
        res = check_span('在此之前', r'在此之前', 0.08, 70, (0.42, 1.25))
        if res is not None:
            _, e_i = res
            q_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['在此之前']['qian_dur'] = q_dur
            if q_dur > 0.38:
                cadence_ok = False

    if '现在分词短语' in expected_text:
        res = check_span('现在分词短语', r'现在分[词次此字][短端段][语于与雨玉]', 0.22, 115, (0.65, 1.95))
        if res is not None:
            _, e_i = res
            y_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['现在分词短语']['yu_dur'] = y_dur
            if y_dur > 0.38:
                cadence_ok = False

    if '才能最自然顺畅地承接第二段' in expected_text:
        res_cj = check_span('承接第二段', r'[承成城][接绩基]第二段', 0.08, 85, (0.55, 1.45))
        check_span('顺畅地承接第二段', r'顺畅[地的][承成城][接绩基]第二段', 0.12, 95, (0.90, 2.30))
        if res_cj is not None and res_cj[1] < len(char_spans):
            after_gap = round(char_spans[res_cj[1]][1] - char_spans[res_cj[1] - 1][2], 3)
            cadence_info['承接第二段']['after_gap'] = after_gap
            if after_gap < 0.10:
                cadence_ok = False

    # 倒装 (voiced via 道装 for guaranteed 4th-tone dào zhuāng) zero-split cadence gates
    if '完全倒装' in expected_text:
        wdz_matches = list(re.finditer(r'完全[倒道到导盗岛][装庄状撞妆桩]', heard_str))
        if len(wdz_matches) < expected_text.count('完全倒装'):
            cadence_ok = False
            cadence_info['完全倒装'] = f'COUNT_MISMATCH({len(wdz_matches)}/{expected_text.count("完全倒装")})'
        else:
            for idx_dz, m_dz in enumerate(wdz_matches):
                s_i, e_i = m_dz.start(), m_dz.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                cadence_info[f'完全倒装#{idx_dz+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
                if mg > 0.20 or val_ms > 135 or not (0.45 <= dur <= 1.45):
                    cadence_ok = False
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
                if mg > 0.20 or val_ms > 135 or not (0.45 <= dur <= 1.45):
                    cadence_ok = False
    elif '倒装' in expected_text and '完全倒装' not in expected_text:
        check_span('倒装', r'[倒道到导盗岛][装庄状撞妆桩]', 0.14, 70, (0.24, 0.85))

    if '简单好学' in expected_text:
        check_span('简单好学', r'简[单担丹][好郝号豪毫][学雪血]', 0.36, 165, (0.40, 1.45))

    if '八省联考' in expected_text:
        check_span('八省联考', r'八省联考', 0.14, 115, (0.48, 1.35))

    if '前倒后不倒' in expected_text:
        check_span('前倒后不倒', r'前[倒道到导盗岛][后或候]不[倒道到导盗岛]', 0.24, 115, (0.50, 1.85))

    if '连起来就是' in expected_text:
        check_span('连起来就是', r'连起来就是', 0.16, 115, (0.45, 1.50))

    if '定格得淋漓尽致' in expected_text:
        check_span('定格得淋漓尽致', r'定格[得的]淋漓尽致', 0.14, 95, (0.65, 2.00))

    if '余韵悠长' in expected_text:
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.12, 120, (0.55, 1.55))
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
    """Download reusable recordings from previous runs (shared closing lines + prior x08 shards)."""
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
        runs = api('workflows/gaokao-theater-bikers-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'theater-bikers-'
    except Exception as exc:
        print('No prior theater-bikers runs yet:', exc, flush=True)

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
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (872001 if t.startswith('今天我们来看') else (int(k[:6], 16) + 88001))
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
            breath_gain = 2.95 if t in FORCE_RERECORD_SEEDS else (2.75 if units >= 140 else 2.55)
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
    doc.add_heading('影院里的机车手 · 同步逐字稿（2025年1月 八省联考）', level=0)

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
    mp4 = work / '01-theater-bikers-full.mp4'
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
    docx_path = work / '03-theater-bikers-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x08',
        title='影院里的机车手',
        paper='2025年1月 八省联考',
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
        series_edition='theater-bikers-v1-4k-gold',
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
