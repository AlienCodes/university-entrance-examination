"""Build the sentence-by-sentence writing examples against the edition used in the videos."""
import collections
import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parents[3] / "video-template-notes/雅思/学术写作/精读视频/定稿精读/逐句稿"
AUDIT = ROOT.parent / "范文/双语修订/审校数据"
OUTPUT = ROOT / "句式示例"
OUTPUT.mkdir(exist_ok=True)
docs = {p.stem: json.loads(p.read_text()) for p in sorted(SOURCE.glob("*.json"))}
audit = {d["id"]: d for p in sorted(AUDIT.glob("*.json")) for d in json.loads(p.read_text())}

def write(docid, paragraphs):
    payload = json.dumps({"id": docid, "paragraphs": paragraphs}, ensure_ascii=False, indent=2) + "\n"
    out = OUTPUT / (docid + ".json")
    if not out.exists() or out.read_text() != payload:
        temp = out.with_suffix(".pending")
        temp.write_text(payload)
        os.replace(temp, out)

sample = """be divided among + 多个去向|要说明一个总量如何分配，先把总量放在主语位置，再用 among 引出各个去向。原句用 how 把分配情况放进 show 的宾语从句。|The annual budget is divided among the library, the theatre and the arts centre.|年度预算分配给图书馆、剧院和艺术中心。
A …, while B … 并列对照|用两个完整分句分别交代两项指标的首位类别。while 在这里读作“而”，前后都要写清哪一项在什么指标上领先。|Buses carry the most passengers, while vans make the largest number of deliveries.|公共汽车载客最多，而货车完成的配送次数最多。
名词 + whose + 名词 + 谓语|先点明类别，再用 whose 把比较落到该类别的一个属性上。这里实际比较的是供暖在两图中的份额。|Cycling was the only activity whose popularity rose in every age group.|骑自行车是唯一一项在所有年龄组中受欢迎程度都上升的活动。
两个百分比, a difference of … percentage points|先交代两个占比，再把相减所得的差写在逗号后。42% 减去 15% 得到 27 个百分点，差值的单位要保留。|In the pilot, 65 per cent of urban households participated and 45 per cent of rural households did so, a difference of 20 percentage points.|在试点中，城市家庭和农村家庭的参与率分别为65%和45%，相差20个百分点。
比较两项数值, at A and B|先判断两项数值接近，再用逗号后的 at 报出支持这一判断的两个读数，顺序与前面提到的指标一致。|The two winter averages were much closer, at four degrees in the east and five in the west.|两地冬季均温接近得多，东部为4度，西部为5度。
Taken together, + 复数主语 + 谓语|两项能耗用同一个总量作分母，因而可以合计。把 Taken together 放在句首，读者便知道后面的数值属于两项之和。|Taken together, the two coastal towns house almost half the island’s population.|这两个沿海城镇合计居住着全岛近一半的人口。
数值 + almost twice that proportion|先给出一项占比，下一项只需与它作倍数比较。that proportion 回指前一个百分比，almost 表明尚未达到整整两倍。|Twelve per cent of adults joined a club, and almost twice that proportion of children did so.|成年人中有12%加入俱乐部，儿童的入会比例接近这一比例的两倍。
follow the same pattern, with … respectively|两类用途的排放占比都正好是能耗占比的两倍。第二类可用 the same pattern 承接，再按照前面的指标顺序补上两个数字。|The east wing uses 10 per cent of the floor space and houses 20 per cent of the staff, while the annex follows the same pattern, with shares of 5 and 10 per cent respectively.|东翼占楼面面积的10%，容纳20%的员工；附楼呈现同样的关系，面积和员工占比分别为5%和10%。
主句, 动词-ing … and 动词-ing …|先给出最低这一总体判断，再用两个并列分词短语给出能耗和排放数据。两个分词的动作都属于主句主语 Cooling。|The west branch was the busiest, handling 600 enquiries and issuing 90 cards in one week.|西区分馆最繁忙，一周内处理了600次咨询，发放了90张借阅证。"""
manual = {}
for n, line in enumerate(sample.splitlines(),1):
    p,u,e,z=line.split("|")
    manual["10-1-1",n]=(p,u,e,z,"10-1-1 换题例句" if n==8 else "自拟例句")

def sample_only():
    for docid in ["10-1-1"]:
        idx = 0
        paragraphs = []
        for para in docs[docid]["paragraphs"]:
            par = []
            for s in para:
                idx+=1
                p,u,e,z,f=manual[docid,idx]
                par.append(dict(en=s["en"], pattern=p, use=u, example=e, zh=z, **{"from":f}))
            paragraphs.append(par)
        write(docid, paragraphs)

sample_only()

# A row qualifies only if both texts actually contain its construction.
class Rule:
    def __init__(self, expr, label, use, base, en="", zh=""):
        self.expr = re.compile(expr, re.I)
        self.label = label
        self.use = use
        self.base = base
        self.pair = (en, zh) if en else None

rules = []
def add(block, base=75):
    for line in block.strip().splitlines():
        expr,label,use,*ex = [x.strip() for x in line.split("§")]
        rule = Rule(expr, label, use, base, *ex)
        if rule.pair and not rule.expr.search(clean(rule.pair[0])):
            raise ValueError((label, expr, rule.pair[0]))
        rules.append(rule)

def clean(s):
    return s.replace("’","'").replace("‘","'").replace("–","-").replace("—","-")

add(r"""
\b(?:charts?|diagrams?|graphs?|maps?|figures?|plans?|table) shows? how\b§图表 + show how + 陈述语序§写引言时，把图表说明的问题放在 how 后面。how 从句直接接主语和谓语，交代“如何发生”或“如何变化”。
\b(?:charts?|diagrams?|graphs?|maps?|plans?|table) compares?\b§图表 + compare(s) + 比较对象§首句先指出哪些对象接受比较。读者随即知道后面的差距或共同点属于哪几组。
\btwice as [\w-]+ as\b§twice as + 形容词 / 副词 + as …§用第二个 as 引出比较基准。twice 表示前一项是基准的两倍，适合两项口径一致且比例恰好相符时使用。
\b(?:half|twice|three times|four times|five times) as (?:many|much)\b§倍数或分数 + as many / much …§把其中一项当作基准，再报告另一项相当于它的多少倍。可数数量用 many，不可数的量用 much。
\bas (?:large|high|low|common|popular|likely|important|valuable|effective|much|many) as\b§as + 比较尺度 + as …§把两个对象放到同一把尺子上。第二个 as 引出参照对象，as 中间的词决定比较的是数量、程度还是某项属性。
\bjust (?:over|under|above|below)\b§just over / under / above / below + 数量或水平§数值靠近一个容易读懂的基准时，加 just 表示仅略有偏差；介词须与实际偏差方向一致。
\b(?:nearly|almost|roughly|about|approximately) (?:half|a quarter|one quarter|a third|one third|two thirds|three quarters|four fifths|twice|double)\b§近似词 + 分数或倍数§先把读数换成易懂的分数或倍数，再用限定词说明精度。nearly 或 almost 表示尚未达到，about 或 roughly 表示近似。
\b(?:nearly|almost) (?:double|twice)\b§nearly / almost + double / twice …§两项相除略小于二时，可以用接近两倍概括关系。要能看出哪一项被当作计算基准。
\b(?:just|only) (?:a little |slightly )?(?:below|above|over|under)\b§just / only + 表方向的比较词§差距很小时，用程度词标明幅度，用后面的比较词交代在基准之上还是之下。
\b(?:rose|risen|rise|rises|climbed|increased|grew|fell|fallen|declined|dropped|slipped|shrank|rising|falling|ranging|ranged|ranges) from [^.!?]{1,70}?\bto\b§变化动词 + from 起点 + to 终点§需同时报告原值和末值时，先写变化方向，再用 from 和 to 依次锁定两个端点。to 后是到达的数值。
\b(?:climbed|rose|grew|increased|fell|dropped|declined|fall|rise|grown|risen|fallen) by (?:about |nearly |roughly |a further |only |just )?(?:[$£€\d]|one|two|three|four|five|six|seven|eight|nine|ten|a quarter|half)§变化动词 + by + 变化量§by 后写增减了多少。计算时用终值与起点的差；若图给出比率，还要分清百分点与相对增幅。
\b(?:rise|rose|risen|climbed|climb|fell|fallen|fall|falls|grow|grew|grown|increased|dropped|slipped|declined|recovered|recovering|dipping|dipped|rose|shrank|reached a peak) to (?:about |roughly |nearly |around |approximately |just over |just under |a little over |more than |less than )?(?:[$£€\d]|a quarter|half|one|two|three|four|five|six|seven|eight|nine|ten)§变化动词 + to + 终值§前面的动词给出上升或下降的方向，to 后接最终达到的读数。只知道终值时也能使用这一写法。
\b(?:up|down) from (?:approximately |roughly |about |over |around |nearly )?(?:[$£€\d]|half|one|two|three|four|five|six|seven|eight|nine|ten|a quarter)§现值, up / down from + 旧值§把当前读数放在前面，再回看原值。up 或 down 表示从旧读数到现值的方向。
\b(?:was|were|is|are|stood|stands|started|ended|began|remained|stayed|peaked|peaking|finished) at (?:just |almost |nearly |around |approximately |roughly |about |over |under )*(?:[$£€\d]|half|one|two|three|four|five|six|seven|eight|nine|ten|a quarter)§表示水平的动词 + at + 数字§把某项在一个时间点的水平钉在具体读数上；at 后直接接数值或近似值，适合报起点、峰值或保持的水平。
\b(?:remained|remain|stayed|stay) at\b§remain / stay at + 水平§指标在两个观测点之间保持同一水平时，用 at 引出保持的数值；时间范围可在句中另行交代。
\b(?:difference|gap|increase|decrease|rise|fall|drop|gain|decline|lead) of (?:only |about |approximately |roughly |nearly |over |more than |just )*(?:[\d€£$]|one|two|three|four|five|six|seven|eight|nine|ten|a quarter|half)§差额或变化名词 + of + 数量§用名词说明数值代表差距、增长还是下降，再让 of 引出具体幅度；数字必须带上合适的计量单位。
\b(?:percentage points?|points? (?:higher|lower|ahead|below|above))\b§数值 + percentage points / points + 比较说明§两个百分比直接相减，所得差距用“百分点”表达。读者由此能区分比例差与相对增幅。§The share of commuters travelling by bus rose from 20 to 27 per cent, a gain of seven percentage points.§公交通勤者的比例从20%升至27%，增加了7个百分点。
\b(?:shares?|figures?|rates?|levels?|numbers?|totals?) (?:for|among)\b§the figure / share / rate 等 + for / among + 组别§同一指标分组报告时，用介词短语指明该读数归到哪一组，随后才能与相同口径的另一组并列。
\b(?:the )?corresponding (?:shares?|figures?|proportions?|rates?|numbers?|levels?|percentages?|totals?)\b§the corresponding + 指标名词§上一组数据已经给定指标后，用 corresponding 提醒读者，下一组仍按相同口径和顺序报告。
\b(?:account(?:s|ed|ing)? for)\b§类别 + account for + 数量或份额§以组成部分作主语，用 account for 连接它占到的数量或份额。写百分比时要交代参照的总量。
\b(?:a further|the remaining) (?:[€$£\d]|one|two|three|four|five|six|seven|eight|nine|ten|quarter|third|half)§a further / the remaining + 数量§逐项写完一部分后再给数字，a further 引出新增的一项，the remaining 则表示划分后余下的部分。
\b(?:both|each) (?:groups?|years?|dates?|periods?|places?|countries|cities|categories|cases|charts?|measures?|occasions?)\b§both / each + 比较范围§结论适用于多个组别、时点或指标时，把范围写明。both 合看两项，each 强调逐项都成立。
\b(?:was|were|is|are|ranked|came|remained|recorded|had|showed|took|takes|represented|made up|with) the (?:highest|lowest|largest|smallest|greatest|fastest|slowest|steepest|sharpest|biggest|fewest|most|least)\b§the + 最高级 + 比较指标§在总览或细节中指出极值时，要让读者辨认比较的指标和范围。最高级只在该范围内成立。
\b(?:the most|the least) common\b§the most / least common + 类别或去向§按出现频率或所占份额排序时，用 common 表明比较的是普遍程度，再写出排名对应的类别。
\b(?:the (?:highest|lowest|largest|smallest|greatest|biggest) (?:figure|share|number|proportion|increase|fall|rise|gain|group|percentage|change|amount|rate|category|total|difference))\b§the + 最高级 + 指标名词§把最高级放在具体指标前，以免把“增幅最大”“总量最大”和“份额最大”混为同一种排名。
\b(?:more|fewer|less|larger|greater|smaller|higher|lower) than (?:[£€$\d]|about |around |roughly |half|one|two|three|four|five|six|seven|eight|nine|ten|a quarter|a third|double|twice)§比较级 + than + 数量基准§数值没有恰好落在基准上时，用比较级交代高于或低于基准。用 fewer 表示可数对象更少，用 less 表示量或程度更小。
\b(?:much|far|considerably|slightly|marginally|substantially|significantly) (?:more|less|closer|higher|lower|larger|smaller|greater|fewer|better|worse|longer|shorter|harder|easier|faster|slower|stronger|weaker)\b§程度副词 + 比较级§只写“更高”或“更低”没有交代差距大小。用 slightly 等限定小差距，用 far 或 considerably 等说明差距明显。
\bcompared (?:with|to)\b§比较项, compared with / to + 参照项§给出一项情况后用 compared with 或 compared to 引出参照。两边应能按相同的单位或特征比较。
\b(?:followed by|followed immediately by)\b§排名或步骤 + followed by + 下一项§先写排在前面的一项，再用 followed by 接出后续对象，可压缩排名或步骤的叙述。§Cycling was the preferred activity, followed by swimming and walking.§骑自行车最受欢迎，其次是游泳和步行。
\b(?:to|in|from|into) (?:first|second|third|fourth|last) place\b§位置介词 + 序数或 last + place§写排名或名次变化时，让介词表明对象处在某一位、从该位出发还是升降到该位。§By 2022, the port had risen to second place in cargo volume.§到2022年，该港口的货运量已升至第二位。
\b(?:rank(?:ed|s|ing)?|came|finished) (?:first|second|third|fourth|fifth|last)\b§rank / come / finish + 次序§当排名比绝对数更能概括特点时，直接在动词后放次序；比较范围由前后文给出。
\bfive years later|\bten years later|\b(?:a year|a decade|two years|three years|four years|a month|a week|several years) later\b§一段时长 + later§承接已经给出的日期，用两次观测之间的间隔定位下一点。later 的参照点要能从前文找到。
\bbetween [\d€£$][^,.!?]{0,25}?\band [\d€£$]§between + 数字 A + and + 数字 B§用两个端点界定时间段或数值范围；between 后配 and，两端的单位和用途应一致。
\b(?:roughly|approximately|about|around) [€£$]?\d§about / around / approximately + 读数§从刻度估读或概括数字时，把近似词放在数字前，避免将读数的精确程度写得高于图中证据。
\b(?:measur(?:e|es|ing|ed)|aged) (?:approximately |between |about |from )?\d[^,.;!?]{0,18}?\b(?:to|and) \d§measure / aged + 数值范围§说明尺度或年龄区间时，把两个端点紧接在表示测量或年龄的词后。必要的单位要让两个端点都能共用。
\bper (?:person|head|week|day|month|year|household|kilometre|kilogram|litre|hour|student|member)\b§数量或价格 + per + 单位§当读数按人、时间或其他单位折算时，把分母直接放在 per 后，这样总量与单位量便容易区分。
\b(?:at least|at most|no more than|no fewer than|no less than)\b§at least / at most / no more than 等 + 数量§资料只给下限或上限时，明示界限并保留等于该数的可能。用词方向须与原资料一致。
\b(?:to the (?:north|south|east|west|left|right) of|on the (?:north|south|east|west|eastern|western|northern|southern|right|left)(?:-hand)? side of)\b§方位短语 + of + 地标§地图中有多个设施时，把位置系在明确地标上。先确定方位，再用 of 说明从哪个对象判断。
\b(?:on|to) the (?:left|right)(?:-hand)?(?: side)?\b§on / to the left / right§按观察者的行进或观察方向定位。若前文没有确定朝向，补出地标或入口以免左右颠倒。
\b(?:in place of|on the site of|in its place)\b§in place of / on the site of / in its place§比较前后布局时，交代新用途与旧设施的替代关系；on the site of 还明确了原址。
\b(?:have|has|was|is|will be|would be|were|are|had)(?: now| already| also)? (?:been )?replaced (?:by|with)\b§旧事物 + be replaced by / with + 新事物§把读者已知的旧设施放在句首，再引出取代它的新设施。介词后面写新对象，前后不能对调。
\b(?:is|are|will be|would be|has been|have been|was|were) (?:now |then |also |subsequently )?(?:added|built|installed|constructed|converted|relocated|removed|demolished|widened|moved|planned|proposed|extended|replaced|retained|opened|occupied|enlarged|laid|cleared)\b§设施 + be（按时态变化）+ 变化动词的过去分词§地图或规划题不一定需要写施工方。让设施作主语，用被动结构说明它发生什么变化，并用时态区分现状、既往和规划。
\b(?:is|are) (?:then |subsequently |first |also |finally |now |gradually )?(?:fed|passed|sent|pumped|mixed|heated|cooled|crushed|dried|collected|pressed|cut|stored|carried|released|used|transported|washed|placed|shredded|added|woven|spun|moulded|shaped|baked|packed|removed|filtered|separated|sorted|broken|combined|treated|directed|harvested|converted)\b§材料或产物 + is / are + 过去分词§流程图关注材料接受的处理时，把材料写成主语，再写具体操作。前后两步可用同一种材料衔接。
\b(?:where (?:it|they) (?:is|are|can|will|enters?|flows?|spends?|collects?)|where (?:the )?(?:water|air|gas|bricks|material|steam|fish|waste) (?:is|are|flows?|cools?|spends?|can|enters?))\b§地点, where + 在当地发生的步骤§先把路线或流程推进到一处地点，再用 where 交代接下来在那里发生什么。where 要有清楚的地点先行词。
\bby the time\b§By the time + 从句, 主句§先给出一个时间界标，再说明届时已经取得的结果。需要凸显先完成的动作时，主句可用相应的完成时。
\b(?:by (?:the year )?(?:19|20)\d\d|by then)\b[^.!?]{0,62}?\bhad\b|\bhad (?:already )?(?:risen|fallen|grown|reached|increased|dropped|declined|doubled|overtaken|overtook|climbed)[^.!?]{0,50}?\bby (?:19|20)\d\d\b§by + 过去时间点 与过去完成时§从一个过去时间点回看此前的变化，用 by 确定截止点，用 had 表明变化在这一界限之前已经发生。
\b(?:after|before|without|by|despite|instead of|rather than) \w+ing\b§介词或连接短语 + 动词-ing§动作跟在这一介词或短语后时改用 -ing 形式。介词决定该动作表示时间、手段、省去的环节还是替代做法。
""", 77)

add(r"""
\beven if\b§even if + 假设条件§预先把一种对自己立场不利的可能也算进去，再说明主张在该情形下仍成立。if 后的情形可以只是设想。
\beven though\b§even though + 让步从句§先承认一个成立的情况，再写仍然成立的判断。though 后的内容作为事实呈现，与“即使将来可能……”的假设不同。
\beven when\b§even when + 具体情形§指出某个本应改变结果的情形，然后说明原判断在那种时候依然成立。比单写 when 多一层让步意味。
\balthough\b§although + 让步从句§承认一项事实或局限，再保留主要判断；两项之间要有足够的张力，读者才看得出为什么需要让步。
\bwhereas\b§分句 A + whereas + 分句 B§在同一比较角度下写两个有差别的情况。两个分句各有主语和谓语，使差别的归属明确。
\bprovided (?:that|the|there)\b§provided (that) + 成立条件§提出有条件的支持或判断，把不可缺的前提放在 provided 后。前提一旦缺失，主张的适用范围也随之改变。
\bas long as\b§as long as + 必须满足的条件§把可接受某项安排的前提直接写出。后接完整分句，主句说明满足前提后可做的决定。
\bas soon as\b§as soon as + 时间从句§若一件事一发生便会触发另一件事，可用 as soon as 标明先后和间隔很短的关系。
\bonly (?:if|when)\b§only if / only when + 限制条件§用 only 将结论收窄到必要情形。if 或 when 后写明门槛，主句给出只在该门槛之内成立的判断。
\bunless\b§unless + 例外条件§先交代通常会怎样，再把足以改变判断的例外放在 unless 后。读作“除非……，否则……”。
\bso that\b§行动 + so that + 目的从句§措施与受益者可能不是同一个主语。so that 后另起分句，指出希望谁能实现什么结果。
\brather than\b§选择 A + rather than + 另一做法或对象 B§把舍弃的选项也说清楚，读者便能辨认选择的界线。并列部分尽量保持同类，方便比较。
\binstead of\b§做法 A + instead of + 做法 B§提出替代方案时，把采用的做法写在前面，instead of 后接被替代的名词或 -ing 短语。
\bas well as\b§A + as well as + B§主项说清后，加上一项也需要计入的因素；第二项可为名词或 -ing 短语，要与第一项的意思相配。
\baccording to\b§according to + 依据§用介词短语交代分类或判断所依据的标准。后面写能解释该分组的指标、规则或来源。§Applicants were grouped according to the distance they travelled to college.§申请人按前往学院的路程远近分组。
\bregardless of|\birrespective of§regardless of / irrespective of + 不影响结论的因素§若某一因素怎样变化都不改变结论，可将其放在这个介词短语后，用来说明结论适用的范围。
\b(?:on|by) (?:its|their|his|her|my|your|our) own\b§on one’s own / by one’s own …§当原意是“单靠这一项”或“独立完成”时，用所有格与所指的人或事物对应，明确没有其他帮助或手段。
\bfor (?:its|their|his|her|my|your|our) own sake\b§for one’s / its own sake§想说明某项活动本身具有价值时，可用这一固定短语，把价值与外在回报区分开。§Some residents study local history for its own sake.§一些居民研究地方史，是出于对这门学问本身的兴趣。
\bin (?:its|their|his|her|my|your|our) own right\b§in one’s / its own right§原本可能被看作附带的事物也有独立价值时，以此短语说明它本身就值得重视。§A rehearsal can be a learning experience in its own right.§排练本身就可以是一次学习经历。
\bin (?:advance|bulk)\b§in advance / in bulk 作方式状语§把安排的时间或采购的方式压缩成介词短语。它补充动作如何实施，主句仍需给出实际做法。
\b(?:at risk|put[^.!?,]{1,33}at risk)\b§be / put … at risk§指明风险落在谁或什么上。put 可用于说明是谁造成风险，at risk 则点出受威胁的状态。
\b(?:at the expense of|at the cost of)\b§at the expense / cost of + 承担代价的一方§一项收益通过牺牲别的利益取得时，把受损的一方放到 of 后，交代取舍的另一面。
\boutweigh(?:s|ed)?\b§收益或风险 A + outweigh + 对应的代价或收益 B§需要给出权衡后的立场时，把分量更大的一方放在动词前，并清楚交代用来与之衡量的另一方。
\bon balance\b§On balance, + 权衡后的判断§正反两面都值得考虑时，用这一短语标出最后的权衡；后面的立场要能由正文给出的比较支撑。
\bI (?:strongly |largely |therefore |broadly |partly |generally )?(?:agree|disagree) that\b§I agree / disagree that + 要评判的主张§直接指出赞同或反对的内容，that 后写完整命题。若只赞同一个有限范围，把这个限制也写进命题。
\bI (?:therefore |strongly |generally )?(?:favour|support) \w+ing\b§I favour / support + 动词-ing§当支持的对象是一项做法时，用 -ing 短语把动作写成可以评议的方案，再说明实施对象或条件。
\bI (?:would |therefore |generally |strongly )?(?:favour|support|welcome|oppose|prefer)\b§I + 表态动词 + 被评议的做法§立场句直接点出自己支持、反对或倾向的对象。选用能准确表达立场力度的动词，宾语要能与题目里的选择相对应。
\bI (?:would |therefore |generally )?regard\b[^.!?]{0,80}?\bas\b§regard + 对象 + as + 评价§用 as 把态度落到具体对象上，可说明你把某个变化看作好事、坏事或有条件才成立的好事。
\b(?:the|a|an|stronger|strong|strongest|good|compelling|best|weaker|weakest) case for\b§the / a case for + 政策或主张§要讨论某项做法凭什么站得住脚，用 case for 点明要论证的对象；后面写支持它的依据。
\b(?:argument|arguments) for\b§the argument(s) for + 主张§介绍某一方的理由时，先把它支持的具体行动放在 for 后，读者才知道后面的证据服务于哪个立场。
\b(?:good|little|less|strong|no|every|a|more|enough) reason to\b§(a / good / little …) reason to + 动词原形§评价一项选择是否有理由时，to 后写当事人有理由采取的行动；reason 前的限定词表明理由的分量。
\b(?:a|the|every|another|little|no|some) (?:chance|opportunity) to\b§a chance / an opportunity to + 动词原形§将抽象的“机会”落到能做的具体事情上；to 后的行动也说明这份机会为什么可能重要。
\b(?:ability|freedom|right|capacity|incentive|willingness|permission|decision|attempt|effort|need|wish|prospect) to \w+\b§名词 + to do 说明具体内容§若“能力、需要、决定”等名词单独出现太笼统，在名词后接不定式，交代能做、须做或决定做的具体行动。
\bthe (?:value|cost|benefit|benefits|risk|risks|appeal|advantage|disadvantage|difficulty) of \w+ing\b§评价名词 + of + 动词-ing§把一个行动变成可评价的对象。先选 value、cost 等表明评价角度，再用 of 后的动作说明评价的内容。
\b(?:the|one|a|another) (?:difficulty|problem|risk|point|reason|concern|advantage|benefit|danger|result|answer|difference|question) is that\b§The problem / risk 等 + is that + 分句§先告诉读者接下来要说明的是困难、理由还是结果，再用 that 从句完整说出它的内容。
\b(?:depends?|depended|depending) on whether\b§depend on whether + 分句§说明结果取决于一个需要回答“是或否”的条件。whether 从句用陈述语序，具体门槛由从句给出。
\b(?:depends?|depended|depending) on (?:what|how|who|where|when)\b§depend on + 疑问词从句§当决定结果的是方式、对象或程度时，把具体问题放在 on 后面。间接疑问从句用陈述语序。
\b(?:depend(?:s|ed)?|rely|relies|relying) on\b§depend / rely on + 所依赖的人、条件或资源§说明一个结果为何难以单独实现时，把必须具备的条件、支持者或资源放在 on 后。
\b(?:gives?|gave|giving)\b[^,.!?]{1,55}?\b(?:a|good|less|more|far less|every|little|no) reason to\b§give + 人或机构 + (a) reason to do§需要解释激励如何影响行为时，先注明受到激励的一方，再写它有理由采取的行动。
\b(?:make|makes|made|making) it (?:much |far |considerably |slightly |even )?(?:easier|harder|difficult|possible|impossible|easy|worthwhile|clearer|safer|cheaper|more difficult|less likely|more likely)\b[^.!?]{0,65}?\bto\b§make it + 评价词 + (for sb) + to do§动作很长时，先用 it 占位，把变容易、困难或可行的实际动作放到 to 后；for 可补出谁去做。
\b(?:prevent|prevents|preventing|keep|keeps|kept|stop|stops|stopping|bar|bars)\b[^,.;!?]{1,40}?\bfrom \w+ing\b§prevent / keep / stop / bar + 对象 + from doing§交代一项障碍阻止谁做什么。承受限制的人或物在 from 前，真正被阻止的动作在 from 后。
\b(?:deprive|deprives|deprived|depriving)\b[^,.!?]{1,55}?\bof\b§deprive + 受影响者 + of + 失去之物§讨论代价时，写清损失落在谁身上，以及究竟被剥夺了什么。两个宾语的先后次序固定。
\b(?:distinguish|distinguishes|distinguishing)\b[^,.!?]{1,85}?\bfrom\b§distinguish A from B§论证判断能力或说明容易混淆的类别时，将两项按相同尺度并列，from 后写需要区分开的另一项。
\b(?:afford|affords) to\b§afford to + 动词原形§当争议取决于经济或资源承受能力时，用 afford to 说明某人或机构负担得起什么行动。
\b(?:able|unable|free|willing|ready|reluctant) to\b§be able / unable / free / willing 等 + to do§要区分“有能力”“有自由”“有意愿”做事，选准形容词，再把它对应的具体行动放在不定式中。
\b(?:likely|unlikely) to\b§be likely / unlikely to + 动词原形§论证可预期的后果时，用 likely 或 unlikely 表示可能性，再写具体事件；语气应与证据强弱一致。
\b(?:likely|unlikely) that\b§it is likely / unlikely that + 分句§把一个有自己主语的事件作为预测对象时，用 that 从句完整写出来，并以 likely 或 unlikely 标出判断力度。§It is unlikely that a single training session will change hiring practices.§一次培训不大可能改变招聘做法。
\b(?:appear|appears|seem|seems|seemed) to\b§appear / seem to + 动词原形§对现象作初步判断时，将观察到的迹象与确定事实区分开。to 后说明看上去正在发生什么。
\b(?:can|could|may|might|would|should|must) have to\b§情态动词 + have to + 动词原形§描述在某种安排下可能或势必承担的义务。前一情态动词设定语气，have to 后给出不得不采取的行动。
\b(?:need not|need never)\b§need not + 动词原形§有人把两件事视为必然相连时，用 need not 表示后一件并非前一件的必要后果；后面可补出另一种可能。
\bwould (?:otherwise|never|also|probably|still|already)? ?have (?:been|had|done|made|taken|gone|paid|bought|seen|given|offered|booked|travelled|spent|continued|required|chosen|stayed|reached|lost|left)\b§would (never / otherwise) have + 过去分词§从一个已经发生的情境回看另一条可能的路径；过去分词描述在另一种条件下本来会有的结果。
\b(?:would|could|might) otherwise\b§would / could / might otherwise + 动词§比较现实方案与缺少该方案时的情形。otherwise 承接前面的条件，指出另一种情况下可能发生什么。
\b(?:see|decide|discover|ask|asking|judge|understand|knows?|explain|establish|tell|shows?|showing|learn|learns|recognise|determine|choose|remember|identify|consider|hear|check|find out) (?:exactly |clearly |precisely |first |better )?(?:whether|why|how|what|which|where|who|when)\b§认知或说明动词 + 疑问词从句§把需要了解、判断或说明的问题直接做宾语。疑问词确定所问的内容，从句用陈述语序。
\b(?:know|knows|understand|learn|learns|learned|show|shows|decide|decides|explain|explains|discover|remember|see|teach|teaches|choose) (?:how|what|where|when|which) to\b§动词 + how / what / where 等 + to do§问题若聚焦于应怎样做、做什么或去哪里，可用疑问词加不定式，紧凑地交代学习、选择或说明的内容。
\b(?:be|is|are|was|were|being) (?:allowed|required|expected|encouraged|forced|asked|permitted|entitled|obliged) to\b§人 + be allowed / required 等 + to do§从承受规则或建议的一方出发写句子。过去分词表明这是准许、要求还是鼓励，to 后写相应行动。
\b(?:spend|spends|spent|spending) (?:\w+[ -]){0,5}?(?:years?|months?|days?|minutes?|hours?|weeks?|time) \w+ing\b§spend + 时长 + doing§把时间投入和具体做法写在一起。时长直接跟在 spend 后，所做的事情用 -ing 形式。
\b(?:without (?:necessarily |first |ever |actually |immediately |merely )?\w+ing)\b§without + 动词-ing§说明即使省去某个步骤，或没有造成某项结果，主句中的情况仍成立。without 后的动作一般与主句行动者相对应。
\bby (?:simply |repeatedly |first |merely |only |actually )?\w+ing\b§by + 动词-ing 说明手段§主句写目标或结果，by 后补出实现它的可观察行动。所写动作应确实能解释结果如何产生。
\b(?:before|after) (?:first |finally |subsequently |eventually )?\w+ing\b§before / after + 动词-ing§两个动作的执行者相同时，用介词加 -ing 压缩时间从句。before 或 after 决定两步的次序。
\bdespite\b§despite + 名词或动词-ing§承认存在一项本可能阻碍结果的因素，让主句保留实际判断。despite 后直接接名词性成分。
\b(?:both) [^.!?,]{1,67}?\band\b§both A and B§需要把两方一并纳入同一判断时，用 both 和 and 框住同类成分。读者能看到结论覆盖哪两项。
\b(?:either) [^.!?,]{1,66}?\bor\b§either A or B§列出两种可选方案或可能情况。either 与 or 后面的两个成分应承担相同的语法功能。
\b(?:neither) [^.!?,]{1,66}?\bnor\b§neither A nor B§要同时排除两种情况时，用 neither 和 nor 对称连接两项。后面的谓语或补语要能分别与两项搭配。
\bwhether\b[^,.;!?]{1,75}?\bor\b§whether A or B§围绕一个疑问或两种情形展开时，用 whether 和 or 把选择写全，读者便能识别要判定的分歧。
\bwhose\b§人物或事物 + whose + 名词 + 谓语§需要用某人的经历、资源或某事物的属性来界定对象时，用 whose 引出所属关系。whose 后紧接所说的属性。
\b(?:to|on|in|by|for|with|from|through|at|of|against) which\b§名词 + 介词 + which + 从句§补充该对象参与另一个动作的方式或关系时，将所需介词放在 which 前。介词要能与从句中的动作或关系搭配。
\bthose who\b§those who + 谓语§按行为或处境界定一群人时，用 who 从句给出筛选条件。those 表示复数，其后的从句和主句要分别留意主谓一致。
\banyone who|\bsomeone who|\bpeople who§someone / anyone / people + who + 谓语§论证涉及特定人群时，让 who 引出他们共有的处境或行为，再针对这个界定过的人群作判断。
\bthe fact that\b§the fact that + 完整分句§将一个已经接受或可以核实的事实作为论证对象。that 后给出的就是 fact 的具体内容。§The fact that the hall is full every evening suggests that local demand is strong.§大厅每晚都坐满，这一事实表明当地需求很旺。
\bfor (?:instance|example)\b§for example / for instance + 具体情境§用可以想象或核对的个案支撑前面的概括。后面应补出人物、处境或行动，让读者看见观点如何成立。
\bsuch as\b§类别名词 + such as + 具体成员§一般概念可能过宽时，列出一两个真正属于该类别的例子；读者即可判断你所指的范围。
\bthe same (?:route|service|journey|work|job|result|amount|level|rate|number|proportion|share|period|year|time|goods|products|pattern|scale|way|reason|price|task|purpose|object|book|standard|choice|sum|space|rule|opportunity)\b§the same + 名词§论证两个对象或情形共享某一点时，用 the same 回扣已有的参照物。该名词要明确说明相同的是哪一方面。
\b(?:there is|there are|there was|there were|there would be|there will be) (?:a|an|no|little|less|more|several|two|only|also|some)\b§there + be + 存在的事物或情形§先引入某项资源、问题或位置上的事物，再补充其特征。be 随其后名词的数量和所描述的时间变化。
\b(?:is|are|was|were|be|being) worth\b|\bworth \w+ing\b§(be) worth + 名词或动词-ing§要评价某件事是否值得花时间、成本或努力时，让 worth 后面的成分给出判断依据。若后面是动作，用 -ing。
\bin the (?:short|long|longer|shorter) (?:term|run)\b|\bover the (?:short|long|longer|shorter) term\b§in / over the short or long term§当短期间与长期的效果可能不同，把时间尺度明确写出；后面的评价只对相应期间负责。
\b(?:a|the) shortage of\b§a shortage of + 稀缺的人力或资源§解释为什么需要某项政策时，具体写出缺少的人员或物资；随后可说明短缺造成的实际后果。
\b(?:pay|pays|paying|paid) for\b§pay for + 服务、物品或成本§讨论一项措施谁来承担费用时，将出资一方放在语法上清楚的位置，for 后写实际要支付的项目。
\b(?:benefits?|benefited|benefited|benefiting) from\b§benefit from + 收益来源§以受益者为出发点说明一项机制怎样有利于它。from 后应写能够带来实际收益的做法或条件。
\b(?:access to|accessible to)\b§access to / accessible to + 对象§交代机会或服务能否真正到达目标群体时，辨清结构：access to 后是可获得之物，accessible to 后是能够使用它的人。
\b(?:a|the|an) alternative to\b§an alternative to + 现有做法或事物§说明某一方案可以取代什么。to 在这里是介词，后接名词或 -ing 形式。
\b(?:as a result|as a consequence)\b§as a result / consequence§因果链条跨句或跨分句时，用此短语表明接下来写的是后果；前面的材料需要能支撑这一因果判断。
\b(?:as a result of|because of)\b§because of / as a result of + 名词§原因若是名词或名词短语，可以用这一介词结构简洁引出，再由主句交代它带来的影响。
""",82)

add(r"""
\b(?:respective(?:ly)?)\b§并列的对象 / 指标 + 对应读数 + respectively§两组元素一一对应时，先确定对象或指标的顺序，再按同一顺序写数字。respectively 让读者逐项配对。
\b(?:from) (?:roughly |approximately |nearly |around |about |some |less than |more than |just over |just under )?(?:[€$£\d]|a quarter|a third|half a million)[^.!?;]{0,43}?\bto (?:roughly |approximately |nearly |around |about |over |under |just over |just under )?(?:[€$£\d]|half|a quarter|a third)§from 数量 A to 数量 B§把起点和终点并置，保留各自单位；在时间序列中，读者可同时看出变化方向和幅度。
\b(?:of the|among the|among) [^,.!?]{1,45}?,§Of / Among + 比较范围, 主句§面临多个总体或组别时，把本句的范围提前。后面的比例、排名或结论只针对开头界定的对象。
\b(?:meanwhile|by contrast|in contrast)\b§meanwhile / by contrast / in contrast 转写另一项§同一阶段或同一比较框架下改写另一组情况时，用衔接语告诉读者焦点已经切换。by contrast 和 in contrast 还要求两项确有差别。
\b(?:at the beginning of|at the end of|towards the end of|by the end of)\b§at / towards / by the end 等 + of + 时段§把变化定位在区间端点附近。at 写在端点的状态，towards 写接近端点，by 写在界限之前已达到的结果。
\b(?:the other|the remaining) (?:two|three|four|five|six|seven|eight|nine)\b§the other / remaining + 数量 + 复数名词§已讨论一个或几个对象后，用定指结构标明剩余成员的数量。先核对两部分能够组成原先点明的范围。
\b(?:share|rate|figure|proportion|total|ratio) (?:stood at|of)\b§指标名词 + of / stood at + 读数§数字需要名称才能解释。用 share、rate 等明确它是什么指标，再交代相应读数。
\b(?:under the (?:plan|proposal)|at present|at the time of the (?:first|second))\b§Under the plan / At present 等 + 布局说明§地图中现状与方案共存时，把时间或方案框架提前，让读者先判断接下来的布局属于哪一张图。
\b(?:north|south|east|west)(?:ern|ward|wards)? (?:of|from|to|along)\b§方位词 + of / from / to / along + 地标§路线或设施位置容易混淆时，以地标定位或写明走向。of 给出相对位置，from、to、along 则有不同的路线作用。
\b(?:in|on|at|from|to) the (?:south|north)(?:-| )(?:east|west)(?:ern)? (?:corner|side|end|edge|part)\b§介词 + the + 复合方位 + corner / side 等§要在平面图里准确指向一个局部，先给出东北、西南等方向，再限定是角、边还是一端。
\b(?:beside|opposite|beneath|alongside)\b§位置介词 + 参照物§在布局或空间描述中，将参照物紧接在介词后面，说明是相邻、相对还是在下方。两物的实际位置须能支持该词。
\b(?:lie|lies|lay|stands?|stood|sit|sits|sat) (?:outside|beside|beneath|alongside|on|within|opposite|between|near|immediately|directly|just|to the)\b§lie / stand / sit + 地点短语§地图中静态设施可用位置动词作谓语，将最有辨识度的地标或方位紧接在后面。
\b(?:pass(?:es|ed|ing)?|flow(?:s|ed|ing)?|run(?:s|ning)?|ran|travel(?:s|led|ling)?|mov(?:e|es|ed|ing)|go(?:es)?|went) (?:horizontally |directly |north |east |south |west )?through\b§移动动词 + through + 途经区域§描述路线或流程时，用 through 把经过的通道或区域接在移动动作后，区分“穿过此地”和“抵达此地”。
\b(?:lead(?:s|ing)?|led|link(?:s|ed|ing)?|connect(?:s|ed|ing)?) (?:[^,.;!?]{1,35} )?to (?:the|a|an|its|another)\b§lead / link / connect … to + 目的地或连接点§描述通行关系时，明确通道通往哪里，或哪两项被连接。to 后写目的地或另一端。
\b(?:replaced|replaces) (?:the|a|an|two|one|what|it|them)\b§新设施 + replace(s/d) + 旧设施§新设施是叙述焦点时，将它放在句首，动词后写被取代的旧设施，读者能顺着句子看出更替方向。
\b(?:used to|formerly|previously)\b§used to / formerly / previously 标记旧状态§比较前后状态时，用时间标记将某种用途明确归到过去，再与现有用途对应。used to 后接动词原形。
\b(?:remain(?:s|ed)? in place|remain(?:s|ed)? unchanged)\b§remain in place / remain unchanged§周边发生改变而某项保留时，把它单独写出。in place 强调留在原处，unchanged 强调相应属性未变。
\bwill (?:remain|become|have|lie|stand|run|link|meet|occupy|extend|replace|contain|gain|open|connect|lead|continue|carry|house|form)\b§布局中的主语 + will + 变化或位置动词§图示的是规划时，可以用 will 将安排明确放到将来，再写设施将保留、迁移或承担何种用途。
\b(?:projected|expected|predicted|forecast) to\b§be projected / expected 等 + to do§陈述预测而非已发生的变化时，用预计类动词标明读数性质，to 后交代预计的走向或水平。
\b(?:the proportion|the percentage|the share|the number|the amount) of\b§the number / amount / share 等 + of + 统计对象§先说明比较的是人数、总量还是份额，再用 of 界定对象。选择哪个名词会影响后面数字的读法和单位。
\b(?:nearly|almost|at least|more than|fewer than|less than) (?:an?|one|two|three|four|five|six|seven|eight|nine|ten|half|[\d$£€])§数量限定词 + 数量§精确数值位于某个参照值附近或一侧时，用限定词交代读数与该基准的关系，保留比较方向。
\b(?:rather|almost|virtually|roughly|approximately|nearly|exactly|about) the same\b§程度副词 + the same + 名词或参照项§区分“相同”和“接近相同”时，把程度副词放在 the same 前。是否可以用 exactly 取决于资料精度。
\b(?:against) (?:a |an |the |about |roughly |nearly |approximately |[\d£$€])§一项读数 + against + 另一项读数或指标§两项读数口径可比时，可在第一项后面用 against 紧接参照项，让差异一眼可见。§Local residents made 620 visits, against 410 by visitors from elsewhere.§本地居民到访620人次，外地访客为410人次。
\b(?:making|bringing|taking|leaving|allowing|giving|reducing|raising|putting|placing|keeping|bringing|enabling)\b§动词-ing 补充动作§-ing 短语可以给上一项安排补充具体动作。需辨明它是用作主语、修饰名词还是承接主句，才能确定所指的行动者。
\b(?:have|has|had) to (?:find|take|pay|make|decide|work|leave|wait|rely|use|do|be|go|ask|consider|choose|protect|give|get|buy|stay|borrow|care|spend|cover|accept|walk|travel|meet|learn|offer|look|keep)\b§have to + 动词原形§当处境或规则使某个动作无法回避时，用 have to 说明当事人不得不做什么，再交代限制来自何处。
\b(?:is|are|was|were|may be|would be|can be) (?:hard|difficult|easy|impossible|possible|unlikely|unsafe|enough|essential|necessary) (?:for [^,.;!?]{1,30} )?to\b§be + 形容词 + (for sb) + to do§评价一个具体动作的难度、可行性或必要性时，用不定式把动作说全；for 可交代这项评价针对谁。
\b(?:one another|each other)\b§复数主语 + 动词 + each other / one another§写两方相互支持、影响或交流时，把双向关系放到同一谓语下，避免连续写两遍方向相反的动作。
\b(?:at once|at the same time)\b§动作或状态 + at once / at the same time§时间重合或多项事情一并发生时，用这一时间状语说明同时性。读者应能识别哪些事情同时成立。
\b(?:in those circumstances|in (?:that|this) case|in such cases|in (?:some|many|both) cases|in that situation)\b§In … cases / circumstances, + 情境内的判断§前文已划分情况时，先标出本句回到哪个情境，再写适用于该情境的判断，避免把个别结论推给所有人。
\b(?:in principle|in practice)\b§in principle / in practice + 判断§评价方案时，表明所谈的是原则上成立的判断还是落地后的实际情况，随后交代相应依据。
\b(?:make|makes|made) (?:particularly |good |little |more |much |perfect |economic |particular )?sense\b§make sense（可加程度词）§评价一个选择是否合理时，可用 make sense 作谓语，再用条件、费用或所获利益说明对谁合理。
\b(?:comes?|came) to (?:see|expect|understand|regard|believe|recognise|know|accept)\b§come to + 认知动词§想表达认识或预期逐渐形成时，用 come to 标出过程，再交代最终形成的看法。
\b(?:might|may|could|would) still\b§may / might / could / would + still + 动词§引入一种条件或变化后，用 still 说明仍会保留哪种可能或状态；前文应给出原本可能改变它的因素。
\bonce\b[^.!?]{1,90}?,|\bonce (?:a|an|the|it|they|he|she|someone|one|that|their|its|this)\b§once + 时间或条件从句§把某一步完成或某个门槛达到设为起点，主句交代从那时起什么结果会发生。适合说明步骤推进或条件成熟。
\b(?:suppose|consider|imagine) (?:that |one |a |an |two |the |they |she |he |someone |what )§Suppose / Consider / Imagine + 具体情境§让读者先看到一个可检验的情境，再展开后果或判断。情境中的条件要足以支撑接下来的论证。
\bfor (?:someone|anyone|people|a person|a family|a parent|a child|a household|many|some|a government|a worker|a student|an? independent|a resident|a smaller|a firm|a teenager|a city|an? individual|a museum|households|families)\b§For + 人或群体, + 对该群体的判断§同一政策对人影响不同时，先标出观察角度，再写费用、收益或条件如何落到这群人身上。
\b(?:a|the|some|no|little|much|its|their|this|that|strong|every|available) (?:purpose|value|point|place|sense|effect|distinction|role|weight|priority|responsibility|benefit|protection)\b§限定词 + 表示评价的名词§判断某项做法的意义或作用时，用数量、范围或指代限定这个抽象概念，随后说明按什么标准评价。
\b(?:the way|a way|another way|one way) to\b§a / the way to + 动词原形§提出做法时，用 to 后的动词把目标说得可执行。若同时列办法与目的，让读者能分清要做什么、为了解决什么。
\b(?:places?|takes?|gives?|gave|given|giving) (?:\w+[ '-]){0,5}?(?:priority|responsibility)\b§give / take / place + priority 或 responsibility§讨论分配责任或安排优先级时，明确由谁承担、优先考虑哪项；后文最好给出依据。
\b(?:takes?|taking|took) [^,.!?]{1,62} into account\b§take + 因素 + into account§作决定时有容易遗漏的条件，可用此结构注明判断把哪一项也考虑进去了。
\b(?:difference|distinction|link|relationship|gap|choice|balance) between\b§关系名词 + between A and B§先说讨论的是联系、差别、选择还是差距，再把两个有关对象都点明，读者才知道关系的两端。
\b(?:vary|varies|varied) (?:considerably |markedly |widely |greatly )?(?:with|by|according to|from)\b§vary + with / by / according to / from + 变化依据§同一指标随组别或条件而不同，可用 vary 连接它与分组依据；若读数支持，再加程度副词说明差异大小。
\b(?:too (?:few|many|little|much)|enough (?:of|room|money|time|space|staff|housing)|no such)\b§too few / too much / enough 等 + 具体资源或数量§讨论资源是否足够时，把数量限定落到可辨认的资源上。可数与不可数名词所配的限定词不同。
\b(?:fail|fails|failed|failing|struggle|struggles|struggled|struggling|manage|manages|managed|learn|learns|learned|aim|aims|plan|plans|intend|intends|choose|chooses|chose|allow|hope|hopes|try|tries|tried|seek|seeks|want|wants|expect|expects) to\b§表示尝试、计划或选择等的动词 + to do§前一动词交代行动者的打算、能力或进展，后面的不定式写明真正要完成的行动。选词会改变该行动是否已经成功的含义。
\b(?:responsibility|liable|responsible|accountable) for\b§responsibility / responsible 等 + for + 所负责事项§讨论应由谁处理某件事时，在 for 后写清责任范围。负责的一方与要完成的事项均应可辨认。
\bnot only\b[^.!?]+?\bbut (?:also )?\b§not only A but (also) B§当第二项补充第一项甚至更进一层时，用 not only 与 but 将两项扣在一起；两边应保持同类结构。
""",73)

# Specific lexical constructions. The same lemma and particle/preposition are
# required on both sides, including where surface inflections differ.
lex_raw = r"""
account for§占一定份额时，用组成部分作主语，for 后交代它占到的量或所占的总体。
act on§信息或建议必须变成行动才有用时，用 on 接出促使人采取行动的依据。
agree on§讨论协商结果时，用 on 指明各方达成一致的具体安排。
apply to§说明规则或情形适用于谁时，用 to 引出它覆盖的对象。
approve of§表达是否赞同某种行为时，of 后接所评议的行为或对象。
arise from§从结果回溯来源时，将产生它的条件或原因放在 from 后。
arise when§指出某个问题在什么情形下出现，when 后给出引发它的完整条件。
ask for§说明所需帮助或请求内容时，将实际请求的事物放在 for 后。
base on§使用证据来支持决策或判断时，on 后给出作为依据的材料。
belong to§交代某物的归属或所属类别时，在 to 后写清拥有者或整体。
benefit from§以受益者作主语，将带来实际利益的做法或条件放在 from 后。
break down§说明系统或关系失效时，用 break down 写出它无法正常发挥作用的状态。
bring down§说明某项改变如何降低价格或其他可测数量时，将要下降的指标与 bring down 搭配。
bring in§要写引入人员、资金或新措施时，指明引入的对象，让读者看出新增了什么。
build on§以已有成果为基础继续发展时，用 on 指明原有基础。
build up§说明数量或储备逐渐积累时，用 build up 交代这个累积过程。
call for§讨论某种情形需要何种应对时，用 for 引出所需的做法或资源。
care for§交代照护责任时，在 for 后说明被照顾的人。
carry out§描述怎样实施调查、工作或措施时，把具体任务放在 carry out 后。
cater to§说明某项服务迎合或满足哪些需求时，将需求或人群放在 to 后。
change into§写物质、用途或状态的转换时，用 into 引出转换后的形态。
choose between§面对两个不能同时采用的方案时，用 between 把要选择的两方都带出来。
come from§说明影响、收益或材料从哪里来时，在 from 后交代它的具体来源。
come last§描述排序末位时，写出比较对象，并让上下文说明按哪项指标排名。
come next§在已经给出前一名次后，用 come next 接出紧随其后的对象。
compare with§把同一尺度下的两个对象放在一起时，with 后明确写出参照对象。
compete for§写资源竞争时，在 for 后给出各方争夺的有限机会或物品。
concentrate on§明确时间、资源或学习的重点时，用 on 指向投入最多的对象。
consist of§介绍整体的组成时，以整体作主语，of 后依次列出部分。
contribute to§说明一项因素如何促成某个结果时，用 to 将贡献与结果联系起来；原因通常可以不止一个。
cope with§评价一个人或系统能否应付具体压力时，在 with 后指出必须处理的困难。
count as§讨论某个行为或读数应归在哪类时，用 as 明示分类标准下的归属。
count on§提出决定所依赖的条件时，将可依靠的人、收入或支持放在 on 后。
cut off§写联系、供应或可达性被截断时，点明受到影响的来源或对象。
cut down on§要说明减少某项使用或行为时，在 on 后给出要减少的内容。
deal with§安排职责或讨论办法时，with 后写出要处理的具体事务或困难。
decide on§说明选择已落在某个方案上时，用 on 引出最终选定的事项。
depend on§说明结论的前提或行为所依赖的资源时，在 on 后交代必需的对象或条件。
develop into§叙述成长或演变过程时，将后续阶段放在 into 后。
differ from§比较时若重点在差异，以 from 引出用来对照的对象，并说明差异涉及哪一方面。
differ in§比较对象已明确时，用 in 指出它们具体在哪个维度不同。
divide between§说明总量分配到两个或若干明确对象时，between 后交代分配的去向。
divide among§说明一个整体怎样分配给多个对象时，在 among 后点明组别或成员。
draw on§写可供利用的既有知识、人力或资源时，用 on 引出来源。
end up§叙述行动产生的最终处境时，用 end up 强调它实际走向的结果。
engage in§说明参与哪项活动时，把可识别的行为或工作放在 in 后。
enter into§说明进入协议、关系或安排时，在 into 后写明其具体性质。
extend from§说明空间或时间上的覆盖范围时，先用 from 标出范围的起点。
fall behind§写进度、排名或能力落后时，需让读者知道参照的是谁或什么标准。
fall on§说明责任、负担或成本落在谁身上时，在 on 后指出实际承担者。
fill in§涉及填写表格或资料时，用 fill in 接出要填写的项目。
find out§从泛指“知道”推进到主动查明时，用 find out 引出要弄清的问题。
fit around§说明一项安排如何适应已有义务时，把原本受约束的日程或责任放在 around 后。
flow from§描述流向或追溯影响的来源时，以 from 标出起点；需说明是具体流体还是抽象影响。
flow into§跟踪物料或水流到达哪里时，用 into 引出接收它的空间。
flow through§描写流体经过某段通道时，through 后写途经区域。
focus on§论证只针对某一部分时，指出注意力或资源集中的对象。
gain from§说明哪项措施带来利益时，以受益者为主语，用 from 指向收益来源。
get to§讨论可达性或获得行动机会时，to 后交代能抵达的地方或有机会实施的动作。
give up§说明代价时，可用 give up 明确当事人须放弃的机会、物品或做法。
go into§说明人、资源或材料进入哪一行业、用途或阶段时，into 后交代去向。
go through§描写必须经历的程序或通过的路径时，在 through 后给出环节。
grow into§生物或群体进入下一生长阶段时，用 into 将现有形态与新形态连接起来。
help with§说明协助的具体事项时，在 with 后接任务或困难。
invest in§讨论公共或私人投资时，将资金所投向的设施、技术或人群放在 in 后。
keep up§说明持续跟上某个速度、活动或要求时，用 keep up 标出维持的状态。
lead through§描写路线经过哪个位置时，将途经地标放在 through 后面。
lead to§说明道路通往哪里或某一因素带来什么结果时，在 to 后给出终点；先分清是空间方向还是因果关系。
learn from§写出教训或学习来源时，以学习者作主语，在 from 后说明借鉴的对象。
leave behind§描述移动、迁移或变化中留下什么时，明确指出被留下的人或事物。
lie in§解释原因或难点的所在时，先写要解释的问题，再用 in 引出它的实质。
link to§写设施、行为或两项信息之间的联系时，用 to 标出关联的另一端。
listen to§说明收听或听取的内容时，在 to 后明确声音、意见或说话者。
live on§讨论生活条件时，on 后可给出赖以生活的收入或资源；语境要能确定所指。
look after§写到照料义务时，以 look after 接出照护对象，读者便知道时间或责任花在谁身上。
look for§交代寻找的目标时，在 for 后写出所需的物品、证据或机会。
look into§说明正式调查的对象时，用 into 接出待查的问题。
make up§说明一个整体中哪些部分占到某个数量时，将组成部分放在主语位置，再写数量或份额。
matter to§评价某项利益对谁有意义时，在 to 后明确受到影响的群体。
meet at§交代两条路线相交或活动相聚的位置时，在 at 后写出交点。
move from§描写某个空间或状态的起点时，用 from 接出原来的位置或阶段。
move into§写人或事物转入哪个空间、领域或阶段时，把终点放在 into 后。
move through§说明路线经过哪些区域时，将途中穿过的地点放在 through 后。
narrow to§写差距、范围或增幅收窄到何种水平时，以这类指标作主语，to 后写新水平。
object to§说明反对的对象时，to 是介词，后接名词或 -ing 形式。
pass through§叙述路线或流程时，用 through 指明经过的地方，让起点、途经地和终点各有归属。
pass on§描写知识、物品或成本继续传给他人时，保留传递的对象与涉及的人。
pay for§说明费用由谁承担时，以付费的一方为主语，for 后说明购买或资助的项目。
pay off§讨论清偿费用或债务时，指明付清的具体项目；若用于努力见效的意思，主语则是付出的努力。
point to§以迹象、资料或实例支持某项解释时，用 to 指向它所提示的事物。
prepare for§说明提前做准备所针对的未来事项时，在 for 后写出该事项。
protect against§评价防护手段时，against 后写出人们希望避免或减轻的威胁。
protect from§说明保护关系时，列清受保护的一方以及 from 后的危害来源。
provide for§写为某人的生活或需要提供支持时，用 for 引出受支持的人。
qualify for§说明何种人满足取得资源或待遇的条件时，在 for 后交代待遇或机会。
read as§说明同一行为或迹象如何被解读时，as 后给出观察者赋予它的意义。
recover from§描述从损失、困难或疾病中恢复时，from 后指出原来的不利处境。
refer to§解释指代或讨论对象时，用 to 明确所指的人或事物。
rely on§把行动赖以成立的资源或人放在 on 后；这样“依赖”就有了具体对象。
remain in§写某事物继续处于某地或某状态时，in 后给出仍然维持的处境。
replace with§写用什么来替换旧物时，让 with 后面明确指向新物。
respond to§讨论某项做法对问题的回应时，以 to 引出需要回应的情形或信息。
result from§从结果追问原因时，以结果为主语，from 后给出来源。
result in§从原因推向结果时，以原因或行动作主语，in 后写产生的结果。
return to§描述重返原地或恢复某种活动时，to 后明确写出回到的地点或状态。
rise above§写读数上升超过某一门槛时，在 above 后给出用于判断的基准。
rule out§提出行为边界或排除一种解释时，用 rule out 明确被排除的选项。
run along§描写道路或水道的走向时，along 后给出它顺着延伸的地标。
run between§陈述交通线或通道连接的地点时，用 between 引出两端。
run from§交代线状设施或路线的起点时，from 后写出出发处；需要时再补终点。
run through§地图题中写明道路、水路或轨道穿过哪个区域时，through 后给出该区域。
save for§讨论为特定目标储蓄时，在 for 后说明将来要支付的项目。
serve as§介绍设施、经验或制度所起的作用时，在 as 后给出它充当的角色。
set aside§说明为某个目标预留了钱、时间或空间时，写清预留的资源与用途。
set up§介绍一项组织或服务如何建立时，用 set up 接出建立的对象。
settle on§说明比较之后的最终选择时，在 on 后点出选定的办法。
show up§描述问题、差异或人物在某时某地显现时，给出真正出现的对象。
shut down§写某项服务、场所或设备停止运行时，指明被关闭或停止运转的对象。
slow down§描述过程的速度降低时，用 slow down 将节奏变化与实际总量下降区分开。
speak to§交代直接沟通对象时，将被交谈的一方放在 to 后。
specialise in§说明人、企业或地点在哪个领域专门发展时，in 后给出领域或工作。
spend on§讨论钱或时间的用途时，在 on 后写出投入的具体项目。
stand beside§在布局图中以邻近地标确定位置时，beside 后写出紧挨着的对象。
start with§介绍流程或讨论顺序时，with 后写出最先出现的一步或材料。
stay at§在一段时间内数值维持在同一水平时，用 at 引出该水平。
suffer from§交代谁受到哪一问题困扰时，将问题或疾病放在 from 后。
switch to§说明改用一种制度、材料或出行方式时，在 to 后给出更换后的对象。
take away§讨论移除某项负担、选择或物品时，明确写出被拿走的内容与受影响者。
take on§写承担新的任务、角色或责任时，将新承担的事项与 take on 搭配。
take over§叙述控制权或某个位置转到另一方时，用 take over 点明接替者。
talk to§写直接交流时，以 to 给出沟通对象，让对话涉及的人明晰。
tend to§总结一般倾向而非绝对规律时，用 tend to 引出通常出现的行为或结果。
trace to§探查来源时，先确定要解释的现象，再用 to 指出能够追溯到的起点。
turn down§需要说明当事人拒绝了哪项选择时，用 turn down 指明未接受的提议或机会。
turn into§说明事物转成何种形态或产物时用 into 引出新状态；若有施事者，可把原物放在 turn 与 into 之间。
turn to§遇到困难时转而向谁求助或借助何种做法，在 to 后写出新的依靠。
wait for§讨论等待带来的代价时，在 for 后写出必须等待的人、服务或事件。
walk along§交代行人路线时，along 后指出一路顺着的物体或通道。
work on§明确一项工作聚焦的任务或领域时，用 on 接出投入精力的对象。
work with§说明协作关系时，with 后给出合作方、对象或材料。
write about§限定写作或记录的主题时，在 about 后点明主题。
"""
lex = {a.strip():b.strip() for a,b in (line.split("§") for line in lex_raw.strip().splitlines())}

# These broad surfaces are superseded by syntactically identified or disambiguated forms below.
drop_rules = {
    "动词-ing 补充动作", "限定词 + 表示评价的名词", "介词或连接短语 + 动词-ing",
    "关系名词 + between A and B", "For + 人或群体, + 对该群体的判断",
    "both A and B", "either A or B", "whether A or B", "neither A nor B",
    "have to + 动词原形", "on one’s own / by one’s own …",
    "表述替代", "位置介词 + 参照物", "类别 + account for + 数量或份额",
    "一项读数 + against + 另一项读数或指标", "指标名词 + of / stood at + 读数",
    "As a result", "as a result / consequence", "once + 时间或条件从句",
    "表示尝试、计划或选择等的动词 + to do",
    "there + be + 存在的事物或情形",
    "图表 + compare(s) + 比较对象",
}
rules[:] = [r for r in rules if r.label not in drop_rules]

class Hit:
    __slots__=("key","label","use","anchor","score")
    def __init__(self,key,label,use,anchor,score):
        self.key,self.label,self.use,self.anchor,self.score = key,label,use,anchor,score

def readable(s):
    return s.replace(" ,",",").replace(" .",".").strip()

def fragment(t, doc, n=11):
    n=max(n,13)
    words=[x for x in t.subtree if not x.is_punct]
    if not words: return t.text
    first,last=words[0].i,words[-1].i
    if last-first+1<=n: return doc[first:last+1].text.rstrip(" ,;")
    end=first+n
    while end>first+4 and (doc[end-1].tag_ in ("DT","IN","TO","CC","POS","MD","PRP$") or doc[end-1].text in ("-","€","£","$","(","and","the","a")):end-=1
    return doc[first:end].text.rstrip(" ,;")+"…"

def short(s,n=12):
    return " ".join(s.split()[:n])+("…" if len(s.split())>n else "")

def explain(text, seed):
    return text.replace("《例》","“"+seed+"”")

num_rx = re.compile(r"(?:\d|[£€$]|\b(?:half|one|two|three|four|five|six|seven|eight|nine|ten|zero|quarter|quarter[s]?|fifth|third|majority|million|per cent|share|proportion)\b)",re.I)
time_while = re.compile(r"\bwhile (?:it recovers|the bridge is repaired|ordinary trade is interrupted|it can still recover|its wetland is being drained|the system is being repaired|other children can practise|the original garments still have|the staff are away|workers are away|the patient sleeps)\b",re.I)
def reg_hits(en, doc, genre):
    s = clean(en)
    for i,r in enumerate(rules):
        m=r.expr.search(s)
        if not m: continue
        a=m.group().strip()
        l=a.lower()
        if r.label.startswith("Of / Among") and m.start()!=0: continue
        if r.label.startswith("名词 + 介词 + which") and l=="of which" and re.search(r"\b(?:all|both|neither|some|several|none|most|one|two|any)\s+$",s[:m.start()],re.I):continue
        if r.label.startswith("设施 + be") and not re.search(r"\b(road|park|building|station|facility|facilities|rooms?|hall|centres?|centers?|garden|entrance|airports?|terminals?|seating|shops?|playground|seats?|fountain|bridge|paths?|housing|streets?|desks?|railway|library|libraries|harbour|dock|berth|controls|food court|cafe|café|gate|changing rooms|passengers|doctors|workshops?)\b",s,re.I):continue
        if r.label.startswith("变化动词 + from") and re.search(r"last place|first place|second place|third place",a,re.I):continue
        if r.label.startswith("Of / Among") and not en.lstrip().lower().startswith(("of the ","among ")):continue
        key=str(i)
        # Match subtypes that must not migrate across senses or grammatical roles.
        if r.label.startswith("as a result /") and re.match(r"\s+of\b",s[m.end():]): continue
        if r.label.startswith("图表 + show") and (l.startswith("show")): continue
        if r.label.startswith(("lie /","lead /","设施 +","材料或产物 +","in place of","布局中的主语","方位词 +","on / to the left","under the plan","Under the plan","介词 + the + 复合方位")) and genre=="2": continue
        if r.label.startswith(("变化动词","类别 + account","at / towards","排名或步骤","图表 +","数量或价格","the + 最高级 + 指标","a further / the remaining","the most / least","比较项, compared","the other / remaining","位置介词 + 序数","倍数或分数 + as","just over / under","just / only","程度副词 + the same","from 数量","指标名词","the number / amount","between + 数字","about / around","the figure / share","the + 最高级 + 比较","数字","差额或变化","数值 + percentage","一项读数","by + 过去时间点","the corresponding","the most / least","rank /","the remaining")) and genre=="2": continue
        subtype = None
        if r.label.startswith("be able /"): subtype=l.split()[-2]
        if r.label.startswith("(be) worth"):
            rest=s[m.end():].lstrip()
            if re.match(r"more than|less than|as much",rest,re.I):subtype="comparison"
            elif re.search(r"worth \w+ing\b",s,re.I):subtype="ing"
            elif not rest or rest[0] in ".!?":continue
            else:subtype="NP"
        if r.label.startswith("too few /"):
            if l.startswith("no such"):continue
            subtype="too-count" if l.startswith(("too few","too many")) else ("too-mass" if l.startswith(("too little","too much")) else "enough")
        if r.label.startswith("both / each"):subtype=l.split()[0]
        if r.label.startswith("in advance"): subtype=l
        if r.label.startswith("access to"): subtype=l
        if r.label.startswith("in place of"): subtype=l
        if r.label.startswith("meanwhile /"): subtype="meanwhile" if "meanwhile" in l else "contrast"
        if r.label.startswith("Under the plan"): subtype="plan" if l.startswith("under") else l
        if r.label.startswith("measure / aged"): subtype="age" if l.startswith("aged") else "size"
        if r.label.startswith("at least /"): subtype="upper" if l.startswith(("at most","no more")) else "lower"
        if r.label.startswith("at / towards"): subtype=l
        if r.label.startswith("数量或价格"): subtype=None
        if r.label.startswith("a further /"): subtype="remaining" if "remaining" in l else "further"
        if r.label.startswith("方位词 +"): subtype=l.split()[-1]
        if r.label.startswith("动词 + how /"): subtype=l.split()[-2]
        if r.label.startswith("I + 表态动词"): subtype=l.split()[-1]
        if r.label.startswith("beside"): subtype=l
        if r.label.startswith("程度副词 + 比较级"): subtype="small" if l.split()[0] in ("slightly","marginally") else "large"
        if r.label.startswith("just over /") or r.label.startswith("just / only"): subtype="up" if re.search("over|above",l) else "down"
        if r.label.startswith("名词 + to do"): subtype=l.split()[0]
        if r.label.startswith("责任") or r.label.startswith("responsibility /"): subtype=l.split()[0]
        if r.label.startswith("a chance") and not ("chance" in l or "opportunity" in l): continue
        if r.label.startswith("the figure / share"): subtype=next((x for x in ("figure","share","rate","level","number","total") if l.startswith(x)),"")
        if r.label.startswith("介词或"): subtype=l.split()[0]
        if r.label.startswith("be + 形容词"): subtype=next((w for w in l.split() if w in "hard difficult easy impossible possible unlikely unsafe enough essential necessary".split()),"")
        if r.label.startswith("as + 比较"): subtype=l.split()[1]
        if r.label.startswith("by + 动词-ing") or r.label.startswith("without + 动词-ing") or r.label.startswith("before / after"):
            tok=doc.char_span(m.start(),m.end(),alignment_mode="expand")
            if not tok or tok[-1].tag_ != "VBG": continue
            subtype=l.split()[0]
        if r.label.startswith(("be likely",)): subtype="negative" if "unlikely" in l else "positive"
        if r.label.startswith("认知或说明动词"):
            # Direct infinitival questions have a distinct rule.
            if re.match(r"\s+to\b",s[m.end():]): continue
            subtype=l.split()[-1]
        if r.label.startswith("once") and genre=="1" and l.startswith("once a "): continue
        if r.label.startswith("关系名词") and not re.search(" and ",s[m.end():],re.I): continue
        if r.label.startswith("数字限定") or r.label.startswith("数量限定词"):
            if genre=="2":continue
        if r.label.startswith(("the + 最高级 + 比较","表示水平的动词","the + 最高级 + 指标","as + 比较尺度","数值 + percentage","比较级 + than + 数量","上升","比较项, compared","of / Among","Of / Among","相应")) and genre in ("1","2"): subtype=(subtype or "")+genre
        if r.label.startswith("设施 + be") and genre=="X" and not re.search(r"school|road|room|hall|park|wing|wall|entrance|shop|gallery|building|town|theatre|clinic|hospital|path|garden|bank|lane|bridge",s,re.I): continue
        if r.label.startswith("材料或产物") and (genre=="2" or not re.search(r"\b(water|air|oil|fibre|yarn|brick|clay|paper|sugar|glass|flour|wool|plastic|milk|juice|pulp|steam|bottle|metal|material|cane|silk|cocoon|salt|rice|bean|foam|mixture|fuel|vegetation|milk|gelatin|rain|seed|wheel|loaf|cloth|wood|energy|electricity|cable|power|waste|grain|powder|heat|raw|starch|baking|mould|textile)\w*\b",s,re.I)): continue
        if r.label.startswith("in principle") or r.label.startswith("on / to the"): subtype=l
        if r.label.startswith("used to /"):
            if l=="used to" and re.search(r"\b(?:is|are|was|were|be|been|being) (?:also |then |widely )?used to\b",s,re.I): continue
            subtype=l
        if r.label.startswith("数量限定词") and len(a)<3: continue
        if r.label.startswith("数量或价格") and "time" in l: continue
        if r.label.startswith("Suppose / Consider / Imagine") and m.start()!=0: continue
        if r.label.startswith("on one") and not re.search(r"on (?:their|his|her|our|its|my|your) own",l): continue
        if r.label.startswith("变化动词 + from") and re.match(r"rang",l): continue
        if r.label.startswith("give / take / place") and "priority" not in l and "responsibility" not in l: continue
        if r.label.startswith("I agree") and "disagree" in l: subtype="disagree"
        if r.label.startswith("be able /"): pretty=l.split()[-2]+" to + 动词原形"
        elif r.label.startswith("名词 + to do"): pretty=l.split()[0]+" + to do"
        elif r.label.startswith("in advance"): pretty=a+" 作方式或时间状语"
        elif r.label.startswith("方位词 +") or r.label.startswith("材料"): pretty=r.label
        else: pretty=r.label
        used=r.use
        if r.label.startswith("分句 A + whereas"):pretty="whereas 连接两个对照分句"
        if r.label.startswith("材料或产物"):
            pretty="流程中的物料或设备 + is / are + 过去分词"
            used="流程图重在说明物料如何处理、设备如何使用时，让受处理或使用的对象作主语，再用被动形式给出操作。"
        if r.label.startswith("both / each"):
            pretty=("both + 复数名词" if subtype=="both" else "each + 单数名词")
        if r.label.startswith("(be) worth"):
            pretty={"ing":"worth + 动词-ing","comparison":"worth more / less than + 比较参照","NP":"worth + 价值或代价"}[subtype]
        if r.label.startswith("the figure / share") and subtype:pretty="the "+subtype+"(s) for / among + 比较组别"
        if r.label.startswith("too few /"):
            pretty={"too-count":"too many / too few + 可数对象","too-mass":"too much / too little + 不可数的量","enough":"enough + 名词（短语）"}[subtype]
        if r.label.startswith("认知或说明动词"):
            pretty="动词 + "+subtype+" 引导的内容从句"
            used="要说清知道、观察、判断或说明的具体内容，可把 "+subtype+" 引导的分句直接用作宾语。从句保持陈述语序。"
        # Expand regex witnesses cut in the middle of a number or a function word.
        span=doc.char_span(m.start(),m.end(),alignment_mode="expand")
        if span is not None and len(span):
            end=span.end
            while end<len(doc) and (doc[end-1].tag_ in ("TO","DT","IN","POS","MD","PRP$") or doc[end-1].text in ("€","$","£") or doc[end-1].lower_ in ("had","has","have","per","a","an","and","or","of","than","from","to","with","at","be","their","that","just","nearly","approximately","roughly","about","around","over","under") or doc[end].text in ("%","‰") or (doc[end-1].like_num and doc[end].lower_ in ("million","billion","per","tonnes","households","points","years","percent","cent","minutes","metres"))):
                if doc[end].is_punct and doc[end].text not in ("%","‰"):break
                if end>=span.end+7:break
                end+=1
            a=doc[span.start:end].text.strip()
        yield Hit(("r",key,subtype),pretty,used,a,r.base)

DEEP = {
    "gerundsubject":("动词-ing 短语作主语","要评估一项做法，先把它写成 -ing 短语放在主语位置，再用谓语交代它带来的影响。本句评议的起点是《例》。",77),
    "relwho":("人 + who + 谓语","主张只涉及满足特定条件的人时，用 who 从句紧跟该人。这里的《例》帮助读者识别究竟是哪一类人。",74),
    "relthatS":("名词 + that + 谓语的限定性定语从句","名词所指范围较宽时，用 that 从句交代它具有什么特点或能做什么。《例》中的 that 在从句里作主语。",72),
    "relthatO":("名词 + that + 主语 + 谓语","名词在后面的动作中充当宾语时，可用 that 把两个部分接在一起。读《例》时，要把 that 指回前面的名词。",74),
    "relno":("名词 + 省略关系代词的宾语定语从句","先给出受限定的事物，再写谁对它做什么。《例》中从句的宾语由前面的名词提供，因此关系代词可以省略。",76),
    "relwhich":("名词 + which + 定语从句","让 which 承接前文事物，使有关它的动作或特征留在同一句。读《例》时先确定 which 的指代对象。",74),
    "whichcomment":("主句, which + 谓语","需要对前述情况或其中的事物再作补充时，用逗号和 which 从句接上。《例》应有读者能辨认的指代对象。",75),
    "relwhere":("地点或场景名词 + where + 从句","先给出地点或场景，再用 where 补出那里发生什么。《例》中的 where 有上文的地点或情境可指。",74),
    "partnouning":("名词 + 动词-ing 短语作后置定语","把正在进行的动作或持续的特征紧接在名词后，便可界定哪一个人或事物。《例》中的分词动作属于该名词。",77),
    "partnouned":("名词 + 过去分词短语作后置定语","需要写明某个对象受到的处理、所处的状态或被限定的范围时，可在名词后放过去分词短语。本句的限定成分是《例》。",76),
    "adjuncting":("主句, 动词-ing 短语","先完成主要陈述，再用逗号后的 -ing 短语补充同一主体伴随的动作或带出的结果。《例》要能与主句建立明确联系。",77),
    "iffront":("If + 条件, 主句","先给出假设，再推演它会产生的后果。把《例》放在结论前，读者能先判断这项论证适用于什么情形。",72),
    "ifback":("主句 + if + 条件","先写结果或建议，再收窄它成立的范围。《例》交代了读者不能省略的前提。",72),
    "whenfront":("When + 时间或情境从句, 主句","把触发事件或适用情境放在前面，读者读到主句时已知道“在什么时候”。本句先设定《例》。",71),
    "whenback":("主句 + when + 时间或情境从句","先说明主要判断，再用《例》补出它发生的时点或适用的情境。when 后面应有自己的谓语。",71),
    "once":("once + 完整从句","某一步完成或条件达到后，局面才发生变化。用《例》标出这个起点，再由主句说明此后会怎样。",83),
    "wherecond":("Where + 情境从句, 主句","谈一类地方或制度时，先列出它们共有的条件，再给出限于此类情形的判断。本句从《例》所说的条件出发。",79),
    "because":("主张或结果 + because + 原因","前后两部分需要因果联系时，用 because 交代理由。《例》应能回答主句引出的“为什么”。",69),
    "since":("主句 + since + 理由","当理由可以作为理解主句的依据时，用 since 引出完整分句。此处《例》是解释主张的理由。",76),
    "whilecontrast":("分句 A, while 分句 B（并举两方面）","在同一比较框架内切换对象或侧面时，用 while 接上另一项。《例》在这里并举或对照两方面。",77),
    "whiletime":("主句 + while + 同时发生的事","两个动作或状态在时间上重合时，while 从句给主句划出持续的时段。本句的时间背景是《例》。",85),
    "whileing":("主句 + while + 动词-ing","同一行动者同时承担另一项行动或顾及另一项目标时，用 while 后的 -ing 短语接续。《例》与前面的行动共享主体。",80),
    "after":("after + 完整时间从句","需要先确定一件事已经发生，再写后续安排时，以 after 引出先发生的事。这里的时间标记是《例》。",74),
    "before":("before + 完整时间从句","安排动作次序时，以 before 引出相对较晚的事件。《例》提供主句行动的时间界限。",74),
    "withheld":("with + 名词 + 动词-ing","同一句需要补一个有自己执行者的背景动作时，用 with 引出该执行者，再用 -ing 短语写它在做什么。这里是《例》。",80),
    "withpart":("with + 名词 + 过去分词","主句之外还需说明某个对象处在被处理或已完成的状态时，可用 with 短语压缩说明。本句补充的是《例》。",80),
    "withfigure":("主句, with + 名词和细节","主句先给总体特点，再用逗号后的 with 短语补充伴随情况、位置或具体读数。《例》要能直接支持前面的概括。",70),
    "quantcomp":("数量差 + 比较级 + than + 参照项","比较时可将差多少直接放在比较级前，再用 than 明确参照物。本句用《例》交代比较的尺度和方向。",83),
    "purpose":("主要动作 + to do 表目的","两个动作的执行者相同，而且后一个是实施前一个的目的时，用不定式压缩“为了……”的说明。《例》指出行动目标。",71),
    "subjectwh":("What + 分句 + 谓语","要把一整件事作为评议对象时，可用 what 从句作主语。先读《例》确定所指，再读主句作出的判断。",80),
    "modalpass":("情态动词 + be + 过去分词","当重点是某事应当、可以或可能受到怎样的处理时，让它作主语；情态动词给语气，被动结构给处理方式。这里用了《例》。",73),
    "progpass":("be + being + 过去分词","若某物正在接受处理，用 being 保留进行的意思，过去分词写处理内容。《例》把焦点放在正在经历这一过程的对象上。",82),
    "perfpass":("have / has / had + been + 过去分词","着眼于截至参考时点已发生的处理或改变时，用完成时被动结构。《例》将焦点放在改变或其留下的结果上。",77),
    "pastperfect":("had + 过去分词","叙述视点已经在过去，需要再向前回看时，用过去完成时区分两个层次。《例》写的是截至该过去时点已发生的事情。",72),
    "rhetbut":("完整分句 + but + 完整分句","写完一种情况后，若另一事实会限制、修正或对照它，可用 but 单列第二个分句。《例》给出了转折后的内容。",69),
    "rhetyet":("分句 / 陈述 + yet + 转折内容","在读者可能由前项得到一个预期时，以 yet 引出与该预期相抵的事实或判断。本句转向《例》。",73),
    "rhetso":("原因分句, so + 结果分句","先交代事实，再把由它推出的直接结果放在 so 之后。这里《例》承接的是前一分句的原因。",75),
    "twopred":("同一主语 + 并列的两个动作","一个行动者承担两项相关行动时，共用主语，再用 and 连接两个谓语。本句把《例》放在同一主语下，读者可看出两项行动的归属。",65),
    "twoN":("both A and B（同一语法位置）","当同一个判断同时覆盖两个对象或做法时，用 both 和 and 标明边界。《例》中的两项应能分别接入原句同一位置。",78),
    "eitherN":("either A or B（两个选项）","需要列明两种备选情况时，用 either 和 or 连接在同一位置上都说得通的成分。这里列出的选项见《例》。",79),
    "neitherN":("neither A nor B（两项都排除）","同一个否定同时落在两项上时，用 neither 和 nor 对称连接。《例》给出的两个对象都被排除。",80),
    "whetherChoice":("whether A or B","需要辨别两种可能，或说明无论哪种情形结论都成立时，用 whether 与 or 明确写出选择。这里的分歧见《例》。",79),
    "forpersp":("For + 人或群体, + 对该群体的判断","同一安排会给不同人带来不同影响时，把观察角度提前。《例》指出紧随其后的判断落在谁身上。",74),
}

inf_uses = {
    "learn":"把逐渐学会的行动紧接在 learn 后；这样读者能看到获得的是哪种能力。",
    "need":"说明必需采取的行动时，用 need to 写清当事人需要做什么，再说明需求来自哪里。",
    "want":"描述动机时，用 want to 把愿望落实到想实施的动作上。",
    "hope":"说明希望实现但尚未确定的行动时，把目标放在 hope 后的不定式里。",
    "expect":"描述行动者预期自己将做什么时，将预期的行动紧跟在 expect 后。",
    "struggle":"某项具体行动难以完成时，用 struggle to 描述困难所在，而不是笼统说处境很难。",
    "fail":"结果未能达到目标时，在 fail 后写出没有实现的行动，读者即可辨认损失。",
    "plan":"把尚未实施的打算写成 plan to 加具体行动，可将规划与已建成的状态区分开。",
    "intend":"交代原先意图时，用 intend to 点出计划采取的行动，后文可核对它是否实现。",
    "choose":"讨论选择时，choose to 明确当事人主动选了哪项行动。",
    "decide":"说明抉择的结果时，在 decide 后写出最终决定采取的具体行动。",
    "manage":"若过程有困难但成功完成，用 manage to 点出实际办到的事情。",
    "try":"描述一次努力时，用 try to 点出努力要达到的目标，成功与否由其余信息说明。",
    "seek":"提出某人或某政策试图实现的目标时，在 seek 后用不定式写出目标行动。",
    "tend":"概括一般倾向而非每次必然发生的事实时，用 tend to 引出常见行为。",
    "offer":"表达主动提出做某事时，把提议者放在主语位置，在 offer 后用不定式写出提议内容。",
    "refuse":"拒绝涉及一个动作时，用 refuse to 指明拒绝的人和被拒绝的行动。",
    "arrange":"要说明预先作出的实际安排时，用 arrange to 接要办的事情。",
    "afford":"讨论资源或经济条件是否允许时，在 afford 后面点出负担得起的行动。",
    "help":"说明怎样协助实施一个行动时，把受帮助的目标动作放在 help 后面。",
    "appear":"证据只足够支持初步观察时，以 appear to 描述表面迹象，再保留判断余地。",
    "seem":"对可观察迹象作谨慎判断时，用 seem to 说明看起来正在发生什么。",
}
caus = {
    "allow":("allow + 对象 + to do","某种安排使一个人或对象获得行动的可能时，用 allow 连接条件、受益者和具体行动。"),
    "enable":("enable + 对象 + to do","解释一个条件怎样赋予某人行动能力时，先写受影响者，再用 to 引出原本难以完成的行动。"),
    "encourage":("encourage + 人 + to do","说明措施如何影响动机时，先写受到鼓励的人，再写希望他们采取的行动。"),
    "require":("require + 人 + to do","写规则对谁提出什么要求时，把承担者置于 require 后，再用 to 说清被要求的行动。"),
    "help":("help + 人 / 事物 + (to) do","写支持措施时，先交代受到帮助的是谁，再写它使什么行动更容易实现。help 后的不定式可以省 to。"),
    "force":("force + 对象 + to do","描述外部压力如何迫使人行动时，force 后先写承受压力的一方，再写被迫采取的行动。"),
    "ask":("ask + 人 + to do","转述一项请求时，在 ask 后依次写接受请求者和被要求做的事。"),
    "persuade":("persuade + 人 + to do","说明说服的效果时，先写被说服的人，再写因此采取的行动。"),
    "teach":("teach + 人 + to do","解释教育内容时，写明谁接受指导，再用不定式说明希望学会哪项具体本领。"),
    "equip":("equip + 人 + to do","交代某种经验怎样使人具备完成任务的能力时，在人之后用 to 写出任务。"),
    "permit":("permit + 对象 + to do","讨论许可范围时，在 permit 后写获得许可的一方，再用不定式指明允许的行动。"),
    "lead":("lead + 人 + to do","用来解释某一条件怎样促使人采取下一步行动；受影响者在前，具体行动在后。"),
    "expect":("expect + 对象 + to do","说明对某一方的预期时，以 expect 连接该对象与预期行动。"),
}
objadj = {
    "make":("make + 宾语 + 形容词","需要说明某项行动使另一个对象变成怎样时，宾语后直接接结果性质；本句写成《例》。"),
    "keep":("keep + 宾语 + 形容词","提出维持某种状态的做法时，让宾语后面的形容词给出要保持的状态。本句写成《例》。"),
    "leave":("leave + 宾语 + 形容词或过去分词","解释某项行动留下什么状态时，把承受结果的对象和结果补语并列在 leave 之后。这里是《例》。"),
    "find":("find + 宾语 + 形容词","评价某个对象的使用体验或可行性时，在 find 后同时交代被评价的对象和所得判断。本句用《例》表达。"),
}
def deep_hits(doc, genre):
    en=clean(doc.text); low=en.lower()
    def mk(k,a,key=None,bump=0):
        label,use,score=DEEP[k]
        return Hit(("d",k,key),label,explain(use,a),a,score+bump)
    for t in doc:
        lem=t.lemma_.lower(); w=t.lower_; kids=list(t.children); kiddep={c.dep_ for c in kids}
        if lem in inf_uses and t.pos_=="VERB":
            for ch in kids:
                if ch.dep_ in ("xcomp","ccomp") and any(c.lower_=="to" and c.dep_=="aux" for c in ch.children) and not any(c.dep_ in ("nsubj","nsubjpass") for c in ch.children) and not any(c.dep_ in ("dobj","dative","iobj") for c in kids if c.i<ch.i):
                    a=doc[t.i:min(ch.i+1,t.i+7)].text
                    yield Hit(("inf",lem),lem+" + to do",inf_uses[lem],a,79 if lem not in ("help","want","try","need") else 72)
        if lem in caus and t.pos_=="VERB":
            for ch in kids:
                if ch.dep_ not in ("xcomp","ccomp") or ch.pos_!="VERB": continue
                subject=next((c for c in ch.children if c.dep_ in ("nsubj","nsubjpass")),None)
                if subject is None: subject=next((c for c in kids if c.dep_ in ("dobj","dative","iobj") and c.i<ch.i),None)
                if subject is None or subject.i<t.i: continue
                if not any(c.lower_=="to" and c.dep_=="aux" for c in ch.children) and not (lem=="help" and ch.tag_=="VB"): continue
                a=doc[t.i:min(ch.i+1,t.i+12)].text
                lab,ins=caus[lem];yield Hit(("caus",lem),lab,ins+"这里用到“"+a+"”。",a,87)
        if lem in objadj and t.pos_=="VERB":
            for ch in kids:
                if ch.dep_ not in ("ccomp","xcomp","acomp","oprd","advcl") or ch.pos_ not in ("ADJ","VERB") or ch.i<=t.i: continue
                if ch.tag_ not in ("JJ","JJR","JJS","VBN"): continue
                obj=next((c for c in ch.children if c.dep_ in ("nsubj","nsubjpass")),None)
                if obj is None: obj=next((c for c in kids if c.dep_=="dobj" and t.i<c.i<ch.i),None)
                if obj is None or obj.i<=t.i: continue
                if any(x.lower_ in ("while","until","when","although","whereas","if","because","since","whenever","once") for x in doc[t.i+1:ch.i]):continue
                if lem=="make" and obj.lower_=="it" and any(x.lower_=="to" for x in doc[ch.i+1:ch.i+7]):continue
                a=doc[t.i:min(ch.i+1,t.i+12)].text
                lab,ins=objadj[lem]; yield Hit(("objadj",lem),lab,explain(ins,a),a,87)
        if t.pos_=="VERB":
            for ch in kids:
                if ch.dep_ not in ("prep","prt","agent","advmod") or ch.i<=t.i: continue
                k=lem+" "+ch.lower_
                if k not in lex: continue
                if k in ("account for","make up") and (genre=="2" or not num_rx.search(en)): continue
                if k in ("get to","pay off","live on","show up","take on","read as","flow from","take over","come from","bring in","go into","point to","go through","pass on","leave behind"): continue
                if k=="stay at" and not num_rx.search(en): continue
                if k in ("pay for","spend on") and (re.search(r"\bon (?:their|his|her|our|the|its|my) way\b",en,re.I) or re.search(r"pay taxes for (?:longer|years)",en,re.I)):continue
                if k=="run from" and re.search(r"manufacturing sequence|process|period|stages|range",en,re.I):continue
                if k in ("work with","pay for","turn to","look for","listen to") and ch.i-t.i>2:continue
                if k=="turn to" and any(x.dep_=="prt" or x.lower_ in ("off","on","down","up") for x in kids if x.i<ch.i):continue
                if k=="account for" and ("by" in [x.lower_ for x in t.children] or any(x.dep_=="auxpass" for x in t.children)):continue
                typ=None
                if k=="compare with":
                    if (t.tag_=="VBN" and not any(x.dep_=="dobj" for x in kids)) or any(x.dep_=="auxpass" for x in kids):typ="part"
                    else:typ="active"
                if k=="fit around":
                    typ="transitive" if any(x.dep_=="dobj" for x in kids) else "intransitive"
                if k=="spend on":typ="passive" if any(x.dep_=="auxpass" for x in kids) or t.tag_=="VBN" and len(kids)>0 and t.dep_=="acl" else "active"
                if k in ("lead to","lie in","fall on","return to","move from","turn into","stand beside","meet at"): typ=genre
                if k=="rule out" and "rule" not in w: continue
                a=doc[t.i:min(ch.i+1,t.i+8)].text
                if ch.i-t.i>7: a=t.text+" … "+ch.text
                lab=lem+" "+(" … " if ch.i-t.i>1 else "")+ch.lower_+" + 对象" if ch.dep_=="prep" else lem+" "+ch.lower_
                if k in ("come last","come next","end up","fall behind"): lab=k
                lab=lab.replace("  … "," … ")
                if k=="account for":lab="account for + 数量或份额"
                if k=="fit around": lab="fit + 活动 + around + 既有安排" if typ=="transitive" else "fit around + 既有安排"
                if k=="compare with": lab="compare A with B" if typ=="active" else "compared with + 参照项"
                if k=="spend on": lab="spend + 钱或时间 + on + 用途" if typ=="active" else "资金或时间 + be spent on + 用途"
                yield Hit(("lex",k,typ),lab,lex[k],a,83 if k not in ("return to","look for","pay for","start with","move from","listen to") else 76)
        if t.tag_=="VBG" and t.dep_ in ("csubj","csubjpass") and t.head.pos_ in ("VERB","AUX","ADJ") and t.left_edge.i==t.i and not any(x.dep_ in ("nsubj","nsubjpass","mark","expl") for x in kids):
            a=fragment(t,doc,9);yield mk("gerundsubject",a)
        if t.dep_=="acl" and t.head.pos_ in ("NOUN","PROPN","PRON") and t.i>t.head.i:
            if (t.tag_ in ("VBG","VBN") and t.head.i>=0 and t.i-t.head.i<=3
                and (t.left_edge.i==t.i or all(x.tag_ in ("RB","RBR","RBS") for x in doc[t.left_edge.i:t.i]))
                and all(x.tag_ in ("RB","RBR","RBS") for x in doc[t.head.i+1:t.i])
                and not kiddep.intersection(("aux","auxpass","nsubj","nsubjpass","mark","expl"))
                and t.head.head.lower_ not in ("with","without")
                and t.lemma_ not in ("be","earn","rank","follow","remain","suggest","argue","lack","mean")
                and (t.i==0 or doc[t.i-1].tag_!="VBG")):
                yield mk("partnouning" if t.tag_=="VBG" else "partnouned",fragment(t,doc,8))
        if t.dep_=="relcl" and t.head.pos_ in ("NOUN","PROPN","PRON","NUM"):
            word=next((c for c in kids if c.lower_ in ("who","that","which","where","whom") and c.i<t.i),None)
            comma=any(c.text=="," for c in doc[t.head.i+1:t.i])
            if word is not None and word.lower_=="who" and word.dep_ in ("nsubj","nsubjpass"): yield mk("relwho",fragment(t,doc,9))
            if (word is not None and word.lower_=="that" and word.dep_ in ("nsubj","nsubjpass","dobj")
                and (word.dep_!="dobj" or (not any(x.dep_=="dobj" and x.i!=word.i for x in kids)
                  and t.head.lemma_ not in ("time","moment","year","day","reason","proof","evidence","fact","claim","argument","feeling","belief","view","idea","possibility","assumption","decision","worry")
                  and t.lemma_ not in ("rise","fall","grow","happen","come","exist","change","remain","increase","decrease","appear","seem","be","wait","work","retire")))): yield mk("relthatO" if word.dep_=="dobj" else "relthatS",fragment(t,doc,9))
            if word is not None and word.lower_=="which" and word.dep_ in ("nsubj","nsubjpass","dobj"): yield mk("whichcomment" if comma else "relwhich",fragment(t,doc,9))
            if word is not None and word.lower_=="where" and t.head.lemma_.lower() in {"area","city","centre","center","tank","mill","hall","sea","river","country","nation","town","village","district","room","site","factory","place","point","ridge","zone","chamber","region","market","evaporator","wing","school","office","road","station","corner","theatre","reservoir","sweden","denmark","museum","valley","machine","table","cell","yard","dock","workplace","street","part","stage","unit","fields","field","farm","land","department","home","gallery","hospital"}: yield mk("relwhere",fragment(t,doc,9))
            trans={"buy","need","make","spend","give","find","take","use","expect","recognise","miss","offer","know","learn","keep","mean","provide","produce","want","receive","share","protect","earn","reach","pay","do","choose","develop","bring","retain","read","lose","face","see","have","write","get","say","trust","enjoy","accept","create","count","meet","ask","value","understand","place","charge","publish","hold","eat","release","raise","anticipate","teach","carry","serve","fear","report"}
            if word is None and t.head.lemma_.lower() not in ("time","day","year","month","week","moment","period","place","situation","point","reason","way") and not kiddep.intersection(("ccomp","xcomp","advcl")) and t.lemma_ in trans and kiddep.intersection(("nsubj",)) and not kiddep.intersection(("dobj","attr","oprd")) and not any(c.tag_ in ("WP","WDT","WRB") for c in t.subtree) and not comma:
                yield mk("relno",fragment(t,doc,8))
        if t.tag_=="VBG" and t.dep_ in ("advcl","xcomp") and t.i and doc[t.i-1].text=="," and t.head.i<t.i and not any(c.dep_ in ("nsubj","nsubjpass") for c in kids):
            yield mk("adjuncting",fragment(t,doc,9))
        if t.dep_=="mark" and t.head.pos_ in ("AUX","VERB","ADJ") and t.head.dep_ in ("advcl","conj","acl","relcl","ccomp","pcomp"):
            a=fragment(t.head,doc,10)
            if w in ("if","when") and t.head.dep_=="advcl" and (not t.i or doc[t.i-1].lower_ not in ("as","even","only","out","see","know")):
                yield mk(w+("front" if t.i==0 else "back"),a,genre if w=="when" else None)
            if w=="once" and t.head.dep_=="advcl": yield mk("once",a)
            if w=="because" and t.head.dep_=="advcl": yield mk("because",a)
            if w=="since" and genre=="2" and t.head.dep_=="advcl" and any(c.tag_ in ("MD","VBP","VBZ") for c in t.head.subtree): yield mk("since",a)
            if w=="where" and t.i==0 and t.head.dep_=="advcl": yield mk("wherecond",a)
            if w=="while" and t.head.dep_=="advcl":
                if time_while.search(low) and t.head.tag_!="VBG": yield mk("whiletime",a)
                elif t.head.tag_=="VBG" and "while buying fresh coffee" not in low and "while keeping several course formats" not in low and not any(c.dep_ in ("nsubj","nsubjpass") for c in t.head.children): yield mk("whileing",a)
                elif t.i and doc[t.i-1].text=="," and not time_while.search(low): yield mk("whilecontrast",a)
            if w in ("after","before") and t.head.dep_=="advcl" and any(c.dep_ in ("nsubj","nsubjpass") for c in t.head.children): yield mk(w,a)
            if w=="whether" and any(c.lower_=="or" for c in t.head.subtree): yield mk("whetherChoice",a)
        if t.lower_=="with" and t.dep_=="prep" and t.i and doc[t.i-1].text==",":
            if any(c.dep_=="pcomp" and c.tag_=="VBG" and any(x.dep_ in ("nsubj","nsubjpass") for x in c.children) for c in kids): yield mk("withheld",fragment(t,doc,9))
            elif any(c.dep_ in ("pcomp","ccomp") and c.tag_=="VBN" for c in kids): yield mk("withpart",fragment(t,doc,9))
            elif any(c.dep_=="pobj" for c in kids):
                a=fragment(t,doc,16)
                typ="number" if re.search(r"\d|per cent|shares?|figures?|rate[s]? of|a (?:fifth|third|quarter)|half",a,re.I) else "layout" if genre=="1" else "details"
                yield mk("withfigure",a,typ)
        if t.tag_=="VB" and t.dep_=="advcl" and t.head.pos_=="VERB" and any(c.lower_=="to" and c.dep_=="aux" for c in kids) and not any(c.lower_ in ("only","as","enough") or c.dep_ in ("nsubj","nsubjpass") for c in kids):
            pass  # An attested to-infinitive alone does not determine purpose.
        if w=="what" and t.i==0 and t.head.dep_ in ("csubj","csubjpass") and t.head.i>0: yield mk("subjectwh",fragment(t.head,doc,10))
        if t.tag_=="VBN" and t.dep_ not in ("amod","compound"):
            aux=[c for c in kids if c.dep_ in ("aux","auxpass")]
            if any(c.tag_=="MD" for c in aux) and any(c.lower_=="be" for c in aux):
                beg=min(c.i for c in aux);yield mk("modalpass",doc[beg:t.i+1].text)
            if any(c.lower_=="being" for c in aux) and any(c.lemma_=="be" and c.lower_!="being" for c in aux): yield mk("progpass",doc[min(c.i for c in aux):t.i+1].text)
            if any(c.lower_=="been" for c in aux) and any(c.lemma_=="have" for c in aux) and not any(c.tag_=="MD" for c in aux): yield mk("perfpass",doc[min(c.i for c in aux):t.i+1].text)
            elif any(c.lower_=="had" for c in aux): yield mk("pastperfect",doc[min(c.i for c in aux):t.i+1].text,genre)
        if t.pos_ in ("VERB","AUX") and t.dep_=="conj" and t.i>t.head.i and t.head.pos_ in ("VERB","AUX"):
            cc=next((c for c in doc[t.head.i+1:t.i] if c.lower_ in ("but","and","or","yet","so") and c.head.i==t.head.i),None)
            if cc is not None:
                if cc.lower_ in ("but","yet","so") and any(c.dep_ in ("nsubj","nsubjpass","csubj") for c in kids): yield mk({"but":"rhetbut","yet":"rhetyet","so":"rhetso"}[cc.lower_],fragment(t,doc,9))
                elif cc.lower_=="and" and not any(c.dep_ in ("nsubj","nsubjpass","csubj") for c in kids) and any(c.dep_ in ("nsubj","nsubjpass","csubj") for c in t.head.children):
                    typ = ("pass" if any(x.dep_=="auxpass" for x in t.head.children) else ("state" if t.head.lemma_=="be" or t.lemma_=="be" else "active"))
                    if t.head.text=="attempts" and t.text=="correct":continue
                    if bool(any(x.dep_=="auxpass" for x in t.head.children))!=bool(any(x.dep_=="auxpass" for x in kids)) and any(x.dep_=="auxpass" for x in kids):continue
                    yield mk("twopred",t.head.text+" … and "+t.text,typ)
        if w in ("both","neither","either") and t.dep_ in ("preconj","det","advmod"):
            cor={"both":"and","neither":"nor","either":"or"}[w]
            f=next((c for c in doc[t.i+1:min(len(doc),t.i+17)] if c.lower_==cor and c.dep_=="cc" and (c.head==t.head or c.head.head==t.head) and any(x.dep_=="conj" for x in c.head.children)),None)
            if f is not None: yield mk({"both":"twoN","neither":"neitherN","either":"eitherN"}[w],doc[t.i:min(f.i+4,len(doc))].text)
        if w=="for" and t.i==0 and re.match(r"For (?:a |an |the |many |some |most |those |someone |anyone |families|households|people|workers|residents|students)",en):
            if any(x.text=="," for x in doc[:min(17,len(doc))]) and (genre=="2" or re.match(r"For (?:a family|a parent|someone|a resident|many people|students)",en,re.I)):
                yield mk("forpersp",fragment(t,doc,8))

def records():
    sources=[]
    for id,d in docs.items():
        n=0
        for pn,P in enumerate(d["paragraphs"]):
            for sn,s in enumerate(P):
                n+=1
                zh="".join(p["zh"].strip() for p in s["parts"])
                sources.append(dict(id=id,n=n,p=pn,s=sn,genre=id[-1],en=s["en"],zh=zh,kind="范文"))
    extras=[]
    for id,d in audit.items():
        for i,t in enumerate(d["syntax"]):
            extras.append(dict(id=id,n=i+1,p=-1,s=-1,genre=id[-1],en=t["example"],zh=t["zh"],kind="换题例句",model=t["sentence"]))
    for i,r in enumerate(rules):
        if r.pair is not None:
            en,zh=r.pair
            extras.append(dict(id="",n=i+1,p=-1,s=-1,genre="1" if num_rx.search(en) or re.search(r"plot|plan|chart|road|reservoir",en,re.I) else "2",en=en,zh=zh,kind="自拟例句"))
    return sources,extras

def eligible_strength(x):
    en=x["en"]; words=en.split(); score=0
    if len(words)<8: score-=12
    if 10<=len(words)<=25: score+=8
    if len(words)>37: score-=8
    if len(words)>48: score-=12
    if x["kind"]=="换题例句": score+=12
    if x["kind"]=="自拟例句": score+=10
    if re.match(r"^(?:(?:At|By|In|On|For|Over|During|Under|With) (?:that|this|these|those|the other|its|their|the same)|It\b|They\b|This\b|Those\b|These\b|That\b|Such\b|Both\b|He\b|She\b|Its\b|Their\b|The latter|The former|The other|The same|The combined|The corresponding|There too|Taken together, these|A further|Another [\d£$€]|By then)",en): score-=37
    if re.search(r"\b(?:them|they|that (?:case|same|reason|claim|household|family|arrangement|group|choice|route)|those (?:circumstances|cases|groups|conditions)|this (?:change|approach|case|measure|reason|risk|situation|argument)|the (?:former|latter|corresponding|second resident's)|these (?:two|three|groups|figures))\b",en,re.I): score-=6
    if en.startswith(("I would therefore","I therefore","Overall,","On balance")):score-=4
    return score

def sim(a,b):
    wa=set(re.findall(r"[a-z]{4,}",a.lower())); wb=set(re.findall(r"[a-z]{4,}",b.lower()))
    return len(wa&wb)/max(1,min(len(wa),len(wb)))

def main():
    import spacy
    nlp=spacy.load("en_core_web_sm",disable=["ner"])
    sources,extras=records(); allrows=sources+extras
    corpus=list(nlp.pipe([clean(r["en"]) for r in allrows],batch_size=96))
    bykey=collections.defaultdict(list)
    for i,(r,sp) in enumerate(zip(allrows,corpus)):
        hits={}
        for h in (*reg_hits(r["en"],sp,r["genre"]),*deep_hits(sp,r["genre"])):
            if h.key not in hits or len(h.anchor)>len(hits[h.key].anchor):hits[h.key]=h
        r["hits"]=hits
        r["good"]=eligible_strength(r)
        for k in hits: bykey[k].append(i)
    if "--keys" in sys.argv:
        ks=collections.Counter()
        for r in sources:
            for k in r["hits"]: ks[k]+=1
        for k,n in ks.most_common():
            if n>1: print(n, allrows[bykey[k][0]]["hits"][k].label,k)
        return
    rng=random.Random(12)
    chosen={}
    proof={}
    missing=[]
    usage=collections.Counter()
    local=collections.defaultdict(collections.Counter)
    local_ex=collections.defaultdict(set)
    for i,r in enumerate(sources):
        id,n,en=r["id"],r["n"],r["en"]
        if (id,n) in manual:
            p,u,e,z,f=manual[id,n]
            chosen[id,n]=dict(en=en,pattern=p,use=u,example=e,zh=z,**{"from":f})
            usage[e]+=1;local_ex[id].add(e)
            continue
        opts=[]
        for k,h in r["hits"].items():
            for j in bykey[k]:
                if j==i:continue
                x=allrows[j]; e=x["en"]
                if (r["id"]==x["id"] and x["kind"]=="范文") or e==en or e in local_ex[id]: continue
                if usage[e]>=3: continue
                # Witnesses from another question share the actual structural key.
                score=h.score + x["good"]*.33 - usage[e]*14 - local[id][k]*10
                if not x["id"]: score+=2
                if x["kind"]=="换题例句" and x["id"]==id and sim(en,x.get("model",""))>.36: score+=12
                if x["kind"]=="换题例句" and x["id"]==id and en==x.get("model"): score+=9
                # Keep examples readable in isolation, even for very frequent forms.
                if x["good"] < -12: score-=7
                if r["genre"]==x["genre"]:score+=1.5
                if sim(en,e)>.70: score-=13
                opts.append((score+rng.random()*3,h,x))
        if not opts:
            missing.append((id,n,en,[(h.label,len(bykey[h.key])) for h in r["hits"].values()]))
            continue
        best,h,x=max(opts,key=lambda v:v[0]); use=h.use
        proof[id,n]=(h.key,h.anchor,x["hits"][h.key].anchor,x["en"])
        if h.key[0] in ("r","lex","inf") and len(h.anchor.strip())>=4 and h.anchor.lower() not in ("whereas","although","since","despite","unless","because","whose","such as","as well as","on balance"):
            if (len(h.anchor.split())<=11 and not use.endswith("本句。")
                and not (h.key[0]=="r" and (h.label.startswith(("whereas","although","only if","as soon as","provided","as long as","even if","even though","认知","动词 + which","动词 + when","动词 + how","动词 + who","动词 + what","动词 + why","动词 + whether","数值 +","地点, where")) or re.search(r"\b(?:a|an|the|just|approximately|about|around|had|have|has|were|are|as|from|who|how|why|to|where|that|old|small|in|by|which|will|their|or)$",h.anchor,re.I)))):
                use += "句中用的是“"+h.anchor+"”。"
        f=x["id"]+" "+x["kind"] if x["id"] else x["kind"]
        chosen[id,n]=dict(en=en,pattern=h.label,use=use,example=x["en"],zh=x["zh"],**{"from":f})
        local[id][h.key]+=1; usage[x["en"]]+=1;local_ex[id].add(x["en"])
    for ident, (pat, why, ex, zh, provenance) in final_cards.items():
        if ident not in chosen: continue
        chosen[ident].update(pattern=pat, use=why, example=ex, zh=zh, **{"from":provenance})
        proof.pop(ident,None)
    for ident in proof:
        row=chosen[ident]
        if row["pattern"].startswith("access to /"):
            row["pattern"]="access to + 资源、场所或服务"
            a=re.search(r"access to (earlier blood tests|the city hospital|its instructions|food from other countries|a small urban site|a small urban plot|a small plot|a small area|food|a [\w-]+ [\w-]+ [\w-]+)",row["en"],re.I)
            row["use"]="讨论一种资源、场所或服务能否实际获得时，以 access 作名词，用 to 引出能够取得或进入的对象。"
            if a:row["use"]+="这里写的是“"+a.group()+"”。"
        def tidy_witness(m):
            quote=m.group(1)
            if quote.count("(")>quote.count(")"): quote=quote[:quote.rfind("(")].rstrip()
            quote=re.sub(r"[,:;]$","",quote).strip()
            if re.search(r"\b(?:the|a|an|or|and|from|his|its|for|per|which|of|to|with)$",quote,re.I):quote=quote+" …"
            return "“"+quote+"”"
        row["use"]=re.sub(r"“([^”]+)”",tidy_witness,row["use"])
    usage=collections.Counter(x["example"] for x in chosen.values())
    if "--proof" in sys.argv:
        rx=re.compile(sys.argv[sys.argv.index("--proof")+1])
        for (id,n),(key,sa,ea,ex) in proof.items():
            row=chosen[id,n]
            if rx.search(row["pattern"]):print(id,n,row["pattern"],"|",sa,"<>",ea,("| "+ex if "--full" in sys.argv else ""))
        return
    if "--diagnose" in sys.argv or "--list" in sys.argv or missing:
        print("assigned",len(chosen),"missing",len(missing),"uniqueExamples",len(usage),"reuse",dict(collections.Counter(usage.values())))
        for id,n,en,ks in missing: print(id,n,en,"||",",".join(k+":"+str(v) for k,v in ks))
    if "--list" in sys.argv:
        for (id,n),r in chosen.items():
            if len(sys.argv)<=2 or id.startswith(sys.argv[-1]): print(id,n,r['pattern'],'||',r['en'],'||',r['example'])
    if "--diagnose" in sys.argv or "--list" in sys.argv:return
    for id,d in docs.items():
        n=0;pars=[];complete=True
        for P in d["paragraphs"]:
            para=[]
            for s in P:
                n+=1; row=chosen.get((id,n))
                if row is None:
                    complete=False
                    continue
                assert row["en"]==s["en"] and row["en"]!=row["example"] and all(row[q].strip() for q in ("en","pattern","use","example","zh","from"))
                para.append(row)
            pars.append(para)
        if complete:write(id,pars)
    if missing: sys.exit(1)

def cards(block):
    for line in block.strip().splitlines():
        ident, instruction, use, en, zh = line.split("§")
        id, n = ident.rsplit("/",1)
        manual[id,int(n)]=(instruction,use,en,zh,"自拟例句")


cards("""
10-1-2/5§take place before + 完整分句§要强调学习先于惩戒发挥作用，可把先发生的活动作主语，用 take place before 接出后一事件。§The first consultation takes place before the council chooses a site.§首次咨询在市议会选定地点之前举行。
10-1-2/18§on one’s own 表示单凭自身§句末的 on their own 说明解释和示范单独使用就能奏效，their 回指并列的两个方法。§Reminders rarely change travel habits on their own.§单靠提醒很少能改变出行习惯。
10-2-1/10§变化动词 + 程度副词, from A to B§grew 交代方向，substantially 判断幅度，再用起止值支持这个判断。读者也能自己核算增加了多少。§Online bookings increased substantially, from 800 a month to 3,200.§网上预订量大幅增加，从每月800笔升至3,200笔。
10-3-1/5§数量差 + fewer than + 参照数量§先给出失业人数，再用 fewer than 回看兼职人数。1,500 量化两组的差，than 后才是较大的参照组。§The evening concert drew 420 listeners, 80 fewer than the afternoon performance.§晚场音乐会吸引了420名听众，比午场少80人。
10-3-2/6§主语 + 动词 + as well§前文已指出游客获益，句末的 as well 把居民加入受益人之列。这类短句适合转向第二群体。§A longer opening day helps visitors, and local traders benefit as well.§延长开放时间方便游客，当地商户也会获益。
10-3-2/9§比较级 + where + 情境从句§主句先判断代价更大，where 后写出哪些地方有此特点，避免把地方技能流失的代价推及所有地区。§The delay is longer where passengers must change trains twice.§乘客必须换乘两次的地方，延误时间更长。
11-1-1/4§devote + 资源数量 + to + 用途§同一总体内的两个去向可共用 devote，分别让 to 引出工业和农业。读者能分清分配的是水资源。§The college devotes half its training budget to workshops and a quarter to mentoring.§学院把培训预算的一半用于工作坊，四分之一用于导师指导。
11-1-2/3§优势 + be clearest where + 条件§若优势随当地条件而变，先说在哪类地方最明显，再列出这些地方共有的特征。§The benefit of home delivery is clearest where the nearest shop is several kilometres away.§最近的商店也在几公里以外的地方，送货上门的好处最明显。
11-1-2/15§The deciding question is + 间接疑问分句§要把选择标准写成真正能回答的问题，可用 is 引出 how many 和 whether 从句。两问都用陈述语序。§The deciding question is whether the evening clinic can reach patients who miss daytime appointments.§决定性的问题是，夜间门诊能否服务那些无法在白天就诊的患者。
11-2-1/2§list A, B and C separately§图例按类别单列时，用 list 交代呈现方式，separately 提醒读者三种语言各有自己的栏目。§The survey lists rent, heating and travel separately so that each cost can be compared.§调查把租金、供暖和交通分别列出，以便逐项比较费用。
11-2-1/8§A match(es) B in + 比较维度§两个集合在某项属性上相等时，用 match 表示相等，in 标明是人数、规模还是别的维度。§By June, the evening class matched the morning class in size.§到六月，晚班与早班的人数已经相同。
11-2-2/4§For + 受影响的群体 + 主句§将观察角度提前，说明这里判断的是部分家庭遇到的实际障碍。For 短语较短时可以不加逗号。§For rural students the main expense is travel.§对农村学生来说，最大的开支是交通费。
11-2-2/5§have nowhere to + 动词原形§不要只说空间不足。用 nowhere to store 写清由于没有地方，哪一步操作无法完成。§A commuter may have nowhere to lock a bicycle near the station.§通勤者在车站附近可能找不到锁自行车的地方。
11-2-2/15§In those circumstances + 有条件的判断§those circumstances 回扣前文已设定的收运条件和反复违规情境，使支持适度处罚的结论有清楚边界。§If the lift is out of service, staff can move the class downstairs. In those circumstances, nobody needs to miss the lesson.§电梯停用时，工作人员可以把课移到楼下。在这种情况下，谁也不必缺课。
11-3-2/3§I disagree, however, that + 具体命题§让 however 把判断转回不同意的部分，再用 that 写全被否定的主张。这样能区别“出国有用”与“只有出国才有用”。§I disagree, however, that free entry alone will persuade rural families to visit.§不过，我不赞同仅靠免票就能吸引农村家庭前来参观的说法。
11-3-2/9§情态动词 + appear to + 实义动词§先从持相反意见者的视角说明某种方案看似可行。might appear to 把语气限定为初步印象。§A single late bus might appear to solve the problem until the factory changes its shifts.§在工厂调整轮班时间之前，增开一班夜班公交车看起来或许足以解决问题。
11-3-2/13§There are + 理由名词 + too§前文已讨论实际用途，再用存在句引出思想层面的理由。too 放在句末提醒读者这是新增的一项。§Reliable deliveries matter, but there are environmental reasons too.§可靠配送很重要，不过还需要考虑环境方面的理由。
11-4-2/2§give A, B and C equal weight§提出几项目标同等重要时，让 give 后依次列出这些目标，再用 equal weight 一次说明权重。§The panel gives cost, safety and accessibility equal weight when selecting a site.§评审小组选址时，对成本、安全和无障碍条件一视同仁。
11-4-2/11§tell us little about whether + 分句§提防从一个指标推断另一种结果时，用 little 限定它能说明的程度，再用 whether 把尚待判断的问题写出来。§A full waiting room tells us little about whether patients receive good advice.§候诊室坐满了人，并不能很好地说明患者是否得到了妥善的指导。
12-5-1/1§A be more likely than B to do§比较两组进行同一活动的可能性时，在 likely 后直接插入 than B，再给出两组共用的不定式。§City residents were more likely than villagers to commute by train.§城市居民比村民更可能乘火车通勤。
12-5-2/4§put + 事物 + to + use / uses§以 put … to uses 说明资料会被拿来做什么，后面的定语从句再点明有些用途超出持有者预期。§The workshop put discarded fabric to uses its original owners had never considered.§这家工坊为废弃布料找到了原主人从未想过的用途。
12-5-2/6§In + 领域, + 限于该领域的判断§文段从学术转向商业时，把新领域放在句首。比较级 more urgent 的参照已由前文提供。§In emergency care, even a short delay may have serious consequences.§在急救领域，即使短暂延误也可能造成严重后果。
12-5-2/12§raise a different concern§从医疗保密转向商业创新时，以主语点明新领域，再用 a different concern 预告下文要论证的另一项顾虑。§Publishing live attendance figures raises a different concern about pupil privacy.§公布实时出勤数据又引出了对学生隐私的另一项担忧。
12-6-1/6§two …, one … and the other …§先说明共有两条路，再用 one 和 the other 分别交代走向，让读者能把两条路线逐一配回去。§The hall has two exits, one towards the courtyard and the other towards the street.§大厅有两个出口，一个通向庭院，另一个通向街道。
12-6-2/2§have to + 动词原形§承接劳动力优势时，用 has to 指出人口结构同时带来的现实义务，find 再把义务落实到就业和住房。§A town that opens a new college has to provide more student housing.§一个城镇新办一所学院后，就得提供更多学生住房。
12-6-2/6§a gain beyond + 眼前的收益§前文已谈即时税收，beyond 引出还需要计入的更深远收益，下一句可说明它究竟是什么。§The training offers a gain beyond the immediate increase in sales, since staff can teach new recruits.§培训的好处超出了眼前的销量增长，因为员工还可以培训新进人员。
12-6-2/13§cost + 人 + 所失 + and + 人 + 所失§一件事给两方带来不同损失时，两组“承担者＋所失”共用 cost。这样能清楚配对年轻人和国家各失去什么。§A late delivery costs the shop sales and the driver an hour of work.§配送延误使商店损失销售额，也让司机损失一小时工时。
12-6-2/16§主语 + tip the balance§比较过利弊后，把最终让一方占上风的因素写成主语。tip the balance 指改变权衡结果，不必重列所有优缺点。§The availability of evening childcare tips the balance in favour of the town-centre site.§晚间能提供托育服务，使市中心选址在权衡中占了上风。
12-7-1/1§how often + 主语 + 谓语§若图表比较的是频率，把 how often 从句直接放在 compare 后；它交代的是人们多久做一次某事。§The survey records how often households use the new collection service.§调查记录了各家庭使用新收运服务的频率。
12-7-2/14§Where + 完整条件, 主句§把交通需求按地点划分时，where 从句先说明当地居民面临的限制；主句只对符合条件的地区给出优先次序。§Where the only school is several miles away, a reliable bus service is essential.§在唯一的学校远在数英里之外的地方，可靠的公交服务至关重要。
12-8-1/1§流程引言, from + 初始环节 + to + 终点§确定流程图范围时，用两个同类名词短语圈定起点和终点，其间的详细操作留到主体段展开。§The diagram traces the delivery of drinking water, from collection in a reservoir to distribution through household pipes.§该图展示了饮用水的输送过程，从蓄水库集水到通过入户管道配水。
12-8-2/6§make + 宾语 + 比较级形容词§把可观察的情形写成主语，用 make 说明它怎样使问题更容易理解。plainer 是宾语 the issue 的结果补语。§A side-by-side photograph makes the damage clearer.§并排展示的照片让损坏情况更加清楚。
13-1-1/5§总数, 数量 + on either side§先写清巴士站总数，再用逗号补充分布。这里的 three on either side 指两侧各三个，与六个的总数相符。§The courtyard had eight lamps, four on either side of the path.§院子里有八盏灯，小路两侧各四盏。
13-1-2/4§对象 + be easy to + 动词原形§被修正的对象可以直接作主语。repair 的宾语由主语 mistakes 提供，不必在不定式后重复 it 或 them。§Small spelling errors are easy to spot on a printed page.§纸面上的小拼写错误很容易被发现。
13-1-2/10§can be less + 形容词§从明显的办事障碍转向隐蔽的社交问题时，less visible 交代差异在可见程度，can 保留不同个案的余地。§The effect of noise can be less obvious in a busy classroom.§在热闹的教室里，噪声的影响可能没那么明显。
13-1-2/15§Neither + 单数名词 + 单数谓语§前面刚写了两种不良结局，可用 neither 一次排除“两者中任一个都是必然的”这种推断。§Neither route is safe after heavy rain.§大雨过后，这两条路线都不安全。
13-2-1/2§form a … majority§用人群作主语，form a majority 表明该群体超过半数；substantial 只有在领先幅度明显时才合适。§Part-time students formed a clear majority at the evening centre.§在夜校中心，非全日制学生明显占多数。
13-2-2/1§动作 A + take longer than + 动作 B§比较花费的时间时，把两个活动都写成 -ing 短语。takes longer than 使“挑合同”和“挑手机”的比较尺度一致。§Checking the sources often takes longer than writing the summary.§核对来源往往比撰写摘要更费时间。
13-2-2/9§an apparent + 名词§说某种现象只是“看起来如此”时，用 apparent 为后面的重新判断留出空间。这里所谓过多的选项，对某些人恰是唯一可用的办法。§An apparent saving on rent may disappear once travel costs are included.§把交通费计入后，看似节省的租金可能就抵消了。
13-3-1/6§并列主语 + came next§前文已确定领先者时，came next 可紧凑引出紧随其后的一组。两个对象都出现不代表它们的数值相等。§Online orders led the total, and telephone bookings came next.§网上订单数量位居首位，其次是电话预订。
13-3-2/8§equip + 人 + to do§历史课提供的是提出问题的能力。把获得能力的人放在 equip 后，再用不定式具体说明这种能力能用来做什么。§Budget training equips new managers to assess competing proposals.§预算培训使新任经理能够评估相互竞争的方案。
13-3-2/12§判断 + when + 具体情境§先说这些问题值得重视，when 再指出它们在哪个决策时刻会派上用场，比笼统说历史有用更具体。§Clear labels matter when a patient must choose between two similar bottles.§当患者需要在两个相似的药瓶中作选择时，清楚的标签很重要。
13-4-1/1§plan to + 拟进行的改动§平面图给出拟议扩建时，用 plans to 明确它是计划中的动作，后面的场地短语再界定扩建的范围。§The council plans to extend the cycle path to the railway station.§市议会计划把自行车道延伸到火车站。
13-4-2/3§In some places + 局部判断§题目涉及多个地区时，先用 some 把结论限定为部分地点，再解释这些地方具体遇到哪类障碍。§In some places the main obstacle is the absence of a reliable timetable.§在一些地方，主要障碍是没有可靠的时刻表。
13-4-2/6§pose a(n) … obstacle§换到另一项致因时，以新的原因作主语，pose an obstacle 说明它构成阻碍，下文再演示阻碍怎样起作用。§A missing licence poses a serious obstacle to opening the clinic.§缺少执照给诊所开业造成了严重障碍。
13-4-2/7§形容词 + for + 行动者 + to do§可能完好的道路依然不安全。for 明确是谁面临风险，to use 交代对他们而言不安全的具体行动。§The platform is too narrow for wheelchair users to turn around.§站台过窄，轮椅使用者无法在上面转身。
13-4-2/17§A is only part of B§结尾承认某种措施的价值，同时用 only part of 标明它只覆盖整条因果链中的一部分。§A cheaper ticket is only part of the solution to low attendance.§降低票价只是解决到场率偏低问题的一部分。
""")

cards("""
14-1-1/8§as much as A and B combined§一项恰等于另两项之和时，在 A and B 后加 combined 表明先相加，再与首项比较。§The west wing uses as much electricity as the library and the workshop combined.§西翼的用电量等于图书馆与车间用电量之和。
14-1-2/6§make sense when + 条件§先判断接受现状有道理，再用 when 限定这个判断。这样不必把暂时接受写成适用于所有人的原则。§Sharing a workshop makes sense when neither business needs the space every day.§两家企业都不需要天天使用场地时，共用一个车间就合乎情理。
14-1-2/10§There is a danger in + 动词-ing§指出风险来自哪种做法时，把它放在 in 后面。原句将眼前的决定支配长远生活这一行为整体视为危险。§There is a danger in using one test score to allocate every training place.§仅根据一次考试成绩分配所有培训名额，会带来风险。
14-2-1/1§图一 + shows …, and 图二 + gives …§两份图表口径不同，分别给每一份安排主语和谓语。第一项引出出口额，第二项引出相应变动率。§The map shows the location of each branch, and the table gives its annual visitor total.§地图标明各分馆的位置，表格列出每个分馆的年度到访总人次。
14-2-2/3§treat A as B§把物种消失视为某类问题时，treat 后写被评定的对象，as 后给它在论证中的定位。§Some planners treat reliable transport as a basic public service.§一些规划者把可靠的交通当作一项基本公共服务。
14-2-2/13§present a similar problem of + 难点§想从一个案例过渡到另一个同类案例时，用 similar 表明沿用哪个问题。of scale 指明共同困难在于尺度。§Online voting presents a similar problem of verification.§网上投票也面临类似的核验难题。
14-3-1/2§operate in + 数量 + phases§流程先按运行方式分段，再逐段解释。in two phases 提前告诉读者下面会看到两种运行阶段。§The irrigation system operates in three phases over a single day.§这套灌溉系统在一天内分三个阶段运行。
14-3-1/9§At + 时段 + 对象 + be + 过去分词§同一设备昼夜状态不同时，先点出夜间，再描述进水口处于关闭状态。读者可以直接将它与白天对照。§At midday the eastern gate is closed for deliveries.§中午东门关闭，以便收货。
14-3-1/10§in the opposite direction to + 参照路线§流程逆转时，先写当前流向，再点出这与哪一段已知路线方向相反。to 后写参照物。§In the evening, the shuttle runs in the opposite direction to its morning route.§到了傍晚，接驳车的行驶方向与早上的路线相反。
14-3-1/12§Once + 状态短语, 主句§once 后可省去从上下文能恢复的主语和 be。这里一旦重新存好的是 water，主句便沿用这个主语。§Once back in the depot, the buses are ready for overnight cleaning.§公交车一回到车场，就可以进行夜间清洁。
14-3-2/4§invite + 人 + to do§要展示邀请他人参与的具体方式，用 invite 接受邀者，再用不定式指出受邀进行的动作。§The librarian invited local residents to record memories of the old market.§图书馆员邀请当地居民录下对旧市场的回忆。
14-4-1/1§compare A with B§同一地点的不同时态也可以作两项比较。A 是开园时的公园，with 后的 B 是它今天的布局。§The survey compares the original bus network with the routes available today.§调查比较了最初的公交网络与现有线路。
14-4-1/3§上位类别, including + 具体项目§先交代新设施这一类别，再用 including 列举其中两项。这里可以举例，无须暗示已将全部设施列尽。§The centre offers several evening classes, including pottery and life drawing.§中心开设数门晚间课程，其中包括陶艺和人体素描。
14-4-1/5§occupy the former … site§在新旧地图中追踪同一块地时，用新设施作主语，把原先占用这块地的设施放进 former … site。§A playground now occupies the former depot site.§原来的车场地块现已建成游乐场。
14-4-1/10§Closer to + 地标, + 新位置上的情况§沿图面移动观察点时，先告诉读者接下来更靠近哪个地标，再给该处变化。§Closer to the river, a footpath replaces the old parking strip.§在更靠近河边的地方，一条步道取代了原来的路边停车带。
14-4-1/11§be marked on + 图面方位或边界§想准确说明图上标出的入口所在处，可让设施作主语，用 on 引出边界，再补邻近地标。§An emergency exit is marked on the northern boundary beside the loading bay.§图上标出的紧急出口位于北侧边界，在装卸区旁。
14-4-2/9§抽象名词 + be never complete§先承认某种掌控或改善确实存在，再用 never complete 限定程度，为后文讨论它受哪些因素制约作准备。§Prediction is never complete when the figures cover only one season.§数据只涵盖一个季节时，预测总会有遗漏。
15-1-1/8§show a different … pattern§转到另一类饮品时，用 different pattern 提示它的城市分布有别于前面的类别；后面应交代差别具体在哪里。§Weekend journeys showed a different seasonal pattern.§周末出行呈现出不同的季节性分布。
15-1-2/4§extend well beyond + 界限§当影响的时间或范围大大超过眼前阶段时，用 beyond 设参照界线，用 well 表明跨出的幅度明显。§The cost of a school closure extends well beyond the week of missed lessons.§学校停办的代价远不止一周课程的损失。
15-1-2/8§an initially + 形容词 + 名词 + can become …§先用 initially 说明起初的性质，再用 become 写后来形成的状态，能把习惯逐渐形成的过程压进一句。§An initially temporary bus service can become a permanent link between villages.§一项起初临时开设的公交服务可能逐渐成为连接村庄的固定线路。
15-2-2/8§pose a similar difficulty for + 观点或对象§把一个新案例引回同一论点时，用 similar 承接前面的困难，再用 for 指明受挑战的预测或安排。§Late cancellations pose a similar difficulty for the proposed timetable.§临时取消给拟议的时刻表带来了类似的难题。
15-2-2/12§A and B serve different purposes§两个事物可以并存而无需相互替代时，以并列主语点出两者，再用 different purposes 表明它们满足不同需求。§A street map and an oral history serve different purposes.§街道地图与口述历史各有其用。
15-3-1/2§There are + 数量 + stages in all§流程总览可先报阶段总数。in all 强调合计，后文的分段与计数应能对应。§There are four stages in all, from sorting the paper to pressing fresh sheets.§整个过程共有四个阶段，从给废纸分类到压制新纸张。
15-3-1/4§deliver + 物料 + to + 接收地点§描述物流步骤时，让运送者作主语，依次给出运送物和终点。to 后的位置与下一道工序可以自然衔接。§A conveyor delivers empty jars to the filling station.§传送带把空罐送到灌装工位。
15-3-1/6§press + 材料 + into + 成品形态§需要同时说明加工方法和材料的新形态时，press 写施力方式，into 后写压制后的结果。§The machine presses recycled paper into thick boards.§机器把再生纸压成厚板。
15-3-1/10§名词, the last + 名词 + to do§先列蔬菜和香料，再用同位语说明它们是最后投入的配料。to enter 限定“最后”按什么动作排序。§The maker adds wax, the last material to enter the mixture.§制作者加入蜡，这是最后加入混合物的材料。
15-3-2/12§比较级判断 + when + 条件§先提出效果更直接，再限定是哪一种广告情境令它更直接，比没有条件地宣称广告有用更准确。§The reward is more immediate when trainees can use a new skill that afternoon.§学员当天下午就能用上新技能时，回报来得更直接。
15-3-2/13§人 + about to do + 主句§用 about to 标出迫在眉睫的打算，说明为什么广告恰好切中需求。这个短语在句中修饰 someone。§A tenant about to move house may welcome an offer of reusable boxes.§一个即将搬家的租客可能会欣然接受可重复使用的搬家箱。
15-4-1/5§combine A with B§当同一个人兼顾工作和学习时，combine 后给第一项、with 后接第二项，避免误写成两个互不相干的人群。§One in ten apprentices combined paid work with evening classes.§每十名学徒中有一人一边从事有薪工作，一边上夜课。
15-4-1/10§be correspondingly + 比较级§前面已给出一端的工资分布，correspondingly 提醒读者另一端呈现与之呼应的差异，再用比较级说明方向。§The northern site had fewer trees, and shade was correspondingly less common there.§北侧场地树木较少，阴凉处也相应更少。
15-4-2/3§the willingness to + 动词原形§若优点是一种态度，先命名这种态度，再用不定式说明人愿意做什么。这里的重点是愿不愿意坚持。§The willingness to revise an estimate matters when fresh evidence arrives.§出现新证据时，愿意修正估计很重要。
15-4-2/5§mistake A for B§论证问题来自误判时，A 放实际面对的情况，for 后放被误认为的情况，两项次序不能颠倒。§A new employee may mistake a brief correction for a formal warning.§新员工可能把一句简短的纠正误认为正式警告。
15-4-2/7§过去分词短语, 主句§句首 Encouraged … 交代她受到鼓励这一背景，主句再写她可能采取的行动。两个部分指向同一个人。§Invited to review the drawings, the residents suggested a second entrance.§受邀审阅图纸后，居民们建议增设一个入口。
15-4-2/10§Taken literally, + 可被解读的话语§要讨论一句话照字面理解的后果，把 Taken literally 放在句首，主语必须是能够被这样理解的承诺或表述。§Taken literally, the slogan implies that every journey can be completed on foot.§按字面理解，这句口号意味着任何路程都能步行走完。
15-4-2/12§without + … + being + 过去分词§几个孩子都可努力练习，但入选是发生在他们身上的事。being selected 在 without 后保留被动关系。§Students can submit their work without their names being displayed.§学生可以提交作品，而不必公开署名。
16-1-1/2§be found in every + 单数名词§统计对象已普及时，用 every 加单数单位交代覆盖范围。这里是每户都有，并非仅说总数量很大。§By the final survey, water filters were found in every classroom.§到最后一次调查时，每间教室都配有滤水器。
16-1-1/5§Very few + 复数名词 + 谓语§数量接近零而资料没有说完全为零时，可用 very few。后接可数名词复数，避免把“小部分”写成“一个也没有”。§Very few stations sold tickets after midnight.§午夜后仍售票的车站寥寥无几。
16-1-1/9§Most of the + 变化量 + came in + 时段§变化跨越多年时，可把减少或增长本身作为主语，指出变化主要集中在哪一段。§Most of the improvement in punctuality came in the first six months.§准点率的改善大多发生在头六个月。
16-1-2/2§a + 名词 … and a … one§并列两项同类问题时，用 one 代替已出现的可数单数名词。这里保持 question 不变，只切换 practical 与 personal。§The delay raises a practical issue about staffing and a legal one about compensation.§延误既引出人员安排上的实际问题，也引出有关赔偿的法律问题。
16-1-2/4§provide the initial incentive§分析做一件事的动机时，initial 限定最初促使行动的原因，给后面逐步出现的其他动机留出空间。§Lower bills provided the initial incentive for households to insulate their roofs.§较低的账单是最初促使居民为屋顶加装隔热层的动力。
16-1-2/9§A useful starting point is + 资料或行动§方法题中先给可立即开始的一步，用 is 引出具体资源，读者不必先掌握全套流程。§A useful starting point is the council’s public register of building permits.§可以先查阅市议会公开的建筑许可登记册。
16-1-2/10§名词 + to look for§说明检索目标时，将已知线索放在前面，用 to look for 限定它是下一步要找的东西。look for 的介词 for 要保留。§A dated receipt gives the researcher a particular address to look for in the directory.§一张标有日期的收据给了研究者一个可在名录中查找的具体地址。
16-1-2/13§For + 所需资料, + 可用来源§把查找目标提前，再指向能提供它的资料库。这里的 for names and occupations 交代的是检索目的。§For ticket prices, the station archive holds a complete set of old timetables.§若要查票价，车站档案馆藏有一整套旧时刻表。
16-1-2/15§remember + 动词-ing§讲过去亲身经历的回忆时，remember 后用 -ing，说明记得做过这件事。这让邻居的证词有明确来源。§Older residents remember crossing the river by ferry before the bridge opened.§老居民记得大桥通车前曾乘渡船过河。
16-2-1/1§the manufacture of + 产品 + from + 原料§流程引言中，of 后写制成品，from 后写原料，使整个过程的起止点在首句就清楚。§The diagram illustrates the manufacture of insulation panels from waste paper.§该图展示了以废纸制造隔热板的过程。
16-2-1/5§动作 + 对象 + with + 工具§手工路线和机械路线并列时，with 后的工具能具体说明手工环节如何完成。主语仍是操作者。§A technician seals the envelope with a heated roller.§技术员用加热的滚筒封住信封。
16-2-2/7§be especially + 形容词 + in + 范围§一项动因并非到处同样强，especially 标出程度更突出的场合，in 后把该场合讲清楚。§The effect is especially strong in towns with only one employer.§这种影响在只有一家主要用人单位的城镇尤其强烈。
16-2-2/13§问题 + extend(s) to + 另一个范围§前文已讲较大的消费决策时，用 extend to 说明同样问题还波及日常购买，为小规模实例作衔接。§The shortage extends to evening classes as well as daytime courses.§师资短缺不仅影响日间课程，也波及夜间课程。
16-2-2/17§give + 人 + a basis for + 动词-ing§若要说明信息怎样帮助选择，先写接受信息者，再用 basis for 明确它为哪项判断提供依据。§A trial lesson gives parents a basis for comparing two music schools.§试听课为家长比较两所音乐学校提供了依据。
16-2-2/19§That is why + 完整立场§前文已有理由，结尾可用 That is why 把它们收束为立场；why 后用陈述语序，直接给出判断。§The fee would exclude residents with irregular incomes. That is why I favour a free basic service.§这项收费会把收入不稳定的居民排除在外。因此我支持提供免费的基本服务。
16-3-1/3§would retain + 原有属性或位置§拟议改造中若部分布局保留，可用 would 标明方案语境，retain 则说明这项特征在新旧图中一致。§Under the proposal, the workshops would retain their original entrances.§按方案，各车间将保留原来的入口。
16-3-1/7§between + 地标 A + and + 地标 B§路线经过的设施可用两个地标夹住定位。between 与 and 连接的两端应当能在图上辨认。§A covered walkway runs between the library and the refectory.§一条有顶步道位于图书馆和食堂之间。
16-3-2/6§主体 + face a choice + too§从消费者转到生产者时，用 face a choice 提出第二方也需作决定。too 让读者看出两方处境有关联。§The staff can vote on the timetable, but passengers face a choice too.§员工可以就时刻表投票，乘客也面临选择。
16-3-2/9§whenever + 完整从句§多个税率门槛可反复产生激励，用 whenever 表明每逢下一个门槛可及时，作用会再次出现。§The library adds an evening class whenever the waiting list reaches twenty names.§图书馆每逢候补名单达到二十人，就增开一门晚课。
16-3-2/10§The strongest objection is that + 分句§需要认真对待反方时，把它最强的一点写成完整命题。that 后具体说明为什么涨价对低收入家庭影响更大。§The strongest objection is that the last bus leaves before the factory closes.§最有力的反对理由是，末班车在工厂下班前就开走了。
16-3-2/11§where + 情境 A + or where + 情境 B§一项批评在两种不同场景都成立时，重复 where 明确两者并列，or 表明满足其一即可。§A mobile clinic matters where buses are rare or where winter roads often close.§在公交车稀少或冬季道路常常封闭的地方，流动诊所很重要。
16-4-1/3§some of the + 已限定的物料§回收塑料中只有一部分重新制成瓶子，用 some of the 明确保留这个范围，避免声称全部闭环。§Some of the collected rainwater returns to the garden through a separate pipe.§收集起来的雨水中有一部分经由独立管道回到花园。
16-4-1/4§The process begins when + 首个动作§确定流程起点时，用 begins when 接完整事件，明确是谁先做什么，而不只列出一种物料。§The process begins when a clerk scans the returned parcel.§流程从职员扫描退回包裹时开始。
16-4-2/5§as + 副词 + 在情境 A + as + 在情境 B§比较的是两个阶段做事的一致程度。as 两边沿用同一动作，仅切换路程位置，便能说明首尾表现相同。§The sensor measures pressure as accurately in winter as in summer.§该传感器在冬季测量压力与夏季同样准确。
16-4-2/6§offer a different + 收益名词§转写另一个应用领域时，用 different 提醒读者收益类型发生变化，后文再具体写它带来什么。§Evening appointments offer a different benefit for people who work shifts.§晚间预约给倒班的人带来另一项好处。
16-4-2/11§cost + 人 + 所失之物§写一种改革由谁承担代价时，将承担者直接放在 cost 后，再给出具体损失。这里 drivers 后的 jobs 正是所失之物。§A prolonged closure could cost local traders their regular customers.§长时间停业可能会让本地商户流失熟客。
""")

cards("""
17-1-1/1§地点 + in its present form and after + 拟议变化§引言中两个短语共用同一地点，区分眼前布局与拟议改造后的布局，时间关系无需重复写一遍地点名称。§The drawings show the theatre in its present form and after a planned extension.§这些图纸展示了剧院的现状以及拟议扩建后的样貌。
17-1-2/7§go + 否定性过去分词§说一件事没有得到预期的响应时，可用 go unanswered 让消息本身作主语，不必猜测对方的动机。§During the holiday, several requests for replacement keys went unanswered.§假期期间，几份补配钥匙的申请都未得到答复。
17-1-2/12§agree to + 动词原形§一家人可以先达成一项规模有限的行动协议。agree to 后写他们同意亲自去做的事，方便下文检验风险。§The volunteers agreed to test the new timetable for a fortnight.§志愿者同意试行新时刻表两周。
17-2-1/8§开支项目 + absorb + 预算份额§写预算去向时，让工资等开支作主语，absorb 表示它占用了多少预算；百分比须有明确的预算作分母。§Rent absorbed 40% of the centre’s budget in its first year.§中心开办首年，租金占用了预算的40%。
17-2-2/7§做法 + take more effort§比较两种活动的吸引力时，把较难启动的方案作主语，用 more effort 点明差异在于投入的精力。§Cooking from fresh ingredients takes more effort than reheating a meal.§用新鲜食材做饭比把现成饭菜加热更费力。
17-2-2/9§neither + 单数名词 + 被动谓语§前面已给出两个条件，用 neither condition 把“两个都没满足”合写。condition 是单数，故用 is met。§Neither requirement is met if the workshop lacks both a supervisor and insurance.§如果车间既无主管也未投保，这两项要求就都没有得到满足。
17-2-2/10§can certainly + 动词§要认真承认对方的一点时，把 certainly 放在 can 与主要动词之间，明确肯定可行性，再另论其局限。§A short internship can certainly introduce a student to the routines of an office.§短期实习确实能帮助学生了解办公室的日常工作。
17-2-2/11§情态动词 + 动作 A + or + 动作 B§举出同一人可采取的两种具体做法时，两项共用情态动词，不必在 or 后重复 may 或 might。§A volunteer might translate a notice or guide visitors to the right desk.§志愿者可以翻译通知，也可以引导访客到相应的服务台。
17-2-2/12§The concern is what + 主语 + 谓语§把争论焦点写成可追问的问题。what 在从句里充当被挤占的内容，读者会继续追问原有的活动有哪些。§The concern is what a late shift prevents a parent from doing at home.§令人担心的是，晚班会妨碍家长在家里做哪些事。
17-3-2/11§see A as a way of + 动词-ing§介绍支持者的看法时，see … as 表明这是他们对措施的定位，of 后的动作说清他们想借此实现的目标。§Residents see shared gardens as a way of meeting neighbours who work different hours.§居民把共享花园视为结识那些工作时间不同的邻居的一种途径。
17-3-2/12§treat + 复数对象 + alike§规则把有差别的情形一律处理时，用 alike 放在宾语后，明确批评的是同样对待不同对象。§A single fare treats short and long journeys alike.§单一票价对短途和长途行程一视同仁。
17-3-2/16§Nor + 助动词 + 主语 + 动词§承接前一句否定、进一步排除另一种效果时，nor 置首引起倒装。would 放到主语 a national rule 前。§A small grant would leave the repair unfinished. Nor would it cover the following year’s maintenance.§一笔小额补助不足以完成维修，也无法支付次年的养护费用。
17-4-1/3§one of only + 数量 + 复数名词 + 限定从句§一个年份非同寻常时，可将它归入很小的同类集合。only two 表明共有两年满足后面 when 引出的条件。§May was one of only two months when evening bookings exceeded daytime bookings.§只有两个月的夜场预订多于日场，五月就是其中之一。
17-4-2/4§被评价事物 + be understandable§承认某种做法为什么吸引人时，先肯定这种心理可以理解，再进一步检验证据；主语应能回扣前文讨论的诱因。§A commuter’s hesitation is understandable when the new route requires two changes.§新线路需要换乘两次，通勤者有所犹豫是可以理解的。
17-4-2/7§judge + 对象 + for oneself§所说的好处能由当事人亲自判断时，用反身代词强调判断来源。原句把对象提前到 benefits，themselves 指 people。§Tenants can judge the level of street noise for themselves during a viewing.§看房时，租户可以亲自判断街道噪声的大小。
17-4-2/15§be valuable alongside + 另一项做法§要说明一种做法有补充价值时，alongside 后写它可配合的现有手段。这样就不会把能带来安慰误写成能替代治疗。§Audio descriptions can be valuable alongside printed museum guides.§语音描述与纸质博物馆指南配合使用时很有价值。
18-1-1/2§All + 数量 + became more + 形容词§四国方向相同时，可先用 All four 合写总体趋势，再用比较级表明城乡构成朝哪个方向变化。§All three districts became more densely populated between the two surveys.§在两次调查之间，三个地区的人口都变得更为密集。
18-1-1/4§be projected to + 动词原形§2040 年的位置是预测，用 projected to 与此前已经观察到的名次分开；retain 表明预计名次不变。§Evening enrolments are projected to exceed daytime enrolments by 2030.§预计到2030年，晚间课程的注册人数将超过日间课程。
18-1-2/4§guide both + 名词短语 A + and + 名词短语 B§一个目标同时影响研究起点和方法时，让 both 与 and 框住两个同类宾语，共用 guide 表示同一种作用。§Local demand should guide both the location of a clinic and the hours it opens.§当地需求应同时指导诊所的选址和营业时间安排。
18-1-2/12§without + 前提, 主句§把可能缺失的前提提前，主句便能具体说明失去它的后果。这里缺的是后续研究所需的解释。§Without a shared timetable, a traveller may miss the last connection.§如果没有统一的时刻表，乘客可能错过末班接驳车。
18-1-2/16§judge + 对象 + by how well + 分句§提出评价尺度时，by 后明确按什么表现评判。how well 将关注点落在质量或程度上。§Residents judge a bus network by how well it serves people after dark.§居民以公交网在天黑后服务乘客的表现来评价它。
18-2-2/1§both to do A and to do B§同一理由同时指向两种值得做的行动时，重复 to 使并列层次一目了然。两个不定式都说明学生有理由做什么。§The school has a duty both to teach road safety and to provide a safe crossing.§学校既有义务教授道路安全知识，也有义务提供安全的过街通道。
18-2-2/2§复数主语 + serve different purposes§时间分配看似二选一时，先说明两项活动功能不同，再分别衡量它们能带来什么。§A practice interview and a written application serve different purposes.§模拟面试和书面申请各有不同的用途。
18-2-2/5§compensate for + 不足§说明一项长处能否抵消另一项短板时，for 后写具体欠缺。本句的 cannot 帮读者辨认能力之间的界限。§A faster printer cannot compensate for missing pages in the original file.§再快的打印机也无法弥补原文件缺页的问题。
18-2-2/6§对象 + be hard to + 动词原形§机会本身是被替代的一方，因此可作主语；不定式 replace 的宾语已由 opportunities 提供，无须另加代词。§Experienced laboratory supervisors are hard to recruit in a small town.§在小镇上，有经验的实验室主管很难招到。
18-2-2/9§be equipped to + 动词原形§想说教育使学生具备实际办事的能力，用 equipped to 接出能做的事。what 引出的范围正是这种能力能施展到哪里。§A graduate who has interviewed patients is better equipped to explain a change in treatment.§有过患者访谈经验的毕业生更能向患者解释治疗方案的变化。
18-3-1/5§空间名词 + formerly used for + 旧用途§先让读者找到现有空间，再用过去分词短语补出它以往的用途。formerly 标明那一用途属于旧图。§An advice desk now fills the corner formerly used for coat storage.§原先存放外套的角落现在设有咨询台。
18-3-1/7§contain + 设施清单 + and space for + 活动§房间里既有有形物品又有活动空间时，把物品与 space for 并列，避免把一项活动误写成家具。§The studio contains six easels, a sink and space for group demonstrations.§工作室里有六个画架、一个水槽，还有用于集体示范的空间。
18-3-1/8§the former + 旧设施 + has become + 新用途§同一房间改作他用时，以旧称作主语让读者在前图定位，再由 has become 引出现状。§The former ticket office has become a small exhibition room.§原售票处已改成一间小展室。
18-3-1/9§move across + 区域 + into + 新位置§既要表现从一侧移往另一侧，又要说明落点时，用 across 交代跨过的空间，into 引出新位置。§The café has moved across the courtyard into the old post office.§咖啡馆已迁到庭院对面，设在原来的邮局里。
18-3-1/10§occupy the rest of + 已界定区域§前文已分配其中一部分，the rest of 可交代余下地块或空间的用途。先确保所指区域清楚。§Storage lockers occupy the rest of the basement.§地下室其余空间由储物柜占用。
18-3-2/2§A is a different matter§前句谈个人迁移，本句把集体性的人口下降单独拿出来评估。a different matter 提示评价不能照搬。§Trying one evening class is easy. Funding a whole programme is a different matter.§试开一门夜课不难，但为一整套课程筹资则是另一回事。
18-3-2/9§loss / effect + be felt in + 地点或领域§以损失或影响作主语，把 in 后的位置确定为真正感受影响的一方。这里关注的是人们离开的地方。§The effect of the closure was felt in shops beyond the town centre.§停业的影响波及市中心以外的商店。
18-4-1/1§compare + the … changes in + 指标§图里给的是环比变动率，故把 changes 写成比较对象，in 后才是被观察的价格。这样不会把涨幅读作价格水平。§The chart compares the annual changes in the rents of flats and houses.§图表比较公寓与独栋住宅租金的年度变化。
18-4-1/3§同一主语 + 变化动词 A, B and C§三种金属在三个时点共用相同方向时，主语只出现一次，再把三个谓语按时间顺序排开。§Visitor numbers rose in April, fell in May and recovered in June.§访客人数四月上升，五月下降，六月回升。
18-4-2/7§主语 + present a different constraint§新的案例受另一种限制时，用 a different constraint 预告转向，新主语交代这层限制来自哪里。§Remote teaching presents a different constraint when pupils share one device.§学生共用一台设备时，远程教学又受到另一种限制。
18-4-2/13§the first + 名词 …, and the second …§前文已列两类贡献时，用 first 与 second 同序接回它们，各配一个具体效果，避免模糊地说“两者都有价值”。§The first repair stops the leak, and the second protects the wall from further damage.§第一项维修止住漏水，第二项防止墙体继续受损。
""")

cards("""
19-1-1/2§consistently + 动词 + the most + 复数名词§如果多个观测点均位居首位，consistently 可将这些读数概括为持续领先。the most people 指人数最高。§The coastal route consistently carried the most passengers during the summer survey.§在整个夏季调查期间，沿海线路的载客量始终最高。
19-1-2/9§by + 动词-ing 说明手段§排名可以通过何种手段提高，是这句的论证重点。by withholding help 将抽象的竞争动机落实到具体行为。§A school can improve attendance by contacting families after an unexplained absence.§学校可以在学生无故缺席后联系其家人，从而提高出勤率。
19-1-2/13§名词 + 过去分词 + against + 对照对象§排名针对哪个比较群体会改变激励。ranked against 紧跟 pupils，说明这些学生是与哪些人作比较后被排名的。§Factories assessed against a national standard must report their annual energy use.§按国家标准接受评估的工厂必须上报年度能耗。
19-1-2/19§deserve priority whenever + 条件§要提出有边界的优先原则，用 deserve priority 给评价，再由 whenever 写出每次都适用这一判断的条件。§Pedestrian safety deserves priority whenever a road passes a primary school.§凡道路经过小学的地方，行人安全都应优先考虑。
19-2-1/2§设施 + be still in place§新旧图对比也需点出未移动的骨干设施。still in place 表示它们保留在原来的位置。§The two stone gates are still in place at the northern entrance.§北入口的两座石门仍在原处。
19-2-1/3§一般类别, including + 具体设施§先说明为访客服务的设施增加，再用 including 给出可在新图上找到的例子。§The rebuilt station has several passenger facilities, including a waiting room and a ticket office.§重建后的车站设有多项客运设施，其中包括候车室和售票处。
19-2-1/4§A and B have exchanged + 位置或用途§两个对象彼此对调时，以并列主语配 exchange，便可写清双向更换，无须分别重述两次。§The information desk and the cashier have exchanged positions since the renovation.§翻新后，咨询台和收银台互换了位置。
19-2-1/7§Farther + 方位, + 主句§沿同一方向继续观察时，用 farther 表示比上一处更远一点，再报告那里的变化。§Farther north, a new footbridge links the two banks.§再向北，一座新的人行桥连接两岸。
19-2-2/1§could mean + 主语 + 谓语§先提出一项改变，再用 mean 后的完整分句把获益写成生活中看得见的事件。that 在此可以省略。§A later train could mean a nurse gets home after an evening shift without hiring a taxi.§增开一班较晚的火车，可能意味着护士下晚班后可以不打车就到家。
19-2-2/8§make + 名词短语 + feasible§把原本难实现的行动写成 make 的宾语，再用 feasible 评价新条件带来的可行性。§A shared minibus makes a weekly trip to the clinic feasible for residents of the village.§有了共用小巴，村民每周去一趟诊所就可行了。
19-2-2/10§however + 副词 + 主语 + 谓语§承认执行者即使表现得再好，结构性限制仍在。这里 however efficiently 表示“无论多么高效”。§A single till cannot serve two queues at once, however quickly the cashier works.§无论收银员动作多快，一个收银台都不能同时为两条队伍结账。
19-3-1/1§the production and use of + 产品§若图同时给出制造与使用环节，用两个并列名词共享后面的产品名称，避免把图意缩成单纯的制造步骤。§The diagram illustrates the production and use of biogas on a dairy farm.§这张图展示了奶牛场内沼气的生产与使用。
19-3-1/8§release + 物质 + into + 接收环境§说明燃烧之后物质去往哪里时，将释放物放在 release 后，再用 into 写清去向。§The cooling unit releases warm air into the service corridor.§冷却装置把热空气排入设备走廊。
19-3-2/4§open up opportunities§若资源储备使人可以考虑以前难以选择的行动，用 open up opportunities 点出选择空间扩大，再举出可行的机会。§An evening bus can open up opportunities for workers who wish to study after a shift.§对想下班后进修的员工来说，晚班公车可以创造机会。
19-3-2/11§None of this + 单数谓语§刚给出支持储蓄的理由后，用 none of this 收束前面的证据，指出这些理由并不足以推出更强的结论。§A private room may improve concentration. None of this proves that shared desks are unsuitable for every team.§独立办公室或许有助于集中注意力，但这并不能证明共用办公桌不适合任何团队。
19-4-2/7§主体 + gain as well§前文已写消费者获益，用 as well 把讨论扩展到生产者，下一句就可说明利益如何落到他们身上。§Free registration helps visitors, and small exhibitors gain as well.§免费注册方便了访客，小规模参展商也能获益。
19-4-2/9§insist on + 要求的事项§指出某种买方要求会带来代价时，insist on 后给具体标准。这样能把问题落到长期保持同一种陈列上。§A contractor may insist on a written booking before assigning a driver.§承包商可能坚持先取得书面预订，再安排司机。
19-4-2/13§turn on + 决定因素§两条因果链有共同根源时，用 turn on 指出效果取决于什么。这里 retailers 的采购决定可以影响两类困难。§The success of the evening route turns on reliable connections at the station.§晚间线路能否成功取决于车站是否有可靠的接驳。
19-4-2/15§put + 必需品或机会 + beyond + 可承受范围§需要说明涨价如何排除某些人时，用 beyond 将物品价格与家庭能承受的预算界线联系起来。§A sharp rent increase could put a room near campus beyond a student’s budget.§租金大涨可能使学生负担不起校园附近的房间。
20-1-2/6§for + 并列的动词-ing 短语§要解释一种资源的基本用途，将几项活动依次放在 for 后，保持 drinking、cooking 和 washing 形式一致。§The hall provides space for dancing, rehearsing and teaching small classes.§大厅提供可用于跳舞、排练和小班授课的空间。
20-1-2/7§主体 + benefit too when + 条件§前文已说一个家庭得益，再用 too 把收益扩展给邻居，when 后明确这一间接收益如何出现。§Local shops benefit too when walkers stop in the village for lunch.§徒步者在村里停下来吃午饭时，当地商店也会受益。
20-1-2/9§Beyond + 已讨论的范围, 主句§由免费基本供应转向额外用水时，用 beyond 清楚标出政策边界，再评价范围之外的收费。§Beyond the compulsory lessons, students may choose a second instrument.§在必修课之外，学生可以选学第二种乐器。
20-1-2/14§help + 动词原形§一项收入能承担部分资助作用时，用 help finance 保留“助力”的分寸；help 后的动词可以直接用原形。§Membership fees help finance free workshops for local children.§会费有助于资助面向当地儿童的免费工作坊。
20-1-2/16§come under pressure§说明一项财务或物资安排何时尤其重要时，用 come under pressure 表达供应等开始承受压力的状态变化。§Bus services come under pressure when several schools finish at the same time.§几所学校同时放学时，公交服务就会承受压力。
20-2-2/2§leave + 人 + without + 所缺的资源§论证假期成本时，以受影响的孩子作宾语，without 后列举他们可能失去的读物、陪伴与安全场所。§Removing the evening ferry would leave island residents without a route home after late shifts.§取消晚间渡船会让岛上居民下晚班后无路返家。
20-2-2/12§新因素 + matter too§前文已讨论教育条件，再以简短的 matter too 转入家庭经济这一并列因素；下一句应解释它怎样改变判断。§A convenient timetable helps, but ticket prices matter too.§方便的时刻表有帮助，不过票价也很重要。
20-2-2/17§a + 名词 + of one’s own§讨论自主投入的活动时，把 of their own 放在 project 后面，表明孩子们做的是属于自己的项目。§Each trainee keeps a notebook of their own to record mistakes and repairs.§每位学员都备有一本自己的笔记本，用来记录失误和修正方法。
20-4-1/2§There are + 数量 + stages in all§在流程总览先给阶段数，使读者预期后面将如何展开。in all 是总计，各步骤的划分要按图一致。§There are six stages in all, beginning with the inspection of the returned shoes.§全程共有六个阶段，先从检查退回的鞋子开始。
20-4-1/3§前一环节, after which + 后续步骤§流程中若下一组步骤都发生在关键转化之后，用 after which 承接该环节。which 在这里带回此前的过程。§The pulp passes through a screen, after which it is pressed and dried.§纸浆先经过筛网，随后压制并干燥。
20-4-1/8§in preparation for + 动作或活动§描述某一步的功能时，把为之作准备的下道工序放在 for 后，使相邻两步有明确关系。§The technician cools the mould in preparation for removing the tiles.§技术员先冷却模具，为取出瓷砖作准备。
20-4-2/2§a link to + 目标§具体描述网络购物行为时，说明链接通向什么。to 是介词，后接商品、页面或其他目的地。§Each entry includes a link to the corresponding library record.§每个条目都附有通向相应图书馆编目记录的链接。
20-4-2/9§现象 + have a real benefit§在准备批评一项趋势前，先承认它确实有一项好处。用单数 a benefit 可为接下来的具体解释留出位置。§A rotating timetable has a real benefit for staff who need occasional mornings free.§对偶尔需要上午腾出时间的员工来说，轮换时刻表确有一项好处。
20-4-2/17§lose much of its value when + 条件§让前文承认的价值作比较基础，再用 when 说明在什么压力下价值会大打折扣。much of 保留了剩余的价值。§A flexible timetable loses much of its value when staff cannot predict the next day’s shift.§员工无法预知次日班次时，灵活排班的价值就大打折扣。
21-1-2/8§人 + priced out of + 地区或市场§用过去分词短语把受益群体限定为因价格过高而无力留在该区的人。out of 后交代他们被挤出哪里。§Families priced out of the centre may spend more on daily travel.§因价格太高而无法住在市中心的家庭，可能每天要花更多钱通勤。
21-1-2/9§Elsewhere, + 对另一地点的判断§同一种住房方案随地点不同而得失有别，用 Elsewhere 转到其他地区，避免把前一地的结论当作普遍结果。§The harbour district has a frequent service. Elsewhere, passengers may wait over an hour.§港区班次密集。在其他地方，乘客可能要等一个多小时。
21-1-2/11§成本 A + may exceed + 节省额 B§论证方案未必划算时，以增支为主语、节省额为宾语。may 保留只有在给定土地价格下才会发生的可能。§The cost of weekend security may exceed the saving on discounted room hire.§周末安保的费用可能超过场租折扣省下的钱。
21-2-1/3§extend + 空间或用途 + beyond + 原边界§改造把使用空间扩大到哪里时，用 extend 写扩大动作，用 beyond 引出被越过的原界线。§A canopy extends the waiting area beyond the station entrance.§雨棚使候车区向外延伸，超出了车站入口的范围。
21-2-1/4§地点短语 + is / are + 设施§位置是观察起点时，用地点短语开头并采用倒装，最后给读者要找到的地物。单数 kitchen 配 is。§At the far end of the hall is a small reading room.§大厅尽头有一间小阅览室。
21-2-1/5§名词, once used for A, is now reserved for B§同一设施职能收窄时，用 once 和 now 对照旧用途与新用途。主语只写一次，前后变化更容易追踪。§The side room, once used for storage, is now reserved for private consultations.§侧室原来用作储藏间，现在专用于私下咨询。
21-2-1/7§the one + 区别特征 …, while the other …§两个对象已在前文出现时，one 后补一个能认出它的特征，再用 the other 引出另一处；读者便能逐一定位。§The one facing the station now sells flowers, while the other houses a bakery.§面向车站的那家店现在卖花，另一家则开成了面包店。
21-2-1/10§门或通道 + open onto + 空间§要写打开门后直接到哪里，用 onto 将入口与目标空间相接。directly 若保留，则表示中间没有别的空间。§The library’s rear doors open directly onto a sheltered courtyard.§图书馆后门直接通向一处有遮蔽的庭院。
21-2-2/1§as + 副词 + as + 对照对象§比较触达两类观众的难易程度时，共用 reach，只用 as readily as 引出第二种人或情境。§A digital timetable can reach a rural passenger as quickly as a commuter at the main station.§数字时刻表传到乡村乘客手中，可以和传到总站通勤者手中一样快。
21-2-2/4§have no plans to + 动词原形§说明线上片源补足哪项空缺时，用 have no plans to 表明本地影院没有安排放映；无需推断它永远不会放映。§The council has no plans to close the branch during the repairs.§市议会没有在维修期间关闭分馆的计划。
21-2-2/7§名词 + of its own§说明到场体验还具有独立于录制版本的价值时，用 of its own 强调这项价值为它自身所有。§Reading a play aloud has a rhythm of its own.§朗读戏剧自有其节奏。
21-2-2/9§give + 事物 + a … significance§说明社会场景怎样赋予同一作品新含义时，用 give 连接场景、接受意义的对象和所得意义。§A local guide can give a familiar street a new historical significance.§当地向导能让一条人们熟悉的街道显现出新的历史意义。
21-2-2/10§名词 + 主语 + leave / left out§要说哪一段材料被遗漏，可先给出被省略的事物，再用省略宾语关系词的从句限定它。原句漏掉事件的是 the film。§The appendix records details the first report left out.§附录记录了首份报告遗漏的细节。
21-2-2/12§sustain + 工作或活动§区别于一次性创造岗位，sustain 说明相关工作能够持续。locally 又把受益范围限定在当地。§Regular commissions sustain specialist work in a small printing shop.§稳定的委托业务让小印刷店的专业工作能够持续下去。
21-3-1/5§As + 一个变化, + 同时发生的变化§上升和冷却发生在同一段过程中，用 as 把两个同步的变化连在一起，后面再写云层形成的位置。§As the liquid cools, crystals form along the edge of the tray.§随着液体冷却，托盘边缘逐渐形成晶体。
21-3-1/9§as far as + 地理终点§要说明运动能延伸多远，as far as 后写最远可追踪的位置，避免说成所有水汽都必然止于那里。§In winter the ferry runs as far as the northern harbour.§冬季渡船最远开到北港。
21-3-2/11§评价因素 + matter(s) too§资金与机会之外引入项目质量时，把新因素作主语，以 too 表明它也是必须衡量的条件。§A lower fare helps, but reliability matters too.§票价较低有帮助，但服务是否可靠也很重要。
21-3-2/15§cost + 承担者 + 金钱或时间§措施须有资源支持时，以措施作主语说明谁付出什么。这里 money 与 staff time 共用 cost，表明两类投入都存在。§Repeated inspections cost small shops money and staff time.§反复检查会耗费小商店的资金和员工工时。
21-4-1/1§describe + A + and + 与 A 有关的 B§双资料的引言可用同一动词引出两个不同调查对象。这里 A 是图书馆用户，B 是他们对服务的满意度。§The chart and table describe the trainees and their ratings of the course.§图表与表格介绍了学员构成及其对课程的评价。
21-4-1/8§the remaining + 复数名词 + were + 分类§先前几类已报完时，用 remaining 领出余下人群，再给各子类的读数。各占比必须沿用同一调查总体。§The remaining applicants were apprentices (12%) and retired workers (6%).§其余申请人为学徒（占全体申请人的12%）和退休职工（占6%）。
21-4-2/1§when + 过去分词短语§用 when asked 省去可由主句补回的 the child is，紧凑交代令孩子犹豫的情境。两处指向同一个孩子。§A trainee may recall a rule but hesitate when asked to apply it to a real invoice.§学员可能记得规则，却在被要求把它用于真实发票时犹豫不决。
21-4-2/4§deserve a place … alongside + 做法§提出应把两种方法并用时，deserve a place 说明其中一项值得占一席，alongside 后写与它并行的安排。§Practical workshops deserve a place in the course alongside formal lectures.§在这门课程中，实践工作坊应该与正式讲座并存。
21-4-2/7§equip + 人 + to do§短课究竟帮助孩子做到了什么，要落在一个动作上。equip 后先给受益者，再用 to 指出获得的具体能力。§Basic map-reading lessons equip walkers to choose a safe route home.§基本的识图课能让步行者学会选择安全的回家路线。
21-4-2/17§have + 可用对象 + to do§孩子面前有一段桥体可供测量，用 have 和不定式说明这个实体有什么实际用途，术语便与看得见的活动相连。§The trainees have a real invoice in front of them to check.§学员面前有一张真实发票可以核对。
21-4-2/19§I would + 政策动作 + 范围§提出自己的教学安排时，用 I would 表明这是有理由支持的选择；动词后的范围说明在哪些课堂保留直接教学。§I would reserve one evening a week for supervised practice in every training centre.§我会在每个培训中心每周留出一个晚上开展有指导的练习。
""")



cards("""
10-2-1/2§overtake + 原领先者 + to become + 新排名§先交代谁超过谁，再用 to become 指出这一变化带来的新地位。这里表达结果，没有给国家赋予“为了成为第一”的意图。§Solar power overtook gas to become the island’s largest source of electricity.§太阳能发电超过燃气发电，成为岛上最大的电力来源。
10-2-2/9§need + 人 A + to do X, 人 B + to do Y§需要多类专业人士时，用同一个 need 领起并列宾语，每类人紧跟说明其职责的不定式。这样任务不会配错人。§A theatre staging a musical may need electricians to light the stage, tailors to alter costumes and coaches to train the singers.§一家排演音乐剧的剧院可能需要电工为舞台打光、裁缝修改戏服，以及声乐教练训练歌手。
10-4-2/11§on one’s way home from + 地点§用这一插入的路径说明把短访放进放学回家的真实日程。on 与 spend 不构成“把时间花在……”的搭配。§A nurse can collect a prescription on her way home from work.§护士可以在下班回家的路上去取处方药。
11-1-1/1§份额 + accounted for by + 组成类别§总览引言以总体用水的各份额为起点，accounted for by 是后置的过去分词短语，by 后才列出占这些份额的部门。§The table lists the share of waste accounted for by packaging in each district.§表格列出各区垃圾中包装废弃物所占的比例。
11-2-1/4§grow as a share of + 总体§写出构成比例上升而不是人数必然上升时，把 as a share of 放在 grow 后面，并指明作为分母的总体。§Rail travel grew as a share of all commuter journeys, from 18% to 23%.§铁路通勤在全部通勤行程中的占比从18%升至23%。
11-3-2/15§irrespective of + 疑问词从句§阅读一首诗所获的理解与所在地无关。of 后接 where 从句，明确指出哪一个变化因素不影响结论。§The safety rule applies irrespective of where a contractor buys the equipment.§无论承包商在哪里购买设备，这项安全规定都适用。
12-8-1/6§By the time + 现在时, 主句用现在完成时§在可重复的流程中，以水抵达井底为参考点，主句用 has absorbed 表明吸热到这时已经发生。§By the time the samples reach the desk, the scanner has recorded their labels.§样品送到工作台时，扫描仪已经录下了它们的标签。
13-1-1/4§路线 + continue(d) + 方位 + to meet + 地标§地图中道路没有主观目的，to meet 写的是它向某方向继续延伸后到达的接点。§The cycle path continues west to meet the riverside trail.§自行车道继续向西延伸，与滨河步道相接。
13-1-1/9§地点, directly + 方位 + of + 地标, …§路线涉及起点、终点和参照物时，可用两个逗号单列终点相对于已知地标的位置，避免与 from 引出的入口混淆。§Visitors enter the new hall, directly south of the library, from the main square.§访客从主广场进入新大厅，大厅就在图书馆正南面。
15-1-1/3§动词-ing 作主语, while + 另一动词-ing 主语 + 谓语§while 引出完整的第二个分句，buying fresh coffee 是 ranked 的主语。前后对比两类购买行为的相对排名。§Walking to school was common in the central district, while cycling ranked first in the suburbs.§步行上学在中心区很常见，而在郊区，骑车上学位居首位。
15-1-2/16§to + 动词原形表示行动目标§讨论用另一种方式实现相同目标时，用 to obtain 点明想取得的是租住保障。让取得保障的一方和行动之间的关系清楚。§Some families sign a longer lease to obtain a predictable monthly rent.§一些家庭签订较长期的租约，以获得可预期的月租。
15-2-1/9§A offset the fall in / among B, leaving + 总量 + 状态§一组增长恰好抵消另一组减少时，用 offset 写清方向相反，再让 leaving 说明总量保持何种状态。§The rise in evening bookings offset the fall in daytime bookings, leaving the weekly total unchanged.§夜间预订的增长抵消了日间预订的下降，每周总量未变。
15-3-2/14§to place an order§要把广告效果落到实际行为上，可以用 place an order 表示下单。前后文要交代由谁做出购买决定。§After comparing the delivery dates, the shopkeeper called the supplier to place an order.§比较过交货日期后，店主致电供应商下了订单。
16-3-1/8§A and B would each have + 数量§两处都会发生相同改动时，将 each 放在 would 和 have 之间，明确读数是每处分别的数量。§The east hall and the west hall would each have three entrances.§东厅和西厅将各设三个入口。
17-1-1/7§道路, which would + 动词§先在规划图中找到一条具体道路，再用逗号后的 which 从句交代它在新布局中的去向。would 保留拟议语气。§The proposal includes a riverside path, which would connect the park to the station.§方案包括一条滨河步道，拟将公园与车站连接起来。
17-1-2/1§the risk involved in + 动词-ing§把不同活动的风险拿来比较时，以 involved in 限定是哪种活动带来的风险。in 后动作以 -ing 形式出现。§The risk involved in changing a timetable is small if the old service can be restored.§如果旧服务可以恢复，更改时刻表的风险就很小。
17-3-2/14§compel + 人 + to do§讨论强制留任时，先写受到约束的人员，再用 to stay 写他们被迫做的事。这里的不定式说明强制规定的内容。§Compelling a new teacher to stay in one district for five years may limit their career choices.§要求新教师在同一地区任教五年，可能限制其职业选择。
18-4-2/19§for longer§要说工作或纳税维持的时间更长，把 for longer 接在行动后。此处 pay 的宾语是 taxes，for longer 交代时长。§A later closing time allows commuters to use the library for longer.§延后闭馆时间使通勤者能在图书馆停留更久。
19-4-1/11§数量差 + more than in + 参照组§同一指标跨年龄组比较时，可在 than 后用 in 加组别，把重复的活动省去。30 是两组人数之差。§Some 260 people attended the afternoon session, 40 more than in the evening session.§约260人参加了下午场，比晚场多40人。
20-2-1/11§at the lower end of + 地标§图上有岔路或细长地块时，先用 at the lower end of 指明设施所在的一端，再给附近参照物。§A drinking fountain stands at the lower end of the ramp.§坡道的下端设有饮水处。
20-3-1/8§each + 谓语 + 相同读数§两个类别各自占比相同时，将 each 放在谓语前，提醒读者数字适用于每一类。§The north and south entrances each handled 12% of all arrivals.§北入口和南入口各接待了全部到访者的12%。
20-4-1/4§季节或日期, when + 该时点的事件§先给出春季作为起点，再用 when 从句说明那时刚开始的种植活动。when 回指前面的时间。§The survey begins in September, when students return to campus.§调查在九月启动，届时学生返校。
21-2-2/8§prompt + 人 + to do§把现场的笑声写成诱因，用 prompt 和不定式具体说明演员作出的调整。台词节奏因观众的即时反应而改变。§An unexpected question may prompt a speaker to explain the diagram again.§一个意外的问题可能促使演讲者把图示再解释一遍。
21-4-2/3§leave A until + 延后的时点§先说把游戏搁置，再用 until 从句指出要等到什么时候才开始。until 引出的内容是时间界限。§Some schools leave outdoor games until the final lesson is over.§有些学校把户外游戏安排到最后一节课结束之后。
21-4-2/12§when to do A and when to do B§判断什么时候应选哪种运算时，把两个 when 加不定式的间接问题并列起来。两处重复 when 突出选择时机。§The course teaches drivers when to stop and when to signal for help.§课程教司机判断何时应停车、何时应发出求助信号。
""")
manual["10-2-2",9] = (*manual["10-2-2",9][:4],"10-2-2 换题例句")
cards("""
21-4-2/6§demonstrate how to + 动词原形§说清教师具体示范哪项技能时，把 how to 短语做 demonstrate 的宾语；how 关心操作方法。§The instructor demonstrates how to check the brakes before a downhill ride.§教练示范在骑车下坡前如何检查刹车。
""")


cards("""
10-3-2/13§do little to + 动词原形§承认还可以复制围巾花样，同时说明这种做法对挽回传统知识帮助有限。little 限定的是实际成效。§A brighter label does little to explain how the medicine should be stored.§标签颜色更鲜艳，对说明药品应如何保存没多大帮助。
10-4-2/4§make an exception where + 条件§已经给出通常立场后，用 exception 标出边界，where 从句说明什么情况下值得改变做法。§The council could make an exception where a household has no other source of heat.§如果某户没有其他供暖来源，市议会可以为其破例。
12-8-2/14§be at stake§需要说明哪项利益可能受损时，把它放在 be at stake 的主语位置。这里正是安全风险构成保留成人责任的条件。§Children should wear protective glasses whenever their eyesight is at stake.§只要可能危及视力，儿童就应佩戴护目镜。
13-4-2/10§at the moment that + 完整分句§强调两个变化同时打击家庭时，用 the moment that 将失业与粮价上涨放在同一个时间点。§Winter fares increased at the moment that the factory cut weekend shifts.§工厂削减周末班次之时，冬季票价也上涨了。
15-3-2/4§the argument that + 完整主张§要评议一个观点的说服力，先用 that 从句写全它主张的内容。people 是从句主语，attention 是 paying 的宾语。§The argument that libraries need longer hours is strongest in districts with many shift workers.§在倒班职工较多的地区，图书馆应延长开放时间这一主张最有说服力。
15-4-1/9§主句, as did + 另一组§后一组在同一薪资档位，无须重复 earned between …。as did 后换上新的百分比和群体，did 替代一般过去时实义动词。§Twenty per cent of apprentices worked at weekends, as did 35% of junior managers.§学徒中有20%周末上班，初级经理中有35%也是如此。
15-4-2/6§decide (that) + 完整判断§说某人如何从一次经历推断自己的能力时，decide 后的 that 从句给出她得出的判断。after 短语插在中间，只交代推断发生的背景。§After one crowded journey, a visitor may decide that the bus is always late.§仅经历一次拥挤的行程后，访客可能就认定公交车总是晚点。
15-4-2/13§take A as proof that + 完整判断§说明一个人怎样解读某件事时，take 后写所见事实，as proof that 后写据此误以为已得到证实的结论。§A driver may take an empty car park as proof that the shop has closed.§司机可能把空无一车的停车场当作商店已经停业的证据。
15-4-2/17§列举若干行动, all of which + 谓语§多个行动都产生同一种有利作用时，用 all of which 回收整列行动，再一次说明共同结果。§Students can draw a map, check a timetable or compare two fares, all of which develop planning skills.§学生可以绘制地图、查阅时刻表或比较两种票价，这些活动都能培养规划能力。
17-2-1/2§with + 资金来源 + providing + 金额或份额§总额上升后还需交代钱从哪里来。with 引导的短语有自己的逻辑主语 local taxes，providing 写明它的贡献。§Workshop income rose, with evening classes providing most of the extra revenue.§工作坊的收入增加了，新增收入大多来自夜课。
17-3-2/6§might have been + 过去分词§提出关于某事过去为何设立的一种可能解释时，用完成式被动保留不确定性。主语 scholarship 是被设立的一方。§The weekend route might have been introduced to serve workers on late shifts.§这条周末线路当初可能是为上晚班的员工开设的。
17-3-2/8§even where + 条件从句§先确定一个普遍需要，再指出即使缺少某种制度安排，这项需要仍然存在。even where 表示让步下的适用范围。§A patient still needs clear instructions, even where no interpreter is available.§即使没有口译人员，患者仍需要清楚的说明。
17-4-2/6§leave + 人 + feeling + 感受§就诊时长除了影响检查内容，还可能影响患者离开时的感受。用 leave … feeling 写这次接触造成的主观结果。§A hurried reply can leave a caller feeling unwelcome.§仓促的一句答复可能让打电话的人觉得自己不受欢迎。
18-2-1/10§earn between + 金额 A + and + 金额 B§收入分档有上下限时，只需以家庭作主语，用 earn between 交代落入哪个区间，再注明各时点的人数。§Around 600 respondents earned between £25,000 and £34,999 a year.§约600名受访者的年收入介于25,000至34,999英镑之间。
19-3-1/6§物料 + be added to + 接收物§要把新进入流程的材料作为信息焦点，用 be added to，to 后写接收它的物质；下一分句再给产物。§A measured amount of salt is added to the warm water.§将定量的盐加入温水中。
20-1-2/1§put + 受影响者 + at risk§停水的影响不止落在欠费者一人身上。把受影响群体置于 put 与 at risk 之间，再说明其中还包括谁。§Removing the handrail would put visitors with poor balance at risk.§拆除扶手会使平衡能力较弱的访客面临危险。
20-2-2/7§人 + 动词-ing 短语 + 主句谓语§主语核心是 a younger child，staying with grandparents 缩小孩子的范围，主句谓语是 has。这样能指定真正拥有练习机会的是谁。§A pupil spending the weekend with a local artist has time to finish a longer sketch.§一名与当地画家共度周末的学生，有时间完成一幅更费时的素描。
20-3-2/8§would have been + 过去分词§谈减少航班可省掉的燃油时，比较对象是按原计划本会被烧掉的燃油。完成式被动写出这种反事实情形。§Food that would have been discarded was distributed through the neighbourhood café.§原本会被丢弃的食品由社区咖啡馆分发了出去。
21-1-2/10§若干并列项目, all of which + 共同结果§地基、电梯和防火设施分别增加成本。all of which 把清单中的每一项都纳入同一个结果。§The clinic needs a lift, a wider entrance and new lighting, all of which increase the renovation budget.§诊所需要电梯、更宽的入口和新照明，这些都将增加改造预算。
21-3-1/4§名词 + moving in from + 来源地§气流是句子的主语，moving in from the sea 紧接在它后面说明来源和方向；主句再说它遇到山脉。§Warm air moving in from the south reaches the valley in the afternoon.§从南方移入的暖空气在下午抵达山谷。
21-4-2/9§when + 动词-ing 主语 + 谓语§when 引出完整的条件从句。completing a worksheet 是该从句的主语，becomes 才是谓语，这样能把“完成练习单”作为被评价的事情。§Practice loses its purpose when copying an answer becomes the goal of the lesson.§一旦抄写答案成为教学目标，练习便失去了意义。
""")

cards("""
11-2-2/12§名词 A + followed by + 名词 B§先警告、再次违规才罚款，用 followed by 的过去分词短语把递进的处理次序写清。句首条件同时限制两步的实施。§A reminder followed by a personal call may resolve an unpaid invoice.§先发提醒再亲自致电，可能就能解决一笔账款拖欠的问题。
15-3-1/9§are + 过去分词 A, B and C§同一种物料连续接受三项处理时，首个 are 可由后面的分词共用。顺序应与流程图一致。§The jars are washed, inspected and carried to the packing bench.§这些罐子依次经过清洗和检查，再送至包装台。
""")

# These final readings distinguish surface-identical clauses and lexical senses.
# They are applied after witness selection so that independent, checked rows stay stable.
final_cards={}
def final_cards_from(block):
    for line in block.strip().splitlines():
        ident,lab,use,en,zh=line.split("§")
        id,n=ident.rsplit("/",1)
        final_cards[id,int(n)]=(lab,use,en,zh,"自拟例句")

final_cards_from("""
11-1-1/10§with + 百分比 + 过去分词 + by + 使用者§两类用水并列时，先写工业所占的比例和 used by，再在家庭用水处省去能恢复的 used。每个比例都要跟对类别。§The pattern was reversed in the town, with 55% of the water used by households and 30% by factories.§该镇的情况恰好相反，55%的水用于家庭，30%用于工厂。
11-1-2/10§link A to B§介绍接驳服务时，先写它连接的出发地，再由 to 引出另一端。原句将 linking 短语紧接在 bus 后，说明是哪一种巴士。§A footpath links the railway station to the clinic.§一条步道将火车站与诊所连接起来。
11-1-2/11§doing A + will do more for X than + doing B§两种方案要按同一个目标比较。以两个 -ing 短语分别代表修桥和建支线，for local access 交代比较的标准。§Extending clinic hours will do more for local patients than repainting the waiting room.§延长门诊时间比重新粉刷候诊室更能惠及当地患者。
11-3-2/7§knowing whether … or … + 主句谓语§把“能否分清两种意思”写成主语。knowing 统领 whether 引出的选择，原句的谓语是 may decide。§Knowing whether a caller is reporting a leak or asking about a bill helps staff find the right colleague.§辨清来电者是在报告漏水还是在咨询账单，有助于工作人员找到负责的同事。
12-5-1/8§人群名词 + aged + 年龄区间§调查对象按年龄分组时，用 aged 紧接人群名词，写清组别边界，再另报活动比例。§Residents aged 35 to 44 made the most evening journeys.§35至44岁的居民夜间出行次数最多。
12-7-2/12§主句, allowing + 人或机构 + to do§先写可以分阶段实行，再说明这项安排给城市带来什么操作空间。allowing 连接安排与可实现的具体行动。§The timetable can be revised monthly, allowing the operator to add buses as demand grows.§时刻表可以每月调整，运营方因而能随需求增长增派车辆。
13-3-2/5§turn + 输入 + into + 产出§计算模型把已有读数转化成另一种信息。把原料或数据放在 turn 后，把新产物放在 into 后。§A mapping tool turns street photographs into a model of the neighbourhood.§制图工具把街道照片转化成社区模型。
13-4-2/13§给予更多资源的动作 + may simply push up + 价格§giving people more money 是主句的主语，may push up 才是谓语。用 simply 指出若供应中断，额外现金可能只会抬价。§Offering every buyer a grant may simply push up prices if no more homes can be built.§如果无法增建住房，给每名买家发补助可能只会推高房价。
14-4-1/2§remain in place§对照两张地图时，把改造后仍在原位的设施作主语。in place 指位置保留，随后可另写发生变化的部分。§The railway arches remain in place beside the new square.§新广场旁的铁路拱桥仍在原处。
15-1-2/1§Where + 条件, 动词-ing 作主语 + 谓语§where 先限定租约容易中止的地方，随后 buying a home 作 gives 的主语。这样住房带来安全感的判断有了适用边界。§Where evening buses are infrequent, owning a bicycle gives shift workers a way home.§在晚间公交稀少的地方，拥有自行车让倒班职工有办法回家。
15-2-2/2§disagree with the prediction that + 完整预测§反对的不是某项技术，而是一个绝对预测。with 后给 prediction，that 从句再准确写出这项预测的内容。§I disagree with the prediction that remote lessons will replace every practical class.§我不赞同远程教学将取代所有实践课的预测。
15-4-2/16§while + 动词-ing 表示同时兼顾§鼓励孩子时还可以把边界说准确。while 后用 being 接上同一批成年人同时能做到的第二件事。§A tutor can praise a pupil’s effort while being honest about an error in the method.§导师可以肯定学生的努力，同时如实指出方法上的错误。
16-1-1/10§time + 主语 + spent + 并列的动词-ing§time 是家务所耗的总时间，washing、preparing 和 cleaning 都是花时间做的事。全句的谓语 fell 最终报告这个总量下降。§The time staff spent checking orders, printing labels and packing parcels fell after the move.§搬迁之后，员工用于核对订单、打印标签和打包的时间减少了。
16-1-2/8§A can turn into B§原先的兴趣本身逐渐发展为一次调查，因此 turn 后不另加宾语。into 后的名词是发展出的新状态。§A brief conversation at the archive can turn into a joint research project.§档案馆里一次简短的交谈可能发展成一个合作研究项目。
16-3-2/3§收费或待遇 + linked to + 依据§要写税费按某个尺度制定，可在名词后用 linked to 引出依据。这里的关联具体是收费与含糖量挂钩。§A heating allowance linked to winter temperatures would respond to local conditions.§与冬季气温挂钩的取暖补贴能够因地制宜。
16-3-2/14§act on + 信号、信息或建议§孩子不仅能看见价格变化，还能够据此选择零食。on 后写促成决定的依据。§Passengers can act on a delay notice only if it reaches them before they leave home.§乘客只有在出门前收到延误通知，才能据此调整安排。
17-1-1/3§设施 + would link A to B§拟建道路或桥梁的作用是连接两处地点。would 标出方案语气，link 与 to 分别带出连接的两端。§A covered walkway would link the new ward to the existing hospital.§一条有顶走廊将把新病区与现有医院连接起来。
17-2-1/10§spending on + 项目 + 变化谓语§spending 在这里是“支出”这一统计指标，on 指明项目。整个名词短语作主语，随后用 nearly doubled 报告它的变化。§Spending on lighting fell from £80,000 to £62,000 after the renovation.§翻新后，照明支出从8万英镑降至6.2万英镑。
17-2-2/2§partly because A and partly because B§问题有两个并行原因时，重复 partly because，给两项各自一个完整分句，也表明任何一项都不是唯一解释。§Evening classes filled quickly partly because fees were low and partly because the last bus left after class.§夜课很快报满，部分原因是学费低，也因为末班车在下课后才开。
18-1-1/5§with + X people in ten + 动词-ing§先概括两国数值接近，再用“每十人中约三人”把比例具象化。living in cities 说明这些人有什么共同特征。§The two districts were similar, with about four people in ten renting their homes.§两个地区情况接近，约每十人中有四人租房居住。
19-3-2/2§prevent + 不利事件 + from + 动词-ing§把小损失与更严重后果之间的因果链写清。prevent 后放原本可能引发问题的事件，from 后说明被避免的后果。§A spare bus can prevent a breakdown from leaving passengers at the roadside.§备用公交车可以避免车辆故障导致乘客滞留路旁。
19-4-2/1§动词-ing 短语作主语 + can make + 宾语 + 动词原形§先把“找到熟悉食材”作为一项具体经验，再用 make … feel 写它引起的感受。这里是小区显得更像家。§Hearing a familiar song can make a crowded station feel less strange.§听到一首熟悉的歌，会让拥挤的车站显得没那么陌生。
20-1-2/12§收费或规则 + apply to + 适用范围§提出分级水价时，以价格标准为主语，to 后限定它作用于哪部分消费。读者据此知道基本用量以内不属于这档收费。§The higher fare applies to journeys that begin after midnight.§较高票价适用于午夜以后出发的行程。
20-2-1/5§地物 A, followed by B and then C§沿河用固定方向描述布局时，followed by 和 then 标出行进中依次见到的地块。这里的次序是空间上的。§Along the eastern wall, the workshop comes first, followed by the store and then the loading bay.§沿着东墙依次是车间、库房和装卸区。
20-2-1/6§with + 设施 + between A and B§主句已定好农舍的位置，with 短语再以两个地标定位鸡舍。between 的两端必须都能在图中找到。§The clinic faces the square, with a covered path between it and the bus stop.§诊所面向广场，一条有顶步道位于诊所与公交站之间。
20-3-1/4§数据 A, followed by B at + 数据§要给出前两名时，先写最大群体及其份额，再用 followed by 和 at 为第二名配上读数。§Rail commuters accounted for 46% of journeys, followed by bus passengers at 28%.§铁路通勤占全部行程的46%，其次是公交出行，占28%。
21-2-2/18§earn a living + 动词-ing§说明现场活动的经济作用时，把从业者赖以谋生的行动接在 earn a living 后。presenting 写的是当地艺术家用什么工作养活自己。§Several residents earn a living repairing instruments for the local orchestra.§几名居民靠为当地管弦乐团维修乐器谋生。
21-4-1/4§closely followed by + 紧随者§读数排名接近时，用 closely 同时传达次序和差距小。明确最不满意的是期刊供应，Wi-Fi 可靠性紧随其后。§Complaints about delays were most common, closely followed by complaints about crowded platforms.§关于延误的投诉最多，关于站台拥挤的投诉以很小差距位居其次。
21-4-2/2§even though + 已承认的事实§算式本身已经学过，但选用减法的情境仍然陌生。用 even though 把这两项容易混淆的事实放在同一句里。§Practical lessons deserve more time even though basic rules still require direct explanation.§尽管基本规则仍需教师直接讲解，实践课也值得占用更多课时。
""")
if __name__=="__main__":
    main()
