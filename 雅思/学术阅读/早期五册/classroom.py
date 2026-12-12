"""Keep checked teaching notes independent of generator output."""
from paper import B
import re
def amendments(pid):
    text=(B/'补全句法.txt').read_text()
    result={}
    for part in re.split(r'\n\s*\n',text.strip()):
        hdr,core,subject,verb,obj,*rest=[k for k in part.splitlines() if not k.startswith('#')]
        code,n=hdr.split()
        if code!=pid:continue
        *chunks,logic,trap,rebuild,example,translation=rest
        assert n not in result and len(chunks)==3
        result[n]=dict(core=core,subject=subject,verb=verb,object=obj,
            branches=[dict(zip(('en','role','link'),s.split('|'),strict=True)) for s in chunks],
            logic=logic,trap=trap,rebuild=rebuild,example=example,translation=translation,editor='人工精讲')
    return result

def fixed_questions(pid):
    if pid in ('C5T2P2','C1T2P2','C5T4P2','C2T2P1','C3T2P3','C3T1P3','C4T1P1','C3T3P3','C5T3P1','C3T1P2','C4T2P1','C4T3P1'):
        checked=_earlier(pid) if pid in ('C3T2P3','C5T3P1','C2T2P1') else {}
        import json
        paper=json.loads((B/'题本'/(pid+'.json')).read_text())
        selected=False
        for line in (B/'核对题证.txt').read_text().splitlines():
            if not line:continue
            if '|' not in line:
                selected=(line==pid);continue
            if not selected:continue
            i,kind,n,quote,cue,stem,meaning,infer,trap,task,check=line.split('|')
            refs=list(map(int,n.split(',')))
            assert i not in checked
            checked[i]=dict(stem=stem,kind=kind,n=refs[0],quote=quote,cue=cue,key=paper['answers'][i],meaning=meaning,infer=infer,trap=trap,task=task,check=check,editor='人工精讲',refs=refs)
        if pid in ('C1T2P2','C5T4P2','C2T2P1','C3T2P3'):assert set(checked)==set(paper['answers'])
        return checked
    return _earlier(pid)

def _earlier(pid):
    if pid=='C3T2P3':
        return {
         '29':dict(stem='It would be a good idea to specify the role definitions of soldiers more clearly.',
            kind='作者观点判断',n=18,quote='a very precise role definition',cue='more clearly',key='NOT GIVEN',
            meaning='题干询问作者是否主张把士兵的角色规定得更清楚。先把这一建议与作者对现状的描述分开。',
            infer='第 18 句用臂章、肩章说明身份标志已经能精确界定角色。第 27 句说身份发生重大变化时需要明显的标志。两句都没有评价现有的角色界定是否还应更清楚，因此无法判断作者对这个建议的态度。',
            trap='已有明确界定不等于作者反对进一步明确，不能据此选 NO。举出身份标志的例子同样不能推出作者赞成这项建议。',
            task='如果改问作者是否举出过用服饰辨别角色的例子，答案是什么？',check='YES。第 17 至 20 句直接谈到了制服及其他服饰。',editor='人工精讲',refs=[18,27]),
         '34':dict(stem='It is a good idea to remove role ambiguity.',kind='作者观点判断',n=36,quote='the ability to shape one’s own role',cue='remove role ambiguity',key='NO',
            meaning='题干把消除角色模糊概括成一件好事，问作者是否认可这一笼统判断。要把第 35 句的问题和第 36 句的回答连起来读。',
            infer='作者问这种模糊是否不好，随即回答“不一定”。他指出塑造自己角色的能力是许多人想要的自由。留有一定空间可以保留这种自由，因此按原卷选 NO。作者也承认模糊可能带来压力，两层意思要同时保留。',
            trap='后半句的 may lead to 表示可能带来压力。只看压力就推断应消除一切模糊，会漏掉前半句保留的自由。',
            task='作者是否认为角色模糊可能带来压力？',check='YES。第 36 句后半句明确说有这种可能。',editor='人工精讲',refs=[36,35]),
         '35':dict(stem='Job descriptions eliminate role ambiguity for managers.',kind='作者观点判断',n=37,quote='they lessen this role ambiguity',cue='eliminate role ambiguity',key='NO',
            meaning='题干的 eliminate 是彻底消除。需要核对职位说明能起多大作用，尤其要看作者对管理岗位的限定。',
            infer='第 37 句的 lessen 只说能减少角色模糊。第 39 句指出，中高层管理岗位的说明很少涉及那些更微妙、非正式的期望。第 40 句甚至说这会加深角色不明确的感觉。因此题干的消除与原文不符。',
            trap='不能因为职位说明有好处就选 YES。题目把程度由减少推进到完全消除，后文又专门解释了管理者仍然会有哪些疑惑。',
            task='若题干只说职位说明有助于减少角色模糊，应如何判断？',check='YES。第 37 句给出了这个一般性的作用。',editor='人工精讲',refs=[37,39,40]),
         '39':dict(stem='The parents of students in a school are part of the headmaster’s ...',kind='句子填空',n=6,quote='more than trivial interactions',cue='parents of students',key='role set',
            meaning='要给学生家长和校长之间的关系归类。校长是观察中心，家长是与校长有实际交往的人。',
            infer='第 4 句给与当事人交往的这群人命名，第 6 句再限定交往要有实质内容。把校长代入当事人的位置，学生家长就属于这个群体。按一至两个词的要求，照抄第 4 句中的 role set。',
            trap='role sign 用来显示身份，指制服、场所等标志。此处家长是与校长发生联系的人，不能填表示身份标志的短语。',
            task='如果改问校长借办公室的陈设显示身份，应填哪个词组？',check='role sign。第 30 句说办公室的标牌和家具可以显示角色。',editor='人工精讲',refs=[6,4,30]),
         '40':dict(stem='This text is taken from',kind='文章出处选择',n=22,quote='Without role signs',cue='importance of role signs',key='C',
            meaning='整篇主要在讨论什么问题？把定义、生活中的例子和对利弊的评价串起来，再判断哪一种来源能解释全部内容。',
            infer='第 21 至 22 句衡量淡化服饰标志的影响，第 27 至 31 句转向婚姻仪式和办公环境，第 43 句回到角色标志不清造成的误解。原卷第 156 页给出 C。critical 在此侧重分析和评判，并非只说坏处。',
            trap='B 有迷惑性，文中确有管理者的例子，但还讨论家庭、社交和婚姻。A 比 B 的范围更窄，也没有面向新经理的操作步骤。D 所说的角色变化只占其中一部分。不能靠单个词判断出处。',
            task='第 21 句提到哪两方面的影响？',check='它既提到可能体现民主，也提到有些人会很不安，这正体现了对角色标志作用的权衡。',editor='人工精讲',refs=[22,21,27,31,43])}
    if pid=='C2T2P1':
        return {
         '6':dict(stem='Teams of employees were selected from different hotel departments to participate in a ... exercise.',kind='摘要填空',n=26,quote='a process of ‘benchmarking’',cue='participate in',key='benchmarking',
            meaning='题干问的是不同部门的员工组队参加哪一种活动。a 和 exercise 已经给出，空格要说明活动名称。',
            infer='第 26 句先给出这项工作的名称 benchmarking。第 27 句随即解释，不同部门的员工按照多项标准比较多种服务流程。这正是题干所说的跨部门活动，所以只需填 benchmarking，即对标分析。',
            trap='service delivery 是下一空所问的比较对象，不能当作活动的名称。不要把原文中的 process 一并抄入，题干已有 exercise。',
            task='第 27 句中哪一个动词最能说明这项活动的做法？',check='compare，意为比较。先明确比较的动作，再区分活动名称和比较对象。',editor='人工精讲',refs=[26,27]),
         '12':dict(stem='Wherever possible ... suggestions are implemented within 48 hours.',kind='摘要填空',n=38,quote='Employee feedback is reviewed daily',cue='within 48 hours',key='staff',
            meaning='空格修饰 suggestions，问的是谁的建议。时间限定 48 hours 可以定位到第 38 句，但答案用词还要回看题干和前文。',
            infer='第 36 至 38 句谈员工自己的建议，第 38 句先写员工反馈每天都有人审阅。第 34 句用 staff 称呼员工，摘要上一句也把 customers 与 staff 并列。原卷答案采用 staff，填回后是 staff suggestions。',
            trap='顾客的意见也会被记录，但原文没有承诺把每条顾客意见都在 48 小时内落实。Wherever possible 同样限定了可行性。',
            task='无法实施员工建议时，酒店还需要做什么？',check='给出不予实施的正当理由。第 38 句的 or 引出这种情况。',editor='人工精讲',refs=[38,36,34]),
         '13':dict(stem='Other suggestions are investigated for their feasibility for a period of up to ...',kind='摘要填空',n=39,quote='has 30 days',cue='for their feasibility',key='30 days',
            meaning='题干问需要进一步研究的建议最多要用多少时间。up to 已表达上限，答案只填数字和时间单位。',
            infer='第 39 句先说明条件，建议需要分析或收集数据。接着给出团队处理问题并提出建议的时限。has 30 days 对应 for a period of up to，故照抄 30 days，保留复数词尾。',
            trap='第 38 句的 48 hours 是可行时落实建议的时限。这里问的是需要调查分析的另一类建议，不能把两种处理程序混为一谈。',
            task='题干中的上限意味着每次分析都必须花满 30 天吗？',check='没有这个意思。可以提前完成，30 天是允许使用的时间。',editor='人工精讲',refs=[39,38])}
    if pid!='C5T3P1':return {}
    return {'10':dict(stem="was designed to improve pre-schoolers' educational development",
        kind='项目分类',n=15,quote='was supposed to help the children of poorer families succeed in school',
        cue='was designed to improve',key='C',
        meaning='要判断两个项目最初想改善什么。题干中的 was designed to 问设计目的，不能只比较实施后的效果。',
        infer='第 15 句说 Headstart 从三岁开始，目标是帮助贫困家庭的孩子在学校取得成功。第 22、23 句说 Missouri 把父母视为孩子最初的老师，让儿童获得尽可能好的起点。第 27 句又写到促进智力和语言发展。两者都希望改善学龄前儿童的教育发展，因此选 C。',
        trap='A 和 B 各漏了一个项目。第 16 句的 disappointing 说的是效果，不能据此抹去 Headstart 的初衷。第 26 句说明家访是 Missouri 的做法，并非两者共有的做法。D 也与两边的目标冲突。',
        task='把题干换成“让家长直接参与项目”，在原来的四项中应选哪一项？写出两个项目各自的证据。',
        check='选 B。第 20 句明说 Headstart 没有让家长参与。第 26 句中，Missouri 的教育人员上门与家长和孩子一起工作。',
        editor='人工精讲',refs=[15,22,23,27])}
