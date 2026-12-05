"""Print the bilingual evidence and the teaching notes used on screen, grouped by paragraph."""
from pathlib import Path
from html import escape as h
import json
import shutil
import sys
from playwright.sync_api import sync_playwright
from 详讲编排 import evidence,edition

STYLE = """
@page { size:A4; margin:0; }
* { box-sizing:border-box; } body { margin:0; color:#173934; -webkit-print-color-adjust:exact; print-color-adjust:exact; font:10pt/1.47 "Noto Sans CJK SC",sans-serif; }
section { height:297mm; padding:15mm 18mm 15mm; position:relative; break-after:page; }
section:last-child { break-after:auto; }
header { font-size:9pt; letter-spacing:.05em; color:#45645e; padding-bottom:3mm; border-bottom:1px solid #c7d2c7; }
h1 { margin:5mm 0 1mm; font: bold 22pt "Noto Serif CJK SC",serif; } h2 {font: bold 14.3pt/1.4 "Noto Serif CJK SC",serif; margin:1.7mm 0 3mm;}
p {margin:0;} article { margin-top:5mm; } .card {background:#f6f1e6;padding:2.7mm 3.5mm;border-left:2pt solid #ac6335;}
.model { background:#ebf1e9; border-color:#537768; margin-top:2mm; }
.loc { font-weight:650;font-size:8.2pt;color:#526c63; } .en {font:12.2pt/1.26 "Liberation Serif",serif;color:#1b312e;margin:1mm 0;}
.cn {font-size:9.2pt;line-height:1.36;} .reason {margin:2mm 0 0; line-height:1.52;} .sub {color:#566d64;}
footer {position:absolute;bottom:9mm;left:18mm;right:18mm;border-top:1px solid #d3dcd3;padding-top:1.6mm;font-size:8pt;color:#566e63;}
.group + .group {border-top:1px solid #cbd6ca;padding-top:3mm;margin-top:4mm}
.step {margin:1.4mm 0; padding:1.3mm 3mm; border-left:1px solid #aabbb0; font-size:9pt; line-height:1.28;} .step .en{margin:0 0 .5mm;} .wrapup {margin:6mm 0 0; padding:4mm 5mm; border:1pt solid #d5dccc;}
"""
def bilingual(label,english,chinese,model=False):
    return f'<div class="card {"model" if model else ""}"><div class="loc">{h(label)}</div><p class="en" lang="en">{h(english)}</p><p class="cn">{h(chinese)}</p></div>'

def render(path, timeline=None):
    notes, source = evidence()
    cues, _ = edition()
    examples = [c for c in cues if c['kind']=='evidence']
    points = [c for c in cues if c['kind']=='check']
    counts = next(c['wordCounts'] for c in cues if 'wordCounts' in c)
    times = {}
    if timeline is not None:
        timed = json.loads(timeline.read_text())
        assert [(c['kind'], c['num']) for c in timed] == [(c['kind'], c['num']) for c in cues]
        for c in timed:
            if c['kind'] in ('evidence','example'):
                minutes, seconds = divmod(c['first']//24, 60)
                times[c['num'],c['kind']] = f'{minutes:02d}:{seconds:02d}'
    pages = []

    def page(title, body):
        pages.append(f'<section><header>高考英语　/　读后续写　　　2026 新课标Ⅰ卷</header><h1>{h(title)}</h1>{body}<footer>雪夜被困　·　跟着视频写续写　　　　　　　　　　{len(pages)+1} / 14</footer></section>')

    def explain(label, text):
        return f'<article><h2>{h(label)}</h2><p class="reason">{h(text)}</p></article>'

    body = '<p class="sub">艾米丽原本要去多伦多过圣诞。车滑进雪沟，她只好在车里过夜。丹尼尔和瑞秋在回家的路上发现了她，把她带到咖啡馆。人得到了帮助，车还在原地。接下来怎么办？</p>'
    for index, row in enumerate(notes['overview']):
        if row.get('given'):
            continue
        body += '<article>'+bilingual('原文第4段 · 第1句 · '+('冒号前' if index==0 else '冒号后'),row['quote'],row['zh'])+'</article>'
    body += explain('人怎么走？', '艾米丽要去多伦多陪男友过圣诞节，现在离目的地还有大约一百英里。题目给的第一段开头说，夫妇俩建议她坐火车。下一步就得让她知道车站在哪儿、什么时候有车。')
    body += explain('她走了，车怎么办？', '车还陷在沟里。艾米丽当然放心不下，所以先让她问起车。丹尼尔答应找人把车拖出来，放在自家车库替她保管。三天后她回来取车，亲眼看见车已经可以开走。这时候，读者才知道丹尼尔真的做到了。')
    body += explain('她赶上圣诞节了吗？', '第一段写到她当晚见到男友，原先的心愿有了结果。第二段再写她取车时带来饼干和卡片。这样的安排让读者看到，她一直记得这对夫妇是怎么帮她的。')
    page('先把故事里的三件事想明白',body)

    for i, chapter in enumerate(('第一段','第二段')):
        body = '<p class="sub">题给段首另计。本段续写共 '+str(counts[i])+' 个英语单词。</p>'
        body += bilingual('题给段首',source['开头语'][i],source['开头语译文'][i])
        for c in examples:
            if c['chapter']==chapter:
                number = c['num'] if i==0 else c['num']-6
                body += bilingual(f'范文 · 第{number}句',c['en'],c['zh'],True)
        page(chapter+'完整范文',body)

    grammar = [
        '先写附近有个车站，再写去多伦多的车几点开。中间插入“他们解释说”，读者就知道这条消息是谁告诉她的。对当时的她来说，车还没开，所以这里写的是从过去那个时刻往后看。',
        '车是谁的？是艾米丽的。让她亲口问“我的车怎么办”，读者听见的就是她当时最着急的事。句末的副词交代她问得有多急，问号则把话自然交给了丹尼尔。',
        '看清谁答应帮忙，谁被拖走。答应的人是丹尼尔，代词指的是车。拖车、保管，两个动作都落在同一辆车上。最后几个词说明保管到什么时候：一直到她回来。',
        '前后两个动作的主语都是这对夫妇。他们先开车送她，到了车站又陪她等。句子最后才写火车进站，读者就能感受到夫妇俩一直陪着她。',
        '开头的动作是挥手。读到逗号，马上告诉读者，挥手的人是艾米丽。接着写她几乎忍不住眼泪。“几乎”要留住：她在努力忍住。这样一来，动作和心情就落在了同一个人身上。',
        '开头交代那天晚上，中间写她在多伦多扑进男友怀里，末尾才点明刚好赶上圣诞节。时间、地点和人都清楚了，这一句就能收住第一段。',
        '先写她此刻看见的晴天，再让读者认出这条路。它是先前困住她的那条路，所以写“困住”的部分用过去完成时。主句里的“静静地躺在阳光下”写的是三天后眼前的景象。',
        '先让读者看到车库外这个位置，再揭晓停在那里的正是她的车。末尾补上车的状态：雪清掉了，车可以开了。她眼前的这个结果，接住了丹尼尔先前的承诺。',
        '先写谁把东西递给谁，再交代她递出的是一盒自制饼干和一张卡片。卡片紧挨着后面说明文字的部分，读者一眼就明白引号里是卡片上的话。',
        '瑞秋把帮忙说成一件平常事。后面接她拥抱艾米丽的动作，说话和拥抱的是同一个人。她的语气和动作都很温和，跟初次见面时说话带着暖意的瑞秋接得上。',
        '谁在开车离开？是艾米丽，所以逗号后就写她的名字。她离开时回想起已经发生的两件事：风雪差点毁了圣诞节，两位陌生人又让这个圣诞节变得格外温暖。结尾的“最温暖”说的是这个圣诞节，也说出了她为什么记得它。',
    ]
    transitions = [
        '火车能带她走，车却还留在雪沟里。她下一句问起车，正好是这个时候最自然的反应。',
        '这一问把难题摆到了丹尼尔面前。他下一句答应帮忙，读者知道他是在回答艾米丽。',
        '车暂时有了安排，艾米丽才好放心去车站。真正看到车，还要等到第二段。',
        '火车到了，就要分别。让她上车、隔窗挥手，人物的位置和事情的顺序都接得上。',
        '她已经坐上火车，道别也写完了。接下来把时间推到晚上，交代她最终到了哪里。',
        '人已经到达，车还寄放在夫妇家。第二段题给的“三天后回来取车”正好承接这件事。',
        '写过三天后的天气，把目光移到车库。她回来想看的那辆车，现在到底怎样了？',
        '亲眼看到车安然无恙，她道谢就有了具体缘由。下面可以写她递出了什么。',
        '礼物已经递过去，接下来轮到收礼的人说话。这样对话的顺序就自然了。',
        '双方已经道过谢，也道过别。最后让艾米丽开车离开，收回到她自己的感受。',
        '回看原文：人到了多伦多，车也取回来了，当初差点泡汤的圣诞假期成了难忘的经历。故事在这里可以收笔。',
    ]
    scoring = [
        '情节合理。题给段首提了坐火车，这里补出车站、目的地和发车时间，建议就变成了她真的能走的一条路。',
        '人物反应可信。可以上火车的是人，车还陷在沟里。她这一问，也给了丹尼尔下一句答话的理由。',
        '前后连贯。拖出来、替她保管，一句话解决她眼下的担心，又给三天后取车留下明确的地点。',
        '细节有用。送她、陪她等、一直等到火车进站。读者知道这对夫妇具体为她做了什么。',
        '动作和感情贴在一起。她隔着结霜的车窗挥手，几乎忍不住眼泪。写清谁在挥手、谁快哭了，她的谢意和不舍也就读得出来。',
        '段落收得住。开头她要去多伦多找男友过圣诞，这句写她当晚扑进男友怀里，交代了这趟旅程的结果。',
        '时间清楚。眼前是晴天，先前是让她寸步难行的风雪。写同一条路，读者就能认出她回到了哪里。',
        '先前的承诺有了结果。车就停在车库外，积雪已经清掉，读者能从她眼前看到的东西判断车有人照看。',
        '感谢写得具体。原文里是夫妇俩递给她热饮，现在由她递出饼干和卡片。谁在付出发生了变化，两次相遇也就连上了。',
        '人物前后一致。当初瑞秋说话带着暖意，现在她轻轻带过自己的帮助，又抱了抱艾米丽。读者认得出是同一个人。',
        '结尾接住了开头的担忧。她曾担心旅程被毁，如今最难忘的是两位陌生人给她的温暖。这份感受有前面的行动作依据。',
    ]
    for c, point, language, next_step, score in zip(examples,points,grammar,transitions,scoring,strict=True):
        n=c['num']
        p='第一段' if n<=6 else '第二段'
        label=f'{p}第{n if n<=6 else n-6}句'
        body='' if not times else f'<p class="sub">视频跟读　{times[n,"evidence"]} 原文线索　　　{times[n,"example"]} 范文整句</p>'
        body+='<article>'+bilingual(c['locator'],c['sourceEn'],c['sourceZh'])+'</article>'
        body+=explain(c['heading'],c['logic'])
        body+='<article>'+bilingual('范文原句',c['en'],c['zh'],True)+'</article>'
        body+='<article><h2>用英语一步一步写</h2>'
        for (en,why),meaning in zip(c['parts'],c['gloss'],strict=True):
            body+=f'<div class="step"><div class="en" lang="en">{h(en)}</div><div>{h(meaning)}</div><div class="sub">{h(why)}</div></div>'
        body+='</article>'+explain('这句话为什么写得通',language)+explain('和前后文怎么接',next_step)+explain('这一句好在哪里',score)
        page(label+'　'+point['heading'],body)
    assert len(pages)==14
    html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>雪夜被困 · 逐句写作详解</title><style>'+STYLE+'</style><body>'+''.join(pages)+'</body></html>'
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome') or p.chromium.executable_path,args=['--no-sandbox'])
        page_=b.new_page();page_.set_content(html);page_.emulate_media(media='print')
        page_.evaluate('()=>document.fonts.ready')
        overlap=page_.evaluate("()=>[...document.querySelectorAll('section')].filter(s=>s.querySelector('footer').getBoundingClientRect().top<s.querySelector('footer').previousElementSibling.getBoundingClientRect().bottom+4).map(s=>s.querySelector('h1').innerText)")
        assert not overlap,overlap
        page_.pdf(path=str(path),print_background=True,prefer_css_page_size=True);b.close()

if __name__=='__main__':
    render(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else None)
