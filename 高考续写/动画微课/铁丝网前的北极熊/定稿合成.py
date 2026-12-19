"""Synthesize, ASR-verify (100% Golden-Middle Warm Human Engine v4 + zero-breath/anti-falsetto/anti-robot), mix, verify, and export Episode 17 (2020 Zhejiang July - 铁丝网前的北极熊)."""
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

# Shared closing lines approved & cached across Ep 1–16 (all recorded with user's warm lecture voice `prompt`)
SHARED_SERIES_CLOSING = {
    '我们在写读后续写时，可以先看一下第二段开头，它会暗示我们故事走向怎样的结局；再盘点一下原文给我们的所有条件和现有人物，思考如何依靠这些现有条件去解决文章留下的问题，让前后形成一个完整的逻辑闭环，这是写读后续写最根本的一个思考维度。',
    '好，以上就是这篇续写的所有内容，希望你能有所收获，我们下一篇再见。',
}

# PERMANENT RULE 31 (Golden-Middle Warm Human Engine v4):
# 100% of Episode 17 ZH clips clone the user's REAL warm lecture voice (`用户本人_2.json` / `prompt`),
# NEVER deadpan `STEADY_OPENING_REF`, with natural unhurried pacing (5.15–5.45 cps), rich 抑扬顿挫,
# moderate anti-falsetto, and strict ZERO breath!
STEADY_BARITONE_CLIPS = set()

# Ep 17 v2 Lively Expressive Teacher Clips (10 ear-audited GOLD clips from Run 50200603817 — byte-for-byte reused!)
LIVELY_TEACHER_CLIPS = {
    '今天我们来看二零二零年浙江卷七月的读后续写，我们先来回顾一下原题的剧情。',
    '那年秋天，我和妻子艾莉怀着唯一的心愿，就是去拍摄北极熊。我们住在了加拿大马尼托巴省丘吉尔镇外的一处科考营地，这里素有“世界北极熊之都”的美称。',
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：题目第一段开头告诉我们，几分钟后，那头北极熊又折返回了我们的营地。那它重新现身的时候，外貌和气势上应该有哪些最贴合前文的细节呢？千万不要泛泛地说“它看起来很生气”，我们要把前文埋下的细节稳稳地接住！我们回看原文第七段第五句，刚才北极熊被胡椒喷雾喷中了眼睛，伴着一声愤怒的吼叫，跑向湖边去清洗眼睛。既然刚从冰冷的湖水里洗完眼睛回来，它眼眶肯定还是火辣辣地发红，浑身厚实的白毛也一定还在往下滴着湖水！而且这一次被彻底激怒，它一定比刚才还要更加凶猛！这里我们可以用非常凝练的独立主格结构来定格画面：双眼通红、毛发还滴着湖水，它径直猛冲了回来，比刚才更加凶猛。这样落笔，既严丝合缝地承接了前文湖边洗眼的细节，又把这头大熊恼羞成怒的凶猛气势刻画得极具压迫感。那第一句我们可以这样写：',
    '双眼发红，毛发从湖水里滴着水。在这里，我们使用非常凝练的独立主格结构来进行开篇，不用多余的连词，一下子就把胡椒喷雾刺眼和湖边洗眼这两个前文细节稳稳接住了。',
    '句首亮出简洁有力的独立主格结构，精准地承接了前文胡椒喷雾刺眼和湖边洗眼的细节，紧接着，以爆发力十足的动词叠加比较级，瞬间将危机降临的压迫感急剧拉满。',
    '手里的最后一件防身工具竟然用空了，面对近在咫尺的庞然大物，我和艾莉最真实、最本能的反应是什么呢？首先，故事里始终是我和妻子艾莉并肩在一起，千万不能把艾莉写丢了！危急时刻，丈夫最下意识的动作一定是紧紧拉着艾莉往后退！与此同时，我们回看原文第七段第一句，刚才我和艾莉心里就满是恐惧，生怕这圈铁丝网经受不住这头北极熊再折腾三十分钟。此刻，我们最担心的事情终于发生了——就在我们心跳狂飙着往后退的瞬间，那根摇摇欲坠的木桩，在北极熊沉重的身躯压迫下，发出一声清脆的巨响裂开了！这里我们可以把动作、心理和声音放进同一个极具电影感的句子里：我一把拉着艾莉往后退，只觉得心跳骤然加速，就在这时，木桩在它的重压下发出一声巨响裂开了。这一句，既有丈夫下意识护住妻子的温暖细节，又用心跳声与木桩裂响交织，精准印证了前文生怕围栏撑不住的伏笔。那第四句我们可以这样写：',
    '木桩已经发出一声巨响裂开了，接下来我们必须仔细琢磨，第一段最后一句到底怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：就在那一刻，救援直升机赶到了。同学们一定要注意这个黄金衔接技巧：既然第二段开头说“就在那一刻，救援直升机赶到了”，那么第一段最后一句，就绝对不要抢先写出“直升机”这三个字，否则就会和第二段开头撞车、抢戏！所以这里我们需要做的，是先写出围栏彻底危在旦夕的“那一刻”——北极熊已经把硕大的脑袋挤进了越来越宽的缺口！紧接着，呼应原文第六段第二句已经在路上的救援直升机，用听觉来打头阵：突然，一阵雷鸣般的巨大轰鸣声震动了秋日的天空！未见其形、先闻其声！于是我们可以这样收尾：就在北极熊把脑袋挤进越裂越大的缺口时，一阵突如其来的轰鸣，如惊雷般震动了秋日的天空。这一笔，把生死一线的紧张感拉到最高点，又用未见其形、先闻其声的雷鸣轰响，与第二段开篇衔接得天衣无缝。那第五句我们可以这样写：',
    '直升机低空俯冲，卷起狂风和震耳欲聋的轰鸣之后，铁丝网前的那头北极熊会立刻有什么反应呢？前面它刚把脑袋挤进围栏的缺口，头顶便骤然传来旋翼桨叶的震耳轰鸣，哪怕再饥饿凶猛，我们回看原文第三段第一句，它终究还是一头原本在附近湖里玩耍的年轻雄性北极熊，面对这种铺天盖地的声势，本能的反应一定是大吃一惊、迅速撤离！而且它的逃跑方向也不要凭空编造，顺着原文反复出现的地理坐标，让它退离铁丝网后转身朝附近的湖边狂奔而去，前后的空间感就彻底打通了！这里我们可以用过去分词短语作原因状语，主句紧跟高考阅卷老师非常欣赏的三连动结构：被轰鸣的螺旋桨吓了一跳，那头北极熊僵在原地，退出铁丝网，转身朝湖边狂奔而去。这一句，用极其干脆的动作链定格了危机解除的全过程，同时精准呼应了前文附近湖泊的空间坐标，画面一气呵成。那第七句我们可以这样写：',
}

# Ep 17 v3 ZERO-POLARIZATION NATURAL BARITONE v6 (ONLY the exact 4 remaining/upgraded clips!)
NATURAL_BARITONE_V6_CLIPS = {
    '怒气冲冲地冲回营地之后，这头更加凶猛的北极熊会对围栏做出什么举动呢？同学们写动作场面时，一定要讲究层次递进。我们回看原文第四段第三句，之前它只是用后腿直立起来，推搡着围栏的木桩；第五段又提到它挥舞着巨大的熊掌，企图把铁丝网撕开。那这一回彻底发怒回来，动作力度必须全面升级！不能再只是轻轻地推搡，而要用力气十足的动词来写它挥动巨大的熊掌狠狠猛砸一根木桩，一直砸到绷紧的铁丝发出声响、开始绷断！这里前面先使用现在分词短语描绘出了直立起身的动作，后面再以时间状语从句，顺势带出铁丝崩断的结果：它后腿直立起身，挥动巨大的熊掌猛砸一根木桩，直到铁丝开始绷断。这一句，既精准呼应了前文后腿直立、木桩和巨大熊掌三个细节，又把围栏从摇晃推进到铁丝崩断，节奏步步紧逼。那第二句我们可以这样写：',
    '眼看着铁丝已经开始绷断，站在围栏里面的我，第一时间肯定会做什么自救动作呢？我们回看原文第七段第四句，刚才正是靠着隔着铁丝网朝它脸部喷胡椒喷雾，才暂时逼退了这头北极熊。所以此刻险情重演，我本能的反应一定是抓紧手里的喷雾罐，再次用力按下去！可是大家千万要想清楚：这一次胡椒喷雾还能奏效吗？绝对不能！要是喷雾一喷又把熊赶跑了，那第二段开头写“就在那一刻，救援直升机赶到了”就完全失去了千钧一发的救场张力！所以这里必须设计一个极佳的剧情转折：我用力按下喷雾，结果却只听见一声微弱的嘶嘶声——喷雾罐竟然已经用空了！我们可以借用高考中十分出彩的“意外结果”不定式结构来描写这部分：我再次按下胡椒喷雾，却只听见一声微弱的嘶嘶声，喷雾罐已经用空了。这一笔，既自然承接了前文胡椒喷雾的关键道具，又通过喷雾用空的意外转折，把夫妻俩推到了无计可施的绝境。那第三句我们可以这样写：',
    '这句开头已经把第二段的走向大体定住了：先写直升机在营地上空低空俯冲，卷起一阵狂风并灌满震耳欲聋的轰鸣，吓得那头年轻的北极熊僵在原地、退出铁丝网、转身朝湖边狂奔而去；再写警报解除后，我和艾莉长长地松了一口气、紧紧拥抱在一起，营地管理员也快步走上前关切地查看我们的安危；接着写事后平静下来翻看相机，我们惊叹于刚才那次近距离相遇中拍下的震撼照片；最后跳出千篇一律的套话，借表语前置的让步倒装幽默收尾，发誓今后一定乖乖地使用长焦镜头，再也不在北极熊附近烤蒜香面包了。',
    '欣赏完这组惊险又震撼的近距离大片，全篇来到最后一句收官！同学们写结尾千万不要每次都套用千篇一律的生硬大道理，一定要贴合这篇原文作者自己风趣、真实的口吻！我们回看原文第二段第三句，作者开篇就打趣说过，每当与北极熊面对面时，自己最希望是隔着装有长焦镜头的相机；紧接着第三段，正是因为晚餐烤了香味四溢的蒜香面包，才把这头贪吃的北极熊引到了铁丝网前！如果我们结尾把这两个细节合二为一，前面亮出极受阅卷老师青睐的表语前置让步倒装结构，先大方承认这组照片确实惊艳无比，后面紧接着发一个带点自嘲幽默的誓言：今后一定乖乖守着我的长焦镜头，再也不在北极熊附近烤蒜香面包了！于是我们可以以这样的方式来进行收尾：尽管那些照片惊艳无比，我暗暗发誓今后一定乖乖用长焦镜头，再也不在北极熊附近烤蒜香面包了。这一句，完全跳出了生硬说教的俗套模板，既有表语前置让步倒装的亮眼文采，又以轻松幽默的一笔同时把长焦镜头与蒜香面包两大伏笔完美收束。那第十句我们可以这样写：',
    '全篇结尾完全跳出了空洞说教的套路，借表语前置的让步倒装巧妙地以退为进，先肯定照片的精彩，再借非常地道的短语发出风趣的誓言，一举扣回了长焦镜头和蒜香面包这两大伏笔，真实自然而又余味悠长。',
    '第二段，从救援直升机低空俯冲营地、卷起狂风并灌满震耳欲聋的轰鸣，吓得那头年轻的北极熊僵住退网、转身朝湖边狂奔而去，到警报解除后我和艾莉如释重负地紧紧相拥、营地管理员快步走上前查看我们的安危，再到事后翻看相机，按时间先后用过去完成时回扣刚才危急相遇中拍下的震撼照片，最后巧用表语前置的让步倒装，幽默收尾，发誓今后一定乖乖使用长焦镜头，再也不敢在北极熊的附近烤蒜香面包。全篇每一处伏笔都严丝合缝、完成闭环。',
}

FORCE_RERECORD_SEEDS = {
    # Preserved untouched Ep 17 v1 rev tags (100% byte-for-byte reused!)
    '第二段开头说，就在那一刻，救援直升机赶到了，那么第一句就该立刻接住这架从天而降的救星，写出它是怎样帮我们化解危机的！同学们一定要想清楚这里的内在逻辑：我们回看原文第五段第三句，原文特意交代过，有时候，像这样的巨大响声会把熊吓跑。前面我和艾莉大喊大叫、敲打锅具、甚至打响空包弹，都没能吓退这头执拗的北极熊；那现在直升机凭什么能够镇住它呢？靠的就是低空掠过营地上空时那种排山倒海的气势——高速旋转的螺旋桨不仅卷起一阵猛烈的狂风，更让整片空气瞬间灌满了震耳欲聋的轰鸣声！我们可以用现在分词短语引出低空俯冲的画面，再接上两个充满动感的并列动词：在我们的营地上空低空俯冲，直升机卷起一阵狂风，震耳欲聋的轰鸣瞬间灌满了整片空气。这样落笔，从风力与声浪两个感官维度写足了救援直升机压顶而来的强大气势，稳稳地为下一句吓退北极熊做好了铺垫。那第六句我们可以这样写：': (846217, 3),
    '写完，我们回头看一眼整篇文章。第一段，从北极熊双眼通红、毛发滴水、比刚才更加凶猛地冲回营地，直立起身猛砸木桩直到铁丝开始绷断，到我再次按下胡椒喷雾却只听见用空时的微弱嘶嘶声，只得一把拉着艾莉往后退、眼看着木桩在重压下轰然裂开，最后定格在北极熊把脑袋挤进缺口的千钧一发之际，一声雷鸣般的轰鸣突然震动秋日天空，无缝衔接到第二段开头。': (918001, 2),
    # Ep 17 v2 Lively Teacher rev=4 (ONLY the exact 14 user-flagged clips!)
    '今天我们来看二零二零年浙江卷七月的读后续写，我们先来回顾一下原题的剧情。': (950101, 4),
    '那年秋天，我和妻子艾莉怀着唯一的心愿，就是去拍摄北极熊。我们住在了加拿大马尼托巴省丘吉尔镇外的一处科考营地，这里素有“世界北极熊之都”的美称。': (950102, 4),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：题目第一段开头告诉我们，几分钟后，那头北极熊又折返回了我们的营地。那它重新现身的时候，外貌和气势上应该有哪些最贴合前文的细节呢？千万不要泛泛地说“它看起来很生气”，我们要把前文埋下的细节稳稳地接住！我们回看原文第七段第五句，刚才北极熊被胡椒喷雾喷中了眼睛，伴着一声愤怒的吼叫，跑向湖边去清洗眼睛。既然刚从冰冷的湖水里洗完眼睛回来，它眼眶肯定还是火辣辣地发红，浑身厚实的白毛也一定还在往下滴着湖水！而且这一次被彻底激怒，它一定比刚才还要更加凶猛！这里我们可以用非常凝练的独立主格结构来定格画面：双眼通红、毛发还滴着湖水，它径直猛冲了回来，比刚才更加凶猛。这样落笔，既严丝合缝地承接了前文湖边洗眼的细节，又把这头大熊恼羞成怒的凶猛气势刻画得极具压迫感。那第一句我们可以这样写：': (950103, 4),
    '双眼发红，毛发从湖水里滴着水。在这里，我们使用非常凝练的独立主格结构来进行开篇，不用多余的连词，一下子就把胡椒喷雾刺眼和湖边洗眼这两个前文细节稳稳接住了。': (950104, 4),
    '句首亮出简洁有力的独立主格结构，精准地承接了前文胡椒喷雾刺眼和湖边洗眼的细节，紧接着，以爆发力十足的动词叠加比较级，瞬间将危机降临的压迫感急剧拉满。': (950105, 4),
    '怒气冲冲地冲回营地之后，这头更加凶猛的北极熊会对围栏做出什么举动呢？同学们写动作场面时，一定要讲究层次递进。我们回看原文第四段第三句，之前它只是用后腿直立起来，推搡着围栏的木桩；第五段又提到它挥舞着巨大的熊掌，企图把铁丝网撕开。那这一回彻底发怒回来，动作力度必须全面升级！不能再只是轻轻地推搡，而要用力气十足的动词来写它挥动巨大的熊掌狠狠猛砸一根木桩，一直砸到绷紧的铁丝发出声响、开始绷断！这里前面先使用现在分词短语描绘出了直立起身的动作，后面再以时间状语从句，顺势带出铁丝崩断的结果：它后腿直立起身，挥动巨大的熊掌猛砸一根木桩，直到铁丝开始绷断。这一句，既精准呼应了前文后腿直立、木桩和巨大熊掌三个细节，又把围栏从摇晃推进到铁丝崩断，节奏步步紧逼。那第二句我们可以这样写：': (960106, 5),
    '眼看着铁丝已经开始绷断，站在围栏里面的我，第一时间肯定会做什么自救动作呢？我们回看原文第七段第四句，刚才正是靠着隔着铁丝网朝它脸部喷胡椒喷雾，才暂时逼退了这头北极熊。所以此刻险情重演，我本能的反应一定是抓紧手里的喷雾罐，再次用力按下去！可是大家千万要想清楚：这一次胡椒喷雾还能奏效吗？绝对不能！要是喷雾一喷又把熊赶跑了，那第二段开头写“就在那一刻，救援直升机赶到了”就完全失去了千钧一发的救场张力！所以这里必须设计一个极佳的剧情转折：我用力按下喷雾，结果却只听见一声微弱的嘶嘶声——喷雾罐竟然已经用空了！我们可以借用高考中十分出彩的“意外结果”不定式结构来描写这部分：我再次按下胡椒喷雾，却只听见一声微弱的嘶嘶声，喷雾罐已经用空了。这一笔，既自然承接了前文胡椒喷雾的关键道具，又通过喷雾用空的意外转折，把夫妻俩推到了无计可施的绝境。那第三句我们可以这样写：': (981203, 8),
    '手里的最后一件防身工具竟然用空了，面对近在咫尺的庞然大物，我和艾莉最真实、最本能的反应是什么呢？首先，故事里始终是我和妻子艾莉并肩在一起，千万不能把艾莉写丢了！危急时刻，丈夫最下意识的动作一定是紧紧拉着艾莉往后退！与此同时，我们回看原文第七段第一句，刚才我和艾莉心里就满是恐惧，生怕这圈铁丝网经受不住这头北极熊再折腾三十分钟。此刻，我们最担心的事情终于发生了——就在我们心跳狂飙着往后退的瞬间，那根摇摇欲坠的木桩，在北极熊沉重的身躯压迫下，发出一声清脆的巨响裂开了！这里我们可以把动作、心理和声音放进同一个极具电影感的句子里：我一把拉着艾莉往后退，只觉得心跳骤然加速，就在这时，木桩在它的重压下发出一声巨响裂开了。这一句，既有丈夫下意识护住妻子的温暖细节，又用心跳声与木桩裂响交织，精准印证了前文生怕围栏撑不住的伏笔。那第四句我们可以这样写：': (950108, 4),
    '木桩已经发出一声巨响裂开了，接下来我们必须仔细琢磨，第一段最后一句到底怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：就在那一刻，救援直升机赶到了。同学们一定要注意这个黄金衔接技巧：既然第二段开头说“就在那一刻，救援直升机赶到了”，那么第一段最后一句，就绝对不要抢先写出“直升机”这三个字，否则就会和第二段开头撞车、抢戏！所以这里我们需要做的，是先写出围栏彻底危在旦夕的“那一刻”——北极熊已经把硕大的脑袋挤进了越来越宽的缺口！紧接着，呼应原文第六段第二句已经在路上的救援直升机，用听觉来打头阵：突然，一阵雷鸣般的巨大轰鸣声震动了秋日的天空！未见其形、先闻其声！于是我们可以这样收尾：就在北极熊把脑袋挤进越裂越大的缺口时，一阵突如其来的轰鸣，如惊雷般震动了秋日的天空。这一笔，把生死一线的紧张感拉到最高点，又用未见其形、先闻其声的雷鸣轰响，与第二段开篇衔接得天衣无缝。那第五句我们可以这样写：': (950109, 4),
    '这句开头已经把第二段的走向大体定住了：先写直升机在营地上空低空俯冲，卷起一阵狂风并灌满震耳欲聋的轰鸣，吓得那头年轻的北极熊僵在原地、退出铁丝网、转身朝湖边狂奔而去；再写警报解除后，我和艾莉长长地松了一口气、紧紧拥抱在一起，营地管理员也快步走上前关切地查看我们的安危；接着写事后平静下来翻看相机，我们惊叹于刚才那次近距离相遇中拍下的震撼照片；最后跳出千篇一律的套话，借表语前置的让步倒装幽默收尾，发誓今后一定乖乖地使用长焦镜头，再也不在北极熊附近烤蒜香面包了。': (971319, 6),
    '直升机低空俯冲，卷起狂风和震耳欲聋的轰鸣之后，铁丝网前的那头北极熊会立刻有什么反应呢？前面它刚把脑袋挤进围栏的缺口，头顶便骤然传来旋翼桨叶的震耳轰鸣，哪怕再饥饿凶猛，我们回看原文第三段第一句，它终究还是一头原本在附近湖里玩耍的年轻雄性北极熊，面对这种铺天盖地的声势，本能的反应一定是大吃一惊、迅速撤离！而且它的逃跑方向也不要凭空编造，顺着原文反复出现的地理坐标，让它退离铁丝网后转身朝附近的湖边狂奔而去，前后的空间感就彻底打通了！这里我们可以用过去分词短语作原因状语，主句紧跟高考阅卷老师非常欣赏的三连动结构：被轰鸣的螺旋桨吓了一跳，那头北极熊僵在原地，退出铁丝网，转身朝湖边狂奔而去。这一句，用极其干脆的动作链定格了危机解除的全过程，同时精准呼应了前文附近湖泊的空间坐标，画面一气呵成。那第七句我们可以这样写：': (950111, 4),
    '欣赏完这组惊险又震撼的近距离大片，全篇来到最后一句收官！同学们写结尾千万不要每次都套用千篇一律的生硬大道理，一定要贴合这篇原文作者自己风趣、真实的口吻！我们回看原文第二段第三句，作者开篇就打趣说过，每当与北极熊面对面时，自己最希望是隔着装有长焦镜头的相机；紧接着第三段，正是因为晚餐烤了香味四溢的蒜香面包，才把这头贪吃的北极熊引到了铁丝网前！如果我们结尾把这两个细节合二为一，前面亮出极受阅卷老师青睐的表语前置让步倒装结构，先大方承认这组照片确实惊艳无比，后面紧接着发一个带点自嘲幽默的誓言：今后一定乖乖守着我的长焦镜头，再也不在北极熊附近烤蒜香面包了！于是我们可以以这样的方式来进行收尾：尽管那些照片惊艳无比，我暗暗发誓今后一定乖乖用长焦镜头，再也不在北极熊附近烤蒜香面包了。这一句，完全跳出了生硬说教的俗套模板，既有表语前置让步倒装的亮眼文采，又以轻松幽默的一笔同时把长焦镜头与蒜香面包两大伏笔完美收束。那第十句我们可以这样写：': (960112, 5),
    '全篇结尾完全跳出了空洞说教的套路，借表语前置的让步倒装巧妙地以退为进，先肯定照片的精彩，再借非常地道的短语发出风趣的誓言，一举扣回了长焦镜头和蒜香面包这两大伏笔，真实自然而又余味悠长。': (960123, 7),
    '第二段，从救援直升机低空俯冲营地、卷起狂风并灌满震耳欲聋的轰鸣，吓得那头年轻的北极熊僵住退网、转身朝湖边狂奔而去，到警报解除后我和艾莉如释重负地紧紧相拥、营地管理员快步走上前查看我们的安危，再到事后翻看相机，按时间先后用过去完成时回扣刚才危急相遇中拍下的震撼照片，最后巧用表语前置的让步倒装，幽默收尾，发誓今后一定乖乖使用长焦镜头，再也不敢在北极熊的附近烤蒜香面包。全篇每一处伏笔都严丝合缝、完成闭环。': (960163, 10),
}

# Keep ALL untouched clips' PER_CLIP_VOICE_INPUT byte-for-byte identical for 100% zero regression!
# For the 14 LIVELY_TEACHER_CLIPS: NO mid-clip `……` markers (prevents sleepy second-half energy drops!) + real `让步倒装` + `乖乖的使用`!
PER_CLIP_VOICE_INPUT = {
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：就在那一刻，救援直升机赶到了。这一句直接把第一段的脉络倒推出来了——既然第二段一开头就在危急关头迎来了救援直升机，那么第一段必须稳稳完成三个层层逼近的过渡：先写北极熊双眼通红、毛发滴水、更加凶猛地冲回营地，直立起身猛砸木桩直到铁丝开始绷断；再写我情急之下再次按下胡椒喷雾，却只听见喷雾罐用空时的微弱嘶嘶声，只得一把拉着艾莉后退，眼看着木桩在重压下轰然裂开；最后写就在大熊把脑袋挤进缺口的千钧一发之际，一声雷鸣般的轰鸣突然震动了秋日的天空，自然衔接到第二段开头。': (
        ('倒推出来了——既然', '倒推出来了。…… 既然'),
        ('开始绷断；再写我', '开始绷断。…… 再写我'),
        ('轰然裂开；最后写', '轰然裂开。…… 最后写'),
    ),
    '这句开头已经把第二段的走向大体定住了：先写直升机在营地上空低空俯冲，卷起一阵狂风并灌满震耳欲聋的轰鸣，吓得那头年轻的北极熊僵在原地、退出铁丝网、转身朝湖边狂奔而去；再写警报解除后，我和艾莉长长地松了一口气、紧紧拥抱在一起，营地管理员也快步走上前关切地查看我们的安危；接着写事后平静下来翻看相机，我们惊叹于刚才那次近距离相遇中拍下的震撼照片；最后跳出千篇一律的套话，借表语前置的让步倒装幽默收尾，发誓今后一定乖乖地使用长焦镜头，再也不在北极熊附近烤蒜香面包了。': (
        ('让步到装', '让步倒装'),
        ('乖乖地使用', '乖乖的使用'),
    ),
    '第二段开头说，就在那一刻，救援直升机赶到了，那么第一句就该立刻接住这架从天而降的救星，写出它是怎样帮我们化解危机的！同学们一定要想清楚这里的内在逻辑：我们回看原文第五段第三句，原文特意交代过，有时候，像这样的巨大响声会把熊吓跑。前面我和艾莉大喊大叫、敲打锅具、甚至打响空包弹，都没能吓退这头执拗的北极熊；那现在直升机凭什么能够镇住它呢？靠的就是低空掠过营地上空时那种排山倒海的气势——高速旋转的螺旋桨不仅卷起一阵猛烈的狂风，更让整片空气瞬间灌满了震耳欲聋的轰鸣声！我们可以用现在分词短语引出低空俯冲的画面，再接上两个充满动感的并列动词：在我们的营地上空低空俯冲，直升机卷起一阵狂风，震耳欲聋的轰鸣瞬间灌满了整片空气。这样落笔，从风力与声浪两个感官维度写足了救援直升机压顶而来的强大气势，稳稳地为下一句吓退北极熊做好了铺垫。那第六句我们可以这样写：': (),
    '目送那头北极熊消失在湖边，压在心头的大石头总算落了地！这时候千万不要急着直接跳到讲道理，一定要给人物留出一个真实的情感缓冲！刚刚经历了生死一线，我和艾莉此刻最自然的表现，一定是长长地松了一口气，紧紧地拥抱在一起！与此同时，同学们盘点一下原文中的主要人物，还有谁一定要在结局处呼应到位呢？我们回看原文第六段第一句，危机爆发后，我用无线电呼叫营地管理员求救，他不仅派来直升机，还提醒我用胡椒喷雾救急。现在救援抵达，让他快步走上前关切地查看我们夫妻俩是否安好，整个救援线就彻底圆满了！于是我们可以这样写：长长地松了一口气，我和艾莉紧紧拥抱在一起，此时营地管理员快步走上前，关切地查看我们的安危。这一笔，一面定格了夫妻俩死里逃生后的温暖相拥，一面把原文中热心指点、调派救援的营地管理员请回现场，人物闭环严密温暖。那第八句我们可以这样写：': (
        ('拥抱在一起！与此同时', '拥抱在一起！…… 与此同时'),
        ('彻底圆满了！于是我们可以', '彻底圆满了！…… 于是我们可以'),
        ('严密温暖。那第八句', '严密温暖。…… 那第八句'),
    ),
    '确认平安无事、情绪慢慢平复下来之后，有一条贯穿全文的核心线索千万不能忘记回扣——那就是我和艾莉千里迢迢来到丘吉尔镇的唯一心愿：拍摄北极熊！我们回看原文第六段第三句，在等待直升机的惊险时刻，我还不忘把握机会，趁着那次近距离相遇给北极熊拍了几张照片。现在彻底安全了，我翻看相机屏幕，和艾莉一起看着刚才冒着风险拍下来的高清大片，心里肯定既后怕又惊叹！这里刚好按照时间发生的先后顺序来选择时态。在刚才那场近距离相遇中，我拍下这些震撼人心的照片，这件事发生在更早之前，所以要使用过去完成时。后来平静下来，翻看相机并对这些照片惊叹不已，发生在后面，就用一般过去时。这样落笔，不仅让全篇摄影心愿圆满呼应了第六段危急抓拍的伏笔，还用精准的时态先后对比展现了扎实的高考语法功底。那第九句我们可以这样写：': (
        ('拍摄北极熊！我们回看原文', '拍摄北极熊！…… 我们回看原文'),
        ('又惊叹！这里刚好', '又惊叹！…… 这里刚好'),
        ('就用一般过去时。这样落笔，', '就用一般过去时。…… 这样落笔，'),
        ('语法功底。那第九句', '语法功底。…… 那第九句'),
    ),
    '欣赏完这组惊险又震撼的近距离大片，全篇来到最后一句收官！同学们写结尾千万不要每次都套用千篇一律的生硬大道理，一定要贴合这篇原文作者自己风趣、真实的口吻！我们回看原文第二段第三句，作者开篇就打趣说过，每当与北极熊面对面时，自己最希望是隔着装有长焦镜头的相机；紧接着第三段，正是因为晚餐烤了香味四溢的蒜香面包，才把这头贪吃的北极熊引到了铁丝网前！如果我们结尾把这两个细节合二为一，前面亮出极受阅卷老师青睐的表语前置让步倒装结构，先大方承认这组照片确实惊艳无比，后面紧接着发一个带点自嘲幽默的誓言：今后一定乖乖守着我的长焦镜头，再也不在北极熊附近烤蒜香面包了！于是我们可以以这样的方式来进行收尾：尽管那些照片惊艳无比，我暗暗发誓今后一定乖乖用长焦镜头，再也不在北极熊附近烤蒜香面包了。这一句，完全跳出了生硬说教的俗套模板，既有表语前置让步倒装的亮眼文采，又以轻松幽默的一笔同时把长焦镜头与蒜香面包两大伏笔完美收束。那第十句我们可以这样写：': (
        ('让步到装', '让步倒装'),
    ),
    '写完，我们回头看一眼整篇文章。第一段，从北极熊双眼通红、毛发滴水、比刚才更加凶猛地冲回营地，直立起身猛砸木桩直到铁丝开始绷断，到我再次按下胡椒喷雾却只听见用空时的微弱嘶嘶声，只得一把拉着艾莉往后退、眼看着木桩在重压下轰然裂开，最后定格在北极熊把脑袋挤进缺口的千钧一发之际，一声雷鸣般的轰鸣突然震动秋日天空，无缝衔接到第二段开头。': (),
    '眼看着铁丝已经开始绷断，站在围栏里面的我，第一时间肯定会做什么自救动作呢？我们回看原文第七段第四句，刚才正是靠着隔着铁丝网朝它脸部喷胡椒喷雾，才暂时逼退了这头北极熊。所以此刻险情重演，我本能的反应一定是抓紧手里的喷雾罐，再次用力按下去！可是大家千万要想清楚：这一次胡椒喷雾还能奏效吗？绝对不能！要是喷雾一喷又把熊赶跑了，那第二段开头写“就在那一刻，救援直升机赶到了”就完全失去了千钧一发的救场张力！所以这里必须设计一个极佳的剧情转折：我用力按下喷雾，结果却只听见一声微弱的嘶嘶声——喷雾罐竟然已经用空了！我们可以借用高考中十分出彩的“意外结果”不定式结构来描写这部分：我再次按下胡椒喷雾，却只听见一声微弱的嘶嘶声，喷雾罐已经用空了。这一笔，既自然承接了前文胡椒喷雾的关键道具，又通过喷雾用空的意外转折，把夫妻俩推到了无计可施的绝境。那第三句我们可以这样写：': (
        ('十分出彩的“意外结果”不定式结构', '十分出彩的、意外结果不定式结构'),
    ),
    '第二段，从救援直升机低空俯冲营地、卷起狂风并灌满震耳欲聋的轰鸣，吓得那头年轻的北极熊僵住退网、转身朝湖边狂奔而去，到警报解除后我和艾莉如释重负地紧紧相拥、营地管理员快步走上前查看我们的安危，再到事后翻看相机，按时间先后用过去完成时回扣刚才危急相遇中拍下的震撼照片，最后巧用表语前置的让步倒装，幽默收尾，发誓今后一定乖乖使用长焦镜头，再也不敢在北极熊的附近烤蒜香面包。全篇每一处伏笔都严丝合缝、完成闭环。': (
        ('让步到装', '让步倒装'),
        ('北极熊的附近烤蒜香面包', '北极熊的附近、烤蒜香面包'),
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
    '第一段': '第一段 · 围栏告急，千钧一发盼救援',
    '第二段': '第二段 · 惊险解围，幽默回扣巧收官',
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
    if {a, b} <= {'tan', 'dan'}:
        return True
    if {a, b} <= {'tiao', 'diao'}:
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
        initial_prompt='二零二零年浙江卷七月、读后续写、铁丝网前的北极熊、艾莉、丘吉尔镇、马尼托巴省、加拿大、科考营地、长焦镜头、蒜香面包、铁丝网、木桩、空包弹、胡椒喷雾、救援直升机、螺旋桨、营地管理员、近距离相遇、独立主格结构、现在分词短语、过去分词短语、时间状语从句、意外结果不定式、三连动、表语前置让步倒装、来选择时态、过去完成时、一般过去时、在此之前、这样落笔、清清楚楚、余味悠长、题目已经给出的第二段开头、地道表达、地道短语。',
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
        ultra_cheng = stripped_exp.endswith('美称')
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('试一试', '拼完整', '过去完成时', '一般过去时', '伴随状语', '让步倒装', '余味悠长', '美称'))
        neutral_tail = bool(stripped_exp) and (stripped_exp[-1] in '么吧了的呢啊着们' or stripped_exp.endswith('一下'))
        if ultra_chu:
            min_lcd, min_span, min_db = 0.17, 0.22, -14.5
        elif ultra_shi or ultra_cheng:
            min_lcd, min_span, min_db = 0.16, 0.21, -16.5
        elif strict_tail:
            min_lcd, min_span, min_db = 0.13, 0.16, -20.5
        elif neutral_tail:
            min_lcd, min_span, min_db = 0.055, 0.095, -23.0
        else:
            min_lcd, min_span, min_db = 0.10, 0.12, -23.0
        is_strict_any = strict_tail or ultra_chu or ultra_shi or ultra_cheng
        lcd_ok = (last_char_dur >= min_lcd) or ((not is_strict_any) and (tail_active_span >= 0.22) and (tail_rel_db >= -16.0))
        tail_acoustic_ok = bool(lcd_ok and (tail_active_span >= min_span) and (tail_rel_db >= min_db))
        tail_info = {
            'last_char_dur': last_char_dur,
            'tail_active_span': tail_active_span,
            'tail_rel_db': tail_rel_db,
            'strict': is_strict_any,
        }
        if tail_acoustic_ok and (ultra_chu or ultra_shi or ultra_cheng):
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
            if ultra_cheng and not (len(t_py) >= 1 and t_py[-1] in ('cheng', 'chen')):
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
                dh_iqr = round(float(np.percentile(dh_f0, 75) - np.percentile(dh_f0, 25)), 1)
                cadence_info['读后续写']['f0_med_ratio'] = med_r
                cadence_info['读后续写']['f0_p90_ratio'] = p90_r
                cadence_info['读后续写']['dh_iqr'] = dh_iqr
                if med_r > 1.12 or p90_r > 1.24 or dh_iqr > 26.0:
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
        res = check_span('现在分词短语', r'现在分[词次此]短[语与雨]', 0.05, 85, (0.70, 1.90))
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

    if '让步倒装' in expected_text:
        rb_matches = list(re.finditer(r'让[步部不][倒道到导盗岛][装庄状撞妆桩]', heard_str))
        if not rb_matches:
            cadence_ok = False
            cadence_info['让步倒装'] = 'NOT_MATCHED'
        else:
            for idx_rb, m_rb in enumerate(rb_matches):
                s_i, e_i = m_rb.start(), m_rb.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                cadence_info[f'让步倒装#{idx_rb+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
                if mg > 0.20 or val_ms > 82 or not (0.45 <= dur <= 1.35):
                    cadence_ok = False

    if '蒜香面包' in expected_text:
        gb_matches = list(re.finditer(r'[蒜算][香项相]面包', heard_str))
        for idx_gb, m_gb in enumerate(gb_matches):
            s_i, e_i = m_gb.start(), m_gb.end()
            gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
            mg = max(gaps) if gaps else 0.0
            dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
            val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
            cadence_info[f'蒜香面包#{idx_gb+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
            if mg > 0.18 or val_ms > 68 or not (0.42 <= dur <= 1.25):
                cadence_ok = False
        if not gb_matches:
            cadence_ok = False
            cadence_info['蒜香面包'] = 'NOT_MATCHED'

    if '空包弹' in expected_text:
        check_span('空包弹', r'空[包报保抱][弹但淡蛋旦]', 0.04, 65, (0.32, 1.15))

    if '一根木桩' in expected_text:
        check_span('一根木桩', r'一[根跟][木目][桩庄装]', 0.05, 75, (0.42, 1.35))

    if '意外结果”不定式' in expected_text or '意外结果不定式' in expected_text:
        check_span('意外结果', r'意外[结接洁][果过国]', 0.02, 22, (0.35, 1.05))
        check_span('意外结果不定式', r'意外[结接洁][果过国]不定[式是室事视市]', 0.04, 52, (0.75, 1.85))

    if '再也不敢在北极熊的附近烤蒜香面包' in expected_text:
        check_span('蒜香', r'[蒜算酸][香乡相]', 0.02, 30, (0.18, 0.70))
        check_span('烤蒜香', r'[烤考靠][蒜算酸][香乡相]', 0.03, 55, (0.30, 0.95))
        check_span('烤蒜香面包', r'[烤考靠][蒜算酸][香乡相][面免][包报保]', 0.05, 75, (0.55, 1.50))
        check_span('再也不敢在北极熊的附近烤蒜香面包', r'再也不敢在北极熊的附近[烤考靠][蒜算酸][香乡相][面免][包报保]', 0.12, 115, (1.65, 3.95))
        res_rb5 = check_span('让步倒装_v5', r'让[步部不][倒道到导盗岛][装庄状撞]', 0.06, 82, (0.45, 1.35))
        if res_rb5 is not None:
            s_d = res_rb5[0] + 2
            f0_d = _voiced_f0s(samples, sr, max(0.0, char_spans[s_d][1] - 0.01), min(len(samples) / sr, char_spans[s_d][2] + 0.01))
            if len(f0_d) >= 4:
                d_min = round(float(np.min(f0_d)), 1)
                d_p75 = round(float(np.percentile(f0_d, 75)), 1)
                d_start = round(float(np.median(f0_d[:max(2, len(f0_d)//3)])), 1)
                d_end = round(float(np.median(f0_d[-max(2, len(f0_d)//3):])), 1)
                cadence_info['让步倒装_v5']['dao_f0'] = {'min': d_min, 'p75': d_p75, 'start': d_start, 'end': d_end}
                if d_p75 < 108.0 or d_start < 108.0 or (d_end > d_start + 18.0):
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

    if expected_text in NATURAL_BARITONE_V6_CLIPS and char_spans:
        if char_spans[0][1] > 0.08:
            pre_seg = samples[:max(1, int((char_spans[0][1] - 0.025) * sr))].astype(np.float64)
            pre_rms = float(np.sqrt(np.mean(pre_seg ** 2) + 1e-18))
            pre_pk = float(np.max(np.abs(pre_seg)))
            cadence_info['pre_inhale'] = {'rms': round(pre_rms, 4), 'peak': round(pre_pk, 4)}
            if pre_rms > 0.0065 or pre_pk > 0.030:
                cadence_ok = False
        t_after = float(char_spans[-1][2]) + 0.14
        if t_after < len(samples) / sr - 0.04:
            post_seg = samples[int(t_after * sr):].astype(np.float64)
            post_rms = float(np.sqrt(np.mean(post_seg ** 2) + 1e-18))
            post_pk = float(np.max(np.abs(post_seg)))
            cadence_info['post_exhale'] = {'rms': round(post_rms, 4), 'peak': round(post_pk, 4)}
            if post_rms > 0.0045 or post_pk > 0.020:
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
    """Download reusable recordings from previous runs (shared closing lines + prior polar-bear-fence shards)."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {}
    pinned[48239070460] = 'snow-final-'
    pinned[48858107644] = 'small-steps-'
    pinned[50045164522] = 'popcorn-paper-bags-'
    pinned[50149083368] = 'polar-bear-fence-'
    pinned[50200603817] = 'polar-bear-fence-'
    pinned[50223613724] = 'polar-bear-fence-'
    pinned[50243393290] = 'polar-bear-fence-'
    pinned[50256146802] = 'polar-bear-fence-'
    pinned[50356348907] = 'polar-bear-fence-'
    pinned[50366713524] = 'polar-bear-fence-'
    pinned[50391081915] = 'polar-bear-fence-'
    try:
        runs = api('workflows/gaokao-polar-bear-fence-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'polar-bear-fence-'
    except Exception as exc:
        print('No prior polar-bear-fence runs yet:', exc, flush=True)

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
            if text in NATURAL_BARITONE_V6_CLIPS:
                if metadata.get('opening_ref') != 'natural-baritone-v6':
                    continue
            elif text in LIVELY_TEACHER_CLIPS:
                if metadata.get('opening_ref') != 'lively-teacher-v5':
                    continue
            elif text not in SHARED_SERIES_CLOSING and metadata.get('opening_ref') != 'warm-human-v4':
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
        is_lively = t in LIVELY_TEACHER_CLIPS
        is_v6 = t in NATURAL_BARITONE_V6_CLIPS
        max_attempts = 16 if (is_v6 or is_lively) else 14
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
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (831017 if t.startswith('今天我们来看') else (int(k[:6], 16) + 83017))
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
            if is_v6:
                min_warm_dur = units * 0.165
                max_warm_dur = units * 0.228
                target_warm_dur = units * 0.190
                if dur_s < min_warm_dur or dur_s > max_warm_dur:
                    last_reason = f'pace_v6(dur={dur_s:.2f}s not in [{min_warm_dur:.2f},{max_warm_dur:.2f}],cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            elif is_lively:
                min_warm_dur = 5.85 if t.startswith('今天我们来看') else units * 0.156
                max_warm_dur = 7.40 if t.startswith('今天我们来看') else units * 0.245
                target_warm_dur = 6.40 if t.startswith('今天我们来看') else units * 0.188
                if dur_s < min_warm_dur or dur_s > max_warm_dur:
                    last_reason = f'pace_lively(dur={dur_s:.2f}s not in [{min_warm_dur:.2f},{max_warm_dur:.2f}],cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            else:
                if units >= 120:
                    min_warm_dur, target_warm_dur = units * 0.172, units * 0.194
                elif t.startswith('今天我们来看'):
                    min_warm_dur, target_warm_dur = 5.85, 6.35
                elif units >= 30:
                    min_warm_dur, target_warm_dur = units * 0.165, units * 0.186
                else:
                    min_warm_dur, target_warm_dur = units * 0.155, units * 0.182
                if dur_s < min_warm_dur:
                    last_reason = f'too_rushed_warm(dur={dur_s:.2f}s<{min_warm_dur:.2f}s,cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            breath_gain = 2.65 if is_v6 else (2.25 if units >= 180 else 1.8)
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * breath_gain, -1.0, 1.0), sr):
                last_reason = 'breath'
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
                if is_v6:
                    if f0_med < 106.0 or f0_iqr < 20.0 or f0_span < 44.0:
                        last_reason = f'flat_robotic_v6(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if f0_med > 136.0 or f0_p75 > 168.0 or f0_p90 > 204.0:
                        last_reason = f'high_pitch_eunuch_v6(med={f0_med:.1f}Hz,p75={f0_p75:.1f}Hz,p90={f0_p90:.1f}Hz,iqr={f0_iqr:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if dur_s >= 22.0:
                        h2_f0 = _voiced_f0s(x, sr, dur_s * 0.50, dur_s)
                        if len(h2_f0) >= 10:
                            h2_med = float(np.median(h2_f0))
                            h2_iqr = float(np.percentile(h2_f0, 75) - np.percentile(h2_f0, 25))
                            if h2_med < 108.0 or h2_iqr < 19.0:
                                last_reason = f'h2_flat_v6(h2_med={h2_med:.1f}Hz,h2_iqr={h2_iqr:.1f}Hz)'
                                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                                continue
                elif is_lively:
                    if f0_med < 118.0 or f0_iqr < 26.0 or f0_span < 56.0:
                        last_reason = f'low_energy_flat_lively(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if dur_s >= 22.0:
                        h2_f0 = _voiced_f0s(x, sr, dur_s * 0.45, dur_s)
                        if len(h2_f0) >= 12:
                            h2_med = float(np.median(h2_f0))
                            h2_iqr = float(np.percentile(h2_f0, 75) - np.percentile(h2_f0, 25))
                            if h2_med < 116.0 or h2_iqr < 22.0:
                                last_reason = f'second_half_energy_drop(h2_med={h2_med:.1f}Hz,h2_iqr={h2_iqr:.1f}Hz)'
                                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                                continue
                else:
                    min_iqr = 20.0 if units >= 30 else 16.0
                    min_span = 44.0 if units >= 30 else 34.0
                    if f0_med < 98.0 or f0_iqr < min_iqr or f0_span < min_span:
                        last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                if f0_med > 162.0 or f0_p75 > 190.0 or f0_p90 > 235.0:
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
                        if wm > ((172.0 if units >= 250 else 160.0) if is_v6 else 186.0) or wp75 > ((204.0 if units >= 250 else 192.0) if is_v6 else 208.0):
                            win_bad = f'local_falsetto@{t_cur:.1f}s(med={wm:.1f}Hz,p75={wp75:.1f}Hz)'
                            break
                    t_cur += 0.8
                if not win_bad and dur_s >= 3.2:
                    tf0 = _voiced_f0s(x, sr, max(0.0, dur_s - 3.0), dur_s)
                    if len(tf0) >= 6:
                        tm = float(np.median(tf0))
                        tp75 = float(np.percentile(tf0, 75))
                        if tm > (156.0 if is_v6 else 178.0) or tp75 > (184.0 if is_v6 else 200.0):
                            win_bad = f'tail_falsetto(med={tm:.1f}Hz,p75={tp75:.1f}Hz)'
                if win_bad:
                    last_reason = win_bad
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            ok, detail = asr_verify_zh(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {detail}', flush=True)
                continue
            cand_seed = base_seed + attempt * 997
            if is_v6:
                w_score = (
                    abs(dur_s - target_warm_dur) * 2.5
                    + abs(f0_med - 121.5) * 1.35
                    + abs(f0_iqr - 29.0) * 0.85
                    + max(0.0, win_max_p75 - 156.0) * 2.0
                    + max(0.0, win_max_med - 142.0) * 1.6
                    + len(removed) * 0.65
                )
            else:
                w_score = (
                    abs(dur_s - target_warm_dur) * (2.5 if is_lively else 3.2)
                    + abs(f0_iqr - (36.0 if is_lively else 30.0)) * (0.85 if is_lively else 1.0)
                    + abs(f0_med - (132.0 if is_lively else 142.0)) * 0.55
                    + max(0.0, win_max_p75 - 196.0) * 0.85
                    + len(removed) * 0.55
                )
            warm_candidates.append((w_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_p75))
            want_cands = 1 if (is_v6 and units >= 150) else (2 if (is_v6 or is_lively) else (1 if units >= 250 else (2 if (units >= 35 or t.startswith('今天我们来看')) else 1)))
            tag_lbl = 'V6' if is_v6 else ('LIVELY' if is_lively else 'WARM')
            print(f'  [{tag_lbl} CAND {len(warm_candidates)}/{want_cands} seed={cand_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={f0_med:.1f}Hz iqr={f0_iqr:.1f}Hz wm={win_max_med:.1f}Hz wp75={win_max_p75:.1f}Hz score={w_score:.1f}]', flush=True)
            early_gold = (is_v6 and units >= 150 and w_score <= 18.0)
            if not early_gold and len(warm_candidates) < want_cands and attempt < max_attempts - 1:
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
                opening_ref='natural-baritone-v6' if is_v6 else ('lively-teacher-v5' if is_lively else 'warm-human-v4'),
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
                    opening_ref='natural-baritone-v6' if is_v6 else ('lively-teacher-v5' if is_lively else 'warm-human-v4'),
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
    doc.add_heading('铁丝网前的北极熊 · 同步逐字稿（2020 浙江卷·7月）', level=0)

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
    mp4 = work / '01-polar-bear-fence-full.mp4'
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
    docx_path = work / '03-polar-bear-fence-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x26',
        title='铁丝网前的北极熊',
        paper='2020年 浙江卷（7月）',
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
        series_edition='polar-bear-fence-v5-natural-baritone-gold',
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
