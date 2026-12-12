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
