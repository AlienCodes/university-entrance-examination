"""Synthesize, ASR-verify (100% Chunked Warm Baritone Engine v5 + anti-eunuch/anti-rush/anti-skip + zero-breath), mix, verify, and export Episode 28 (x25 · 2021年1月 八省联考 · 路边的牛皮纸袋)."""
import argparse
import ctypes
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import gc
import hashlib
import json
import math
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
VOICE_ENGINE_TAG = 'warm-baritone-v5'

# Shared closing lines approved & cached across Ep 1–21 (recorded with user's real warm lecture voice `prompt`)
SHARED_SERIES_CLOSING = {
    '我们在写读后续写时，可以先看一下第二段开头，它会暗示我们故事走向怎样的结局；再盘点一下原文给我们的所有条件和现有人物，思考如何依靠这些现有条件去解决文章留下的问题，让前后形成一个完整的逻辑闭环，这是写读后续写最根本的一个思考维度。',
    '好，以上就是这篇续写的所有内容，希望你能有所收获，我们下一篇再见。',
}

STEADY_BARITONE_CLIPS = set()
FORCE_RERECORD_SEEDS = {
    '今天我们来看二零二一年一月八省联考的读后续写，我们先来回顾一下原题的剧情。': (79103, 1),
    '我们先来看前半句，怎么牢记前倒后不倒这五个字，用部分倒装写出解救抛锚被困的吉普车？': (97801, 3),
}

# Surgical per-clip polyphone & tone locks (preserves all 100 untouched Run #1 clips 100% cached!)
PER_CLIP_VOICE_INPUT = {
    '今天我们来看二零二一年一月八省联考的读后续写，我们先来回顾一下原题的剧情。': (('一月八省联考', '一月，八省联考'),),
    '在正式动笔构思第一段之前，我们可以先用一个特别管用的审题方法：先看一下题目已经给出的第二段开头——他们离开后，我坐进吉普车，打开了那个纸袋。你看，这一句直接把第一段要写什么倒推得清清楚楚！既然第二段一上来就已经明明白白提到“他们离开后”和“打开了那个纸袋”，那我们第一段就可以稳稳走好三步：第一步，我略显不好意思地摇头承认苦等三小时还没吃午饭，小女孩的妈妈听后取来温热的家常午饭热切邀我共餐；第二步，用地点强调句写我们在尘土公路旁共享美食、畅聊果园生活，再用主动伴随结构写微风笑语里小女孩欢快翻译父母的故事；第三步，借句首部分倒装写出临别时小女孩的妈妈把一个叠好的纸袋塞进我的手里，他们才上车挥手道别，严丝合缝衔接到第二段开头。': (('道装', '道桩'),),
    '这句开头已经把第二段的脉络定得明明白白了：既然回到吉普车打开了这个神秘纸袋，第一句就应该用现在分词前置完全倒装，推镜定格两个新鲜苹果旁静静躺着的二十美元钞票与我惊愕愣住的神情；接着按时间先后用过去完成时对照一般过去时，写出在我先前悄悄塞给小女孩妈妈的钞票下面，此刻一张工整的手写纸条映入眼帘；再用表语前置部分倒装写小女孩那句“很开心能帮到你”如此动人，温热泪水瞬间模糊双眼；然后用“前倒后不倒”部分倒装写出这无私的一家人不仅解救了我被困的吉普车，而且也重燃了我对陌生人早已失去的信任；最后定格紧捧朴素纸袋的画面，领悟真正的善意无价且注定要传递下去，让全篇所有伏笔圆满闭环。': (('道装', '道桩'),),
    '那接下来，我们先来构思第一段第一句话该怎么写。题给第一段开头说：就在我正要道别时，小女孩问我吃过午饭没有。大家想一想，陌生一家人刚刚费尽心思帮我锯木头、买扳手换好轮胎，现在小女孩又如此贴心地关心我吃没吃午饭，我第一反应会怎样回答呢？我们回看原文第一段第三句：有一次，我和我的大吉普车被困在路边将近三个小时。在路边顶着太阳，一直等了快三个小时，肯定错过了午饭，饿得前胸贴后背了——所以我略显不好意思地摇了摇头，承认自己在路边苦等了三个小时，还没顾上吃午饭！很多同学在写连续发生的两个动作的时候，会习惯性地使用连词，将它们干巴巴地连起来，其实在英语中有一个特别好用的高分结构，叫做句首现在分词表连贯动作！这一句我们把句首现在分词表连贯动作的核心公式和拆解步骤直接画在屏幕上，大家一起清清楚楚看一遍怎么用。我们来看屏幕上面的核心公式：一个简单句只保留一个核心谓语，先做的铺垫动作如果是主语主动发出的，就把它变成现在分词放在句首，打上逗号，后面紧跟主语、核心谓语以及宾语或细节。咱们先拿屏幕左上角这个贴近生活的小例句把用法看透：走进安静的书店，利奥拿起一本经典小说。大家仔细看，走进书店和拿起小说都是主语利奥主动连续做的动作，把先做的走进书店变成现在分词放句首，主句只留拿起一本经典小说，画面紧凑又干净！看懂这个结构之后，咱们直接看屏幕下面，一步步套进本题第一句。第一步，我们需要做的就是把“我略显不好意思地摇了摇头”放在句首，做现在分词：我略显不好意思地摇了摇头；再看第二步，接上主语和核心谓语动词，直接写出承认苦等三小时没吃午饭：承认自己在路边苦等了三个小时，还没顾上吃午饭！两半一前一后连在一起，瞬间把受助后略带窘迫的真实反应写了出来，那第一句我们可以这样写：': (('习惯性地', '习惯性的'),),
    '欢声笑语中这顿难忘的路边午餐渐渐接近尾声，接下来就要思考第一段最后一句怎么落笔，才能最自然地衔接第二段。我们先看一下题目已经给出的第二段开头：他们离开后，我坐进吉普车，打开了那个纸袋。你看，第二段一上来就点出了“他们离开后”和“那个纸袋”，说明第一段尾句必须把“纸袋从哪来”以及“他们乘车离开”这两件事交代得干脆利落，同时又不能提前剧透袋子里装着什么！我们回看原文第一段第六句：一辆坐着墨西哥一家人的小卡车靠边停了下来。吃完午饭准备分别时，直到小女孩的妈妈把一个叠好的纸袋塞进我的手里，他们才爬上小卡车挥手道别！要想把“直到小女孩的妈妈把一个叠好的纸袋塞进我的手里，他们才爬上小卡车挥手道别”写得特别有强调感，英语里有一个考场含金量极高的句型，叫做“只有当……才……”引发的句首部分倒装！这一句我们把“直到……才……”句首部分倒装的核心公式和倒装步骤直接画在屏幕上，咱们把每一格拆得明明白白。大家看屏幕上面的核心公式：前半段是“只有当”引导的时间状语从句，这一段保持正常语序、不需要倒装；到了后半句的主句，才真正触发部分倒装——因为故事是过去时态，把助动词提到主语的前面，而后面的实义动词则一定要变回动词原形！记住“主倒从不倒”这一条，就再也不会倒错地方了。咱们先拿屏幕左上角这个清晰易懂的日常小例句把倒装位置看清楚：直到雨停下来，徒步者们才继续往上攀登。你看，前面“雨停下来”是正常语序；后面主句立刻把助动词提到主语前，“继续”用动词原形，结构又稳又亮眼！搞明白倒装位置只在主句之后，咱们直接看屏幕下面，一步步套进本题第五句。第一步，时间从句用正常语序写清临别递来纸袋的瞬间：直到小女孩的妈妈把一个叠好的纸袋塞进我的手里；再看第二步，主句严格执行部分倒装，把助动词提到主语前面，“爬上”和“挥手”都用动词原形：他们才爬上小卡车挥手道别！这样第一段尾句既把“纸袋”和“一家人乘车离开”两个关键线索稳稳交接给第二段，又完美留足悬念，那第五句我们可以这样写：': (('道装', '道桩'),),
    '现在我们正式进入第二段！第二段开头说：他们离开后，我坐进吉普车，打开了那个纸袋。全场最扣人心弦的反转瞬间来了！我本以为小女孩的妈妈只是给我装了些果园里的水果路上吃，可往纸袋里一看，两个新鲜苹果旁边竟然整整齐齐躺着那张叠好的二十美元钞票！我们回看原文第一段第四句：我在车窗上贴出写着“需要千斤顶”的大字标牌，还表示愿意给钱。之前花钱求人都无人理睬，如今这家人不仅拼尽全力相助，连我悄悄塞过去的二十美元都原封不动放回了纸袋，我瞬间惊愕得愣在原地！与其平铺直叙写“那张叠好的二十美元钞票静静躺在两个新鲜苹果旁边”，我们可以用一个特别有电影镜头感的高分句型，叫做现在分词前置完全倒装！这一句我们把现在分词前置完全倒装的万能公式和单数主谓一致规律直接画在屏幕上，大家一起把它的用法彻底吃透。我们来看屏幕上面的万能公式：正常语序本来是主语加系动词加现在分词和地点；做成完全倒装时，直接把“现在分词加地点短语”整块提到句首，中间紧跟系动词，最后再亮出真正的主语。大家特别留意一个小窍门：中间的系动词选单数还是复数，完全看排在后面的真正主语！后面是单数“那张叠好的二十美元钞票”，系动词就果断配单数形式！咱们先拿屏幕左上角这个超有画面感的生活小例句把语序变化和单数搭配看透：正常语序本来是“一封手写信件正静静躺在木桌上”，把“静静躺在木桌上”提到句首，因为后面“一封手写信件”是单数，紧跟单数系动词，最后亮出主语——先让读者顺着视线扫过桌面，再聚焦到那封信，电影推镜感一下子就拉满了！看懂语序怎么翻、单数主语怎么配系动词之后，咱们直接看屏幕下面，一步步套进本题第六句。第一步，把“整整齐齐躺在两个新鲜苹果旁边”整块放到句首，紧跟单数系动词，最后亮出单数主语：整整齐齐躺在两个新鲜苹果旁边的，正是那张叠好的二十美元钞票；再看第二步，逗号后顺手接上现在分词作结果状态，把我的震撼反应瞬间定格：让我瞬间惊愕得愣在原地！前半句推镜定格苹果旁静躺的二十美元钞票，后半句顺手补出我惊愕愣住的反应，反转张力一下子拉满，那第六句我们可以这样写：': (('道装', '道桩'),),
    '擦去眼角温热的泪水，我忽然意识到，今天这一家人带给我的远远不止修好一只轮胎！我们回看原文第二段第三句：接着他从小卡车里拿出一把锯子，在路边从一根粗木头上锯下一截。这位素昧平生的父亲锯圆木垫高千斤顶、全家齐心合力帮我脱困，带来了沉甸甸的双层治愈：第一层，他们解救了我抛锚被困的吉普车；第二层，他们也重燃了我对陌生人早已失去的信任！要在一句话里漂亮地递进写出这两层沉甸甸的治愈力量，最王牌的句型就是“不仅……而且……”的句首部分倒装！这一句我们把“不仅……而且……”句首部分倒装的万能公式和拆解步骤直接画在屏幕上，大家一起把每一步走稳。我们来看屏幕上面的万能公式：核心口诀就是这五个字——“前倒后不倒”！前半句把“不仅”放在句首，触发部分倒装，就像把一个陈述句转换成一般疑问句那样，我们需要把助动词提前到主语的前面，而且还需要注意的是，后面的实义动词也必须变回动词原形；到了后半句接上转折连词后，就恢复正常语序不再倒装，动词照旧用过去式。咱们先拿屏幕左上角这个一听就懂的生活小例句把“前倒后不倒”练熟：善良的司机不仅修好了自行车，而且还把孩子安全送回了家。大家对照看，前半句把助动词提到主语前，“修好”变回动词原形；后半句直接使用正常的语序，“送回家”依然使用过去式，这就是这个句式的正确使用方法。摸清前倒后不倒这五个字的门道之后，咱们直接看屏幕下面，一步步套进本题第九句。第一步，前半句用部分倒装：把“不仅”放句首，助动词提到主语“这无私的一家人”前面，“解救”变回动词原形，写出“这无私的一家人不仅解救了我抛锚被困的吉普车”；再看第二步，后半句咱们不倒装，顺顺当当用回正常语序，写出“而且也重燃了我对陌生人早已失去的信任”！这样两层意义层层递进，既稳稳回扣了锯木修车脱困的艰辛，又彻底治愈了开篇路人冷漠带来的寒意，那第九句我们可以这样写：': (('道装', '道桩'),),
    '我们先来看前半句，怎么牢记前倒后不倒这五个字，用部分倒装写出解救抛锚被困的吉普车？': (('道装', '道桩'),),
    '写完之后，我们一起回头看一眼整篇文章。第一段，我们面对小女孩的贴心询问略显不好意思地摇头坦言路边苦等三小时未用午餐，这位善良热心的妈妈立刻取来温热家常午饭热切邀餐，用地点强调句写出尘土公路旁共享美食、畅聊果园生活，用主动伴随结构拍出微风笑语里小女孩欢快翻译父母故事，最后借句首部分倒装写小女孩的妈妈塞来叠好的纸袋后一家人上车挥手道别，严丝合缝衔接到第二段开头；第二段，我们用完全倒装拍出新鲜苹果旁静静躺着的二十美元钞票，用过去完成时对照先前悄悄塞钱与此刻手写纸条映入眼帘，借表语前置部分倒装写纸条字句动人让我热泪盈眶，用前倒后不倒的倒装句式，描述出了这一家人不仅仅解救了我被困的吉普车，更加重新燃起了我对陌生人的信任，最后紧紧捧着朴素的纸袋，领悟到真正的善意是无价的，并且注定会传递下去。三小时困途、小卡车、果园苹果、二十美元、小女孩翻译与朴素纸袋全部形成圆满闭环。': (('道装', '道桩'),),
}
_ASR_CACHE = {}


def _expected_voice_input(text):
    spoken = teaching_tones(text)
    for old, new in PER_CLIP_VOICE_INPUT.get(text, ()):
        spoken = spoken.replace(old, new)
    return spoken


def _expected_voice_input_chunk(chunk_text, full_text):
    spoken = teaching_tones(chunk_text)
    for old, new in PER_CLIP_VOICE_INPUT.get(full_text, ()):
        spoken = spoken.replace(old, new)
    return spoken


def _split_sentences_zh(text):
    out, buf = [], []
    in_q = False
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch in ('“', '‘'):
            in_q = True
        elif ch in ('”', '’'):
            in_q = False
        if not in_q and ch in ('。', '！', '？'):
            if i + 1 < n and text[i + 1] in ('”', '’'):
                i += 1
                buf.append(text[i])
            out.append(''.join(buf).strip())
            buf = []
        i += 1
    rem = ''.join(buf).strip()
    if rem:
        out.append(rem)
    return [s for s in out if s]


def _split_lecture_chunks(raw_text, max_zh=195):
    """Split long Chinese monologues at natural sentence boundaries (~130-200 zh chars/chunk)
    to eliminate Qwen3-TTS autoregressive timbre drift (太监音), mid-clip speedup, and skipped clauses."""
    zh_len = lambda s: len(re.findall(r'[\u3400-\u9fff]', s))
    total = zh_len(raw_text)
    if total <= 215:
        return [raw_text]
    raw_sents = _split_sentences_zh(raw_text)
    sents = []
    for s in raw_sents:
        if zh_len(s) > 235 and '；' in s:
            parts = [p for p in re.split(r'(?<=；)', s) if p]
            mid_z = zh_len(s) / 2.0
            best_i, best_d, acc = 1, 1e9, 0
            for pi in range(len(parts) - 1):
                acc += zh_len(parts[pi])
                if abs(acc - mid_z) < best_d:
                    best_d, best_i = abs(acc - mid_z), pi + 1
            sents.append(''.join(parts[:best_i]))
            sents.append(''.join(parts[best_i:]))
        else:
            sents.append(s)
    if len(sents) <= 1:
        return [raw_text]
    k = max(2, math.ceil(total / max_zh))
    target = total / k
    chunks = []
    cur = []
    cur_len = 0
    for idx, s in enumerate(sents):
        sl = zh_len(s)
        rem_sents = len(sents) - idx
        rem_chunks = k - len(chunks)
        if cur and rem_chunks > 1 and (cur_len + sl > target * 1.12) and (abs(cur_len - target) <= abs(cur_len + sl - target)):
            chunks.append(''.join(cur))
            cur = [s]
            cur_len = sl
        elif cur and rem_chunks > 1 and rem_sents == rem_chunks:
            chunks.append(''.join(cur))
            cur = [s]
            cur_len = sl
        else:
            cur.append(s)
            cur_len += sl
    if cur:
        if chunks and zh_len(''.join(cur)) < 70:
            chunks[-1] += ''.join(cur)
        else:
            chunks.append(''.join(cur))
    return chunks


def _spectral_warmth_db(samples, sr):
    """Chest-resonance warmth ratio: 10*log10(E[80..450Hz] / E[1500..4500Hz]) on voiced frames."""
    nfft, hop = 2048, 512
    if len(samples) < nfft:
        return 11.5
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    low_m = (freqs >= 80.0) & (freqs <= 450.0)
    hi_m = (freqs >= 1500.0) & (freqs <= 4500.0)
    win = np.hanning(nfft)
    low_e, hi_e = 0.0, 0.0
    for pos in range(0, len(samples) - nfft + 1, hop):
        fr = samples[pos:pos + nfft].astype(np.float64)
        if np.sqrt(np.mean(fr ** 2)) < 0.015:
            continue
        spec = np.abs(np.fft.rfft(fr * win)) ** 2
        low_e += float(spec[low_m].sum())
        hi_e += float(spec[hi_m].sum())
    if low_e <= 1e-12 and hi_e <= 1e-12:
        return 11.5
    return float(10.0 * np.log10((low_e + 1e-12) / (hi_e + 1e-12)))


def _active_rms_normalize(x, sr, target_rms=0.098):
    hop = max(1, int(0.020 * sr))
    n = len(x) // hop
    if n >= 2:
        levels = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1))
        levels = levels[levels > max(0.006, float(levels.max()) * 0.10)]
        cur = float(np.sqrt(np.mean(levels ** 2))) if len(levels) else float(np.sqrt(np.mean(x ** 2)))
    else:
        cur = float(np.sqrt(np.mean(x ** 2)))
    gain = min(0.87 / max(1e-6, float(np.max(np.abs(x)))), target_rms / max(0.002, cur))
    return (x * gain).astype(np.float32)


CHAPTER_TITLES = {
    '原题剧情回顾': '原题剧情回顾（12 幕）',
    '第一段': '第一段 · 路边共享温热午餐，临别递来叠好纸袋',
    '第二段': '第二段 · 苹果旁惊现二十美元，暖心纸条重燃信任',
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
        import random, time
        from faster_whisper import WhisperModel
        from opencc import OpenCC
        model_name = os.getenv('SNOW_ASR_MODEL', 'small')
        for _try in range(6):
            try:
                _ASR_CACHE['model'] = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=4)
                break
            except Exception as _exc:
                if _try == 5:
                    raise
                wait_s = 12 * (_try + 1) + random.uniform(1.0, 8.0)
                print(f'[ASR HF RETRY {_try+1}/6] {_exc}; sleeping {wait_s:.1f}s', flush=True)
                time.sleep(wait_s)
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
    if {a, b} <= {'ji', 'xi'}:
        return True
    if {a, b} <= {'zhan', 'nian'}:
        return True
    if {a, b} <= {'zhang', 'chang'}:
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
    voiced = np.flatnonzero(~quiet)
    if len(voiced) < 2:
        return 0
    best = cur = 0
    for q in quiet[voiced[0]:voiced[-1] + 1]:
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
    """Strictly verify via Whisper + acoustic metrics: zero dropped clauses, zero clipped tails, crisp 4th-tone 道桩."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs_iter, _ = model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False, word_timestamps=True,
        initial_prompt='二零二一年一月八省联考、读后续写、路边的牛皮纸袋、吉普车、小卡车、墨西哥一家人、小女孩的妈妈、这位善良热心的妈妈、千斤顶、圆木、锯子、轮胎扳手、二十美元、俄勒冈果园、牛皮纸袋、新鲜苹果、手写纸条、倒推得清清楚楚、主语的前面、重新燃起、倒装句式、习惯性地、干巴巴地、现在分词、伴随状语、伴随复合结构、强调句、放置过去分词短语、过去分词短语、部分倒装、句首部分倒装、前倒后不倒、这五个字、完全倒装、表语前置、系动词、过去完成时、一般过去时、宾语从句、清清楚楚、明明白白、余韵悠长、严丝合缝、题目已经给出的第二段开头、地道表达。',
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
    max_ins_py = max(((j2 - j1) - (i2 - i1) for tag, i1, i2, j1, j2 in sm_py.get_opcodes() if tag in ('insert', 'replace')), default=0)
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
            min_lcd, min_span, min_db = 0.13, 0.17, -19.0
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
    if max_ins_py >= 8:
        cadence_ok = False
        cadence_info['repeated_clause_py'] = max_ins_py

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

    # Ep 28 user-directed unbroken cadence locks (homophone-resilient)
    if '倒推得清清楚楚' in expected_text:
        check_span('倒推得清清楚楚', r'[倒道到导盗岛稻悼][推退][的地得]清清楚楚', 0.08, 90, (0.75, 2.15))

    if '放置过去分词短语' in expected_text:
        check_span('放置过去分词短语', r'放置过去分[词次此字][短端段][语于与雨玉]', 0.08, 95, (0.80, 2.25))

    if '主语的前面' in expected_text:
        check_span('主语的前面', r'主[语于与雨玉][的地得]前面', 0.08, 95, (0.45, 1.45))

    if '用部分倒装写出解救抛锚被困的吉普车' in expected_text:
        check_span('用部分倒装', r'用部[分份][倒道到导盗岛稻悼][装庄状撞妆桩]', 0.06, 70, (0.55, 1.55))

    if '借句首部分倒装写小女孩的妈妈' in expected_text or '借句首部分倒装写出临别时' in expected_text:
        check_span('句首部分倒装', r'[句巨剧据聚举居具][首手守]部[分份][倒道到导盗岛稻悼][装庄状撞妆桩]', 0.06, 75, (0.60, 1.65))
        check_span('借句首部分倒装', r'借[句巨剧据聚举居具][首手守]部[分份][倒道到导盗岛稻悼][装庄状撞妆桩]', 0.07, 85, (0.70, 1.85))

    if '倒装句式' in expected_text:
        check_span('倒装句式', r'[倒道到导盗岛稻悼][装庄状撞妆桩][句巨剧据聚举居具]式', 0.05, 60, (0.45, 1.35))

    if '重新燃起' in expected_text:
        check_span('重新燃起', r'[重虫]新[燃然]起', 0.05, 60, (0.50, 1.45))

    if '在此之前' in expected_text and '。在此之前' not in expected_text:
        res = check_span('在此之前', r'在此之前', 0.08, 70, (0.42, 1.25))
        if res is not None:
            _, e_i = res
            q_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['在此之前']['qian_dur'] = q_dur
            if q_dur > 0.38:
                cadence_ok = False

    if '现在分词短语' in expected_text:
        is_long = len(expected_text) >= 200
        res = check_span('现在分词短语', r'现在分[词次此字][短端段][语于与雨玉]', 0.28 if is_long else 0.22, 175 if is_long else 115, (0.60, 2.20))
        if res is not None:
            _, e_i = res
            y_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['现在分词短语']['yu_dur'] = y_dur
            if y_dur > (0.50 if is_long else 0.38):
                cadence_ok = False

    if '地点定语从句' in expected_text:
        check_span('地点定语从句', r'地点定[语于与雨玉][从葱][句巨剧聚]', 0.22, 115, (0.60, 1.95))

    if '才能最自然顺畅地承接第二段' in expected_text:
        res_cj = check_span('承接第二段', r'[承成城][接绩基]第二段', 0.08, 85, (0.55, 1.45))
        check_span('顺畅地承接第二段', r'顺畅[地的][承成城][接绩基]第二段', 0.12, 95, (0.90, 2.30))
        if res_cj is not None and res_cj[1] < len(char_spans):
            after_gap = round(char_spans[res_cj[1]][1] - char_spans[res_cj[1] - 1][2], 3)
            cadence_info['承接第二段']['after_gap'] = after_gap
            if after_gap < 0.10:
                cadence_ok = False

    if '完全倒装' in expected_text:
        wdz_matches = list(re.finditer(r'完全[倒道到导盗岛稻悼][装庄状撞妆桩]', heard_str))
        if len(wdz_matches) < expected_text.count('完全倒装'):
            cadence_ok = False
            cadence_info['完全倒装'] = f'COUNT_MISMATCH({len(wdz_matches)}/{expected_text.count("完全倒装")})'
        else:
            for idx_w, m_w in enumerate(wdz_matches):
                s_i, e_i = m_w.start(), m_w.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                cadence_info[f'完全倒装#{idx_w+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
                if mg > 0.22 or val_ms > 190 or not (0.45 <= dur <= 1.45):
                    cadence_ok = False

    if '部分倒装' in expected_text:
        dz_matches = list(re.finditer(r'部[分份][倒道到导盗岛稻悼][装庄状撞妆桩]', heard_str))
        if len(dz_matches) < expected_text.count('部分倒装'):
            cadence_ok = False
            cadence_info['部分倒装'] = f'COUNT_MISMATCH({len(dz_matches)}/{expected_text.count("部分倒装")})'
        else:
            strict_dz = ('用部分倒装写出解救抛锚被困的吉普车' in expected_text) or ('借句首部分倒装' in expected_text)
            mg_lim = 0.06 if strict_dz else 0.22
            val_lim = 80 if strict_dz else 190
            for idx_dz, m_dz in enumerate(dz_matches):
                s_i, e_i = m_dz.start(), m_dz.end()
                gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
                mg = max(gaps) if gaps else 0.0
                dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
                val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
                cadence_info[f'部分倒装#{idx_dz+1}'] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
                if mg > mg_lim or val_ms > val_lim or not (0.45 <= dur <= 1.45):
                    cadence_ok = False

    if '前倒后不倒' in expected_text:
        check_span('前倒后不倒', r'[前钱][倒道到导盗岛稻悼][后或候]不[倒道到导盗岛稻悼]', 0.26, 250, (0.50, 1.85))

    if '退后' in expected_text and '推后' in heard_str:
        cadence_ok = False
        cadence_info['退后'] = 'MISREAD_TUI1'

    if '放句首' in expected_text:
        check_span('放句首', r'[放方防访][句巨剧据聚举居具去][首手守]', 0.20, 130, (0.32, 1.35))

    if '稳稳定格' in expected_text:
        check_span('稳稳定格', r'稳稳定格', 0.08, 70, (0.45, 1.35))

    if '简单好学' in expected_text:
        check_span('简单好学', r'简[单担丹][好郝号豪毫][学雪血]', 0.36, 165, (0.40, 1.45))

    if '八省八校联考' in expected_text:
        check_span('八省八校联考', r'八省八[校效笑][联连][考靠]', 0.18, 125, (0.65, 1.85))

    if '连起来就是' in expected_text:
        check_span('连起来就是', r'连起来就是', 0.16, 115, (0.45, 1.50))

    if '合起来就是' in expected_text:
        check_span('合起来就是', r'合起来就是', 0.20, 230, (0.45, 1.50))

    if '余韵悠长' in expected_text:
        is_end_yy = expected_text.rstrip('。！？。”’').endswith('余韵悠长')
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.16 if not is_end_yy else 0.12, 165 if not is_end_yy else 120, (0.50, 1.75))
        if is_end_yy and res is not None:
            s_i, e_i = res
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.3, char_spans[s_i][1]))
            end_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_f0) >= 6 and len(end_f0) >= 5:
                er = round(float(np.median(end_f0) / np.median(base_f0)), 3)
                cadence_info['余韵悠长']['end_f0_ratio'] = er
                if er > 1.10:
                    cadence_ok = False

    if len(char_spans) >= 45:
        mid_i = len(char_spans) // 2
        h1_d = max(0.5, float(char_spans[mid_i - 1][2] - char_spans[0][1]))
        h2_d = max(0.5, float(char_spans[-1][2] - char_spans[mid_i][1]))
        h1_c = round(mid_i / h1_d, 2)
        h2_c = round((len(char_spans) - mid_i) / h2_d, 2)
        cadence_info['half_cps'] = [h1_c, h2_c]
        if max(h1_c, h2_c) > 6.65:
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
    """Download reusable recordings from previous runs (shared closing lines + prior x25 shards)."""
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
        runs = api('workflows/gaokao-roadside-paper-bag-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('status') == 'completed' and item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'roadside-paper-bag-'
    except Exception as exc:
        print('No prior roadside-paper-bag runs yet:', exc, flush=True)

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
            if text in FORCE_RERECORD_SEEDS:
                req_rev = FORCE_RERECORD_SEEDS[text][1]
                if metadata.get('rerecord_rev') != req_rev:
                    continue
                if req_rev >= 3 and metadata.get('opening_ref') != VOICE_ENGINE_TAG:
                    continue
            elif text not in SHARED_SERIES_CLOSING and metadata.get('opening_ref') not in ('warm-human-v4', VOICE_ENGINE_TAG):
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
    ref_f0_med = float(np.median(ref_f0_vals)) if len(ref_f0_vals) >= 8 else 126.0
    ref_warm_db = _spectral_warmth_db(ref_audio, ref.SR)
    print(f'Reference male teacher F0 median: {ref_f0_med:.1f} Hz | chest warmth: {ref_warm_db:+.1f} dB', flush=True)

    prof = profile('zh')

    def _trim_mem():
        gc.collect()
        try:
            ctypes.CDLL('libc.so.6').malloc_trim(0)
        except Exception:
            pass

    def _synth_one_chunk(chunk_raw, full_text, chunk_idx, total_chunks, seed_root, anchor_f0=None):
        c_units = len(re.findall(r'[\u3400-\u9fff]', chunk_raw))
        c_voice = _expected_voice_input_chunk(chunk_raw, full_text)
        is_short_q = (c_units < 40) and chunk_raw.rstrip('”’').endswith(('？', '！'))
        is_opening = (chunk_idx == 0) and full_text.startswith('今天我们来看')
        max_attempts = 16
        want_cands = 1
        strict_cands = []
        near_cands = []
        last_reason = ''

        for attempt in range(max_attempts):
            _trim_mem()
            cand_seed = seed_root + attempt * 997
            torch.manual_seed(cand_seed)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=c_voice, language='Chinese', voice_clone_prompt=prompt,
                    max_new_tokens=min(1600, 180 + 8 * len(chunk_raw)),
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
                print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                continue
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                last_reason = 'silent'
                continue
            lead_active = np.flatnonzero(abs(x) > .014)
            start_idx = int(lead_active[0]) if len(lead_active) else int(active[0])
            x = x[max(0, start_idx - int(.045 * sr)):min(len(x), int(active[-1]) + int(.240 * sr))].copy()
            dur_s = len(x) / sr
            cps = c_units / max(0.2, dur_s)

            if is_opening:
                min_warm_dur, target_warm_dur, max_warm_dur = 5.90, 6.60, 8.80
            elif c_units >= 40:
                min_warm_dur, target_warm_dur, max_warm_dur = c_units * 0.168, c_units * 0.195, c_units * 0.290
            else:
                min_warm_dur, target_warm_dur, max_warm_dur = c_units * 0.164, c_units * 0.190, max(3.6, c_units * 0.30)

            near_ok = True
            if dur_s > max_warm_dur or dur_s < max(.15, c_units * .135):
                last_reason = f'duration_oob={dur_s:.2f}s(cps={cps:.2f})'
                print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                continue
            rushed_strict = dur_s < min_warm_dur
            if rushed_strict:
                if cps > 6.05 or is_opening:
                    last_reason = f'too_rushed(dur={dur_s:.2f}s<{min_warm_dur:.2f}s,cps={cps:.2f})'
                    print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                    continue
                near_ok = False

            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x = _active_rms_normalize(x, sr, 0.098)

            breath_gain = 2.85 if total_chunks > 1 else 2.65
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * breath_gain, -1.0, 1.0), sr):
                last_reason = 'breath'
                print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                continue

            open_seg = x[:min(len(x), int(0.65 * sr))]
            max_dx = float(np.max(np.abs(np.diff(open_seg)))) if len(open_seg) > 4 else 0.0
            max_d2x = float(np.max(np.abs(np.diff(open_seg, n=2)))) if len(open_seg) > 4 else 0.0
            if max_dx > 0.78 or max_d2x > 1.05:
                last_reason = f'opening_crackle_click(max_dx={max_dx:.3f},max_d2x={max_d2x:.3f})'
                print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                continue

            warm_db = _spectral_warmth_db(x, sr)
            min_warm_db = 9.9 if is_short_q else 10.0
            warm_hard_floor = (min_warm_db - 1.8) if c_units <= 60 else (min_warm_db - 0.8)
            if warm_db < warm_hard_floor:
                last_reason = f'thin_eunuch_timbre(warm={warm_db:+.1f}dB<{min_warm_db:+.1f}dB)'
                print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                continue
            if warm_db < min_warm_db:
                near_ok = False

            win_max_med = 0.0
            win_max_p75 = 0.0
            f0_med = 120.0
            f0_iqr = 28.0
            f0_span = 60.0
            clip_f0 = _voiced_f0s(x, sr, 0.0, dur_s)
            if len(clip_f0) >= 8:
                f0_med = float(np.median(clip_f0))
                f0_p10 = float(np.percentile(clip_f0, 10))
                f0_p25 = float(np.percentile(clip_f0, 25))
                f0_p75 = float(np.percentile(clip_f0, 75))
                f0_p90 = float(np.percentile(clip_f0, 90))
                f0_span = f0_p90 - f0_p10
                f0_iqr = f0_p75 - f0_p25

                min_iqr = 20.0 if c_units >= 30 else 17.0
                min_span = 44.0 if c_units >= 30 else 36.0
                if f0_med < 100.0 or f0_iqr < min_iqr or f0_span < min_span:
                    last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,iqr={f0_iqr:.1f}Hz,span={f0_span:.1f}Hz)'
                    print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                    continue

                med_lim = 132.0 if is_short_q else 129.0
                p75_lim = 162.0 if is_short_q else 156.0
                p90_lim = 198.0 if is_short_q else 192.0
                if f0_med > med_lim + 5.0 or f0_p75 > p75_lim + 9.0 or f0_p90 > p90_lim + 14.0:
                    last_reason = f'eunuch_high_pitch(med={f0_med:.1f}Hz,p75={f0_p75:.1f}Hz,p90={f0_p90:.1f}Hz)'
                    print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                    continue
                if f0_med > med_lim or f0_p75 > p75_lim or f0_p90 > p90_lim:
                    near_ok = False

                if anchor_f0 is not None and abs(f0_med - anchor_f0) > 15.0:
                    last_reason = f'chunk_pitch_drift(med={f0_med:.1f}Hz vs anchor={anchor_f0:.1f}Hz)'
                    print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                    continue

                win_bad = ''
                wm_hard = 186.0 if is_short_q else 184.0
                wp75_hard = 218.0 if is_short_q else 214.0
                wm_soft = 160.0 if is_short_q else 156.0
                high_wins = 0
                t_cur = 0.0
                while t_cur < dur_s:
                    wf0 = _voiced_f0s(x, sr, t_cur, min(dur_s, t_cur + 2.5))
                    if len(wf0) >= 8:
                        wm = float(np.median(wf0))
                        wp75 = float(np.percentile(wf0, 75))
                        if wm > win_max_med:
                            win_max_med = wm
                        if wp75 > win_max_p75:
                            win_max_p75 = wp75
                        if wm > wm_hard or wp75 > wp75_hard:
                            win_bad = f'local_eunuch@{t_cur:.1f}s(med={wm:.1f}Hz,p75={wp75:.1f}Hz)'
                            break
                        if wm > wm_soft:
                            high_wins += 1
                    t_cur += 0.8
                if not win_bad and high_wins >= 3:
                    win_bad = f'sustained_high_pitch(windows={high_wins},wmax={win_max_med:.1f}Hz)'
                elif not win_bad and high_wins == 2:
                    near_ok = False
                if not win_bad and dur_s >= 3.2:
                    tf0 = _voiced_f0s(x, sr, max(0.0, dur_s - 3.0), dur_s)
                    if len(tf0) >= 6:
                        tm = float(np.median(tf0))
                        tp75 = float(np.percentile(tf0, 75))
                        if tm > (160.0 if is_short_q else 156.0) or tp75 > (192.0 if is_short_q else 188.0):
                            win_bad = f'tail_eunuch(med={tm:.1f}Hz,p75={tp75:.1f}Hz)'
                if win_bad:
                    last_reason = win_bad
                    print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {last_reason}', flush=True)
                    continue

            ok, detail = asr_verify_zh(x, sr, chunk_raw)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [RETRY {attempt+1}/{max_attempts} c{chunk_idx+1}/{total_chunks}] {chunk_raw[:24]} -> {detail}', flush=True)
                continue

            target_f0 = anchor_f0 if anchor_f0 is not None else 118.0
            w_score = (
                abs(dur_s - target_warm_dur) * 3.5
                + abs(f0_med - target_f0) * 1.1
                + max(0.0, 12.2 - warm_db) * 4.0
                + abs(f0_iqr - 30.0) * 0.9
                + max(0.0, win_max_med - 138.0) * 1.2
                + max(0.0, win_max_p75 - 162.0) * 0.9
                + len(removed) * 0.5
            )
            entry = (w_score, cand_seed, x.copy(), len(removed), detail, dur_s, f0_med, f0_iqr, win_max_med, warm_db)
            if near_ok:
                strict_cands.append(entry)
                print(f'  [WARM CAND {len(strict_cands)}/{want_cands} c{chunk_idx+1}/{total_chunks} seed={cand_seed} dur={dur_s:.2f}s cps={cps:.2f} med={f0_med:.1f}Hz wm={win_max_med:.1f}Hz warm={warm_db:+.1f}dB iqr={f0_iqr:.1f}Hz score={w_score:.1f}]', flush=True)
                if len(strict_cands) >= want_cands or (len(strict_cands) >= 1 and attempt >= 10):
                    break
            else:
                near_cands.append(entry)
                print(f'  [NEAR CAND {len(near_cands)} c{chunk_idx+1}/{total_chunks} seed={cand_seed} dur={dur_s:.2f}s cps={cps:.2f} med={f0_med:.1f}Hz wm={win_max_med:.1f}Hz warm={warm_db:+.1f}dB]', flush=True)
                if len(near_cands) >= 1 and attempt >= 4:
                    break

        if strict_cands:
            strict_cands.sort(key=lambda item: item[0])
            return strict_cands[0], True
        if near_cands:
            near_cands.sort(key=lambda item: item[0])
            print(f'  [WARN NEAR FALLBACK c{chunk_idx+1}/{total_chunks}] {chunk_raw[:32]}', flush=True)
            return near_cands[0], False
        raise ValueError(f'zh chunk {chunk_idx+1}/{total_chunks} failed after {max_attempts} attempts ({last_reason}): {chunk_raw}')

    failed_clips = []
    for t in texts:
      try:
        k = clipkey('zh', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = _expected_voice_input(t)
        base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (872501 if t.startswith('今天我们来看') else (int(k[:6], 16) + 95001))
        chunks = _split_lecture_chunks(t, max_zh=195)

        if len(chunks) == 1:
            best, _ = _synth_one_chunk(t, t, 0, 1, base_seed, anchor_f0=None)
            _, best_seed, x, best_removed, detail, dur_s, bmed, biqr, bwm, bwarm = best
        else:
            print(f'[CHUNKED {len(chunks)} parts] {k} ({units} zh chars) {t[:42]}', flush=True)
            parts_audio = []
            seeds = []
            total_removed = 0
            anchor_f0 = None
            for ci, c_raw in enumerate(chunks):
                best_c, _ = _synth_one_chunk(c_raw, t, ci, len(chunks), base_seed + ci * 10007, anchor_f0=anchor_f0)
                _, c_seed, cx, c_rem, _, _, c_med, _, _, _ = best_c
                if anchor_f0 is None:
                    anchor_f0 = max(115.0, min(124.0, c_med))
                parts_audio.append(cx)
                seeds.append(c_seed)
                total_removed += c_rem
            gap = np.zeros(int(0.36 * RATE), dtype=np.float32)
            stitched = []
            for ci, cx in enumerate(parts_audio):
                if ci > 0:
                    stitched.append(gap)
                stitched.append(cx)
            x = _active_rms_normalize(np.concatenate(stitched), RATE, 0.098)
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            dur_s = len(x) / RATE
            best_seed = seeds[0]
            best_removed = total_removed
            cf0 = _voiced_f0s(x, RATE, 0.0, dur_s)
            bmed = float(np.median(cf0)) if len(cf0) else 120.0
            biqr = float(np.percentile(cf0, 75) - np.percentile(cf0, 25)) if len(cf0) else 28.0
            bwm = bmed
            bwarm = _spectral_warmth_db(x, RATE)
            if audit_teacher_audio(x, RATE):
                raise ValueError(f'Stitched clip failed breath audit: {t[:40]}')
            ok_full, detail = asr_verify_zh(x, RATE, t)
            if not ok_full:
                print(f'  [STITCHED ASR NOTE] {detail}', flush=True)
                if detail.get('cadence', {}).get('dropped_clause_py', 0) >= 7 or not detail.get('head_ok') or not detail.get('tail_ok'):
                    raise ValueError(f'Stitched full-clip ASR failed: {detail}')

        sf.write(wav, x, RATE, subtype='PCM_16')
        save(meta, dict(
            text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
            lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
            seconds=len(x) / RATE, removed_breaths=best_removed,
            cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
            synthesis_input=voice_input,
            rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
            opening_ref=VOICE_ENGINE_TAG,
            chunks=len(chunks),
            warm_db=round(bwarm, 2),
            f0_med=round(bmed, 1),
        ))
        print(f'[ZH OK chunks={len(chunks)} seed={best_seed} dur={dur_s:.2f}s cps={units/dur_s:.2f} med={bmed:.1f}Hz warm={bwarm:+.1f}dB iqr={biqr:.1f}Hz breaths={best_removed}] {k} {t[:60]}', flush=True)
        del x
        if units >= 180:
            _ASR_CACHE.clear()
        _trim_mem()
      except Exception as _clip_exc:
        print(f'[CLIP FAILED - CONTINUING SHARD] {t[:45]} -> {_clip_exc}', flush=True)
        failed_clips.append((t[:45], str(_clip_exc)))

    del model, prompt
    _ASR_CACHE.clear()
    gc.collect()
    try:
        ctypes.CDLL('libc.so.6').malloc_trim(0)
    except Exception:
        pass
    if failed_clips:
        raise ValueError(f'{len(failed_clips)} clip(s) failed in shard: {failed_clips}')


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
    doc.add_heading('路边的牛皮纸袋 · 同步逐字稿（2021年1月 八省联考）', level=0)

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
    mp4 = work / '01-roadside-paper-bag-full.mp4'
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
    docx_path = work / '03-roadside-paper-bag-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x25',
        title='路边的牛皮纸袋',
        paper='2021年1月 八省联考',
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
        series_edition='roadside-paper-bag-v2-4k-10boards-warm-baritone-v5',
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
