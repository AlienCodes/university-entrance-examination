"""Synthesize, ASR-verify (heartfelt golden-middle + anti-drop/anti-tail-clip/zero-breath/anti-falsetto), mix, verify, and export Episode 15 (2021 Zhejiang Jan - 大南瓜里的万圣节)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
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

STEADY_OPENING_REF = HERE.parent / '逐篇详讲' / '开篇稳重参考_take1.wav'
STEADY_OPENING_TEXT = '今天我们来看二零二六年新课标二卷的读后续写，我们先来回顾一下原题的剧情。'

# Steady baritone anchor REMOVED under Rule 31 (permanent Golden-Middle Warm Human Engine v4 for ALL clips incl. opening!)
STEADY_BARITONE_CLIPS = set()

# Ep 11 v5 Heartfelt Golden-Middle Expressive Clips: real warm voice + unhurried pacing + warm lift + multi-candidate best pick!
NATURAL_EXPRESSIVE_CLIPS = {
    '“我出不来了！”我大喊出声，声音在密闭的南瓜里显得格外响亮。原题的剧情就停在这里。',
    '我们先来看题目第一段给我们的开头：其实只过了五六分钟，但感觉却漫长得像过了好久。',
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：这段视频在万圣节前的那个星期一发到了网上。',
    '再听后半句，感受脱困那一刻满屋轻松欢快的气氛是如何瞬间爆发出来的。',
    '再听后半句，欣赏两处现在分词怎样联手绘出这幅温馨璀璨的节日画面。',
}

# ANTI-POLARIZATION RULE (v4): NEVER use deadpan opening_prompt for teaching clips — ALWAYS clone user's REAL warm lecture voice (prompt)!
WARM_HUMAN_CLIPS = {
    '今天我们来看二零二一年浙江卷一月的读后续写，我们先来回顾一下原题的剧情。',
    '万圣节期间，雕刻南瓜是我们家的传统。每年十月，全家人都会去当地的农场挑选南瓜。',
    '今年很难分出胜负，因为我不知道到底是我挑中的南瓜最大，还是十四岁的弟弟杰森挑选的那个南瓜最大。尴尬的是，等到把南瓜里面的果肉掏空后，我们才想起应该先给南瓜称重；不过我铁了心，非要证明自己才是赢家。',
    '现在我已经想不明白，当初怎么会觉得把头硬塞进南瓜里就能分出高下，但在当时看来，这主意似乎非常合理。',
    '南瓜开口朝上稳稳放在餐桌上，我弯下腰，把头抵在洞口上。一开始，刚到眼睛的位置处就被洞口卡住了，但是我为了取得胜利，硬着头皮往里钻。鼻子也被稍微卡住了一下，但是我还是硬着头皮往里钻。',
    '而妈妈一直在那里拍摄着这滑稽的一幕。在这里，我们用地点定语从句搭配过去完成时，精准地交代了妈妈一直在录像的事实，悄悄为第二段上传视频埋下了伏笔。',
    '他冷静地劝我放松下来，而不是盲目地硬拔。在这里，我们用副词冷静地来修饰劝说，并且搭配对比结构，稳稳地呼应了前文中，越使劲硬拔，越拔不出来的困境。',
    '爸爸和杰森稳住这个沉重的大南瓜。在这里，我们用经典的介词复合结构引出父子俩合力托稳南瓜的画面，精准地照应了原文第四段杰森帮忙托住重量的细节。',
    '我低下下巴慢慢转动，直到鼻子顺利避开了洞口边缘。在这里，我们用两个连贯动作搭配时间状语从句，把找到正确角度并顺利脱困的过程交代得合情合理。',
    '前半句使用经典的介词复合结构展现了爸爸和杰森一左一右的默契配合，后半句用连贯动作搭配时间状语从句，稳稳地破解了前文鼻子挡路的难题，读起来真实又可信。',
    '找到正确的角度之后，鼻子顺利避开洞口的边缘之后，终于把头从南瓜里拽出来了！怎样写才能让这一刻既好笑又让人印象深刻呢？我们回看原文第三段第三句，当初我把头硬塞进去时，原文用了一个特别绝妙的比喻，像一枚被硬生生按进瓶口里的软木塞。既然进去像软木塞被按进瓶口，那么拔出来那一瞬间，当然也可以顺势照应，写脑袋像软木塞一样顺利脱身而出！再顺手加上一个真实可爱的小细节：头发上沾满了凌乱的南瓜果肉，而紧绷了五六分钟的全屋人顿时爆发出一阵如释重负的大笑。我们可以这样写：终于，我的脑袋像软木塞一样顺利地脱身而出，头发上沾满了凌乱的南瓜果肉，全屋人顿时爆发出一阵如释重负的大笑。这一句，既巧妙呼应了前文软木塞的生动比喻，又把全家虚惊一场后的欢乐氛围写得活灵活现。那第四句我们可以这样写：',
    '我们先来看前半句，体会一下这个和全文前后呼应的绝妙比喻。',
    '主句用软木塞的生动比喻巧妙地回扣了前文，紧接着用现在分词短语交代满头果肉的搞笑细节，再用时间从句定格全屋如释重负的笑声，喜剧效果十足。',
    '妈妈依然笑着，轻轻拍了拍我的肩膀。在这里，我们用简洁的现在分词自然地承接满屋欢笑，再配上一个轻拍肩膀的动作，母子间的温情瞬间溢满画面。',
    '句首的现在分词顺畅地承接了满屋欢笑的气氛，后面的宾语从句清晰地道出了上传视频的念头，和题目已经给出的第二段开头衔接得严丝合缝。',
    '很快收获了数百次观看和许多欢快的评论。在这里，我们使用现在分词短语来作结果状语，清晰自然地带出大家的喜爱，也为下一句同学们的善意打趣做好了铺垫。',
    '这里用简短的时间状语紧承前句，再用现在分词短语作结果状语，自然地带出了视频在亲友与同学圈里收获的欢快反响，接地气又很有画面感。',
    '兴致勃勃地和台阶上亮着暖光的明星南瓜拍照合影。在这里，我们用第一处现在分词作伴随状语来写邻居们热切拍照，再用第二处现在分词作后置定语来修饰亮着暖光的南瓜，读起来令人倍感暖心。',
    '就连杰森也咧嘴笑着承认，我的南瓜是真正的赢家。在这里，我们用副词甚至来突出杰森心服口服的反差感，并借宾语从句圆满地收束了前文的兄弟比赛。',
    '兄弟之争欢笑落幕，全篇来到最后一句点睛升华！我们要怎么收尾，才能既不空喊大道理，又把整篇故事的温度留住呢？我们回看原文第一段第一句，万圣节雕南瓜是我们家的传统。以前我总是一门心思想着赢过弟弟妹妹、扛回最大的南瓜，可经过这场令人啼笑皆非的大南瓜风波，我终于体会到这份传统真正动人的地方。这里我们可以亮出高考续写极受青睐的部分倒装结构，搭配工整的否定并列对照来点题：直到那一刻，我才真正明白，我们家的传统从来不在于找到最大的南瓜，而在于全家人共同分享的欢笑与温暖。这一句，既自然回扣了开篇第一句的家庭传统，又真诚温暖、贴合生活，读起来格外打动人心。那第十句我们可以这样写：',
    '直到那一刻我才真正明白。在这里，我们将“只有到那时”这个短语置于句首，触发标准的部分倒装结构，瞬间为全篇收官的温暖感悟注入亮眼的张力。',
    '再听后半句宾语从句，感受它如何精准地回扣开篇，把温暖真挚的主题悄然升华。',
    '全篇压轴使用了经典的部分倒装结构来点明成长感悟，并用工整的否定并列对照，稳稳地回扣了开篇第一句的家庭传统，真挚温暖而又余韵悠长。',
}

# ZERO-POLARIZATION NATURAL BARITONE v6 (anchored to Ep 15 Gold med=121.5Hz: warm, expressive, rhythmic masculine baritone — ZERO 太监音, ZERO robot, ZERO breath!)
NATURAL_BARITONE_V6_CLIPS = {
    '爸爸定下了一条规矩，自己挑选的南瓜，不论多大，必须得自己扛着回家。作为家里的老大，我很有优势，去年我就独自扛回了一个重达八十五磅的大南瓜。',
    '时间继续往前走，视频是万圣节前的星期一发到网上的，转眼就到了大家期盼的万圣节之夜！我们回看原文第一段第一句，万圣节雕南瓜是我们家的传统。当初忙着掏空大南瓜，就是为了在万圣节当晚点亮它、摆在门廊前迎接邻里！如今这只险些把我脑袋留住的大南瓜早已小有名气，到了万圣节之夜，邻居们一定会闻讯围到我们家门廊旁，抢着和台阶上这只亮着暖光的“明星南瓜”合影留念！我们可以用转折词顺畅切换氛围：然而到了万圣节之夜，邻居们都聚集在我们家门廊旁，兴致勃勃地与台阶上那只亮着暖光的“明星南瓜”合影留念。这一句，画面温暖璀璨，顺势把少年的窘迫彻底转化成了收获欢笑的自豪。那第八句我们可以这样写：',
    '主句加上宾语从句干脆地结束了兄弟之间的大小之争，句尾用简短俏皮的介词复合结构精准地回扣了第二段忘了称重的伏笔，读起来格外轻松幽默。',
}

FORCE_RERECORD_SEEDS = {
    '今天我们来看二零二一年浙江卷一月的读后续写，我们先来回顾一下原题的剧情。': (425011, 4),
    '爸爸冲进厨房看见这场滑稽场面，我们先来看前半句怎样传神地刻画他的神情。': (291731, 2),
    '而妈妈一直在那里拍摄着这滑稽的一幕。在这里，我们用地点定语从句搭配过去完成时，精准地交代了妈妈一直在录像的事实，悄悄为第二段上传视频埋下了伏笔。': (411201, 3),
    '爸爸和杰森稳住这个沉重的大南瓜。在这里，我们用经典的介词复合结构引出父子俩合力托稳南瓜的画面，精准地照应了原文第四段杰森帮忙托住重量的细节。': (412301, 3),
    '我低下下巴慢慢转动，直到鼻子顺利避开了洞口边缘。在这里，我们用两个连贯动作搭配时间状语从句，把找到正确角度并顺利脱困的过程交代得合情合理。': (413401, 3),
    '前半句使用经典的介词复合结构展现了爸爸和杰森一左一右的默契配合，后半句用连贯动作搭配时间状语从句，稳稳地破解了前文鼻子挡路的难题，读起来真实又可信。': (414501, 3),
    '主句用软木塞的生动比喻巧妙地回扣了前文，紧接着用现在分词短语交代满头果肉的搞笑细节，再用时间从句定格全屋如释重负的笑声，喜剧效果十足。': (415601, 3),
    '妈妈依然笑着，轻轻拍了拍我的肩膀。在这里，我们用简洁的现在分词自然地承接满屋欢笑，再配上一个轻拍肩膀的动作，母子间的温情瞬间溢满画面。': (416701, 3),
    '爸爸定下了一条规矩，自己挑选的南瓜，不论多大，必须得自己扛着回家。作为家里的老大，我很有优势，去年我就独自扛回了一个重达八十五磅的大南瓜。': (517709, 6),
    '时间继续往前走，视频是万圣节前的星期一发到网上的，转眼就到了大家期盼的万圣节之夜！我们回看原文第一段第一句，万圣节雕南瓜是我们家的传统。当初忙着掏空大南瓜，就是为了在万圣节当晚点亮它、摆在门廊前迎接邻里！如今这只险些把我脑袋留住的大南瓜早已小有名气，到了万圣节之夜，邻居们一定会闻讯围到我们家门廊旁，抢着和台阶上这只亮着暖光的“明星南瓜”合影留念！我们可以用转折词顺畅切换氛围：然而到了万圣节之夜，邻居们都聚集在我们家门廊旁，兴致勃勃地与台阶上那只亮着暖光的“明星南瓜”合影留念。这一句，画面温暖璀璨，顺势把少年的窘迫彻底转化成了收获欢笑的自豪。那第八句我们可以这样写：': (518811, 6),
    '兴致勃勃地和台阶上亮着暖光的明星南瓜拍照合影。在这里，我们用第一处现在分词作伴随状语来写邻居们热切拍照，再用第二处现在分词作后置定语来修饰亮着暖光的南瓜，读起来令人倍感暖心。': (418901, 3),
    '就连杰森也咧嘴笑着承认，我的南瓜是真正的赢家。在这里，我们用副词甚至来突出杰森心服口服的反差感，并借宾语从句圆满地收束了前文的兄弟比赛。': (425023, 4),
    '主句加上宾语从句干脆地结束了兄弟之间的大小之争，句尾用简短俏皮的介词复合结构精准地回扣了第二段忘了称重的伏笔，读起来格外轻松幽默。': (519917, 6),
    '兄弟之争欢笑落幕，全篇来到最后一句点睛升华！我们要怎么收尾，才能既不空喊大道理，又把整篇故事的温度留住呢？我们回看原文第一段第一句，万圣节雕南瓜是我们家的传统。以前我总是一门心思想着赢过弟弟妹妹、扛回最大的南瓜，可经过这场令人啼笑皆非的大南瓜风波，我终于体会到这份传统真正动人的地方。这里我们可以亮出高考续写极受青睐的部分倒装结构，搭配工整的否定并列对照来点题：直到那一刻，我才真正明白，我们家的传统从来不在于找到最大的南瓜，而在于全家人共同分享的欢笑与温暖。这一句，既自然回扣了开篇第一句的家庭传统，又真诚温暖、贴合生活，读起来格外打动人心。那第十句我们可以这样写：': (425099, 5),
    '直到那一刻我才真正明白。在这里，我们将“只有到那时”这个短语置于句首，触发标准的部分倒装结构，瞬间为全篇收官的温暖感悟注入亮眼的张力。': (421231, 3),
    '全篇压轴使用了经典的部分倒装结构来点明成长感悟，并用工整的否定并列对照，稳稳地回扣了开篇第一句的家庭传统，真挚温暖而又余韵悠长。': (422341, 3),
}
PER_CLIP_VOICE_INPUT = {
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：我把头严严实实套在大南瓜里拔不出来，在密闭的空间里惊慌大喊之后，家里谁会第一时间赶进厨房帮忙？而且厨房里还有哪一件非常关键的事，一直都在悄悄发生呢？先看救兵，前文第一段提到过爸爸，他听到厨房里传出我惊慌的呼喊，一定会快步冲进来！再看另一条关键伏笔，我们回看原文第二段第三句，全家人都围在厨房餐桌旁忙得热火朝天，妈妈则在一旁举着镜头拍摄这场一年一度的活动。妈妈的镜头根本没停，这正是第二段视频发到网上的源头！这里刚好按照时间发生的先后顺序来选择时态。在此之前，妈妈就一直在厨房里拍着这滑稽的一幕，这个更早开始并持续的动作，要用过去完成时；然后，听到我惊慌的呼喊，爸爸快步冲进厨房，发生在后面，就用一般过去时。这样落笔，既自然请出了爸爸这位救兵，又把妈妈一直在录像的线索悄悄埋好。那第一句我们可以这样写：': (
        ('就用一般过去时。这样落笔，', '就用一般过去时。…… 这样落笔，'),
    ),
    '我们先来看题目第一段给我们的开头：其实只过了五六分钟，但感觉却漫长得像过了好久。': (
        ('：其实只过了五六分钟，但感觉却漫长得像过了好久。', '：其实只过了五六分钟，但感觉，却漫长的像过了好久。'),
    ),
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：这段视频在万圣节前的那个星期一发到了网上。': (
        ('：这段视频在万圣节前的那个星期一发到了网上。', '：这段视频，在万圣节前的那个星期一，发到了网上。'),
    ),
    '再听后半句，感受脱困那一刻满屋轻松欢快的气氛是如何瞬间爆发出来的。': (
        ('的气氛是如何', '的气氛，是如何'),
    ),
    '今年很难分出胜负，因为我不知道到底是我挑中的南瓜最大，还是十四岁的弟弟杰森挑选的那个南瓜最大。尴尬的是，等到把南瓜里面的果肉掏空后，我们才想起应该先给南瓜称重；不过我铁了心，非要证明自己才是赢家。': (
        ('杰森', '洁森'),
    ),
    '爸爸和杰森稳住这个沉重的大南瓜。在这里，我们用经典的介词复合结构引出父子俩合力托稳南瓜的画面，精准地照应了原文第四段杰森帮忙托住重量的细节。': (
        ('杰森', '洁森'),
    ),
    '前半句使用经典的介词复合结构展现了爸爸和杰森一左一右的默契配合，后半句用连贯动作搭配时间状语从句，稳稳地破解了前文鼻子挡路的难题，读起来真实又可信。': (
        ('杰森', '洁森'),
    ),
    '时间继续往前走，视频是万圣节前的星期一发到网上的，转眼就到了大家期盼的万圣节之夜！我们回看原文第一段第一句，万圣节雕南瓜是我们家的传统。当初忙着掏空大南瓜，就是为了在万圣节当晚点亮它、摆在门廊前迎接邻里！如今这只险些把我脑袋留住的大南瓜早已小有名气，到了万圣节之夜，邻居们一定会闻讯围到我们家门廊旁，抢着和台阶上这只亮着暖光的“明星南瓜”合影留念！我们可以用转折词顺畅切换氛围：然而到了万圣节之夜，邻居们都聚集在我们家门廊旁，兴致勃勃地与台阶上那只亮着暖光的“明星南瓜”合影留念。这一句，画面温暖璀璨，顺势把少年的窘迫彻底转化成了收获欢笑的自豪。那第八句我们可以这样写：': (
        ('“明星南瓜”', '明星南瓜'),
    ),
    '就连杰森也咧嘴笑着承认，我的南瓜是真正的赢家。在这里，我们用副词甚至来突出杰森心服口服的反差感，并借宾语从句圆满地收束了前文的兄弟比赛。': (
        ('杰森', '洁森'),
    ),
    '兄弟之争欢笑落幕，全篇来到最后一句点睛升华！我们要怎么收尾，才能既不空喊大道理，又把整篇故事的温度留住呢？我们回看原文第一段第一句，万圣节雕南瓜是我们家的传统。以前我总是一门心思想着赢过弟弟妹妹、扛回最大的南瓜，可经过这场令人啼笑皆非的大南瓜风波，我终于体会到这份传统真正动人的地方。这里我们可以亮出高考续写极受青睐的部分倒装结构，搭配工整的否定并列对照来点题：直到那一刻，我才真正明白，我们家的传统从来不在于找到最大的南瓜，而在于全家人共同分享的欢笑与温暖。这一句，既自然回扣了开篇第一句的家庭传统，又真诚温暖、贴合生活，读起来格外打动人心。那第十句我们可以这样写：': (
        ('部分倒装', '部分到装'),
        ('温度留住呢？我们回看原文', '温度留住呢？…… 我们回看原文'),
        ('打动人心。那第十句', '打动人心。…… 那第十句'),
    ),
    '直到那一刻我才真正明白。在这里，我们将“只有到那时”这个短语置于句首，触发标准的部分倒装结构，瞬间为全篇收官的温暖感悟注入亮眼的张力。': (
        ('部分倒装', '部分到装'),
    ),
    '全篇压轴使用了经典的部分倒装结构来点明成长感悟，并用工整的否定并列对照，稳稳地回扣了开篇第一句的家庭传统，真挚温暖而又余韵悠长。': (
        ('压轴', '压宙'),
        ('部分倒装', '部分到装'),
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
    '第一段': '第一段 · 父子齐心，巧解南瓜困局',
    '第二段': '第二段 · 视频走红，悟透家风真谛',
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
        initial_prompt='二零二一年浙江卷一月、读后续写、大南瓜里的万圣节、不论多大、必须得自己扛着回家、杰森、万圣节、雕南瓜、八十五磅、果肉、称重、软木塞、洞口边缘、滑稽的一幕、强忍着笑意、盲目硬拔、如释重负、亲友和同学、欢快的留言、闷声大喊、门廊、明星南瓜、合影留念、读起来格外轻松幽默、家庭传统、压轴、部分倒装结构、余韵悠长、清清楚楚、在此之前、这样落笔、题目已经给出的第二段开头、过去完成时、一般过去时、现在分词短语、介词复合结构、地点定语从句、伴随状语、结果状语、后置定语、宾语从句、时间状语从句。',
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
        ultra_xijie = stripped_exp.endswith('重量的细节')
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('试一试', '拼完整', '过去完成时', '一般过去时', '伴随状语', '部分倒装', '余韵悠长', '重量的细节'))
        neutral_tail = bool(stripped_exp) and (stripped_exp[-1] in '么吧了的呢啊着' or stripped_exp.endswith('一下'))
        if ultra_chu:
            min_lcd, min_span, min_db = 0.17, 0.22, -14.5
        elif ultra_shi:
            min_lcd, min_span, min_db = 0.16, 0.21, -16.5
        elif ultra_xijie:
            min_lcd, min_span, min_db = 0.14, 0.18, -18.5
        elif strict_tail:
            min_lcd, min_span, min_db = 0.13, 0.16, -20.5
        elif neutral_tail:
            min_lcd, min_span, min_db = 0.055, 0.11, -23.0
        else:
            min_lcd, min_span, min_db = 0.10, 0.12, -23.0
        tail_acoustic_ok = bool((last_char_dur >= min_lcd) and (tail_active_span >= min_span) and (tail_rel_db >= min_db))
        tail_info = {
            'last_char_dur': last_char_dur,
            'tail_active_span': tail_active_span,
            'tail_rel_db': tail_rel_db,
            'strict': strict_tail or ultra_chu or ultra_shi or ultra_xijie,
        }
        if tail_acoustic_ok and (ultra_chu or ultra_shi or ultra_xijie):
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
            if ultra_xijie and not (len(t_py) >= 2 and t_py[-1] == 'jie' and t_py[-2] == 'xi'):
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
        res = check_span('读后续写', r'读后续写', 0.04, 55, (0.48, 1.15))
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
                if med_r > 1.12 or p90_r > 1.24:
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
        res_cj = check_span('承接第二段', r'承接第二段', 0.04, 75, (0.55, 1.45))
        check_span('顺畅地承接第二段', r'顺畅[地的]承接第二段', 0.05, 80, (0.90, 2.30))
        if res_cj is not None and res_cj[1] < len(char_spans):
            after_gap = round(char_spans[res_cj[1]][1] - char_spans[res_cj[1] - 1][2], 3)
            cadence_info['承接第二段']['after_gap'] = after_gap
            if after_gap < 0.12:
                cadence_ok = False

    if '部分倒装结构' in expected_text:
        check_span('部分倒装结构', r'部分[倒道到导盗岛][装庄状撞妆]结构', 0.025, 42, (0.68, 1.50))

    if '来选择时态' in expected_text:
        check_span('来选择时态', r'来选[择则][时实十是食石识][态太台泰胎]', 0.04, 70, (0.55, 1.55))

    if '后半句主句' in expected_text:
        check_span('后半句主句', r'后半[句剧聚]主[句剧聚]', 0.04, 55, (0.55, 1.45))

    if '地点定语从句' in expected_text:
        res_dd = check_span('地点定语从句', r'地点定[语与雨]从[句具巨剧聚]', 0.04, 65, (0.85, 1.85))
        if res_dd is not None:
            s_i, e_i = res_dd
            t0_dd = max(0.0, char_spans[s_i][1] - 0.15)
            t1_dd = min(len(samples) / sr, char_spans[e_i - 1][2] + 0.25)
            sl_dd = audio_16k[int(t0_dd * 16000):int(t1_dd * 16000)]
            dd_segs, _ = model.transcribe(sl_dd, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            dd_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in dd_segs)))))
            dd_py = [_norm_py(p) for p in lazy_pinyin(dd_zh, style=Style.NORMAL)]
            cadence_info['地点定语从句']['unbiased_zh'] = dd_zh
            cadence_info['地点定语从句']['unbiased_py'] = dd_py
            ok_dd = any(
                dd_py[i:i + 4] == ['di', 'dian', 'ding', 'yu']
                and dd_py[i + 4] in ('cong', 'chong', 'zhong')
                and dd_py[i + 5] in ('ju', 'jiu', 'qu')
                for i in range(max(0, len(dd_py) - 5))
            )
            if not ok_dd:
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
            base_z = _voiced_f0s(samples, sr, max(0.0, char_spans[res_z[0]][1] - 6.0), char_spans[res_z[0]][1])
            z_f0 = _voiced_f0s(samples, sr, char_spans[res_z[0]][1], char_spans[res_z[1] - 1][2])
            if len(base_z) >= 6 and len(z_f0) >= 5:
                z_med_r = round(float(np.median(z_f0) / np.median(base_z)), 3)
                cadence_info['这样落笔']['f0_med_ratio'] = z_med_r
                if z_med_r > 1.15:
                    cadence_ok = False

    if '软木塞' in expected_text:
        check_span('软木塞', r'软[木目幕][塞赛腮]', 0.05, 70, (0.35, 1.25))

    if '称重' in expected_text:
        check_span('称重', r'[称成城撑][重众中仲]', 0.05, 70, (0.25, 1.00))

    if '生动比喻' in expected_text:
        check_span('生动比喻', r'生动比[喻语与玉遇]', 0.03, 45, (0.42, 1.25))

    if '读起来格外轻松幽默' in expected_text:
        check_span('读起来格外轻松幽默', r'读起来格外轻松[幽默忧魔优默]{2}', 0.025, 35, (1.05, 2.25))
    elif '轻松幽默' in expected_text:
        check_span('轻松幽默', r'轻松[幽默忧魔优默]{2}', 0.03, 45, (0.42, 1.30))

    if '不论多大' in expected_text:
        check_span('必须得自己扛着回家', r'必须[得地的]自己[扛抗杠][着这]回家', 0.04, 60, (1.05, 2.35))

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

    if '回扣开篇' in expected_text:
        check_span('回扣开篇', r'[回会][扣口][开凯][篇偏片]', 0.03, 45, (0.42, 1.25))

    if '明星南瓜' in expected_text:
        matches_mn = list(re.finditer(r'明[星新心]南瓜', heard_str))
        if not matches_mn:
            cadence_ok = False
            cadence_info['明星南瓜'] = 'NOT_MATCHED'
        else:
            mn_list = []
            for m_mn in matches_mn:
                s_i, e_i = m_mn.start(), m_mn.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                mn_list.append({'max_gap': mg, 'valley_ms': val_ms, 'dur': dur})
                if mg > 0.03 or val_ms > 45 or not (0.42 <= dur <= 1.25):
                    cadence_ok = False
            cadence_info['明星南瓜'] = mn_list

    if '余韵悠长' in expected_text:
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.04, 70, (0.55, 1.55))
        if res is not None:
            s_i, e_i = res
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.3, char_spans[s_i][1]))
            end_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_f0) >= 6 and len(end_f0) >= 5:
                er = round(float(np.median(end_f0) / np.median(base_f0)), 3)
                cadence_info['余韵悠长']['end_f0_ratio'] = er
                if er > 1.10:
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
    """Download any reusable recordings from previous runs (including shared closing lines from Ep 1 & Ep 7)."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {}
    pinned[48239070460] = 'snow-final-'
    pinned[48858107644] = 'small-steps-'
    pinned[49710846522] = 'mothers-day-breakfast-'
    pinned[49785352490] = 'pumpkin-halloween-'
    pinned[49802508593] = 'pumpkin-halloween-'
    pinned[49824371482] = 'pumpkin-halloween-'
    pinned[50015731706] = 'pumpkin-halloween-'
    pinned[50053466061] = 'pumpkin-halloween-'
    pinned[50057059064] = 'pumpkin-halloween-'
    pinned[50216440287] = 'pumpkin-halloween-'
    try:
        runs = api('workflows/gaokao-pumpkin-halloween-final.yml/runs?per_page=20')
        for item in runs.get('workflow_runs', []):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure'):
                pinned[item['id']] = 'pumpkin-halloween-'
    except Exception as exc:
        print('No prior pumpkin-halloween runs yet:', exc, flush=True)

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
            if text in STEADY_BARITONE_CLIPS and metadata.get('opening_ref') != 'take1-steady-a':
                continue
            if text in WARM_HUMAN_CLIPS and metadata.get('opening_ref') != 'warm-human-v4':
                continue
            if text in NATURAL_BARITONE_V6_CLIPS and metadata.get('opening_ref') != 'natural-baritone-v6':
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

    opening_prompt = None
    if STEADY_OPENING_REF.is_file():
        op_audio, op_sr = sf.read(STEADY_OPENING_REF, dtype='float32')
        assert op_sr == RATE and op_audio.ndim == 1, (op_sr, op_audio.shape)
        opening_prompt = model.create_voice_clone_prompt(ref_audio=(op_audio, RATE), ref_text=STEADY_OPENING_TEXT)
        print(f'Loaded steady baritone anchor: {STEADY_OPENING_REF.name} ({len(op_audio)/RATE:.2f}s)', flush=True)

    prof = profile('zh')

    for t in texts:
        k = clipkey('zh', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = _expected_voice_input(t)
        is_steady = t in STEADY_BARITONE_CLIPS
        is_warm = t in WARM_HUMAN_CLIPS
        is_v6 = t in NATURAL_BARITONE_V6_CLIPS
        is_natural_expr = t in NATURAL_EXPRESSIVE_CLIPS
        has_colon_quote = is_natural_expr and ('：' in t)
        # ANTI-POLARIZATION: ALWAYS use user's REAL warm lecture voice (prompt), NEVER flat opening_prompt!
        use_prompt = opening_prompt if (is_steady and opening_prompt is not None) else prompt
        max_attempts = 16 if (is_v6 or is_natural_expr) else (14 if is_warm else 12)
        expr_candidates = []
        warm_candidates = []
        v6_candidates = []
        last_reason = ''
        def _trim_mem():
            gc.collect()
            try:
                ctypes.CDLL('libc.so.6').malloc_trim(0)
            except Exception:
                pass
        for attempt in range(max_attempts):
            _trim_mem()
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (10101 if t.startswith('今天我们来看') else (int(k[:6], 16) + 85123))
            torch.manual_seed(base_seed + attempt * 997)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=voice_input, language='Chinese', voice_clone_prompt=use_prompt,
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
            min_expr_dur = max(3.60, units * 0.145)
            if is_natural_expr and dur_s < min_expr_dur:
                last_reason = f'too_rushed_unemotional(dur={dur_s:.2f}s<{min_expr_dur:.2f}s)'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            if is_v6:
                if units >= 120:
                    min_v6_dur, max_v6_dur, target_v6_dur = units * 0.168, units * 0.228, units * 0.190
                else:
                    min_v6_dur, max_v6_dur, target_v6_dur = units * 0.160, units * 0.235, units * 0.186
                if dur_s < min_v6_dur or dur_s > max_v6_dur:
                    last_reason = f'pace_v6(dur={dur_s:.2f}s not in [{min_v6_dur:.2f},{max_v6_dur:.2f}],cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            elif is_warm:
                if units >= 120:
                    min_warm_dur, target_warm_dur = units * 0.172, units * 0.194
                elif t.startswith('今天我们来看'):
                    min_warm_dur, target_warm_dur = 6.15, 6.65
                else:
                    min_warm_dur, target_warm_dur = units * 0.168, units * 0.186
                if dur_s < min_warm_dur:
                    last_reason = f'too_rushed_warm(dur={dur_s:.2f}s<{min_warm_dur:.2f}s,cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            breath_gain = 2.75 if (is_v6 and '轻松幽默' in t) else (2.65 if is_v6 else (2.25 if (is_warm and units >= 180) else (2.0 if units >= 180 else 1.6)))
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * breath_gain, -1.0, 1.0), sr):
                last_reason = 'breath'
                continue
            # GOLDEN-MIDDLE WARM HUMAN ENGINE (v4): rich 抑扬顿挫 + unhurried natural pace + moderate anti-falsetto (ZERO robotic polarization!)
            half_f0 = []
            win_max_med = 0.0
            win_max_p75 = 0.0
            f1_med = 0.0
            h_med = 0.0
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
                if is_natural_expr:
                    if f0_med > 165.0 or f0_p90 > 214.0:
                        last_reason = f'high_pitch_falsetto(med={f0_med:.1f}Hz,p90={f0_p90:.1f}Hz,ref={ref_f0_med:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if f0_med < 112.0 or f0_span < 45.0 or f0_iqr < 20.0:
                        last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,span={f0_span:.1f}Hz,iqr={f0_iqr:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    first_f0 = _voiced_f0s(x, sr, 0.0, dur_s * 0.44)
                    half_f0 = _voiced_f0s(x, sr, dur_s * 0.44, dur_s)
                    if len(half_f0) >= 6:
                        h_med = float(np.median(half_f0))
                        h_p90 = float(np.percentile(half_f0, 90))
                        f1_med = float(np.median(first_f0)) if len(first_f0) >= 6 else f0_med
                        if h_med > 168.0 or h_p90 > 218.0:
                            last_reason = f'second_half_falsetto(med={h_med:.1f}Hz,p90={h_p90:.1f}Hz)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                        lift_ratio = 0.99 if ('！' in voice_input and units <= 38) else 0.86
                        if has_colon_quote and h_med < max(112.0, f1_med * lift_ratio):
                            last_reason = f'flat_quote_no_warm_lift(h1={f1_med:.1f}Hz,h2={h_med:.1f}Hz,dur={dur_s:.2f}s)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                elif is_v6:
                    # NATURAL BARITONE v6: Anchored to Ep 15 Gold (med=121.5Hz) — expressive rhythmic baritone, ZERO 太监音, ZERO robot!
                    min_iqr_v6 = 24.0 if ('画面温暖璀璨' in t) else (20.0 if units >= 30 else 17.0)
                    min_span_v6 = 50.0 if ('画面温暖璀璨' in t) else 44.0
                    if f0_med < 112.0 or f0_iqr < min_iqr_v6 or f0_span < min_span_v6:
                        last_reason = f'flat_robotic_v6(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if f0_med > 129.0 or f0_p75 > 162.0 or f0_p90 > 198.0:
                        last_reason = f'high_pitch_eunuch_v6(med={f0_med:.1f}Hz,p75={f0_p75:.1f}Hz,p90={f0_p90:.1f}Hz,iqr={f0_iqr:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if dur_s >= 22.0:
                        h2_f0 = _voiced_f0s(x, sr, dur_s * 0.50, dur_s)
                        if len(h2_f0) >= 10:
                            h2_med = float(np.median(h2_f0))
                            h2_iqr = float(np.percentile(h2_f0, 75) - np.percentile(h2_f0, 25))
                            min_h2_iqr = 22.0 if ('画面温暖璀璨' in t) else 19.0
                            if h2_med < 110.0 or h2_iqr < min_h2_iqr:
                                last_reason = f'h2_flat_v6(h2_med={h2_med:.1f}Hz,h2_iqr={h2_iqr:.1f}Hz)'
                                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                                continue
                    win_bad = ''
                    win_med_lim = 156.0
                    win_p75_lim = 176.0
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
                            if wm > win_med_lim or wp75 > win_p75_lim:
                                win_bad = f'local_eunuch_v6@{t_cur:.1f}s(med={wm:.1f}Hz,p75={wp75:.1f}Hz)'
                                break
                        t_cur += 0.8
                    if not win_bad and dur_s >= 3.2:
                        tf0 = _voiced_f0s(x, sr, max(0.0, dur_s - 3.0), dur_s)
                        if len(tf0) >= 6:
                            tm = float(np.median(tf0))
                            tp75 = float(np.percentile(tf0, 75))
                            if tm > 146.0 or tp75 > 164.0:
                                win_bad = f'tail_eunuch_v6(med={tm:.1f}Hz,p75={tp75:.1f}Hz)'
                    if win_bad:
                        last_reason = win_bad
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                else:
                    min_iqr = 20.0 if units >= 30 else 17.0
                    min_span = 44.0 if units >= 30 else 36.0
                    if is_warm and (f0_med < 98.0 or f0_iqr < min_iqr or f0_span < min_span):
                        last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if f0_med > 162.0 or f0_p75 > 190.0 or f0_p90 > 235.0:
                        last_reason = f'high_pitch_falsetto(med={f0_med:.1f}Hz,p75={f0_p75:.1f}Hz,p90={f0_p90:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    win_bad = ''
                    win_med_lim = 186.0
                    win_p75_lim = 208.0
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
                            if t_cur == 0.0 and t.startswith('妈妈依然笑着') and (wm > 178.0 or wp75 > 198.0):
                                win_bad = f'opening_mama_falsetto(med={wm:.1f}Hz,p75={wp75:.1f}Hz)'
                                break
                            if wm > win_med_lim or wp75 > win_p75_lim:
                                win_bad = f'local_falsetto@{t_cur:.1f}s(med={wm:.1f}Hz,p75={wp75:.1f}Hz)'
                                break
                        t_cur += 0.8
                    if not win_bad and dur_s >= 3.2:
                        tf0 = _voiced_f0s(x, sr, max(0.0, dur_s - 3.0), dur_s)
                        if len(tf0) >= 6:
                            tm = float(np.median(tf0))
                            tp75 = float(np.percentile(tf0, 75))
                            if tm > 178.0 or tp75 > 200.0:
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
            if is_natural_expr:
                target_dur = max(4.1, units * 0.172)
                cand_seed = base_seed + attempt * 997
                h_score = abs(dur_s - target_dur) * 6.0 + (abs(h_med - 142.0) * 0.25 if len(half_f0) >= 6 else 0.0)
                expr_candidates.append((h_score, cand_seed, x.copy(), len(removed), detail, dur_s))
                print(f'  [EXPR CAND {len(expr_candidates)}/3 seed={cand_seed} dur={dur_s:.2f}s h1={f1_med:.1f}Hz h2={h_med:.1f}Hz score={h_score:.2f}]', flush=True)
                if len(expr_candidates) < 3 and attempt < max_attempts - 1:
                    continue
                expr_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = expr_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST EXPR CAND seed={best_seed} dur={dur_s:.2f}s out of {len(expr_candidates)}]', flush=True)
            elif is_v6:
                cand_seed = base_seed + attempt * 997
                need_cands = 3 if units <= 70 else 2
                target_iqr_v6 = 31.0 if ('画面温暖璀璨' in t) else 29.0
                v6_score = (
                    abs(dur_s - target_v6_dur) * 2.5
                    + abs(f0_med - 121.5) * 1.35
                    + abs(f0_iqr - target_iqr_v6) * 0.85
                    + max(0.0, win_max_p75 - 156.0) * 2.0
                    + max(0.0, win_max_med - 142.0) * 1.6
                    + len(removed) * 0.65
                )
                v6_candidates.append((v6_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_med, win_max_p75))
                print(f'  [V6 CAND {len(v6_candidates)}/{need_cands} seed={cand_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={f0_med:.1f}Hz iqr={f0_iqr:.1f}Hz wm={win_max_med:.1f}Hz wp75={win_max_p75:.1f}Hz score={v6_score:.1f}]', flush=True)
                early_gold = (units >= 150 and v6_score <= 18.0)
                if not early_gold and len(v6_candidates) < need_cands and attempt < max_attempts - 1:
                    continue
                v6_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwm, bwp = v6_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST V6 CAND seed={best_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={bmed:.1f}Hz iqr={biqr:.1f}Hz wm={bwm:.1f}Hz wp75={bwp:.1f}Hz out of {len(v6_candidates)}]', flush=True)
            elif is_warm:
                cand_seed = base_seed + attempt * 997
                w_score = (
                    abs(dur_s - target_warm_dur) * 3.2
                    + abs(f0_iqr - 30.0) * 1.0
                    + abs(f0_med - 142.0) * 0.55
                    + max(0.0, win_max_p75 - 195.0) * 0.9
                    + len(removed) * 0.6
                )
                warm_candidates.append((w_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_p75))
                print(f'  [WARM CAND {len(warm_candidates)}/2 seed={cand_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={f0_med:.1f}Hz iqr={f0_iqr:.1f}Hz wp75={win_max_p75:.1f}Hz score={w_score:.1f}]', flush=True)
                if len(warm_candidates) < 2 and attempt < max_attempts - 1:
                    continue
                warm_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwp = warm_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST WARM CAND seed={best_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={bmed:.1f}Hz iqr={biqr:.1f}Hz wp75={bwp:.1f}Hz out of {len(warm_candidates)}]', flush=True)
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                seconds=len(x) / sr, removed_breaths=len(removed),
                cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                synthesis_input=voice_input,
                rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                opening_ref='natural-baritone-v6' if is_v6 else ('warm-human-v4' if is_warm else ('take1-steady-a' if (is_steady and opening_prompt is not None) else None)),
            ))
            print(f'[ZH OK attempt={attempt+1} breaths={len(removed)}] {k} {t} | spoken={voice_input} -> {detail}', flush=True)
            _trim_mem()
            break
        else:
            if is_natural_expr and expr_candidates:
                expr_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = expr_candidates[0]
                sf.write(wav, x, sr, subtype='PCM_16')
                save(meta, dict(
                    text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                    lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                    seconds=len(x) / sr, removed_breaths=best_removed,
                    cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                    synthesis_input=voice_input,
                    rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                    opening_ref=None,
                ))
                print(f'[ZH OK fallback best expr cand seed={best_seed} dur={dur_s:.2f}s] {k} {t}', flush=True)
                _trim_mem()
            elif is_v6 and v6_candidates:
                v6_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwm, bwp = v6_candidates[0]
                sf.write(wav, x, sr, subtype='PCM_16')
                save(meta, dict(
                    text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                    lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                    seconds=len(x) / sr, removed_breaths=best_removed,
                    cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                    synthesis_input=voice_input,
                    rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                    opening_ref='natural-baritone-v6',
                ))
                print(f'[ZH OK fallback best v6 cand seed={best_seed} dur={dur_s:.2f}s med={bmed:.1f}Hz iqr={biqr:.1f}Hz wm={bwm:.1f}Hz wp75={bwp:.1f}Hz] {k} {t}', flush=True)
                _trim_mem()
            elif is_warm and warm_candidates:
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
                _trim_mem()
            else:
                raise ValueError(f'zh recording failed after {max_attempts} ASR-checked attempts ({last_reason}): {t}')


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
    doc.add_heading('大南瓜里的万圣节 · 同步逐字稿（2021 浙江卷（1月））', level=0)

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
    mp4 = work / '01-pumpkin-halloween-full.mp4'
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
    docx_path = work / '03-pumpkin-halloween-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x23',
        title='大南瓜里的万圣节',
        paper='2021年 浙江卷（1月）',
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
        series_edition='pumpkin-halloween-v4-4k-gold',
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
