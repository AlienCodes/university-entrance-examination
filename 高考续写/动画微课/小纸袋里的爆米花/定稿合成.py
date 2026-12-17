"""Synthesize, ASR-verify (heartfelt golden-middle + calm narration + anti-drop/anti-tail-clip/zero-breath/anti-falsetto), mix, verify, and export Episode 16 (2020 New Gaokao I/II - 小纸袋里的爆米花)."""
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

# ANTI-POLARIZATION RULE (v4): NEVER use deadpan opening_prompt (STEADY_OPENING_REF) — it produces a fast rushing robot!
# ALL clips clone user's REAL warm lecture voice (prompt), with Golden-Middle expressiveness + unhurried pace + moderate anti-falsetto!
STEADY_BARITONE_CLIPS = set()
MATURE_BARITONE_CLIPS = set()

# Ep 11 v5 Heartfelt Golden-Middle Expressive Clips: real warm voice + unhurried pacing + warm lift + multi-candidate best pick!
NATURAL_EXPRESSIVE_CLIPS = {
    '约翰先是沉默着想了好一会儿，突然猛地站起身，兴奋地喊道：“我有个绝妙的主意！我想到了一个我们大家都能一起帮忙完成的办法！”',
    '这个既温暖又体面的好主意让三个孩子振奋不已，他们迫不及待地要把这个计划告诉妈妈。原题的剧情就停在这里。',
    '我们先来看题目第一段给我们的开头：梅瑞狄斯太太听说约翰的主意后，也觉得这是个好点子。',
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：一切准备就绪后，伯纳德开始了他的新买卖。',
    '兴奋地喊道：“妈妈，我们能买食物和药了！”在这里，我们用简短热烈的直接引语，精准地照应了原文第二段急需食物和药品的伏笔，读起来格外打动人心。',
    '然后我们再看我们写的这句话：紧紧攥着自己赚来的硬币，伯纳德快步赶回家，兴奋地喊道：“妈妈，我们能买食物和药了！”',
}

# Calm, expressive, zero-breath long narration clips (Rule 30: NO rushing, NO panting!)
CALM_NARRATION_CLIPS = {
    '母子俩满怀感激地接受了这个计划之后，接下来我们就要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：一切准备就绪后，伯纳德开始了他的新买卖。既然第二段一开头就说“一切准备就绪后”，那么第一段最后一句，就必须把出发前的临行准备交代得稳妥清楚！我们回看原文第八段第四句，约翰原本就计划把爆米花装进纸袋里，让伯纳德带着去各家各户售卖。可伯纳德毕竟是个年纪还小的孩子，头一回出门做小买卖，心里难免有些没底。向来善良体贴的梅瑞狄斯太太一定会替他想到这一层，临行前温声教他怎么礼貌地向邻居打招呼，再把那只装满纸袋爆米花的竹篮交到他手里！于是我们可以这样收尾：梅瑞狄斯太太随后教他如何礼貌地向邻居们问好，一边把那只装满爆米花的竹篮递给了他。这一笔，既写活了梅瑞狄斯太太一贯善良体贴的性格，更与第二段开篇“一切准备就绪后，伯纳德开始了他的新买卖”严丝合缝。那第五句我们可以这样写：',
}

# Ep 16 v2 Warm Expressive Human Clips (17 clips ONLY: 8 exact user feedback items + 9 proactive anti-rushing upgrades; 104 untouched clips byte-for-byte reused!)
WARM_HUMAN_CLIPS = {
    '今天我们来看二零二零年新高考一卷二卷的读后续写，我们先来回顾一下原题的剧情。',
    '妈妈离开房间之后，三个孩子围坐在桌旁，心里一直惦记着小伯纳德，认真思考着能帮他想个什么办法。',
    '克拉拉心疼地说，真希望能帮他挣到钱，他们一家过得太艰难了。哈里立刻附和道，我也是这么想的，我们真应该做点什么去帮帮他们。',
    '约翰兴致勃勃地说，我告诉你们咱们可以怎么做！还记得约翰叔叔寄给我们的那一大箱玉米吗？我们可以把它们做成金黄香脆的爆米花。',
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：一切准备就绪后，伯纳德开始了他的新买卖。这一句直接把第一段的脉络倒推出来了——既然第二段一开头就已经一切准备就绪、准备出门做买卖了，那么第一段必须稳稳完成三个过渡：先写梅瑞狄斯太太打开约翰叔叔先前寄来的玉米箱，领着孩子们走进厨房，全家人分工合作爆出金黄的爆米花、装进纸袋再整齐码进竹篮；再写他们来到伯纳德居住的简朴小屋，向母子俩分享这个计划，伯纳德满怀希望地露出笑容，他的母亲也悄悄拭去感激的泪水；最后写梅瑞狄斯太太细心教他礼貌地向邻居问好，并把装满爆米花的竹篮递给他，自然衔接到第二段开头。',
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：梅瑞狄斯太太听完约翰的点子，也觉得这是个好主意，那全家人下一步最自然、最紧迫的行动应该是什么呢？千万别停在原地继续空谈，必须立刻动手把爆米花做出来！做爆米花的原料从哪儿来？我们回看原文第八段第四句，约翰刚刚专门提到了，还记得约翰叔叔寄给我们的那一大箱玉米吗？我们可以把它们做成爆米花。原料早就备在家里了！这里刚好按照时间发生的先后顺序来选择时态。约翰叔叔把那一大箱玉米寄给我们，这件事发生在更早之前，所以要使用过去完成时。此刻，梅瑞狄斯太太打开玉米箱，领着孩子们走进厨房，发生在后面，就用一般过去时。这样落笔，既自然承接了题目开头中妈妈赞许好主意的那一幕，又稳稳扣回了原文中那一大箱玉米的关键道具。那第一句我们可以这样写：',
    '领着孩子们走进厨房之后，怎样把制作爆米花的过程写得既生动又贴近生活呢？千万不要一笔带过说“他们很快就做好了爆米花”，因为我们回看原文第七段第一句，约翰当时满怀信心地喊道：“我有个绝妙的主意！我想到了一个我们大家都能一起帮忙完成的办法。”既然是大家一起帮忙完成，就一定要把梅瑞狄斯太太、克拉拉、约翰和哈里四个人全都写活！而且分工要合乎生活常理：灶台生火最需要大人把关，由妈妈来爆金黄的玉米最安全稳妥；细心的克拉拉热切地把刚出锅的爆米花装进一个个纸袋里；约翰和哈里两个男孩子则负责把装好的纸袋整整齐齐码进竹篮里。于是我们可以这样写：她爆着金黄的玉米，克拉拉热切地往纸袋里装，而约翰和哈里则把纸袋整齐地码进一只竹篮里。这一句，把原文中妈妈和三个孩子全员请进了热火朝天的厨房画面，既合乎生活常理，又充满家庭的温暖默契。那第二句我们可以这样写：',
    '一篮子金黄香脆的爆米花整齐码好之后，接下来最自然的情节推进是什么呢？同学们一定要注意情节的连贯性：伯纳德此时还根本不知道这个主意，所以千万不能直接跳到伯纳德出门去卖，而必须先把爆米花送到伯纳德家里，并且把计划跟他们母子俩说清楚！我们回看原文第三段第二句，那户人家里有卧病在床的父亲、为了照顾丈夫而无法出门工作的妻子，还有他们的小男孩。梅瑞狄斯太太前一天才刚探望过这家人，当然熟门熟路地带着孩子们提着竹篮找上门去。所以我们可以用简洁流畅的地点定语从句来写：很快，他们来到了伯纳德居住的那间简朴小屋，并向他和他的母亲分享了约翰的计划。这一笔，既自然完成了从梅瑞狄斯家厨房到伯纳德小屋的场景切换，又把计划的来龙去脉交代得合情合理。那第三句我们可以这样写：',
    '听完梅瑞狄斯一家带来的这个暖心计划之后，伯纳德和妈妈会是什么反应呢？我们回看原文第四段第二句，梅瑞狄斯太太之前特意赞叹过：“他真是妈妈的好帮手。他非常想挣点钱……”对一个一心想替家里分担的小男孩来说，这份既能凭劳动挣钱、又不用伸手白拿施舍的方案，简直就像照进屋里的一束光！而站在一旁、因为要照料生病丈夫而一筹莫展的母亲，此刻看到邻居们如此贴心周到，又怎能不热泪盈眶呢？这里我们可以把母子俩的反应放进同一个画面里，前面用现在分词引出原因，后面亮出一个特别出彩的独立主格结构：听说自己能够挣钱，伯纳德满怀希望地绽放出灿烂的笑容，他的母亲则悄悄拭去了感激的泪水。这一句，一面写小男孩燃起希望的灿烂笑容，一面写母亲无声拭泪的深深感激，人物情感瞬间鲜活饱满。那第四句我们可以这样写：',
    '这句开头已经把第二段的走向大体定住了：先写伯纳德挨家挨户敲门，起初有些害羞，但真诚的微笑和新鲜爆米花很快赢得了邻居们的喜爱；再写善良的镇民们被这个努力帮衬生病父亲的小男孩深深打动，没到中午就把每一袋爆米花都买光了；接着写伯纳德紧紧攥着赚来的硬币快步跑回家，兴奋地喊着能买食物和药了，并在梅瑞狄斯一家持续稳定的支持下一直卖着爆米花，帮着家里维持住了生计；最后使用部分倒装来点明，孩子们领悟到，真正的善良从来不在于直接施舍食物，而在于帮助别人靠自己的双手站稳脚跟。',
    '第二段开头说，一切准备就绪后，伯纳德开始了他的新买卖，那么第一句就该顺势写出他挨家挨户售卖时的真实起步。这里要特别提醒大家，写小男孩第一次卖爆米花，千万别一上来就写他吆喝得像个老练的生意人，那样显得反而不够真实。我们回看原文第八段第四句，他带着爆米花去各家各户售卖，面对素不相识或者平时少有往来的邻居，一个懂事的小男孩一开始肯定会有些害羞！可他记着梅瑞狄斯太太刚才的叮嘱，始终带着真诚礼貌的微笑，再加上竹篮里飘出的阵阵新鲜爆米花香气，很快就融化了大家的距离感！于是我们可以这样写：挨家挨户敲门时，他一开始觉得有些害羞，但他的微笑和新鲜的爆米花很快就赢得了邻居们的喜爱。这样落笔，先抑后扬，既有小男孩初次尝试的真实羞涩，又用礼貌微笑与新鲜美味顺理成章地打开了局面。那第六句我们可以这样写：',
    '微笑和新鲜爆米花打开局面之后，接下来就可以顺理成章地写出销售的喜人结果了。可大家想一想，当时镇上经济正处于下行期，为什么大家还愿意纷纷掏钱买下这些爆米花呢？原因原文开头早就交代得明明白白！我们回看原文第一段第四句，大家正努力互相帮助，共同迎接挑战。镇子本来就不大，邻里之间知根知底，看到这么小的伯纳德不哭不闹、靠自己勤劳的双手帮衬卧病在床的父亲，善良的镇民们心里怎么会不被深深触动呢？所以一传十、十传百，不到中午，竹篮里的每一袋爆米花便被抢购一空！我们可以用过去分词短语作原因状语来写：被这个努力帮衬生病父亲的小男孩深深打动，善良的镇民们没到中午就把每一袋爆米花都买光了。这一句，既完美照应了第一段小镇邻里守望相助的温暖底色，又再次扣回父亲生病的背景，让售罄的结果显得格外动人。那第七句我们可以这样写：',
    '再听后半句的主句，看小镇乡邻守望相助，如何落成最暖心的结局。',
    '前半句巧妙地把过去分词作原因状语和现在分词作后置定语融合在一起，后半句干脆交代中午前全部售罄，稳稳地呼应了第一段小镇邻里守望相助的温情底色。',
    '一篮子爆米花中午前就全部卖光了，此刻的伯纳德最想做的第一件事肯定是什么呢？当然是第一时间把亲手赚来的钱交到妈妈手里！那他推开家门喊出的第一句话，怎样写才能既贴合小男孩的童真，又能和原文严丝合缝呢？我们回看原文第二段第四句，从前梅瑞狄斯太太一有空，就会给镇上的困难家庭送去食物和药品。对伯纳德一家来说，此刻最紧迫、最牵挂的，正是卧病在床的爸爸所需的药品和一家人的口粮！如今他终于能靠自己的双手买到这些必需品了，那份发自心底的骄傲与喜悦简直溢于言表。所以我们可以这样写：紧紧攥着自己赚来的硬币，伯纳德快步赶回家，兴奋地喊道：“妈妈，我们能买食物和药了！”这一句，既让小男孩手里攥着硬币飞奔回家的画面历历在目，又用一句发自肺腑的呼喊精准照应了前文急需食物和药品的困境。那第八句我们可以这样写：',
    '第一天旗开得胜、满载而归之后，故事的后续发展要怎样写才既温暖又真实可信呢？同学们在高考续写中一定要记住：千万不要夸张地写“没过多久伯纳德就发了大财、开起了大工厂”，那样会瞬间破坏这篇故事的质朴和真实感。我们回看原文第一段第三句，故事开头明确交代过，经济下行期，许多家庭都在勉强维持生计。只要在梅瑞狄斯一家持续稳定的支持下，伯纳德一直踏踏实实地卖着爆米花，帮着家里稳稳地维持住了生计、渡过了难关，就已经是这个寒冬里最动人、最可信的胜利了！于是我们可以写：在他们持续稳定的支持下，伯纳德一直坚持卖着爆米花，并且帮着家里维持住了生计。这一句，不浮夸、不拔高，稳稳地回应了第一段许多家庭勉强维持生计的现实难题，让人读起来格外踏实温暖。那第九句我们可以这样写：',
    '看到伯纳德靠自己的勤劳双手稳稳撑起了家计，全篇来到最后一句点睛升华！我们要怎么收尾，才能既不空喊生硬的大道理，又让阅卷老师眼前一亮呢？我们回看原文第二段第一句，开篇赞美梅瑞狄斯太太是一位极其善良又体贴的女士，从前她总是亲自给贫困家庭送去食物和药品；而这一次，她和三个孩子一起，帮小伯纳德找到了靠自己劳动挣钱的门路，保住了这个懂事男孩的尊严与希望！这里我们可以亮出高考续写极受青睐的部分倒装结构，再搭配工整的并列对照和非常地道的英文表达来收官：直到那一刻，孩子们才真正明白，真正的善良不在于直接施舍食物，而在于帮助别人靠自己的双手站稳脚跟。这一句，既自然回扣了开篇善良体贴与送去食物的伏笔，又把授人以鱼不如授人以渔的成长感悟写得真挚透彻、余韵悠长。那第十句我们可以这样写：',
}

FORCE_RERECORD_SEEDS = {
    # Preserved Ep 16 v1 untouched rev tag (zero regression!)
    '善良的镇民们在中午之前买光了每一袋。在这里，我们用强调整体的表达来凸显售卖的顺利，既合情合理，又呼应了开篇大家互相帮助的温暖氛围。': (710101, 2),
    # Ep 16 v2 warm-human anti-polarization rev=3 (8 audited 100/100 reused + 9 remaining/zero-breath!)
    '今天我们来看二零二零年新高考一卷二卷的读后续写，我们先来回顾一下原题的剧情。': (825993, 3),
    '妈妈离开房间之后，三个孩子围坐在桌旁，心里一直惦记着小伯纳德，认真思考着能帮他想个什么办法。': (820023, 3),
    '克拉拉心疼地说，真希望能帮他挣到钱，他们一家过得太艰难了。哈里立刻附和道，我也是这么想的，我们真应该做点什么去帮帮他们。': (820037, 3),
    '约翰兴致勃勃地说，我告诉你们咱们可以怎么做！还记得约翰叔叔寄给我们的那一大箱玉米吗？我们可以把它们做成金黄香脆的爆米花。': (820051, 3),
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：一切准备就绪后，伯纳德开始了他的新买卖。这一句直接把第一段的脉络倒推出来了——既然第二段一开头就已经一切准备就绪、准备出门做买卖了，那么第一段必须稳稳完成三个过渡：先写梅瑞狄斯太太打开约翰叔叔先前寄来的玉米箱，领着孩子们走进厨房，全家人分工合作爆出金黄的爆米花、装进纸袋再整齐码进竹篮；再写他们来到伯纳德居住的简朴小屋，向母子俩分享这个计划，伯纳德满怀希望地露出笑容，他的母亲也悄悄拭去感激的泪水；最后写梅瑞狄斯太太细心教他礼貌地向邻居问好，并把装满爆米花的竹篮递给他，自然衔接到第二段开头。': (820101, 3),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：梅瑞狄斯太太听完约翰的点子，也觉得这是个好主意，那全家人下一步最自然、最紧迫的行动应该是什么呢？千万别停在原地继续空谈，必须立刻动手把爆米花做出来！做爆米花的原料从哪儿来？我们回看原文第八段第四句，约翰刚刚专门提到了，还记得约翰叔叔寄给我们的那一大箱玉米吗？我们可以把它们做成爆米花。原料早就备在家里了！这里刚好按照时间发生的先后顺序来选择时态。约翰叔叔把那一大箱玉米寄给我们，这件事发生在更早之前，所以要使用过去完成时。此刻，梅瑞狄斯太太打开玉米箱，领着孩子们走进厨房，发生在后面，就用一般过去时。这样落笔，既自然承接了题目开头中妈妈赞许好主意的那一幕，又稳稳扣回了原文中那一大箱玉米的关键道具。那第一句我们可以这样写：': (823194, 3),
    '领着孩子们走进厨房之后，怎样把制作爆米花的过程写得既生动又贴近生活呢？千万不要一笔带过说“他们很快就做好了爆米花”，因为我们回看原文第七段第一句，约翰当时满怀信心地喊道：“我有个绝妙的主意！我想到了一个我们大家都能一起帮忙完成的办法。”既然是大家一起帮忙完成，就一定要把梅瑞狄斯太太、克拉拉、约翰和哈里四个人全都写活！而且分工要合乎生活常理：灶台生火最需要大人把关，由妈妈来爆金黄的玉米最安全稳妥；细心的克拉拉热切地把刚出锅的爆米花装进一个个纸袋里；约翰和哈里两个男孩子则负责把装好的纸袋整整齐齐码进竹篮里。于是我们可以这样写：她爆着金黄的玉米，克拉拉热切地往纸袋里装，而约翰和哈里则把纸袋整齐地码进一只竹篮里。这一句，把原文中妈妈和三个孩子全员请进了热火朝天的厨房画面，既合乎生活常理，又充满家庭的温暖默契。那第二句我们可以这样写：': (820307, 3),
    '一篮子金黄香脆的爆米花整齐码好之后，接下来最自然的情节推进是什么呢？同学们一定要注意情节的连贯性：伯纳德此时还根本不知道这个主意，所以千万不能直接跳到伯纳德出门去卖，而必须先把爆米花送到伯纳德家里，并且把计划跟他们母子俩说清楚！我们回看原文第三段第二句，那户人家里有卧病在床的父亲、为了照顾丈夫而无法出门工作的妻子，还有他们的小男孩。梅瑞狄斯太太前一天才刚探望过这家人，当然熟门熟路地带着孩子们提着竹篮找上门去。所以我们可以用简洁流畅的地点定语从句来写：很快，他们来到了伯纳德居住的那间简朴小屋，并向他和他的母亲分享了约翰的计划。这一笔，既自然完成了从梅瑞狄斯家厨房到伯纳德小屋的场景切换，又把计划的来龙去脉交代得合情合理。那第三句我们可以这样写：': (820409, 3),
    '听完梅瑞狄斯一家带来的这个暖心计划之后，伯纳德和妈妈会是什么反应呢？我们回看原文第四段第二句，梅瑞狄斯太太之前特意赞叹过：“他真是妈妈的好帮手。他非常想挣点钱……”对一个一心想替家里分担的小男孩来说，这份既能凭劳动挣钱、又不用伸手白拿施舍的方案，简直就像照进屋里的一束光！而站在一旁、因为要照料生病丈夫而一筹莫展的母亲，此刻看到邻居们如此贴心周到，又怎能不热泪盈眶呢？这里我们可以把母子俩的反应放进同一个画面里，前面用现在分词引出原因，后面亮出一个特别出彩的独立主格结构：听说自己能够挣钱，伯纳德满怀希望地绽放出灿烂的笑容，他的母亲则悄悄拭去了感激的泪水。这一句，一面写小男孩燃起希望的灿烂笑容，一面写母亲无声拭泪的深深感激，人物情感瞬间鲜活饱满。那第四句我们可以这样写：': (821508, 3),
    '这句开头已经把第二段的走向大体定住了：先写伯纳德挨家挨户敲门，起初有些害羞，但真诚的微笑和新鲜爆米花很快赢得了邻居们的喜爱；再写善良的镇民们被这个努力帮衬生病父亲的小男孩深深打动，没到中午就把每一袋爆米花都买光了；接着写伯纳德紧紧攥着赚来的硬币快步跑回家，兴奋地喊着能买食物和药了，并在梅瑞狄斯一家持续稳定的支持下一直卖着爆米花，帮着家里维持住了生计；最后使用部分倒装来点明，孩子们领悟到，真正的善良从来不在于直接施舍食物，而在于帮助别人靠自己的双手站稳脚跟。': (820613, 3),
    '第二段开头说，一切准备就绪后，伯纳德开始了他的新买卖，那么第一句就该顺势写出他挨家挨户售卖时的真实起步。这里要特别提醒大家，写小男孩第一次卖爆米花，千万别一上来就写他吆喝得像个老练的生意人，那样显得反而不够真实。我们回看原文第八段第四句，他带着爆米花去各家各户售卖，面对素不相识或者平时少有往来的邻居，一个懂事的小男孩一开始肯定会有些害羞！可他记着梅瑞狄斯太太刚才的叮嘱，始终带着真诚礼貌的微笑，再加上竹篮里飘出的阵阵新鲜爆米花香气，很快就融化了大家的距离感！于是我们可以这样写：挨家挨户敲门时，他一开始觉得有些害羞，但他的微笑和新鲜的爆米花很快就赢得了邻居们的喜爱。这样落笔，先抑后扬，既有小男孩初次尝试的真实羞涩，又用礼貌微笑与新鲜美味顺理成章地打开了局面。那第六句我们可以这样写：': (820717, 3),
    '微笑和新鲜爆米花打开局面之后，接下来就可以顺理成章地写出销售的喜人结果了。可大家想一想，当时镇上经济正处于下行期，为什么大家还愿意纷纷掏钱买下这些爆米花呢？原因原文开头早就交代得明明白白！我们回看原文第一段第四句，大家正努力互相帮助，共同迎接挑战。镇子本来就不大，邻里之间知根知底，看到这么小的伯纳德不哭不闹、靠自己勤劳的双手帮衬卧病在床的父亲，善良的镇民们心里怎么会不被深深触动呢？所以一传十、十传百，不到中午，竹篮里的每一袋爆米花便被抢购一空！我们可以用过去分词短语作原因状语来写：被这个努力帮衬生病父亲的小男孩深深打动，善良的镇民们没到中午就把每一袋爆米花都买光了。这一句，既完美照应了第一段小镇邻里守望相助的温暖底色，又再次扣回父亲生病的背景，让售罄的结果显得格外动人。那第七句我们可以这样写：': (820819, 3),
    '再听后半句的主句，看小镇乡邻守望相助，如何落成最暖心的结局。': (820851, 3),
    '前半句巧妙地把过去分词作原因状语和现在分词作后置定语融合在一起，后半句干脆交代中午前全部售罄，稳稳地呼应了第一段小镇邻里守望相助的温情底色。': (820877, 3),
    '一篮子爆米花中午前就全部卖光了，此刻的伯纳德最想做的第一件事肯定是什么呢？当然是第一时间把亲手赚来的钱交到妈妈手里！那他推开家门喊出的第一句话，怎样写才能既贴合小男孩的童真，又能和原文严丝合缝呢？我们回看原文第二段第四句，从前梅瑞狄斯太太一有空，就会给镇上的困难家庭送去食物和药品。对伯纳德一家来说，此刻最紧迫、最牵挂的，正是卧病在床的爸爸所需的药品和一家人的口粮！如今他终于能靠自己的双手买到这些必需品了，那份发自心底的骄傲与喜悦简直溢于言表。所以我们可以这样写：紧紧攥着自己赚来的硬币，伯纳德快步赶回家，兴奋地喊道：“妈妈，我们能买食物和药了！”这一句，既让小男孩手里攥着硬币飞奔回家的画面历历在目，又用一句发自肺腑的呼喊精准照应了前文急需食物和药品的困境。那第八句我们可以这样写：': (820929, 4),
    '第一天旗开得胜、满载而归之后，故事的后续发展要怎样写才既温暖又真实可信呢？同学们在高考续写中一定要记住：千万不要夸张地写“没过多久伯纳德就发了大财、开起了大工厂”，那样会瞬间破坏这篇故事的质朴和真实感。我们回看原文第一段第三句，故事开头明确交代过，经济下行期，许多家庭都在勉强维持生计。只要在梅瑞狄斯一家持续稳定的支持下，伯纳德一直踏踏实实地卖着爆米花，帮着家里稳稳地维持住了生计、渡过了难关，就已经是这个寒冬里最动人、最可信的胜利了！于是我们可以写：在他们持续稳定的支持下，伯纳德一直坚持卖着爆米花，并且帮着家里维持住了生计。这一句，不浮夸、不拔高，稳稳地回应了第一段许多家庭勉强维持生计的现实难题，让人读起来格外踏实温暖。那第九句我们可以这样写：': (821039, 4),
    '看到伯纳德靠自己的勤劳双手稳稳撑起了家计，全篇来到最后一句点睛升华！我们要怎么收尾，才能既不空喊生硬的大道理，又让阅卷老师眼前一亮呢？我们回看原文第二段第一句，开篇赞美梅瑞狄斯太太是一位极其善良又体贴的女士，从前她总是亲自给贫困家庭送去食物和药品；而这一次，她和三个孩子一起，帮小伯纳德找到了靠自己劳动挣钱的门路，保住了这个懂事男孩的尊严与希望！这里我们可以亮出高考续写极受青睐的部分倒装结构，再搭配工整的并列对照和非常地道的英文表达来收官：直到那一刻，孩子们才真正明白，真正的善良不在于直接施舍食物，而在于帮助别人靠自己的双手站稳脚跟。这一句，既自然回扣了开篇善良体贴与送去食物的伏笔，又把授人以鱼不如授人以渔的成长感悟写得真挚透彻、余韵悠长。那第十句我们可以这样写：': (823125, 3),
}
PER_CLIP_VOICE_INPUT = {
    '约翰兴致勃勃地说，我告诉你们咱们可以怎么做！还记得约翰叔叔寄给我们的那一大箱玉米吗？我们可以把它们做成金黄香脆的爆米花。': (
        ('兴致勃勃的', '幸致勃勃的'),
    ),
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：一切准备就绪后，伯纳德开始了他的新买卖。这一句直接把第一段的脉络倒推出来了——既然第二段一开头就已经一切准备就绪、准备出门做买卖了，那么第一段必须稳稳完成三个过渡：先写梅瑞狄斯太太打开约翰叔叔先前寄来的玉米箱，领着孩子们走进厨房，全家人分工合作爆出金黄的爆米花、装进纸袋再整齐码进竹篮；再写他们来到伯纳德居住的简朴小屋，向母子俩分享这个计划，伯纳德满怀希望地露出笑容，他的母亲也悄悄拭去感激的泪水；最后写梅瑞狄斯太太细心教他礼貌地向邻居问好，并把装满爆米花的竹篮递给他，自然衔接到第二段开头。': (
        ('倒推出来了——既然', '倒推出来了。…… 既然'),
        ('码进竹篮；再写他们', '码进竹篮。…… 再写他们'),
        ('感激的泪水；最后写', '感激的泪水。…… 最后写'),
    ),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：梅瑞狄斯太太听完约翰的点子，也觉得这是个好主意，那全家人下一步最自然、最紧迫的行动应该是什么呢？千万别停在原地继续空谈，必须立刻动手把爆米花做出来！做爆米花的原料从哪儿来？我们回看原文第八段第四句，约翰刚刚专门提到了，还记得约翰叔叔寄给我们的那一大箱玉米吗？我们可以把它们做成爆米花。原料早就备在家里了！这里刚好按照时间发生的先后顺序来选择时态。约翰叔叔把那一大箱玉米寄给我们，这件事发生在更早之前，所以要使用过去完成时。此刻，梅瑞狄斯太太打开玉米箱，领着孩子们走进厨房，发生在后面，就用一般过去时。这样落笔，既自然承接了题目开头中妈妈赞许好主意的那一幕，又稳稳扣回了原文中那一大箱玉米的关键道具。那第一句我们可以这样写：': (
        ('做出来！做爆米花', '做出来！…… 做爆米花'),
        ('在家里了！这里刚好', '在家里了！…… 这里刚好'),
        ('就用一般过去时。这样落笔，', '就用一般过去时。…… 这样落笔，'),
        ('关键道具。那第一句', '关键道具。…… 那第一句'),
    ),
    '领着孩子们走进厨房之后，怎样把制作爆米花的过程写得既生动又贴近生活呢？千万不要一笔带过说“他们很快就做好了爆米花”，因为我们回看原文第七段第一句，约翰当时满怀信心地喊道：“我有个绝妙的主意！我想到了一个我们大家都能一起帮忙完成的办法。”既然是大家一起帮忙完成，就一定要把梅瑞狄斯太太、克拉拉、约翰和哈里四个人全都写活！而且分工要合乎生活常理：灶台生火最需要大人把关，由妈妈来爆金黄的玉米最安全稳妥；细心的克拉拉热切地把刚出锅的爆米花装进一个个纸袋里；约翰和哈里两个男孩子则负责把装好的纸袋整整齐齐码进竹篮里。于是我们可以这样写：她爆着金黄的玉米，克拉拉热切地往纸袋里装，而约翰和哈里则把纸袋整齐地码进一只竹篮里。这一句，把原文中妈妈和三个孩子全员请进了热火朝天的厨房画面，既合乎生活常理，又充满家庭的温暖默契。那第二句我们可以这样写：': (
        ('全都写活！而且分工', '全都写活！…… 而且分工'),
        ('码进竹篮里。于是我们可以', '码进竹篮里。…… 于是我们可以'),
        ('温暖默契。那第二句', '温暖默契。…… 那第二句'),
    ),
    '一篮子金黄香脆的爆米花整齐码好之后，接下来最自然的情节推进是什么呢？同学们一定要注意情节的连贯性：伯纳德此时还根本不知道这个主意，所以千万不能直接跳到伯纳德出门去卖，而必须先把爆米花送到伯纳德家里，并且把计划跟他们母子俩说清楚！我们回看原文第三段第二句，那户人家里有卧病在床的父亲、为了照顾丈夫而无法出门工作的妻子，还有他们的小男孩。梅瑞狄斯太太前一天才刚探望过这家人，当然熟门熟路地带着孩子们提着竹篮找上门去。所以我们可以用简洁流畅的地点定语从句来写：很快，他们来到了伯纳德居住的那间简朴小屋，并向他和他的母亲分享了约翰的计划。这一笔，既自然完成了从梅瑞狄斯家厨房到伯纳德小屋的场景切换，又把计划的来龙去脉交代得合情合理。那第三句我们可以这样写：': (
        ('说清楚！我们回看原文', '说清楚！…… 我们回看原文'),
        ('找上门去。所以我们可以', '找上门去。…… 所以我们可以'),
        ('合情合理。那第三句', '合情合理。…… 那第三句'),
    ),
    '母子俩满怀感激地接受了这个计划之后，接下来我们就要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：一切准备就绪后，伯纳德开始了他的新买卖。既然第二段一开头就说“一切准备就绪后”，那么第一段最后一句，就必须把出发前的临行准备交代得稳妥清楚！我们回看原文第八段第四句，约翰原本就计划把爆米花装进纸袋里，让伯纳德带着去各家各户售卖。可伯纳德毕竟是个年纪还小的孩子，头一回出门做小买卖，心里难免有些没底。向来善良体贴的梅瑞狄斯太太一定会替他想到这一层，临行前温声教他怎么礼貌地向邻居打招呼，再把那只装满纸袋爆米花的竹篮交到他手里！于是我们可以这样收尾：梅瑞狄斯太太随后教他如何礼貌地向邻居们问好，一边把那只装满爆米花的竹篮递给了他。这一笔，既写活了梅瑞狄斯太太一贯善良体贴的性格，更与第二段开篇“一切准备就绪后，伯纳德开始了他的新买卖”严丝合缝。那第五句我们可以这样写：': (
        ('承接第二段。我们先来看一眼', '承接第二段。…… 我们先来看一眼'),
        ('稳妥清楚！我们回看原文', '稳妥清楚！…… 我们回看原文'),
        ('交到他手里！于是我们可以', '交到他手里！…… 于是我们可以'),
        ('严丝合缝。那第五句', '严丝合缝。…… 那第五句'),
    ),
    '我们先来看题目第一段给我们的开头：梅瑞狄斯太太听说约翰的主意后，也觉得这是个好点子。': (
        ('：梅瑞狄斯太太听说约翰的主意后，也觉得这是个好点子。', '：梅瑞狄斯太太，听说约翰的主意后，也觉得这是个好点子。'),
    ),
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：一切准备就绪后，伯纳德开始了他的新买卖。': (
        ('：一切准备就绪后，伯纳德开始了他的新买卖。', '：一切准备就绪后，伯纳德，开始了他的新买卖。'),
    ),
    '善良的镇民们在中午之前买光了每一袋。在这里，我们用强调整体的表达来凸显售卖的顺利，既合情合理，又呼应了开篇大家互相帮助的温暖氛围。': (
        ('强调整体', '强掉整体'),
    ),
    '听完梅瑞狄斯一家带来的这个暖心计划之后，伯纳德和妈妈会是什么反应呢？我们回看原文第四段第二句，梅瑞狄斯太太之前特意赞叹过：“他真是妈妈的好帮手。他非常想挣点钱……”对一个一心想替家里分担的小男孩来说，这份既能凭劳动挣钱、又不用伸手白拿施舍的方案，简直就像照进屋里的一束光！而站在一旁、因为要照料生病丈夫而一筹莫展的母亲，此刻看到邻居们如此贴心周到，又怎能不热泪盈眶呢？这里我们可以把母子俩的反应放进同一个画面里，前面用现在分词引出原因，后面亮出一个特别出彩的独立主格结构：听说自己能够挣钱，伯纳德满怀希望地绽放出灿烂的笑容，他的母亲则悄悄拭去了感激的泪水。这一句，一面写小男孩燃起希望的灿烂笑容，一面写母亲无声拭泪的深深感激，人物情感瞬间鲜活饱满。那第四句我们可以这样写：': (
        ('挣点钱', '郑点钱'),
        ('挣钱', '郑钱'),
        ('一束光！而站在', '一束光！…… 而站在'),
        ('热泪盈眶呢？这里我们', '热泪盈眶呢？…… 这里我们'),
        ('鲜活饱满。那第四句', '鲜活饱满。…… 那第四句'),
    ),
    '第二段开头说，一切准备就绪后，伯纳德开始了他的新买卖，那么第一句就该顺势写出他挨家挨户售卖时的真实起步。这里要特别提醒大家，写小男孩第一次卖爆米花，千万别一上来就写他吆喝得像个老练的生意人，那样显得反而不够真实。我们回看原文第八段第四句，他带着爆米花去各家各户售卖，面对素不相识或者平时少有往来的邻居，一个懂事的小男孩一开始肯定会有些害羞！可他记着梅瑞狄斯太太刚才的叮嘱，始终带着真诚礼貌的微笑，再加上竹篮里飘出的阵阵新鲜爆米花香气，很快就融化了大家的距离感！于是我们可以这样写：挨家挨户敲门时，他一开始觉得有些害羞，但他的微笑和新鲜的爆米花很快就赢得了邻居们的喜爱。这样落笔，先抑后扬，既有小男孩初次尝试的真实羞涩，又用礼貌微笑与新鲜美味顺理成章地打开了局面。那第六句我们可以这样写：': (
        ('显得反而不够真实', '显的反而不够真实'),
        ('不够真实。我们回看原文', '不够真实。…… 我们回看原文'),
        ('距离感！于是我们可以', '距离感！…… 于是我们可以'),
        ('打开了局面。那第六句', '打开了局面。…… 那第六句'),
    ),
    '微笑和新鲜爆米花打开局面之后，接下来就可以顺理成章地写出销售的喜人结果了。可大家想一想，当时镇上经济正处于下行期，为什么大家还愿意纷纷掏钱买下这些爆米花呢？原因原文开头早就交代得明明白白！我们回看原文第一段第四句，大家正努力互相帮助，共同迎接挑战。镇子本来就不大，邻里之间知根知底，看到这么小的伯纳德不哭不闹、靠自己勤劳的双手帮衬卧病在床的父亲，善良的镇民们心里怎么会不被深深触动呢？所以一传十、十传百，不到中午，竹篮里的每一袋爆米花便被抢购一空！我们可以用过去分词短语作原因状语来写：被这个努力帮衬生病父亲的小男孩深深打动，善良的镇民们没到中午就把每一袋爆米花都买光了。这一句，既完美照应了第一段小镇邻里守望相助的温暖底色，又再次扣回父亲生病的背景，让售罄的结果显得格外动人。那第七句我们可以这样写：': (
        ('明明白白！我们回看原文', '明明白白！…… 我们回看原文'),
        ('抢购一空！我们可以', '抢购一空！…… 我们可以'),
        ('格外动人。那第七句', '格外动人。…… 那第七句'),
    ),
    '一篮子爆米花中午前就全部卖光了，此刻的伯纳德最想做的第一件事肯定是什么呢？当然是第一时间把亲手赚来的钱交到妈妈手里！那他推开家门喊出的第一句话，怎样写才能既贴合小男孩的童真，又能和原文严丝合缝呢？我们回看原文第二段第四句，从前梅瑞狄斯太太一有空，就会给镇上的困难家庭送去食物和药品。对伯纳德一家来说，此刻最紧迫、最牵挂的，正是卧病在床的爸爸所需的药品和一家人的口粮！如今他终于能靠自己的双手买到这些必需品了，那份发自心底的骄傲与喜悦简直溢于言表。所以我们可以这样写：紧紧攥着自己赚来的硬币，伯纳德快步赶回家，兴奋地喊道：“妈妈，我们能买食物和药了！”这一句，既让小男孩手里攥着硬币飞奔回家的画面历历在目，又用一句发自肺腑的呼喊精准照应了前文急需食物和药品的困境。那第八句我们可以这样写：': (
        ('严丝合缝呢？我们回看原文', '严丝合缝呢？…… 我们回看原文'),
        ('药品的困境。那第八句', '药品的困境。…… 那第八句'),
    ),
    '第一天旗开得胜、满载而归之后，故事的后续发展要怎样写才既温暖又真实可信呢？同学们在高考续写中一定要记住：千万不要夸张地写“没过多久伯纳德就发了大财、开起了大工厂”，那样会瞬间破坏这篇故事的质朴和真实感。我们回看原文第一段第三句，故事开头明确交代过，经济下行期，许多家庭都在勉强维持生计。只要在梅瑞狄斯一家持续稳定的支持下，伯纳德一直踏踏实实地卖着爆米花，帮着家里稳稳地维持住了生计、渡过了难关，就已经是这个寒冬里最动人、最可信的胜利了！于是我们可以写：在他们持续稳定的支持下，伯纳德一直坚持卖着爆米花，并且帮着家里维持住了生计。这一句，不浮夸、不拔高，稳稳地回应了第一段许多家庭勉强维持生计的现实难题，让人读起来格外踏实温暖。那第九句我们可以这样写：': (
        ('可信的胜利了！于是我们可以', '可信的胜利了！…… 于是我们可以'),
        ('踏实温暖。那第九句', '踏实温暖。…… 那第九句'),
    ),
    '看到伯纳德靠自己的勤劳双手稳稳撑起了家计，全篇来到最后一句点睛升华！我们要怎么收尾，才能既不空喊生硬的大道理，又让阅卷老师眼前一亮呢？我们回看原文第二段第一句，开篇赞美梅瑞狄斯太太是一位极其善良又体贴的女士，从前她总是亲自给贫困家庭送去食物和药品；而这一次，她和三个孩子一起，帮小伯纳德找到了靠自己劳动挣钱的门路，保住了这个懂事男孩的尊严与希望！这里我们可以亮出高考续写极受青睐的部分倒装结构，再搭配工整的并列对照和非常地道的英文表达来收官：直到那一刻，孩子们才真正明白，真正的善良不在于直接施舍食物，而在于帮助别人靠自己的双手站稳脚跟。这一句，既自然回扣了开篇善良体贴与送去食物的伏笔，又把授人以鱼不如授人以渔的成长感悟写得真挚透彻、余韵悠长。那第十句我们可以这样写：': (
        ('部分倒装', '部分到装'),
        ('挣钱', '郑钱'),
        ('眼前一亮呢？我们回看原文', '眼前一亮呢？…… 我们回看原文'),
        ('尊严与希望！这里我们', '尊严与希望！…… 这里我们'),
        ('余韵悠长。那第十句', '余韵悠长。…… 那第十句'),
    ),
    '梅瑞狄斯太太满怀赞许地说，真希望你们能见见他，他真是妈妈的好帮手，特别想自己挣点钱，可我实在想不出他这么小能做些什么。': (
        ('挣点钱', '郑点钱'),
    ),
    '克拉拉心疼地说，真希望能帮他挣到钱，他们一家过得太艰难了。哈里立刻附和道，我也是这么想的，我们真应该做点什么去帮帮他们。': (
        ('挣到钱', '郑到钱'),
    ),
    '听完这个不用伸手白拿、可以凭劳动挣钱的好主意，我们先来看伯纳德瞬间的反应。': (
        ('挣钱', '郑钱'),
    ),
    '听说自己能够挣钱，伯纳德满怀希望地笑了。在这里，我们用现在分词短语引出原因，再用生动传神的动词写活了小男孩眼里重新燃起希望的灿烂笑容。': (
        ('挣钱', '郑钱'),
    ),
    '这句开头已经把第二段的走向大体定住了：先写伯纳德挨家挨户敲门，起初有些害羞，但真诚的微笑和新鲜爆米花很快赢得了邻居们的喜爱；再写善良的镇民们被这个努力帮衬生病父亲的小男孩深深打动，没到中午就把每一袋爆米花都买光了；接着写伯纳德紧紧攥着赚来的硬币快步跑回家，兴奋地喊着能买食物和药了，并在梅瑞狄斯一家持续稳定的支持下一直卖着爆米花，帮着家里维持住了生计；最后使用部分倒装来点明，孩子们领悟到，真正的善良从来不在于直接施舍食物，而在于帮助别人靠自己的双手站稳脚跟。': (
        ('部分倒装', '部分到装'),
        ('邻居们的喜爱；再写', '邻居们的喜爱。…… 再写'),
        ('都买光了；接着写', '都买光了。…… 接着写'),
        ('维持住了生计；最后使用', '维持住了生计。…… 最后使用'),
    ),
    '全篇最后收官使用了经典的部分倒装结构来点明成长感悟，并用工整的并列对照搭配非常地道的英文表达，稳稳地回扣了开篇善良体贴与送去食物的线索，立意真挚深刻而又余韵悠长。': (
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
    '第一段': '第一段 · 全家齐心，爆香玉米助起步',
    '第二段': '第二段 · 邻里温情，靠己自立悟真善',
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
        initial_prompt='二零二零年新高考一卷二卷、读后续写、小纸袋里的爆米花、梅瑞狄斯太太、约翰、哈里、克拉拉、伯纳德、约翰叔叔、爆米花、玉米箱、小纸袋、竹篮、简朴小屋、独立主格结构、挨家挨户、镇民、硬币、食物和药品、维持生计、站稳脚跟、部分倒装结构、余韵悠长、清清楚楚、在此之前、这样落笔、题目已经给出的第二段开头、来选择时态、过去完成时、一般过去时、现在分词短语、过去分词短语、地点定语从句、伴随状语、后置定语、宾语从句、时间状语从句、地道表达、固定表达。',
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
        neutral_tail = bool(stripped_exp) and (stripped_exp[-1] in '么吧了的呢啊着们' or stripped_exp.endswith('一下'))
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

    if '部分倒装结构' in expected_text:
        check_span('部分倒装结构', r'部分[倒道到导盗岛][装庄状撞妆]结构', 0.04, 65, (0.68, 1.60))

    if '千万别停在原地继续空谈' in expected_text:
        check_span('千万别停在原地继续空谈', r'千万别停在原地继续空[谈叹]', 0.22, 95, (1.10, 2.75))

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

    if '兴致勃勃' in expected_text:
        check_span('兴致勃勃', r'[兴幸杏性姓][致志制质智治][勃博搏薄伯泊]{2}', 0.04, 65, (0.42, 1.35))

    if '融合在一起' in expected_text:
        check_span('融合在一起', r'[融容荣][合和河]在一起', 0.04, 65, (0.45, 1.45))

    if '部分倒装句式' in expected_text:
        check_span('部分倒装句式', r'部分[倒道到导盗岛][装庄状撞]句[式室事]', 0.04, 65, (0.68, 1.70))

    if '来选择时态' in expected_text:
        check_span('来选择时态', r'来选[择则][时实十是食石识][态太台泰胎]', 0.04, 70, (0.55, 1.55))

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
            ok_dd = any(dd_py[i:i + 4] == ['di', 'dian', 'ding', 'yu'] and dd_py[i + 4] in ('cong', 'chong', 'zhong') and dd_py[i + 5] in ('ju', 'jiu', 'qu') for i in range(max(0, len(dd_py) - 5)))
            if not ok_dd:
                cadence_ok = False

    if '让步倒装' in expected_text:
        check_span('让步倒装', r'让[步部不][倒道到导盗岛][装庄状撞]', 0.05, 75, (0.45, 1.40))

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
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.04, 120, (0.55, 1.55))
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
    pinned[49824371482] = 'pumpkin-halloween-'
    pinned[49913942207] = 'popcorn-paper-bags-'
    pinned[49942550211] = 'popcorn-paper-bags-'
    pinned[49953172204] = 'popcorn-paper-bags-'
    pinned[49975356004] = 'popcorn-paper-bags-'
    pinned[50033117254] = 'popcorn-paper-bags-'
    try:
        runs = api('workflows/gaokao-popcorn-paper-bags-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'popcorn-paper-bags-'
    except Exception as exc:
        print('No prior popcorn-paper-bags runs yet:', exc, flush=True)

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
        is_natural_expr = t in NATURAL_EXPRESSIVE_CLIPS
        is_calm_narration = t in CALM_NARRATION_CLIPS
        is_tight_phrase = '后半句主句' in t
        has_colon_quote = is_natural_expr and ('：' in t) and (t.index('：') >= int(len(t) * 0.22))
        # ANTI-POLARIZATION RULE (v4): ALWAYS clone user's REAL warm lecture voice (prompt), NEVER flat opening_prompt!
        use_prompt = prompt
        max_attempts = 14 if is_warm else 12
        expr_candidates = []
        calm_candidates = []
        tight_candidates = []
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
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (10101 if t.startswith('今天我们来看') else (int(k[:6], 16) + 76123))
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
            min_calm_dur = units * 0.172
            if is_calm_narration and dur_s < min_calm_dur:
                last_reason = f'too_rushed_calm(dur={dur_s:.2f}s<{min_calm_dur:.2f}s,cps={units/dur_s:.2f})'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            if is_warm:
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
            elif (not is_calm_narration) and units >= 160 and dur_s < units * 0.158:
                last_reason = f'too_rushed_long(dur={dur_s:.2f}s<{units*0.158:.2f}s,cps={units/dur_s:.2f})'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * (2.25 if (is_warm and units >= 180) else (2.0 if (is_calm_narration or units >= 180) else 1.6)), -1.0, 1.0), sr):
                last_reason = 'breath'
                continue
            # GOLDEN-MIDDLE WARM HUMAN ENGINE (v4): rich 抑扬顿挫 + unhurried natural pace + moderate anti-falsetto (ZERO robot, ZERO 夹子音!)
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
                        lift_ratio = 0.99 if ('！' in voice_input and units <= 38) else (0.78 if units > 45 else 0.86)
                        if has_colon_quote and h_med < max(115.0, f1_med * lift_ratio):
                            last_reason = f'flat_quote_no_warm_lift(h1={f1_med:.1f}Hz,h2={h_med:.1f}Hz,dur={dur_s:.2f}s)'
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
                opening_ref='warm-human-v4' if is_warm else None,
            ))
            print(f'[ZH OK attempt={attempt+1} breaths={len(removed)}] {k} {t} | spoken={voice_input} -> {detail}', flush=True)
            gc.collect()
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
                gc.collect()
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
                gc.collect()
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
                gc.collect()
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
    doc.add_heading('小纸袋里的爆米花 · 同步逐字稿（2020 新高考Ⅰ/Ⅱ卷）', level=0)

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
    mp4 = work / '01-popcorn-paper-bags-full.mp4'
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
    docx_path = work / '03-popcorn-paper-bags-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x27',
        title='小纸袋里的爆米花',
        paper='2020年 新高考Ⅰ/Ⅱ卷',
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
        series_edition='popcorn-paper-bags-v1-4k-gold',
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
