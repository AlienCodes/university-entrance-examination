"""Read the Snow Night lesson from the Markdown delivered with its video."""
import re
from collections.abc import Mapping


SECTION = re.compile(r'^##[ \t]+([^\n]+)$', re.MULTILINE)
PARAGRAPH = re.compile(r'第([一二12])段')
SENTENCE = re.compile(r'第([一二12])段\s*·\s*第([1-9][0-9]*)句\s+(.+)')
SOURCE = re.compile(
    r'^(题给第[一二12]段段首|原文第[一二三四五六七八九十0-9]+段\s*·\s*'
    r'第[一二三四五六七八九十0-9]+句(?:\s*·\s*节选)?)\s+(.+)$'
)
VOICE = re.compile(r'^\*\*Aiden\*\*\s+(.+)$', re.DOTALL)
ITALIC = re.compile(r'^\*([^*]+)\*$', re.DOTALL)
HAN = re.compile(r'[\u3400-\u9fff]')
PART_NUMBERS = {'一': 1, '二': 2, '1': 1, '2': 2}


def _translation(en, provided, approved):
    if provided and HAN.search(provided):
        return provided.strip()
    if not provided and approved and en in approved:
        candidate = approved[en]
        if isinstance(candidate, str) and HAN.search(candidate):
            return candidate.strip()
    raise ValueError(f'雪夜稿缺少可核对的中译：{en}')


def _quote(block, approved):
    lines = block.splitlines()
    if not all(line.lstrip().startswith('>') for line in lines):
        raise ValueError(f'雪夜稿缺少题给开头或原文引句：{block[:35]}')
    content = [line.lstrip()[1:].strip() for line in lines]
    content = [line for line in content if line]
    match = SOURCE.fullmatch(content[0]) if content else None
    if not match:
        raise ValueError(f'雪夜稿中的引句缺少原有定位或英文：{block[:35]}')
    label, en = match.groups()
    zh = ''.join(content[1:])
    return label, en, _translation(en, zh, approved)


def _voice_groups(blocks, approved):
    """Keep teacher commentary in the gaps between the successive English takes."""
    lead, takes = [], []
    index = 0
    while index < len(blocks):
        block = blocks[index]
        voice = VOICE.fullmatch(block)
        if not voice:
            if block.startswith(('*', '>')):
                raise ValueError(f'未归属的雪夜稿引句或字幕：{block[:35]}')
            (takes[-1]['after'] if takes else lead).append(block)
            index += 1
            continue
        en = voice[1].strip()
        subtitle = ITALIC.fullmatch(blocks[index + 1]) if index + 1 < len(blocks) else None
        zh = _translation(en, subtitle[1] if subtitle else '', approved)
        takes.append(dict(en=en, zh=zh, after=[]))
        index += 2 if subtitle else 1
    if not lead or not takes:
        raise ValueError('雪夜稿的一节缺少构思讲解或英文整句')
    return '\n'.join(lead), takes


def _row(blocks, part, number, question, approved):
    label, source_en, source_zh = _quote(blocks[0], approved)
    why, takes = _voice_groups(blocks[1:], approved)
    model, *phrases = takes
    # The final teacher paragraph closes this sentence. Everything before it stays
    # with its original English take, including the lead-in to the next expression.
    if not takes[-1]['after']:
        raise ValueError(f'雪夜稿第{part}段第{number}句缺少句后讲解')
    credit = takes[-1]['after'].pop()
    expressions = []
    for phrase in phrases:
        expression = dict(en=phrase['en'], zh=phrase['zh'])
        if phrase['after']:
            expression['note'] = '\n'.join(phrase['after'])
        expressions.append(expression)
    return dict(paragraph=part, number=number, question=question, source=label,
                source_en=source_en, source_zh=source_zh, why=why,
                en=model['en'], zh=model['zh'], craft='\n'.join(model['after']),
                expressions=expressions, credit=credit)


def snow_content(markdown: str, translations: Mapping[str, str] | None = None) -> dict:
    """Parse the released x01 manuscript. Optional approved translations use exact English keys."""
    manuscript = markdown.lstrip('\ufeff').replace('\r\n', '\n')
    title = re.search(r'^#\s+(.+)$', manuscript, re.MULTILINE)
    if not title:
        raise ValueError('雪夜稿缺少标题')
    starts, rows, overview, ending = [], [], [], []
    headings = list(SECTION.finditer(manuscript))
    for index, heading in enumerate(headings):
        name = heading[1].strip()
        stop = headings[index + 1].start() if index + 1 < len(headings) else len(manuscript)
        body = manuscript[heading.end():stop].strip()
        if not body:
            raise ValueError(f'雪夜稿章节缺少内容：{name}')
        blocks = re.split(r'\n[ \t]*\n+', body)
        if name == '落笔之前':
            # The recorded navigation precedes this sentence; start the handout at the recap.
            first = next((i for i, block in enumerate(blocks)
                          if block.startswith('我们先把故事串起来')), None)
            if first is None:
                first = blocks.index('好，我们现在开始。') + 1 if '好，我们现在开始。' in blocks else 0
            overview = blocks[first:]
        elif name == '收笔自查':
            ending = blocks
        elif match := PARAGRAPH.fullmatch(name):
            part = PART_NUMBERS[match[1]]
            if part != len(starts) + 1:
                raise ValueError(f'雪夜稿段首顺序有误：{name}')
            label, en, zh = _quote(blocks[0], translations)
            if not re.fullmatch(r'题给第[' + ('一1' if part == 1 else '二2') + r']段段首', label):
                raise ValueError(f'雪夜稿段首引文与标题不符：{name}')
            starts.append(dict(en=en, zh=zh, lead='\n'.join(blocks[1:])))
        elif match := SENTENCE.fullmatch(name):
            part = PART_NUMBERS[match[1]]
            number = int(match[2])
            expected = 1 + sum(row['paragraph'] == part for row in rows)
            if part != len(starts) or number != expected:
                raise ValueError(f'雪夜稿逐句编号不连续：{name}')
            rows.append(_row(blocks, part, number, match[3].strip(), translations))
        else:
            raise ValueError(f'无法识别雪夜稿章节：{name}')
    if not overview or not ending or len(starts) != 2 or {r['paragraph'] for r in rows} != {1, 2}:
        raise ValueError('雪夜稿不完整，需要落笔之前、两段段首及逐句讲解、收笔自查')
    questions = re.findall(r'[^。！？：\n]+？', '\n'.join(overview))
    problems = [question.strip() for question in questions] or [rows[0]['question']]
    paragraphs = []
    for part, start in enumerate(starts, 1):
        group = [start] + [r for r in rows if r['paragraph'] == part]
        paragraphs.append(dict(en=' '.join(item['en'] for item in group),
                               zh=''.join(item['zh'] for item in group)))
    return dict(title=title[1].strip().removesuffix(' · 中文讲解逐字稿'),
                overview='\n'.join(overview), problems=problems, starts=starts,
                rows=rows, paragraphs=paragraphs, ending=ending)
