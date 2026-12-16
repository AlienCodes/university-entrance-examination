"""Master script, verbatim source text, official answers, and structured cues for:
2026 全国新课标Ⅰ卷 高考英语语法填空（第 56—65 题 · 《大集 Daji》）.

Strict invariants enforced by validate_lesson():
1. Verbatim match against the official 2026 passage text and 10 verified answers.
2. Strict speaker separation: every spoken turn is either 100% pure Chinese (no ASCII
   letters, no Arabic digits) or 100% pure English (no CJK characters).
3. Every English turn MUST have an exact Chinese translation in phraseZh AND be
   translated/explained in the surrounding Chinese teacher turns.
4. Every question (56-65) follows the full 3-lens deep-dive structure:
   q_read (读句译意 + 审提示词) -> q_solve (切主干 + 步步推理 + 避坑) ->
   q_answer (锁定答案 + 拼写大写检查 + 带回朗读 + 考场口诀).
"""
import re

PAPER_META = {
    'year': 2026,
    'paper': '全国新课标Ⅰ卷',
    'section': '语法填空',
    'title': '大集 · Daji',
    'questions': '56—65',
    'score_each': 1.5,
    'directions': '阅读下面短文，在空白处填入1个适当的单词或括号内单词的正确形式。',
}

RAW_PARAGRAPHS = [
    (
        'Daji, or big open-air fairs, typically take place on specific dates of the lunar calendar, '
        'for example, on dates with five or seven as the last digit. '
        'It is also common for them ___56___ (hold) during traditional Chinese holidays such as the '
        'Spring Festival and the Mid-Autumn Festival, as well as other local festivals. '
        'The exact dates and ___57___ (frequent) of daji vary from region to region.'
    ),
    (
        'Daji originated from the ancient folk custom of trading goods, which dates back to ___58___ Han Dynasty. '
        'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult '
        'for households to obtain daily ___60___ (necessity). '
        'As a solution, people gathered at specific locations on set days to trade their surplus (剩余的) items '
        '___61___ what they needed.'
    ),
    (
        'In addition to being venues for buying and selling, daji are occasions for socializing and entertainment. '
        'People from near and far crowd into these markets on daji days. '
        '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve '
        'steaming dumplings and hot noodle soup. '
        'While eating and enjoying street performances, they chat with each other and share stories of their daily lives. '
        'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, '
        'at prices significantly ___65___ (cheap) than those found in supermarkets.'
    ),
]

ANSWERS = {
    56: 'to be held',
    57: 'frequency',
    58: 'the',
    59: 'were',
    60: 'necessities',
    61: 'for',
    62: 'Drawn',
    63: 'that / which',
    64: 'heading',
    65: 'cheaper',
}

ANSWER_SUMMARY_META = [
    (56, 'to be held', '有词 · 动词', '不定式被动（It is common for... to be done）'),
    (57, 'frequency', '有词 · 形容词', '词性转换（and 并列名词，frequent → frequency）'),
    (58, 'the', '无词 · 冠词', '定冠词特指历史朝代（the Han Dynasty）'),
    (59, 'were', '有词 · 动词', '过去时 + 两件事并列复数（不是三单）'),
    (60, 'necessities', '有词 · 名词', '可数名词复数（daily necessities，改 y 为 i 加 es）'),
    (61, 'for', '无词 · 介词', '固定搭配（trade A for B，用甲换取乙）'),
    (62, 'Drawn', '有词 · 动词', '过去分词作状语表被动 + 句首大写'),
    (63, 'that / which', '无词 · 关系词', '定语从句指物作主语（先行词 stands）'),
    (64, 'heading', '有词 · 动词', '介词后动名词 / 状语从句省略表主动'),
    (65, 'cheaper', '有词 · 形容词', '形容词比较级（标志词 than + 程度副词）'),
]

CHAPTER_TITLES = {
    '开篇与做题总法': '开篇与语法填空做题总法',
    '第一段精讲（56—57题）': '第一段精讲 · 第 56—57 题',
    '第二段精讲（58—61题）': '第二段精讲 · 第 58—61 题',
    '第三段精讲（62—65题）': '第三段精讲 · 第 62—65 题',
    '答案汇总与全文精读': '十题答案汇总与全文精读',
}

# Full filled sentences for final read-through (11 sentences across 3 paragraphs)
FULL_PARAGRAPHS = [
    {
        'para': 1,
        'title': '第一段 · 大集的日期与举办频率',
        'sentences': [
            (
                'Daji, or big open-air fairs, typically take place on specific dates of the lunar calendar, for example, on dates with five or seven as the last digit.',
                '大集，也就是大型露天集市，通常在农历的特定日期举行，比如尾数是五或者七的日子。',
                [],
            ),
            (
                'It is also common for them to be held during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
                '在春节、中秋节等中国传统节日以及其他地方节日期间，举办大集也十分常见。',
                ['to be held'],
            ),
            (
                'The exact dates and frequency of daji vary from region to region.',
                '大集确切的举办日期和频率因地区而异。',
                ['frequency'],
            ),
        ],
    },
    {
        'para': 2,
        'title': '第二段 · 大集的起源与历史背景',
        'sentences': [
            (
                'Daji originated from the ancient folk custom of trading goods, which dates back to the Han Dynasty.',
                '大集起源于古老的民间商品交易习俗，这种习俗可以追溯到汉朝。',
                ['the'],
            ),
            (
                'As transportation and communication were underdeveloped at that time, it was very difficult for households to obtain daily necessities.',
                '由于当时交通和通讯欠发达，家家户户很难买到日常必需品。',
                ['were', 'necessities'],
            ),
            (
                'As a solution, people gathered at specific locations on set days to trade their surplus items for what they needed.',
                '作为一种解决办法，人们在固定的日子聚集到特定地点，用自己剩余的物品换取他们需要的东西。',
                ['for'],
            ),
        ],
    },
    {
        'para': 3,
        'title': '第三段 · 大集的烟火气与当代魅力',
        'sentences': [
            (
                'In addition to being venues for buying and selling, daji are occasions for socializing and entertainment.',
                '除了作为买卖商品的场所之外，大集还是社交和娱乐的场合。',
                [],
            ),
            (
                'People from near and far crowd into these markets on daji days.',
                '赶集的日子里，四面八方的人们纷纷涌进这些集市。',
                [],
            ),
            (
                'Drawn by the aroma of street food, they line up in front of stands that serve steaming dumplings and hot noodle soup.',
                '被街头美食的香味吸引，他们在供应热气腾腾的饺子和热汤面的摊位前排起长队。',
                ['Drawn', 'that'],
            ),
            (
                'While eating and enjoying street performances, they chat with each other and share stories of their daily lives.',
                '一边品尝美食、欣赏街头表演，他们一边互相闲聊，分享着日常生活的点滴故事。',
                [],
            ),
            (
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly cheaper than those found in supermarkets.',
                '在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋，而且价格比超市里的要便宜得多。',
                ['heading', 'cheaper'],
            ),
        ],
    },
]


def build_cues():
    """Return ordered list of visual+audio cues covering the entire lesson."""
    cues = [
        # =====================================================================
        # CHAPTER 1: 开篇与做题总法
        # =====================================================================
        {
            'id': '01_cover',
            'chapter': '开篇与做题总法',
            'kind': 'cover',
            'heading': '2026 全国新课标Ⅰ卷 · 语法填空',
            'subheading': '第 56—65 题　《大集 · Daji》全篇通透精讲',
            'badges': ['原讲解男声深度拆解', 'Aiden 地道美音带读', '先推理 · 后精译 · 零剧透'],
            'turns': [
                '同学们好，今天我们从头到尾，把二零二六年高考英语全国新课标一卷的语法填空，彻底讲透。',
                '这一篇一共十道题，从第五十六题到第六十五题，主题是中国老百姓最熟悉、也最有烟火气的传统习俗：大集。',
                '这节课我们不只给答案，更要带你把做语法填空的底层思路、句子主干拆解、全句中文翻译，以及每一个最容易丢分的坑，全部讲得清清楚楚，让你一听就通透。',
            ],
            'phraseZh': {},
        },
        {
            'id': '02_method',
            'chapter': '开篇与做题总法',
            'kind': 'method',
            'heading': '做语法填空，拿到卷子先干嘛？',
            'stepCards': [
                {
                    'badge': '第一步',
                    'title': '先通读全文，抓大意和时态基调',
                    'body': '花半分钟快速扫读全篇，看懂主题是什么、哪段讲现在、哪段讲过去，时态方向一眼定稳。',
                    'anchor': '第一步',
                },
                {
                    'badge': '第二步 · 有提示词',
                    'title': '括号给了词（6—7 题）→ 定词性 · 切主干 · 变形',
                    'body': '动词先判谓语还是非谓语（谓语看时态、主动/被动、单复数，非谓语看目的/主动/被动）；名词看单复数；形副看词性转换或比较级。',
                    'anchor': '如果括号里给了提示词',
                },
                {
                    'badge': '第二步 · 无提示词',
                    'title': '括号没给词（3—4 题）→ 锁定四大虚词家族',
                    'body': '只填冠词、介词、连词与从句引导词、代词。紧盯空前空后的搭配，以及从句缺不缺主干成分。',
                    'anchor': '如果空格后面没有给任何提示词',
                },
                {
                    'badge': '第三步',
                    'title': '落笔前必查三件小事',
                    'body': '核对拼写变形（不规则变化、改 y 变 i 加 es）、句首首字母必须大写、最后带回原句通读验顺！',
                    'anchor': '第三步',
                },
            ],
            'turns': [
                '很多同学一拿到语法填空，看都不看上下文，直接盯着第一个空格瞎猜，那样最容易踩坑。',
                '真正稳拿满分的做法，分清下面这三步。',
                '第一步，先别急着填答案，花半分钟把三段快速通读一遍，抓住文章大意和每段的时态基调。',
                '比如今天这篇，第一段讲大集的时间规律，第二段讲汉朝的起源历史，第三段讲如今赶集的热闹场景。',
                '第二步，也是最核心的一步，看每一个空格后面有没有括号给提示词，直接分成两条路走。',
                '如果括号里给了提示词，先认清它原本是什么词性，再切开句子主干，看空格在句中做什么成分。',
                '遇到动词最关键，第一反应先判断它是谓语还是非谓语。',
                '句子缺谓语，就看三件事：时态、语态——说白了就是主动还是被动，还有主谓一致——说白了就是看主语是第三人称单数还是复数！',
                '如果句子已经有谓语而且没有连词，就必须用非谓语，看它是主动、被动，还是表目的来变形。',
                '遇到名词，重点看可不可数、要不要变复数，或者转换词性；遇到形容词和副词，重点看词性转换，以及有没有比较级、最高级的信号词。',
                '如果空格后面没有给任何提示词，那就直接锁定四大虚词家族：冠词、介词、连词和从句引导词，还有代词，紧盯固定搭配和从句缺不缺主干成分。',
                '第三步，所有答案推出来以后，落笔前一定查三件小事：拼写对不对、不规则变化有没有错、句首字母有没有大写，再带回原句通读一遍。',
                '记住这套流程，下面我们带着它，从第一段第一句开始，一题一题把它拿下。',
            ],
            'phraseZh': {},
        },

        # =====================================================================
        # CHAPTER 2: 第一段精讲（56—57题）
        # =====================================================================
        {
            'id': '03_ctx_p1s1',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'context',
            'paraLabel': '第一段 · 第 1 句（语境铺垫）',
            'heading': '读懂开头第一句，直接锁定后文指代',
            'en': 'Daji, or big open-air fairs, typically take place on specific dates of the lunar calendar, for example, on dates with five or seven as the last digit.',
            'zh': '大集，也就是大型露天集市，通常在农历的特定日期举行，比如尾数是五或者七的日子。',
            'vocab': [
                ('open-air fairs', '露天集市（注意复数 fairs，决定了后文指代大集用复数！）'),
                ('take place', '举行、发生（一般现在时，定下第一段客观介绍的时态基调）'),
                ('lunar calendar / last digit', '农历 / 尾数（比如逢五、逢七赶大集）'),
            ],
            'clue': '本句把 Daji 解释为复数概念 big open-air fairs，直接解开第 56 题代词 them 的指代密码！',
            'turns': [
                '先看第一段第一句。这一句虽然没有设空，但它直接关系到下面第五十六题的理解，我们先听一遍英文原句。',
                'Daji, or big open-air fairs, typically take place on specific dates of the lunar calendar, for example, on dates with five or seven as the last digit.',
                '这句话翻译成中文就是：大集，也就是大型露天集市，通常在农历的特定日期举行，比如尾数是五或者七的日子。',
                '注意两个细节：第一，两个逗号中间用大型露天集市来解释大集，而且后面谓语用的是复数形式，说明文章把大集当作复数概念来指代。',
                '第二，全句用一般现在时，定下了第一段客观介绍习俗的时态基调。',
            ],
            'phraseZh': {
                'Daji, or big open-air fairs, typically take place on specific dates of the lunar calendar, for example, on dates with five or seven as the last digit.':
                '大集，也就是大型露天集市，通常在农历的特定日期举行，比如尾数是五或者七的日子。',
            },
        },

        # --- QUESTION 56 ---
        {
            'id': '04_q56_read',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'q_read',
            'q': 56,
            'tag': '有提示词 · 动词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'It is also common for them ___56___ (hold) during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
            'sentenceZh': '在春节、中秋节等中国传统节日以及其他地方节日期间，对于它们（大集）来说，[ ____ ] 也十分常见。',
            'filledMap': {},
            'hintWord': 'hold',
            'hintPos': '动词（v.）',
            'hintMean': '举办、举行（不规则变化：hold — held — held）',
            'vocab': [
                ('traditional Chinese holidays', '中国传统节日'),
                ('the Spring Festival / the Mid-Autumn Festival', '春节 / 中秋节'),
                ('as well as other local festivals', '以及其他地方节日'),
            ],
            'turns': [
                '现在正式来看第一道题，第五十六题。第一步，先听英文原句，把整句话的意思彻底读懂。',
                'It is also common for them, blank, during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
                '先不管空格怎么变，我们先看懂已知句意：在春节、中秋节等中国传统节日以及其他地方节日期间，对于它们也就是大集来说，空格这里也很常见。',
                '接着执行第二步：看括号！这一空括号里给了提示词：',
                'Hold.',
                '它是一个动词，意思是举办、举行。只要括号里给的是动词，我们的大脑立刻切入动词专属流程：先判谓语还是非谓语！',
            ],
            'phraseZh': {
                'It is also common for them, blank, during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.':
                '在春节、中秋节等中国传统节日以及其他地方节日期间，对于它们来说，[ ____ ] 也十分常见。',
                'Hold.': 'hold（动词）：举办、举行',
            },
        },
        {
            'id': '05_q56_solve',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'q_solve',
            'q': 56,
            'tag': '有提示词 · 动词',
            'activeSteps': [2],
            'sentenceRaw': 'It is also common for them ___56___ (hold) during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
            'sentenceZh': '在春节、中秋节等中国传统节日以及其他地方节日期间，对于它们（大集）来说，[ ____ ] 也十分常见。',
            'filledMap': {},
            'steps': [
                ('切主干：先判谓语还是非谓语', '句首 It is also common 已有系动词 is 作谓语，全句没有连词，所以空格必须用非谓语动词！'),
                ('认句型：形式主语配动词不定式', '经典形式主语句型：It is + adj. + for sb./sth. + to do sth.（对某人/某物来说，做某事很……）。'),
                ('看主动还是被动：查逻辑主语关系', 'for 后面的 them 指代上文的大集；大集不能自己举办，而是“被举办”，必须用不定式被动 to be done！'),
            ],
            'stepAnchors': ['第一，找谓语', '第二，看前面', '第三，千万别急着'],
            'trap': '头号丢分坑：只记得固定句型就顺手填 to hold，忘了查主动还是被动！另外过去分词 held 是不规则变化，千万别拼成 holded！',
            'turns': [
                '我们把句子主干清清楚楚地拎出来，三步走完，答案水到渠成。',
                '第一，找谓语。你看句首已经有了一个系动词作谓语，后面一直到句尾，没有任何并列连词或从句引导词，所以这个空格绝对不能再作谓语，必须填非谓语动词。',
                '第二，看前面这个高频黄金句型，听一下它的标准结构：',
                'It is common for somebody to do something.',
                '意思是“对某人或者某物来说，做某事是很常见的”。句首的代词只是形式主语，先占住位置，真正的主语必须靠动词不定式来引出来。',
                '第三，千万别急着只填主动不定式！停下来问自己最关键的一句：前面的代词指的是谁？回看第一句，它指的就是大集！',
                '大集能自己举办自己吗？当然不能，大集是被人们举办的！既然逻辑主语和动词之间是被动关系，动词不定式就必须升级成被动形式。',
            ],
            'phraseZh': {
                'It is common for somebody to do something.': '固定句型：对某人（某物）来说，做某事很常见',
            },
        },
        {
            'id': '06_q56_answer',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'q_answer',
            'q': 56,
            'tag': '不定式被动 · 非谓语',
            'activeSteps': [3, 4],
            'sentenceRaw': 'It is also common for them ___56___ (hold) during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
            'sentenceFilled': 'It is also common for them to be held during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
            'sentenceZh': '在春节、中秋节等中国传统节日以及其他地方节日期间，举办大集也十分常见。',
            'filledMap': {56: 'to be held'},
            'answerText': 'to be held',
            'spellingNote': '拼写核对：hold 的过去分词为不规则变化 held（切勿误写为 holded），句中首字母小写。',
            'mnemonic': '见“形式主语 + 形容词 + for 对象”，后面立刻想不定式；再追问主动还是被动，逻辑主语一查就准！',
            'turns': [
                '所以第五十六题的标准答案，就是不定式的被动形式：',
                'to be held.',
                '落笔前核对拼写：它的过去分词是不规则变化，看屏幕上的正确拼写，千万不要按规则变化瞎拼。',
                '现在把答案带回原句，听一遍完整地道的英文朗读，感受一下语感：',
                'It is also common for them to be held during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.',
                '整句意思就是：在春节、中秋节等中国传统节日以及其他地方节日期间，举办大集也十分常见。',
                '记住考场口诀：见到形式主语加形容词再加介词引出对象，后面先想不定式；再追问一句主动还是被动，逻辑主语一查就准！',
            ],
            'phraseZh': {
                'to be held.': '第 56 题答案：to be held（被举办）',
                'It is also common for them to be held during traditional Chinese holidays such as the Spring Festival and the Mid-Autumn Festival, as well as other local festivals.':
                '在春节、中秋节等中国传统节日以及其他地方节日期间，举办大集也十分常见。',
            },
        },

        # --- QUESTION 57 ---
        {
            'id': '07_q57_read',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'q_read',
            'q': 57,
            'tag': '有提示词 · 形容词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'The exact dates and ___57___ (frequent) of daji vary from region to region.',
            'sentenceZh': '大集确切的日期和 [ ____ ]，因地区而异。',
            'filledMap': {},
            'hintWord': 'frequent',
            'hintPos': '形容词（adj.）',
            'hintMean': '频繁的、经常发生的',
            'vocab': [
                ('the exact dates', '确切的日期'),
                ('vary from region to region', '因地区而异、各地区不尽相同'),
            ],
            'turns': [
                '接着看第五十七题。先听英文原句，抓出句意。',
                'The exact dates and, blank, of daji vary from region to region.',
                '先看懂空格以外的意思：大集确切的日期和空格这里，因地区而异。',
                '来看括号里的提示词：',
                'Frequent.',
                '它是一个形容词，意思是频繁的、经常发生的。给形容词，我们要么看词性转换，要么看比较级和最高级，马上看它在句子里的位置。',
            ],
            'phraseZh': {
                'The exact dates and, blank, of daji vary from region to region.': '大集确切的日期和 [ ____ ] 因地区而异。',
                'Frequent.': 'frequent（形容词）：频繁的、经常发生的',
            },
        },
        {
            'id': '08_q57_solve',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'q_solve',
            'q': 57,
            'tag': '有提示词 · 形容词',
            'activeSteps': [2],
            'sentenceRaw': 'The exact dates and ___57___ (frequent) of daji vary from region to region.',
            'sentenceZh': '大集确切的日期和 [ ____ ]，因地区而异。',
            'filledMap': {},
            'steps': [
                ('找主干，确定空格作主语', '全句谓语动词是 vary（变化、不同），它前面的 The exact dates and ___ of daji 整体构成句子的主语。'),
                ('前有并列天平，后有所属介词', '并列连词 and 左边是名词 dates，右边紧跟 of daji（大集的……），前后双重夹击，空格必填名词！'),
                ('形容词转名词的构词规律', '以 -t 结尾的形容词变名词常去 t 变 cy：fluent → fluency、efficient → efficiency、frequent → frequency。'),
            ],
            'stepAnchors': ['先切主干', '重点盯紧空格两边', '现在看屏幕上的构词规律'],
            'trap': '高频误区：别盲目加 ly 变副词 frequently！这里和名词 dates 并列作主语，不是修饰动词！拼写去 t 加 cy，别少写字母 u！',
            'turns': [
                '先切主干：整句话的谓语动词意思是“变化、不同”，它前面这一整块，全部都在一起作句子的主语。',
                '重点盯紧空格两边：左边是一个并列连词，就像一架天平，两边连接的词性必须完全对称，左边是表示“确切日期”的名词。',
                '右边又紧跟着表示所属关系的介词结构，意思是“大集的什么”。',
                '前有并列名词，后有所属介词，双重证据铁板钉钉：空格必须填名词，表示“频率”！',
                '现在看屏幕上的构词规律：很多这类形容词变名词，都是去掉末尾字母再换上名词后缀，就像流利的变成流利度、高效的变成效率。',
                '频繁的变成频率也是同一个规律，而且这里泛指大集举办的频次概念，直接用单数即可。',
            ],
            'phraseZh': {},
        },
        {
            'id': '09_q57_answer',
            'chapter': '第一段精讲（56—57题）',
            'kind': 'q_answer',
            'q': 57,
            'tag': '词性转换 · 形变名',
            'activeSteps': [3, 4],
            'sentenceRaw': 'The exact dates and ___57___ (frequent) of daji vary from region to region.',
            'sentenceFilled': 'The exact dates and frequency of daji vary from region to region.',
            'sentenceZh': '大集确切的举办日期和频率因地区而异。',
            'filledMap': {57: 'frequency'},
            'answerText': 'frequency',
            'spellingNote': '拼写核对：frequent → frequency（去 t 变 cy，注意保留中间的 q-u-e）。',
            'mnemonic': '并列连词像天平，左边名词右边名；后跟 of 表所属，形容词秒变名词！',
            'turns': [
                '所以第五十七题的标准答案是：',
                'Frequency.',
                '把答案放回原句，听一遍完整流畅的英文朗读：',
                'The exact dates and frequency of daji vary from region to region.',
                '完整中文意思就是：大集确切的举办日期和频率因地区而异。',
                '记住口诀：并列连词像天平，左边名词右边名；后面再跟所属介词，形容词果断变名词！',
            ],
            'phraseZh': {
                'Frequency.': '第 57 题答案：frequency（名词：频率）',
                'The exact dates and frequency of daji vary from region to region.': '大集确切的举办日期和频率因地区而异。',
            },
        },

        # =====================================================================
        # CHAPTER 3: 第二段精讲（58—61题）
        # =====================================================================
        # --- QUESTION 58 ---
        {
            'id': '10_q58_read',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_read',
            'q': 58,
            'tag': '无提示词 · 冠词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'Daji originated from the ancient folk custom of trading goods, which dates back to ___58___ Han Dynasty.',
            'sentenceZh': '大集起源于古老的民间商品交易习俗，这种习俗可以追溯到 [ ____ ] 汉朝。',
            'filledMap': {},
            'hintWord': None,
            'hintPos': '无提示词（考虚词）',
            'hintMean': '锁定四大虚词：冠词 / 介词 / 连词与关系词 / 代词',
            'vocab': [
                ('originated from', '起源于（过去式，提示第二段切入历史背景！）'),
                ('ancient folk custom of trading goods', '古老的民间商品交易习俗'),
                ('dates back to', '追溯到（常用一般现在时）'),
            ],
            'turns': [
                '进入第二段，看第五十八题。先听英文原句，注意这一段时态背景的切换。',
                'Daji originated from the ancient folk custom of trading goods, which dates back to, blank, Han Dynasty.',
                '这句话翻译过来是：大集起源于古老的民间商品交易习俗，这种习俗可以追溯到汉朝。',
                '仔细看第五十八空后面，没有任何括号，也没有给任何提示词！立刻启动无提示词决策树：只从冠词、介词、连词和代词这四大虚词里找答案！',
            ],
            'phraseZh': {
                'Daji originated from the ancient folk custom of trading goods, which dates back to, blank, Han Dynasty.':
                '大集起源于古老的民间商品交易习俗，这种习俗可以追溯到 [ ____ ] 汉朝。',
            },
        },
        {
            'id': '11_q58_solve',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_solve',
            'q': 58,
            'tag': '无提示词 · 冠词',
            'activeSteps': [2],
            'sentenceRaw': 'Daji originated from the ancient folk custom of trading goods, which dates back to ___58___ Han Dynasty.',
            'sentenceZh': '大集起源于古老的民间商品交易习俗，这种习俗可以追溯到 [ ____ ] 汉朝。',
            'filledMap': {},
            'steps': [
                ('排除介词与连词', '前面的 dates back to 已自带介词 to，which 已引导非限制性定语从句，句子完全不缺介词和连词！'),
                ('紧盯空后名词短语', '空格后面直接是专有名词 Han Dynasty（汉朝），缺的就是前面的限定冠词。'),
                ('锁定历史朝代冠词铁律', '英语中表示特定历史朝代、历史时期的专有名词前，习惯加定冠词 the（如 the Han / Tang / Ming Dynasty）。'),
            ],
            'stepAnchors': ['先看空格前面', '再看空格后面', '这是中国文化题材'],
            'trap': '易错点：有的同学误以为专有名词前一律不加冠词！记住：朝代名（the Han Dynasty）、历史时期（the Middle Ages）前必须加定冠词 the！',
            'turns': [
                '先看空格前面：表示“追溯到”的动词短语本身已经带了介词，前面也有关系代词引导了非限制性定语从句，所以这里既不缺连词，也不缺介词。',
                '再看空格后面：直接跟着“汉朝”这个历史朝代专有名词，缺的正是修饰它的冠词！',
                '这是中国文化题材高考真题里反复考到的送分点：英语里表达历史朝代，前面习惯加上定冠词表示特指，像汉朝、唐朝、明朝，听一下地道读法：',
                'the Han Dynasty, the Tang Dynasty, the Ming Dynasty.',
                '中文就是汉朝、唐朝、明朝，全部都要稳稳加上定冠词！',
            ],
            'phraseZh': {
                'the Han Dynasty, the Tang Dynasty, the Ming Dynasty.': '汉朝、唐朝、明朝（历史朝代前习惯加定冠词 the）',
            },
        },
        {
            'id': '12_q58_answer',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_answer',
            'q': 58,
            'tag': '定冠词 · 历史朝代',
            'activeSteps': [3, 4],
            'sentenceRaw': 'Daji originated from the ancient folk custom of trading goods, which dates back to ___58___ Han Dynasty.',
            'sentenceFilled': 'Daji originated from the ancient folk custom of trading goods, which dates back to the Han Dynasty.',
            'sentenceZh': '大集起源于古老的民间商品交易习俗，这种习俗可以追溯到汉朝。',
            'filledMap': {58: 'the'},
            'answerText': 'the',
            'spellingNote': '细节提醒：本空位于句子中间，首字母小写 the（后面 Han Dynasty 才是专有名词大写）。',
            'mnemonic': '无词先看空后名，历史朝代独一份，前面必加定冠词 the！',
            'turns': [
                '所以第五十八题就是填定冠词，和后面的朝代连起来读作：',
                'the Han Dynasty.',
                '注意它在句子中间，字母全部小写。我们把完整句子带回朗读一遍：',
                'Daji originated from the ancient folk custom of trading goods, which dates back to the Han Dynasty.',
                '整句意思是：大集起源于古老的民间商品交易习俗，这种习俗可以追溯到汉朝。',
                '记牢口诀：无词先看空后名，历史朝代独一份，前面稳稳加定冠词！',
            ],
            'phraseZh': {
                'the Han Dynasty.': '第 58 题答案：the（the Han Dynasty 汉朝）',
                'Daji originated from the ancient folk custom of trading goods, which dates back to the Han Dynasty.':
                '大集起源于古老的民间商品交易习俗，这种习俗可以追溯到汉朝。',
            },
        },

        # --- QUESTION 59 ---
        {
            'id': '13_q59_read',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_read',
            'q': 59,
            'tag': '有提示词 · 动词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult for households to obtain daily ___60___ (necessity).',
            'sentenceZh': '由于当时交通和通讯 [ ____ ] 欠发达，家家户户很难买到日常的 [ ____ ]。',
            'filledMap': {},
            'hintWord': 'be',
            'hintPos': '系动词（v.）',
            'hintMean': '是、处于某种状态（需随主语单复数与时态变形）',
            'vocab': [
                ('As ...', '由于、因为（引导原因状语从句）'),
                ('transportation and communication', '交通和通讯'),
                ('underdeveloped / at that time', '欠发达的 / 在那个时候（强过去时态标志！）'),
            ],
            'turns': [
                '来看第五十九题。这一整句话里藏着五十九和六十两道题，我们先专注拆解前半句第五十九题，听英文原句：',
                'As transportation and communication, blank, underdeveloped at that time,',
                '先看懂前半句的框架：由于在那个时候，交通和通讯、空格这里、欠发达。',
                '看括号里的提示词，给的是最基础的系动词原型：',
                'the verb be.',
                '给动词，老规矩：先判谓语还是非谓语，再定时态、主动还是被动，以及单数还是复数！',
            ],
            'phraseZh': {
                'As transportation and communication, blank, underdeveloped at that time,': '由于当时交通和通讯 [ ____ ] 欠发达，',
                'the verb be.': '提示词 be（系动词原型）',
            },
        },
        {
            'id': '14_q59_solve',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_solve',
            'q': 59,
            'tag': '有提示词 · 动词',
            'activeSteps': [2],
            'sentenceRaw': 'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult for households to obtain daily ___60___ (necessity).',
            'sentenceZh': '由于当时交通和通讯 [ ____ ] 欠发达，家家户户很难买到日常的 [ ____ ]。',
            'filledMap': {},
            'steps': [
                ('判成分：稳稳作从句谓语', 'As 引导原因状语从句，主语是 transportation and communication，表语是形容词 underdeveloped，从句缺谓语！'),
                ('定时态：双重过去时证据', '从句末尾有明显过去时间状语 at that time（在当时），主句谓语也是过去式 was → 必用一般过去时！'),
                ('看单复数（主谓一致）：不是三单，是复数！', '交通和通讯是两件不同事物由 and 并列，合起来作主语就是复数 → 过去时复数 were！'),
            ],
            'stepAnchors': ['第一，判成分', '第二，定时态', '第三，也是最容易'],
            'trap': '头号高频错坑：看到两个词都是不可数名词，就误当单数填了 was！牢记：两件不同事物用 and 并列作主语，一律按复数填 were！',
            'turns': [
                '三步轻松拿下这道谓语动词题。',
                '第一，判成分。在这个原因状语从句里，前面是主语“交通和通讯”，后面是形容词“欠发达的”作表语。',
                '中间没有任何其他谓语动词，所以这个空格铁定作从句的谓语动词！',
                '第二，定时态。你看两处明牌线索：从句末尾明明白白写着“在那个时候”，指向汉朝；后面主句的系动词也用的是过去式。双重印证，必须用一般过去时！',
                '第三，也是最容易栽跟头的地方：看主语是第三人称单数还是复数，也就是平时说的主谓一致！很多同学一看这两个词都不可数，就错填了单数！',
                '记住规则：当并列连词连接的是两个不同概念——交通是一件事，通讯是另一件事——它们合在一起作主语就是复数概念，所以一般过去时必须用复数系动词！',
            ],
            'phraseZh': {},
        },
        {
            'id': '15_q59_answer',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_answer',
            'q': 59,
            'tag': '一般过去时 · 复数（非三单）',
            'activeSteps': [3, 4],
            'sentenceRaw': 'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult for households to obtain daily ___60___ (necessity).',
            'sentenceFilled': 'As transportation and communication were underdeveloped at that time,',
            'sentenceZh': '由于当时交通和通讯尚不发达，家家户户很难买到日常的 [ ____ ]。',
            'filledMap': {59: 'were'},
            'answerText': 'were',
            'spellingNote': '三步核对：缺谓语 ✓、一般过去时 ✓、两件事并列是复数（不是三单）→ 稳用 were ✓（切勿误填 was 或 are）。',
            'mnemonic': '谓语先看时态，再看单数还是复数；两件不同事物并列作主语，过去时稳用 were！',
            'turns': [
                '所以第五十九题的答案就是过去时复数系动词，连起来听一下：',
                'transportation and communication were underdeveloped.',
                '把前半句完整读一遍，体会它的节奏：',
                'As transportation and communication were underdeveloped at that time,',
                '中文就是：由于当时交通和通讯尚不发达。',
                '记牢口诀：谓语先看时态，再看单数还是复数，两件不同事物并列作主语，过去时稳稳用复数系动词！',
            ],
            'phraseZh': {
                'transportation and communication were underdeveloped.': '第 59 题答案：were（交通和通讯欠发达）',
                'As transportation and communication were underdeveloped at that time,': '由于当时交通和通讯尚不发达，',
            },
        },

        # --- QUESTION 60 ---
        {
            'id': '16_q60_read',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_read',
            'q': 60,
            'tag': '有提示词 · 名词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult for households to obtain daily ___60___ (necessity).',
            'sentenceZh': '由于当时交通和通讯欠发达，家家户户很难买到日常的 [ ____ ]。',
            'filledMap': {59: 'were'},
            'hintWord': 'necessity',
            'hintPos': '名词（n.）',
            'hintMean': '必需品（具体物品，可数）；必要性（抽象概念，不可数）',
            'vocab': [
                ('households', '家庭、家家户户'),
                ('obtain', '获得、买到（高中核心高频动词）'),
                ('daily', '日常的、每天的（形容词，修饰空格名词）'),
            ],
            'turns': [
                '接着顺水推舟，来看同一句话的后半句，第六十题。我们已经把第五十九题填好了，听一遍全句英文：',
                'As transportation and communication were underdeveloped at that time, it was very difficult for households to obtain daily, blank.',
                '先看懂整句框架：由于当时交通和通讯欠发达，家家户户很难买到日常的空格这里。',
                '看括号里的提示词：',
                'Necessity.',
                '它本身就是一个名词。在英语里，这个词表抽象的“必要性”时不可数，但在这里指家里过日子要买的“必需品”，是具体的可数名词！',
            ],
            'phraseZh': {
                'As transportation and communication were underdeveloped at that time, it was very difficult for households to obtain daily, blank.':
                '由于当时交通和通讯欠发达，家家户户很难买到日常的 [ ____ ]。',
                'Necessity.': 'necessity（名词）：必需品 / 必要性',
            },
        },
        {
            'id': '17_q60_solve',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_solve',
            'q': 60,
            'tag': '有提示词 · 名词',
            'activeSteps': [2],
            'sentenceRaw': 'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult for households to obtain daily ___60___ (necessity).',
            'sentenceZh': '由于当时交通和通讯欠发达，家家户户很难买到日常的 [ ____ ]。',
            'filledMap': {59: 'were'},
            'steps': [
                ('看语义：表示具体的“日常必需品”', 'obtain（获取）的对象是柴米油盐等具体物品，不止一件，自然需要复数概念。'),
                ('看语法：可数名词单数绝不“裸奔”', '空格前只有形容词 daily，没有任何冠词 a / an，语法上必须使用复数；且 daily necessities 是高频固定搭配！'),
                ('查拼写：辅音字母 + y 结尾变复数', 'necessity 以“辅音字母 t + y”结尾，变复数必须改 y 为 i 再加 es → necessities！'),
            ],
            'stepAnchors': ['第一，看句意', '第二，看语法铁律', '第三，落笔前查拼写'],
            'trap': '拼写陷阱：千万不要直接加 s 写成 necessitys！牢记“辅音字母加 y 结尾的名词变复数，改 y 为 i 再加 es”！',
            'turns': [
                '这道名词题的推理逻辑非常干净，三条线全部指向同一个答案。',
                '第一，看句意：古代家家户户要买的日常必需品，像粮食、盐巴、布匹，肯定不止一件，本身就是复数含义。',
                '第二，看语法铁律：英语里单数可数名词绝不能“裸奔”，空格前面只有一个形容词“日常的”，没有任何不定冠词。',
                '所以在语法上也必须变成复数，而且“日常必需品”本身就是高考超高频的固定搭配。',
                '第三，落笔前查拼写：看屏幕上的变形规则，这类词变复数千万别偷懒直接加复数尾标，一定要先把末尾字母改写，再加上复数后缀！',
            ],
            'phraseZh': {},
        },
        {
            'id': '18_q60_answer',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_answer',
            'q': 60,
            'tag': '可数名词复数 · 高频搭配',
            'activeSteps': [3, 4],
            'sentenceRaw': 'As transportation and communication ___59___ (be) underdeveloped at that time, it was very difficult for households to obtain daily ___60___ (necessity).',
            'sentenceFilled': 'As transportation and communication were underdeveloped at that time, it was very difficult for households to obtain daily necessities.',
            'sentenceZh': '由于当时交通和通讯欠发达，家家户户很难买到日常必需品。',
            'filledMap': {59: 'were', 60: 'necessities'},
            'answerText': 'necessities',
            'spellingNote': '拼写核对：n-e-c-e-s-s-i-t-i-e-s（1 个 c、2 个 s，改 y 为 i 再加 es）。',
            'mnemonic': '可数名词不裸奔，空前无冠常用复；日常必需品是黄金搭配，改 y 变 i 加 es 莫拼错！',
            'turns': [
                '所以第六十题的答案连着前面的形容词，读作：',
                'daily necessities.',
                '拼写一定要盯牢，看屏幕上的正确写法，千万别少字母也别写错词尾！现在把整句话带回朗读一遍：',
                'As transportation and communication were underdeveloped at that time, it was very difficult for households to obtain daily necessities.',
                '完整中文意思就是：由于当时交通和通讯欠发达，家家户户很难买到日常必需品。',
                '记住口诀：可数名词不裸奔，前面没有冠词常用复数；日常必需品是黄金搭配，复数拼写规则莫忘掉！',
            ],
            'phraseZh': {
                'daily necessities.': '第 60 题答案：necessities（daily necessities 日常必需品）',
                'As transportation and communication were underdeveloped at that time, it was very difficult for households to obtain daily necessities.':
                '由于当时交通和通讯欠发达，家家户户很难买到日常必需品。',
            },
        },

        # --- QUESTION 61 ---
        {
            'id': '19_q61_read',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_read',
            'q': 61,
            'tag': '无提示词 · 介词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'As a solution, people gathered at specific locations on set days to trade their surplus (剩余的) items ___61___ what they needed.',
            'sentenceZh': '作为一种解决办法，人们在固定的日子聚集到特定地点，去交易剩余物品 [ ____ ] 他们需要的东西。',
            'filledMap': {},
            'hintWord': None,
            'hintPos': '无提示词（考虚词）',
            'hintMean': '锁定四大虚词：冠词 / 介词 / 连词与关系词 / 代词',
            'vocab': [
                ('As a solution', '作为一种解决办法'),
                ('gathered at specific locations on set days', '在固定日子聚集到特定地点'),
                ('surplus items / what they needed', '剩余的物品 / 他们需要的东西'),
            ],
            'turns': [
                '看第二段最后一句，第六十一题。先听英文原句，抓住整句逻辑。',
                'As a solution, people gathered at specific locations on set days to trade their surplus items, blank, what they needed.',
                '先看懂空格前后的框架：作为一种解决办法，人们在固定的日子聚集到特定地点，去交易他们剩余的物品，空格后面接的是“他们需要的东西”。',
                '看第六十一空后面：没有给提示词！老办法，立刻在冠词、介词、连词和代词这四大虚词里做精准排查！',
            ],
            'phraseZh': {
                'As a solution, people gathered at specific locations on set days to trade their surplus items, blank, what they needed.':
                '作为一种解决办法，人们在固定的日子聚集到特定地点，交易剩余物品 [ ____ ] 他们需要的东西。',
            },
        },
        {
            'id': '20_q61_solve',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_solve',
            'q': 61,
            'tag': '无提示词 · 介词',
            'activeSteps': [2],
            'sentenceRaw': 'As a solution, people gathered at specific locations on set days to trade their surplus (剩余的) items ___61___ what they needed.',
            'sentenceZh': '作为一种解决办法，人们在固定的日子聚集到特定地点，去交易剩余物品 [ ____ ] 他们需要的东西。',
            'filledMap': {},
            'steps': [
                ('切结构：空前空后都是名词性成分', '动词 trade 后已有宾语 their surplus items，空后是名词性从句 what they needed，中间必须填介词！'),
                ('锁搭配：表达“用 A 换取 B”', '高考超高频介词搭配：trade A for B = exchange A for B（用甲换取乙），介词 for 核心义即“交换、换取”。'),
                ('辨易错：切勿误填 with 或 to', 'trade with sb. 后面接的是“交易对象（人）”；这里空后是“换回来的东西”，必须填 for！'),
            ],
            'stepAnchors': ['先切开空格前后的结构', '接着锁定动词固定搭配', '顺手避开一个'],
            'trap': '易错辨析：trade with sb.（和某人做交易，后接人）vs. trade A for B（用 A 换取 B，后接换回的物）！看清后面是“物”，果断选 for！',
            'turns': [
                '先切开空格前后的结构：动词“交易、交换”后面，先接了一个宾语“他们剩余的物品”，空格后面又接了一个宾语从句“他们需要的东西”。',
                '两块名词性成分中间没有连词的空位，缺的正是把“拿出去的货”和“换回来的货”搭上桥的介词！',
                '接着锁定动词固定搭配：在英语里表达“用甲换取乙”，最地道、最核心的一组黄金表达，听一下：',
                'trade A for B, exchange A for B.',
                '意思是“以甲换乙、用甲换取乙”，因为这个介词天生就自带“交换、等价换取”的核心含义！',
                '顺手避开一个高频错坑：千万别凭中文顺口去填表示“和某人一起”的介词，那个介词后面接的是做生意的人。',
                '而这里空格后面接的是换回来的东西，所以唯一正解就是表示交换目标的介词！',
            ],
            'phraseZh': {
                'trade A for B, exchange A for B.': '固定搭配：用 A 换取 B（for 表交换目标）',
            },
        },
        {
            'id': '21_q61_answer',
            'chapter': '第二段精讲（58—61题）',
            'kind': 'q_answer',
            'q': 61,
            'tag': '固定搭配 · 介词 for',
            'activeSteps': [3, 4],
            'sentenceRaw': 'As a solution, people gathered at specific locations on set days to trade their surplus (剩余的) items ___61___ what they needed.',
            'sentenceFilled': 'As a solution, people gathered at specific locations on set days to trade their surplus items for what they needed.',
            'sentenceZh': '作为一种解决办法，人们在固定的日子聚集到特定地点，用自己剩余的物品换取他们需要的东西。',
            'filledMap': {61: 'for'},
            'answerText': 'for',
            'spellingNote': '核对细节：trade A for B（以 A 换 B），全小写 for，一气呵成！',
            'mnemonic': '和人交易用 with，以物换物必用 for；看到 trade 与 exchange，交换介词一口锁死！',
            'turns': [
                '把第六十一题的介词答案带回短语，听一下：',
                'trade their surplus items for what they needed.',
                '意思是“用他们剩余的物品换取他们需要的东西”。再听一遍完整原句：',
                'As a solution, people gathered at specific locations on set days to trade their surplus items for what they needed.',
                '完整中文意思就是：作为一种解决办法，人们在固定的日子聚集到特定地点，用自己剩余的物品换取他们需要的东西。',
                '记住口诀：和人做生意用表示对象的介词，以物换物用表示交换的介词，把屏幕上这组固定搭配牢牢锁死！',
            ],
            'phraseZh': {
                'trade their surplus items for what they needed.': '第 61 题答案：for（用剩余物品换取所需之物）',
                'As a solution, people gathered at specific locations on set days to trade their surplus items for what they needed.':
                '作为一种解决办法，人们在固定的日子聚集到特定地点，用自己剩余的物品换取他们需要的东西。',
            },
        },

        # =====================================================================
        # CHAPTER 4: 第三段精讲（62—65题）
        # =====================================================================
        {
            'id': '22_ctx_p3s12',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'context',
            'paraLabel': '第三段 · 第 1—2 句（语境铺垫）',
            'heading': '时态切回一般现在时，走进热闹鲜活的大集',
            'en': 'In addition to being venues for buying and selling, daji are occasions for socializing and entertainment. People from near and far crowd into these markets on daji days.',
            'zh': '除了作为买卖商品的场所之外，大集还是社交和娱乐的场合。赶集的日子里，四面八方的人们纷纷涌进这些集市。',
            'vocab': [
                ('In addition to ...', '除……之外（to 是介词，后接动名词 being！）'),
                ('venues / occasions', '场所、场地 / 场合、时机'),
                ('from near and far / crowd into', '从四面八方 / 涌入'),
            ],
            'clue': '注意这两句切回一般现在时（are / crowd），并且引出主语 People（后文 they），直接铺垫第 62 题逻辑主语！',
            'turns': [
                '现在进入最精彩、也最有烟火气的第三段！前两句没有设空，但先把场景和时态拉回到现代，我们听一遍英文原句：',
                'In addition to being venues for buying and selling, daji are occasions for socializing and entertainment.',
                'People from near and far crowd into these markets on daji days.',
                '两句话连起来翻译就是：除了作为买卖商品的场所之外，大集还是社交和娱乐的场合。赶集的日子里，四面八方的人们纷纷涌进这些集市。',
                '注意两处细节：第一，时态又切回一般现在时；第二，引出了“四面八方的人们”这个主语，下面紧接着两道高含金量的语法大题马上登场！',
            ],
            'phraseZh': {
                'In addition to being venues for buying and selling, daji are occasions for socializing and entertainment.':
                '除了作为买卖商品的场所之外，大集还是社交和娱乐的场合。',
                'People from near and far crowd into these markets on daji days.':
                '赶集的日子里，四面八方的人们纷纷涌进这些集市。',
            },
        },

        # --- QUESTION 62 ---
        {
            'id': '23_q62_read',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_read',
            'q': 62,
            'tag': '有提示词 · 动词',
            'activeSteps': [0, 1],
            'sentenceRaw': '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve steaming dumplings and hot noodle soup.',
            'sentenceZh': '[ ____ ] 街头美食的香味，他们在摊位前排起队来，[ ____ ] 供应热气腾腾的饺子和热汤面。',
            'filledMap': {},
            'hintWord': 'draw',
            'hintPos': '动词（v.）',
            'hintMean': '熟词生义：吸引（不仅是“画画”！三态：draw — drew — drawn）',
            'vocab': [
                ('aroma of street food', '街头美食的香味（题中已给中文注释）'),
                ('line up', '排起队来（主句谓语动词！）'),
                ('in front of stands', '在摊位前面'),
            ],
            'turns': [
                '来看第六十二题，这道题是整篇最容易丢“冤枉分”的一题！先听前半句和主句英文：',
                'Blank, by the aroma of street food, they line up in front of stands.',
                '先不管开头空格怎么变，看懂后面的已知意思：空格后面是“街头美食的香味”，逗号后面主句是“他们在摊位前面排起队来”。',
                '来看括号里的提示词：',
                'Draw.',
                '注意这个高中超高频的熟词生义！大家小时候先学它表示“画画”，但在高考阅读和语法填空里，它经常考的是“吸引”！给的是动词，马上启动动词三步走！',
            ],
            'phraseZh': {
                'Blank, by the aroma of street food, they line up in front of stands.': '[ ____ ] 街头美食的香味，他们在摊位前排起队来。',
                'Draw.': 'draw（动词，熟词生义）：吸引',
            },
        },
        {
            'id': '24_q62_solve',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_solve',
            'q': 62,
            'tag': '有提示词 · 动词',
            'activeSteps': [2],
            'sentenceRaw': '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve steaming dumplings and hot noodle soup.',
            'sentenceZh': '[ ____ ] 街头美食的香味，他们在摊位前排起队来，[ ____ ] 供应热气腾腾的饺子和热汤面。',
            'filledMap': {},
            'steps': [
                ('判谓语还是非谓语', '逗号后主句 they line up 已有完整主语和谓语，逗号前后没有连词 → 句首空格必用非谓语动词！'),
                ('看主动还是被动：查逻辑主语关系', '逻辑主语即主句主语 they（赶集的人们）；人是“被香味吸引”，且空后紧跟被动标志词 by → 必用过去分词 drawn！'),
                ('避开双重生死坑', '① 不规则变化：draw — drew — drawn，切勿写 drawed 或 drew；② 空格位于句首，首字母必须大写 Drawn！'),
            ],
            'stepAnchors': ['第一，判谓语', '第二，找逻辑主语', '第三，盯死两个'],
            'trap': '头号冤枉分警报：90% 丢分同学要么写错不规则变化（写成 drawed / drew），要么忘了句首首字母必须大写（写成小写 drawn 直接零分）！',
            'turns': [
                '一步步来，把这道高考经典非谓语题拆得明明白白。',
                '第一，判谓语还是非谓语。逗号后面主句写着“他们排起队”，主语和谓语完完整整，而且逗号前后没有任何连词。',
                '所以句首这个空格绝对不能作谓语，必须填非谓语动词作状语！',
                '第二，找逻辑主语、判主被动。句首非谓语作状语时，它的逻辑主语永远看后面主句的主语，也就是“赶集的人们”。',
                '问自己一句：人是主动去吸引香味，还是被街头美食的香味吸引？',
                '显然是被吸引！而且空格后面直接甩出了表示被动的金牌信号词，意思就是“被街头美食的香味所吸引”。所以毫无疑问，必须用过去分词！',
                '第三，盯死两个生死大坑！第一坑，记住这个动词的不规则三态变化，听一下标准读音：',
                'draw, drew, drawn.',
                '千万别手快写成规则形式或者过去式！第二坑，眼睛看一眼空格的位置——它在整句话的最开头！句首首字母必须大写，漏掉大写，一分半直接白扔！',
            ],
            'phraseZh': {
                'draw, drew, drawn.': '不规则动词三态：原形 draw — 过去式 drew — 过去分词 drawn',
            },
        },
        {
            'id': '25_q62_answer',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_answer',
            'q': 62,
            'tag': '过去分词作状语 · 句首大写',
            'activeSteps': [3, 4],
            'sentenceRaw': '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve steaming dumplings and hot noodle soup.',
            'sentenceFilled': 'Drawn by the aroma of street food, they line up in front of stands',
            'sentenceZh': '被街头美食的香味吸引，他们在摊位前排起队来，[ ____ ] 供应热气腾腾的饺子和热汤面。',
            'filledMap': {62: 'Drawn'},
            'answerText': 'Drawn',
            'spellingNote': '铁律核对：D 必须大写！不规则过去分词 D-r-a-w-n（切勿写成 drawn / drew / drawed）。',
            'mnemonic': '句首动词加逗号，主句有谓必非谓；空后见 by 表被动，过去分词莫忘首字母大写！',
            'turns': [
                '所以第六十二题的满分答案，首字母大写，读作：',
                'Drawn by the aroma of street food.',
                '意思是“被街头美食的香味吸引”。把前半句和主句合起来读一遍：',
                'Drawn by the aroma of street food, they line up in front of stands.',
                '中文就是：被街头美食的香味吸引，他们在摊位前排起队来。',
                '背牢这句救命口诀：句首动词加逗号，主句有谓必非谓；空后见被动标志，过去分词莫忘首字母大写！',
            ],
            'phraseZh': {
                'Drawn by the aroma of street food.': '第 62 题答案：Drawn（首字母大写！被街头美食香味吸引）',
                'Drawn by the aroma of street food, they line up in front of stands.': '被街头美食的香味吸引，他们在摊位前排起队来。',
            },
        },

        # --- QUESTION 63 ---
        {
            'id': '26_q63_read',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_read',
            'q': 63,
            'tag': '无提示词 · 关系代词',
            'activeSteps': [0, 1],
            'sentenceRaw': '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve steaming dumplings and hot noodle soup.',
            'sentenceZh': '被街头美食的香味吸引，他们在摊位前排起队来，[ ____ ] 供应热气腾腾的饺子和热汤面。',
            'filledMap': {62: 'Drawn'},
            'hintWord': None,
            'hintPos': '无提示词（考从句引导词）',
            'hintMean': '看见两个谓语动词之间无连词 → 立刻判定从句！',
            'vocab': [
                ('stands', '摊位、货摊（先行词，指物！）'),
                ('serve', '供应、提供食物（从句谓语动词！）'),
                ('steaming dumplings and hot noodle soup', '热气腾腾的饺子和热汤面'),
            ],
            'turns': [
                '紧接着看同一句话的下半截，第六十三题！第六十二题已经稳稳填好了，现在听完整原句：',
                'Drawn by the aroma of street food, they line up in front of stands, blank, serve steaming dumplings and hot noodle soup.',
                '先看空格前后说了什么：前半句“被街头美食的香味吸引，他们在摊位前排起队来”，空格后面是“供应热气腾腾的饺子和热汤面”。',
                '看第六十三空：括号里什么提示词都没给！马上观察空格前后有没有出现新的谓语动词！',
            ],
            'phraseZh': {
                'Drawn by the aroma of street food, they line up in front of stands, blank, serve steaming dumplings and hot noodle soup.':
                '被街头美食的香味吸引，他们在摊位前排起队来，[ ____ ] 供应热气腾腾的饺子和热汤面。',
            },
        },
        {
            'id': '27_q63_solve',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_solve',
            'q': 63,
            'tag': '无提示词 · 关系代词',
            'activeSteps': [2],
            'sentenceRaw': '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve steaming dumplings and hot noodle soup.',
            'sentenceZh': '被街头美食的香味吸引，他们在摊位前排起队来，[ ____ ] 供应热气腾腾的饺子和热汤面。',
            'filledMap': {62: 'Drawn'},
            'steps': [
                ('判从句：两谓无连，紧贴名词定语藏', '主句已有谓语 line up，空后又出现谓语 serve，且紧跟名词 stands（摊位）→ 必是限制性定语从句！'),
                ('看成分：从句直接缺主语！', '单独拎出从句：___ serve steaming dumplings and hot noodle soup，谓语 serve 前面缺主语 → 必须用关系代词！'),
                ('定选词 + 避开 where / what 两大坑', '先行词 stands 指物，限制性定语从句指物作主语填 that 或 which 都满分！绝不填 where（只能作状语）和 what！'),
            ],
            'stepAnchors': ['第一步，定从句类型', '第二步，也是决定', '第三步，定选词'],
            'trap': '头号错坑：看到 stands（摊位）像个地点，看都不看从句缺什么就乱填 where！牢记：从句缺主语/宾语必用关系代词，绝不用 where！也不能用 what！',
            'turns': [
                '定语从句是高考语法填空的必考常客，掌握下面三步，以后见一道对一道。',
                '第一步，定从句类型。前面主句已经有了谓语动词“排队”，空格后面紧跟着又冒出一个谓语动词“供应”，两个谓语之间没有并列连词，说明后面肯定是个从句！',
                '再看空格紧贴在名词“摊位”后面，用来修饰说明什么样的摊位，所以百分百是限制性定语从句，先行词就是“摊位”。',
                '第二步，也是决定成败的关键一步：把从句单独拎出来，看它缺什么主要成分！动词“供应”后面有宾语“热饺子和热汤面”，但前面直接少了主语！',
                '只要定语从句缺少主语或者宾语，就必须填关系代词，绝对不能填关系副词！',
                '第三步，定选词、避陷阱！先行词“摊位”指物不指人，在限制性定语从句里指物作主语，两个最常用的关系代词填哪一个都能拿满分！',
                '千万别掉进两个经典大坑：第一，别一看“摊位”像个地点就随手填地点关系副词，因为从句缺的是主语而不是状语。',
                '第二，绝不能填名词性从句专用引导词，它从来不能引导定语从句！',
            ],
            'phraseZh': {},
        },
        {
            'id': '28_q63_answer',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_answer',
            'q': 63,
            'tag': '定语从句 · 指物作主语',
            'activeSteps': [3, 4],
            'sentenceRaw': '___62___ (draw) by the aroma (香味) of street food, they line up in front of stands ___63___ serve steaming dumplings and hot noodle soup.',
            'sentenceFilled': 'Drawn by the aroma of street food, they line up in front of stands that serve steaming dumplings and hot noodle soup.',
            'sentenceZh': '被街头美食的香味吸引，他们在供应热气腾腾的饺子和热汤面的摊位前排起队来。',
            'filledMap': {62: 'Drawn', 63: 'that / which'},
            'answerText': 'that / which',
            'spellingNote': '阅卷说明：填 that 或 which 均得满分（考场二选一，只写一个即可，切勿两个都抄上去）。',
            'mnemonic': '两谓无连必从句，名词之后定语藏；先查成分缺主语，指物代词 that / which 稳拿分！',
            'turns': [
                '所以第六十三题，两个关系代词填任意一个都满分，分别听一下它们带入后的读法：',
                'stands that serve steaming dumplings and hot noodle soup.',
                'stands which serve steaming dumplings and hot noodle soup.',
                '注意在考场上只写其中一个就行。现在把整句话带回朗读一遍：',
                'Drawn by the aroma of street food, they line up in front of stands that serve steaming dumplings and hot noodle soup.',
                '整句意思就是：被街头美食的香味吸引，他们在供应热气腾腾的饺子和热汤面的摊位前排起队来。',
                '记住口诀：两谓无连必从句，名词之后定语藏；先查成分缺主语，指物关系代词二选一，千万别见地点就乱填！',
            ],
            'phraseZh': {
                'stands that serve steaming dumplings and hot noodle soup.': '方案一（that）：供应热气腾腾饺子和热汤面的摊位',
                'stands which serve steaming dumplings and hot noodle soup.': '方案二（which）：供应热气腾腾饺子和热汤面的摊位',
                'Drawn by the aroma of street food, they line up in front of stands that serve steaming dumplings and hot noodle soup.':
                '被街头美食的香味吸引，他们在供应热气腾腾的饺子和热汤面的摊位前排起队来。',
            },
        },

        # --- CONTEXT P3S4 ---
        {
            'id': '29_ctx_p3s4',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'context',
            'paraLabel': '第三段 · 第 4 句（语境过渡 + 隐藏彩蛋！）',
            'heading': '原句暗藏第 64 题同款结构：连词/介词 + doing',
            'en': 'While eating and enjoying street performances, they chat with each other and share stories of their daily lives.',
            'zh': '一边品尝美食、欣赏街头表演，他们一边互相闲聊，分享着日常生活的点滴故事。',
            'vocab': [
                ('While eating and enjoying', '一边吃一边欣赏（时间状语从句省略，直接预告第 64 题！）'),
                ('street performances', '街头表演'),
                ('share stories of their daily lives', '分享日常生活的点滴故事'),
            ],
            'clue': '睁大眼睛看句首 While eating and enjoying —— 正是下面第 64 题 Before heading home 的亲兄弟结构！',
            'turns': [
                '在进入最后两题之前，我们顺路看一眼第四句，里面其实藏着一个送分彩蛋！先听英文原句：',
                'While eating and enjoying street performances, they chat with each other and share stories of their daily lives.',
                '中文意思是：一边品尝美食、欣赏街头表演，他们一边互相闲聊，分享着日常生活的点滴故事。',
                '特别留意句首“一边吃、一边欣赏”这个用法：时间词后面直接跟动词的现在分词形式——下面第六十四题考的，刚好就是一模一样的思路！',
            ],
            'phraseZh': {
                'While eating and enjoying street performances, they chat with each other and share stories of their daily lives.':
                '一边品尝美食、欣赏街头表演，他们一边互相闲聊，分享着日常生活的点滴故事。',
            },
        },

        # --- QUESTION 64 ---
        {
            'id': '30_q64_read',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_read',
            'q': 64,
            'tag': '有提示词 · 动词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly ___65___ (cheap) than those found in supermarkets.',
            'sentenceZh': '在 [ ____ ] 回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋，且价格比起超市里的明显 [ ____ ]。',
            'filledMap': {},
            'hintWord': 'head',
            'hintPos': '动词（v.，熟词生义）',
            'hintMean': '动身前往、朝……方向走（head home = 动身回家）',
            'vocab': [
                ('head home', '动身回家（熟词生义：head 作动词表“前往”）'),
                ('fill A with B', '用 B 把 A 装满'),
                ('fresh fruit and vegetables from local farmers', '来自当地农民的新鲜果蔬'),
            ],
            'turns': [
                '看第六十四题！最后这一长句里有六十四和六十五两空，我们先攻克前半句第六十四题，听英文原句：',
                'Before, blank, home, they fill their shopping bags with fresh fruit and vegetables from local farmers.',
                '先看懂周围的意思：在空格、回家之前，他们会从当地农民那里买上新鲜的水果和蔬菜，把购物袋装得满满的。',
                '看括号里的提示词：',
                'Head.',
                '又是一个超实用的熟词生义！大家最熟悉它是名词“头”，但作动词时，它的意思是“朝某个方向走、动身前往”，后面加上家，就是地道表达“动身回家”：',
                'head home.',
            ],
            'phraseZh': {
                'Before, blank, home, they fill their shopping bags with fresh fruit and vegetables from local farmers.':
                '在 [ ____ ] 回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋。',
                'Head.': 'head（动词，熟词生义）：朝……走、动身前往',
                'head home.': 'head home：动身回家',
            },
        },
        {
            'id': '31_q64_solve',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_solve',
            'q': 64,
            'tag': '有提示词 · 动词',
            'activeSteps': [2],
            'sentenceRaw': 'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly ___65___ (cheap) than those found in supermarkets.',
            'sentenceZh': '在 [ ____ ] 回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋，且价格比起超市里的明显 [ ____ ]。',
            'filledMap': {},
            'steps': [
                ('思路一（最快秒杀）：介词 + 动名词', '把 Before 看作介词“在……之前”，介词后直接接动词，且主语 they 主动“回家” → 用动名词 heading！'),
                ('思路二（从句打通）：时间状语从句省略', '看作 Before they head home 的省略（与上句 While eating 同款）：主从主语一致且表主动 → 省主语留现在分词 heading！'),
                ('核对拼写：直接加 ing，绝不双写 d', 'head 中间是双元音字母组合 ea，不是重读闭音节单短元音，直接加 ing → heading！'),
            ],
            'stepAnchors': ['第一，考场最快秒杀法', '第二，用从句省略打通', '第三，查拼写'],
            'trap': '易错点：千万别因为结尾是辅音字母 d 就胡乱双写写成 headding！ea 是双字母组合，直接加 ing 即可！',
            'turns': [
                '这道题给你讲两种思路，哪一种你觉得顺手就用哪一种，殊途同归！',
                '第一，考场最快秒杀法：把句首的“在……之前”直接看作介词！',
                '英语里铁律一条：介词后面如果直接跟动词，必须用动名词形式，而且赶集的人们是主动动身回家，所以直接用主动的动名词！',
                '第二，用从句省略打通：你也可以把它看成时间状语从句的省略形式，跟刚才上一句“一边吃一边欣赏”一模一样！',
                '从句主语和主句主语都是“他们”，且为主动动作，省去主语保留现在分词，结果还是同一个词！',
                '第三，查拼写：注意不要双写末尾字母！因为这个词中间是两个元音字母组合，不属于单个短元音闭音节，直接加上动名词后缀就行！',
            ],
            'phraseZh': {},
        },
        {
            'id': '32_q64_answer',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_answer',
            'q': 64,
            'tag': '动名词 / 状语从句省略',
            'activeSteps': [3, 4],
            'sentenceRaw': 'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly ___65___ (cheap) than those found in supermarkets.',
            'sentenceFilled': 'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers.',
            'sentenceZh': '在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋，且价格比起超市里的明显 [ ____ ]。',
            'filledMap': {64: 'heading'},
            'answerText': 'heading',
            'spellingNote': '拼写核对：h-e-a-d-i-n-g（直接加 ing，不双写 d，句中全小写）。',
            'mnemonic': 'Before / After 后直跟动词，主动果断变 doing；双元音组合不双写！',
            'turns': [
                '所以第六十四题的答案放回短语里，听一下：',
                'Before heading home.',
                '意思是“在动身回家之前”。再听一遍前半句和主句的完整朗读：',
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers.',
                '中文意思就是：在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋。',
                '记住口诀：时间介词后面直跟动词，主动果断变现在分词；遇到双元音字母组合，直接加后缀绝不双写！',
            ],
            'phraseZh': {
                'Before heading home.': '第 64 题答案：heading（在动身回家之前）',
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers.':
                '在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋。',
            },
        },

        # --- QUESTION 65 ---
        {
            'id': '33_q65_read',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_read',
            'q': 65,
            'tag': '有提示词 · 形容词',
            'activeSteps': [0, 1],
            'sentenceRaw': 'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly ___65___ (cheap) than those found in supermarkets.',
            'sentenceZh': '在动身回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋，而且价格比起超市里的明显 [ ____ ]。',
            'filledMap': {64: 'heading'},
            'hintWord': 'cheap',
            'hintPos': '形容词（adj.）',
            'hintMean': '便宜的、价廉的（单音节形容词）',
            'vocab': [
                ('at prices ...', '以……的价格'),
                ('significantly', '显著地、明显地（修饰比较级表程度！）'),
                ('those found in supermarkets', '超市里能找到的那些（价格）'),
            ],
            'turns': [
                '最后一道压轴题，第六十五题！我们把第六十四题填好，完整听一遍这一长句：',
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly, blank, than those found in supermarkets.',
                '先看懂整句框架：在动身回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋，而且价格比起超市里能找到的，明显是空格这里。',
                '看括号里的提示词：',
                'Cheap.',
                '这是我们初中就学过的单音节形容词，意思是“便宜的”。给形容词，一眼往空格后面扫，惊喜就在眼前！',
            ],
            'phraseZh': {
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly, blank, than those found in supermarkets.':
                '在动身回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋，而且价格比起超市里的明显 [ ____ ]。',
                'Cheap.': 'cheap（形容词）：便宜的',
            },
        },
        {
            'id': '34_q65_solve',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_solve',
            'q': 65,
            'tag': '有提示词 · 形容词',
            'activeSteps': [2],
            'sentenceRaw': 'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly ___65___ (cheap) than those found in supermarkets.',
            'sentenceZh': '在动身回家之前，他们从当地农民那里买来新鲜果蔬装满购物袋，而且价格比起超市里的明显 [ ____ ]。',
            'filledMap': {64: 'heading'},
            'steps': [
                ('抓王牌标志词：空后紧跟 than', '括号给形容词，空格后面直接躺着比较级金牌信号词 than（比……）→ 百分百填比较级！'),
                ('看懂高阶修饰与后置定语', '空前副词 significantly 修饰比较级（便宜得多）；those 指代复数名词 prices，found in supermarkets 作后置定语。'),
                ('核对变形：单音节直接加 er', 'cheap 是单音节形容词，比较级直接加 er → cheaper（切勿画蛇添足写成 more cheap）！'),
            ],
            'stepAnchors': ['第一，抓金牌标志词', '第二，顺手把后半句', '第三，检查变形规则'],
            'trap': '低级失误提醒：cheap 是单音节词，比较级直接加 er 变 cheaper，千万别写成 more cheap，也不要漏掉末尾字母 r！',
            'turns': [
                '这道收官题几乎是白送的满分，但我们顺带把句尾的高级语法结构也一起吃透！',
                '第一，抓金牌标志词！空格后面紧贴着表示“比……”的比较级铁证词。',
                '在高考语法填空里，看到括号给形容词或副词，后面紧跟着比较词，闭眼都能确定考比较级！',
                '第二，顺手把后半句的高阶结构拆干净：空格前面“显著地、明显地”这个副词，正是专门用来修饰比较级表示程度的，意思是“便宜得多”。',
                '后面的指示代词用来替代前文的复数名词“价格”，再配上一个过去分词短语作后置定语，合起来就是“比超市里能找到的价格明显更便宜”。',
                '第三，检查变形规则：这个词是单音节形容词，变比较级直接加上比较级后缀就行，千万别画蛇添足在前面加多余的词！',
            ],
            'phraseZh': {},
        },
        {
            'id': '35_q65_answer',
            'chapter': '第三段精讲（62—65题）',
            'kind': 'q_answer',
            'q': 65,
            'tag': '形容词比较级 · 标志词 than',
            'activeSteps': [3, 4],
            'sentenceRaw': 'Before ___64___ (head) home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly ___65___ (cheap) than those found in supermarkets.',
            'sentenceFilled': 'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly cheaper than those found in supermarkets.',
            'sentenceZh': '在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋，而且价格比超市里的要便宜得多。',
            'filledMap': {64: 'heading', 65: 'cheaper'},
            'answerText': 'cheaper',
            'spellingNote': '拼写核对：c-h-e-a-p-e-r（单音节词直接加 er，句中全小写）。',
            'mnemonic': '形副空后见 than，秒变比较级；单音节直接加 er，空前程度副词锦上添花！',
            'turns': [
                '把第六十五题的比较级答案放回短语里，听一下：',
                'significantly cheaper than those found in supermarkets.',
                '意思是“比超市里能找到的价格明显更便宜”。再听一遍完整原句：',
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly cheaper than those found in supermarkets.',
                '完整中文意思就是：在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋，而且价格比超市里的要便宜得多。',
                '记住口诀：形副后面见比较标志词，秒变比较级；单音节直接加后缀，前面程度副词锦上添花！',
            ],
            'phraseZh': {
                'significantly cheaper than those found in supermarkets.': '第 65 题答案：cheaper（比超市里的价格明显更便宜）',
                'Before heading home, they fill their shopping bags with fresh fruit and vegetables from local farmers, at prices significantly cheaper than those found in supermarkets.':
                '在动身回家之前，他们从当地农民那里买来新鲜的水果和蔬菜装满购物袋，而且价格比超市里的要便宜得多。',
            },
        },

        # =====================================================================
        # CHAPTER 5: 答案汇总与全文精读
        # =====================================================================
        {
            'id': '36_summary',
            'chapter': '答案汇总与全文精读',
            'kind': 'summary',
            'heading': '十题答案总览 · 经典“7+3”高考命题配比',
            'rows': ANSWER_SUMMARY_META,
            'turns': [
                '十道题全部拿下了！现在我们来做一次总复盘，顺便看透高考命题老师的出题密码。',
                '你看整篇十道题，刚好是高考最经典的“七加三”黄金配比：七道有提示词，三道无提示词！',
                '七道有提示词里，动词占了整整四道：五十六题不定式被动、五十九题谓语过去时复数、六十二题句首过去分词作状语、六十四题介词后动名词。',
                '足见“谓语与非谓语”绝对是语法填空的半壁江山！另外还有一道名词复数第六十题，两道形容词变形五十七题和六十五题。',
                '三道无提示词，正好覆盖三大高频虚词：五十八题定冠词、六十一题固定搭配介词、六十三题定语从句关系代词。',
                '交卷前最后复查一遍最容易丢分的拼写和大小写：五十六题不规则过去分词、五十七题形容词变名词、六十题复数拼写变形，以及六十二题句首必须大写！',
            ],
            'phraseZh': {},
        },
        {
            'id': '37_fullread_1',
            'chapter': '答案汇总与全文精读',
            'kind': 'fullread',
            'paraIdx': 0,
            'heading': '全文带答案沉浸精读 · 第一段',
            'turns': [
                '最后，我们把填好全部答案的三段完整短文，跟着地道美音从头到尾沉浸通读一遍，屏幕下方同步对照中文译文，把语感彻底刻进脑子里。先听第一段：',
                FULL_PARAGRAPHS[0]['sentences'][0][0],
                FULL_PARAGRAPHS[0]['sentences'][1][0],
                FULL_PARAGRAPHS[0]['sentences'][2][0],
            ],
            'phraseZh': {s[0]: s[1] for s in FULL_PARAGRAPHS[0]['sentences']},
        },
        {
            'id': '38_fullread_2',
            'chapter': '答案汇总与全文精读',
            'kind': 'fullread',
            'paraIdx': 1,
            'heading': '全文带答案沉浸精读 · 第二段',
            'turns': [
                '接着听第二段，感受大集起源于汉朝的历史脉络：',
                FULL_PARAGRAPHS[1]['sentences'][0][0],
                FULL_PARAGRAPHS[1]['sentences'][1][0],
                FULL_PARAGRAPHS[1]['sentences'][2][0],
            ],
            'phraseZh': {s[0]: s[1] for s in FULL_PARAGRAPHS[1]['sentences']},
        },
        {
            'id': '39_fullread_3',
            'chapter': '答案汇总与全文精读',
            'kind': 'fullread',
            'paraIdx': 2,
            'heading': '全文带答案沉浸精读 · 第三段',
            'turns': [
                '最后听第三段，品味充满烟火气的赶集画面：',
                FULL_PARAGRAPHS[2]['sentences'][0][0],
                FULL_PARAGRAPHS[2]['sentences'][1][0],
                FULL_PARAGRAPHS[2]['sentences'][2][0],
                FULL_PARAGRAPHS[2]['sentences'][3][0],
                FULL_PARAGRAPHS[2]['sentences'][4][0],
                '二零二六年全国新课标一卷语法填空，到这里就全部讲透了。记住先通读、再分有词无词、最后查拼写与大小写，下一篇真题我们继续一起冲满分！',
            ],
            'phraseZh': {s[0]: s[1] for s in FULL_PARAGRAPHS[2]['sentences']},
        },
    ]
    return cues


def turn_lang(text):
    has_en = bool(re.search(r'[A-Za-z]', text))
    has_zh = bool(re.search(r'[\u3400-\u9fff]', text))
    if has_en and has_zh:
        raise ValueError('Mixed Chinese and English inside one TTS turn: ' + text)
    if has_en:
        return 'en'
    if has_zh:
        return 'zh'
    raise ValueError('Turn contains neither Chinese nor English: ' + text)


def validate_lesson():
    """Run exhaustive static checks on verbatim text, official answers, speaker separation, and translations."""
    cues = build_cues()
    # 1. Verify verbatim raw sentences in questions against RAW_PARAGRAPHS
    joined_raw = ' '.join(RAW_PARAGRAPHS)
    seen_q_read, seen_q_solve, seen_q_answer = set(), set(), set()
    zh_turns, en_turns = [], []
    seen_ids = set()

    for c in cues:
        cid = c['id']
        assert cid not in seen_ids, f'Duplicate cue id: {cid}'
        seen_ids.add(cid)
        assert c['chapter'] in CHAPTER_TITLES, f'Unknown chapter: {c["chapter"]}'
        assert c['turns'], f'Empty turns in cue {cid}'

        if c['kind'] == 'q_read':
            seen_q_read.add(c['q'])
            assert c['sentenceRaw'] in joined_raw, f'Non-verbatim sentenceRaw in {cid}: {c["sentenceRaw"]}'
            assert c['sentenceZh'].strip(), f'Missing sentenceZh in {cid}'
        elif c['kind'] == 'q_solve':
            seen_q_solve.add(c['q'])
            assert c['sentenceRaw'] in joined_raw, f'Non-verbatim sentenceRaw in {cid}'
            assert len(c['steps']) == len(c['stepAnchors']) == 3, f'Expected 3 steps/anchors in {cid}'
            full_zh = ''.join(t for t in c['turns'] if isinstance(t, str) and turn_lang(t) == 'zh')
            for anc in c['stepAnchors']:
                assert anc in full_zh, f'Step anchor not found in spoken Chinese ({cid}): {anc}'
        elif c['kind'] == 'q_answer':
            seen_q_answer.add(c['q'])
            assert c['answerText'] == ANSWERS[c['q']], f'Answer mismatch in {cid}: {c["answerText"]} != {ANSWERS[c["q"]]}'
            assert c['sentenceZh'].strip(), f'Missing sentenceZh in {cid}'
        elif c['kind'] == 'method':
            full_zh = ''.join(t for t in c['turns'] if isinstance(t, str) and turn_lang(t) == 'zh')
            for sc in c['stepCards']:
                assert sc['anchor'] in full_zh, f'Method anchor not found in spoken Chinese: {sc["anchor"]}'

        for t in c['turns']:
            if isinstance(t, (int, float)):
                continue
            lang = turn_lang(t)
            if lang == 'zh':
                assert not re.search(r'\d', t), f'Arabic digit in Chinese TTS turn ({cid}): {t}'
                assert 6 <= len(t) <= 75, f'Chinese turn length out of sweet spot ({len(t)} chars in {cid}): {t}'
                zh_turns.append(t)
            else:
                assert t in c['phraseZh'] and c['phraseZh'][t].strip(), f'Missing Chinese translation for English turn ({cid}): {t}'
                en_turns.append(t)

    assert seen_q_read == set(range(56, 66)), f'Missing q_read: {seen_q_read}'
    assert seen_q_solve == set(range(56, 66)), f'Missing q_solve: {seen_q_solve}'
    assert seen_q_answer == set(range(56, 66)), f'Missing q_answer: {seen_q_answer}'

    # 2. Verify FULL_PARAGRAPHS matches RAW_PARAGRAPHS with ANSWERS substituted
    for idx, (raw_p, full_p) in enumerate(zip(RAW_PARAGRAPHS, FULL_PARAGRAPHS, strict=True)):
        expected_filled = re.sub(
            r'___(\d+)___(?:\s*\([^()]*\))?',
            lambda m: ANSWERS[int(m.group(1))].split(' / ')[0],
            raw_p,
        )
        expected_filled = re.sub(r'\s*\([^()]*[\u3400-\u9fff][^()]*\)', '', expected_filled)
        actual_filled = ' '.join(s[0] for s in full_p['sentences'])
        assert actual_filled == expected_filled, (
            f'Full paragraph {idx+1} mismatch!\nEXP: {expected_filled}\nACT: {actual_filled}'
        )

    # 3. Pedagogical gates: '语态' mentioned AT MOST ONCE (in 02_method only), ZERO spoilers in q_read translation!
    per_q_forbidden = {
        56: ('被举办',),
        57: ('频率',),
        60: ('日常的必需品',),
        61: ('换取',),
        62: ('被街头美食', '被吸引'),
        64: ('动身回家',),
        65: ('便宜得多', '更便宜'),
    }
    yutai_hits = []
    for c in cues:
        for t in c['turns']:
            if isinstance(t, str) and '语态' in t:
                yutai_hits.append((c['id'], t))
        if c['kind'] == 'q_read':
            init_trans = c['turns'][2] if len(c['turns']) > 2 and isinstance(c['turns'][2], str) else ''
            for forbidden in per_q_forbidden.get(c['q'], ()):
                assert forbidden not in init_trans, f'Spoiler phrase "{forbidden}" leaked in {c["id"]} translation: {init_trans}'
    assert len(yutai_hits) <= 1 and all(cid == '02_method' for cid, _ in yutai_hits), f'Jargon 语态 leaked: {yutai_hits}'

    uniq_zh = list(dict.fromkeys(zh_turns))
    uniq_en = list(dict.fromkeys(en_turns))
    return {
        'cues': len(cues),
        'zh_turns_total': len(zh_turns),
        'zh_turns_unique': len(uniq_zh),
        'en_turns_total': len(en_turns),
        'en_turns_unique': len(uniq_en),
    }


if __name__ == '__main__':
    stats = validate_lesson()
    print('SCRIPT_VALIDATION_OK:', stats)
