FILES = ('01 视频同款精读.pdf', '02 分步写作讲义.pdf', '03 逐句语法分析.pdf', '04 范文评分报告.pdf')
PLANNING_FILE = '05 构思步骤讲义.pdf'
EDITION_FILES = (*FILES, PLANNING_FILE)
BOOKS = tuple(range(21, 9, -1))


def tests(book):
    return range(5, 9) if book == 12 else range(1, 5)


def student_folder(row):
    genre = {1: '小作文', 2: '大作文'}[row['task']]
    return f"{row['book']}-{row['test']} {genre}"


def book_ids(book):
    return {f'{book}-{t}-{k}':student_folder(dict(book=book,test=t,task=k)) for t in tests(book) for k in (1,2)}
