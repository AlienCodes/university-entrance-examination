"""逐篇核验已导出的四份 PDF 和两份 Word。成功返回 0，内容或结构错误返回 1。

python 核验讲义.py --output 成品 --report 核验结果.json
依赖：PyMuPDF、python-docx、Pillow。题目、题图与审校数据取自脚本所在目录。
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from io import BytesIO
from pathlib import Path

import fitz
from docx import Document
from docx.oxml.ns import qn
from PIL import Image


ROOT = Path(__file__).resolve().parent
IDENTITY = re.compile(r'B(\d+)\s*/\s*Test\s*(\d+)\s*/\s*Task\s*(\d+)')
CRITERIA = ('连贯与衔接（CC）', '词汇运用（LR）', '语法多样性与准确性（GRA）')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def normalized(text):
    """保留字、数字、标点及顺序，仅消除排版造成的空白和兼容字形差异。"""
    return re.sub(r'[\s\u00ad\u200b\ufeff]+', '', unicodedata.normalize('NFKC', text))


def image_signature(content):
    with Image.open(BytesIO(content)) as image:
        rgb = image.convert('RGB')
        return (rgb.size, hashlib.sha256(rgb.tobytes()).hexdigest())


def record_issue(report, lesson, field, message):
    report['errors'].append({'lesson': lesson, 'field': field, 'message': message})


class InOrder:
    """在一篇或一个小节中依次寻找内容；一处缺失不掩盖后续错误。"""
    def __init__(self, body, report, lesson):
        self.body = normalized(body)
        self.cursor = 0
        self.report = report
        self.lesson = lesson

    def take(self, field, text):
        expected = normalized(text)
        pos = self.body.find(expected, self.cursor)
        if expected and pos >= 0:
            self.cursor = pos + len(expected)
            return True
        record_issue(self.report, self.lesson, field, f'对应篇章中缺失或顺序错误：{text}')
        return False


def model_text(row, source, body, report, counts):
    seq = InOrder(body, report, row['id'])
    seq.take('原题标题', '英文原题')
    if seq.take('英文原题', source['question']) and seq.take('中译标题', '题目中译'):
        if seq.take('题目中译', row['question_zh']):
            counts['questions'] += 1
    seq.take('范文标题', '英文范文')
    for index, group in enumerate(row['aligned'], 1):
        if seq.take(f'英文范文段{index}', ' '.join(en for en, _ in group)):
            counts['essay_paragraphs'] += 1
    seq.take('字数', f"正文 {row['words']} 词")
    seq.take('对照标题', '逐句英汉对照')
    for i, group in enumerate(row['aligned'], 1):
        seq.take('分段', f'第 {i} 段')
        for j, (en, zh) in enumerate(group, 1):
            label = f'{i}.{j}'
            ok = [seq.take(f'{label} 编号', label), seq.take(f'{label} 英文', en),
                  seq.take(f'{label} 中文', zh)]
            if all(ok):
                counts['aligned_pairs'] += 1


def tutorial_text(row, body, report, counts):
    seq = InOrder(body, report, row['id'])
    for heading, content in zip(('审题与取舍', '全文怎么展开', '一个容易失分的地方'), row['outline'], strict=True):
        seq.take('讲法小节', heading)
        seq.take('讲法内容', content)
    seq.take('句式区', '从原句学写法')
    aligned = [(en, zh) for group in row['aligned'] for en, zh in group]
    for index, pattern in enumerate(row['syntax'], 1):
        match = [zh for en, zh in aligned if pattern['sentence'] == en]
        if not match:
            match = [zh for en, zh in aligned if pattern['sentence'] in en]
        ok = [seq.take('句式编号', f'句式 {index}'), seq.take('原句', pattern['sentence'])]
        if len(match) == 1:
            ok.append(seq.take('原句中译', match[0]))
        else:
            record_issue(report, row['id'], '句式来源', '无法唯一定位句式对应的英汉对照')
            ok.append(False)
        for field, text in (('拆解标题', '主干与修饰'), ('句法拆解', pattern['breakdown']),
                            ('用法标题', '什么时候用'), ('使用场景', pattern['use']),
                            ('仿写标题', '换题仿写'), ('仿写例句', pattern['example']), ('仿写中译', pattern['zh'])):
            ok.append(seq.take(field, text))
        if all(ok):
            counts['syntax_units_with_examples'] += 1


def assessment_text(row, body, report, counts):
    seq = InOrder(body, report, row['id'])
    final = row['final']
    historical = ('英文初稿', '初稿节选', '修订记录', '修订理由', '修订前', '修订后', '修订自查', '评阅轮次', '初稿改到定稿')
    for label in historical:
        if label in seq.body:
            record_issue(report, row['id'], '评分对象', f'篇章含有旧稿评阅内容：{label}')
    paragraphs = [' '.join(en for en, _ in group) for group in row['aligned']]
    digest = hashlib.sha256('\n\n'.join(paragraphs).encode()).hexdigest()
    if digest != final['sha256'] or digest != row['sha256']:
        record_issue(report, row['id'], '定稿身份', '定稿与所评分的文本校验值不同')
    seq.take('题目要求', row['question_zh'])
    seq.take('教学总分标签', '教学评分')
    seq.take('教学总分', f"{sum(c['band'] for c in final['criteria']) / 4:g} / 9")
    seq.take('总评', final['judgement'])
    seq.take('分项小节', '分项依据')
    names = ('任务完成度（TA）' if row['task'] == 1 else '任务回应（TR）', *CRITERIA)
    for name, entry in zip(names, final['criteria'], strict=True):
        locations = [(i,j,en) for i,group in enumerate(row['aligned'],1)
                     for j,(en,_) in enumerate(group,1) if entry['quote'] in en]
        if len(locations) != 1:
            record_issue(report, row['id'], '评分引文来源', '引文未唯一对应一条定稿原句')
            continue
        i, j, sentence = locations[0]
        ok = [seq.take('分项分数', f"{name} {entry['band']} / 9"),
              seq.take('证据段句位置', f'第{i}段第{j}句'),
              seq.take('评分完整原句', sentence), seq.take('评分理由', entry['reason'])]
        if all(ok):
            counts['criteria_with_evidence'] += 1

    seq.take('逐句评析起点','逐句评分记录')
    for i,group in enumerate(row['aligned'],1):
        for j,(en,zh) in enumerate(group,1):
            key = f"{row['id']}.{i}.{j}"
            entry = row['sentence_reviews'][key]
            marks = '　·　'.join(f'{name} {value.replace("-", "—")}' for name,value in
                               zip(('任务','衔接','词汇','语法'),entry['code'],strict=True))
            elements = [('位置',f'第{i}段第{j}句'),('英文定稿',en),('原句中译',zh),
                        ('四项证据强度','证据强度　'+marks),('篇章作用','篇章作用　'+entry['role']),
                        ('表达评析','表达评析　'+entry['analysis'])]
            if all([seq.take(key+' '+field,expected) for field,expected in elements]):
                counts['sentences_with_review'] += 1
                counts['sentence_evidence_marks'] += 4


def check_images(row, source, images, report, counts):
    expected = 1 if row['task'] == 1 else 0
    if len(images) != expected:
        record_issue(report, row['id'], '插图数', f'应有 {expected} 幅，实有 {len(images)} 幅')
        return
    if expected:
        reference = image_signature((ROOT / source['chart']).read_bytes())
        if images[0] == reference:
            counts['matching_charts'] += 1
        else:
            record_issue(report, row['id'], '题图', f"尺寸或解码后的 RGB 像素与 {source['chart']} 不同")


def page_text(page):
    # 独立的页码绘制在正文之后；排除页脚，可连续比对跨页的句子。
    return '\n'.join(b[4] for b in page.get_text('blocks') if b[6] == 0 and not (
        b[1] > page.rect.height * .94 and re.fullmatch(r'\s*\d+\s*/\s*\d+\s*', b[4])))


def pdf_sections(document):
    book = test = None
    starts = []
    for level, title, number in document.get_toc():
        if level == 1:
            match = re.fullmatch(r'第\s*(\d+)\s*册', title)
            book = match[1] if match else None
            test = None
        elif level == 2:
            test = re.fullmatch(r'Test\s+(\d+)', title)[1]
        elif level == 3:
            match = re.fullmatch(r'Task\s+(\d+)\s+(.+)', title)
            if not (book and test and match):
                raise ValueError(f'非法三级书签：{title}')
            starts.append((f'{book}-{test}-{match[1]}', match[2], number - 1))
    return starts


def pdf_content(path, rows, sources, mode, report, counts):
    with fitz.open(path) as pdf:
        starts = pdf_sections(pdf)
        report['page_count'] = len(pdf)
        expected = [r['id'] for r in rows]
        if [s[0] for s in starts] != expected:
            raise ValueError('书签篇目或顺序与审校目录不一致')
        for i, (lesson, title, start) in enumerate(starts):
            stop = starts[i + 1][2] if i + 1 < len(starts) else len(pdf)
            if not (0 <= start < stop <= len(pdf)):
                raise ValueError(f'{lesson} 书签页界无效：{start + 1}–{stop}')
            row = rows[i]
            if normalized(title) != normalized(row['title']):
                record_issue(report, lesson, '书签标题', title)
            pages = list(pdf.pages(start, stop))
            first_text = pages[0].get_text()
            identity = IDENTITY.search(first_text)
            if not identity or '-'.join(identity.groups()) != lesson or normalized(title) not in normalized(first_text):
                record_issue(report, lesson, '书签目标', '篇章首页身份或标题与书签不一致')
            text = '\n'.join(page_text(page) for page in pages)
            if mode == 'model':
                model_text(row, sources[lesson], text, report, counts)
                images = []
                for page in pages:
                    for image in page.get_image_info(xrefs=True):
                        images.append(image_signature(pdf.extract_image(image['xref'])['image']))
                check_images(row, sources[lesson], images, report, counts)
            elif mode == 'guide':
                tutorial_text(row, text, report, counts)
            else:
                assessment_text(row, text, report, counts)
            report['sections'][lesson] = {'first_page': start + 1, 'last_page': stop}
            counts['lessons'] += 1


def word_content(path, rows, sources, report, counts):
    doc = Document(path)
    sections = {}
    current = None
    for para in doc.paragraphs:
        if para.style.name == 'Heading 1':
            match = IDENTITY.match(para.text)
            if not match:
                raise ValueError(f'无效的 Word 篇章标题：{para.text}')
            current = '-'.join(match.groups())
            if current in sections:
                raise ValueError(f'Word 篇章重复：{current}')
            sections[current] = {'texts': [], 'images': []}
        if current:
            sections[current]['texts'].append(para.text)
            for blip in para._p.xpath('.//a:blip'):
                rel = blip.get(qn('r:embed'))
                sections[current]['images'].append(image_signature(doc.part.related_parts[rel].blob))
    if list(sections) != [r['id'] for r in rows]:
        raise ValueError('Word 篇章或顺序与审校目录不一致')
    if len(doc.inline_shapes) != sum(1 for row in rows if row['task'] == 1):
        record_issue(report, '', 'Word 全文插图', f'在正文中找到 {len(doc.inline_shapes)} 幅图')
    for row in rows:
        lesson = row['id']
        content = sections[lesson]
        if normalized(row['title']) not in normalized(content['texts'][0]):
            record_issue(report, lesson, 'Word 篇名', content['texts'][0])
        model_text(row, sources[lesson], '\n'.join(content['texts']), report, counts)
        check_images(row, sources[lesson], content['images'], report, counts)
        report['sections'][lesson] = {'image_count': len(content['images'])}
        counts['lessons'] += 1


def run(output):
    sources = {f"{r['book']}-{r['test']}-{r['task']}": r for r in read_json(ROOT / '原题索引.json')}
    rows = [r for book in range(21, 9, -1) for r in read_json(ROOT / '审校数据' / f'{book}.json')]
    if len(rows) != 96 or [r['id'] for r in rows] != list(sources):
        raise ValueError('审校数据与原题索引必须含有相同的96篇，并按纸本次序排列')
    if any(len(r['syntax']) != 2 or len(r['final']['criteria']) != 4 for r in rows):
        raise ValueError('每篇应有两个句式单元及四个评分项')
    from sentence_reviews import attach_reviews
    attach_reviews(rows, ROOT / '逐句评析')
    files = []
    for lo, hi in [(14, 21), (10, 13)]:
        group = [r for r in rows if lo <= r['book'] <= hi]
        stem = f'Cambridge-IELTS-Academic-{hi}-{lo}-Writing'
        files.extend([(stem + '.pdf', 'model', group), (stem + '.docx', 'word', group)])
    files.extend([('IELTS-Writing-Commentary.pdf', 'guide', rows), ('IELTS-Writing-Assessment.pdf', 'scores', rows)])
    result = {'ok': True, 'files': {}, 'verified_totals': {}}
    mode_totals = {}
    for filename, mode, group in files:
        path = output / filename
        entry = {'sections': {}, 'errors': []}
        result['files'][filename] = entry
        counts = Counter()
        try:
            entry['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
            if mode == 'word':
                word_content(path, group, sources, entry, counts)
            else:
                pdf_content(path, group, sources, mode, entry, counts)
        except Exception as exc:
            record_issue(entry, '', '文件或结构', f'{type(exc).__name__}: {exc}')
        entry['verified'] = dict(counts)
        entry['ok'] = not entry['errors']
        result['ok'] &= entry['ok']
        mode_totals.setdefault(mode, Counter()).update(counts)
    result['verified_totals'] = {mode: dict(counts) for mode, counts in mode_totals.items()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='六个成品所在目录')
    parser.add_argument('--report', type=Path, required=True, help='独立核验 JSON 的保存路径')
    args = parser.parse_args()
    try:
        result = run(args.output)
    except Exception as exc:
        result = {'ok': False, 'error': f'{type(exc).__name__}: {exc}'}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"{'通过' if result['ok'] else '未通过'}，详见 {args.report}")
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
