from syntax_support import *
def notes(id,n,details):
 a=json.loads((H/'句法数据'/(id+'.json')).read_text());s=[s for g in a['paragraphs'] for s in g][n-1]
 fix(id,n,[(c['role'],c['subject'],c['predicate'],c['tense']) for c in s['clauses']],details)
notes('4-1-1',6,[['让步状语','Despite the lower rate','despite后接名词短语，说明虽然该组贫困率较低，绝对人数仍大。'],['宾语与分词定语','933,000 people living in poverty','整体为contained的宾语，living in poverty修饰people。'],['同位比较补充','just over half the total for all households combined','补充说明933,000人占全体贫困人口的比例，不是contained另带的第二个独立宾语。']])
notes('4-1-2',4,[['双宾语','gives its reader control over the pace and order of an explanation','its reader为gives的间接宾语，control为直接宾语；over短语补充说明能控制解释的速度和顺序。']])
notes('4-2-1',9,[['并列主语与宾语','Lighting, television and radio together took a further 15%','三个用途共同作主语，took为过去时谓语，a further 15%为宾语。'],['同位比较补充','the same share as vacuum cleaners, food mixers and electric tools combined','the same share补充15%的相等比较；combined表示吸尘器、搅拌机和电动工具三个用途合计，不只修饰cleaners。']])
notes('4-4-2',7,[['动名词主语','Missing the rest of the lesson','错过余下课程这一行为作leaves和makes的共同主语。'],['第一组宾语与补足语','leaves him even further behind','him为leaves的宾语，further behind说明落后更多的状态，even加强程度。'],['第二组宾语与补足语','makes another interruption more likely next time','another interruption为makes的宾语，more likely为形容词宾补，next time是时间状语。']])
notes('4-4-2',15,[['并列动名词主语','Teaching a missing skill and changing how attention is earned','两项动作由and连接，故主句系动词用复数are；how attention is earned整体作changing的宾语。'],['独立补充结构','each directed at a reason the behaviour was worth repeating','each指两种应对方法中的每一种，directed为过去分词补充其针对的原因。'],['省略关系副词','a reason the behaviour was worth repeating','reason后省略why，the behaviour为从句主语，worth repeating作was后的表语。']])
print('book4 remaining components reviewed')
