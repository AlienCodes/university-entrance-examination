"""Match sentence-level teaching notes to the final bilingual edition."""
import csv
import re


def attach_reviews(rows, directory):
    for book in dict.fromkeys(row['book'] for row in rows):
        lessons = [row for row in rows if row['book'] == book]
        with (directory / f'{book}.tsv').open(encoding='utf-8', newline='') as source:
            records = list(csv.reader(source, delimiter='\t', quoting=csv.QUOTE_NONE))
        expected = [(row, f"{row['id']}.{i}.{j}", en) for row in lessons
                    for i,group in enumerate(row['aligned'],1) for j,(en,_) in enumerate(group,1)]
        if len(records) != len(expected):
            raise ValueError(f'第{book}册逐句记录数量与定稿不符')
        for (row,key,en), record in zip(expected,records,strict=True):
            number,code,anchor,role,analysis = record
            if (key != number or not re.fullmatch(r'[012-]{4}', code) or not anchor or anchor not in en
                    or not role.strip() or not analysis.strip()):
                raise ValueError(f'{key} 的逐句评分依据不完整')
            row.setdefault('sentence_reviews', {})[key] = dict(code=code, anchor=anchor, role=role, analysis=analysis)
