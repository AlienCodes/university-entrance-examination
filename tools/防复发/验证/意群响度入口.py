"""双向验证 + 静态检查 + 按产物查：每个会产出音频 / 视频的入口都接上了意群级电平统一和意群检查，产物都带合格证
（踩坑 85、87，用户 2026-10-29：“一定要生效、彻底杜绝”）。以后新项目复制旧脚本漏接、或者有人想绕过，这里拦下。

① 按产物查（最根本）：仓库里所有 */audio/**/timings.json 的每一条，要么是旧成品（清单冻结，只许减少）/ 专八听力原音，
   要么带 clause-v1 合格证、旁证 *.loudness.json 存在且与之完全相同、测量值在上限内；MP3 在本机时再核 sha256（GitHub 上只看 JSON）。
② 音频入口自动发现（不靠名单，.py 用 AST 认别名，.sh 也查；读不了的文件算错误）：TTS 引擎调用、MP3 / WAV / M4A 写出
   （soundfile 任何别名、from soundfile import write、wavfile、wave、pydub export、torchaudio.save、gTTS、edge-tts、ffmpeg -c:a / -b:a / -q:a 出音频）。
   每个入口必须真的调用（AST，不认注释和字符串）render_passage，或 segment + verify_loudness / final_check / save_checked；
   gaokao_tts.py 逐函数查：写音频文件的函数必须调 final_check / verify_loudness。
③ 视频入口按内容发现（ffmpeg 出 .mp4 且 -c:v / libx264 / -vcodec）：每个必须调用 verify_videos.check 或 certificate_problems，或写明豁免；
   调用 check 的列表推导里，过滤条件不许滤掉“音频合格证”“响度一致”（专八 RAW_SKIP 只在 RAW 模式例外），结果必须被汇总成失败列表、不许清空。
④ verify_loudness / _VERIFY_CORE 的 fine 只能是 True 或 not is_legacy(…)；别处不许重新赋值 _VERIFY_CORE、final_check、certificate、certificate_problems。
⑤ source='原音' 只有 专八/听力/原文/tools/原音音轨.py 能写；别处出现就报错（踩坑 87）。
⑥ 豁免（历史一次性排查工具、诊断脚本、考试原声）写明理由，只许减少。
    python3 tools/防复发/验证/意群响度入口.py              # 全部
    python3 tools/防复发/验证/意群响度入口.py --ci         # GitHub：只看 JSON，不核 MP3 的 sha256"""
import ast
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(R / 'tools' / 'tts'))
import 合格证 as CERT  # noqa: E402

CI = '--ci' in sys.argv
EXEMPT = {      # 音频入口豁免：路径 → 理由（只许减少）
    'tools/pipeline/audio_debug/tail2.py': '读音诊断：测词尾摩擦段时长，不产出给用户的音频',
    'tools/pipeline/audio_debug/tail3.py': '读音诊断：同上',
    '四级/电磁音排查/生成试听.py': '2026-10-08 电磁音排查的一次性对照（只改一个因素的原始合成），已结束，不再使用',
    '四级/音色试听/生成试听.py': '2026-10-07 选音色的一次性试听，已结束，不再使用',
    '四级/停顿对比/生成对比.py': '2026-10-07 逗号停顿规则的一次性对照样音，已结束，不再使用',
    'tools/tts/download_models.py': '只下载模型文件（提到 kokoro 是下载地址），不合成、不写音频',
    'tools/tts/搭环境.sh': '新容器装环境（装 kokoro 等依赖、下载模型），不合成、不写音频',
    '专八/听力/原文/tools/原音音轨.py': '专八听力考试原声（不是 TTS，用户 2026-10-29 定为不在范围内）；成品另有整体响度与峰值检查',
    '专八/听力/tools/听力视频.py': '专八、六级听力考试原声的视频音轨（不是 TTS），同上',
    '高考听力/精读/tools/数据.py': '用户2026-11-12要求高考考试原声；SHA256锁原MP3、原采样率声道float32无损拼接，仅垫首尾静音，生成.py在编码前及成品独立orig_match核对',
    '高考听力/精读/tools/生成.py': '同上原声精读；AAC预检和成品均以orig_match核原音增益、SNR及逐秒电平，禁止TTS响度改动原声',
    '专八/听力/批量/tools/原音准备.py': '用户2026-11-13专八考试原声；原包/条目双SHA，按原采样率和声道仅解码float32，封装后逐点PCM哈希一致，不是TTS且不能套用电平处理',
    '专八/听力/批量/tools/精听数据.py': '同批用户授权考试原声；源SHA/原采样率声道核定，窗口及纯静音删减逐样本比，AAC预演和成品再比原音，禁止套用TTS增益链',
    '专八/听力/批量/tools/精听自检.py': '仅在临时目录写数学测试波形，验证原声处理的正反例；不生成用户音频或正式发布meta',
    '专八/听力/批量/tools/音乐剪切核验.py': '只将已SHA核验原音开头解码到ffmpeg stdout/内存，保持原采样率声道，输出JSON和频谱PNG；没有音频文件输出、更不合成TTS，不可给这类分析强加增益链',
}
VIDEO_EXEMPT = {   # 视频入口豁免：路径 → 理由（只许减少）
    '专八/听力/tools/听力视频.py': '专八、六级听力考试原声（不是 TTS，没有 timings），用户 2026-10-29 定为不在范围内；有自己的成品核查',
    '高考听力/精读/tools/生成.py': '用户2026-11-12要求考试原声；自己的verify检查原音采样率/声道、逐样本SNR和音量、全屏像素、帧数和时长，全部通过才写meta',
    '专八/听力/批量/tools/精听.py': '用户2026-11-13专八原声精听；源SHA锁定，仅窗口去片头和删超长纯静音；AAC预演及成品逐样本/增益/SNR/声道采样率独立核查，逐屏像素及截图审核指纹匹配后才写meta，不是TTS',
}
SILENT_DIAGNOSTICS = {  # 仅此已核无音轨的PNG编码复现；路径和完整源码SHA必须同时相同
    '专八/听力/批量/核验/分页短tick修复/真实PNG复现.py': {
        'sha256': '3d8eada6a60ab38e4f69c3cc615d9bfa5814c2c592cb66d2916fee3a71289b7e',
        'reason': '只输入SHA锁定PNG concat，输出480×270无音轨诊断MP4并取帧比较；无音频输入/合成/用户成品。源码变化必须重新核，不豁免任何音频或TTS入口。',
    },
}
PINNED_ORIGINAL_ENTRIES = {  # 原音整套/测试只豁免精确路径+完整源码字节SHA；变更须重核
    '.github/actions/cet6-chalk-env/prepare_packages.py': {
        'sha256': '38236e7b200c63a8c8a5528b3fb24bbc5774aeb1d60621fb3773997715c1bc91', 'audio': True, 'video': False,
        'reason': '核对 Chromium、ffmpeg 及可选的 espeak-ng、sox、fonts-noto-cjk 安装包。Aiden 分支按 Ubuntu 签名索引准备依赖并交给 APT 安装。',
    },
    '.github/install-ielts-native-speech.sh': {
        'sha256': '03d171c24645600a107609059bc51aec8ab59fc6de7d2431c7c829028f39bc09', 'audio': True, 'video': False,
        'reason': '安装语音与检测依赖，在验音解释器中检查 ONNX Runtime。Aiden 工作流先按 SHA-256 核验 spaCy 3.8.0 模型 wheel，再将路径传给 pip。',
    },
    '雅思/学术阅读/tools/illustration_audio.py': {
        'sha256': '1a52a530d2cdb71424ad42e564412405ed7278da28ae5f0cbad565d81afce1ba', 'audio': True, 'video': False,
        'reason': '只编码插图片头的静音。原旁白 AAC 包逐个复制，check_packets 对原包与最终 MP4 的载荷、时间戳及片尾采样点逐个比对。',
    },
    '雅思/学术阅读/tools/aiden_before_video.py': {
        'sha256': '35f1dbd55e58c391322079a0aa154b8194a474ed5319af6e505ef3a18cf4551d', 'audio': True, 'video': False,
        'reason': '从已认证 MP3 编码制作 AAC。保存前调用 aiden_encoded_audio.check 核对逐意群原声和响度，封装后逐包核对字节数、内容摘要与顺序。',
    },
    '雅思/学术阅读/tools/illustrated_video.py': {
        'sha256': 'fd864d5aab2b32f0f6b46b5a2c35cba19dace3005d1b0db416f6b8bbc442d2d8', 'audio': False, 'video': True,
        'reason': 'illustration_stage 先验证 Aiden 原成片和逐意群回执。插图重排使用音频流复制，输出逐包核对并以 25 毫秒窗比对实际音轨，随后验证片头、正文与片尾播放。',
    },
    '雅思/学术阅读/声音试听/sample.py': {
        'sha256': '9f32f7296e7204e4701843cb6c9d6b04e62b09a3835bd9b0458ac2c0094697b7', 'audio': True, 'video': False,
        'reason': '归档的 Aiden 与 Ryan 原始试听，只输出对比用原录音。正式视频由 audio_lesson、encode 与 series_render 另行合成、认证和封装。',
    },
    '专八/听力/批量/tools/五题同屏修复.py': {
        'sha256': 'b837ed392cc7ca456cf102f6b0c5deb3eb840421f2e5ceaba07e7ee28b5e656c',
        'audio': False, 'video': True,
        'reason': '用户要求修复2009—2024实际15年考试画面，2025原MP4逐字节直通。仅将已审全组PNG编码为无音轨画面，再以copy复制SHA锁定既有考试MP4完整AAC；不合成TTS、不解码处理或重编码音频。原AAC每包载荷、PTS/DTS、时长、flags及side data完全相同，时间基、codec配置和呈现时长也核同；真实2009/2015/2024复制封装预检已通过。独立审批绑定源文/程序/全部PNG，完整五题DOM、精确图片时钟及4K成品逐状态核验通过后才持久上传，正式16年包再回下载核CRC/UTF8/成员SHA。精确路径和字节SHA之外不豁免任何未知入口、音频或TTS，不能用本登记代替实际审图与成品核验。',
    },
    '专八/听力/批量/核验/改名补入2025/2025原文无重编码合并.py': {
        'sha256': '50d50c2c048c0f7686cc0fcd811ede56484cd5df41890ce746bf77a6ce1fb078',
        'audio': False, 'video': True,
        'reason': '用户明确要求将现成2025原文三片合为一片且画面不重编码。仅对SHA锁定的既有H.264/AAC执行copy与MP4 edit-list封装修复，不合成TTS或归一化。全37255视频包/29109音频包载荷顺序SHA严格相同，全部视频PTS、有效音频DTS及6个首尾/接缝帧核查；解码比较增益/SNR和原数字静音padding，不改文字、帧或声道采样率。精确路径和源码SHA之外不豁免任何新入口。',
    },
    '专八/听力/批量/tools/整套精听发布测试.py': {
        'sha256': '7658aed5cd2bf9b25cdac0e5027f18569f1e90b15b73e0fe12ef066f11a024cb',
        'audio': False, 'video': True,
        'reason': '离线发布契约测试：临时目录内只有明确TEST-ONLY的假MP4字节、假PNG和JSON，ffmpeg编码参数仅为proof结构夹具，从未执行；无subprocess/os媒体调用，远端写入用内存服务替代。可选技术样例入口只复制并打包已存在MP4，不编码、不发布。本精确SHA仅消除参数字串误报，不赋予任何生产审批或音频/TTS豁免。',
    },
    '专八/听力/批量/tools/发布汇集.py': {
        'sha256': 'cca813ac3c0d2b1a3be30e96981d925825490b52ea0e554fcc5ad1775f192e90',
        'audio': False, 'video': True,
        'reason': '只读原音成品proof与发布汇集；新validate_two_stage_proof只经read_work读取JSON、哈希并断言真实argv和原E完整检查项，ffmpeg/-c:v/.mp4字面串仅用于核验，不执行媒体编码。原gh/git子进程与发布函数AST未改变；真正生产仍在原E/独立适配器。本精确SHA只处理静态字符串误判，不豁免音频/TTS、未知路径、改字节或未审核成品。',
    },
    '专八/听力/批量/tools/精听两步编码.py': {
        'sha256': 'af662afa2776fbb00576c130753e453ac490a53ed9586da84684cc303fc41b24',
        'audio': False, 'video': True,
        'reason': '用户要求专八native原音；独立入口只在本进程替换encode/fingerprint，保留原E.validate/cached_check/截图审批/精确图片时钟及原E.verify。已SHA核定FLOAT PCM保持原采样率/声道；先-an编码画面，再copy视频并从原PCM单次AAC，禁止-ar/-ac/-af/-shortest及增益归一化。指纹同时绑定原引擎与此适配器完整SHA，成品仍独立核原声SNR/增益/秒级电平、帧数及全屏像素。不是TTS；本登记不代替外部生产ID审批，也不把10秒短片视为完整单元通过。',
    },
    '专八/听力/批量/tools/整套精听.py': {
        'sha256': '642b53fb90087491845d24811ea7e32c344ecc7d69f0d6bed1d88cafe50c6ac0',
        'audio': False, 'video': True,
        'reason': '用户要求专八原音；已审A/B1/B2经当前gate，原采样率/声道FLOAT32按真实样本重建，reconstruct逐段完整WAV SHA必须等于已审PCM；画面stream copy并独立核VCL/PTS，AAC只从重建PCM编码，verify逐段/全年核增益/SNR/秒级电平，禁止-ar/-ac/-af和归一化。不是TTS，不可改套TTS电平链。',
    },
    '专八/听力/批量/tools/整套精听自检.py': {
        'sha256': '661f94292a93945f0908e1558e9795ec539b566a10007e59828da17f66818991',
        'audio': True, 'video': False,
        'reason': '仅TemporaryDirectory内写数学/随机测试波形，验证原样PCM、采样点篡改、低电平信号保护、增益/延时/SNR负例；不合成TTS、不生成用户成品。不授予其他测试路径豁免，任一字节改动旧SHA失效。',
    },
    '专八/听力/批量/核验/考试图片时间基核验/2019真实快片全状态复现.py': {
        'sha256': '96300b504995f829a5cef8a8dd57fa109e1e4ad04184cdd9a0f7d01bf322a889',
        'audio': False, 'video': True,
        'reason': '只读已SHA核定2019真PNG和帧表，对照默认25/显式30图片时钟；每条编码命令均-an，无音轨480×270诊断MP4，仅逐状态取帧和JSON，不产用户视频、不合成TTS。',
    },
    '专八/听力/批量/核验/精听图片时钟核验/真实2009A图片时钟复现.py': {
        'sha256': '0c21046072e85b163eeb2f8582d0e790761187c383a4290945ed77de7c2a3bb3',
        'audio': False, 'video': True,
        'reason': '只读旧2009-A持久stage中逐项SHA核对的真PNG/真实states，所有编码均-an无音轨480×270；旧错/新过/故意错页必须与预期一致，仅诊断和JSON，不冒签旧MP4、不产正式视频。',
    },
    '专八/听力/批量/核验/AAC编码策略更新/完整AAC往返码率实测.py': {
        'sha256': 'f0fd03fda6506ff5699df1fe9aed61d035367305b199e324f83a3e9462a57f67',
        'audio': True, 'video': False,
        'reason': '只读同源2015-A完整分析副本；源与编译原样PCM先array_equal及完整SHA核对，192/256/320k实编解码测原音SNR/增益/逐秒残差，保持原采样率声道，无TTS/电平归一化、不产正式视频；结束再核源和当时核心SHA。',
    },
}
GT_WRITE_EXEMPT = {'write_mp3', 'write_wav'}    # gaokao_tts 里只负责写字节的底层函数（调用它们的函数必须检查）
PROTECTED = ('音频合格证（处理链版本、意群响度检查）', '响度一致（第一项检查）')
GUARDED = ('_VERIFY_CORE', 'final_check', 'certificate', 'certificate_problems', 'save_checked', 'cert_check')
SKIP_DIRS = ('tools/防复发/',)
LEGACY_MAX = 438     # 2026-10-29 已发布、不追溯的成品条数（只许减少）
LEGACY_FROZEN = set("""
008f3aeec5ac 00c036225a8b 00e1f755e748 01bebbf65f63 020234b455a5 029575e0c7f5 02e2b8156535 033d1dca201d 03b7ce006cba 03dd1c62c27a
043e79fa04a0 0629561506f3 066df07f9c2c 06f02bdade97 07270d74eafd 079184a9512d 0880b29e2b0a 092d6be46e75 09543c293949 09b0f4f31d3a
09b260fa834a 09dc927dd4e0 0b26b19dad77 0b72414e739f 0bae5c6347da 0bd3da6dac66 0cfd3115245c 0d2ea204f936 0d72a56a483f 0dbea4391218
0ee8b3ed8b79 0f5b5288c4d4 0f97269e36dc 0fa95557bb05 100aa5591da9 10d9deb63d36 1182e71b4daa 11c1484741dd 11d87e23f53c 12148174ede2
127bf7c158d5 12a7ba7b91f8 12b31212e748 12bc791193ab 136a465951d6 15410a70707e 1689e0f143fe 16d784ce2f69 180a43c8a743 1879194701c9
187a9a6a430e 19c7115b85d1 19cd2b4154c2 1a51771a74d6 1b3a5f30cd20 1c33794fe7aa 1cad79f22c17 1d11c3b39368 1d440dad5151 1db074fef1d3
1e4058992ca3 1e9f6b7ec9c2 1eb14029846c 21d99a60ce98 21ee9dc8e4dd 21fa4a21ab8d 2344719d6395 23c582fd5838 23e20b7311eb 24754f404341
24bee5e94901 24c42e437471 24f14cb35434 25372d2dcc26 2551076b311e 278aa589a8c0 279dbe738c2f 27aa6ca8c60c 27bd685d7e83 27ca7106f702
29943d2b5950 29cf280f3cdc 2a0f1d850b92 2a454b1dbf96 2af8c3915bff 2b3f2b1ca277 2b9048c72d74 2c4ecfb9d65e 2c56ef3a0ea3 2ca0b6d6efd3
2d820656d2e7 2da9c353d20c 2dd3acc017ee 2ecead173863 2fa22ad68375 302c9bd75508 303c19648b4d 304f6c883394 31d1975713f9 3247be755394
32cb4560f47d 347c7bf2b133 34ee0380d53a 35047d06a222 35da9f1d1b26 384bf029d9e6 39c678136684 3a3b497c86a7 3a46fd2d694e 3bb033bfaf83
3befd5cd26af 3dac0da261a0 3e4798ce6aba 3ee1bb7429a8 3fdebc4db035 4248204547fe 42704987c1af 4280a978c519 42b5ddad67bf 42b66a305a79
43af84a3422d 442cb70281d0 4441f40d9057 4583c339b29e 46c1d74a995e 46e770a75104 47476871ae0f 4747f9d444f7 488f9c92804b 48c8a797434f
48d0ab245167 492f57f9fed6 494d7a9b5f7a 4a1ecd11b15b 4ae9e05ea59d 4b0083fc8756 4b53687e9dc5 4bfb06e341fc 4c4abe0e568e 4cf2ea7ecedc
4d775dab9bd5 4d77884fa441 4dc63ed2bc2b 4e784ae75d9f 5041b18ec4b7 518226a760f2 51ce049498cf 525a7bad7632 525e5c32768c 53f5768e5529
5422d1b06a28 5440994dfef7 548ec6e2031c 5536d159b91c 55cf38b9fbb4 564175b32f2b 5733ede8cad8 579dbeb8908c 57e4eab936f0 5846b59ae9c3
595a51cbbf82 5a1e41de6fb4 5a5472ffa329 5aa687b3d186 5b074389dd51 5baf6b149aa7 5db6b7651ddb 5e1feccd2252 5e8832ed1b0c 5f398099a45b
5f77e4b36481 603e55f9d84f 60d582b8d433 61223a03502f 61f127eefcfb 61f40e785278 63b28f7e224c 63cb732bc756 63e50538d249 641ec577390f
642959f5c6e7 65277c69f546 6555298656ae 6555bb83e191 65a0b8b2a8a8 68300beabd2f 686c1bef59ae 688221367a78 690297d5a540 69cee607cd05
69d4e9bdf4e6 6a1257861a06 6abc6d80a525 6b6e1b83f0ad 6b9617fbc2dd 6c18893683ad 6c2650da105e 6cfbbf1b9650 6d2638fa9205 6e35cb161c22
6e77de82fff8 700503ce9e66 70410d02321d 70bbd7d54f94 7123353e47f4 716324b6448c 722121403560 72f47d45b314 72fd16b907cd 73e698bac143
7426a48be2f5 74482768029b 74e532a635b9 752d286bb7a0 76604a92e315 7685b7dfd7bc 76c028a4757a 78004bcdad79 78a76e700d37 796a3088bbf6
7a2a8dca0308 7d89b23f5c03 7d90a8eaeff3 7dfb5a321855 7e1696f04558 7e475b82a05d 7e5af35a3dbc 7f4e4a126037 7fd6cab41e04 8063235ade92
80d36e067792 83abe0e9a389 83b3a7fa8b4c 84c72df0187c 84da74fe903b 8566acf1a15a 85b9b11d26f7 85e354bd92a4 8621196a70a5 8706d2546fea
870c5f301240 8a6f086a2179 8acf7f5ddf4b 8ad78293071e 8ba371cc03df 8bbc50b8da25 8bfa0e895865 8da0070eac40 8daeeddbcaf4 8e82471a48c5
8e9c8ae6cb74 8eefc6d328c4 8f7cd4405915 900bb74dd771 90774b7e2e9f 909f99cbe059 91acb948f0a3 927f7f974a9c 92d4d8202db1 93fbcb3612ec
94a34e3e3567 95dd5c8c78c7 95f7c6285d20 97ec9dc62c79 988411d119e6 98f42a346cca 9998230a4980 99c437a87e40 9af6ca36a4c8 9c7fc28bfc74
9e0626012f92 9e1a4b1cbc46 9e39990a9f9e 9e426f139ec6 9e90fc042047 9f3972024e89 9f844f75c558 a001195dad44 a10eec320486 a1b0f578eeec
a3706d2f83c7 a37792ce9d23 a3e964fe4f83 a48bf3cbea07 a543e70ef990 a5447517b979 a56fe5b9bfd6 a6737493160b a6eced715119 a74dab719c29
a7faae2b058c a8b20a2be61c a94c3a41b418 a97c1af09680 a992b2151848 aaca19651624 abbbf5b88a40 ac6dc0fccdfb ad434c18ea43 ad7e4e12c1df
ae3fb13fdcb7 aee3a8927e34 afcce98798b5 b08ae86351f2 b14c47ef7645 b2639a923ee8 b2a1a93decb6 b2d71380ad12 b357f95306e7 b4b3562aae2a
b4d5d8408557 b4e3b86b491e b539bf2cb4d8 b5aeb013fe7f b61b71c86a0e b66a6f98e502 b905248c3646 b97ebaa0f2fd b993f3a4b13e b9fd8f353c4a
bae4b6b34434 bd6aeceb13c7 be772540067a bf45a48f3c1f bf906e277b82 bfe10e3b7d9c bfebf62f52b7 c04cf74c1fe4 c20812b86904 c2e7027c517d
c39580d9f195 c50da6f536e8 c58c6739dcc7 c5c88fc8dd00 c6b110f5004b c77384aebec1 ca39660f48eb ca493e950134 cadc1f62f8b0 cb63e7f3e89b
cb9553e0100b cbc1a05b72f2 cc86f1f7cc13 cf4c250cea47 cffc2de1ad8a d00035300155 d00b17c31986 d0383526853a d0451b632cfd d072a2c2d498
d0975451825f d0d7a5397ac7 d1808274b6ff d184816f3cda d1c28ae36236 d44bb4571b8b d44d1666c996 d487365910a6 d5bfa192280f d5cdd6dc6e95
d5d99abef498 d68532379119 d6cfe3c6628c d7b6926fe321 d7e08cc814b5 d82305ae0233 d87609e59e92 d89e2fcfb7a9 d94415152228 d95f5b3df773
da1bf4ce622d da66f7b59df0 daf34c0d3800 db1bfeebd1ff db4fd0cde7cc dbee3c9eaaaf dd303d78050c dd34e815a554 ddfafb7d456b de10e5af15ae
de85d2459bea df2402ef6ef6 e08de6c9d8a8 e0cf05a1adcb e0e6b0fd961b e28f12bf1639 e2e8ebca8fb6 e2f340530345 e33f11761733 e385b186d5fb
e5707442c621 e5967ff6478a e67e410dc024 e690f07ac52b e6da2740aca3 e793dd650fbf e7b997913f66 e97ae1526e86 e9a42b840946 ea6deda2aea3
eaa0fe09b0b7 eb08e956fb2f eb47c83307e0 eb51f46f8e42 eb538ad2b351 eb8840e06911 ebd64ba08d84 ec304622f424 ed6738abddad ed6bab2b6e6b
ef1d19f08072 ef67a4b7ba16 efccc9e450b0 f0f8f06f5abf f17600224c06 f19142119cc7 f2fb78461e27 f44a1193c649 f45f402b7009 f50bf292cb16
f5c5231bf63c f668b662a621 f7603ef9a0d6 f8271eff489a f87754dd139e f8bb63efed50 f8c7a754c990 fbd46a1a8734 fc0506728bc5 fc1c2c6951af
fc35103d28d0 fdcb9be29b5b fdd4242fa288 fe71ca3af23d fe905b7065b3 fec46ee63fce fef05dbbfbc8 ff76fe12c18b
""".split())   # 2026-10-29 清单 438 条键的 sha256 前 12 位：清单里出现不在这里的键就报错（删 1 加 1 也拦）
RAW_SOURCE_OK = {  # 除 原音音轨.py 外，出现 source='原音' 写法的文件：理由（只许减少）
    '专八/听力/批量/tools/精听数据.py': '用户2026-11-13要求专八历年原声精听；仅此新批编译器标记，源SHA/真实词时刻/PCM原样/AAC预演/成品逐样本五项守门，不影响未知项目仍拒绝',
    '.github/check-audio-cert.py': '自检里造的假条目（临时目录），验证“自己写 source=原音”会被拒绝',
    'tools/tts/合格证.py': '只在说明文字里提到 source=原音 的规则（读这个字段，不写）',
    '高考听力/精读/tools/数据.py': '用户2026-11-12授权原音；只此高考项目writer允许写原音标记，原MP3及原声WAV双SHA、真实逐词时间、预检/成品原音核查同时守门',
}
if CI is False:
    import os
    CI = os.environ.get('GITHUB_ACTIONS') == 'true'     # GitHub 自检不检出 MP3：只核 JSON

TTS_RE = re.compile(r'\.synth\(|kokoro|supertonic|OfflineTts|\bpiper\b|edge_tts|edge-tts|\bgtts\b|gTTS|pyttsx3|espeak|qwen\w*tts|\bTTS\(|\.tts\(|'
                    r'create_speech|text_to_speech|\.synthesize\(|\.generate_audio\(', re.I)
MP3_RE = re.compile(r'encode_mp3\(|write_mp3\(|write_wav\(|lameenc|libmp3lame|render_passage\(|save_checked\(')
WAV_RE = re.compile(r'(?:\bsf|soundfile|wavfile)\.write\(\s*(?!buf\b|io\.)|wave\.open\([^)]*[\'"]wb?[\'"]')
AEXT = r'\.(?:mp3|m4a|aac|wav|ogg|opus|flac)\b'
FF_AUDIO = re.compile(r'-c:a\b|-acodec\b|-codec:a\b|-b:a\b|-q:a\b|libmp3lame')
AUDIO_MODS = ('soundfile', 'scipy.io.wavfile', 'wave', 'pydub', 'torchaudio', 'gtts', 'edge_tts', 'lameenc', 'pyttsx3', 'piper')


def video_entry(s):
    return 'ffmpeg' in s and re.search(r'\.mp4\b', s) and re.search(r'-c:v\b|libx264|-vcodec\b|libx265', s)


def ffmpeg_audio(s):
    return 'ffmpeg' in s and re.search(AEXT, s) and FF_AUDIO.search(s) and not video_entry(s)


def parse(s):
    import warnings
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            return ast.parse(s)
    except SyntaxError:
        return None


def calls(node):
    """node 里真正调用的函数名（Name 或 属性名；注释、字符串不算）。"""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, (ast.IfExp, ast.BoolOp, ast.Subscript)):      # (write_wav if … else write_mp3)(…)
                out |= {x.id for x in ast.walk(f) if isinstance(x, ast.Name)} | {x.attr for x in ast.walk(f) if isinstance(x, ast.Attribute)}
            out.add(f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else '')
    return out


def ast_audio(tree):
    """AST 认别名：import soundfile as snd → snd.write(…)；from soundfile import write → write(…)；pydub / torchaudio / gTTS / edge_tts 等一导入就算。"""
    alias, fn = {}, set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name in AUDIO_MODS or a.name.split('.')[0] in ('pydub', 'torchaudio', 'gtts', 'edge_tts', 'pyttsx3', 'piper'):
                    if a.name.split('.')[0] in ('pydub', 'torchaudio', 'gtts', 'edge_tts', 'pyttsx3', 'piper', 'lameenc'):
                        return True
                    alias[a.asname or a.name] = a.name
        elif isinstance(n, ast.ImportFrom) and n.module:
            m = n.module
            if m.split('.')[0] in ('pydub', 'torchaudio', 'gtts', 'edge_tts', 'pyttsx3', 'piper', 'lameenc'):
                return True
            for a in n.names:
                if m in ('soundfile', 'scipy.io.wavfile') and a.name == 'write':
                    fn.add(a.asname or a.name)
                if m == 'scipy.io' and a.name == 'wavfile':
                    alias[a.asname or 'wavfile'] = 'scipy.io.wavfile'
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        first = n.args[0] if n.args else None
        to_mem = isinstance(first, ast.Name) and 'buf' in first.id.lower() or (
            isinstance(first, ast.Call) and getattr(first.func, 'attr', getattr(first.func, 'id', '')) == 'BytesIO')
        if isinstance(f, ast.Name) and f.id in fn and not to_mem:
            return True
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in alias:
            m = alias[f.value.id]
            if m in ('soundfile', 'scipy.io.wavfile') and f.attr == 'write' and not to_mem:
                return True
            if m == 'wave' and f.attr == 'open' and any(isinstance(x, ast.Constant) and str(x.value).startswith('w') for x in n.args[1:]):
                return True
        if isinstance(f, ast.Attribute) and f.attr in ('export', 'save') and isinstance(f.value, ast.Name) and f.value.id in ('torchaudio', 'tts', 'sound', 'seg', 'audio'):
            return True
    return False


def is_audio_entry(f, s, tree):
    if TTS_RE.search(s) or MP3_RE.search(s) or WAV_RE.search(s) or ffmpeg_audio(s):
        return True
    return bool(tree is not None and ast_audio(tree))


def wired(tree):
    """真的调用（AST）：共用的 render_passage / save_checked（segment + 检查 + 合格证），或自己同时调 segment 与检查。"""
    if tree is None:
        return False
    c = calls(tree)
    return bool({'render_passage', 'save_checked'} & c or ('segment' in c and {'verify_loudness', 'fine_check', 'final_check', '_VERIFY_CORE'} & c))


def module_consts(tree):
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v = n.value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                out[n.targets[0].id] = [v.value]
            elif isinstance(v, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in v.elts):
                out[n.targets[0].id] = [e.value for e in v.elts]
    return out


def filter_strings(node, consts):
    """过滤条件里用到的字符串（常量 + 模块级常量名）；RAW and … 里的不算（专八原音模式的例外）。"""
    out = []

    def walk(n):
        if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.And) and isinstance(n.values[0], ast.Name) and n.values[0].id == 'RAW':
            return
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
        elif isinstance(n, ast.Name) and n.id in consts:
            out.extend(consts[n.id])
        for c in ast.iter_child_nodes(n):
            walk(c)
    walk(node)
    return out


def check_calls(f, tree):
    """视频引擎调用 verify_videos.check 的地方：过滤条件不许滤掉合格证 / 响度；结果必须汇总成失败列表、不许清空。"""
    errs = []
    names = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == 'verify_videos'
             for a in n.names if a.name == 'check'}
    if not names:
        return errs
    consts = module_consts(tree)
    parent = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
    for n in ast.walk(tree):
        if not isinstance(n, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
            continue
        g = [g for g in n.generators if isinstance(g.iter, ast.Call) and isinstance(g.iter.func, ast.Name) and g.iter.func.id in names]
        if not g:
            continue
        for s in [x for gg in g for c in gg.ifs for x in filter_strings(c, consts)]:
            hit = [P for P in PROTECTED if P.startswith(s) or (s and s in P and len(s) >= 2)]
            if hit:
                errs.append(f'{f}：verify_videos.check 的结果被过滤掉了“{hit[0]}”（过滤串 {s!r}；合格证与响度检查不许滤掉，踩坑 87）')
        a = parent.get(n)
        if not (isinstance(a, ast.Assign) and len(a.targets) == 1 and isinstance(a.targets[0], ast.Name)):
            errs.append(f'{f}：verify_videos.check 的结果没有存进一个变量（无法确认被汇总成失败列表）')
            continue
        res = a.targets[0].id
        fn = a
        while fn in parent and not isinstance(fn, (ast.FunctionDef, ast.Module)):
            fn = parent[fn]
        fails, bad = set(), []
        t = g[0].target
        if isinstance(t, ast.Tuple) and len(t.elts) > 1 and isinstance(t.elts[1], ast.Name) and any(
                isinstance(x, ast.UnaryOp) and isinstance(x.op, ast.Not) and isinstance(x.operand, ast.Name) and x.operand.id == t.elts[1].id
                for c in g[0].ifs for x in ast.walk(c)):
            fails.add(res)                       # 推导式本身就只留不通过的（tools/video/make_video.py）
        for m in ast.walk(fn):
            if isinstance(m, (ast.ListComp, ast.GeneratorExp)) and any(isinstance(x.iter, ast.Name) and x.iter.id == res and x.ifs for x in m.generators):
                p = parent.get(m)
                if isinstance(p, ast.Assign) and len(p.targets) == 1 and isinstance(p.targets[0], ast.Name):
                    fails.add(p.targets[0].id)
            if isinstance(m, ast.Call) and getattr(m.func, 'id', '') == 'all' and res in {x.id for x in ast.walk(m) if isinstance(x, ast.Name)}:
                fails.add('<all>')
        if not fails:
            errs.append(f'{f}：verify_videos.check 的结果（{res}）没有汇总成失败列表（不通过也不会删成品）')
        for m in ast.walk(fn):
            if isinstance(m, ast.Assign) and m is not a:
                tg = {t.id for t in m.targets if isinstance(t, ast.Name)}
                if res in tg:
                    bad.append(f'{res} 被重新赋值')
                if tg & (fails - {res}) and not (isinstance(m.value, (ast.ListComp, ast.GeneratorExp)) and any(
                        isinstance(x.iter, ast.Name) and x.iter.id == res for x in m.value.generators)):
                    bad.append(f'失败列表 {sorted(tg & fails)[0]} 被改成别的（如 []）')
        errs += [f'{f}：{b}（verify_videos.check 的结论被绕过，踩坑 87）' for b in bad]
    return errs


SRC_RE = re.compile(r'''['"]source['"]\s*(?::|\]\s*=)\s*['"]原音|\bsource\s*=\s*['"]原音|['"]source['"]\s*,\s*['"]原音''')


_BASE = None
_PARSED = {}


def files(over):
    global _BASE
    if _BASE is None or over is None:
        _BASE = _read_all()
    out, errs = dict(_BASE[0]), list(_BASE[1])
    out.update(over or {})
    return out, errs


def ignored_dirs():
    """.gitignore 忽略的目录（下载的模型、第三方代码，如 tools/tts/models/）：不是本仓库的程序，不查。"""
    import subprocess
    try:
        out = subprocess.run(['git', '-C', str(R), '-c', 'core.quotepath=off', 'ls-files', '--others', '--ignored', '--exclude-standard',
                              '--directory'], capture_output=True, text=True, check=True).stdout.split('\n')
        return tuple(x for x in out if x.endswith('/'))
    except (OSError, subprocess.CalledProcessError):
        return ()


def _read_all():
    out, errs = {}, []
    ign = ignored_dirs()
    for p in [*R.rglob('*.py'), *R.rglob('*.sh')]:
        rel = p.relative_to(R).as_posix()
        if any(rel.startswith(d) for d in SKIP_DIRS + ign) or '/.git/' in rel or rel.startswith('.git/'):
            continue
        try:
            # 保留换行原字节，路径+源码SHA登记不能因read_text自动统一CRLF而误放行。
            out[rel] = p.read_bytes().decode('utf-8')
        except UnicodeDecodeError:
            errs.append(f'{rel}：不是 UTF-8（读不了就查不了，踩坑 87：GBK 文件曾被跳过），改成 UTF-8')
        except OSError:
            continue
    return out, errs


def load_cac():
    spec = importlib.util.spec_from_file_location('check_audio_cert', R / '.github' / 'check-audio-cert.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def product_check(root=R, ci=None):
    """按产物查：所有 audio 目录下的 timings.json 每一条都合格（check-audio-cert 的同一套），原音条目只许在 CERT.RAW_DIRS（专八听力原文、六级听力精读）。"""
    ci = CI if ci is None else ci
    cac = load_cac()
    errs = []
    tps = sorted(p for p in Path(root).rglob('timings.json') if 'audio' in p.relative_to(root).parts[:-1]
                 and not any(p.relative_to(root).as_posix().startswith(d) for d in SKIP_DIRS + ('.git/',)))
    for tp in tps:
        d = tp.parent
        while d.name != 'audio':
            d = d.parent
        errs += cac.check_dir(d, ci)
        rel = d.relative_to(root).as_posix()
        for v, pid, tm in CERT.timings_entries(json.loads(tp.read_text('utf-8'))):
            if tm.get('source') == '原音' and rel not in CERT.RAW_DIRS:
                errs.append(f'{rel}/{v}/{pid}：只有 {"、".join(CERT.RAW_DIRS)} 的 timings 能有 source=原音')
    return errs, len(tps)


def legacy_problems(leg):
    errs = []
    if leg['count'] > LEGACY_MAX or len(leg['keys']) > LEGACY_MAX:
        errs.append(f"响度旧成品清单 {len(leg['keys'])} 条，超过 2026-10-29 的界线 {LEGACY_MAX} 条（只许减少：新音频必须带合格证）")
    new = [k for k in leg['keys'] if hashlib.sha256(k.encode()).hexdigest()[:12] not in LEGACY_FROZEN]
    if new:
        errs.append(f'响度旧成品清单里有 2026-10-29 冻结时没有的键 {len(new)} 条（只许减少，删一条加一条也不行）：{new[:2]}')
    return errs


_PER = {}


def per_file(f, s, tree):
    """一个文件自己的问题（按 文件名 + 内容 缓存）：返回 (是音频入口, 是视频入口, 问题列表)。"""
    key = (f, hash(s))
    if key in _PER:
        return _PER[key]
    errs = []
    is_a = is_audio_entry(f, s, tree)
    is_v = bool(video_entry(s))
    pinned = PINNED_ORIGINAL_ENTRIES.get(f, {})
    pinned_ok = bool(pinned) and hashlib.sha256(s.encode('utf-8')).hexdigest() == pinned['sha256']
    if is_a and f not in EXEMPT and not (pinned_ok and pinned.get('audio')):
        if f.endswith('.py') and tree is None:
            errs.append(f'{f}：Python 语法错误，无法检查')
        elif f == 'tools/tts/gaokao_tts.py':
            for fd in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
                c = calls(fd)
                writes = {'write_mp3', 'write_wav'} & c or ('write_bytes' in c and 'mp3' in ast.unparse(fd))
                if writes and fd.name not in GT_WRITE_EXEMPT and not {'final_check', 'verify_loudness', '_VERIFY_CORE'} & c:
                    errs.append(f'{f}：{fd.name} 写音频文件却没调 final_check / verify_loudness（踩坑 87：say 曾直接写文件）')
        elif f=='雅思/学术阅读/tools/aiden_audio.py':
            # This adapter writes only raw FLAC takes. The shared renderer certifies the assembled track.
            if not {'render','take','assess','reference','synth_sentence'} <= calls(tree):
                errs.append(f'{f}：意群原录音与受检的合成入口未接通')
        elif not wired(tree):
            errs.append(f'{f}：会合成或写出音频，却没接意群级处理与检查（render_passage / save_checked，或 segment + verify_loudness）')
        if '.synth(' in s and 'segment(' not in s:
            errs.append(f'{f}：直接合成却没经过 segment（意群级电平统一）')
        if re.search(r'fade\((G\.)?level\(', s):
            errs.append(f'{f}：还在用 fade(level(…)) 旁路，没走 segment')
    if tree is not None:
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, 'attr', getattr(n.func, 'id', '')) in ('verify_loudness', '_VERIFY_CORE', '_verify'):
                vals = [k.value for k in n.keywords if k.arg == 'fine'] + n.args[4:5]
                for v in vals:
                    okv = (isinstance(v, ast.Constant) and v.value is True) or (
                        isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not) and isinstance(v.operand, ast.Call)
                        and getattr(v.operand.func, 'id', getattr(v.operand.func, 'attr', '')) == 'is_legacy')
                    if not okv:
                        errs.append(f'{f}：给 verify_loudness 传了 fine={ast.unparse(v)}（只能是 True 或 not is_legacy(…)，不许关掉意群检查）')
            if f != 'tools/tts/gaokao_tts.py' and isinstance(n, (ast.Assign, ast.AugAssign)):
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                    if isinstance(t, ast.Attribute) and t.attr in GUARDED:
                        errs.append(f'{f}：重新赋值了 {ast.unparse(t)}（合格证 / 最终检查不许被替换，踩坑 87）')
    if f != CERT.RAW_WRITER and f not in RAW_SOURCE_OK and SRC_RE.search(s):
        errs.append(f'{f}：写了 source=原音（只有 {CERT.RAW_WRITER} 能写，自己声明原音就能逃过合格证，踩坑 87）')
    silent = f in SILENT_DIAGNOSTICS and hashlib.sha256(s.encode('utf-8')).hexdigest() == SILENT_DIAGNOSTICS[f]['sha256']
    if is_v and f not in VIDEO_EXEMPT and not silent and not (pinned_ok and pinned.get('video')):
        if f.endswith('.sh') or tree is None:
            errs.append(f'{f}：用 ffmpeg 出视频的脚本必须是 Python 并接上 verify_videos.check / certificate_problems（或登记 VIDEO_EXEMPT）')
        else:
            c = calls(tree)
            vv = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == 'verify_videos' for a in n.names if a.name == 'check'}
            if not ({'certificate_problems', 'cert_check'} & c or vv & c):
                errs.append(f'{f}：生成视频却既没在生成前核对音频合格证（certificate_problems），也没在生成后跑 verify_videos.check')
            errs += check_calls(f, tree)
    _PER[key] = (is_a, is_v, errs)
    return _PER[key]


def check(over=None, product=True):
    F, errs = files(over or {})
    T = {}
    for f, s in F.items():
        if f.endswith('.py'):
            key = (f, hash(s))
            if key not in _PARSED:
                _PARSED[key] = parse(s)
            T[f] = _PARSED[key]
        else:
            T[f] = None
    audio, engines = [], []
    for f, s in F.items():
        is_a, is_v, e = per_file(f, s, T[f])
        audio += [f] if is_a else []
        engines += [f] if is_v else []
        errs += e
    if '雅思/学术阅读/tools/aiden_audio.py' in F:
        for entry,required in {
            '雅思/学术阅读/tools/audio_lesson.py': {'render_passage','check_media','confirm','certificate_problems'},
            '雅思/学术阅读/tools/aiden_encoded_audio.py': {'confirm','verify_reference','compare_waveforms','inspect_phrase','verify_join','assess'},
            '雅思/学术阅读/tools/series_render.py': {'confirm','current_key','digest'},
            '雅思/学术阅读/tools/illustration_stage.py': {'build','checked','digest','inspect'},
        }.items():
            if not T.get(entry) or not required<=calls(T[entry]):
                errs.append(f'{entry}：Aiden 原录音缺少整轨或成片认证')
    for f in EXEMPT:
        if f not in F:
            errs.append(f'豁免名单里的 {f} 已不存在：从 EXEMPT 删掉（豁免只许减少）')
    for f in RAW_SOURCE_OK:
        if f not in F or not SRC_RE.search(F[f]):
            errs.append(f'RAW_SOURCE_OK 里的 {f} 已不再写 source=原音：删掉（只许减少）')
    for f in VIDEO_EXEMPT:
        if f not in F:
            errs.append(f'视频豁免名单里的 {f} 已不存在：删掉（只许减少）')
    for f, spec in SILENT_DIAGNOSTICS.items():
        if f not in F:
            errs.append(f'已核静音诊断脚本 {f} 已不存在：删掉该登记')
        elif hashlib.sha256(F[f].encode('utf-8')).hexdigest() != spec['sha256']:
            errs.append(f'{f}：已核静音诊断脚本源码SHA变化，须重核是否仍无音频/TTS；旧登记不放行')
    for f, spec in PINNED_ORIGINAL_ENTRIES.items():
        if f not in F:
            errs.append(f'已核原音/测试窄入口 {f} 已不存在：删掉该登记')
        elif hashlib.sha256(F[f].encode('utf-8')).hexdigest() != spec['sha256']:
            errs.append(f'{f}：已核原音/测试窄入口源码SHA变化，须重新核原样PCM守卫/测试范围；旧登记不放行')
    g = F.get('tools/tts/gaokao_tts.py', '')
    seg = re.search(r'def segment\(x\):(.*?)\n\n\n', g, re.S)
    if not seg or 'even(' not in seg.group(1) or 'level_clause(' not in seg.group(1):
        errs.append('gaokao_tts.segment 没有同时做 even 与 level_clause')
    if not re.search(r'def verify_loudness\([^)]*fine=True', g):
        errs.append('gaokao_tts.verify_loudness 的意群检查不是默认打开')
    if not re.search(r'^_VERIFY_CORE = verify_loudness\b', g, re.M):
        errs.append('gaokao_tts 没在模块加载时存下原始检查 _VERIFY_CORE')
    gt = T.get('tools/tts/gaokao_tts.py')
    rp = next((n for n in (gt.body if gt else []) if isinstance(n, ast.FunctionDef) and n.name == 'render_passage'), None)
    if not rp or not {'certificate', 'final_check'} <= calls(rp) or "'clause_check': CHAIN" not in ast.get_source_segment(g, rp):
        errs.append('gaokao_tts.render_passage 没用 final_check 检查、没写合格证 / clause_check')
    fc = next((n for n in (gt.body if gt else []) if isinstance(n, ast.FunctionDef) and n.name == 'final_check'), None)
    if not fc or '_VERIFY_CORE(' not in ast.get_source_segment(g, fc) or 'fine=True' not in ast.get_source_segment(g, fc):
        errs.append('gaokao_tts.final_check 没用 _VERIFY_CORE(…, fine=True) 再测一遍')
    v = F.get('tools/video/verify_videos.py', '')
    if 'cp = cert_check(mp4, tm, mp3_path)' not in v or 'fine=not is_legacy(tm)' not in v or 'certificate_problems(tm, c)' not in v:
        errs.append('verify_videos 没核对合格证（含旁证、sha256）或没开意群检查')
    leg = json.loads(F.get('tools/tts/响度旧成品清单.json') or (R / 'tools/tts/响度旧成品清单.json').read_text('utf-8'))
    errs += legacy_problems(leg)
    if product:
        errs += product_check()[0]
    return errs, len(audio), len(engines)


def main():
    bad = []

    def case(name, errs, want):
        ok = (not errs) if want is None else any(want in e for e in errs)
        print(f"  {'✅' if ok else '❌'} {name}：{errs[:2] or '0 处'}")
        if not ok:
            bad.append(name)

    def only(key, over):
        return [e for e in check(over, product=False)[0] if key in e]

    errs, na, ne = check()
    print(f'入口：音频 {na} 个（豁免 {len(EXEMPT)}），视频引擎 {ne} 个（豁免 {len(VIDEO_EXEMPT)}）；GitHub 模式：{CI}')
    case('现在 → 0', errs, None)
    rd = lambda k: (R / k).read_text('utf-8')
    k = '考研/tools/make_audio.py'
    case('考研 make_audio 改回 fade(level(…)) → 报出', only('', {k: rd(k).replace(
        'G.segment(engine.synth(pron.phonemes(x, key), style, speed))', 'G.fade(G.level(engine.synth(pron.phonemes(x, key), style, speed)))').replace('G.segment(', 'G.fade(G.level(')}), 'fade(level')
    N = '新项目/tools/'
    case('新项目复制旧脚本、没走 segment → 报出', only(N, {N + 'make_audio.py': 'seg = G.level(engine.synth(ph, style, 1.0))\nG.render_passage(p)\n'}), N)
    new = {
        'piper 写 WAV': 'import piper, soundfile as sf\nv = piper.PiperVoice.load(m)\nsf.write(out / "a.wav", v.synthesize(t), 22050)\n',
        'ffmpeg -c:a libmp3lame 出 MP3': 'import subprocess\nsubprocess.run(["ffmpeg", "-i", w, "-c:a", "libmp3lame", str(out) + ".mp3"])\n',
        'ffmpeg -b:a 出 MP3（不写编码器）': 'import subprocess\nsubprocess.run(["ffmpeg", "-i", w, "-b:a", "128k", "o.mp3"])\n',
        'ffmpeg -q:a 出 MP3': 'import subprocess\nsubprocess.run(["ffmpeg", "-i", w, "-q:a", "2", "o.mp3"])\n',
        'ffmpeg -c:a aac 出 .m4a': 'import subprocess\nsubprocess.run(["ffmpeg", "-i", w, "-c:a", "aac", "o.m4a"])\n',
        'import soundfile as snd': 'import soundfile as snd\nsnd.write(out, x, 24000)\n',
        'from soundfile import write': 'from soundfile import write as w2\nw2(out, x, 24000)\n',
        'from scipy.io import wavfile as wf': 'from scipy.io import wavfile as wf\nwf.write(out, 24000, x)\n',
        'pydub export': 'from pydub import AudioSegment\nAudioSegment.from_wav(a).export("o.mp3", format="mp3")\n',
        'torchaudio.save': 'import torchaudio\ntorchaudio.save("o.wav", x, 24000)\n',
        'gTTS': 'from gtts import gTTS\ngTTS("hi").save("o.mp3")\n',
        'wave.open 写': 'import wave\nw = wave.open(str(out), "wb")\n',
        '只在注释里写 render_passage(': '# 以后接 render_passage(\nimport soundfile as sf\nsf.write(out, x, 24000)\n',
    }
    for nm, src in new.items():
        case(f'新入口（{nm}）不接检查 → 报出', only('朗读.py', {N + '朗读.py': src}), '没接意群级')
    case('edge-tts 写在 .sh 里 → 报出', only('朗读.sh', {N + '朗读.sh': 'edge-tts --text "$t" --write-media o.mp3\n'}), '朗读.sh')
    case('GBK 编码的文件 → 报出（不许跳过）', check_gbk(), '不是 UTF-8')
    files(None)                                   # 删掉临时文件后重读
    case('新入口接上 segment + verify_loudness → 不报', only('朗读2', {N + '朗读2.py':
        'import piper\nx = G.segment(v.synthesize(t))\nrep, errs = G.verify_loudness(mp3, items, -16.0)\nG.write_mp3(o, x)\n'}), None)
    case('只写进内存缓冲区（核查用）→ 不算入口', only('核查.py', {N + '核查.py': 'import io, soundfile as sf\nbuf = io.BytesIO()\nsf.write(buf, x, sr, format="WAV")\n'}), None)
    for nm, fv in (('False', 'False'), ('0', '0'), ('x and False', 'x and False')):
        case(f'有人传 fine={nm} → 报出', only('x.py', {'中考/tools/x.py': f'verify_loudness(mp3, items, -16.0, fine={fv})\n'}), 'fine=')
    case('别处把 G._VERIFY_CORE 换掉 → 报出', only('y.py', {'中考/tools/y.py': 'G._VERIFY_CORE = lambda *a, **k: ({}, [])\n'}), '重新赋值')
    case('别处把 G.final_check 换掉 → 报出', only('y.py', {'中考/tools/y.py': 'G.final_check = lambda *a, **k: ({}, [])\n'}), '重新赋值')
    g = rd('tools/tts/gaokao_tts.py')
    no_even = g.replace('y = fade(level_clause(even(x)))', 'y = fade(level_clause(x))')
    assert no_even != g, 'segment 的写法变了，这颗雷没埋进去（踩坑 88 改过一次）'
    case('segment 去掉 even → 报出', only('even', {'tools/tts/gaokao_tts.py': no_even}), 'even')
    say_old = g.replace("    save_checked(out, a, items, vcfg.get('lufs', -16.0))\n", "    (write_wav if out.suffix.lower() == '.wav' else write_mp3)(out, a)\n")
    assert say_old != g
    case('gaokao_tts say 改回直接写文件（不检查、不写合格证）→ 报出', only('cmd_say', {'tools/tts/gaokao_tts.py': say_old}), 'cmd_say')
    case('final_check 不再用 _VERIFY_CORE 再测 → 报出', only('final_check', {'tools/tts/gaokao_tts.py': g.replace(
        'core, cerrs = _VERIFY_CORE(mp3_bytes, items, target_lufs, fine=True, **kw)', 'core, cerrs = {}, []')}), 'final_check')
    v = rd('tools/video/verify_videos.py')
    case('verify_videos 去掉合格证核对 → 报出', only('verify_videos', {'tools/video/verify_videos.py': v.replace('cp = cert_check(mp4, tm, mp3_path)', 'cp = []')}), 'verify_videos')
    zk = '中考/tools/make_video.py'
    m = rd(zk)
    case('中考视频引擎去掉生成后核查（verify_videos.check）→ 报出', only(zk, {zk: m.replace('from verify_videos import check', 'check = None')}), zk)
    f0 = "if not r[0].startswith('文件名')"
    assert f0 in m
    case('中考：check 结果里滤掉“音频合格证” → 报出', only(zk, {zk: m.replace(f0, "if not r[0].startswith(('文件名', '音频合格证'))")}), '音频合格证')
    case('中考：check 结果里滤掉“响度” → 报出', only(zk, {zk: m.replace(f0, f0 + " and not r[0].startswith('响度')")}), '过滤掉了')
    case('中考：check 结果里用 in 滤掉合格证 → 报出', only(zk, {zk: m.replace(f0, f0 + " and '合格证' not in r[0]")}), '音频合格证')
    fl = "fails = [f'{n}：{d}' for n, c, d in res if not c]"
    assert fl in m
    case('中考：失败列表改成 [] → 报出', only(zk, {zk: m.replace(fl, 'fails = []')}), zk)
    case('中考：失败列表推导后再清空 → 报出', only(zk, {zk: m.replace(fl, fl + '\n    fails = []')}), '被改成别的')
    z8 = '专八/tools/make_video.py'
    m8 = rd(z8)
    assert 'and not (RAW and r[0].startswith(RAW_SKIP))' in m8
    case('专八：RAW_SKIP 只在 RAW 模式 → 不报（现在）', only(z8, {}), None)
    case('专八：RAW_SKIP 去掉 RAW 条件（任何模式都滤掉响度）→ 报出', only(z8, {z8: m8.replace('and not (RAW and r[0].startswith(RAW_SKIP))', 'and not r[0].startswith(RAW_SKIP)')}), '响度一致')
    case('新视频引擎（大字版2.py）只按内容发现、不接核查 → 报出', only('大字版2', {'专八/tools/大字版2.py':
        'import subprocess\nsubprocess.run(["ffmpeg", "-i", a, "-c:v", "libx264", "o.mp4"])\n'}), '大字版2')
    diag = '专八/听力/批量/核验/分页短tick修复/真实PNG复现.py'
    ds = rd(diag)
    case('已核PNG静音诊断路径+完整SHA相同 → 不报', only(diag, {diag: ds}), None)
    case('相同诊断脚本复制到陌生路径 → 仍报视频入口', only('陌生诊断.py', {N + '陌生诊断.py': ds}), '生成视频却')
    case('静音诊断脚本任一源码变更 → 旧SHA不放行', only(diag, {diag: ds + '\n# changed\n'}), '源码SHA变化')
    case('已核诊断路径加入陌生TTS → 仍报音频入口', only(diag, {diag: ds + '\nfrom gtts import gTTS\ngTTS("hi").save("o.mp3")\n'}), '没接意群级')
    case('已核诊断路径加入音频视频输入 → 旧SHA不放行', only(diag, {diag: ds + '\nsubprocess.run(["ffmpeg", "-i", "unknown.wav", "-c:v", "libx264", "o.mp4"])\n'}), '生成视频却')
    listener = '雅思/学术阅读/tools/aiden_boundaries.py'
    case('逐词核音只解码到内存', only(listener, {listener: rd(listener)}), None)
    case('逐词核音改为输出MP3须校验响度',
         only(listener, {listener: rd(listener) + '\nsubprocess.run(["ffmpeg", "-i", "in.wav", "-c:a", "libmp3lame", "out.mp3"])\n'}), '没接意群级')
    for pinned, spec in PINNED_ORIGINAL_ENTRIES.items():
        original = rd(pinned)
        kind = '生成视频却' if spec['video'] else '没接意群级'
        case(f'{Path(pinned).name}精确路径+完整SHA相同 → 不报', only(pinned, {pinned: original}), None)
        unknown = N + '陌生_' + Path(pinned).name
        case(f'{Path(pinned).name}复制到未知路径 → 仍拦入口', only(unknown, {unknown: original}), kind)
        case(f'{Path(pinned).name}任一源码变化 → 旧SHA不放行', only(pinned, {pinned: original + '\n# changed\n'}), '源码SHA变化')
        case(f'{Path(pinned).name}仅换CRLF字节 → 旧SHA不放行', only(pinned, {pinned: original.replace('\n', '\r\n')}), '源码SHA变化')
        tts = original + '\nfrom gtts import gTTS\ngTTS("hi").save("o.mp3")\n'
        case(f'{Path(pinned).name}加入TTS → 仍拦音频入口', only(pinned, {pinned: tts}), '没接意群级')
    xv = '六级/tools/宣传视频.py'
    case('六级宣传视频去掉合格证核对 → 报出', only(xv, {xv: rd(xv).replace('certificate_problems(', 'list(')}), xv)
    case('别处自己写 source=原音 → 报出', only('z.py', {'中考/tools/z.py': "tm = {'file': 'a.mp3', 'source': '原音'}\n"}), '原音')
    case('别处 tm["source"] = "原音" → 报出', only('z.py', {'中考/tools/z.py': 'tm["source"] = "原音"\n'}), '原音')
    leg = json.loads(rd('tools/tts/响度旧成品清单.json'))
    leg2 = dict(leg, keys=leg['keys'] + ['新音频.mp3|1|2|3|4'], count=leg['count'] + 1)
    case('往旧成品清单里塞新音频 → 报出', only('旧成品清单', {'tools/tts/响度旧成品清单.json': json.dumps(leg2)}), '旧成品清单')
    leg3 = dict(leg, keys=leg['keys'][1:] + ['新音频.mp3|1|2|3|4'])
    case('旧成品清单删 1 条加 1 条（条数不变）→ 报出', only('旧成品清单', {'tools/tts/响度旧成品清单.json': json.dumps(leg3)}), '冻结')
    case('旧成品清单只删不加 → 不报', only('旧成品清单', {'tools/tts/响度旧成品清单.json': json.dumps(dict(leg, keys=leg['keys'][1:], count=leg['count'] - 1))}), None)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / '新项目' / 'audio').mkdir(parents=True)
        tm = {'file': 'cet4_male/a.mp3', 'duration': 3.0, 'loudness': {}, 'sentences': []}
        (root / '新项目' / 'audio' / 'timings.json').write_text(json.dumps({'cet4_male': {'a01': tm}}), 'utf-8')
        case('按产物查：新音频没有合格证 → 报出', product_check(root, ci=True)[0], '不是当前处理链')
        (root / '新项目' / 'audio' / 'timings.json').write_text(json.dumps({'cet4_male': {'a01': dict(
            tm, file='原音/a.mp3', source='原音', compressed_gaps=[], sentences=[{'orig': [0, 1]}])}}), 'utf-8')
        case('按产物查：别的项目 timings 写 source=原音 → 报出', product_check(root, ci=True)[0], 'source=原音')
    if bad:
        sys.exit(f'意群响度入口双向验证失效：{bad}')
    print('意群响度入口双向验证：全部通过')


def check_gbk():
    """GBK 文件：真的写一个到仓库里的临时目录，跑 files()，再删掉。"""
    d = R / '_入口自检临时'
    d.mkdir(exist_ok=True)
    try:
        (d / 'gbk.py').write_bytes('import soundfile as sf\nsf.write("朗读.wav", x, 24000)\n'.encode('gbk'))
        return files(None)[1]
    finally:
        (d / 'gbk.py').unlink()
        d.rmdir()


if __name__ == '__main__':
    main()
