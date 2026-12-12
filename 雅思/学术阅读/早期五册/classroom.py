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
