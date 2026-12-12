"""CET-4 typesetting using the repository's TEM-8 book-cloth variant."""
from corpus import *
import base64,random,math
TEM=ROOT/'专八/tools'
def style():
    fonts=TEM/'fonts'
    def inline(m):
        path=fonts/m.group(1)
        return 'url(data:font/woff2;base64,'+base64.b64encode(path.read_bytes()).decode()+')'
    c=''.join((fonts/f).read_text() for f in ('eb-garamond-bold.css','lxgwwenkai-bold.css'))
    c=re.sub("""url\\(['"]?(\\./files/[^'")]+)['"]?\\)""",inline,c)
    colors=(TEM/'样式.css').read_text().split(':root{',1)[1].split('}',1)[0]
    v=(TEM/'样式/C_水墨大字.css').read_text().split(':root{',1)[1].split('}',1)[0]
    assert '#1f6fd6' in v and '#2a9142' in v
    return c+':root{'+colors+';'+v+'}'+(HERE/'书卷.css').read_text()
def hills():
    rng=random.Random(114)
    layers=[]
    for n,high in enumerate([134,103,92,67,49]):
        y=[0]*1601
        for j in range(8):
            a=2**j
            size=820//a
            knots=[rng.random() for _ in range(1602//size+3)]
            for i in range(1601):
                t=i%size/size
                y[i]+=(knots[i//size]*(1-t)+knots[i//size+1]*t)*.7*(a**(-.68))
        d='M0 220 '+' '.join(f'L{i} {205-int(high*(y[i]+.12)*(.7+.3*math.cos(i/230+n*.22)))}' for i in range(0,1601,2))+' V220Z'
        layers.append(f'<path opacity="{.15+n*.04}" fill="url(#mount)" d="{d}"/>')
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 220"><defs><linearGradient id="mount" x2="0" y2="100%"><stop stop-color="#35536b"/><stop offset="1" stop-color="#f4eee2"/></linearGradient></defs>'+''.join(layers)+'</svg>'
    return 'url(data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()+')'
