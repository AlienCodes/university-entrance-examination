"""Align the complete original exam passage and its two prompts with the existing Chinese reading."""

from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata


HERE = Path(__file__).resolve().parent

# The bilingual reading supplies sentence/paragraph boundaries and translations.
# At these locations its English is an editorial paraphrase or adds a vocabulary gloss.
# Restore the exam wording before checking the entire passage in reading order.
WORDING = {
    'x06': {'3.4': [('about what others', 'about how others')]},
    'x11': {
        '2.1': [('To match his record', 'To balance his record')],
        '3.1': [('I need an A', 'I needed an A')],
        '3.6': [('class is over', 'class ended')],
        '4.7': [('unprecedented (前所未有的)', 'unprecedented')],
        '4.10': [('unable to contain', 'hard to contain')],
    },
    'x12': {
        '2.3': [('lobby, pressed', 'lobby, and pressed')],
        '3.1': [('went down faster and faster', 'fell down increasingly fast')],
    },
    'x13': {'2.4': [('what had happened the day before', 'what happened yesterday')]},
    'x16': {'1.4': [('attic (阁楼)', 'attic')]},
    'x20': {
        '1.2': [('beak (喙)', 'beak'), ('budgie (虎皮鹦鹉)', 'budgie')],
        '9.1': [('wheedled (哄骗)', 'wheedled')],
    },
    'x24': {'2.2': [('body, but I also', 'body. I also')]},
}

# Corrections to the *exam-bank scan*, each anchored to its own local context.
SCAN_ERRORS = {
    'x11': [('as T pursued', 'as I pursued'), ('“T needed an A', '“I needed an A')],
    'x17': [('had tally given up', 'had totally given up')],
    'x20': [('beak of her budgie’s.', 'beak of her budgie.'), ('“Tm Mrs Dodds', '“I’m Mrs Dodds')],
    'x24': [("couldn’t cat or sleep", "couldn’t eat or sleep"), ('finishing the course with case', 'finishing the course with ease')],
}

TRANSLATIONS = {
    ('x11', '3.5'): '时间一分一秒过去，同学们陆续答完试卷离开，教室很快就空了下来，只剩我一个人。',
    ('x11', '4.10'): '看着他那副悠闲的样子，我哭了，心里的嫉妒和难过几乎压不住。',
    ('x12', '3.1'): '电梯向下坠去，速度越来越快。',
}


@lru_cache(maxsize=1)
def _verified_quotes():
    return json.loads((HERE / '原题引句.json').read_text(encoding='utf-8'))


def _replace(text, pairs, label):
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError(f'{label}: 已核文本发生变化，未找到唯一的 {old!r}')
        text = text.replace(old, new, 1)
    return text


def _tokens(text):
    # Keep English words, accents, all digits and the Chinese glosses actually printed in the paper.
    return re.findall(r'[^\W_]+', unicodedata.normalize('NFKC', text).casefold())


def _assert_same_words(rendered, source, label):
    left, right = _tokens(rendered), _tokens(source)
    if left != right:
        pos = next((i for i, pair in enumerate(zip(left, right)) if pair[0] != pair[1]), min(len(left), len(right)))
        raise ValueError(f'{label}: 原文和双语材料在第{pos+1}个词不一致：{left[pos:pos+5]} / {right[pos:pos+5]}')


def _chinese(text, pid):
    if not isinstance(text, str) or not re.search('[\u3400-\u9fff]', text):
        raise ValueError(f'{pid}: 原文或给定起句缺少中文译文')
    return text.strip().replace('雷切尔', '瑞秋') if pid == 'x01' else text.strip()



def _sentence_groups(english, chinese, label):
    # Keep a multi-sentence direct quotation and its attribution together so a
    # worksheet never presents an unclosed fragment such as “Lara, class ended.
    groups, pending_en, pending_zh = [], [], []
    depth = 0
    for en, zh in zip(english, chinese, strict=True):
        pending_en.append(en)
        pending_zh.append(zh)
        depth += en.count('“') - en.count('”')
        if depth < 0:
            raise ValueError(f'{label}: 英文引号未配对')
        if not depth:
            groups.append(dict(en=' '.join(pending_en), zh=''.join(pending_zh)))
            pending_en.clear()
            pending_zh.clear()
    if depth:
        raise ValueError(f'{label}: 段末有未完成的引语')
    return groups


def _instructions(pid, paper):
    def tidy(line):
        line = unicodedata.normalize('NFKC', line)
        line = re.sub(r'\s+', '', line)
        line = re.sub(r'^注意[:;；：]?', '', line)
        line = re.sub(r'^(?:\(\d+\)|\d+[.、,，])', '', line)
        return line.replace(',', '，').strip('。，,；;:：')

    heading = tidy(paper['说明']).replace('续写两朋', '续写两段').replace('阅读下而材料', '阅读下面材料')
    notes = []
    for raw in paper['注意']:
        line = tidy(raw).replace('结部分分为两段', '续写部分分为两段')
        if pid == 'x20' and line == '续写词数应为150A':
            line = '续写词数应为150词'
        if line:
            notes.append(line)
    return '\n'.join(line + '。' for line in [heading, *notes] if line)



def paper_content(pid, paper, bilingual):
    """Return original semantic paragraphs and two source-ordered bilingual prompt pairs.

    The final two bilingual groups are the exam's given beginnings. All earlier
    groups belong to the original passage, including a printed standalone title.
    Every checked Chinese sentence is included exactly once in its paragraph.
    """
    if pid != bilingual['id'] or pid != f"x{paper['编号']:02d}":
        raise ValueError(f'{pid}: 原题编号与双语材料不符')
    groups = bilingual['paras']
    if len(groups) <= 2 or len(paper['开头语']) != 2 or not all(groups):
        raise ValueError(f'{pid}: 原文段落或两段给定开头不完整')
    references = _verified_quotes().get(pid, {})
    fixes = WORDING.get(pid, {})
    paragraphs = []
    visited = set()
    for p, group in enumerate(groups[:-2], 1):
        en, zh = [], []
        for i, row in enumerate(group, 1):
            address = f'{p}.{i}'
            visited.add(address)
            english = references.get(address, row['en'])
            en.append(_replace(english, fixes.get(address, ()), f'{pid}/{address}'))
            chinese = TRANSLATIONS.get((pid, address), row['zh'])
            zh.append(_chinese(chinese, pid))
        paragraph = dict(en=' '.join(en), zh=''.join(zh), sentences=_sentence_groups(en, zh, f'{pid}/{p}'))
        if pid == 'x24' and p == 1 and paragraph['en'] == 'A Run to Remember':
            paragraph['is_heading'] = True
        paragraphs.append(paragraph)
    if not (set(references) | set(fixes)) <= visited:
        raise ValueError(f'{pid}: 存在没有对应位置的原题校订')
    original = ' '.join(paper['原文']).replace("'", "’")
    original = _replace(original, SCAN_ERRORS.get(pid, ()), pid)
    _assert_same_words(' '.join(para['en'] for para in paragraphs), original, pid)

    starts = []
    for i, (prompt, group) in enumerate(zip(paper['开头语'], groups[-2:], strict=True), 1):
        _assert_same_words(' '.join(row['en'] for row in group), prompt, f'{pid}/段首{i}')
        starts.append(dict(en=prompt.strip(), zh=''.join(_chinese(row['zh'], pid) for row in group)))
    synopsis = bilingual['summary'].partition('续写两段的开头语分别是')[0]
    return dict(paragraphs=paragraphs, starts=starts, summary=_chinese(synopsis, pid),
                instructions=_instructions(pid, paper))
