"""Split evidence search and instruction so an oversized answer cannot discard a citation."""
from guide_draft import request_json,record,array,TEXT
import re
def question(prompt,r,errors,k):
    base=record(英文题干=TEXT,中文题型=TEXT,题面短语=TEXT,证据句号={'type':'integer'},原文短语=TEXT)
    data=prompt
    skeleton=request_json(
        '只为指定的雅思阅读题找证据。question 是原卷题号，key 是原书答案，星号表示同组可互换。题干从 paper 找，题面短语逐字摘连续 2 至 5 词，不含题号和空格线。'
        '图题可选原题上的标签。中文题型只写 2 至 8 个汉字。证据句号取 text 的整数编号。原文短语从该句逐字抄录连续 4 至 12 词，不能用省略号。'
        '未提及类找文章涉及同一话题、但缺限定信息的那一句。选择题要看具体选项，不能将答案填回题干。'
        '只给定位结果，禁止在任何字段内解释理由。若找不到就用 0 和空引文，不编造。',
        dict(**data,疑点=errors,上次所用题面短语=(r or {}).get('cue','')),base,k+1,430)
    values=['英文题干','中文题型','题面短语','证据句号','原文短语']
    row={b:skeleton[a].strip() if a!='证据句号' else int(skeleton[a])
         for a,b in zip(values,('stem','kind','cue','n','quote'))}
    if not row['quote'] or not row['cue']:raise ValueError('缺少逐字引用')
    schema=record(中文题意=TEXT,中文推理=TEXT,中文易错点=TEXT,复练问题=TEXT,中文复练解答=TEXT)
    explain=request_json(
        '你为中国学生讲解一道雅思阅读题。对照 text 原文和 paper 试卷，只解释 question，按原卷答案 key 重新推导。* 表示组内可交换，+ 表示要写两项。'
        '核对所给定位，错误时指出问题。五栏均用简体中文，不要全文抄英语。题意说清范围和条件。用 75 至 125 字解释证据、同义替换、推论。'
        '易错点用 40 至 85 字指出原题中真正容易混淆的具体选项或限定词并排除。判断题须区分相反和缺少信息。填空要落实语法、字数、原词。'
        '再改变一个条件或挖空设计一道本题相关小练习，不泄露答案，最后一栏用 30 至 60 字给出练习答案和理由。禁止套话。',
        dict(**data,定位=skeleton),schema,k+1,850)
    row.update(zip(('meaning','infer','trap','task','check'),(explain[t].strip() for t in schema['required']),strict=True))
    return row

def analyse(prev,target,errors,k):
    schema=record(英文主干=TEXT,中文主语分析=TEXT,中文谓语分析=TEXT,中文宾补分析=TEXT)
    first=request_json(
        '只分析 target。prev 仅供理解指代。第一栏用英文写最小主干，保留否定、时态和情态。其他三栏逐项用简体中文讲解，各 35 至 85 个汉字，引用必要的英文词。'
        '明确主语中心词、所有限定谓语的时态语态及从属层级，指出宾语或补语及功能。系表结构、不及物动词没有直接宾语，不能凭空加上宾语。',
        dict(prev=prev,target=target,疑点=errors[:3]),schema,k+1,555)
    row=dict(zip(('core','subject','verb','object'),(first[t].strip() for t in schema['required']),strict=True))
    schema=record(结构分层=dict(array(record(英文原词=TEXT,中文成分=TEXT,中文修饰关系=TEXT)),minItems=2,maxItems=3),
                  中文阅读次序=TEXT,中文误读辨析=TEXT,中文重组示范=TEXT)
    second=request_json(
        '给中国学生讲解 target 的结构。选 2 至 3 处最值得细读的结构，按原句顺序。英文原词必须从 target 连续照抄 2 至 10 词，禁止省略、替换、改写。'
        '其他栏均要求用简体中文。用 20 字以内写成分，用 35 至 65 字解释修饰对象、指代或省略及局部译法。切勿重复整句。'
        '最后三项每项 40 至 75 字，分别讲分层阅读的顺序、一个具体误读及更正理由、按中文语序重组的示范，不要附加例子。',
        dict(prev=prev,target=target,主干=row['core']),schema,k+1,900)
    row['branches']=[dict(en=v['英文原词'],role=v['中文成分'],link=v['中文修饰关系']) for v in second['结构分层']]
    row.update(logic=second['中文阅读次序'],trap=second['中文误读辨析'],rebuild=second['中文重组示范'])
    return row
