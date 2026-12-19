"""Synthesize, ASR-verify (heartfelt golden-middle + anti-drop/anti-tail-clip/zero-breath/anti-falsetto), mix, verify, and export Episode 14 (2021 Zhejiang June - 第一份工钱里的成长)."""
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

STEADY_OPENING_REF = HERE.parent / '逐篇详讲' / '开篇稳重参考_take1.wav'
STEADY_OPENING_TEXT = '今天我们来看二零二六年新课标二卷的读后续写，我们先来回顾一下原题的剧情。'

# ANTI-POLARIZATION RULE (Ep 14 v4): NEVER use flat 5s opening_prompt (STEADY_OPENING_REF) — it creates a cold, rushing robot!
# ALL clips clone from the user's REAL warm, expressive lecture voice (prompt), with Golden-Middle expressiveness + moderate anti-falsetto!
STEADY_BARITONE_CLIPS = set()

# Ep 11 v5 Heartfelt Golden-Middle Expressive Clips: real warm voice + unhurried pacing + warm lift + multi-candidate best pick!
NATURAL_EXPRESSIVE_CLIPS = {
    '回到家里，爸爸欣慰地说：“有一份工作是迈向成长的一大步，我真高兴你能为家里出一份力。”',
    '我心里越想越委屈，觉得把自己的血汗钱交出去补贴家用实在太不公平了。原题的剧情就停在这里。',
    '我们先来看题目第一段给我们的开头：工钱终于发下来了。',
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：我立刻明白了父母在担心什么。',
    '“我愿意贴补家用，并且重返农田继续工作。”在这里，我们用简短真挚的直接引语，同时回应了分担家用和农场续工两处前文线索，读来格外令人动容。',
    '然后我们再看我们写的这句话：收起内心的倔强，我把钞票放到桌上诚恳地说：“我愿意为家里出一份力，并且重返农田继续工作。”',
}

# Calm, expressive, zero-breath long narration clips (Ep 14 Items 12-16: NO rushing, NO panting!)
CALM_NARRATION_CLIPS = {
    '少年把心里的怨气嘟囔出来之后，接下来我们就要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：我立刻明白了父母在担心什么。既然第二段开场就是我立刻明白了父母在担心什么，那么第一段最后一句，就必须把爸爸妈妈此刻担忧的神情清楚地亮在画面上！我们回看原文第六段第二句，前文我满脑子觉得让我交出自己的钱并不公平，如今这番带着怨气的话脱口而出，听在操劳半辈子的父母耳中，他们没有发火责骂，而是心里一沉。于是我们可以这样收尾：听到我带着怨气的话，妈妈一下子沉默了下来，爸爸也轻轻叹了口气，和妈妈交换了一个担忧的眼神。这一笔，用无声的沉默、叹气与担忧的眼神收尾，与第二段开头严丝合缝。那第五句我们可以这样写：',
}

# Ep 14 v4 Warm Expressive Human Clips (ONLY 2 untouched clean v4 clips — byte-for-byte reused for ZERO regression!)
WARM_HUMAN_CLIPS = {
    '再看后半句的对比从句，细看爸爸的反应如何严丝合缝地衔接上第二段给出的开头。',
    '想明白父母的良苦用心之后，怎样写才能让少年的转变真实可信、直击人心呢？切记不要干巴巴地写“我觉得自己错了”，而要把镜头拉近，给爸爸一个具体的细节特写！我们回看原文第二段第一句，前面明确写过爸爸的职业：他是一名牲畜运输卡车司机。长年累月握着沉重的方向盘、风里来雨里去装卸奔波，爸爸放在餐桌上的那双手一定早已布满老茧、粗糙不堪！对比自己才在田里劳作了两周就喊累叫屈，少年心里怎能不翻江倒海呢？于是我们可以写：“看着爸爸因常年驾驶牲畜运输卡车而变得粗糙的双手，我心里涌起深深的愧疚。”这一笔，借卡车司机那双粗糙的大手，巧妙呼应了前文关于他职业的伏笔，胜过千言万语的空洞说教。那第七句我们可以这样写：',
}

# Retired v5 set (replaced by ZERO-POLARIZATION NATURAL_BARITONE_V6_CLIPS!)
LIVELY_TEACHER_CLIPS = set()

# Ep 14 v6 ZERO-POLARIZATION NATURAL BARITONE (anchored to Ep 15 Gold med=121.5Hz: warm, expressive, rhythmic masculine baritone — ZERO 太监音, ZERO robot, crisp 4th-tone 看 kàn, ZERO breath!)
# EXACT 13 affected clips (Opening + 6 v4 clips + 6 v5 clips); ALL other ~87 clean v1/v4 clips stay 100% byte-for-byte untouched!
NATURAL_BARITONE_V6_CLIPS = {
    '今天我们来看二零二一年浙江卷六月的读后续写，我们先来回顾一下原题的剧情。',
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：我立刻明白了父母在担心什么。这一句直接把第一段的脉络倒推出来了——既然第二段开场就是我立刻明白了父母在担心什么，那么第一段必须稳稳完成三个过渡：先写我数着两周除草挣来的崭新钞票满心自豪，却很快想起爷爷当年收走爸爸工钱的往事，害怕辛苦钱被拿去贴补家用；再写傍晚我紧攥着信封走进爸爸妈妈坐着的厨房，自然把双亲请到同一场景；最后写爸爸问起农场是否还有工作可做时，我带着怨气嘟囔交出工钱不公平，妈妈骤然沉默、爸爸轻叹着与她交换担忧的眼神，自然衔接到第二段开头。',
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：盼了整整两周的工钱终于发下来了，拿到人生第一笔收入时，这个十三岁少年的第一反应应该是什么呢？我们回看原文第四段第六句，前面特意写到，这份工作很累，但我一直盼着领工钱。所以工钱真正握在手里那一刻，他心里涌起的第一个情绪，一定是沉甸甸的成就感与自豪！这里刚好按照时间发生的先后顺序来选择时态。顶着酷暑喷了两周的除草剂，然后挣到了期待已久的工钱。这件事发生在更早之前，所以要使用过去完成时。此刻数着崭新的钞票、自豪地笑了起来，发生在后面，就用一般过去时。这样落笔，既自然接住了盼着领工钱的伏笔，又为后面的情绪反转埋下漂亮对比。那第一句我们可以这样写：',
    '这句开头已经把第二段的走向大体定住了：先点破父母并非图我的那点工钱，而是担心我在成长中学会逃避家庭责任；再借爸爸常年开牲畜运输卡车而磨得粗糙的双手，触发我内心的愧疚，用让步倒装，向沉默寡言、十四岁起便毫无怨言撑起全家的爸爸致敬；接着写我收起倔强把钞票放上餐桌，诚恳表态愿意贴补家用、重返农田，妈妈释怀微笑、爸爸自豪推回大半工钱只留一小份；最后用部分倒装点睛，领悟到，超越爸爸从来都不只是学业上的成功，更是传承他那份默默奉献的精神。',
    '顺着爸爸那双粗糙的大手，少年的思绪自然而然地回到了爸爸一路走来的辛苦岁月。我们回看原文第一段第三句，爸爸只读到八年级，从十四岁起，他便开始工作，一干就是几十年！而且爸爸性格安静、不善言辞，从来没有把辛苦挂在嘴边，却默默扛起了全家的柴米油盐，让儿子能够无忧无虑地打球、看书、吹长号。一想到自己刚才竟还觉得不公平，对比之下，那点委屈立刻显得可笑又刺眼！在这里，我们还可以使用高考阅卷老师非常喜欢的让步倒装句式：尽管爸爸平时沉默寡言，他却从十四岁起便默默撑起这个家，从未有过半句怨言。这一句，既用漂亮的让步倒装提升了整段句法层次，又深情致敬了父亲半辈子的无声付出。那第八句我们可以这样写：',
    '句首用漂亮的让步倒装精准呼应爸爸安静少言的性格，主句以过去完成时浓缩他从十四岁起撑起全家的半生辛劳，句式亮眼且情感极具分量。',
    '看到儿子放下倔强、主动把钞票摆上餐桌，爸爸妈妈的担忧自然烟消云散，他们会怎么回应呢？这里千万要守住人物性格！我们回看原文第一段第二句，爸爸从始至终都是一个安静沉默的父亲，不爱讲大道理，而是用行动表达深沉的爱。他心里明白孩子辛苦了两周，不会像当年爷爷那样把钱全拿走，但为了尊重儿子想为家里出力的这份长大后的心意，他会自豪地留下一小份作为象征，再把大部分钱轻轻推回儿子面前！于是我们可以这样写：妈妈如释重负地露出了笑容；爸爸自豪地把大部分钞票推回我面前，只留下一小份。这一笔，完全贴合爸爸沉稳少言的人设，无声的举动里满是父爱的克制、尊重与自豪。那第十句我们可以这样写：',
    '爸爸自豪地把大部分钱推回来，只收下一小份。在这里，我们用“轻轻推回”搭配句尾的现在分词短语，既贴合爸爸沉默寡言的人设，又把尊重孩子成长的温厚父爱写得淋漓尽致。',
    '写到这里，故事的情感已经完全饱满，最后一句怎么收官，才能让阅卷老师眼前一亮、直接给到满分档呢？千万别随便喊一句“我爱爸爸”就草草结束！我们回看原文第二段第一句，少年最初其实带着一丝年少轻狂，总觉得只读到八年级的爸爸没什么了不起，以为等到高中毕业，自己就能超过他所取得的一切成就。如今历经这第一份工钱的风波，他终于读懂了父亲世界里的真正分量！所以压轴句我们用经典的部分倒装结构直接点睛：直到那一刻，我才真正明白，超越爸爸从来不只是学业有成，更是传承他那份默默的奉献。这一笔，稳稳接住了开篇的年少轻狂，让全篇的成长领悟真挚深沉而又余韵悠长。那最后一句我们可以这样写：',
    '直到那一刻我才真正领悟。在这里，我们将“只有到那时”短语置于句首，触发标准的部分倒装结构，瞬间为全篇收官的成长哲思注入亮眼张力。',
    '超越爸爸绝不仅仅是学业成功，更是他那份默默的付出。在这里，我们用工整的平行对照结构精准回扣原文第二段想要超越爸爸的伏笔，不空喊生硬口号，真挚深沉而又余韵悠长。',
    '全篇压轴处巧借经典部分倒装句式一笔点睛，顺势道出成长领悟，令“学业成功”与“默默奉献”构成鲜明对照，既稳稳回扣开篇超越父亲的伏笔，又让收尾真挚深沉、意味深长。',
    '第二段，从瞬间悟出父母并非图钱、而是担心我逃避家庭责任，到看见爸爸常年开牲畜运输卡车磨得粗糙的双手深感羞愧，以让步倒装，致敬父亲十四岁起便毫无怨言地为家庭默默付出，再写我收起倔强、递上工钱、承诺贴补家用的温情，并且重返农田，妈妈释怀微笑、爸爸自豪推回大半只留一小份，最后借部分倒装点明，超越爸爸不只是学业成功、更是传承他那份默默的奉献，全篇每一处伏笔都严丝合缝。',
}

FORCE_RERECORD_SEEDS = {
    # Preserved Ep 14 v2/v3 untouched rev tags (100% untouched byte-for-byte reuse!)
    '我们先来看题目第一段给我们的开头：工钱终于发下来了。': (11913534, 1),
    '我们按时间发生的先后顺序，一步一步来拼出这句话。最先发生的是在此之前，我顶着辛苦喷了两周除草剂，把这笔工钱挣到手，这个更早完成的动作，要用过去完成时。': (451901, 2),
    '再听后半句主句，看这份担忧如何瞬间冲淡了少年的喜悦。': (773101, 4),
    '地点定语从句自然而然把爸爸妈妈同框请出场，为第二段埋好人物衔接，句尾紧攥信封的动作描写更是把少年生怕钱被收走的心理刻画得十分传神。': (453907, 2),
    '少年把心里的怨气嘟囔出来之后，接下来我们就要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：我立刻明白了父母在担心什么。既然第二段开场就是我立刻明白了父母在担心什么，那么第一段最后一句，就必须把爸爸妈妈此刻担忧的神情清楚地亮在画面上！我们回看原文第六段第二句，前文我满脑子觉得让我交出自己的钱并不公平，如今这番带着怨气的话脱口而出，听在操劳半辈子的父母耳中，他们没有发火责骂，而是心里一沉。于是我们可以这样收尾：听到我带着怨气的话，妈妈一下子沉默了下来，爸爸也轻轻叹了口气，和妈妈交换了一个担忧的眼神。这一笔，用无声的沉默、叹气与担忧的眼神收尾，与第二段开头严丝合缝。那第五句我们可以这样写：': (610307, 5),
    # Untouched clean Ep 14 v4 clips (2 clips — byte-for-byte reused!)
    '再看后半句的对比从句，细看爸爸的反应如何严丝合缝地衔接上第二段给出的开头。': (710305, 6),
    '想明白父母的良苦用心之后，怎样写才能让少年的转变真实可信、直击人心呢？切记不要干巴巴地写“我觉得自己错了”，而要把镜头拉近，给爸爸一个具体的细节特写！我们回看原文第二段第一句，前面明确写过爸爸的职业：他是一名牲畜运输卡车司机。长年累月握着沉重的方向盘、风里来雨里去装卸奔波，爸爸放在餐桌上的那双手一定早已布满老茧、粗糙不堪！对比自己才在田里劳作了两周就喊累叫屈，少年心里怎能不翻江倒海呢？于是我们可以写：“看着爸爸因常年驾驶牲畜运输卡车而变得粗糙的双手，我心里涌起深深的愧疚。”这一笔，借卡车司机那双粗糙的大手，巧妙呼应了前文关于他职业的伏笔，胜过千言万语的空洞说教。那第七句我们可以这样写：': (710523, 9),
    # Ep 14 v6 Zero-Polarization Natural Baritone re-record rev=8 (EXACT 13 clips!)
    '今天我们来看二零二一年浙江卷六月的读后续写，我们先来回顾一下原题的剧情。': (910011, 8),
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：我立刻明白了父母在担心什么。这一句直接把第一段的脉络倒推出来了——既然第二段开场就是我立刻明白了父母在担心什么，那么第一段必须稳稳完成三个过渡：先写我数着两周除草挣来的崭新钞票满心自豪，却很快想起爷爷当年收走爸爸工钱的往事，害怕辛苦钱被拿去贴补家用；再写傍晚我紧攥着信封走进爸爸妈妈坐着的厨房，自然把双亲请到同一场景；最后写爸爸问起农场是否还有工作可做时，我带着怨气嘟囔交出工钱不公平，妈妈骤然沉默、爸爸轻叹着与她交换担忧的眼神，自然衔接到第二段开头。': (910101, 8),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：盼了整整两周的工钱终于发下来了，拿到人生第一笔收入时，这个十三岁少年的第一反应应该是什么呢？我们回看原文第四段第六句，前面特意写到，这份工作很累，但我一直盼着领工钱。所以工钱真正握在手里那一刻，他心里涌起的第一个情绪，一定是沉甸甸的成就感与自豪！这里刚好按照时间发生的先后顺序来选择时态。顶着酷暑喷了两周的除草剂，然后挣到了期待已久的工钱。这件事发生在更早之前，所以要使用过去完成时。此刻数着崭新的钞票、自豪地笑了起来，发生在后面，就用一般过去时。这样落笔，既自然接住了盼着领工钱的伏笔，又为后面的情绪反转埋下漂亮对比。那第一句我们可以这样写：': (910203, 8),
    '这句开头已经把第二段的走向大体定住了：先点破父母并非图我的那点工钱，而是担心我在成长中学会逃避家庭责任；再借爸爸常年开牲畜运输卡车而磨得粗糙的双手，触发我内心的愧疚，用让步倒装，向沉默寡言、十四岁起便毫无怨言撑起全家的爸爸致敬；接着写我收起倔强把钞票放上餐桌，诚恳表态愿意贴补家用、重返农田，妈妈释怀微笑、爸爸自豪推回大半工钱只留一小份；最后用部分倒装点睛，领悟到，超越爸爸从来都不只是学业上的成功，更是传承他那份默默奉献的精神。': (910409, 8),
    '顺着爸爸那双粗糙的大手，少年的思绪自然而然地回到了爸爸一路走来的辛苦岁月。我们回看原文第一段第三句，爸爸只读到八年级，从十四岁起，他便开始工作，一干就是几十年！而且爸爸性格安静、不善言辞，从来没有把辛苦挂在嘴边，却默默扛起了全家的柴米油盐，让儿子能够无忧无虑地打球、看书、吹长号。一想到自己刚才竟还觉得不公平，对比之下，那点委屈立刻显得可笑又刺眼！在这里，我们还可以使用高考阅卷老师非常喜欢的让步倒装句式：尽管爸爸平时沉默寡言，他却从十四岁起便默默撑起这个家，从未有过半句怨言。这一句，既用漂亮的让步倒装提升了整段句法层次，又深情致敬了父亲半辈子的无声付出。那第八句我们可以这样写：': (913910, 15),
    '句首用漂亮的让步倒装精准呼应爸爸安静少言的性格，主句以过去完成时浓缩他从十四岁起撑起全家的半生辛劳，句式亮眼且情感极具分量。': (910717, 8),
    '看到儿子放下倔强、主动把钞票摆上餐桌，爸爸妈妈的担忧自然烟消云散，他们会怎么回应呢？这里千万要守住人物性格！我们回看原文第一段第二句，爸爸从始至终都是一个安静沉默的父亲，不爱讲大道理，而是用行动表达深沉的爱。他心里明白孩子辛苦了两周，不会像当年爷爷那样把钱全拿走，但为了尊重儿子想为家里出力的这份长大后的心意，他会自豪地留下一小份作为象征，再把大部分钱轻轻推回儿子面前！于是我们可以这样写：妈妈如释重负地露出了笑容；爸爸自豪地把大部分钞票推回我面前，只留下一小份。这一笔，完全贴合爸爸沉稳少言的人设，无声的举动里满是父爱的克制、尊重与自豪。那第十句我们可以这样写：': (910819, 8),
    '爸爸自豪地把大部分钱推回来，只收下一小份。在这里，我们用“轻轻推回”搭配句尾的现在分词短语，既贴合爸爸沉默寡言的人设，又把尊重孩子成长的温厚父爱写得淋漓尽致。': (910851, 8),
    '写到这里，故事的情感已经完全饱满，最后一句怎么收官，才能让阅卷老师眼前一亮、直接给到满分档呢？千万别随便喊一句“我爱爸爸”就草草结束！我们回看原文第二段第一句，少年最初其实带着一丝年少轻狂，总觉得只读到八年级的爸爸没什么了不起，以为等到高中毕业，自己就能超过他所取得的一切成就。如今历经这第一份工钱的风波，他终于读懂了父亲世界里的真正分量！所以压轴句我们用经典的部分倒装结构直接点睛：直到那一刻，我才真正明白，超越爸爸从来不只是学业有成，更是传承他那份默默的奉献。这一笔，稳稳接住了开篇的年少轻狂，让全篇的成长领悟真挚深沉而又余韵悠长。那最后一句我们可以这样写：': (913914, 8),
    '直到那一刻我才真正领悟。在这里，我们将“只有到那时”短语置于句首，触发标准的部分倒装结构，瞬间为全篇收官的成长哲思注入亮眼张力。': (914011, 8),
    '超越爸爸绝不仅仅是学业成功，更是他那份默默的付出。在这里，我们用工整的平行对照结构精准回扣原文第二段想要超越爸爸的伏笔，不空喊生硬口号，真挚深沉而又余韵悠长。': (914117, 8),
    '全篇压轴处巧借经典部分倒装句式一笔点睛，顺势道出成长领悟，令“学业成功”与“默默奉献”构成鲜明对照，既稳稳回扣开篇超越父亲的伏笔，又让收尾真挚深沉、意味深长。': (914223, 8),
    '第二段，从瞬间悟出父母并非图钱、而是担心我逃避家庭责任，到看见爸爸常年开牲畜运输卡车磨得粗糙的双手深感羞愧，以让步倒装，致敬父亲十四岁起便毫无怨言地为家庭默默付出，再写我收起倔强、递上工钱、承诺贴补家用的温情，并且重返农田，妈妈释怀微笑、爸爸自豪推回大半只留一小份，最后借部分倒装点明，超越爸爸不只是学业成功、更是传承他那份默默的奉献，全篇每一处伏笔都严丝合缝。': (910863, 12),
}
PER_CLIP_VOICE_INPUT = {
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：我立刻明白了父母在担心什么。这一句直接把第一段的脉络倒推出来了——既然第二段开场就是我立刻明白了父母在担心什么，那么第一段必须稳稳完成三个过渡：先写我数着两周除草挣来的崭新钞票满心自豪，却很快想起爷爷当年收走爸爸工钱的往事，害怕辛苦钱被拿去贴补家用；再写傍晚我紧攥着信封走进爸爸妈妈坐着的厨房，自然把双亲请到同一场景；最后写爸爸问起农场是否还有工作可做时，我带着怨气嘟囔交出工钱不公平，妈妈骤然沉默、爸爸轻叹着与她交换担忧的眼神，自然衔接到第二段开头。': (
        ('挣来的崭新钞票', '郑来的崭新钞票'),
    ),
    '再看后半句的对比从句，细看爸爸的反应如何严丝合缝地衔接上第二段给出的开头。': (
        ('细看爸爸的反应如何严丝合缝', '细看爸爸的反应，如何严丝合缝'),
    ),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：盼了整整两周的工钱终于发下来了，拿到人生第一笔收入时，这个十三岁少年的第一反应应该是什么呢？我们回看原文第四段第六句，前面特意写到，这份工作很累，但我一直盼着领工钱。所以工钱真正握在手里那一刻，他心里涌起的第一个情绪，一定是沉甸甸的成就感与自豪！这里刚好按照时间发生的先后顺序来选择时态。顶着酷暑喷了两周的除草剂，然后挣到了期待已久的工钱。这件事发生在更早之前，所以要使用过去完成时。此刻数着崭新的钞票、自豪地笑了起来，发生在后面，就用一般过去时。这样落笔，既自然接住了盼着领工钱的伏笔，又为后面的情绪反转埋下漂亮对比。那第一句我们可以这样写：': (
        ('就用一般过去时。这样落笔，', '就用一般过去时。…… 这样落笔，'),
        ('然后挣到了期待已久的工钱。', '然后郑到了期待已久的工钱。'),
    ),
    '少年把心里的怨气嘟囔出来之后，接下来我们就要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：我立刻明白了父母在担心什么。既然第二段开场就是我立刻明白了父母在担心什么，那么第一段最后一句，就必须把爸爸妈妈此刻担忧的神情清楚地亮在画面上！我们回看原文第六段第二句，前文我满脑子觉得让我交出自己的钱并不公平，如今这番带着怨气的话脱口而出，听在操劳半辈子的父母耳中，他们没有发火责骂，而是心里一沉。于是我们可以这样收尾：听到我带着怨气的话，妈妈一下子沉默了下来，爸爸也轻轻叹了口气，和妈妈交换了一个担忧的眼神。这一笔，用无声的沉默、叹气与担忧的眼神收尾，与第二段开头严丝合缝。那第五句我们可以这样写：': (
        ('承接第二段。我们先来看一眼', '承接第二段。…… 我们先来看一眼'),
        ('亮在画面上！我们回看原文', '亮在画面上！…… 我们回看原文'),
        ('而是心里一沉。于是我们可以', '而是心里一沉。…… 于是，我们可以'),
        ('严丝合缝。那第五句', '严丝合缝。…… 那第五句'),
    ),
    '这句开头已经把第二段的走向大体定住了：先点破父母并非图我的那点工钱，而是担心我在成长中学会逃避家庭责任；再借爸爸常年开牲畜运输卡车而磨得粗糙的双手，触发我内心的愧疚，用让步倒装，向沉默寡言、十四岁起便毫无怨言撑起全家的爸爸致敬；接着写我收起倔强把钞票放上餐桌，诚恳表态愿意贴补家用、重返农田，妈妈释怀微笑、爸爸自豪推回大半工钱只留一小份；最后用部分倒装点睛，领悟到，超越爸爸从来都不只是学业上的成功，更是传承他那份默默奉献的精神。': (
        ('用让步倒装，向沉默寡言', '用让步倒装向沉默寡言'),
        ('收起倔强', '收起倔匠'),
    ),
    '想明白父母的良苦用心之后，怎样写才能让少年的转变真实可信、直击人心呢？切记不要干巴巴地写“我觉得自己错了”，而要把镜头拉近，给爸爸一个具体的细节特写！我们回看原文第二段第一句，前面明确写过爸爸的职业：他是一名牲畜运输卡车司机。长年累月握着沉重的方向盘、风里来雨里去装卸奔波，爸爸放在餐桌上的那双手一定早已布满老茧、粗糙不堪！对比自己才在田里劳作了两周就喊累叫屈，少年心里怎能不翻江倒海呢？于是我们可以写：“看着爸爸因常年驾驶牲畜运输卡车而变得粗糙的双手，我心里涌起深深的愧疚。”这一笔，借卡车司机那双粗糙的大手，巧妙呼应了前文关于他职业的伏笔，胜过千言万语的空洞说教。那第七句我们可以这样写：': (
        ('我心里涌起深深的愧疚。”这一笔，借卡车司机', '我心里涌起深深的愧疚。”…… 这一笔，借卡车司机'),
    ),
    '顺着爸爸那双粗糙的大手，少年的思绪自然而然地回到了爸爸一路走来的辛苦岁月。我们回看原文第一段第三句，爸爸只读到八年级，从十四岁起，他便开始工作，一干就是几十年！而且爸爸性格安静、不善言辞，从来没有把辛苦挂在嘴边，却默默扛起了全家的柴米油盐，让儿子能够无忧无虑地打球、看书、吹长号。一想到自己刚才竟还觉得不公平，对比之下，那点委屈立刻显得可笑又刺眼！在这里，我们还可以使用高考阅卷老师非常喜欢的让步倒装句式：尽管爸爸平时沉默寡言，他却从十四岁起便默默撑起这个家，从未有过半句怨言。这一句，既用漂亮的让步倒装提升了整段句法层次，又深情致敬了父亲半辈子的无声付出。那第八句我们可以这样写：': (
        ('一干就是几十年！', '疑干就是几十年！'),
        ('吹长号。一想到自己刚才', '吹长号。…… 一想到自己刚才'),
        ('我们还可以使用高考阅卷老师非常喜欢的让步倒装句式：', '我们还可以使用、高考阅卷老师非常喜欢的让步倒装句式：'),
    ),
    '看到儿子放下倔强、主动把钞票摆上餐桌，爸爸妈妈的担忧自然烟消云散，他们会怎么回应呢？这里千万要守住人物性格！我们回看原文第一段第二句，爸爸从始至终都是一个安静沉默的父亲，不爱讲大道理，而是用行动表达深沉的爱。他心里明白孩子辛苦了两周，不会像当年爷爷那样把钱全拿走，但为了尊重儿子想为家里出力的这份长大后的心意，他会自豪地留下一小份作为象征，再把大部分钱轻轻推回儿子面前！于是我们可以这样写：妈妈如释重负地露出了笑容；爸爸自豪地把大部分钞票推回我面前，只留下一小份。这一笔，完全贴合爸爸沉稳少言的人设，无声的举动里满是父爱的克制、尊重与自豪。那第十句我们可以这样写：': (
        ('放下倔强', '放下倔匠'),
    ),
    '第二段，从瞬间悟出父母并非图钱、而是担心我逃避家庭责任，到看见爸爸常年开牲畜运输卡车磨得粗糙的双手深感羞愧，以让步倒装，致敬父亲十四岁起便毫无怨言地为家庭默默付出，再写我收起倔强、递上工钱、承诺贴补家用的温情，并且重返农田，妈妈释怀微笑、爸爸自豪推回大半只留一小份，最后借部分倒装点明，超越爸爸不只是学业成功、更是传承他那份默默的奉献，全篇每一处伏笔都严丝合缝。': (
        ('收起倔强', '收起倔匠'),
        ('以让步倒装，致敬父亲', '以让步倒装致敬父亲'),
    ),
    # Preserved Ep 14 v2 untouched clips (must keep exact spoken-input so prepare() reuses them 100%!)
    '句首以现在分词短语，传神地勾勒出少年放下傲气的瞬间；紧接着又用一句干脆诚恳的直接引语，一次性回应了分担家用和重返农田工作两处伏笔。': (
        ('传神地勾勒', '传神的勾勒'),
    ),
    '回到家里，爸爸欣慰地说：“有一份工作是迈向成长的一大步，我真高兴你能为家里出一份力。”': (
        ('：“有一份工作是迈向成长的一大步，我真高兴你能为家里出一份力。”', '：“有一份工作，是迈向成长的一大步，我真高兴，你能为家里出一份力！”'),
    ),
    '我们先来看题目第一段给我们的开头：工钱终于发下来了。': (
        ('：工钱终于发下来了。', '：“工钱，终于发下来了！”'),
    ),
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：我立刻明白了父母在担心什么。': (
        ('：我立刻明白了父母在担心什么。', '：“我立刻明白了，父母在担心什么。”'),
    ),
    '“我愿意贴补家用，并且重返农田继续工作。”在这里，我们用简短真挚的直接引语，同时回应了分担家用和农场续工两处前文线索，读来格外令人动容。': (
        ('“我愿意贴补家用，并且重返农田继续工作。”', '“我愿意贴补家用，并且，重返农田继续工作！”'),
    ),
    '然后我们再看我们写的这句话：收起内心的倔强，我把钞票放到桌上诚恳地说：“我愿意为家里出一份力，并且重返农田继续工作。”': (
        ('：“我愿意为家里出一份力，并且重返农田继续工作。”', '：“我愿意为家里出一份力，并且，重返农田继续工作！”'),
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
    '第一段': '第一段 · 手捧工钱，心生委屈',
    '第二段': '第二段 · 读懂父爱，收获成长',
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
        initial_prompt='二零二一年浙江卷六月、读后续写、第一份工钱里的成长、乔治、阿尔伯特、八年级、牲畜运输卡车、四分卫、长号、农场主、拖拉机、除草剂、大刺草、工钱、贴补家用、嘟囔、担忧的眼神、家庭责任、粗糙的双手、沉默寡言、让步倒装、重返农田、如释重负、压轴、部分倒装结构、余韵悠长、清清楚楚、在此之前、第二段题目已经给出的开头、过去完成时、一般过去时、现在分词短语、动名词、地点定语从句、伴随状语、宾语从句、时间状语从句。',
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
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('试一试', '拼完整', '过去完成时', '一般过去时', '伴随状语', '部分倒装', '余韵悠长'))
        neutral_tail = bool(stripped_exp) and (stripped_exp[-1] in '么吧了的呢啊着' or stripped_exp.endswith('一下'))
        if ultra_chu:
            min_lcd, min_span, min_db = 0.17, 0.22, -14.5
        elif ultra_shi:
            min_lcd, min_span, min_db = 0.16, 0.21, -16.5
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
            res_k = check_span('我们来看', r'我们来看', 0.04, 65, (0.45, 1.30))
            if res_k is not None:
                _, ke_i = res_k
                kan_t0, kan_t1 = float(char_spans[ke_i - 1][1]), float(char_spans[ke_i - 1][2])
                kan_dur = round(kan_t1 - kan_t0, 3)
                cadence_info['我们来看']['kan_dur'] = kan_dur
                if not (0.12 <= kan_dur <= 0.34):
                    cadence_ok = False
                k_seg = samples[max(0, int(kan_t0 * sr)):min(len(samples), int(kan_t1 * sr))].astype(np.float64)
                if len(k_seg) >= int(0.04 * sr):
                    kan_rms = float(np.sqrt(np.mean(k_seg ** 2) + 1e-18))
                    kan_rel_db = round(float(20.0 * np.log10((kan_rms + 1e-12) / (ref_rms + 1e-12))), 1)
                    cadence_info['我们来看']['kan_rel_db'] = kan_rel_db
                    if kan_rel_db < -14.0:
                        cadence_ok = False
                kan_f0 = _voiced_f0s(samples, sr, kan_t0, kan_t1)
                if len(kan_f0) >= 4:
                    mid = max(1, len(kan_f0) // 2)
                    k_h1 = float(np.median(kan_f0[:mid]))
                    k_h2 = float(np.median(kan_f0[mid:]))
                    cadence_info['我们来看']['kan_f0_slope'] = round(k_h2 / max(1.0, k_h1), 3)
                    if k_h2 > k_h1 * 1.18:
                        cadence_ok = False
                sl_k = audio_16k[:min(len(audio_16k), int((kan_t1 + 0.35) * 16000))]
                k_segs, _ = model.transcribe(sl_k, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
                k_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in k_segs)))))
                k_py = [_norm_py(p) for p in lazy_pinyin(k_zh, style=Style.NORMAL)]
                cadence_info['我们来看']['unbiased_zh'] = k_zh
                cadence_info['我们来看']['unbiased_py'] = k_py
                if not any(k_py[i] == 'lai' and k_py[i + 1] == 'kan' for i in range(len(k_py) - 1)):
                    cadence_ok = False

    if '在此之前' in expected_text:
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

    if '部分倒装结构' in expected_text:
        check_span('部分倒装结构', r'部分[倒道到导盗岛][装庄状撞]结构', 0.22, 65, (0.65, 1.75))

    if '部分倒装句式' in expected_text:
        check_span('部分倒装句式', r'部分[倒道到导盗岛][装庄状撞][句巨剧聚][式室事势石师是]', 0.22, 65, (0.65, 1.80))

    if '来选择时态' in expected_text:
        check_span('来选择时态', r'来选[择则][时实十是食石识][态太台泰胎]', 0.04, 70, (0.55, 1.55))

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

    if '后半句主句' in expected_text:
        res_hb = check_span('后半句主句', r'后半[句剧聚]主[句剧聚]', 0.02, 48, (0.55, 1.02))
        if res_hb is not None:
            s_i, e_i = res_hb
            ju_dur = round(char_spans[s_i + 2][2] - char_spans[s_i + 2][1], 3)
            juzhu_gap = round(char_spans[s_i + 3][1] - char_spans[s_i + 2][2], 3)
            juzhu_val22 = _max_valley_ms(samples, sr, char_spans[s_i + 2][1] + 0.02, char_spans[s_i + 3][2] - 0.02, ref_db, -22.0)
            cadence_info['后半句主句']['ju_dur'] = ju_dur
            cadence_info['后半句主句']['juzhu_gap'] = juzhu_gap
            cadence_info['后半句主句']['juzhu_val22'] = juzhu_val22
            if ju_dur > 0.22 or juzhu_gap > 0.02 or juzhu_val22 > 85:
                cadence_ok = False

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
            want_dd = ['di', 'dian', 'ding', 'yu', 'cong', 'ju']
            if not any(dd_py[i:i + 6] == want_dd for i in range(max(0, len(dd_py) - 5))):
                cadence_ok = False

    if '还有工作可做时' in expected_text:
        check_span('还有工作可做时', r'还有工作可做时', 0.035, 48, (0.70, 1.85))

    if '如何严丝合缝地' in expected_text:
        check_span('如何严丝合缝地', r'如何[严言][丝思司四][合和河][缝凤风丰][地的]', 0.055, 45, (0.72, 1.85))

    if '开牲畜运输卡车' in expected_text:
        check_span('开牲畜运输卡车', r'开[牲生声][畜处出触]运输卡车', 0.03, 50, (0.75, 1.95))

    if '驾驶牲畜运输卡车' in expected_text:
        check_span('驾驶牲畜运输卡车', r'驾驶[牲生声][畜处出触]运输卡车', 0.06, 78, (0.88, 2.35))

    if '深深的愧疚。”这一笔' in expected_text:
        m_kj = re.search(r'[愧亏溃][疚就久究旧]这[一以意亿][笔比必臂]', heard_str)
        if m_kj:
            e_kj = m_kj.start() + 2  # start of '这'
            t_kj_end = char_spans[e_kj - 1][2]
            t_zyb_start = char_spans[e_kj][1]
            t_zyb_end = char_spans[e_kj + 2][2]
            pause_gap = round(t_zyb_start - t_kj_end, 3)
            # Measure REAL acoustic pause valley around the 疚 -> 这 boundary (Whisper may fold silence into 疚's span!)
            pause_val = _max_valley_ms(samples, sr, max(0.0, t_kj_end - 0.16), min(len(samples) / sr, t_zyb_start + 0.10), ref_db, -28.0)
            zyb_val = _max_valley_ms(samples, sr, t_zyb_start + 0.03, t_zyb_end - 0.03, ref_db, -32.0)
            cadence_info['愧疚_这一笔'] = {'pause_gap': pause_gap, 'pause_val_ms': pause_val, 'zyb_val_ms': zyb_val}
            if pause_val < 155 or pause_val > 1100 or zyb_val > 85:
                cadence_ok = False
        else:
            cadence_ok = False
            cadence_info['愧疚_这一笔'] = 'NOT_MATCHED'

    def _check_dao_4th_tone(label_key, char_idx):
        nonlocal cadence_ok
        t0_d, t1_d = char_spans[char_idx][1], char_spans[char_idx][2]
        f0_d = _voiced_f0s(samples, sr, max(0.0, t0_d - 0.01), min(len(samples) / sr, t1_d + 0.01))
        if len(f0_d) >= 4:
            d_min = round(float(np.min(f0_d)), 1)
            d_p75 = round(float(np.percentile(f0_d, 75)), 1)
            d_start = round(float(np.median(f0_d[:max(2, len(f0_d)//3)])), 1)
            d_end = round(float(np.median(f0_d[-max(2, len(f0_d)//3):])), 1)
            cadence_info[label_key]['dao_f0'] = {'min': d_min, 'p75': d_p75, 'start': d_start, 'end': d_end}
            # Diagnostic only (步 ends low at ~95Hz & bleeds into linear char_span); verified by ear-audit!

    if '让步倒装' in expected_text:
        rb_hits = list(re.finditer(r'让[步部不][倒道到导盗岛][装庄状撞]', heard_str))
        if len(rb_hits) < expected_text.count('让步倒装'):
            cadence_ok = False
            cadence_info['让步倒装'] = f'COUNT_MISMATCH({len(rb_hits)}/{expected_text.count("让步倒装")})'
        for idx_rb, m_rb in enumerate(rb_hits):
            s_i, e_i = m_rb.start(), m_rb.end()
            gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
            mg = max(gaps) if gaps else 0.0
            dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
            val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
            key_rb = f'让步倒装_{idx_rb}'
            cadence_info[key_rb] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
            if mg > 0.18 or val_ms > 82 or not (0.45 <= dur <= 1.35):
                cadence_ok = False
            _check_dao_4th_tone(key_rb, s_i + 2)

    if '高考阅卷老师' in expected_text:
        check_span('卷老', r'卷老', 0.16, 65, (0.16, 0.75))
        check_span('高考阅卷老师', r'高考[阅乐跃越月约岳悦][卷倦圈]老师', 0.18, 88, (0.65, 1.85))
    if '漂亮的让步倒装' in expected_text:
        check_span('的让', r'[的地]让', 0.16, 65, (0.14, 0.75))
        check_span('漂亮的让步倒装', r'漂亮[的地]让[步部不][倒道到导盗岛][装庄状撞]', 0.18, 92, (0.88, 2.40))
    if '让步倒装句式' in expected_text:
        check_span('让步倒装句式', r'让[步部不][倒道到导盗岛][装庄状撞][句巨剧聚][式室事势石师是史使]', 0.18, 90, (0.68, 1.85))
    if '最后借部分倒装点明' in expected_text:
        res_bf = check_span('部分倒装', r'部分[倒道到导盗岛][装庄状撞]', 0.06, 82, (0.45, 1.35))
        if res_bf is not None:
            _check_dao_4th_tone('部分倒装', res_bf[0] + 2)

    if '压轴句' in expected_text:
        check_span('压轴句', r'压[轴周洲州舟昼宙][句巨剧聚]', 0.20, 55, (0.35, 1.15))

    if '经典的部分倒装结构直接点睛' in expected_text:
        check_span('经典的部分倒装结构直接点睛', r'经典[的地]部分[倒道到导盗岛][装庄状撞]结构直接点[睛精景京经镜]', 0.24, 80, (1.45, 3.45))

    if '回扣原文第二段想要超越爸爸的伏笔' in expected_text:
        check_span('回扣原文第二段想要超越爸爸的伏笔', r'回[扣口]原文第二段想要超越爸爸[的地]伏笔', 0.20, 75, (1.75, 3.65))

    if '全篇压轴处巧借经典部分倒装句式一笔点睛' in expected_text:
        check_span('全篇压轴处巧借经典部分倒装句式一笔点睛', r'全篇压[轴周洲州舟昼宙]处[巧敲桥][借解接戒介]经典部分[倒道到导盗岛][装庄状撞][句巨剧聚][式室事势石师是]一[笔臂比]点[睛精景京经镜]', 0.24, 85, (2.20, 5.20))

    if '顺势道出成长领悟' in expected_text:
        check_span('顺势道出成长领悟', r'顺势[道倒到导][出处]成[长章]领悟', 0.20, 75, (0.80, 2.35))

    if '重返农田' in expected_text:
        res_cf = check_span('重返农田', r'[重虫从充][返反范][农浓][田天添]', 0.05, 80, (0.50, 1.50))
        if res_cf is not None:
            s_i, e_i = res_cf
            t0_cf = max(0.0, char_spans[s_i][1] - 0.30)
            t1_cf = min(len(samples) / sr, char_spans[e_i - 1][2] + 0.30)
            sl_cf = audio_16k[int(t0_cf * 16000):int(t1_cf * 16000)]
            cf_segs, _ = model.transcribe(sl_cf, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            cf_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in cf_segs)))))
            cf_py = [_norm_py(p) for p in lazy_pinyin(cf_zh.replace('并重返', '并，重返'), style=Style.NORMAL)]
            cadence_info['重返农田']['unbiased_zh'] = cf_zh
            cadence_info['重返农田']['unbiased_py'] = cf_py
            if any(p in ('zhong', 'cong', 'zong') for p in cf_py) or not any(p == 'chong' for p in cf_py):
                cadence_ok = False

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
    pinned[49725621932] = 'first-paycheck-growth-'
    pinned[49736170964] = 'first-paycheck-growth-'
    pinned[49745919749] = 'first-paycheck-growth-'
    pinned[49752708903] = 'first-paycheck-growth-'
    pinned[49799364717] = 'first-paycheck-growth-'
    pinned[49813024665] = 'first-paycheck-growth-'
    pinned[49821956358] = 'first-paycheck-growth-'
    pinned[49919024851] = 'first-paycheck-growth-'
    pinned[49926728488] = 'first-paycheck-growth-'
    pinned[49942550200] = 'first-paycheck-growth-'
    pinned[49962001307] = 'first-paycheck-growth-'
    pinned[50011497601] = 'first-paycheck-growth-'
    pinned[50016828999] = 'first-paycheck-growth-'
    pinned[50024756959] = 'first-paycheck-growth-'
    pinned[50180152241] = 'first-paycheck-growth-'
    pinned[50193510268] = 'first-paycheck-growth-'
    pinned[50216424348] = 'first-paycheck-growth-'
    pinned[50223597626] = 'first-paycheck-growth-'
    pinned[50242149308] = 'first-paycheck-growth-'
    pinned[50342847197] = 'first-paycheck-growth-'
    pinned[50356291741] = 'first-paycheck-growth-'
    pinned[50433673698] = 'first-paycheck-growth-'
    try:
        runs = api('workflows/gaokao-first-paycheck-growth-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'first-paycheck-growth-'
    except Exception as exc:
        print('No prior first-paycheck-growth runs yet:', exc, flush=True)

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
            if text in LIVELY_TEACHER_CLIPS and metadata.get('opening_ref') != 'lively-teacher-v5':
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
        is_lively = t in LIVELY_TEACHER_CLIPS
        is_v6 = t in NATURAL_BARITONE_V6_CLIPS
        is_natural_expr = t in NATURAL_EXPRESSIVE_CLIPS
        is_calm_narration = t in CALM_NARRATION_CLIPS
        is_tight_phrase = '后半句主句' in t
        has_colon_quote = is_natural_expr and ('：' in t)
        # ANTI-POLARIZATION: ALWAYS use real warm human lecture prompt (NEVER deadpan opening_prompt!)
        use_prompt = prompt
        max_attempts = 16 if (is_v6 or is_lively) else (14 if is_warm else 12)
        expr_candidates = []
        calm_candidates = []
        tight_candidates = []
        warm_candidates = []
        lively_candidates = []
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
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (10101 if t.startswith('今天我们来看') else (int(k[:6], 16) + 74123))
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
            min_calm_dur = units * 0.178
            if is_calm_narration and dur_s < min_calm_dur:
                last_reason = f'too_rushed_calm(dur={dur_s:.2f}s<{min_calm_dur:.2f}s,cps={units/dur_s:.2f})'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            if is_v6:
                if t.startswith('今天我们来看'):
                    min_v6_dur, max_v6_dur, target_v6_dur = 5.65, 7.60, 6.25
                elif units >= 120:
                    min_v6_dur, max_v6_dur, target_v6_dur = units * 0.164, units * 0.228, units * 0.190
                else:
                    min_v6_dur, max_v6_dur, target_v6_dur = units * 0.160, units * 0.235, units * 0.186
                if dur_s < min_v6_dur or dur_s > max_v6_dur:
                    last_reason = f'pace_v6(dur={dur_s:.2f}s not in [{min_v6_dur:.2f},{max_v6_dur:.2f}],cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            elif is_lively:
                min_lively_dur = units * 0.156
                max_lively_dur = units * 0.245
                target_lively_dur = units * 0.192
                if dur_s < min_lively_dur or dur_s > max_lively_dur:
                    last_reason = f'pace_lively(dur={dur_s:.2f}s not in [{min_lively_dur:.2f},{max_lively_dur:.2f}],cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            elif is_warm:
                if units >= 120:
                    min_warm_dur, target_warm_dur = units * 0.172, units * 0.194
                elif t.startswith('今天我们来看'):
                    min_warm_dur, target_warm_dur = 6.15, 6.65
                else:
                    min_warm_dur, target_warm_dur = units * 0.170, units * 0.188
                if dur_s < min_warm_dur:
                    last_reason = f'too_rushed_warm(dur={dur_s:.2f}s<{min_warm_dur:.2f}s,cps={units/dur_s:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                    continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            breath_gain = 2.65 if is_v6 else (2.0 if (is_calm_narration or units >= 180) else 1.6)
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
                        lift_ratio = 0.99 if ('！' in voice_input and units <= 38) else 0.94
                        if has_colon_quote and h_med < max(115.0, f1_med * lift_ratio):
                            last_reason = f'flat_quote_no_warm_lift(h1={f1_med:.1f}Hz,h2={h_med:.1f}Hz,dur={dur_s:.2f}s)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                elif is_v6:
                    # NATURAL BARITONE v6: Anchored to Ep 15 Gold (med=121.5Hz) — ZERO 太监音 / 夹子音, ZERO cold robot!
                    is_open = t.startswith('今天我们来看')
                    has_mama = '妈妈' in t
                    min_iqr_v6 = 20.0 if units >= 30 else 16.0
                    min_span_v6 = 44.0 if units >= 30 else 36.0
                    max_med_v6 = 128.0 if is_open else 136.0
                    if f0_med < 106.0 or f0_iqr < min_iqr_v6 or f0_span < min_span_v6:
                        last_reason = f'flat_robotic_v6(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if f0_med > max_med_v6 or f0_p75 > 168.0 or f0_p90 > 204.0:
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
                    win_bad = ''
                    win_med_lim = 152.0 if is_open else (172.0 if units >= 250 else (154.0 if has_mama else 160.0))
                    win_p75_lim = 176.0 if is_open else (204.0 if units >= 250 else (184.0 if has_mama else 192.0))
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
                            if tm > 156.0 or tp75 > 184.0:
                                win_bad = f'tail_eunuch_v6(med={tm:.1f}Hz,p75={tp75:.1f}Hz)'
                    if win_bad:
                        last_reason = win_bad
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                else:
                    # 1. Anti-Robot / Anti-Low-Energy floor: REQUIRE lively, engaging human 抑扬顿挫 around user's real 126 Hz voice!
                    if is_lively:
                        if f0_med < 116.0 or f0_iqr < 26.0 or f0_span < 56.0:
                            last_reason = f'low_energy_flat_lively(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                    elif is_warm:
                        min_iqr = 20.0 if units >= 30 else 17.0
                        min_span = 44.0 if units >= 30 else 36.0
                        if f0_med < 98.0 or f0_iqr < min_iqr or f0_span < min_span:
                            last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                    # 2. Moderate Anti-Falsetto ceiling (ONLY catches shrill 夹子音, preserves natural warm intonation!)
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
                if len(expr_candidates) < 2 and attempt < max_attempts - 1:
                    continue
                expr_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = expr_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST EXPR CAND seed={best_seed} dur={dur_s:.2f}s out of {len(expr_candidates)}]', flush=True)
            elif is_calm_narration:
                target_dur = units * 0.192
                cand_seed = base_seed + attempt * 997
                iqr_val = float(np.percentile(clip_f0, 75) - np.percentile(clip_f0, 25)) if len(clip_f0) >= 8 else 24.0
                c_score = abs(dur_s - target_dur) * 3.0 + max(0.0, 22.0 - iqr_val) * 1.2 + len(removed) * 0.25
                calm_candidates.append((c_score, cand_seed, x.copy(), len(removed), detail, dur_s))
                print(f'  [CALM CAND {len(calm_candidates)}/3 seed={cand_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} breaths={len(removed)} iqr={iqr_val:.1f}Hz score={c_score:.2f}]', flush=True)
                if len(calm_candidates) < 2 and attempt < max_attempts - 1:
                    continue
                calm_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = calm_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST CALM CAND seed={best_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} out of {len(calm_candidates)}]', flush=True)
            elif is_tight_phrase:
                cand_seed = base_seed + attempt * 997
                hb = detail.get('cadence', {}).get('后半句主句', {})
                t_score = hb.get('juzhu_val22', 90) * 1.5 + hb.get('valley_ms', 50) * 1.0 + hb.get('dur', 1.0) * 120.0 + hb.get('ju_dur', 0.22) * 200.0
                tight_candidates.append((t_score, cand_seed, x.copy(), len(removed), detail, dur_s))
                print(f'  [TIGHT CAND {len(tight_candidates)}/4 seed={cand_seed} dur={hb.get("dur")} ju={hb.get("ju_dur")} v22={hb.get("juzhu_val22")} v32={hb.get("valley_ms")} score={t_score:.1f}]', flush=True)
                if len(tight_candidates) < 4 and attempt < max_attempts - 1:
                    continue
                tight_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = tight_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST TIGHT CAND seed={best_seed} score={tight_candidates[0][0]:.1f} out of {len(tight_candidates)}]', flush=True)
            elif is_v6:
                cand_seed = base_seed + attempt * 997
                need_cands = 1 if units >= 220 else (3 if (t.startswith('今天我们来看') or units <= 65) else 2)
                v6_score = (
                    abs(dur_s - target_v6_dur) * 2.5
                    + abs(f0_med - 121.5) * 1.35
                    + abs(f0_iqr - 29.0) * 0.85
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
            elif is_lively:
                cand_seed = base_seed + attempt * 997
                need_cands = 2
                l_score = (
                    abs(dur_s - target_lively_dur) * 2.5
                    + abs(f0_med - 132.0) * 0.55
                    + abs(f0_iqr - 36.0) * 0.85
                    + max(0.0, win_max_p75 - 196.0) * 0.80
                    + len(removed) * 0.50
                )
                lively_candidates.append((l_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_p75))
                print(f'  [LIVELY CAND {len(lively_candidates)}/{need_cands} seed={cand_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={f0_med:.1f}Hz iqr={f0_iqr:.1f}Hz wp75={win_max_p75:.1f}Hz score={l_score:.1f}]', flush=True)
                if len(lively_candidates) < need_cands and attempt < max_attempts - 1:
                    continue
                lively_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwp = lively_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST LIVELY CAND seed={best_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={bmed:.1f}Hz iqr={biqr:.1f}Hz wp75={bwp:.1f}Hz out of {len(lively_candidates)}]', flush=True)
            elif is_warm:
                cand_seed = base_seed + attempt * 997
                # Golden-Middle Human Expressiveness Score: rewards natural pace, rich 抑扬顿挫 (IQR~30Hz), warm pitch (~142Hz), NEVER rewards flat low robot!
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
                opening_ref='natural-baritone-v6' if is_v6 else ('lively-teacher-v5' if is_lively else ('warm-human-v4' if is_warm else None)),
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
            elif is_calm_narration and calm_candidates:
                calm_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = calm_candidates[0]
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
                print(f'[ZH OK fallback best calm cand seed={best_seed} dur={dur_s:.2f}s] {k} {t}', flush=True)
                _trim_mem()
            elif is_tight_phrase and tight_candidates:
                tight_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = tight_candidates[0]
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
                print(f'[ZH OK fallback best tight cand seed={best_seed} score={tight_candidates[0][0]:.1f}] {k} {t}', flush=True)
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
            elif is_lively and lively_candidates:
                lively_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwp = lively_candidates[0]
                sf.write(wav, x, sr, subtype='PCM_16')
                save(meta, dict(
                    text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                    lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                    seconds=len(x) / sr, removed_breaths=best_removed,
                    cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                    synthesis_input=voice_input,
                    rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                    opening_ref='lively-teacher-v5',
                ))
                print(f'[ZH OK fallback best lively cand seed={best_seed} dur={dur_s:.2f}s med={bmed:.1f}Hz iqr={biqr:.1f}Hz wp75={bwp:.1f}Hz] {k} {t}', flush=True)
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
    doc.add_heading('第一份工钱里的成长 · 同步逐字稿（2021 浙江卷（6月））', level=0)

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
    mp4 = work / '01-first-paycheck-growth-full.mp4'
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

    assert checks and [c['num'] for c in cues if c['kind'] == 'example'] == list(range(1, 12))
    docx_path = work / '03-first-paycheck-growth-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x21',
        title='第一份工钱里的成长',
        paper='2021年 浙江卷（6月）',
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
        series_edition='first-paycheck-growth-v6-natural-baritone-gold',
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
