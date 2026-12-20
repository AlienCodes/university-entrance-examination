"""Synthesize, ASR-verify (100% Golden-Middle Warm Human Engine v4 + zero-breath/anti-falsetto/anti-robot), mix, verify, and export Episode 1 Remake (2026 NMET I - 雪夜被困 · 120分重制版)."""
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

# Shared closing lines approved & cached across Ep 1–17 (all recorded with user's warm lecture voice `prompt`)
SHARED_SERIES_CLOSING = {
    '我们在写读后续写时，可以先看一下第二段开头，它会暗示我们故事走向怎样的结局；再盘点一下原文给我们的所有条件和现有人物，思考如何依靠这些现有条件去解决文章留下的问题，让前后形成一个完整的逻辑闭环，这是写读后续写最根本的一个思考维度。',
    '好，以上就是这篇续写的所有内容，希望你能有所收获，我们下一篇再见。',
}

# PERMANENT RULE 31 (Golden-Middle Warm Human Engine v4):
# 100% of Episode 18 ZH clips clone the user's REAL warm lecture voice (`用户本人_2.json` / `prompt`),
# NEVER deadpan `STEADY_OPENING_REF`, with natural unhurried pacing (5.15–5.45 cps), rich 抑扬顿挫,
# moderate anti-falsetto, and strict ZERO breath!
STEADY_BARITONE_CLIPS = set()
FORCE_RERECORD_SEEDS = {
    '她又继续往前开了一阵，渐渐发现自己驶上了一条完全陌生的道路，正通向一座静谧的加拿大小镇。': (885001, 4),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：题目第一段开头告诉我们，丹尼尔和瑞秋建议艾米丽改乘火车继续行程。既然提出了乘火车的建议，紧接着第一句千万不要空喊口号，而要立刻给出具体可行的信息，让希望真正落到实处！我们回看原文第四段第一句，艾米丽距离目的地多伦多还有大约一百英里，整个假期计划眼看就要泡汤；而且前面第二段还提到，她在雪沟里手机毫无信号，根本无从查询路线。现在到了镇上的咖啡馆，热心的丹尼尔顺手拿出手机一查，正好有一趟开往多伦多的火车，一小时后就从附近车站发车！这里我们可以用现在分词短语起笔，主句接宾语从句，从句用过去将来时来表达即将发车：丹尼尔查看了一下手机，然后说道：一个小时之后，附近车站就有一趟开往多伦多的火车即将出发。这样落笔，既把改乘火车的建议落到实处，又与前文手机毫无信号、离目的地还有一百英里的困局形成鲜明呼应。那第一句我们可以这样写：': (885113, 5),
    '有了开往多伦多的列车班次，去见男友的难题似乎一下子有了着落——可同学们想一想，艾米丽此刻真的就能彻底安心了吗？当然还不能！我们回看原文第二段第五句，昨晚她的车在窄路上打滑，一头滑进了路边的深沟，第四段又强调车子彻底陷住了。人固然可以改乘火车赶往多伦多，可那辆被丢在冰天雪地里的车到底该怎么办呢？我们要把这份真实的焦虑写出来，而且千万不要干巴巴地写“她很担心”，而是顺手借用原文第四段夫妇俩刚给她买的那杯热巧克力，做一个极具画面感的微动作：她的手指不由得攥紧了手中的热巧克力杯！句首用简洁有力的独立主格来定格这一紧张的细节，主句再接宾语从句和过去分词作后置定语：手指不由得攥紧了手中的热巧克力杯，艾米丽焦急地问道，自己那辆陷在沟里的车该怎么办。这一笔，一方面把原文中的热巧克力杯和陷进雪沟的车两条细节自然织进画面，另一方面顺理成章地引出了丹尼尔接下来的暖心承诺。那第二句我们可以这样写：': (885213, 5),
    '手指紧紧攥住了手中的马克杯。在这里，我们仅仅用简单的五个词就构成了凝练的独立主格结构，顺手融入原文中艾米丽拿热巧克力杯的细节，让焦虑变得具有画面感。': (885229, 5),
    '透过结满霜花的车窗挥手告别。在这里，我们用极富画面感的现在分词短语起笔，“结满霜花的车窗”既呼应严寒风雪，又衬出离别时滚烫的谢意。': (885513, 5),
    '艾米丽刚刚抛出心头最沉重的顾虑，这一句就必须给出一个让人彻底踏实的解决办法！同学们千万记住续写的一大原则：尽量依靠原文现有的善良人物和真实生活逻辑去解围，不要凭空变出神奇的亲戚或修理厂！我们回看原文第三段第二句，丹尼尔和他的妻子瑞秋本来就是在回家途中发现这辆被困的车、特意停下施以援手的本地好心人。既然他们熟悉本地情况，丹尼尔完全可以爽快地承诺：他会请拖车把车从雪沟里拖出来，再安安稳稳地停进自家车库里保管，一直等到艾米丽过完圣诞回来取车！在语法上，这里可以亮出一个极其地道的使役结构，后面连用两个并列的过去分词短语表示“让人把车拖出来并且安全保管”，句尾加上时间状语从句：丹尼尔爽快地承诺，会找人把车拖出雪沟，并安安稳稳地停进自家车库，一直保管到她回来。这一句，既没有凭空添出多余人物，又把车子彻底陷住的困境稳稳化解，更在暗中为第二段三天后艾米丽回来取车铺好了严丝合缝的逻辑桥梁。那第三句我们可以这样写：': (883001, 2),
    '然后我们再看我们写的这句话：丹尼尔爽快地承诺，会找人把车拖出雪沟，并安安稳稳地停进自家车库，一直保管到她回来。': (883002, 2),
    '再听后半句的并列过去分词和时间从句，看如何悄无声息地锁定第二段取车。': (883006, 2),
    '句首用现在分词定格透过霜花车窗挥手告别的温柔一瞬，句尾再借伴随状语圆满照应了开篇赶赴多伦多见男友过圣诞的心愿，与第二段开头无缝承接。': (883003, 2),
    '按时间先后顺序一步步拼出来，先用表语前置完全倒装干脆告别暴风雪，再用过去完成时和一般过去时拉出今昔对比，既照应了前文雪夜困途的煎熬，又把时间逻辑理得清清楚楚。': (899201, 11),
    '画面来到全篇最后一句收官，同学们写结尾千万不要每次都套用千篇一律的空洞口号，真正高级的满分收官，是把情感藏进一个令人过目难忘的镜头里！我们回看原文第一段第五句，整场波折正是从大雪越下越大、艾米丽被迫驶离高速公路开始的；而第四段她最怕的，则是整个圣诞假期计划彻底泡汤。那如今告别好心夫妇踏上归程，车轮重新滚回阳光洒落的高速公路，艾米丽抬眼看向车内的后视镜——镜中正是站在雪地路边朝她挥手道别的丹尼尔和瑞秋夫妇！句首以现在分词短语带出重新驶回高速的畅快动感，主句则定格后视镜里那个挥手告别的温暖身影，句尾再用一个极其凝练高级的独立主格结构轻声收束：重新驶回阳光洒落的高速公路，艾米丽从后视镜里望着挥手道别的丹尼尔和瑞秋夫妇，他们悄然无声的善意，温暖守护了她的圣诞节。这一句，彻底跳出了生硬说教的套路模板，把驶离高速与重新驶回高速、假期差点泡汤与圣诞被善意守护双双闭环，用后视镜和独立主格收住画面，留下电影散场般的温暖余韵。那第十句我们可以这样写：': (891589, 9),
    '这句开头已经把第二段的走向大体定住了：先借表语前置完全倒装告别暴风雪，按时间先后用过去完成时写昔日困住她的窄路如今在冬阳下闪闪发光；再借原文分词前置的完全倒装，勾勒出爱车静静地停在车库门外、积雪早已扫净的清爽画面；接着写艾米丽微笑递上自制饼干与手写感谢卡，瑞秋轻声说着只是做了任何人都会做的事并温暖相拥；最后彻底跳出空洞说教的套话，借重新驶回晴日高速、后视镜里挥别夫妇两处画面，再以句尾的独立主格搭配起来，电影感十足，最后收尾，让所有伏笔圆满闭环。': (887101, 9),
    '第二段开头告诉我们，三天后，艾米丽回来取车。同学们想一想，三天前她被困在这里时，天地间还是怎样一番景象呢？我们回看原文第二段第一句，当时白茫茫的暴风雪让人睁不开眼，开车几乎成了不可能的事；紧接着第五句又写她在一段狭窄的路上滑进了雪沟。如今三天过去，她轻松返程取车，如果一开篇就能用环境反差把今昔变化托出来，整段立刻就有了电影感！这里前半句我们可以用极其惊艳的表语前置完全倒装，干脆利落地宣告暴风雪已经彻底消散；后半句写同一条乡间窄路，刚好按照时间发生的先后顺序来选择时态。三天前那条窄路曾把她困在雪夜里，这件事发生在更早之前，所以定语从句里要使用过去完成时。如今三天后她回来，这条窄路在晴朗的冬阳下闪耀着微光，发生在后面，就用一般过去时。这样落笔，连起来就是：当初白茫茫一片、让人睁不开眼的暴风雪早已消散；曾困住她的那条窄路，如今在晴朗的冬阳下闪耀着微光。这一句，既凭表语前置完全倒装和雪后晴阳画面形成强烈的今昔对比，又通过过去完成时与一般过去时的精准对照，展现出扎实的高考语法功底。那第六句我们可以这样写：': (899101, 11),
    '沿着阳光闪耀的小路来到丹尼尔和瑞秋夫妇家门前，艾米丽第一眼看到的会是什么画面呢？同学们还记得第一段第三句的伏笔吗？当时丹尼尔承诺帮她把车拖出雪沟、安稳停进自家车库。那此刻她回来取车，车子不仅完好无损地停在车库门外，细心的夫妇俩肯定早就帮她把车身的积雪清扫得干干净净，随时可以直接开回家！更妙的是，同学们回看原文第三段第二句，原文写艾米丽醒来时，用了一句极为地道漂亮的分词前置完全倒装：“站在车外的是丹尼尔和他的妻子瑞秋”。现在轮到艾米丽归来取车，我们完全可以活学活用同款分词前置完全倒装，精准模拟她由远及近一眼望见爱车的镜头感，句尾再补上清扫积雪和准备启程两个简练短语：丹尼尔和瑞秋夫妇的车库门外，正停着她的那辆车，车身积雪已被清扫得干干净净，随时可以踏上归途。这一笔，既把第一段丹尼尔承诺拖车保管的伏笔稳稳兑现，更用“车身积雪清扫干净”这个无声细节衬出夫妇俩的体贴周到，还把原文的倒装笔法活学活用到了极致。那第七句我们可以这样写：': (899307, 11),
    '停在夫妇俩车库外的正是她的车。在这里，我们直接化用原文“站在车外的是丹尼尔和他的妻子瑞秋”的分词前置完全倒装，精准还原艾米丽一眼望见爱车的欣喜视角。': (891489, 9),
}

# Conservative natural breathing-pause markers on mega-long narration clips (>=180 chars) so pace stays unhurried (~5.15–5.45 cps)
# with ZERO rushing, ZERO breath, and crisp sentence boundary before 这样落笔 (Rule 29). Never add …… on review[0]/[1]!
PER_CLIP_VOICE_INPUT = {
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：三天后，艾米丽回来取车。这一句直接把第一段的脉络倒推出来了——既然三天后艾米丽安心回来取车，说明第一段必须稳稳完成三个层层推进的过渡：先写丹尼尔查手机得知一小时后就有开往多伦多的列车，化解百里归途难题；再写艾米丽攥紧热巧克力杯焦急询问雪沟里的爱车，丹尼尔爽快承诺找人拖出并停进自家车库保管到她回来；最后写夫妇俩不仅开车送站还一直陪到列车进站，艾米丽透过霜花车窗挥手道别，当晚抵达多伦多赶在圣诞前拥抱男友，自然衔接到第二段开头。': (
        ('倒推出来了——既然', '倒推出来了。…… 既然'),
        ('百里归途难题；再写', '百里归途难题。…… 再写'),
        ('保管到她回来；最后写', '保管到她回来。…… 最后写'),
    ),
    '这句开头已经把第二段的走向大体定住了：先借表语前置完全倒装告别暴风雪，按时间先后用过去完成时写昔日困住她的窄路如今在冬阳下闪闪发光；再借原文分词前置的完全倒装，勾勒出爱车静静地停在车库门外、积雪早已扫净的清爽画面；接着写艾米丽微笑递上自制饼干与手写感谢卡，瑞秋轻声说着只是做了任何人都会做的事并温暖相拥；最后彻底跳出空洞说教的套话，借重新驶回晴日高速、后视镜里挥别夫妇两处画面，再以句尾的独立主格搭配起来，电影感十足，最后收尾，让所有伏笔圆满闭环。': (
        ('在冬阳下闪闪发光；再借原文', '在冬阳下闪闪发光。再借原文'),
        ('静静地停在车库门外', '静静的停在车库门外'),
        ('积雪早已扫净的清爽画面；接着写', '积雪早已扫净的清爽画面！接着写'),
        ('温暖相拥；最后彻底', '温暖相拥！最后彻底'),
    ),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：题目第一段开头告诉我们，丹尼尔和瑞秋建议艾米丽改乘火车继续行程。既然提出了乘火车的建议，紧接着第一句千万不要空喊口号，而要立刻给出具体可行的信息，让希望真正落到实处！我们回看原文第四段第一句，艾米丽距离目的地多伦多还有大约一百英里，整个假期计划眼看就要泡汤；而且前面第二段还提到，她在雪沟里手机毫无信号，根本无从查询路线。现在到了镇上的咖啡馆，热心的丹尼尔顺手拿出手机一查，正好有一趟开往多伦多的火车，一小时后就从附近车站发车！这里我们可以用现在分词短语起笔，主句接宾语从句，从句用过去将来时来表达即将发车：丹尼尔查看了一下手机，然后说道：一个小时之后，附近车站就有一趟开往多伦多的火车即将出发。这样落笔，既把改乘火车的建议落到实处，又与前文手机毫无信号、离目的地还有一百英里的困局形成鲜明呼应。那第一句我们可以这样写：': (
        ('落到实处！我们回看原文', '落到实处！…… 我们回看原文'),
        ('从附近车站发车！这里我们可以用', '从附近车站发车！…… 这里我们可以用'),
        ('即将出发。这样落笔，', '即将出发。…… 这样落笔，'),
        ('形成鲜明呼应。那第一句', '形成鲜明呼应。…… 那第一句'),
    ),
    '有了开往多伦多的列车班次，去见男友的难题似乎一下子有了着落——可同学们想一想，艾米丽此刻真的就能彻底安心了吗？当然还不能！我们回看原文第二段第五句，昨晚她的车在窄路上打滑，一头滑进了路边的深沟，第四段又强调车子彻底陷住了。人固然可以改乘火车赶往多伦多，可那辆被丢在冰天雪地里的车到底该怎么办呢？我们要把这份真实的焦虑写出来，而且千万不要干巴巴地写“她很担心”，而是顺手借用原文第四段夫妇俩刚给她买的那杯热巧克力，做一个极具画面感的微动作：她的手指不由得攥紧了手中的热巧克力杯！句首用简洁有力的独立主格来定格这一紧张的细节，主句再接宾语从句和过去分词作后置定语：手指不由得攥紧了手中的热巧克力杯，艾米丽焦急地问道，自己那辆陷在沟里的车该怎么办。这一笔，一方面把原文中的热巧克力杯和陷进雪沟的车两条细节自然织进画面，另一方面顺理成章地引出了丹尼尔接下来的暖心承诺。那第二句我们可以这样写：': (
        ('到底该怎么办呢？我们要把', '到底该怎么办呢？…… 我们要把'),
        ('热巧克力杯！句首用', '热巧克力杯！…… 句首用'),
        ('简洁有力的独立主格来定格这一紧张的细节', '简洁有力的独立主格、来定格这一紧张的细节'),
        ('暖心承诺。那第二句', '暖心承诺。…… 那第二句'),
    ),
    '艾米丽刚刚抛出心头最沉重的顾虑，这一句就必须给出一个让人彻底踏实的解决办法！同学们千万记住续写的一大原则：尽量依靠原文现有的善良人物和真实生活逻辑去解围，不要凭空变出神奇的亲戚或修理厂！我们回看原文第三段第二句，丹尼尔和他的妻子瑞秋本来就是在回家途中发现这辆被困的车、特意停下施以援手的本地好心人。既然他们熟悉本地情况，丹尼尔完全可以爽快地承诺：他会请拖车把车从雪沟里拖出来，再安安稳稳地停进自家车库里保管，一直等到艾米丽过完圣诞回来取车！在语法上，这里可以亮出一个极其地道的使役结构，后面连用两个并列的过去分词短语表示“让人把车拖出来并且安全保管”，句尾加上时间状语从句：丹尼尔爽快地承诺，会找人把车拖出雪沟，并安安稳稳地停进自家车库，一直保管到她回来。这一句，既没有凭空添出多余人物，又把车子彻底陷住的困境稳稳化解，更在暗中为第二段三天后艾米丽回来取车铺好了严丝合缝的逻辑桥梁。那第三句我们可以这样写：': (
        ('本地好心人。既然他们', '本地好心人。…… 既然他们'),
        ('回来取车！在语法上，', '回来取车！…… 在语法上，'),
        ('回来取车铺好了', '回来取车，铺好了'),
        ('逻辑桥梁。那第三句', '逻辑桥梁。…… 那第三句'),
    ),
    '后顾之忧彻底解决，距离火车发车只剩不到一小时，外头依旧风雪漫天，艾米丽肯定不可能独自扛着行李走去车站！我们回看原文第四段第一句，在咖啡馆里，丹尼尔和瑞秋夫妇特意给她买了热巧克力，还耐心倾听她的苦衷，足见这对夫妇是真正心细、会把好事做到底的人。那接下来送站这一幕，我们用什么句式才能把这份周到写得格外有分量呢？可以在句首亮出一个高考阅卷老师十分青睐的部分倒装结构——不仅开车送她到了车站，而且一直陪着她等在站台上，直到她要乘的火车缓缓进站！于是我们可以这样组织：丹尼尔和瑞秋夫妇不仅开车送她赶到车站，还一直陪在站台上，直到她要乘的火车缓缓进站。这一笔，不靠空洞的形容词夸赞他们有多善良，只凭驱车护送与站台守候两个具体动作，就把这对夫妇的细心周到刻画得格外动人。那第四句我们可以这样写：': (
        ('做到底的人。那接下来', '做到底的人。…… 那接下来'),
        ('缓缓进站！于是我们可以', '缓缓进站！…… 于是我们可以'),
        ('格外动人。那第四句', '格外动人。…… 那第四句'),
    ),
    '丹尼尔和瑞秋夫妇一直守到火车进站，接下来我们就要思考，第一段最后一句该怎样收尾，才能最自然顺畅地承接第二段。我们先看一下题目已经给出的第二段开头：三天后，艾米丽回来取车。既然第二段一开篇就是三天后返程取车，那么第一段收尾时，就必须把她顺利赶上圣诞这一段交代圆满，同时千万别提前写她返程的事情！我们回看原文第一段第一句，艾米丽十二月二十三日动身，满心期待的就是赶到多伦多和男朋友一起过圣诞。那这一句我们可以用画面感极强的首尾双分词来构图：先写她透过结满霜花的车窗向夫妇俩挥手道别，主句写她当晚便顺利抵达多伦多，句尾再配一个现在分词作伴随状语，赶在圣诞节前夕紧紧拥抱了男友！这样一来，全句就是：透过结满霜花的车窗挥手道别，艾米丽当晚便抵达了多伦多，赶在圣诞节前夕紧紧拥抱了男友。这一笔，既把原文第一段满心盼望赶赴多伦多见男友过圣诞的心愿彻底圆满落地，又给接下来的三天假期留出自然留白，与第二段开头衔接得天衣无缝。那第五句我们可以这样写：': (
        ('返程的事情！我们回看原文', '返程的事情！…… 我们回看原文'),
        ('紧紧拥抱了男友！这样一来', '紧紧拥抱了男友！…… 这样一来'),
        ('天衣无缝。那第五句', '天衣无缝。…… 那第五句'),
    ),
    '第二段开头告诉我们，三天后，艾米丽回来取车。同学们想一想，三天前她被困在这里时，天地间还是怎样一番景象呢？我们回看原文第二段第一句，当时白茫茫的暴风雪让人睁不开眼，开车几乎成了不可能的事；紧接着第五句又写她在一段狭窄的路上滑进了雪沟。如今三天过去，她轻松返程取车，如果一开篇就能用环境反差把今昔变化托出来，整段立刻就有了电影感！这里前半句我们可以用极其惊艳的表语前置完全倒装，干脆利落地宣告暴风雪已经彻底消散；后半句写同一条乡间窄路，刚好按照时间发生的先后顺序来选择时态。三天前那条窄路曾把她困在雪夜里，这件事发生在更早之前，所以定语从句里要使用过去完成时。如今三天后她回来，这条窄路在晴朗的冬阳下闪耀着微光，发生在后面，就用一般过去时。这样落笔，连起来就是：当初白茫茫一片、让人睁不开眼的暴风雪早已消散；曾困住她的那条窄路，如今在晴朗的冬阳下闪耀着微光。这一句，既凭表语前置完全倒装和雪后晴阳画面形成强烈的今昔对比，又通过过去完成时与一般过去时的精准对照，展现出扎实的高考语法功底。那第六句我们可以这样写：': (
        ('电影感！这里前半句', '电影感！…… 这里前半句'),
        ('就用一般过去时。这样落笔，', '就用一般过去时。…… 这样落笔，'),
        ('倒装', '道装'),
    ),
    '沿着阳光闪耀的小路来到丹尼尔和瑞秋夫妇家门前，艾米丽第一眼看到的会是什么画面呢？同学们还记得第一段第三句的伏笔吗？当时丹尼尔承诺帮她把车拖出雪沟、安稳停进自家车库。那此刻她回来取车，车子不仅完好无损地停在车库门外，细心的夫妇俩肯定早就帮她把车身的积雪清扫得干干净净，随时可以直接开回家！更妙的是，同学们回看原文第三段第二句，原文写艾米丽醒来时，用了一句极为地道漂亮的分词前置完全倒装：“站在车外的是丹尼尔和他的妻子瑞秋”。现在轮到艾米丽归来取车，我们完全可以活学活用同款分词前置完全倒装，精准模拟她由远及近一眼望见爱车的镜头感，句尾再补上清扫积雪和准备启程两个简练短语：丹尼尔和瑞秋夫妇的车库门外，正停着她的那辆车，车身积雪已被清扫得干干净净，随时可以踏上归途。这一笔，既把第一段丹尼尔承诺拖车保管的伏笔稳稳兑现，更用“车身积雪清扫干净”这个无声细节衬出夫妇俩的体贴周到，还把原文的倒装笔法活学活用到了极致。那第七句我们可以这样写：': (
        ('开回家！更妙的是', '开回家！…… 更妙的是'),
        ('倒装', '道装'),
    ),
    '看到爱车不仅毫发无损，还被细心清扫得一尘不染，艾米丽心里一定涌起满满的暖意！这时候，同学们写“道谢”千万不要生硬地塞上一大笔钱，因为善良的好心人往往不会图回报；我们回看原文第四段第一句，雪夜清晨夫妇俩为素昧平生的她端上的，正是一杯朴实却暖心的热巧克力。所以艾米丽过完圣诞回来取车，最真实动人、又带着圣诞生活气息的回礼，莫过于亲手带上一盒自制饼干和一张手写感谢卡！这里我们使用简短传神的现在分词短语烘托出温暖的气氛，再由主句利落地表达出这份质朴的心意：艾米丽露出了温暖的笑容，向丹尼尔和瑞秋夫妇递上一盒自制饼干和一张手写感谢卡。这一笔，呼应了雪夜清晨那杯朴素却滚烫的热巧克力，一盒自制饼干加一张手写感谢卡，既有圣诞假期的真实烟火气，又把发自心底的谢意表达得真挚得体。那第八句我们可以这样写：': (
        ('热巧克力。所以艾米丽', '热巧克力。…… 所以艾米丽'),
        ('手写感谢卡！这里我们使用', '手写感谢卡！…… 这里我们使用'),
        ('真挚得体。那第八句', '真挚得体。…… 那第八句'),
    ),
    '接过散发着节日香气的自制饼干和手写卡片，瑞秋会说些什么、做些什么呢？同学们一定要贴合原文中已经立住的人物性格！我们回看原文第三段第四句，雪夜初遇时，原文特意点出“瑞秋的语气里满是真诚的暖意”。像这样发自本心去帮助陌生人的夫妇，听到感谢时绝不会居功自傲，而会像邻家长辈一样轻声笑着说：我们只是做了任何人都会做的事！说完，再自然地伸出双臂，把眼前这个年轻姑娘揽进一个温暖的怀抱。这里直接引语里套用一个简洁地道的宾语从句，句尾搭配现在分词短语作伴随状语：我们只是做了任何人都会做的事，瑞秋轻声说道，一把将艾米丽揽进一个温暖的怀抱。这一句，用极度克制朴实的直接引语配上一个真挚的拥抱，与前文瑞秋语气里真诚的暖意遥相呼应，没有半句说教却格外直击人心。那第九句我们可以这样写：': (
        ('都会做的事！说完', '都会做的事！…… 说完'),
        ('直击人心。那第九句', '直击人心。…… 那第九句'),
    ),
    '画面来到全篇最后一句收官，同学们写结尾千万不要每次都套用千篇一律的空洞口号，真正高级的满分收官，是把情感藏进一个令人过目难忘的镜头里！我们回看原文第一段第五句，整场波折正是从大雪越下越大、艾米丽被迫驶离高速公路开始的；而第四段她最怕的，则是整个圣诞假期计划彻底泡汤。那如今告别好心夫妇踏上归程，车轮重新滚回阳光洒落的高速公路，艾米丽抬眼看向车内的后视镜——镜中正是站在雪地路边朝她挥手道别的丹尼尔和瑞秋夫妇！句首以现在分词短语带出重新驶回高速的畅快动感，主句则定格后视镜里那个挥手告别的温暖身影，句尾再用一个极其凝练高级的独立主格结构轻声收束：重新驶回阳光洒落的高速公路，艾米丽从后视镜里望着挥手道别的丹尼尔和瑞秋夫妇，他们悄然无声的善意，温暖守护了她的圣诞节。这一句，彻底跳出了生硬说教的套路模板，把驶离高速与重新驶回高速、假期差点泡汤与圣诞被善意守护双双闭环，用后视镜和独立主格收住画面，留下电影散场般的温暖余韵。那第十句我们可以这样写：': (
        ('彻底泡汤。那如今', '彻底泡汤。…… 那如今'),
        ('她的圣诞节。这一句，', '她的圣诞节。…… 这一句，'),
    ),
    '句首用现在分词定格透过霜花车窗挥手告别的温柔一瞬，句尾再借伴随状语圆满照应了开篇赶赴多伦多见男友过圣诞的心愿，与第二段开头无缝承接。': (
        ('多伦多见男友', '多伦多、见男友'),
    ),
    '按时间先后顺序一步步拼出来，先用表语前置完全倒装干脆告别暴风雪，再用过去完成时和一般过去时拉出今昔对比，既照应了前文雪夜困途的煎熬，又把时间逻辑理得清清楚楚。': (
        ('前文雪夜困途的煎熬', '前文、雪夜困途的煎熬'),
        ('倒装', '道装'),
    ),
    '手指紧紧攥住了手中的马克杯。在这里，我们仅仅用简单的五个词就构成了凝练的独立主格结构，顺手融入原文中艾米丽拿热巧克力杯的细节，让焦虑变得具有画面感。': (
        ('艾米丽拿热巧克力杯的细节', '艾米丽拿、热巧克力杯的细节'),
        ('让焦虑变得具有画面感', '让焦虑变的具有画面感'),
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
    '第一段': '第一段 · 暖茶定计，雪夜援手护归途',
    '第二段': '第二段 · 晴阳取车，后视镜里映温情',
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
    """Strictly verify via Whisper + acoustic metrics: zero dropped/clipped tails, zero split words, steady opening."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs_iter, _ = model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False, word_timestamps=True,
        initial_prompt='二零二六年新课标一卷、读后续写、雪夜被困、艾米丽、丹尼尔、瑞秋、丹尼尔和瑞秋夫妇、底特律、密歇根州、多伦多、加拿大小镇、暴风雪、高速公路、雪沟、热巧克力、热巧克力杯、马克杯、火车、附近车站、车库、拖车、站台、结满霜花的车窗、男朋友、圣诞节、晴朗冬阳、窄路、积雪、自制饼干、手写感谢卡、后视镜、独立主格结构、现在分词短语、过去分词前置完全倒装、表语前置完全倒装、部分倒装、高级倒装、使役结构、宾语从句、时间状语从句、伴随状语、来选择时态、过去完成时、过去将来时、一般过去时、在此之前、这样落笔、清清楚楚、余味悠长、首尾闭环、严丝合缝、题目已经给出的第二段开头、地道表达。',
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
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('试一试', '拼完整', '过去完成时', '一般过去时', '伴随状语', '部分倒装', '完全倒装', '余味悠长'))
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
        res = check_span('现在分词短语', r'现在分[词次此]短[语与雨]', 0.16, 85, (0.70, 1.95))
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

    if '一般过去时。这样落笔' in expected_text:
        res_g = check_span('一般过去时', r'一般过去[时是十实]', 0.05, 85, (0.50, 1.65))
        res_z = check_span('这样落笔', r'[这着][样让][落洛乐][笔比必]', 0.05, 320, (0.50, 1.45))
        if res_g is not None and res_z is not None:
            t_win0 = char_spans[max(res_g[0], res_g[1] - 2)][1]
            t_win1 = char_spans[min(res_z[1] - 1, res_z[0] + 1)][2]
            pause_val = _max_valley_ms(samples, sr, t_win0, t_win1, ref_db, -28.0)
            cadence_info['这样落笔']['pause_window_valley_ms'] = pause_val
            if pause_val < 150:
                cadence_ok = False

    if '来选择时态' in expected_text:
        check_span('来选择时态', r'来选[择则][时实十是食石识][态太台泰胎]', 0.04, 70, (0.55, 1.55))

    # Rule 20: zero-prompt 1-second acoustic slice blind-test for 重逢 (chóng féng, reject cóng/zhòng!)
    if '重逢' in expected_text:
        cf_matches = list(re.finditer(r'[重虫从充][逢冯风峰丰奉凤]', heard_str))
        if not cf_matches:
            cadence_ok = False
            cadence_info['重逢'] = 'NOT_MATCHED'
        else:
            for idx_cf, m_cf in enumerate(cf_matches):
                s_i, e_i = m_cf.start(), m_cf.end()
                t0_cf = max(0.0, char_spans[s_i][1] - 0.35)
                t1_cf = min(len(samples) / sr, char_spans[e_i - 1][2] + 0.35)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.02, char_spans[e_i - 1][2] - 0.02, ref_db, -32.0)
                sl_cf = audio_16k[int(t0_cf * 16000):int(t1_cf * 16000)]
                cf_segs, _ = model.transcribe(sl_cf, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
                cf_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in cf_segs)))))
                cf_py = [p.lower() for p in lazy_pinyin(cf_zh, style=Style.NORMAL)]
                cadence_info[f'重逢#{idx_cf+1}'] = {'valley_ms': val_ms, 'unbiased_zh': cf_zh, 'unbiased_py': cf_py}
                has_bad_flat = any(p in ('cong', 'zong', 'song') for p in cf_py)
                has_cf = any(cf_py[i] in ('chong', 'zhong') and cf_py[i + 1] == 'feng' for i in range(len(cf_py) - 1))
                if val_ms > 115 or has_bad_flat or not has_cf:
                    cadence_ok = False

    # Natural 倒装 cadence gate (部分倒装 / 完全倒装 / 高级倒装 — zero split pause!)
    for dz_label, dz_pat in (
        ('部分倒装', r'部分[倒道到导盗岛][装庄状撞妆桩]'),
        ('完全倒装', r'完全[倒道到导盗岛][装庄状撞妆桩]'),
        ('高级倒装', r'高级[倒道到导盗岛][装庄状撞妆桩]'),
    ):
        if dz_label in expected_text:
            dz_matches = list(re.finditer(dz_pat, heard_str))
            if not dz_matches:
                cadence_ok = False
                cadence_info[dz_label] = 'NOT_MATCHED'
            else:
                for idx_dz, m_dz in enumerate(dz_matches):
                    s_i, e_i = m_dz.start(), m_dz.end()
                    gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                    mg = max(gaps) if gaps else 0.0
                    dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                    val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                    cadence_info[f'{dz_label}#{idx_dz+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
                    if mg > 0.16 or val_ms > 82 or not (0.45 <= dur <= 1.45):
                        cadence_ok = False

    if '余味悠长' in expected_text:
        res = check_span('余味悠长', r'[余于予鱼愚][味位为未][悠优幽忧][长常]', 0.04, 120, (0.55, 1.55))
        if res is not None:
            s_i, e_i = res
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.3, char_spans[s_i][1]))
            end_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_f0) >= 6 and len(end_f0) >= 5:
                er = round(float(np.median(end_f0) / np.median(base_f0)), 3)
                cadence_info['余味悠长']['end_f0_ratio'] = er
                if er > 1.10:
                    cadence_ok = False

    if '既温柔地回扣了' in expected_text:
        res_wr = check_span('既温柔地回扣了', r'既温柔[地的]回[扣口]了', 0.24, 360, (0.70, 2.30))
        if res_wr is not None:
            s_wr, e_wr = res_wr
            t0_wr = max(0.0, char_spans[s_wr][1] - 0.25)
            t1_wr = min(len(samples) / sr, char_spans[e_wr - 1][2] + 0.25)
            sl_wr = audio_16k[int(t0_wr * 16000):int(t1_wr * 16000)]
            wr_segs, _ = model.transcribe(sl_wr, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            wr_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in wr_segs)))))
            wr_py = [p.lower() for p in lazy_pinyin(wr_zh, style=Style.NORMAL)]
            cadence_info['既温柔地回扣了']['unbiased_zh'] = wr_zh
            cadence_info['既温柔地回扣了']['unbiased_py'] = wr_py
            if not any(wr_py[i] == 'wen' and wr_py[i + 1] == 'rou' for i in range(len(wr_py) - 1)):
                cadence_ok = False

    if '自家车库' in expected_text:
        check_span('自家车库', r'自[家加佳]车库', 0.05, 70, (0.45, 1.35))
    if '多伦多见男友' in expected_text:
        check_span('多伦多', r'多伦多', 0.04, 60, (0.35, 1.10))
    if '雪夜困途' in expected_text:
        check_span('雪夜困途', r'[雪血][夜液业叶页]困[途图徒]', 0.04, 85, (0.42, 1.35))
    if '句尾的独立主格' in expected_text:
        check_span('独立主格', r'独立主格', 0.16, 78, (0.42, 1.35))
    if '时间从句' in expected_text:
        check_span('时间从句', r'时间[从丛][句具剧]', 0.04, 65, (0.45, 1.30))
    if '施以援手' in expected_text:
        check_span('施以援手', r'[施失师时][以已][援元原圆][手首]', 0.05, 75, (0.45, 1.35))
    if '完全陌生的道路' in expected_text:
        check_span('完全陌生的', r'完全陌生的', 0.04, 55, (0.55, 1.35))
        res_mo = check_span('陌生的', r'陌生的', 0.03, 45, (0.34, 0.95))
        if res_mo is not None:
            s_mo, e_mo = res_mo
            mo_t0, mo_t1 = char_spans[s_mo][1], char_spans[e_mo - 1][2]
            mo_sl = samples[int(mo_t0 * sr):int(mo_t1 * sr)]
            clip_rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2) + 1e-18))
            mo_rms = float(np.sqrt(np.mean(mo_sl.astype(np.float64) ** 2) + 1e-18)) if len(mo_sl) else 0.0
            mo_f0 = _voiced_f0s(samples, sr, mo_t0, mo_t1)
            mo_f0_med = float(np.median(mo_f0)) if len(mo_f0) >= 3 else 0.0
            cadence_info['陌生的']['rms_ratio'] = round(mo_rms / clip_rms, 3)
            cadence_info['陌生的']['f0_med'] = round(mo_f0_med, 1)
            if mo_rms < clip_rms * 0.94 or (mo_f0_med > 168.0):
                cadence_ok = False
    if '在写这句话之前' in expected_text:
        res_zq = check_span('之前', r'之前', 0.04, 72, (0.22, 0.90))
        if res_zq is not None:
            s_zq, e_zq = res_zq
            zq_f0 = _voiced_f0s(samples, sr, char_spans[s_zq][1], char_spans[e_zq - 1][2])
            if len(zq_f0) >= 4:
                zq_p90 = float(np.percentile(zq_f0, 90))
                cadence_info['之前']['f0_p90'] = round(zq_p90, 1)
                if zq_p90 > 205.0:
                    cadence_ok = False
    if '定格这一紧张的细节' in expected_text:
        check_span('格这', r'格[这着]', 0.02, 32, (0.18, 0.72))
        check_span('定格这', r'定格[这着]', 0.04, 68, (0.30, 1.05))
        check_span('定格这一紧张的细节', r'定格[这着]一紧张的细节', 0.05, 88, (1.05, 2.75))
    if '艾米丽拿热巧克力杯的细节' in expected_text:
        check_span('热巧', r'热巧', 0.03, 55, (0.20, 0.72))
    if '现在分词短语起笔' in expected_text:
        check_span('现在分词短语', r'现在分词短语', 0.04, 78, (0.70, 2.05))
    if '静静地停在车库门外' in expected_text:
        check_span('勾勒出爱车', r'勾[勒乐了]出爱车', 0.16, 82, (0.52, 1.70))
        check_span('静静地停在车库门外', r'静静[地的]停在车库门外', 0.16, 85, (0.95, 2.65))
    def _check_dao_4th_tone(label_key, char_idx):
        nonlocal cadence_ok
        if char_idx < 0 or char_idx >= len(char_spans):
            return
        t0_d, t1_d = char_spans[char_idx][1], char_spans[char_idx][2]
        f0_d = _voiced_f0s(samples, sr, max(0.0, t0_d - 0.01), min(len(samples) / sr, t1_d + 0.01))
        if len(f0_d) >= 4:
            d_min = round(float(np.min(f0_d)), 1)
            d_med = round(float(np.median(f0_d)), 1)
            d_p75 = round(float(np.percentile(f0_d, 75)), 1)
            d_start = round(float(np.median(f0_d[:max(2, len(f0_d) // 3)])), 1)
            d_end = round(float(np.median(f0_d[-max(2, len(f0_d) // 3):])), 1)
            info = {'min': d_min, 'med': d_med, 'p75': d_p75, 'start': d_start, 'end': d_end}
            cadence_info[label_key]['dao_f0'] = info
            # Only apply legacy F0 floor reject when raw 倒装 was fed; when private input uses 道装, 道 is strictly 4th-tone dào!
            if '道装' not in _expected_voice_input(expected_text):
                if d_p75 < 115.0 or d_med < 110.0 or d_end > d_start + 8.0:
                    cadence_info[label_key]['dao_tone_reject'] = True
                    cadence_ok = False

    def _check_all_phrase(label, pat, exp_count, max_gap_lim, valley_lim, dur_rng, dao_offset):
        nonlocal cadence_ok
        hits = list(re.finditer(pat, heard_str))
        if len(hits) < exp_count:
            cadence_ok = False
            cadence_info[label] = f'COUNT_MISMATCH({len(hits)}/{exp_count})'
            return
        for idx_h, mh in enumerate(hits):
            s_i, e_i = mh.start(), mh.end()
            gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
            mg = max(gaps) if gaps else 0.0
            dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
            val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
            key_h = f'{label}_{idx_h}'
            cadence_info[key_h] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
            if mg > max_gap_lim or val_ms > valley_lim or not (dur_rng[0] <= dur <= dur_rng[1]):
                cadence_ok = False
            if dao_offset is not None:
                _check_dao_4th_tone(key_h, s_i + dao_offset)

    if '表语前置完全倒装' in expected_text:
        _check_all_phrase('表语前置完全倒装', r'[表标][语与雨羽于玉遇][前钱潜][置至制质志治知之直]完全[倒道到导盗岛][装庄状撞妆桩]', expected_text.count('表语前置完全倒装'), 0.16, 56, (1.05, 2.35), 6)
    if '分词前置完全倒装' in expected_text:
        _check_all_phrase('分词前置完全倒装', r'分[词次此]前置完全[倒道到导盗岛][装庄状撞妆桩]', expected_text.count('分词前置完全倒装'), 0.18, 58, (1.05, 2.35), 6)
    if '分词前置的完全倒装' in expected_text:
        _check_all_phrase('分词前置的完全倒装', r'分[词次此]前置[的地]完全[倒道到导盗岛][装庄状撞妆桩]', expected_text.count('分词前置的完全倒装'), 0.24, 72, (1.15, 2.55), 7)
    if '完全倒装' in expected_text:
        _check_all_phrase('完全倒装', r'完全[倒道到导盗岛][装庄状撞妆桩]', expected_text.count('完全倒装'), 0.12, 38, (0.48, 1.25), 2)
    if '倒装笔法' in expected_text:
        _check_all_phrase('倒装笔法', r'[倒道到导盗岛][装庄状撞妆桩][笔比必臂]法', expected_text.count('倒装笔法'), 0.12, 38, (0.48, 1.30), 0)
    if '那第十句我们可以这样写' in expected_text:
        check_span('那第', r'[那哪]第', 0.16, 52, (0.14, 0.68))
        check_span('那第十句我们可以这样写', r'[那哪]第十句我们可以这样写', 0.16, 72, (1.15, 2.65))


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
    """Download reusable recordings from previous runs (shared closing lines + prior snow-night-remake shards)."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {}
    pinned[50254480663] = 'poppy-new-friend-'
    pinned[50223581338] = 'pumpkin-halloween-'
    pinned[50339090332] = 'snow-night-remake-'
    pinned[50356232390] = 'snow-night-remake-'
    pinned[50366656318] = 'snow-night-remake-'
    pinned[50424974935] = 'snow-night-remake-'
    pinned[50429540430] = 'snow-night-remake-'
    pinned[50441084928] = 'snow-night-remake-'
    pinned[50452572611] = 'snow-night-remake-'
    pinned[50459786552] = 'snow-night-remake-'
    pinned[50503608617] = 'snow-night-remake-'
    pinned[50511200271] = 'snow-night-remake-'
    pinned[50518553168] = 'snow-night-remake-'
    pinned[50555185682] = 'snow-night-remake-'
    pinned[50561428268] = 'snow-night-remake-'
    pinned[50583684395] = 'snow-night-remake-'
    try:
        runs = api('workflows/gaokao-snow-night-remake-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'snow-night-remake-'
    except Exception as exc:
        print('No prior snow-night-remake runs yet:', exc, flush=True)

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
        # PERMANENT RULE 31: 100% of ZH clips run on Golden-Middle Warm Human Engine v4 (`prompt` = real user lecture voice!)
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
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (861001 if t.startswith('今天我们来看') else (int(k[:6], 16) + 86001))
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
            # Opening anti-刺啦 waveform discontinuity/static-click gate (0.00-0.65s: blocks S10_ev 0.16s max_dx=1.11/d2x=1.29 crackle!)
            open_seg = x[:min(len(x), int(0.65 * sr))]
            max_dx = float(np.max(np.abs(np.diff(open_seg)))) if len(open_seg) > 4 else 0.0
            max_d2x = float(np.max(np.abs(np.diff(open_seg, n=2)))) if len(open_seg) > 4 else 0.0
            if max_dx > 0.78 or max_d2x > 0.98:
                last_reason = f'opening_crackle_click(max_dx={max_dx:.3f},max_d2x={max_d2x:.3f})'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            # GOLDEN-MIDDLE WARM HUMAN ENGINE (v4): rich 抑扬顿挫 + unhurried natural pace + moderate anti-falsetto (ZERO robot, ZERO 夹子音!)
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
                if '静静地停在车库门外' in t:
                    mid_f0 = _voiced_f0s(x, sr, dur_s * 0.42, dur_s * 0.80)
                    if len(mid_f0) >= 12:
                        m_med = float(np.median(mid_f0))
                        m_iqr = float(np.percentile(mid_f0, 75) - np.percentile(mid_f0, 25))
                        m_span = float(np.percentile(mid_f0, 90) - np.percentile(mid_f0, 10))
                        if f0_med < 121.0 or f0_iqr < 32.0 or m_med < 119.0 or m_iqr < 33.0 or m_span < 64.0:
                            last_reason = f'flat_given1_mid(med={f0_med:.1f},iqr={f0_iqr:.1f},m_med={m_med:.1f},m_iqr={m_iqr:.1f},m_span={m_span:.1f})'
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
            target_iqr = 38.0 if '静静地停在车库门外' in t else 32.0
            mo_bonus = 0.0
            if '完全陌生的道路' in t:
                mo_info = detail.get('cadence', {}).get('陌生的', {})
                mo_bonus = abs(mo_info.get('rms_ratio', 1.0) - 1.12) * 14.0
            dao_bonus = 0.0
            for ck, cv in detail.get('cadence', {}).items():
                if isinstance(cv, dict) and 'dao_f0' in cv:
                    df = cv['dao_f0']
                    drop = df['start'] - df['end']
                    if drop < 6.0:
                        dao_bonus += (6.0 - drop) * 0.6
                    if df['p75'] < 130.0:
                        dao_bonus += (130.0 - df['p75']) * 0.4
                    dao_bonus += cv.get('valley_ms', 0) * 0.08
            w_score = (
                abs(dur_s - target_warm_dur) * 3.0
                + abs(f0_iqr - target_iqr) * 1.1
                + abs(f0_med - 132.0) * 0.55
                + max(0.0, win_max_p75 - 176.0) * 0.9
                + len(removed) * 0.6
                + mo_bonus
                + dao_bonus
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
    doc.add_heading('雪夜被困 · 同步逐字稿（2026 新课标Ⅰ卷 · 120分重制版）', level=0)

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
    mp4 = work / '01-snow-night-remake-full.mp4'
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
    docx_path = work / '03-snow-night-remake-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x01_remake',
        title='雪夜被困（重制版）',
        paper='2026年 新课标Ⅰ卷',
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
        series_edition='snow-night-remake-v6g-4k-gold',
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
