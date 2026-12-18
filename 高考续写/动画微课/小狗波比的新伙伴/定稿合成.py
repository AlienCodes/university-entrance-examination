"""Synthesize, ASR-verify (100% Golden-Middle Warm Human Engine v4 + zero-breath/anti-falsetto/anti-robot), mix, verify, and export Episode 18 (2020 Zhejiang January - 小狗波比的新伙伴)."""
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
    # Ear-audit Pass 1-3 catches (100% personal ear-audit across all 93/93 ZH clips!):
    # Preserved Run 3 PASS 10/10 clips (byte-for-byte reused!):
    # - review[1]: 10/10 zero breath in Run 3!
    '第二段，从少年刚迈进前门波比就欢快飞扑、身后紧跟着毛茸茸的小身影，少年惊喜地放下行李袋、跪地把两只小家伙一并揽入怀中，到爸爸妈妈温暖地笑着、按时间先后用过去完成时讲起妈妈那个疯狂的主意如何哄好了波比，再到少年一边轻抚波比、任由小狗调皮扯着鞋带，一边开心笑起来、彻底放心它再也不会孤单，最后以表语前置完全倒装告别空荡寂静、定格欢笑满堂与双犬相伴的充实家园，全篇每一处伏笔都严丝合缝。': (841711, 3),
    # Run 4 surgical 5-clip perfection pass (preserved byte-for-byte!):
    # 1. S5 evidence: idiomatic 既温柔地回扣了 + connected 花生酱零食 across all 4 occurrences + lively (no ……)
    '波比的晚餐和散步全都恢复了往日的活力，接下来我们就要仔细考虑，第一段最后一句到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：几周之后，少年从大学回到了家里。同学们注意，既然第二段一开头直接跨度到了“几周之后”少年返家，那么第一段最后一句就千万不要提前剧透少年回来，而是要给出一幅温馨惬意的日常剪影，让时间的脚步自然向前流动！我们回看原文第五段第一句，父母曾经拿波比最爱的花生酱零食哄它，还破例让它坐上了沙发。那现在每到夜晚，两只小家伙一起美滋滋地分享完花生酱零食，就依偎着蜷缩在沙发上安心入睡，欢乐的日子就这样一天天悄悄滑过！于是我们可以这样收尾：每天晚上一起分享完花生酱零食，它们俩就依偎着蜷缩在沙发上，欢乐的日子就这样悄然滑过。这一笔，既温柔地回扣了花生酱零食和沙发这两个暖心细节，又用日子悄然滑过这一笔，与第二段开头衔接得天衣无缝。那第五句我们可以这样写：': (842101, 4),
    # 2. S5 example: connected 花生酱零食 (zero 酱|零 split!)
    '然后我们再看我们写的这句话：每天晚上一起分享完花生酱零食，它们俩就依偎着蜷缩在沙发上，欢乐的日子就这样悄然滑过。': (842207, 4),
    # 3. review[0]: connected 花生酱零食 (zero 酱|零 split!)
    '写完，我们回头看一眼整篇文章。第一段，从波比见到箱中小狗后微微愣住、凑近嗅闻、尾巴狂摇，温柔地把羞怯的小狗拱出纸箱并叼来最心爱的玩具，到两只小家伙在地毯上欢快翻滚嬉闹、爸爸妈妈如释重负地相视而笑，再到波比迅速找回往日欢快的精气神、吃光晚餐并每天领着小搭档去散步，最后每晚分享完花生酱零食，它们便依偎着蜷缩在沙发上，欢乐的日子悄悄滑过，无缝衔接到第二段开头。': (842311, 4),
    # 4. S6 check[1]: zero breath at 00:02.8 before 瞬间抓住了
    '句首亮出极其出彩的部分倒装结构，瞬间抓住了推门一刻的惊喜，后半句再配上极富画面感的复合结构，把小狗写成紧跟脚边毛茸茸的小身影，生动而又俏皮。': (842419, 4),
    # 5. S8 check[1]: zero leading inhale at 00:00 before 按时间先后顺序
    '按时间先后顺序一步步拼出来，先发生用过去完成时，然后发生用一般过去时，既巧妙呼应了原文妈妈提出疯狂主意的伏笔，又把时间逻辑理得清清楚楚。': (842527, 4),
    # Run 5 (v2) surgical 4-clip fix from user's Ep18 feedback (ZERO regression on all other 89/93 ZH clips!):
    # 1. S3 build[1] (09:35): seamless 感受整个家重获生机的宽慰时刻 (no 家重|获生机 split!)
    '再听后半句的主句和时间从句，感受整个家重获生机的宽慰时刻。': (843101, 5),
    # 2. S7 evidence (18:22-19:16): 双重欢迎 + 对称呼应(duì chèn hū yìng) + revised 镜像对照 + revised 此时，重逢的喜悦跃然纸上 + crisp 兴冲冲 (no 幸儿冲冲!)
    '刚进门就收获这么意想不到的双重欢迎，少年此刻的眼神和动作肯定充满惊喜！同学们写反应句时，一定要善于和文章开篇做对称呼应！我们回看原文第一段第二句，出发去大学前，少年曾俯下身去，紧紧抱住自己的老朋友道别；第三段第一句又写他把最后一件行李袋扛上肩头。那今天回到家里，面对奔涌而来的两只小狗，他自然是惊喜地瞪大了眼睛，第一时间把肩头的行李袋放下，单膝跪在地上，张开双臂，把两只兴冲冲扭来扭去的小家伙全都揽进怀里！这里句首用非常凝练的独立主格结构来定格他欣喜若狂的神态，主句配上一连串利落传神的动词，并且搭配不定式来表达目的：惊喜地瞪大了眼睛，少年放下手里的行李袋，单膝跪下，把两只扭来扭去的小家伙一起揽进了怀里。这一笔，与开篇含泪俯身拥别波比的画面遥相呼应，形成格外温暖的镜像对照，此时，重逢的喜悦跃然纸上。那第七句我们可以这样写：': (843907, 6),
    # 3. S7 check[1] (20:33): unbroken 4-char whole 镜像照应 (no 镜像|照应 split!)
    '句首用简洁有力的独立主格定格了少年欣喜若狂的神情，主句写他立刻放下行李袋、跪地把两只小家伙一起揽入怀中，与开篇离别时的俯身拥抱形成了极其动人的镜像照应。': (843311, 5),
    # 4. S8 build[0] (21:55): revised 借用一个简短传神的现在分词短语来进行起笔
    '温暖地大笑着。在这里，我们借用一个简短传神的现在分词短语来进行起笔，一下子就定下了全家重逢时轻松愉悦的谈话基调。': (843419, 5),
    # 5. S7 build[0] (5.5s): post-LUFS -43.8 dB micro-breath caught by audit-audio at 4.14-4.32s -> re-record spotless
    '面对突然冒出来的两只小狗，我们先来看前半句，定格少年瞬间的神态变化。': (844101, 6),
}

# Conservative natural breathing-pause markers on mega-long narration clips (>=180 chars) so pace stays unhurried (~5.15–5.45 cps)
# with ZERO rushing, ZERO breath, and crisp sentence boundary before 这样落笔 (Rule 29). Never add …… on review[0]/[1]!
PER_CLIP_VOICE_INPUT = {
    '在正式构思第一段之前，我们先看一下题目已经给出的第二段开头：几周之后，少年从大学回到了家里。这一句直接把第一段的脉络倒推出来了——既然几周后少年回家时，波比早就走出低落、和小狗处成了形影不离的好搭档，那么第一段必须稳稳完成三个层层推进的过渡：先写波比从微微一愣到凑近嗅闻、尾巴狂摇，温柔地把羞怯的小狗拱出纸箱并叼来自己最心爱的玩具；再写看着一大一小两只狗在地毯上欢快嬉闹，爸爸妈妈如释重负地相视微笑，欢快的狗叫声打破了屋子的沉寂；最后写波比很快重拾精气神、吃光晚餐并每天领着小搭档去散步，每晚分享完花生酱零食就相拥蜷缩在沙发上，欢乐的日子悄悄滑过，自然衔接到第二段开头。': (
        ('倒推出来了——既然', '倒推出来了。…… 既然'),
        ('最心爱的玩具；再写', '最心爱的玩具。…… 再写'),
        ('屋子的沉寂；最后写', '屋子的沉寂。…… 最后写'),
    ),
    '这句开头已经把第二段的走向大体定住了：先写少年刚迈进前门，波比就欢快地飞扑过来，身后还跟着一团毛茸茸的小身影，少年惊喜地放下行李袋、跪地把两只扭来扭去的小家伙一起揽进怀里；再写爸爸妈妈温暖地笑着，向他讲起在他离家的这几周里，妈妈那个疯狂的主意是如何让波比重新开心起来的；接着写少年一边轻抚波比、任由调皮的小狗拉扯鞋带，一边开心地笑了起来，彻底放心它再也不会孤单；最后彻底跳出空洞说教的套话，用表语前置完全倒装形成今昔对照，定格欢笑满堂、双犬相伴的温暖家园。': (
        ('一起揽进怀里；再写', '一起揽进怀里。…… 再写'),
        ('开心起来的；接着写', '开心起来的。…… 接着写'),
        ('再也不会孤单；最后', '再也不会孤单。…… 最后'),
    ),
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：题目第一段开头告诉我们，爸爸打开盒子，一只可爱的小狗出现在眼前。波比整整一周都闷闷不乐，此刻真正见到纸箱里的小家伙，它的第一反应应该怎么写才最真实自然呢？我们回看原文第七段第四句，刚才波比把鼻子贴在纸箱上，闻到气味后，它的尾巴开始极其缓慢地摆动，随后越摇越快。那现在盒子刚打开，一只毛茸茸的小狗突然露面，一只上了年纪的老狗肯定会先好奇地微微愣住片刻，紧接着探过身去仔细嗅一嗅这位新伙伴；而只要小狗发出一声轻柔的呜咽，波比心里那根弦立刻就被拨动了，尾巴瞬间就会从刚才的越摇越快，升级成欢快地猛摇起来！这里我们可以用现在分词短语起笔，后面接一个非常出彩的非限制性定语从句：微微愣了片刻，波比探过身去嗅了嗅这位新伙伴，小狗轻柔的呜咽声瞬间让它的尾巴欢快地猛摇起来。这样落笔，既自然承接了前文尾巴越摇越快的细节，又把一老一小初次见面的鲜活神态刻画得格外动人。那第一句我们可以这样写：': (
        ('最真实自然呢？我们回看原文', '最真实自然呢？…… 我们回看原文'),
        ('格外动人。那第一句', '格外动人。…… 那第一句'),
    ),
    '见到这位可爱的新伙伴，波比已经按捺不住心里的欢喜了！接下来第二句，我们千万不要泛泛地说“波比很喜欢小狗，它们成了好朋友”，而要拿出具体可感的动作细节，同时顺手接住原文中埋下的伏笔！我们回看原文第四段第二句，少年走后的整整一周，波比对晚餐、最心爱的玩具，甚至每日散步都提不起兴趣。那现在来了只初来乍到、还有些害羞的小狗，懂事的波比会怎么做呢？它完全可以像一位温柔体贴的大姐姐一样，先轻轻用鼻子把羞怯的小狗拱出纸箱，接着转身叼来自己最心爱的玩具，轻轻放在那对小小的爪子中间，像是在邀请新伙伴一起嬉戏！这里我们用现在分词短语带出轻拱的动作，主句再用一组温暖的并列动词来呈现：轻轻拱着羞怯的小狗走出纸箱，这位老姑娘叼来自己最心爱的玩具，温柔地放在了那对小爪子中间。这一笔，不仅让前文被冷落的最爱玩具重新派上用场，更把老狗波比温柔包容的“大姐姐”气质衬托得暖意融融。那第二句我们可以这样写：': (
        ('提不起兴趣。那现在', '提不起兴趣。…… 那现在'),
        ('暖意融融。那第二句', '暖意融融。…… 那第二句'),
    ),
    '波比主动把最心爱的玩具让给了小狗，两只小家伙很快就在客厅地毯上打成一片了！这时候，同学们别忘了把镜头拉回房间里另外两位重要人物——一直为波比发愁的爸爸和妈妈！我们回看原文第六段第二句，妈妈提出领养小狗时就笑着说过，现在家里除了他们俩就没有别人了，这个地方确实需要添点乐趣；而前面第四段第一句更写到，少了少年后，屋子寂静得像一座坟墓。现在看着波比和小狗在地毯上滚作一团、追逐嬉闹，爸爸妈妈悬着的心总算放了下来，两人一定相视露出了如释重负的笑容；与此同时，清脆欢快的狗叫声也顿时填满了原本寂静的房间！我们可以用现在分词短语引出画面，再接主句和时间从句：看着它们俩在地毯上欢快地翻滚嬉闹，爸爸妈妈相视露出了如释重负的笑容，欢快的狗叫声顿时充满了寂静的屋子。这一句，一面回应了爸爸妈妈此前对波比的满心牵挂，一面让寂静冷清的屋子重新响起欢声，前后对比鲜明动人。那第三句我们可以这样写：': (
        ('像一座坟墓。现在看着', '像一座坟墓。…… 现在看着'),
        ('鲜明动人。那第三句', '鲜明动人。…… 那第三句'),
    ),
    '迈出了友好的第一步之后，接下来的几天里，波比的生活发生了哪些肉眼可见的好转呢？同学们盘点一下原文中的伏笔就会发现，还有几处关键细节一定要在这一段照应到位！我们回看原文第五段第二句，之前爸爸妈妈费尽心思，可这位老姑娘就是找不回往日欢快的自己；第四段第二句也特意点出，波比之前既不肯吃晚餐，也不愿意去每日散步。那现在有了新伙伴陪在身边，波比的精气神自然很快就全部回来了——不仅每顿饭都乖乖把晚餐吃得干干净净，每天出门散步时，还会精神抖擞地领着精力充沛的小搭档走在前面！这里主句交代状态恢复，后面用两个并列的现在分词短语作伴随状语，画面既紧凑又饱满：没过多久，波比就找回了往日欢快的精气神，大口吃光自己的晚餐，每天散步时还精神抖擞地领着这位精力充沛的小搭档往前走。这一笔，把原文中晚餐、日常散步和往日欢快状态三条线索一口气全部照应到位，转变扎实可信。那第四句我们可以这样写：': (
        ('去每日散步。那现在', '去每日散步。…… 那现在'),
        ('转变扎实可信。那第四句', '转变扎实可信。…… 那第四句'),
    ),
    '波比的晚餐和散步全都恢复了往日的活力，接下来我们就要仔细考虑，第一段最后一句到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：几周之后，少年从大学回到了家里。同学们注意，既然第二段一开头直接跨度到了“几周之后”少年返家，那么第一段最后一句就千万不要提前剧透少年回来，而是要给出一幅温馨惬意的日常剪影，让时间的脚步自然向前流动！我们回看原文第五段第一句，父母曾经拿波比最爱的花生酱零食哄它，还破例让它坐上了沙发。那现在每到夜晚，两只小家伙一起美滋滋地分享完花生酱零食，就依偎着蜷缩在沙发上安心入睡，欢乐的日子就这样一天天悄悄滑过！于是我们可以这样收尾：每天晚上一起分享完花生酱零食，它们俩就依偎着蜷缩在沙发上，欢乐的日子就这样悄然滑过。这一笔，既温柔地回扣了花生酱零食和沙发这两个暖心细节，又用日子悄然滑过这一笔，与第二段开头衔接得天衣无缝。那第五句我们可以这样写：': (),
    '第二段开头说，几周之后，少年从大学回到了家里。大家站在少年的视角想一想：他出门上大学前，家里明明只有年迈的波比一只狗，而且他根本不知道爸爸妈妈在家里搞了一场大惊喜！所以推开前门的那一瞬间，画面一定要瞬间抓住眼球！我们回看原文第七段第一句，当时爸妈就是捧着大盒子走进这扇前门的；如今少年推门回家，他才刚刚迈进前门，老朋友波比就欢蹦乱跳地飞奔过来迎接他——而更让人惊喜的是，在波比的脚后跟旁边，居然还紧跟着一团毛茸茸的小身影，跌跌撞撞地欢快追着它一路小跑！这里我们可以亮出一个非常受阅卷老师青睐的高级句式：用否定副词置于句首构成部分倒装，表示“几乎刚迈进前门，波比就飞扑过来”，句尾再添上一个极富画面感的复合结构来引出小狗的身影：他刚迈进前门，波比就欢蹦乱跳地飞奔了过来，身后还紧跟着一团毛茸茸的小身影，跌跌撞撞地欢快追在它脚边。这一句，既有高级部分倒装句式带来的紧迫惊喜感，又把小狗比作紧跟脚边的毛茸茸小身影，画面俏皮灵动。那第六句我们可以这样写：': (
        ('回到了家里。大家站在', '回到了家里。…… 大家站在'),
        ('画面俏皮灵动。那第六句', '画面俏皮灵动。…… 那第六句'),
    ),
    '再听后半句的主句和时间从句，感受整个家重获生机的宽慰时刻。': (
        ('虫获生机', '重获生机'),
    ),
    '刚进门就收获这么意想不到的双重欢迎，少年此刻的眼神和动作肯定充满惊喜！同学们写反应句时，一定要善于和文章开篇做对称呼应！我们回看原文第一段第二句，出发去大学前，少年曾俯下身去，紧紧抱住自己的老朋友道别；第三段第一句又写他把最后一件行李袋扛上肩头。那今天回到家里，面对奔涌而来的两只小狗，他自然是惊喜地瞪大了眼睛，第一时间把肩头的行李袋放下，单膝跪在地上，张开双臂，把两只兴冲冲扭来扭去的小家伙全都揽进怀里！这里句首用非常凝练的独立主格结构来定格他欣喜若狂的神态，主句配上一连串利落传神的动词，并且搭配不定式来表达目的：惊喜地瞪大了眼睛，少年放下手里的行李袋，单膝跪下，把两只扭来扭去的小家伙一起揽进了怀里。这一笔，与开篇含泪俯身拥别波比的画面遥相呼应，形成格外温暖的镜像对照，此时，重逢的喜悦跃然纸上。那第七句我们可以这样写：': (
        ('双虫欢迎', '双重欢迎'),
        ('做对称呼应', '做对衬呼应'),
        ('幸冲冲', '兴冲冲'),
        ('扛上肩头。那今天', '扛上肩头。…… 那今天'),
        ('跃然纸上。那第七句', '跃然纸上。…… 那第七句'),
    ),
    '抱着一大一小两只活蹦乱跳的狗狗，少年心里肯定满是好奇：这只可爱的小家伙是从哪来的呢？接下来，自然就轮到爸爸妈妈笑着揭晓谜底了！我们回看原文第六段第一句，妈妈当初笑着说过，自己有一个可能听起来有点疯狂的主意，而爸爸之前一直在发愁怎么才能让波比开心起来。此刻看到儿子一脸惊喜，父母一定会温暖地笑着，向他娓娓道来事情的来龙去脉。这里刚好按照时间发生的先后顺序来选择时态。在儿子离家上大学的这几周里，妈妈那个疯狂的主意已经让波比重新开心起来，这件事发生在更早之前，所以要使用过去完成时。后来少年回到家里，父母温暖地笑着向他解释这件事，发生在后面，就用一般过去时。这样落笔，不仅让全篇父母领养小狗的暖心巧思圆满闭环，更借精准的时态先后对比展现出扎实的高考语法功底。那第八句我们可以这样写：': (
        ('来龙去脉。这里刚好', '来龙去脉。…… 这里刚好'),
        ('就用一般过去时。这样落笔，', '就用一般过去时。…… 这样落笔，'),
        ('语法功底。那第八句', '语法功底。…… 那第八句'),
    ),
    '听完爸爸妈妈讲起这几周里发生的趣事，少年心头一直悬着的牵挂也彻底放下了！同学们回看原文第一段第一句，出发上大学时，他俯下身动情地对老狗说“波比，我会非常想念你的”，他最担心的，正是自己不在家时，老朋友会孤零零地守在空房子里。那此刻他放下心来，我们千万不要干巴巴地写“他觉得很开心”，而要挑一个特别真实、让人会心一笑的生活细节——比如他坐在地毯上温柔地轻抚着波比，旁边的调皮小狗正兴致勃勃地拉扯着他的鞋带！看着眼前这一幕，少年开心地咧嘴笑了起来，心里明明白白地知道，波比往后再也不会感到孤单了！于是我们可以这样写：一边轻抚着波比，任由小狗调皮地扯着自己的鞋带，少年咧嘴笑了起来，心里明白它再也不会感到孤单了。这一笔，没有半句生硬的说教，只凭抚摸老狗与小狗扯鞋带这两个活灵活现的细节，就把少年内心的踏实与欢喜表达得淋漓尽致。那第九句我们可以这样写：': (
        ('守在空房子里。那此刻', '守在空房子里。…… 那此刻'),
        ('淋漓尽致。那第九句', '淋漓尽致。…… 那第九句'),
    ),
    '画面来到全篇最后一句收官，同学们写结尾千万不要每次都套用千篇一律的空洞大道理，真正高级的结尾，是把镜头拉远，用画面与对比让情感自然流淌！我们回看原文第四段第一句，少年刚离家时，原文用了一个令人印象极为深刻的比喻：少了少年住在家里，这栋房子寂静得像一座坟墓。那如今整座屋子呢？昔日那份空荡荡的寂静早已一去不返！客厅里洋溢着一家人的欢声笑语，脚边陪伴着一老一小两位忠实的朋友，这个家反而比以往任何时候都更加充实、更加充满生机！这里前半句我们可以用极其地道凝练的表语前置完全倒装来开篇，后半句再用充满生命力的形容词短语和比较级，干净利落地定格全家团圆的温暖画面：昔日空荡荡的寂静已然消散；洋溢着欢声笑语和两位忠实伙伴的陪伴，这个家比以往任何时候都更加丰盈温暖。这一句，完全跳出了生硬说教的套路模板，既有表语前置完全倒装的亮眼文采，又与前文寂静如墓形成首尾呼应，读起来格外打动人心。那第十句我们可以这样写：': (
        ('像一座坟墓。那如今', '像一座坟墓。…… 那如今'),
        ('格外打动人心。那第十句', '格外打动人心。…… 那第十句'),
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
    '第一段': '第一段 · 纸箱迎新，重拾欢快暖日长',
    '第二段': '第二段 · 归家惊喜，欢笑满堂映新颜',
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
        initial_prompt='二零二零年浙江卷一月、读后续写、小狗波比的新伙伴、波比、高瘦的少年、大学、行李袋、花生酱零食、沙发、纸箱、玩具、地毯、鞋带、毛茸茸的小身影、老姑娘、欢快吠声、独立主格结构、现在分词短语、非限制性定语从句、时间状语从句、伴随复合结构、伴随状语、部分倒装、表语前置完全倒装、高级倒装、来选择时态、过去完成时、一般过去时、在此之前、这样落笔、清清楚楚、余味悠长、久别重逢、重拾精气神、重获生机、双重欢迎、对称呼应、镜像对照、镜像照应、此时、来进行起笔、双重惊喜、题目已经给出的第二段开头、地道表达。',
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
        ('部分倒装', r'部分[倒道到导盗岛][装庄状撞妆]'),
        ('完全倒装', r'完全[倒道到导盗岛][装庄状撞妆]'),
        ('高级倒装', r'高级[倒道到导盗岛][装庄状撞妆]'),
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
                    if mg > 0.04 or val_ms > 55 or not (0.45 <= dur <= 1.45):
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

    if '花生酱零食' in expected_text:
        pb_matches = list(re.finditer(r'花生酱零食', heard_str))
        if not pb_matches:
            cadence_ok = False
            cadence_info['花生酱零食'] = 'NOT_MATCHED'
        else:
            for idx_pb, m_pb in enumerate(pb_matches):
                s_i, e_i = m_pb.start(), m_pb.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                jl_gap = round(char_spans[s_i + 3][1] - char_spans[s_i + 2][2], 3)
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                jl_val = _max_valley_ms(samples, sr, char_spans[s_i + 2][1], char_spans[s_i + 3][2], ref_db, -32.0)
                cadence_info[f'花生酱零食#{idx_pb+1}'] = {'max_gap': mg, 'jl_gap': jl_gap, 'valley_ms': val_ms, 'jl_val': jl_val, 'dur': dur}
                if jl_gap > 0.10 or jl_val > 35 or val_ms > 50 or not (0.48 <= dur <= 1.55):
                    cadence_ok = False

    if '感受整个家重获生机的宽慰时刻' in expected_text:
        check_span('重获生机', r'[重虫]获生机', 0.08, 45, (0.42, 1.25))
        check_span('整个家重获生机的宽慰时刻', r'整个家[重虫]获生机的宽慰时刻', 0.12, 65, (1.40, 3.60))

    if '双重欢迎' in expected_text:
        res_sc = check_span('双重欢迎', r'双[重虫]欢迎', 0.08, 55, (0.48, 1.35))
        if res_sc is not None:
            chong_dur = round(char_spans[res_sc[0] + 1][2] - char_spans[res_sc[0] + 1][1], 3)
            cadence_info['双重欢迎']['chong_dur'] = chong_dur
            if chong_dur < 0.10:
                cadence_ok = False

    if '对称呼应' in expected_text:
        res_dc = check_span('对称呼应', r'对[称衬趁][呼胡乎][应印映]', 0.08, 55, (0.48, 1.35))
        if res_dc is not None:
            s_dc, e_dc = res_dc
            t0_dc = max(0.0, char_spans[s_dc][1] - 0.30)
            t1_dc = min(len(samples) / sr, char_spans[e_dc - 1][2] + 0.30)
            sl_dc = audio_16k[int(t0_dc * 16000):int(t1_dc * 16000)]
            dc_segs, _ = model.transcribe(sl_dc, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            dc_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in dc_segs)))))
            dc_py = [p.lower() for p in lazy_pinyin(dc_zh, style=Style.NORMAL)]
            cadence_info['对称呼应']['unbiased_zh'] = dc_zh
            cadence_info['对称呼应']['unbiased_py'] = dc_py
            has_dc = any(
                dc_py[i] == 'dui' and dc_py[i + 1] in ('chen', 'cheng') and dc_py[i + 2] == 'hu' and dc_py[i + 3] in ('ying', 'yin')
                for i in range(len(dc_py) - 3)
            )
            if not has_dc:
                cadence_ok = False

    if '兴冲冲' in expected_text:
        check_span('兴冲冲', r'[兴幸性]冲冲', 0.08, 60, (0.35, 1.05))

    if '镜像对照' in expected_text:
        check_span('镜像对照', r'[镜静净][像向象][对队][照兆赵]', 0.08, 45, (0.46, 1.25))

    if '镜像照应' in expected_text:
        check_span('镜像照应', r'[镜静净][像向象][照兆赵][应印映]', 0.08, 45, (0.46, 1.25))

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
    """Download reusable recordings from previous runs (shared closing lines + prior poppy-new-friend shards)."""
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
    pinned[50171712723] = 'poppy-new-friend-'
    pinned[50185960719] = 'poppy-new-friend-'
    pinned[50203972685] = 'poppy-new-friend-'
    pinned[50208647163] = 'poppy-new-friend-'
    pinned[50235371213] = 'poppy-new-friend-'
    pinned[50250816646] = 'poppy-new-friend-'
    try:
        runs = api('workflows/gaokao-poppy-new-friend-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'poppy-new-friend-'
    except Exception as exc:
        print('No prior poppy-new-friend runs yet:', exc, flush=True)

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
        max_attempts = 14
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
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (831018 if t.startswith('今天我们来看') else (int(k[:6], 16) + 83018))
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
            breath_gain = 2.75 if t in FORCE_RERECORD_SEEDS else (2.45 if units >= 140 else 1.85)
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
                min_iqr = 24.0 if units >= 30 else 18.0
                min_span = 50.0 if units >= 30 else 38.0
                if f0_med < 114.0 or f0_iqr < min_iqr or f0_span < min_span:
                    last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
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
                        if wm > 172.0 or wp75 > 200.0:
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
                continue
            cand_seed = base_seed + attempt * 997
            w_score = (
                abs(dur_s - target_warm_dur) * 3.2
                + abs(f0_iqr - 30.0) * 1.0
                + abs(f0_med - 134.0) * 0.55
                + max(0.0, win_max_p75 - 178.0) * 0.9
                + len(removed) * 0.6
            )
            warm_candidates.append((w_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_p75))
            want_cands = 1 if units >= 250 else (2 if (units >= 35 or t.startswith('今天我们来看')) else 1)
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
    doc.add_heading('小狗波比的新伙伴 · 同步逐字稿（2020 浙江卷·1月）', level=0)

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
    mp4 = work / '01-poppy-new-friend-full.mp4'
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
    docx_path = work / '03-poppy-new-friend-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x28',
        title='小狗波比的新伙伴',
        paper='2020年 浙江卷（1月）',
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
        series_edition='poppy-new-friend-v2-4k-gold',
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
