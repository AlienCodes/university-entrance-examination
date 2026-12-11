"""Build sentence-aligned teaching notes from the definitive video text.

Run with spaCy 3.8 and en_core_web_sm 3.8.0. The corrections below refer to
the original English words. --source accepts the sentence folder or any of
its documented parent folders, including a repository root.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

import spacy
from spacy.tokens import Doc, DocBin

HERE = Path(__file__).resolve().parent
SUBJECT = {"nsubj", "nsubjpass", "csubj", "csubjpass", "expl"}
AUX = {"aux", "auxpass", "neg"}
FINITE_TAG = {"VBD", "VBP", "VBZ", "MD"}
VERB_TAG = FINITE_TAG | {"VB", "VBN", "VBG"}
CL_DEP = {"ROOT", "conj", "relcl", "ccomp", "csubj", "csubjpass", "advcl",
          "acl", "xcomp", "parataxis", "pcomp"}
BORDER = {",", ";", ":", ".", "!", "?", "—"}
MODAL = {"can", "could", "may", "might", "must", "should", "would",
         "will", "shall", "'ll", "’ll"}
COPULAR = {"be", "seem", "appear", "become", "remain", "look", "feel",
           "prove", "turn", "sound", "stay", "grow"}
BARE = {"let", "help", "make", "see", "hear", "watch", "feel", "have",
        "notice", "enable"}
MARKERS = {"than", "as", "when", "where", "whenever", "wherever", "while",
           "if", "although", "though", "because", "until", "before", "after",
           "since", "once", "unless", "whether", "that", "why", "how", "what",
           "which", "who", "whose", "whom", "whereas", "whatever", "whoever",
           "lest"}
TIME_WORD = re.compile(r"\b(?:day|week|month|year|century|centuries|decade|hour|minute|morning|night|summer|winter|spring|autumn|period|time|stage|midnight|noon|today|yesterday|weekend|January|February|March|April|May|June|July|August|September|October|November|December|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)s?\b|\b(?:19|20)\d{2}\b",re.I)
FREQ = {"usually","often","sometimes","frequently","rarely","seldom","never",
        "always","regularly","repeatedly","normally","occasionally","typically"}
SEQ = {"then","subsequently","initially","formerly","previously","eventually",
       "finally","later","already","still","now","recently","again","thereafter"}
DISCOURSE = {"overall","however","instead","nevertheless","consequently",
             "therefore","similarly","alternatively","otherwise","likewise"}
DEGREE = {"almost","approximately","about","around","nearly","roughly",
          "slightly","considerably","much","far","just","only","particularly",
          "relatively","nearly","exactly","substantially","especially","at least"}
PREP_COMP = {"depend on","rely on","consist of","refer to","lead to","result in",
             "result from","contribute to","account for","wait for","pay for",
             "allow for","benefit from","suffer from","deal with","cope with",
             "look at","look for","listen to","belong to","apply to","apply for",
             "focus on","draw on","prevent from","protect from","differ from",
             "participate in","object to","turn into","divide into","range from",
             "range between","stem from","interfere with","interact with","care for",
             "ask for","prepare for","invest in","insist on","respond to","count on",
             "specialise in","participate in","graduate from","qualify for","act on"}

# token>governor/dependency[/part-of-speech tag]. A # suffix selects a repeated
# word by its one-based occurrence. The parser is never run on edited English.
REATTACH = {
    '10-1-1:1': 'and>show/cc share>show/dobj',
    '10-1-1:4': 'heating>accounts/nsubj difference>cent/appos',
    '10-1-1:6': 'Taken>use/advcl forms>use/nsubj heating>of/pobj use>use/ROOT/VBP and>use/cc account>use/conj/VBP',
    '10-1-1:7': 'Other>appliances/amod appliances>account/nsubj account>account/ROOT/VBP proportion>cent/conj',
    '10-1-2:1': 'and>child/cc one>child/conj',
    '10-1-2:5': 'before>serve/mark punishment>serve/nsubj serve>takes/advcl',
    '10-1-2:7': 'ask>show/xcomp child#2>show/dative',
    '10-1-2:8': 'When>waits/mark',
    '10-1-2:11': 'help>require/xcomp',
    '10-1-2:14': 'set>agree/conj/VB',
    '10-1-2:15': 'handing>practise/xcomp/VBG over>handing/prt controller>handing/dobj',
    '10-1-2:16': 'either>teach/nsubj unexplained>leaving/oprd',
    '10-1-2:17': 'recognise>is/xcomp is#2>make/advcl',
    '10-2-1:8': 'million#2>to/pobj later>climbed/advmod',
    '10-2-1:12': 'to>went/prep/IN last>to/pobj/JJ in#2>went/prep',
    '10-2-2:3': 'students>allowing/dobj choose>allowing/xcomp encourage>using/advcl',
    '10-2-2:5': 'yet>be/cc struggle>be/conj/VB',
    '10-2-2:7': 'across>extend/prep with>degree/prep help>train/xcomp',
    '10-2-2:9': 'engineers>need/dobj maintain>engineers/acl interpreters>engineers/conj/NNS and>interpreters/cc lawyers>interpreters/conj advise>lawyers/acl',
    '10-2-2:12': 'student>read/nsubj puzzled>student/acl read>read/ROOT see>read/advcl',
    '10-2-2:13': 'Establishing>has/csubj has>has/ROOT',
    '10-3-1:4': 'shown>graduates/acl',
    '10-3-2:1': 'streets>make/dobj look>make/xcomp/VB',
    '10-3-2:2': 'it>make/dobj easier>make/oprd',
    '10-3-2:5': 'if>stock/mark shops>stock/nsubj the#2>border/det border>of/pobj stock>get/advcl/VBP parts>stock/dobj',
    '10-3-2:8': 'alike>becomes/acomp/JJ',
    '10-3-2:12': 'it>makes/dobj harder>makes/oprd earn>makes/xcomp',
    '10-3-2:13': 'Once>retires/mark the>weaver/det last>weaver/amod skilled>weaver/amod weaver>retires/nsubj retires>does/advcl/VBZ putting>does/csubj',
    '10-3-2:14': 'change>judge/dobj positive>judge/oprd',
    '10-3-2:16': 'buy>something/acl',
    '10-4-1:7': 'measure>developed/conj/VBP',
    '10-4-2:2': 'charge>recurs/nsubj the>charge/det same>charge/amod',
    '10-4-2:3': 'receive>outweigh/advcl',
    '10-4-2:4': 'is>make/advcl a>museum/det museum>keep/dobj open>keep/oprd/JJ',
    '10-4-2:7': 'if>opened/mark room>opened/nsubjpass housing>room/acl/VBG exhibits>housing/dobj opened>has/advcl',
    '10-4-2:9': 'For>preserves/prep is>museum/relcl helping>preserves/advcl museum#2>helping/dobj meet>helping/xcomp',
    '10-4-2:12': 'that>visit/det',
    '10-4-2:13': 'missed>detail/acl/VBN time>missed/npadvmod or>notice/cc ask>notice/conj',
    '10-4-2:15': 'and>keep/cc charge>keep/conj',
    '10-4-2:17': 'protecting>is/csubj is>is/ROOT For>is/prep',
    '11-1-2:2': 'I>favour/nsubj therefore>favour/advmod favour>favour/ROOT giving>favour/xcomp rail>giving/dative provided>kept/mark kept>favour/advcl',
    '11-1-2:3': 'is#2>is/advcl',
    '11-1-2:8': 'trains>allow/dobj run>allow/xcomp',
    '11-1-2:11': 'is>do/advcl repairing>do/csubj it>repairing/dobj do>do/ROOT than>more/prep',
    '11-2-1:2': 'The>charts/det charts>list/nsubj list>list/ROOT/VBP French>list/dobj/NN',
    '11-2-1:5': 'Students>accounted/nsubj accounted>accounted/ROOT and>cent/cc cent#2>cent/conj rise>cent/appos',
    '11-2-1:7': 'and>cent/cc cent#2>cent/conj in>cent/prep in#2>cent#2/prep',
    '11-2-1:9': 'fell>share/relcl',
    '11-2-2:1': 'If>means/mark recycling>means/csubj means>is/advcl duty>is/nsubj it>recycle/dobj is>is/ROOT',
    '11-2-2:3': 'In>raise/prep however>raise/advmod making>raise/csubj collection>making/dobj convenient>making/oprd raise>raise/ROOT',
    '11-2-2:5': 'nowhere>have/dobj store>nowhere/acl',
    '11-2-2:7': 'store>bottles/acl',
    '11-2-2:8': 'recycle>allow/xcomp throw>material/relcl away>throw/prt',
    '11-2-2:12': 'explained>is/advcl is>is/ROOT',
    '11-2-2:14': 'for>reserve/prep have>reserve/advcl',
    '11-3-2:5': 'need>ask/ccomp',
    '11-3-2:7': 'in>decide/prep knowing>decide/csubj accepting>expressing/conj decide>decide/ROOT',
    '11-3-2:9': 'At>appear/prep translated>instructions/amod instructions>appear/nsubj appear>appear/ROOT',
    '11-3-2:11': 'a>parent/det parent>With/pobj interpreting>parent/acl/VBG',
    '11-3-2:12': 'it>makes/dobj possible>makes/oprd hear>ask/conj/VB private>in#2/pobj ask>makes/xcomp',
    '11-3-2:14': 'where>conveys#2/mark conveys#2>conveys/advcl/VBZ irony>conveys#2/dobj',
    '11-4-1:3': 'gave>visitors/relcl',
    '11-4-1:5': 'were>were/ROOT so>were/cc accounted>were/conj',
    '11-4-1:6': 'satisfied>was/nsubj satisfied#2>as#2/pobj',
    '11-4-1:8': 'After>became/prep satisfied>became/nsubj',
    '11-4-2:1': 'staff>hospitals/relcl',
    '11-4-2:6': 'government>is/nsubj maintain>train/conj/VB roads>maintain/dobj and>maintain/cc stock>maintain/conj/VB clinics>stock/dobj with>stock/prep is>is/ROOT placed>is/acomp/JJ than>better/prep one>than/pobj struggling>one/acl',
    '11-4-2:10': 'become>count/advcl goods>count/nsubj produces>goods/relcl and>goods/cc treatment>goods/conj count>count/ROOT/VBP as>count/prep',
    '11-4-2:11': 'us>tells/dative little>tells/dobj',
    '11-4-2:12': 'that>recognise/dobj recognise>value/relcl when>costs/mark costs>recognise/advcl the>factory/det factory>costs/dative',
    '11-4-2:14': 'even>if/advmod if>reduces/mark meeting>reduces/csubj that>condition/det condition>meeting/dobj reduces>depend/advcl',
    '12-5-1:7': 'the#2>highest/det highest>53.3/appos recorded>highest/acl',
    '12-5-2:3': 'In>favour/prep favour>favour/ROOT making>favour/xcomp findings>making/dobj available>making/oprd asking>favour/advcl',
    '12-5-2:4': 'uses>to/pobj/NNS holder>anticipated/nsubj anticipated>uses/relcl/VBD',
    '12-5-2:5': 'scholars>allows/dobj trace>allows/xcomp across>exchanges/prep document>exchanges/relcl',
    '12-5-2:8': 'manufacturer>allows/dobj identify>allows/xcomp',
    '12-5-2:11': 'and>methods/cc aggregate>findings/amod/JJ findings>methods/conj allowing>publish/advcl researchers>allowing/dobj inspect>allowing/xcomp',
    '12-5-2:13': 'rivals>lets/dobj copy>lets/xcomp',
    '12-5-2:14': 'publish>license/conj then>publish/advmod use>instructions/acl free>use/advmod',
    '12-5-2:17': 'people>leaves/dobj exposed>leaves/oprd',
    '12-6-1:2': 'and>become/cc carriageway>carry/nsubj',
    '12-6-1:4': 'the>road/det main>road/amod road>runs/nsubj',
    '12-6-2:3': 'have>outweigh/advcl',
    '12-6-2:7': 'running>keep/oprd qualifying>after/pcomp/VBG',
    '12-6-2:11': 'remain>go/advcl/VBP',
    '12-6-2:12': 'recruits>of/pobj/NNS',
    '12-6-2:13': 'entry>costs/nsubj work>into/pobj costs>costs/ROOT/VBZ young>people/amod people>costs/dative income>costs/dobj the>country/det country>people/conj tax>revenue/compound',
    '12-6-2:15': 'lead>repaid/advcl and>lead/cc housing>is/nsubj is>lead/conj',
    '12-6-2:16': 'difference>tips/nsubj duration>in/pobj tips>tips/ROOT/VBZ balance>tips/dobj',
    '12-6-2:17': 'the>calculation/det calculation>changes/nsubj',
    '12-7-1:2': 'Once>week/advmod',
    '12-7-1:5': 'widened>widened/ROOT/VBD',
    '12-7-2:1': 'whose>bus/poss last>bus/amod bus>leaves/nsubj home>bus/advmod ends>leaves/advcl',
    '12-7-2:2': 'Equally>create/advmod adding>create/csubj buses>adding/dobj create>create/ROOT',
    '12-7-2:3': 'reliable>transport/amod everyday>transport/amod transport>give/dative together>justify/advmod',
    '12-7-2:4': 'argument>concerns/nsubj a>railway/det separate>railway/amod railway>for/pobj concerns>concerns/ROOT/VBZ much>concerns/advmod',
    '12-7-2:5': 'Where>share/mark express>trains/amod/JJ stopping>express/conj/JJ trains>share/nsubj share>leave/advcl/VBP tracks>share/dobj',
    '12-7-2:6': 'free>free/ROOT slots>free/dobj helping>free/advcl',
    '12-7-2:7': 'passengers>allow/dobj make>allow/xcomp',
    '12-7-2:10': 'after>misses/prep train>after/pobj hour>lose/dobj',
    '12-7-2:11': 'that>wait/det wait>shorten/dobj/NN possible>make/oprd',
    '12-7-2:12': 'city>allowing/dobj extend>allowing/xcomp',
    '12-8-1:2': 'brought>pumped/conj/VBN',
    '12-8-1:7': 'up>pumped/prep the>well/det production>well/compound well>up/pobj/NN labelled>unit/acl/VBN',
    '12-8-2:1': 'or>learn/cc come>learn/conj expect>come/xcomp',
    '12-8-2:2': 'manage>decisions/relcl',
    '12-8-2:4': 'private>seems/acomp',
    '12-8-2:5': 'and>turns/cc an>adult/det adult>cooks/nsubj cooks>turns/conj',
    '12-8-2:6': 'issue>makes/dobj plainer>makes/oprd/JJR',
    '12-8-2:7': 'waiting>notice/oprd',
    '12-8-2:13': 'coat>wear/dobj',
    '12-8-2:14': 'is>retain/advcl and>retain/cc explain>retain/conj that>imposes/dobj shared>time/amod/VBN time>imposes/nsubj imposes>limits/relcl/VBZ',
    '12-8-2:15': 'children>let/dobj decide>let/xcomp',
    '13-1-1:3': 'the>stops/det roadside>stops/compound stops>replaced/dobj/NNS and>replaced/cc',
    '13-1-1:4': 'continued>crossed/conj north>continued/advmod meet>continued/advcl',
    '13-1-2:1': 'with>order/prep and>be/cc be#2>be/conj comes>explain/ccomp',
    '13-1-2:4': 'Everyday>mistakes/amod',
    '13-1-2:8': 'with>lost/prep',
    '13-1-2:11': 'Someone>lose/nsubj colleague>with/pobj lose>lose/ROOT',
    '13-1-2:13': 'without>leave/prep turn>friend/acl',
    '13-1-2:16': 'a>tenant/det tenant>give/dative check>time/acl explain>pauses/advcl',
    '13-2-1:6': 'From>narrowed/prep gap>narrowed/nsubj narrowed>narrowed/ROOT/VBD with>narrowed/prep half>fifths/conj',
    '13-2-2:1': 'when>takes/advmod choosing>takes/csubj takes>afternoons/relcl',
    '13-2-2:3': 'than>warrants/mark the>decision/det decision>warrants/nsubj warrants>demand/advcl/VBZ',
    '13-2-2:5': 'and>offers/cc other>offers/dep discount>other/dep',
    '13-2-2:6': 'both>use/preconj use>estimate/ccomp',
    '13-2-2:8': 'family>paid/nsubj tariff>finds/dobj paid>paid/ROOT',
    '13-2-2:10': 'in>offers/prep at>offers/prep',
    '13-2-2:12': 'qualification>makes/dobj attainable>makes/oprd',
    '13-2-2:16': 'while>preserve/mark keeping>preserve/csubj available>keeping/oprd preserve>help/advcl them>offer/dative',
    '13-3-1:2': 'to>drop/prep',
    '13-3-1:8': 'followed>led/advcl',
    '13-3-1:9': 'ninth>ranked/advmod for>ninth/prep yet>ninth/cc sixth>ninth/conj for#2>sixth/prep',
    '13-3-2:2': 'and>protected/cc left>protected/conj',
    '13-3-2:4': 'science>giving/dative lack>is/advcl',
    '13-3-2:6': 'Pupils>see/nsubj after>measured/prep storm>after/pobj see>see/ROOT wrong>go/acomp',
    '13-3-2:7': 'day>have/npadvmod place>decide/xcomp/VB',
    '13-3-2:8': 'History>equips/nsubj voter>equips/dobj ask>equips/xcomp',
    '13-3-2:9': 'compare>read/conj/VB then>compare/advmod and>maps/cc letters>maps/conj from>letters/prep',
    '13-4-2:2': 'produced>food/relcl and>field/cc household>field/conj',
    '13-4-2:5': 'Building>give/csubj before>Building/prep season>before/pobj give>give/ROOT',
    '13-4-2:7': 'use>unsafe/xcomp',
    '13-4-2:9': 'those>lack/nsubj lack>reaches/conj/VBP',
    '13-4-2:10': 'rise>moment/relcl that>rise/mark',
    '13-4-2:13': 'cut>push/advcl however>push/advmod giving>push/csubj money>giving/dobj push>push/ROOT',
    '13-4-2:14': 'then>takes/advmod',
    '13-4-2:15': 'farmers>helps/dobj withstand>helps/xcomp',
    '14-1-1:1': 'how>distributed/advmod intake>distributed/nsubjpass saturated>fat/amod fat>sodium/conj distributed>show/ccomp',
    '14-1-1:6': 'saturated>fat/amod fat>For/pobj dinner>make/nsubj',
    '14-1-1:8': 'much>contribute/advmod and>lunch/cc dinner>lunch/conj combined>lunch/acl',
    '14-1-2:2': 'a>family/det family>To/pobj counting>family/acl/VBG',
    '14-1-2:3': 'People>recognise/nsubj acceptance>recommend/dobj recognise>recognise/ROOT/VBP are>recognise/ccomp',
    '14-1-2:5': 'I>favour/nsubj favour>favour/ROOT action>favour/dobj provided>begins/mark begins>favour/advcl',
    '14-1-2:8': 'looks>cover/advcl after>looks/prep free>looks/advmod cover>cover/ROOT',
    '14-1-2:9': 'accepting>lets/csubj being>time/amod lets>is/conj parents>children/conj family>lets/dobj keep>lets/xcomp',
    '14-1-2:10': 'decision>letting/dobj settle>letting/xcomp',
    '14-1-2:13': 'off>days/advmod',
    '14-1-2:14': 'transfer>about/pobj',
    '14-2-1:8': 'in>stood/prep',
    '14-2-2:12': 'somewhere>leave/dobj spread>somewhere/acl',
    '14-2-2:14': 'In>peak/prep population>peak/nsubj young>feeds/dobj peak>peak/ROOT the#2>chicks/det chicks>hatch/nsubj hatch>peak/advcl/VBP leaving>peak/advcl',
    '14-2-2:17': 'faces>fund/advcl towards>directing/prep survival>make/dobj possible>make/oprd',
    '14-3-1:5': 'back>holds/prt',
    '14-3-1:6': 'water>allowing/dobj run>allowing/xcomp down>run/prep/IN pipe>down/pobj',
    '14-3-1:9': 'At>closed/prep intake>closed/nsubjpass',
    '14-3-1:11': 'The>turbines/det turbines>act/nsubj act>act/ROOT/VBP uphill>sending/advmod/RB',
    '14-3-2:2': 'before>has/mark either>has/nsubj has>gives/advcl',
    '14-3-2:6': 'played#2>ask/ccomp',
    '14-3-2:7': 'known>conversation/relcl that>known/mark',
    '14-3-2:8': 'generations>give/dative with>generations/prep tastes>with/pobj/NNS reason>give/dobj',
    '14-3-2:10': 'edit>record/conj/VB sound>edit/dobj and#2>invite/cc help>invite/conj her#2>help/dobj save>help/xcomp',
    '14-3-2:11': 'recover>memory/relcl and>brings/cc has>brings/conj',
    '14-3-2:12': 'with>filling/prep it>makes/dobj difficult>makes/oprd',
    '14-3-2:13': 'though>produce/mark listening>produce/csubj produce>give/advcl',
    '14-3-2:14': 'and>begin/cc discover>begin/conj/VB reason>discover/dobj',
    '14-4-1:6': 'rose>gardens/compound/NN',
    '14-4-1:8': 'the>side/det rose>garden/compound/NN the#2>garden/det',
    '14-4-2:1': 'connection>computer/conj',
    '14-4-2:3': 'paying>customers/amod customers>reach/dobj while>is/mark for>is/prep attraction>is/nsubj is>become/advcl being>is/attr leaves>responsibilities/relcl that>for#2/pobj',
    '14-4-2:4': 'Working>gives/csubj/VBG independently>Working/advmod say>gives/dobj/NN',
    '14-4-2:6': 'her>let/dobj keep>let/xcomp',
    '14-4-2:8': 'provide>afternoons/relcl her>allows/dobj keep>allows/xcomp cover>shifts/relcl',
    '14-4-2:12': 'tasks>enquiries/appos neither>charge/nsubj',
    '14-4-2:15': 'workers>allows/dobj reach>allows/xcomp around>arrange/prep',
    '15-1-1:1': 'in>residents/prep bought#2>bought/conj who>bought/nsubj bought>residents/relcl',
    '15-1-1:3': 'while>ranked/mark buying>ranked/csubj ranked>was/advcl/VBD',
    '15-1-1:6': 'there>were/advmod/RB close>were/acomp/JJ very>close/advmod to>close/prep %>to/pobj',
    '15-1-2:1': 'end>gives/advcl buying>gives/csubj provide>security/relcl that>provide/dobj',
    '15-1-2:2': 'say>have/dobj/NN',
    '15-1-2:5': 'pass>asset/acl',
    '15-1-2:10': 'on>deposit/prep far>house/advmod from>far/prep because>feels/mark continuing>feels/csubj feels>put/advcl',
    '15-1-2:12': 'it>make/dobj harder>make/oprd improve>make/xcomp',
    '15-2-1:5': 'year>rose/npadvmod to#2>rose/prep million#2>to#2/pobj in#2>rose/prep',
    '15-2-1:6': 'dipped>remained/conj',
    '15-2-1:8': 'group>overtaking/dobj staying>group/acl in>overtaking/prep and>overtaking/cc reaching>overtaking/conj',
    '15-2-2:1': 'websites>expect/dobj displace>expect/xcomp',
    '15-2-2:3': 'that#2>is/mark/IN',
    '15-2-2:11': 'a>final/det championship>final/compound final>follow/dobj/NN online>follow/advmod/RB then>buy/advmod buy>follow/conj',
    '15-2-2:12': 'souvenir>result/conj',
    '15-2-2:15': 'wherever>carries/mark speed>carries/nsubj carries>win/advcl',
    '15-3-1:5': 'form>added/advcl',
    '15-3-1:7': 'these>travel/nsubj travel>cut/advcl/VBP',
    '15-3-1:9': 'dried>cooked/conj',
    '15-3-2:3': 'people>makes/dobj selective>makes/oprd but>makes/cc be>makes/conj',
    '15-3-2:6': 'teach>teach/ROOT reader>teach/dative register>teach/conj so>teach/cc dismiss>click/advcl',
    '15-3-2:11': 'choice>seem/attr',
    '15-3-2:13': 'Someone>stop/nsubj about>Someone/acl stop>stop/ROOT read>stop/advcl',
    '15-3-2:14': 'place>needed/xcomp',
    '15-4-1:1': 'what>did/dobj anthropology>graduates/compound graduates>did/nsubj/NNS',
    '15-4-1:3': 'After>earned/prep fifths>earned/nsubj earned>earned/ROOT/VBD compared>earned/advcl',
    '15-4-1:5': '%#2>combined/nsubj combined>worked/conj/VBD employment>combined/dobj with>combined/prep',
    '15-4-1:6': 'graduates>students/conj/NNS each>accounted/advmod',
    '15-4-1:8': 'earned>earned/ROOT/VBD compared>earned/advcl',
    '15-4-1:9': '%>earned/nsubj earned>earned/ROOT/VBD',
    '15-4-1:11': 'and>earned/cc %#2>earned#2/nsubj',
    '15-4-2:3': 'inspire>willingness/relcl that>inspire/dobj',
    '15-4-2:6': 'that>lacks/mark lacks>decides/ccomp away>put/prt',
    '15-4-2:13': 'child>take/nsubj taught>child/acl/VBN that>guarantees/mark effort>guarantees/nsubj guarantees>taught/ccomp/VBZ success>guarantees/dobj take>take/ROOT',
    '15-4-2:18': 'and>take/cc decide>take/conj deserves>decide/ccomp',
    '16-1-1:1': 'with>compare/prep in>compare/prep between>compare/prep',
    '16-1-1:2': '2000>by/pobj',
    '16-1-1:4': '1920>In/pobj machines>were/nsubj',
    '16-1-1:7': 'for#2>that/prep',
    '16-1-1:10': 'washing>spent/xcomp/VBG clothes>washing/dobj preparing>washing/conj and>preparing/cc cleaning>preparing/conj/VBG',
    '16-1-2:1': 'since>bricked/advmod',
    '16-1-2:5': 'what>changed/dobj later>occupants/amod',
    '16-1-2:11': 'appeared>narrow/ccomp',
    '16-1-2:14': 'changed>help/advcl matching>help/csubj can>help/aux help>help/ROOT identify>help/xcomp',
    '16-2-1:3': 'purified>extracted/conj/VBN',
    '16-2-1:11': 'cooled>dried/conj/VBN produce>cooled/advcl',
    '16-2-2:1': 'one>make/dobj seem>make/xcomp/VB inadequate>seem/acomp',
    '16-2-2:4': 'explain>difficult/xcomp',
    '16-2-2:5': '’>word/punct',
    '16-2-2:6': 'product>helps/dobj stand>helps/xcomp look>stand/advcl/VBP',
    '16-2-2:8': 'winning>means/csubj',
    '16-2-2:16': 'explains>names/conj and>explains/cc allows>explains/conj',
    '16-2-2:19': 'see>is/ccomp as>see/prep',
    '16-3-1:2': 'double>double/ROOT/VB number>double/dobj replace>double/conj with>replace/prep',
    '16-3-2:1': 'sugar>contains/dobj either>contains/nsubj',
    '16-3-2:3': 'provided>are/mark/IN alternatives>are/nsubj are>agree/advcl',
    '16-3-2:4': 'matters>matters/ROOT/VBZ',
    '16-3-2:5': 'to>way/prep/IN work>to/pobj/NN morning>buys/npadvmod',
    '16-3-2:11': 'criticism>has/nsubj has>has/ROOT force>has/dobj sweetened>has/advcl',
    '16-3-2:17': 'and>give/cc producers>give/dative reason#2>give/dobj',
    '16-4-1:1': 'how>pass/advmod',
    '16-4-1:2': 'turn>operations/relcl',
    '16-4-1:5': 'A>lorry/det lorry>empties/nsubj empties>empties/ROOT/VBZ from>separates/prep',
    '16-4-1:6': 'passed>pressed/conj/VBN',
    '16-4-1:7': 'pieces>drop/nsubj plastic>of/pobj/NN drop>drop/ROOT/VBP into>drop/prep',
    '16-4-1:9': 'form>heated/advcl shown>material/acl',
    '16-4-1:10': 'used>made/conj/VBN',
    '16-4-2:2': 'stranded>leave/oprd or>leave/cc put>leave/conj/VB',
    '16-4-2:3': 'provided>remained/mark/IN remained>outweigh/advcl',
    '16-4-2:9': 'help>interpret/conj in>passenger/prep',
    '16-4-2:10': 'shared>fault/acl/VBN',
    '16-4-2:11': 'spent>years/acl/VBN',
    '16-4-2:13': 'put>stay/acomp/JJ',
    '17-1-1:5': 'A>road/det road>links/nsubj links>links/ROOT/VBZ',
    '17-1-2:6': 'settling>chairing/conj disagreements>settling/dobj her>help/dobj decide>help/xcomp',
    '17-1-2:7': 'Outside>go/prep/IN work>Outside/pobj',
    '17-1-2:12': 'over>sell/prep',
    '17-1-2:13': 'much>work/amod work>involved/dobj/NN sale>involved/nsubj involved>came/conj/VBD keeping>find/advcl',
    '17-2-2:1': 'about>ask/prep herself>find/dobj watching>find/oprd',
    '17-2-2:8': 'have>be/conj/VB somewhere>have/dobj safe>somewhere/amod play>somewhere/acl',
    '17-2-2:9': 'met>afternoon/relcl',
    '17-2-2:12': 'what>displaces/dobj prolonged>use/amod/VBN undirected>use/amod use>displaces/nsubj displaces>is/ccomp/VBZ',
    '17-2-2:14': 'it>make/dobj harder>make/oprd',
    '17-2-2:16': 'hour>replace/nsubj spent>hour/acl',
    '17-2-2:17': 'hour>cost/nsubj swallowed>hour/acl cost>cost/ROOT the>child/det same>child/amod child>cost/dative',
    '17-2-2:18': 'value>need/conj/VBP that>makes/nsubj makes>is/ccomp pattern>makes/dobj worrying>makes/oprd/JJ',
    '17-3-1:4': '1968>In/pobj on>spent/prep',
    '17-3-1:6': 'halved>halved/ROOT/VBD',
    '17-3-1:9': 'Spending>represented/nsubj/NN represented>represented/ROOT/VBD',
    '17-3-1:10': 'in>recorded/prep to>recorded/prep in#2>recorded/prep',
    '17-3-2:1': 'losing>mean/csubj longer>waits/amod waits>mean/dobj/NNS',
    '17-3-2:2': 'doctors>want/dobj practise>want/xcomp trained>practise/advcl',
    '17-3-2:3': 'agreed>period/acl/VBN',
    '17-3-2:7': 'them>expect/dobj honour>expect/xcomp',
    '17-3-2:8': 'exists>is/advcl',
    '17-3-2:13': 'work>have#2/conj/VBP',
    '17-3-2:14': 'Compelling>do/csubj stay>Compelling/xcomp where>exists/mark no>laboratory/det suitable>laboratory/amod laboratory>exists/nsubj exists>stay/advcl/VBZ do>do/ROOT',
    '17-3-2:15': 'that>engineer/det/DT engineer>allow/dobj develop>allow/xcomp',
    '17-3-2:16': 'a>rule/det rule>guarantee/nsubj guarantee>guarantee/ROOT/VB worked>guarantee/ccomp with>districts/prep',
    '17-3-2:17': 'there>hospital/advmod/RB',
    '17-3-2:19': 'applicants>communities/conj/NNS choice>route/conj before>begins/mark begins>make/advcl',
    '17-3-2:20': 'fact>is/nsubj that>trained/mark someone>trained/nsubj trained>fact/acl/VBD is>is/ROOT own>on/pobj reason>is/attr',
    '17-4-1:1': 'The>graph/det graph>records/nsubj openings>records/dobj',
    '17-4-1:3': 'one>2015/appos along>one/prep opened>years/relcl/VBD closed>opened/advcl/VBD',
    '17-4-1:4': 'opened>opened/ROOT/VBD compared>opened/advcl',
    '17-4-1:8': '2015>In/pobj',
    '17-4-1:10': 'edged>stayed/conj',
    '17-4-2:1': 'person>have/nsubj whose>back/poss back>hurts/nsubj hurts>person/relcl/VBZ have>have/ROOT',
    '17-4-2:3': 'this>consider/dobj development>consider/oprd it>make/dobj easier>make/oprd',
    '17-4-2:6': 'stress>sleep/conj the>patient/det patient>leave/dobj/NN feeling>leave/xcomp/VBG heard>feeling/acomp/JJ asking>spends/xcomp',
    '18-1-1:8': 'in>rose/prep and#2>%/cc %#2>%/conj in#2>%/prep',
    '18-1-1:10': 'diverged>2000/relcl',
    '18-1-1:13': '%#2>%/conj',
    '18-1-2:5': 'becomes>city/relcl contaminated>becomes/acomp/JJ after>becomes/prep',
    '18-1-2:7': 'pipe>of/pobj or>isolate/cc alert>isolate/conj/VB residents>alert/dobj drink>alert/advcl',
    '18-1-2:11': 'how>repairs/advmod a>cell/det cell>repairs/nsubj repairs>studying/ccomp/VBZ damaged>material/amod material>repairs/dobj',
    '18-1-2:13': 'needed>knowledge/acl/VBN',
    '18-1-2:18': 'whose>uses/poss uses>foresee/dobj/NNS one>foresee/nsubj foresee>things/relcl scientists>allowing/dobj uncover>allowing/xcomp',
    '18-2-1:2': '2015>By/pobj',
    '18-2-1:3': 'changed>recorded/advcl/VBD',
    '18-2-1:4': 'In>earned/prep households>earned/nsubj earned>earned/ROOT/VBD',
    '18-2-1:10': 'At>earned/prep households>earned/nsubj earned>earned/ROOT/VBD',
    '18-2-2:4': 'rests>is/advcl',
    '18-2-2:11': 'which>residents/det out>left/prt of>left/prep',
    '18-2-2:15': 'the>survey/det survey>give/dative an>elective/det elective>clashes/nsubj/NN clashes>give/advcl/VBZ',
    '18-2-2:16': 'is>be/advcl afternoon>be/nsubj spent>afternoon/acl/VBN than>more/prep rehearsing>afternoon#2/acl carries>be/advcl',
    '18-3-1:5': 'used>space/acl/VBN',
    '18-3-1:11': 'where>used/advmod',
    '18-3-2:6': 'The>money/det money>pay/nsubj migrants>send/nsubj send>money/relcl home>send/advmod pay>pay/ROOT',
    '18-3-2:7': 'on>depend/prep where>afford/advmod',
    '18-3-2:8': 'rent>absorb/nsubj',
    '18-3-2:9': 'the>places/det places>in/pobj migrants>leave/nsubj leave>places/relcl',
    '18-3-2:10': 'cover>little/xcomp and>collect/cc withdraw>collect/conj',
    '18-3-2:13': 'closure>making/dobj likely>making/oprd',
    '18-3-2:17': 'spread>spread/ROOT/VBP services>makes/dobj unviable>makes/oprd',
    '18-3-2:18': 'regard>is/ccomp negative>as/pobj',
    '18-4-1:4': 'January>In/pobj compared>rose/advcl',
    '18-4-1:9': 'and>fell/cc zinc>fell/dep by#2>zinc/prep',
    '18-4-1:10': 'declines>deepened/nsubj deepened>deepened/ROOT/VBD %#2>%/conj rose>deepened/advcl',
    '18-4-2:2': 'help>meet/advcl',
    '18-4-2:9': 'rises>fall/advcl/VBZ',
    '18-4-2:12': 'Grandparents>make/nsubj after>collect/prep school>after/pobj make>make/ROOT it>make/dobj possible>make/oprd keep>make/xcomp',
    '18-4-2:14': 'wishes>health/conj and>wishes/cc whether>exist/mark exist>on/pcomp',
    '19-1-1:7': 'it>overtaken/nsubj',
    '19-1-1:8': 'declined>rose/conj',
    '19-1-2:9': 'The>incentive/det incentive>changes/nsubj changes>changes/ROOT/VBZ withholding>by/pcomp/VBG help>withholding/dobj',
    '19-1-2:10': 'Imagine>Imagine/ROOT/VB staff>Imagine/dobj competing>Imagine/xcomp',
    '19-1-2:13': 'Pupils>face/nsubj ranked>Pupils/acl/VBN face>face/ROOT',
    '19-1-2:14': 'pupils>help/dobj understand>help/xcomp/VB',
    '19-1-2:15': 'people>helps/dobj test>helps/xcomp does>helps/advcl in>does/prep',
    '19-2-1:2': 'parks>road/conj',
    '19-2-1:9': 'cafés>appeared/nsubj immediately>west/advmod',
    '19-2-2:1': 'day>mean/nsubj away>day/advmod or>sees/cc nurse>returns/nsubj returns>sees/conj rested>returns/acomp/JJ',
    '19-2-2:2': 'and>week/cc break>week/conj provided>fall/mark/IN that>fall/mark fall>support/advcl remain>fall/conj running>keep/oprd',
    '19-2-2:10': 'carry>carry/ROOT works>carry/advcl',
    '19-2-2:11': 'Closing>leave/csubj early>Closing/advmod leave>leave/ROOT while>leave#2/mark squeezing>leave#2/csubj leave#2>leave/advcl',
    '19-2-2:12': 'days>give/dobj off>days/advmod',
    '19-3-1:8': 'In>releases/prep burning>releases/csubj the>fuel/det fuel>burning/dobj releases>releases/ROOT/VBZ dioxide>releases/dobj into>releases/prep',
    '19-3-2:2': 'to>getting/prep/IN work>to/pobj/NN and>cover/cc prevent>cover/conj repair>making/dobj harder>making/oprd/JJR',
    '19-3-2:3': 'that>matters/mark saving>matters/csubj the>future/det future>for/pobj/NN matters>agree/ccomp/VBZ depends>agree/advcl what>cost/dobj them>cost/dative aside>set/prt',
    '19-3-2:7': 'practice>gives/dobj/NN',
    '19-3-2:8': 'whether>is/mark buying>is/csubj now>buying/advmod is>decide/ccomp',
    '19-3-2:15': 'their>income/poss income>permits/nsubj permits>build/advcl/VBZ',
    '19-3-2:16': 'exactly>were/advmod what>for/pobj',
    '19-4-1:3': 'under>students/prep to>eleven-/prep',
    '19-4-1:4': '%#2>share/appos',
    '19-4-2:1': 'neighbourhood>make/dobj feel>make/xcomp/VB',
    '19-4-2:2': 'grown>winter/relcl',
    '19-4-2:3': 'as>regard/prep although>affects/mark way>affects/nsubj transport>source/conj/VBP it>transport/dobj affects>regard/advcl does>affects/ccomp',
    '19-4-2:5': 'crop>destroys/dobj supermarkets>limit/nsubj',
    '19-4-2:12': 'arrives>moment/relcl/VBZ',
    '19-4-2:14': 'sea>by/pobj by>carried/prep',
    '19-4-2:17': 'agree>import/conj/VB',
    '20-1-1:1': 'The>tables/det tables>trace/nsubj trace>trace/ROOT change>trace/dobj showing>trace/advcl Bronx>Brooklyn/conj',
    '20-1-1:7': 'to#2>districts/prep together>districts/advmod',
    '20-1-1:8': 'rest>Manhattan/conj',
    '20-2-1:5': 'followed>remains/advcl and>plot/cc land>plot/conj used>land/acl/VBN',
    '20-2-2:1': 'months>give/nsubj away>months/advmod a>child/det child>give/dative do>time/acl would>started/aux',
    '20-2-2:3': 'in>turn/prep/IN',
    '20-2-2:5': 'a>relative/det relative>helping/dobj/NN repair>helping/xcomp/VB bicycles>repair/dobj someone>watching/dobj take>watching/xcomp apart>take/prt',
    '20-2-2:8': 'independently>try/advmod give>give/ROOT/VBP that>match/dobj day>is/nsubj away>day/advmod',
    '20-2-2:11': 'sooner>Returning/advmod teacher>lets/dobj catch>lets/xcomp',
    '20-2-2:12': 'Family>finances/compound finances>matter/nsubj/NNS matter>matter/ROOT/VBP too>matter/advmod',
    '20-2-2:13': 'need>cover/conj/VB',
    '20-2-2:17': 'learning>of#2/pobj/NN timetable>accommodates/nsubj accommodates>learning/relcl',
    '20-3-1:2': 'made>made/ROOT/VBD aged>Adults/acl fiction>accounted/nsubj and>made/cc',
    '20-3-1:5': 'members>were/nsubj were>were/ROOT aged>were/acomp/JJ',
    '20-3-1:6': 'borrowed>items/acl fiction>were/nsubj',
    '20-3-1:8': 'and>items/cc audiobooks>items/conj',
    '20-3-2:3': 'benefits>outweigh/nsubj people>flying/nsubj flying>of/pcomp outweigh>think/ccomp/VBP to>costs/prep',
    '20-3-2:5': 'Holding>remove/csubj and>Holding/cc reserving>Holding/conj travel>reserving/dobj for>reserving/prep the#2>firm/det firm>values/nsubj/NN values>contact/relcl/VBZ most#2>values/advmod',
    '20-3-2:6': 'serves>switch/advcl switch>switch/ROOT',
    '20-3-2:8': 'reduction>recurs/nsubj emissions>in/pobj recurs>saved/conj/VBZ time>recurs/npadvmod',
    '20-3-2:13': 'or>firm/cc passenger>firm/conj make>passenger/relcl by>make/prep',
    '20-4-1:1': 'through>to/advmod',
    '20-4-1:3': 'from>extraction/prep softened>extraction/relcl spun>softened/conj woven>softened/conj',
    '20-4-1:5': 'cut>harvested/conj/VBN',
    '20-4-1:7': 'water>added/nsubjpass',
    '20-4-1:10': 'made>garments/relcl',
    '20-4-2:3': 'distance>helps/nsubj buying>seeing/conj/VBG it>buying/dobj helps>helps/ROOT',
    '20-4-2:5': 'today>reaches/npadvmod',
    '20-4-2:6': 'commission>see/conj/VB run>commission/dobj',
    '20-4-2:10': 'suit>clothes/relcl/VBP',
    '20-4-2:14': 'and>pay/cc sustain>pay/conj/VBP demand>sustain/dobj for#2>demand/prep',
    '21-1-1:3': '2020>By/pobj while>fallen/mark agriculture>fallen/nsubj level>agriculture/acl/JJ fallen>shared/advcl',
    '21-1-1:6': 'and>million/cc million#2>million/conj in>million/prep in#2>million#2/prep',
    '21-1-1:8': 'and>million#2/cc million#3>million#2/conj in#2>million#2/prep in#3>million#3/prep',
    '21-1-2:8': 'Reserving>allow/csubj some>Reserving/dobj at>Reserving/prep workers>allow/dobj priced>workers/acl share>allow/xcomp',
    '21-2-1:4': 'the>left/det top>left/amod left>At/pobj kitchen>is/nsubj',
    '21-2-1:7': 'The>one/det one>is/nsubj nearer>one/acl/JJR kitchen>nearer/pobj the>kitchen/det the#2>other/det other>houses/nsubj houses>is/advcl/VBZ',
    '21-2-1:10': 'open>open/ROOT/VBP',
    '21-2-2:2': 'theatres>makes/dobj seem>makes/xcomp/VB dispensable>seem/acomp',
    '21-2-2:4': 'has>drama/relcl',
    '21-2-2:6': 'doing>saves/csubj',
    '21-2-2:18': 'Those>serve/nsubj and>bring/cc allow>bring/conj/VBP it>presenting/dobj serve>serve/ROOT artists>allow/dobj earn>allow/xcomp presenting>earn/advcl',
    '21-3-1:5': 'clouds>form/nsubj form>cools/conj/VBP',
    '21-3-1:9': 'thousands>from/npadvmod',
    '21-3-2:2': 'favour>favour/ROOT provided>has/mark/IN has>favour/advcl',
    '21-3-2:4': 'charity>helping/dobj conduct>helping/xcomp/VB survey>conduct/dobj posting>excludes/csubj forms>posting/dobj without>clients/prep',
    '21-3-2:6': 'student>make/dobj explain>make/xcomp',
    '21-3-2:12': 'term>spends/dobj filing>spends/xcomp/VBG invoices>filing/dobj that>displaces/dobj the#2>placement/det placement>displaces/nsubj displaces>work/relcl/VBZ',
    '21-3-2:14': 'with>agree/prep each>host/det host>with/pobj and>agree/cc award>agree/conj credit>award/dobj for>award/prep',
    '21-4-1:10': 'strength>differed/nsubj approval>of/pobj/NN differed>differed/ROOT/VBD however>differed/advmod with>differed/prep compared>differed/advcl',
    '21-4-1:11': '%>satisfied#2/nsubj %#2>leaving/dobj dissatisfied>leaving/oprd',
    '21-4-2:1': 'hesitate>complete/conj/VB asked>hesitate/advcl',
    '21-4-2:6': 'listen>demonstrate/conj and>listen/cc correct>listen/conj',
    '21-4-2:7': 'Short>lessons/amod focused>lessons/amod/VBN read>equip/xcomp',
    '21-4-2:9': 'tips>tips/ROOT/VBZ when>becomes/mark becomes>tips/advcl',
    '21-4-2:10': 'read>know/advcl/VBP',
    '21-4-2:11': 'due>change/acl/JJ to#2>due/prep',
    '21-4-2:12': 'add>recognises/xcomp',
    '21-4-2:16': 'and>point/cc suggest>point/conj/VB',
    '21-4-2:20': 'play>give/dative/NN standing>give/dobj that>reveal/dobj reveal>what/relcl',
}

OVERRIDES = {
    '10-1-2:16': {'teach': {'role': '原因状语从句'}},
    '10-3-1:3': {'was': {'subject': 'it（强调句形式主语）'}, 'were#2': {'role': '强调结构的 that 从句'}},
    '10-3-1:6': {'went': {'subject': '比较中省略（相当于 the graduates who）', 'role': 'as … as 比较从句'}},
    '10-3-2:8': {'are': {'role': 'whether … or … 让步状语从句'}},
    '10-3-2:14': {'become': {'role': 'as soon as 引导的时间状语从句'}},
    '10-4-1:7': {'leave': {'role': 'by the time 引导的时间从句'}},
    '10-4-2:2': {'wants': {'role': 'every time 引出反复发生的时间情形'}},
    '10-4-2:3': {'receive': {'role': 'where 引导的状语从句（表示适用情形）'}},
    '10-4-2:4': {'is': {'role': 'where 引导的状语从句（表示适用情形）'}},
    '11-1-2:2': {'kept': {'role': 'provided that 引导的条件状语从句'}},
    '11-1-2:11': {'do': {'subject': 'repairing it'}},
    '11-2-2:14': {'have': {'role': 'where 引导的状语从句（表示适用情形）'}, 'know': {'role': '同一 where 从句内的并列谓语'}},
    '11-3-2:12': {'makes': {'subject': "Learning the grandparents' language"}},
    '11-3-2:14': {'conveys#2': {'role': 'where 引导的对照从句'}},
    '11-4-1:5': {'accounted': {'role': 'so 引出的结果分句'}},
    '11-4-2:6': {'is': {'subject': 'A government that can afford to train midwives, maintain rural roads and stock clinics '
                       'with medicines'}},
    '12-5-2:5': {'document': {'role': '定语从句（说明跨馆藏的 exchanges）'}},
    '12-5-2:17': {'leaves': {'role': 'since 引导的原因状语从句'}},
    '12-6-2:3': {'have': {'role': 'where 引导的条件状语从句'}},
    '12-6-2:14': {'retire': {'role': 'since 引导的原因状语从句'}},
    '12-6-2:17': {'loses': {'role': '原因状语从句'}},
    '12-7-1:2': {'was': {'subject': 'Once a week'}},
    '13-1-2:7': {'is': {'role': 'when 引导的对照从句（实际情况）'}},
    '13-1-2:8': {'comes': {'role': 'by the time 引导的时间状语从句'}},
    '13-2-2:13': {'impose': {'role': '主句（Nor 前置，部分倒装）'},
     'published': {'role': 'as soon as 引导的时间状语从句'},
     'ruled': {'role': '原因状语从句'}},
    '13-4-2:1': {'afford': {'predicate': 'afford（与 reach 共用 cannot）'}},
    '14-1-2:5': {'begins': {'role': 'provided 引导的条件状语从句'}},
    '14-1-2:9': {'depend': {'subject': 'the children as well as their parents'}},
    '14-2-2:9': {'is': {'role': '非限制性定语从句（which 指代前面整件事）'}},
    '14-4-2:3': {'become': {'subject': 'it（形式主语）'}},
    '14-4-2:13': {'have': {'predicate': 'have to be met', 'tense': '一般现在时，have to 表示必要，后接被动式 be met'}},
    '15-1-2:3': {'obtain': {'role': 'as soon as 引导的时间状语从句'}},
    '15-2-2:10': {'were': {'tense': '假设条件中的 were，表示设想内容免费'}},
    '15-4-1:9': {'did': {'role': 'as 引导的比较从句（倒装）', 'tense': '一般过去时，did 代替前文的 earned 及其补足成分'}},
    '15-4-2:17': {'improve': {'role': '非限制性定语从句（回指前面列举的三种做法）'}},
    '16-3-1:2': {'double': {'predicate': 'would more than double'}},
    '16-3-2:3': {'are': {'role': 'provided 引导的条件状语从句'}},
    '16-4-2:3': {'arose': {'tense': '过去式，置于假设情境中的时间从句'},
     'remained': {'role': 'provided 引导的条件状语从句', 'tense': '过去式，与 would 搭配表示假设条件'}},
    '16-4-2:18': {'failed': {'tense': '过去式，置于假设情境中的时间从句'}},
    '17-1-2:8': {'is#2': {'role': '并列主句（so 引起倒装）'}},
    '17-1-2:9': {'find': {'role': '主句（Only by 前置，部分倒装）'}},
    '17-2-2:18': {'is': {'subject': 'It（强调句形式主语）'}, 'makes': {'role': '强调结构的 that 从句'}},
    '17-3-2:2': {'is': {'subject': 'It（形式主语）'}},
    '17-3-2:16': {'guarantee': {'role': '主句（Nor 前置，部分倒装）'}},
    '17-3-2:17': {'need': {'role': '定语从句（修饰 equipment and supervision）'}},
    '17-4-1:3': {'closed': {'role': 'than 引导的比较从句', 'subject': '省略的比较项（指关门的 shops）', 'tense': '一般过去时，比较项的主语在 than 后省略'}},
    '17-4-2:6': {'does': {'tense': '一般现在时，does not 代替前文的动作并表示否定'}},
    '18-1-1:10': {'diverged': {'role': '非限制性定语从句（after which 回指 2000 年的时点）'}},
    '18-3-1:11': {'used': {'predicate': 'used to obtain … and return', 'tense': 'used to + 动词原形，表示过去的习惯'}},
    '18-4-2:2': {'help': {'role': 'even where 引导的情形状语从句'}},
    '18-4-2:9': {'rises': {'role': 'just as 引导的时间状语从句'}},
    '19-1-2:15': {'does': {'role': 'as 引导的比较从句', 'tense': '一般现在时，does 代替 helps people test and improve their work'}},
    '19-2-2:2': {'fall': {'role': 'provided that 引导的条件状语从句'}, 'remain': {'role': '并列的条件状语从句'}},
    '19-2-2:10': {'works': {'role': 'however 引导的让步状语从句'}},
    '19-4-2:8': {'reaches': {'role': 'so that 引导的结果状语从句'}},
    '19-4-2:12': {'arrives': {'role': 'the moment 引导的时间状语从句'}},
    '20-2-2:17': {'accommodates': {'role': '定语从句（修饰 kinds of learning）'}},
    '20-3-2:8': {'run': {'role': 'each time 引出反复发生的时间情形'}},
    '20-4-1:3': {'softened': {'role': '非限制性定语从句（after which 回指前述提取过程）'}},
    '20-4-2:5': {'reaches#2': {'role': 'as … as 比较状语从句'}},
    '21-1-2:10': {'add': {'role': '非限制性定语从句（回指前面列举的三项设施要求）'}},
    '21-2-1:4': {'is': {'role': '主句（地点状语前置，完全倒装）'}},
    '21-3-2:2': {'has': {'role': 'provided 引导的条件状语从句'}},
    '21-4-2:20': {'reveal': {'role': '定语从句（限定 what 所指的具体表现）'}},
}

EXTRA = {
    '10-1-1:1': [('并列宾语',
      'the share each contributes to the resulting greenhouse gas emissions',
      'show 有两个并列的宾语，一个由 how 引出，另一个以 the share 为中心。each contributes … 是限定 share 的关系从句。')],
    '10-1-2:2': [('宾语与宾补', 'them see why the second act is wrong', 'help 后接宾语 them，再接省略 to 的不定式 see … 充当宾语补足语。')],
    '10-1-2:5': [('谓语搭配', 'takes place', 'take place 整体表示“发生”，此处用一般现在时。')],
    '10-1-2:13': [('动名词的逻辑主语', 'this happening', 'this 是 happening 的逻辑主语，二者共同说明要制止的事。')],
    '10-1-2:17': [('for + 逻辑主语 + 不定式',
      'for children to recognise harm and learn to make amends',
      '整个不定式结构说明 The aim 的内容，children 同时是 recognise 和 learn 的执行者。')],
    '10-2-1:12': [('并列的名次', 'from second place in 1999 to last in 2004', 'from 和 to 分别引出起初与后来的名次，last 后可补出 place。')],
    '10-3-1:3': [('强调焦点', 'among postgraduates', 'it was … that 把比较范围置于强调位置。')],
    '10-3-1:4': [('差额比较',
      'almost 12,000 more than the 17,735 who found part-time work',
      '12,000 给出两组人数的差额，than 引出作为参照的人数。')],
    '10-3-2:2': [('形式宾语', 'it easier to travel', 'it 占据 make 的宾语位置，easier 是宾补。to travel 给出变得更容易的事情。')],
    '10-3-2:8': [('并列与省略', 'or travelling', '另一种情况是 they are travelling。与前项共用主语，在 or 后省去 they are。'),
     ('词组与关系代词', 'that people can count on', 'that 指代 service，是 count on 中介词 on 的宾语。'),
     ('并列与省略',
      'whether they are at home or travelling',
      'or 连接两种情况，后半可理解为 whether they are travelling，they are 沿用前项。')],
    '10-3-2:12': [('形式宾语与并列不定式',
      'it harder for those weavers to earn a living and take on apprentices',
      'it 是形式宾语，harder 是宾补。后面指出变难的两件事。earn 和 take on 共用 to，执行者都是 those weavers。')],
    '10-3-2:14': [('被动的动名词结构',
      'local goods being pushed out',
      'on 后接带逻辑主语的 -ing 结构。local goods 是被排挤的一方，being pushed out 表示被动。')],
    '11-1-2:2': [('被动句中描述主语的补足语', 'in good repair', '描述道路的状态。主动结构是 keep the roads in good repair，转换成被动后 the roads 成为从句主语。')],
    '11-1-2:10': [('there be 的非谓语形式',
      'there being a usable road all the way',
      'depends on 后面的内容用 there being 表示“一路都有可用的公路”。being 是非谓语形式。')],
    '11-3-2:11': [('with 复合结构', 'With a parent interpreting', 'a parent 是 interpreting 的逻辑主语，整个结构交代有人帮助翻译的情形。')],
    '11-3-2:12': [('形式宾语与宾补', 'it possible', 'it 先占宾语位置，possible 是宾补。后置的不定式列出 ask、hear、have 三个并列动作。'),
     ('形式宾语与并列不定式',
      'to ask what happened next, hear the joke in the answer and eventually have such conversations in '
      'private',
      'it 为形式宾语，possible 是宾补，后置的不定式列出三种可能做到的事。ask、hear 和 have 共用 to。')],
    '11-4-1:6': [('倍数比较', 'twice as common as ‘very satisfied’', 'twice as + 形容词 + as 表示前者是后者的两倍。')],
    '11-4-2:6': [('形容词短语作表语',
      'better placed to reduce infant mortality',
      'be better placed to do 表示“更有条件做某事”，这里说明政府所处的有利状态。')],
    '11-4-2:14': [('被动句中描述主语的补足语', 'safe for drinking', '描述河水在维护之后的状态。主动结构是 keep the river safe for drinking。')],
    '12-5-1:7': [('最高级及其后置修饰',
      'the highest recorded for either sex',
      'the highest 指最高数值，过去分词短语 recorded for either sex 在后面限定它。'),
     ('表语', '53.3 per cent', '系动词 was 后的数值说明该年龄组女性的运动参与率。')],
    '12-5-2:5': [('关系代词作宾语',
      'that no one archive could document alone',
      'that 是 document 的宾语，no one archive 是主语。根据上下文，重点是跨馆藏的通信往来难以由单家档案馆独立记录。')],
    '12-6-2:13': [('并列与省略',
      'young people income and the country tax revenue',
      'cost 后的两组宾语分别是 young people / income 和 the country / tax revenue，第二组承接 costs。')],
    '12-7-1:5': [('并列省略', 'the monthly group for 25 per cent', '并列部分省去重复的 accounted，保留另一组的名称和占比。')],
    '12-8-2:13': [('疑问词加不定式', 'which coat to wear on a cool afternoon', '整个疑问不定式作 Choosing 的宾语，which coat 同时是 wear 的宾语。')],
    '13-1-2:8': [('复合时间连词', 'By the time', '与后面的完整分句一起表示“等到……时”，为主句确定时间界限。')],
    '13-2-2:5': [('并列分句的谓语省略',
      'the other a longer introductory discount',
      'the other 指另一个方案，是后一分句的主语。它和宾语 a longer introductory discount 之间省去了前文已有的 offers。')],
    '13-2-2:10': [('并列状语',
      'in evening classes, at weekends and online with no fixed class time',
      '三个部分列举开课安排，at weekends 表时间，online 表上课方式。')],
    '13-2-2:13': [('否定倒装', 'Nor does it impose', 'Nor 置于句首，否定另一种可能，助动词 does 放到主语 it 前面。')],
    '13-3-1:8': [('过去分词补充名次', 'followed by France and Brazil', 'followed 补充说明排在加拿大之后的两个国家。')],
    '13-3-1:9': [('并列的名次', 'ninth for production yet sixth for consumption', '同一个 ranked 统领两组排名。for 引出排名依据，yet 对照生产和消费。')],
    '13-4-1:6': [('分词补足语', 'by outdoor courts', '说明占用这两处场地的是室外球场。')],
    '14-1-1:4': [('补充后一名次', 'followed by lunch at 29%', '过去分词补充说明排在晚餐之后的是午餐，午餐占 29%。')],
    '14-1-1:8': [('同级比较',
      'exactly as much as lunch (19%) and dinner (23%) combined',
      'as much as 引出对照，combined 表示午餐和晚餐的占比合在一起。')],
    '14-1-2:2': [('判断的立场',
      "To a family counting on that wage for next month's rent",
      'To 引出作出判断的人，counting on … 修饰 family。')],
    '14-1-2:8': [('动词搭配', 'looks after the children', 'look after 表示“照看”，the children 是被照看的人。')],
    '14-1-2:14': [('不定式补足语', 'to do', 'need 后接 to do。宾语 what 移到整个宾语从句前面。')],
    '14-2-1:8': [('数值补语', 'at just over $30 billion', 'stood at 后接金额，说明农产品出口额处于什么水平。'),
     ('with 复合结构',
      'with the table showing an increase of only 0.81%',
      'table 是 showing 的逻辑主语。with 短语用表格中的百分比补充条形图的信息。')],
    '14-2-2:9': [('关系代词作主语', 'which', 'which 概括前面所说的“后果并非总能预见”这一点，因此从句的系动词用单数 is。')],
    '14-3-1:12': [('时间状语的省略', 'Once back in storage', 'Once 后省去和主句一致的主语及系动词，相当于 once the water is back in storage。')],
    '14-3-2:7': [('省略的条件从句', 'if necessary', '相当于 if it is necessary，补充邻居在什么条件下提供帮助。')],
    '14-3-2:12': [('形式宾语与宾补', 'it difficult to talk', 'it 是 makes 的形式宾语，difficult 作宾补。to talk 给出实际内容。')],
    '14-4-1:7': [('被动结构中的替代者', 'by a larger amphitheatre for concerts', 'replace 的被动式中，by 后列出取代旧舞台的新设施。')],
    '14-4-1:9': [('被动结构中的替代者', "by a children's play area", '由 by 引出新设施，说明儿童游乐区取代了旧水池。')],
    '14-4-2:3': [('后置的实际主语', 'to reach paying customers', '不定式指明“变得容易”的具体事情，前面的 it 占主语位置。'),
     ('动名词短语作表语',
      'being able to fit work around responsibilities that a conventional job leaves little room for',
      'being able to … 说明 the attraction 的具体内容。is 是系动词。')],
    '15-1-1:5': [('并列分句的谓语省略', 'Brisbane at about 55%', '第二个城市名后省略了前面的 followed，保留自己的百分比。')],
    '15-1-2:12': [('形式宾语与宾补',
      'it harder to improve their position',
      'it 占据 make 的宾语位置，harder 作宾补，to improve their position 说明变得更困难的具体事情。')],
    '15-2-1:2': [('倍数与终点',
      'to three and a half times their starting level',
      'rose to 给出增长后的水平，three and a half times 表示原来的 3.5 倍。')],
    '15-2-1:10': [('时间状语', 'A year later', '表示距前述年份一年之后，修饰 reached。')],
    '15-3-2:7': [('关系代词作主语', 'that', 'that 指代 an advertisement，在定语从句中充当 is seen 的主语。')],
    '15-3-2:13': [('后置修饰语', 'about to take a walking holiday', 'about to do 表示“即将做……”，整个短语修饰 Someone。')],
    '15-4-1:5': [('方式状语', 'part time', '无连字符的 part time 位于 worked 后，说明工作性质。后面的 part-time 则位于名词前。')],
    '15-4-1:6': [('分配意义', 'each', 'each 回指并列主语的两类毕业生，表示两组各占 8%。')],
    '15-4-1:9': [('比较与省略', 'as did 40% of consultants and 25% of private-company employees', 'as 后 did 放在主语前，代替前面的收入表述。')],
    '15-4-2:14': [('动词搭配', 'look after a younger sibling', 'look after 整体表示“照顾”，后接被照看的人。')],
    '16-1-1:3': [('数值变化的起点', 'from about 50 hours per household', 'from 给出原先的家务时长，该数量以每户为单位。')],
    '16-1-1:4': [('名次补充', 'followed by vacuum cleaners at 30%', 'by 后给出排在其后的电器，at 后标明这一类的普及率。')],
    '16-1-1:7': [('省略与代词替代', 'twenty years before that for vacuum cleaners', 'that 代替 the figure，比较两类电器的普及率达到 100% 的时间。')],
    '16-1-1:10': [('数值变化的起点', 'from about 50 hours a week', 'from 给出起始数值，a week 说明这些小时数按周计算。')],
    '16-1-2:12': [('不定式补足语', 'to build', 'to build 补足 intended 的意思，其宾语 what 位于从句开头。')],
    '16-2-1:3': [('方式状语', 'by hand or by machine', 'by 后并列两种收割方式，分别表示人工收割和机器收割。')],
    '16-2-1:7': [('表示用途的介词短语', 'for the next stage', 'for 指出榨汁的用途，即供下一道工序使用。')],
    '16-3-2:5': [('地点与方向', 'on the way to work', 'work 在这里是名词，to work 表示去上班的路上。each morning 另交代频率。')],
    '16-3-2:17': [('两组双宾语',
      'shoppers a reason to switch and producers a reason to reformulate',
      'give 后的两组间接宾语与直接宾语一一对应：shoppers 对应换购的理由，producers 对应调整配方的理由。')],
    '16-4-1:1': [('动词的介词补足语', 'through nine stages of recycling', 'pass through 表示经历。宾语为九个回收步骤。')],
    '16-4-1:2': [('被动式中的先后次序', 'are followed by a series of operations', 'follow 在此表示先后顺序，by 后的操作出现在收集和分拣之后。')],
    '16-4-1:8': [('时间状语的省略', 'Once washed', '还原为 once the fragments have been washed。主句与省略从句共用主语，washed 表示碎片已被清洗。')],
    '16-4-2:7': [('时间从句的省略', 'when booked', '相当于 when it is booked，其中 it 指一辆小型车辆。')],
    '16-4-2:13': [('系动词与表语', 'stay put', 'stay 是系动词，put 在固定表达中指“原地不动”。')],
    '17-1-2:8': [('替代表语', 'so', 'so 承接 real。后半句把系动词 is 放在主语 the cost of silence 前。')],
    '17-1-2:9': [('倒装触发语', 'Only by making contact', 'only 修饰前置方式状语，情态动词 can 移到主语 either friend 前。')],
    '17-2-1:2': [('with 复合结构',
      'with local taxes providing most of the additional money',
      'local taxes 是 providing 的逻辑主语，整个 with 短语说明新增资金来自哪里。')],
    '17-2-2:13': [('反复进行的动作', 'one more clip after another', 'one … after another 表示短视频一个接一个地看，整个数量结构指所看的内容。')],
    '17-2-2:14': [('形式宾语与宾补', 'it harder to concentrate even in a favourite lesson', 'it 是形式宾语，harder 作宾补。后置不定式说明变难的具体事情。')],
    '17-2-2:18': [('强调焦点', 'this repeated loss of time for things children need or value', 'It is … that 强调造成后文结果的原因。')],
    '17-3-1:11': [('倍数比较', 'nearly twice its 1968 share', '这一短语对前面的 19% 作补充比较，约为 1968 年对应占比的两倍。')],
    '17-3-2:2': [('后置的实际主语',
      'to see why governments might want doctors and other professionals to practise where they trained',
      '不定式解释前面形式主语 It 的内容：容易的是理解这些政府的想法。')],
    '17-3-2:16': [('否定倒装', 'Nor would a national rule guarantee', '句首 Nor 表示“也不”，would 提到主语 a national rule 之前。')],
    '17-3-2:19': [('并列与省略',
      'applicants a choice they can make before training begins',
      '第二组沿用 give，applicants 是间接宾语，a choice … 是直接宾语。')],
    '17-4-2:3': [('形式宾语与宾补', 'it easier to miss an illness', 'it 占据宾语位置，easier 作宾语补足语，to miss an illness 说明变得更容易的事情。')],
    '17-4-2:6': [('补充说明宾语的状态', 'the patient feeling heard', 'the patient 是 leave 的宾语，feeling heard 是宾补，表示患者感觉自己的话受到重视。')],
    '18-1-1:8': [('并列的预测值', 'roughly 81% in 2030 and 83% in 2040', '两个百分比都受 reach 支配，各自带有对应的年份。')],
    '18-1-1:13': [('对应的并列数值', '64%, 56% and 50% respectively', 'respectively 表示三个比例按主语中列出的国家顺序一一对应。')],
    '18-1-2:18': [('关系限定词', 'whose uses', 'whose 指代 things 并修饰 uses，whose uses 是 foresee 的前置宾语。从句主语为 no one。')],
    '18-2-2:9': [('关系词与不定式', 'to do with that expertise', 'do 的宾语是前置的 what。整个 what 从句作 limit 的宾语。')],
    '18-3-1:11': [('过去的习惯', 'used to obtain tickets and return books', 'used to 表示过去常做的事。obtain 和 return 并列，两者共用 used to。')],
    '18-4-1:9': [('并列省略', 'and zinc by around 0.5%', 'zinc 后省略 fell，by around 0.5% 给出锌价的月跌幅。')],
    '18-4-2:12': [('形式宾语', 'it', 'it 占据 make 的宾语位置，possible 是宾语补足语，后面的 for parents to keep working 说明具体内容。'),
     ('后置的实际宾语', 'for parents to keep working', '不定式说明 it 指代的具体事情，for parents 表明 keep working 的逻辑主语。')],
    '19-1-2:1': [('介词与关系代词引导的不定式',
      'against which to judge their work',
      'which 指代 a standard，against which 对应 judge their work against a standard。整个结构后置修饰 standard。')],
    '19-2-1:2': [('并列主语', 'The main road, the two car parks and the lifeboat station', '三个名词短语共同作主语，所以系动词用复数 are。')],
    '19-2-2:5': [('数量补足语', 'add up to a full day', 'add up to 表示“合计达到”，a full day 是累计得到的量。each week 单独说明频率。')],
    '19-4-1:3': [('年龄范围', 'eleven- to sixteen-year-olds', '这个复合名词表示 11 至 16 岁的人，to 连接两个年龄端点。')],
    '19-4-1:4': [('数值比较',
      'exactly twice the share held in school halls after school (24%)',
      'twice 将 48% 与学校礼堂的 24% 对照。held … 修饰后者的份额，after school 表示放学后。'),
     ('直接宾语', '48% of all classes', 'host 的宾语给出私人舞蹈室承办的课程占比。')],
    '19-4-2:12': [('时间状语', 'the moment a cheaper shipment arrives', 'the moment 引出时间分句，表示更便宜的一批货一到，超市就可以转向其他供应商。')],
    '20-1-1:4': [('关系词与省略',
      'of whom 60,515 lived in Manhattan and only 18,701 in the other four districts',
      'of whom 表示“这些居民当中”。后一项有自己的主语 only 18,701，沿用前面的 lived。')],
    '20-1-1:7': [('并列省略', 'the other districts together to 1.59 million', '第二项省去 had grown，together 表明数值是另外四区的总和。')],
    '20-2-2:3': [('动词和介词的搭配', 'turn in large part on', 'turn on 表示“取决于”，in large part 插入其间，表示“在很大程度上”。')],
    '20-2-2:5': [('感官动词的宾语和宾补',
      'watching someone take a wheel apart',
      'someone 是 watching 的宾语，省略 to 的不定式 take a wheel apart 补充说明所见的动作。')],
    '20-2-2:8': [('关系词作不定式的宾语', 'that', 'that 指代 a value，在定语从句中充当 match 的宾语。unlikely 是 is 的表语，to match 补足 unlikely。')],
    '20-2-2:12': [('添加副词', 'too', 'too 在句末表示“也”，把家庭经济情况纳入前文的讨论。')],
    '20-3-1:5': [('年龄表语', 'aged 13 to 17 (15%) or 65 and over (12%)', 'aged 表示处于某一年龄，是系动词 were 后的形容词。括号分别给出两组会员的比例。')],
    '20-3-1:8': [('并列省略', "and children's DVDs only 1%", '第二项沿用前面的 represented，以自己的主语和百分比补足比较。')],
    '20-3-2:5': [('省略关系代词的定语从句',
      'the firm values most',
      '这个从句修饰 contact。the firm 作主语，values 是谓语，省略的关系代词指 contact，作 values 的宾语。')],
    '20-4-1:3': [('介词加关系代词', 'after which', 'which 回指提取长纤维这个步骤，after which 表示“在这之后”。')],
    '21-1-1:3': [('插入的形容词短语', 'initially level with retail', '这个形容词短语补充说明 agriculture 起初所处的位置。')],
    '21-1-2:10': [('all of which 结构',
      'all of which',
      'which 回指 foundations、lifts 和 fire protection，all of which 整体作 add 的主语。')],
    '21-2-1:1': [('宾语从句的引导词', 'how', 'how 表示改造的方式，整个 how 从句作 show 的宾语。')],
    '21-2-1:4': [('前置地点状语', 'At the top left of both plans', '地点介词短语提到句首，系动词 is 在主语 the kitchen 之前。')],
    '21-2-2:4': [('定语从句中省略的宾语', 'the only local cinema has no plans to screen', '整个从句修饰 drama。关系代词在 screen 后的宾语位置省略了。')],
    '21-3-2:11': [('添加副词', 'too', 'too 在句末表示“也”，把 quality 加入前文讨论的考量。')],
    '21-3-2:12': [('关系代词作宾语',
      'that the placement displaces',
      'that 指代 the laboratory work，在从句中作 displaces 的宾语。the placement 作主语。')],
    '21-4-1:11': [('并列省略', 'a further 40% fairly satisfied', 'a further 40% 是另一个主语，fairly satisfied 前省去 were。')],
    '21-4-2:1': [('时间从句中的省略',
      'when asked to give change in a pretend shop',
      'when 后省去与主句相同的主语和 be，可理解为 when the child is asked …。')],
    '21-4-2:10': [('疑问词加不定式', 'which operation to use', '整个短语作 know 的宾语。which operation 同时是 use 的宾语。')],
    '21-4-2:11': [('后置形容词短语', 'due to a customer', 'due 修饰 change，意为“应付的”。to a customer 说明零钱应找给谁。')],
    '21-4-2:12': [('并列的疑问词加不定式',
      'when to add and when to subtract',
      '两个 when to do 结构由 and 并列，共同作 recognises 的宾语，分别说明何时加、何时减。')],
    '21-4-2:20': [('两层从句',
      'what children can do there that a written exercise cannot reveal',
      '整个 what 结构作 to 的宾语。that 引导定语从句，指能够在游戏中表现出来而书面练习无法体现的能力。')],
}

OMIT_DETAIL = {
    '10-1-2:2': ['see'],
    '10-1-2:5': ['place'],
    '10-1-2:13': ['happening'],
    '10-1-2:17': ['recognise'],
    '10-2-1:12': ['to', 'from'],
    '10-3-1:4': ['12,000'],
    '10-3-2:2': ['it', 'travel'],
    '10-3-2:12': ['it', 'earn'],
    '10-3-2:14': ['pushed'],
    '11-1-2:2': ['in#2'],
    '11-1-2:10': ['being'],
    '11-3-2:11': ['With', 'interpreting'],
    '11-3-2:12': ['it', 'ask'],
    '11-4-2:14': ['safe'],
    '12-5-1:7': ['highest', 'recorded', '53.3'],
    '12-6-2:13': ['people', 'income', 'revenue'],
    '12-8-2:13': ['wear'],
    '13-1-2:8': ['By'],
    '13-2-2:10': ['in', 'at'],
    '13-3-1:8': ['followed'],
    '13-4-1:6': ['by'],
    '14-1-1:4': ['by', 'followed'],
    '14-1-1:8': ['much', 'combined'],
    '14-1-2:2': ['To'],
    '14-1-2:8': ['after'],
    '14-1-2:14': ['do'],
    '14-2-1:8': ['at', 'with', 'showing'],
    '14-3-1:12': ['back'],
    '14-3-2:12': ['it', 'talk'],
    '14-4-1:7': ['by'],
    '14-4-1:9': ['by'],
    '14-4-2:3': ['being', 'reach'],
    '15-1-2:12': ['it', 'improve'],
    '15-2-1:2': ['to'],
    '15-2-1:10': ['year', 'later'],
    '15-4-1:5': ['time'],
    '15-4-2:14': ['after'],
    '16-1-1:3': ['from'],
    '16-1-1:4': ['by', 'followed'],
    '16-1-1:7': ['years', 'before'],
    '16-1-1:10': ['from'],
    '16-1-2:12': ['build'],
    '16-2-1:3': ['by', 'by#2'],
    '16-2-1:7': ['for'],
    '16-4-1:1': ['through'],
    '16-4-1:2': ['by'],
    '16-4-2:13': ['put'],
    '17-2-1:2': ['with', 'providing'],
    '17-2-2:13': ['after'],
    '17-2-2:14': ['it', 'concentrate'],
    '17-2-2:18': ['loss'],
    '17-3-1:11': ['share'],
    '17-3-2:2': ['see'],
    '17-4-2:3': ['it', 'miss'],
    '18-2-2:9': ['do'],
    '18-3-1:11': ['obtain', 'return'],
    '18-4-2:12': ['keep'],
    '19-1-2:1': ['judge'],
    '19-2-2:5': ['to'],
    '19-4-1:3': ['to'],
    '19-4-1:4': ['%', 'share', 'held', 'after'],
    '20-2-2:8': ['unlikely', 'match', 'that'],
    '20-3-1:5': ['aged', 'to', 'over'],
    '20-3-1:8': ['%#2'],
    '20-4-1:3': ['after'],
    '21-4-2:10': ['use'],
    '21-4-2:12': ['add', 'subtract'],
}

ADDED_CLAUSES = {
    '12-7-1:5': [{'role': '时间定语从句中的并列省略',
      'subject': 'the monthly group',
      'predicate': '（承前省略 accounted）',
      'tense': '一般过去时，省去重复谓语'}],
    '18-4-1:9': [{'role': '并列分句（谓语省略）', 'subject': 'zinc', 'predicate': '（承前省略 fell）', 'tense': '一般过去时'}],
    '20-1-1:4': [{'role': '关系从句内的并列省略', 'subject': 'only 18,701', 'predicate': '（承前省略 lived）', 'tense': '一般过去时'}],
    '20-1-1:7': [{'role': '并列分句（谓语省略）',
      'subject': 'the other districts',
      'predicate': '（承前省略 had grown）',
      'tense': '过去完成时'}],
    '20-3-1:8': [{'role': '并列分句（谓语省略）', 'subject': "children's DVDs", 'predicate': '（承前省略 represented）', 'tense': '一般过去时'}],
    '21-4-1:11': [{'role': '并列分句（系动词省略）', 'subject': 'a further 40%', 'predicate': '（承前省略 were）', 'tense': '一般过去时，系动词'}],
}

def ref(doc, name):
    word, _, occurrence = name.partition("#")
    hits = [t for t in doc if t.text == word]
    n = int(occurrence or 1)
    if not 0 < n <= len(hits):
        raise ValueError(f"{name} does not identify a word in {doc.text}")
    return hits[n-1]

def corrected(doc, key):
    if key not in REATTACH:
        return doc
    tags = [t.tag_ for t in doc]
    pos = [t.pos_ for t in doc]
    deps = [t.dep_ for t in doc]
    heads = [t.head.i for t in doc]
    for directive in REATTACH[key].split():
        name, val = directive.split(">")
        target, dep, *tag = val.split("/")
        i = ref(doc, name).i
        heads[i] = ref(doc, target).i
        deps[i] = dep
        if tag:
            tags[i] = tag[0]
            pos[i] = ("AUX" if doc[i].lemma_ in {"be","have","do"} and dep in AUX
                      else "VERB" if tag[0] in VERB_TAG else "ADJ" if tag[0].startswith("JJ")
                      else "NOUN" if tag[0].startswith("NN") else "ADV" if tag[0].startswith("RB")
                      else pos[i])
    for i in range(len(doc)):
        seen = set()
        k = i
        while heads[k] != k:
            if k in seen:
                raise ValueError(f"cycle at {key} {doc[i]}")
            seen.add(k)
            k = heads[k]
    result = Doc(doc.vocab,words=[t.text for t in doc],spaces=[bool(t.whitespace_) for t in doc],
                 tags=tags,pos=pos,lemmas=[t.lemma_ for t in doc],heads=heads,deps=deps)
    if result.text != doc.text:
        raise ValueError(key)
    return result

def sorted_tokens(items):
    return sorted({t.i:t for t in items}.values(),key=lambda t:t.i)

def span(head, drop=(), lower=None, upper=None):
    """Return the uninterrupted portion of a constituent containing its head.

    A relative pronoun may occur before the clause while its governing
    preposition occurs after the verb. A min–max interval alone would
    incorrectly turn everything between these words into a prepositional phrase.
    """
    blocked={t.i for t in drop}
    indexes=set()
    def visit(t):
        if t.i in blocked: return
        indexes.add(t.i)
        for c in t.children: visit(c)
    visit(head)
    if head.i not in indexes: return ""
    d=head.doc
    content={i for i in indexes if d[i].pos_!="PUNCT"}
    if not content: return head.text
    floor=min(content); ceiling=max(content)
    if lower is not None: floor=max(floor,lower)
    if upper is not None: ceiling=min(ceiling,upper)
    lo=hi=head.i
    def allowed(i):
        return i in indexes or d[i].is_punct or d[i].dep_ in {"cc","preconj"} and lo-1<=i<=hi+1
    while lo>floor and allowed(lo-1): lo-=1
    while hi<ceiling and allowed(hi+1): hi+=1
    while lo<head.i and (d[lo].text in BORDER or d[lo].dep_=="cc"): lo+=1
    while hi>head.i and (d[hi].text in BORDER or d[hi].dep_=="cc"): hi-=1
    if lo>0 and d[lo-1].text in {"‘","“","'","("} and lo-1 in indexes: lo-=1
    if hi+1<len(d) and d[hi+1].text in {"’","”","'",")"} and hi+1 in indexes: hi+=1
    return d[lo:hi+1].text

def simple_phrase(head):
    # Quote a constituent at its own level. Relative clauses and supplementary
    # actions have separate entries, so an argument can be quoted by its core.
    blocked=[]
    for t in head.subtree:
        if t==head: continue
        if t.dep_ in {"advcl","parataxis","relcl"}: blocked.append(t)
        elif t.dep_=="acl" and t.left_edge.i>t.head.i: blocked.append(t)
        elif t.dep_=="conj" and (t.pos_ in {"VERB","AUX"} or own_subject(t)): blocked.append(t)
        elif t.dep_=="appos" and t.i and head.doc[t.i-1].text in {",","(",":"}: blocked.append(t)
    return span(head,blocked)

def own_subject(t):
    return sorted_tokens(c for c in t.children if c.dep_ in SUBJECT)

def aux(t):
    pending=[c for c in t.children if c.dep_ in AUX]
    result=[]
    while pending:
        x=pending.pop()
        result.append(x)
        pending.extend(c for c in x.children if c.dep_ in AUX)
    return sorted_tokens(result)

def verbal(t):
    return t.tag_ in VERB_TAG or t.pos_ in {"VERB","AUX"}

def finite(t, memo):
    if t.i in memo: return memo[t.i]
    memo[t.i]=False
    if t.dep_ in AUX or t.dep_ not in CL_DEP: return False
    aa=aux(t)
    if any(a.tag_=="TO" for a in aa): return False
    if any(a.tag_ in FINITE_TAG for a in aa):
        memo[t.i]=True
    elif (t.dep_=="conj" and verbal(t) and not own_subject(t) and
          (base:=conjbase(t))!=t and verbal(base) and not finite(base,memo)):
        return False
    elif verbal(t) and t.tag_ in FINITE_TAG:
        memo[t.i]=True
    elif t.dep_ == "ROOT" and t.tag_ == "VB":
        memo[t.i]=True
    elif t.dep_ == "conj" and verbal(t) and finite(t.head,memo):
        parent=t.head
        if t.tag_=="VB" or t.tag_==parent.tag_ or t.tag_=="VBN" and (parent.tag_=="VBD" or
                any(a.dep_=="auxpass" or a.lemma_=="have" for a in aux(parent))):
            memo[t.i]=True
    return memo[t.i]

def conjbase(t):
    while t.dep_=="conj" and t.head != t: t=t.head
    return t

def governing(t, finite_ids):
    for a in t.ancestors:
        if a.i in finite_ids: return a
    return None

def subj_phrase(sub,t):
    if sub.dep_=="expl": return sub.text+"（存在句的形式主语）"
    aa=aux(t)
    if sub.i<t.i:
        boundary=min([a.i for a in aa if sub.i<a.i<=t.i] or [t.i])-1
        return span(sub,upper=boundary)
    return span(sub)

def sentence_marker(t):
    cc = list(t.children)
    for c in cc:
        if c.dep_ in {"mark","advmod","det","nsubj","dobj","attr"} and c.lower_ in MARKERS:
            return c.lower_
    start=t.left_edge.i
    early=[x.lower_ for x in t.doc[start:min(t.i+1,start+5)]]
    for word in early[:2]:
        if word in MARKERS: return word
    return ""

def role(t,heads):
    dep=t.dep_; p=t.head; marker=sentence_marker(t)
    if dep=="ROOT": return "主句"
    if dep=="parataxis": return "并置主句"
    if dep=="conj":
        base=conjbase(t)
        rb=role(base,heads) if base.i in heads else "分句"
        if own_subject(t): return "并列主句" if rb=="主句" else "并列"+rb
        return ("主句" if rb=="主句" else rb.split("（")[0])+"的并列谓语"
    if dep in {"csubj","csubjpass"}: return "主语从句"
    if dep=="relcl":
        rstart=next((x for x in t.doc if x in list(t.subtree) and x.pos_!="PUNCT"),None)
        noun=p.text
        if rstart is not None and rstart.i and t.doc[rstart.i-1].text=="," and rstart.lower_ in {"which","whose","where","when","who","whom","of","after","in","for","at","by","from","to"}:
            return "非限制性定语从句（补充说明 "+noun+"）"
        return "定语从句（修饰 "+noun+"）"
    if dep=="acl" and p.pos_ in {"NOUN","PRON","PROPN"}:
        return ("名词的内容从句" if marker=="that" and own_subject(t)
                and own_subject(t)[0].lower_!="that" else "定语从句")+"（修饰 "+p.text+"）"
    if dep=="pcomp": return "介词 "+p.text+" 的宾语从句"
    if dep=="advcl":
        if marker=="if":
            return "让步状语从句" if "even if" in span(t).lower() else "条件状语从句"
        if marker=="unless": return "条件状语从句"
        if marker in {"when","whenever","until","before","after","once"}: return "时间状语从句"
        if marker in {"although","though"}: return "让步状语从句"
        if marker=="because": return "原因状语从句"
        if marker=="whereas": return "对比状语从句"
        if marker in {"where","wherever"}: return "地点状语从句"
        if marker=="than": return "比较状语从句"
        if marker=="that" and "so that" in t.doc.text.lower(): return "目的状语从句"
        return (marker+" 引导的状语从句") if marker else "状语从句"
    if p.lemma_=="be": return "表语从句"
    if p.pos_=="ADJ": return "形容词 "+p.text+" 的补足从句"
    if p.pos_ in {"NOUN","PROPN"}: return "名词 "+p.text+" 的内容从句"
    return "宾语从句（接 "+p.text+"）"

def shared_aux(t):
    if t.dep_!="conj" or own_subject(t): return []
    p=t
    while p.dep_=="conj":
        p=p.head
        aa=[a for a in aux(p) if a.tag_!="TO"]
        if aa: return aa
        if own_subject(p): break
    return []

def predicate(t):
    # A particle (e.g. find out) belongs to the lexical predicate. Reproduce
    # an intervening adverb when contiguous. An ellipsis marks an inversion or
    # a particle separated by an object, rather than inventing a source quote.
    bits=sorted_tokens([t]+aux(t)+[c for c in t.children if c.dep_=="prt"])
    groups=[]
    for x in bits:
        if groups:
            end=groups[-1][1]
            intervening=t.doc[end+1:x.i]
            if all((w.dep_ in {"advmod","neg"} or w.lower_ in {"both","each","all","also"}) and w.tag_!="WRB" for w in intervening):
                groups[-1]=(groups[-1][0],x.i);continue
        groups.append((x.i,x.i))
    return " … ".join(t.doc[l:r+1].text for l,r in groups)

def morphological(t):
    direct=aux(t)
    shared=[]
    if not any(a.dep_ in {"aux","auxpass"} for a in direct) and t.tag_ in {"VB","VBG","VBN"}:
        shared=shared_aux(t)
    inherited=[a for a in shared if a.dep_ in {"aux","auxpass"}]
    if t.tag_=="VB" and inherited and inherited[0].lemma_=="have":
        inherited=[]
    aa=sorted_tokens(inherited+direct)
    mods=[a for a in aa if a.lower_ in MODAL or a.lower_ in {"need","dare"} and a.dep_=="aux"]
    has_have=any(a.lemma_=="have" for a in aa)
    be_aux=[a for a in aa if a.lemma_=="be"]
    progressive=bool(be_aux) and (t.tag_=="VBG" or any(a.lower_=="being" for a in aa))
    passive=any(a.dep_=="auxpass" for a in aa) or any(c.dep_=="nsubjpass" for c in t.children)
    if mods:
        m=mods[0].lower_
        if m in {"will","shall","'ll","’ll"}:
            value="将来完成时" if has_have else "将来进行时" if progressive else "一般将来时"
        else:
            value="情态动词 "+mods[0].text
            if has_have: value+=" + 完成式"
            elif progressive: value+=" + 进行式"
            else: value+=" + 动词原形"
    elif t.dep_=="ROOT" and t.tag_=="VB" and not own_subject(t) and not aa:
        return "祈使式，动词用原形",inherited
    else:
        leading=next((a for a in aa if a.tag_ in FINITE_TAG),t)
        past=leading.tag_=="VBD"
        if not aa and t.tag_ in {"VB","VBN"} and t.dep_=="conj": past=conjbase(t).tag_=="VBD"
        time="过去" if past else "现在"
        value=time+"完成进行时" if has_have and progressive else time+"完成时" if has_have else time+"进行时" if progressive else "一般"+time+"时"
    if passive: value+="，被动语态"
    elif t.lemma_ in COPULAR and any(c.dep_ in {"attr","acomp","oprd"} for c in t.children):
        value+="，系动词"
    if t.lemma_=="have" and any(c.pos_=="VERB" and any(w.tag_=="TO" for w in aux(c)) for c in t.children):
        value+="，have to 表示有必要"
    return value,inherited

WHILE_TIME = {"12-5-2:14","13-4-2:5","13-4-2:8","14-2-2:9","14-2-2:11",
              "14-3-1:8","19-1-2:12"}
AS_MEANING = {
 "10-4-1:1":"时间状语从句（随着生长）","12-7-2:12":"时间状语从句（随着需求逐渐明确）",
 "13-1-2:16":"as 引导的类比从句","15-1-2:3":"as soon as 引导的时间状语从句",
 "15-2-1:10":"as 引导的原因背景从句","15-3-1:7":"时间状语从句（与主句动作同时）",
 "16-1-2:8":"as 引导的变化背景从句","17-4-1:8":"even as 引导的时间对照从句",
 "18-3-2:10":"as 引导的时间背景从句","19-1-2:11":"even as 引导的时间对照从句",
 "19-3-1:3":"时间状语从句（在生长过程中）","19-3-1:9":"时间状语从句（在生长过程中）",
 "21-3-1:2":"时间状语从句（两种现象同时发生）","21-3-1:5":"时间状语从句",
 "21-4-2:6":"时间状语从句（孩子尝试的同时）"}
def make_clause(t,heads,override):
    ss=own_subject(t)
    label=role(t,heads)
    if ss:
        subject="、".join(subj_phrase(s,t) for s in ss)
    elif t.dep_=="conj" and (base:=governing(t,heads)) is not None:
        while base is not None and not own_subject(base): base=governing(base,heads)
        subject=("、".join(subj_phrase(s,base) for s in own_subject(base))+"（承前）") if base is not None else "承前省略"
    elif t.tag_=="VB" and t.dep_=="ROOT" and not aux(t):
        subject="you（祈使句中省略）"
        label="主句（祈使句）"
    else: subject="〔待核〕"
    pred=predicate(t)
    tense,shared=morphological(t)
    if shared:
        pred+="（共用 "+" ".join(a.text for a in shared)+"）"
    row=dict(role=label,subject=subject,predicate=pred,tense=tense)
    row.update(override)
    return row

CHANGE_VERBS = {"increase","rise","grow","climb","jump","surge","fall","drop","decline",
    "decrease","dip","slide","slip","recover","move","plunge","reach","go","range","edge",
    "expand","reduce","double","halve","peak","stand","amount","account","remain","begin",
    "start","finish","end","widen","narrow","vary","spread","change","rank"}
TIME_NOUNS = {"day","night","morning","afternoon","evening","week","weekend","month","year",
    "century","decade","hour","minute","winter","autumn","summer","spring","period","moment",
    "life","lifetime","interval","date","stage","season","outset","beginning","end","start",
    "point","time","present","first","last","today","payday","midnight","noon",
    "january","february","march","april","may","june","july","august","september","october",
    "november","december","monday","tuesday","wednesday","thursday","friday","saturday","sunday"}
PLACE_NOUNS = {"east","west","south","north","centre","center","side","end","left","right",
    "surface","city","country","village","street","market","shop","factory","office","café",
    "course","home","road","route","room","school","class","classroom","university","stage",
    "hospital","workplace","library","district","region","area","space","sea","river","shore",
    "bank","mountain","reservoir","tank","line","production","site","platform","garden",
    "town","shop","restaurant","door","floor","slope","air","ground","network","world",
    "work","border","community","table","chart","graph","diagram","plan","top","bottom"}
STATIC_PREPS = {"in","on","at","under","above","below","near","beside","inside","outside",
    "behind","alongside","around","opposite","across","beyond","within","over"}
MOTION_PREPS = {"from","to","into","through","across","along","towards","toward","onto",
    "past","out","up","down","off","over","between"}
MEASURES = {"%","cent","million","billion","third","quarter","half","point","percentage",
    "fifth","tonne","metre","kilometre","centimetre","litre","dollar","euro","pound",
    "sixth","eighth","twice","level","number","figure","rate"}
def pp_note(p):
    h=p.head; w=p.lower_
    q=simple_phrase(p); obj=next((c for c in p.children if c.dep_ in {"pobj","pcomp"}),None)
    if obj is None: return "介词短语","介词和它的宾语构成一个短语。"
    noun=obj.lemma_.lower()
    if obj.i < p.i: return "介词后置",f"{p.text} 的宾语已经前移。阅读时可把前面的关系词或疑问词与这个介词联系起来。"
    pair=h.lemma_.lower()+" "+w
    prefix=p.doc.text[p.idx:obj.idx+len(obj.text)].lower()
    if h.lemma_=="follow" and w=="by":
        return "顺序补充","followed by 引出排在前一项之后的项目。"
    if h.lemma_=="compare" and w in {"with","to"}:
        return "比较对象","compared 后的介词引出用来对照的另一项。"
    if h.lemma_=="look" and w=="after":
        return "动词搭配","look after 表示“照料”，after 后的成分是被照料的对象。"
    if w=="by" and (obj.tag_=="VBG" or noun in {"hand","rail","sea","road","air","train","bus","car","ship"}):
        return "方式状语",("by 后的 -ing 结构说明实现前文动作的方式。" if obj.tag_=="VBG" else "by 加方式或交通工具，说明动作怎样进行。")
    if w=="without" and obj.tag_=="VBG":
        return "伴随状语","without 后接 -ing 结构，说明前文动作发生时没有同时发生什么。"
    if w=="with" and (obj.tag_ in {"VBG","VBN"} and own_subject(obj) or
        any(c.tag_ in {"VBG","VBN"} and c.i>obj.i and c.dep_ in {"acl","oprd"} for c in obj.children)):
        return "with 复合结构","with 后的名词性成分与分词构成主谓或动宾关系，补充交代背景情况。"
    if p.dep_=="agent":
        return "by 短语","by 后的成分指出造成这个结果的人、事物或作用力。"
    if pair in PREP_COMP:
        if pair=="account for": return "比例或构成的补足语","account for 后接所占的份额或所解释的部分。"
        return "介词补足语",f"{h.text} 与 {p.text} 搭配，后面的成分补足动词的意思。"
    if w in {"as","than","like","unlike"}:
        if w in {"than","unlike","like"} or h.tag_ in {"JJR","RBR"} or h.pos_ in {"ADV","ADJ"} and any(c.lower_=="as" for c in h.children):
            return "比较成分",f"{p.text} 引出比较对象，和前面的描述相对照。"
        if pair in {"regard as","treat as","see as","describe as","classify as","count as","use as","serve as","act as"}:
            return "身份或用途的补足语",f"{p.text} 补出在 {h.text} 这个结构中的身份、性质或用途。"
    if w in {"despite","notwithstanding"}:
        return "让步状语","介词后的情况可能构成阻碍，前文的情况仍然成立。"
    if h.pos_ in {"NOUN","PROPN","PRON","NUM"} or h.tag_=="CD":
        return "介词短语作定语",f"短语后置修饰 {h.text}，补充该名词的范围、所属或相关对象。"
    if h.pos_ in {"ADJ","ADV"}:
        return ("形容词的补足语" if h.pos_=="ADJ" else "副词的补足语"),f"{p.text} 后的成分补足 {h.text} 的意思。"
    if h.lemma_=="be" and not any(c.dep_ in {"attr","acomp","oprd"} or c.i>h.i and c.dep_=="ccomp" for c in h.children) and (p.i>h.i or any(c.i>h.i for c in own_subject(h))):
        return "介词短语作表语",f"介词短语与系动词 {h.text} 连用，交代主语的位置、范围或状态。"
    numeric=bool(re.fullmatch(r"[\d,.]+",obj.text)) or noun in MEASURES or bool(re.search(r"[€$£%]|\d",prefix))
    isyear=bool(re.fullmatch(r"(?:18|19|20|21)\d{2}",obj.text))
    unit=("times"==obj.lower_ or obj.lower_=="time" and re.search(r"\b(?:two|three|four|five|several|many)\s+times?\b",prefix))
    if w=="by" and h.lemma_ in CHANGE_VERBS and numeric and not isyear:
        return "变化幅度","by 后的数量是变化了多少。"
    if h.lemma_ in CHANGE_VERBS and w in {"from","to","at","between"} and numeric and not isyear:
        return ("起始数值","from 后的数值是变化的起点。") if w=="from" else ("终点数值","to 后的数值是变化后达到的水平。") if w=="to" else ("数值补语","这个介词短语交代数值、区间或所处水平。")
    istime=(noun in TIME_NOUNS or isyear) and not unit
    if noun in {"point","end","start","beginning","stage","life"}:
        istime=(w in {"by","during","at","from","throughout","for"} and
                (w!="at" or not any(v in prefix for v in {"other end","front","far end","left","right"})))
    if w in {"during","throughout","until","since","before","after"} or istime and w in {"at","in","on","over","by","for","between","from","within","across","to","through"}:
        return "时间状语",f"{p.text} 引出时间点、时段或时间界限。"
    if w in STATIC_PREPS and noun in PLACE_NOUNS:
        return "地点或方位状语",f"{p.text} 短语交代动作发生的位置或范围。"
    if w in MOTION_PREPS and (noun in PLACE_NOUNS or h.lemma_ in {"move","pass","pump","flow","drive","travel","grow","reach","extend","stretch","feed","arrive","return","go","transfer","carry","send","lead","migrate","link"}):
        return "路径或方向成分",f"{p.text} 后的成分标明动作的来源、路径或方向。"
    if w in {"under","over","above","below"} and (numeric or obj.tag_=="CD"):
        return "数值界限",f"{p.text} 后的数值给出比较的界限。"
    if w=="with": return "with 短语","with 把伴随前文的人、事物或条件引入句中。"
    if w=="without": return "without 短语","without 引出前文情形中缺少的事物或条件。"
    if w=="for": return "for 短语","for 引出与本句动作相关的受益者、用途或适用对象。"
    if w=="of": return "of 短语","of 引出和前一成分相关的名词性内容。"
    if w in {"because","owing","due"}: return "原因状语","这个介词短语交代前文情况的原因。"
    return "介词短语",f"{p.text} 与后面的宾语组成短语，补充 {h.text} 所涉及的情况。"

def nonfinite(t):
    if t.dep_ in AUX or not verbal(t): return None
    h=t.head; aa=aux(t)
    to=any(a.tag_=="TO" for a in aa)
    if t.dep_ in {"amod","compound"}: return None
    if t.dep_=="conj":
        b=conjbase(t)
        if any(c.tag_=="TO" for c in aux(b)) or b.tag_ in {"VB","VBG","VBN"}:
            return "并列非谓语成分",f"{t.text} 与 {h.text} 并列，承接前面的非谓语结构。"
    if to:
        if t.dep_ in {"csubj","csubjpass"}: return "不定式作主语","整个不定式短语作主语。"
        if t.dep_ in {"relcl","acl"} and h.pos_ in {"NOUN","PRON","PROPN"}:
            return "不定式作后置定语",f"to 不定式放在 {h.text} 后，说明与该名词相关的动作。"
        if t.dep_=="advcl" and h.lemma_ in {"prompt","require","equip","persuade","encourage","allow","enable","force","invite"}:
            return "不定式作宾语补足语",f"{h.text} 后的宾语是 {t.text} 的逻辑主语，to 不定式补出这个宾语所做的动作。"
        if t.dep_=="advcl": return "不定式状语",f"不定式补充前文的动作，to 后面的 {t.text} 用原形。"
        if h.lemma_=="be": return "不定式作表语","to 不定式接在系动词后，说明主语的具体内容。"
        if h.lemma_ in {"prompt","require","equip","persuade","encourage","allow","enable","force","invite","help","tell","teach","ask","compel","expect"} and (
                any(c.dep_ in {"dobj","dative"} and c.i<t.i for c in h.children) or own_subject(t)):
            return "不定式作宾语补足语",f"{h.text} 涉及的对象是 {t.text} 的逻辑主语，to 不定式补出这个对象所做的动作。"
        if h.lemma_=="have": return "have to 结构","have to 加动词原形，表示有必要做这件事。"
        return "不定式补足语",f"to 不定式补足 {h.text} 的意思，动词 {t.text} 用原形。"
    if t.tag_=="VBG":
        if t.dep_ in {"csubj","nsubj","nsubjpass","csubjpass"}: return "动名词短语作主语","整个 -ing 结构占据主语位置。"
        if t.dep_ in {"pcomp","pobj"} and h.lower_=="with" and own_subject(t):
            return "with 复合结构中的分词",f"{own_subject(t)[0].text} 是 {t.text} 的逻辑主语。with 结构整体补充背景。"
        if t.dep_ in {"pcomp","pobj"}: return "动名词作介词宾语",f"{h.text} 后接 -ing 结构，把这个动作作为介词涉及的内容。"
        if t.dep_ in {"relcl","acl"}: return "现在分词作后置定语",f"-ing 短语后置修饰 {h.text}，说明它所做的事。"
        if t.dep_=="advcl": return "现在分词作状语",f"{t.text} 引出附加动作或情况，和前面的限定谓语配合。"
        if t.dep_ in {"xcomp","dobj","ccomp","oprd","attr"}: return "-ing 补足成分",f"-ing 结构补出 {h.text} 所涉及的动作或状态。"
    if t.tag_=="VBN":
        if t.dep_ in {"relcl","acl"}: return "过去分词作后置定语",f"过去分词短语修饰前面的 {h.text}，说明其状态或所受动作。"
        if t.dep_=="advcl": return "过去分词作状语","过去分词短语补充前文所说情况的条件、背景或结果。"
        if t.dep_ in {"oprd","xcomp","ccomp","acomp"}: return "过去分词补足语",f"过去分词作补足成分，说明 {h.text} 所关联的状态。"
    if t.tag_=="VB" and h.lemma_ in BARE:
        return "不带 to 的不定式",f"{t.text} 用原形，补充 {h.text} 涉及的动作。"
    return None

def clause_evidence(t, role_name, heads):
    """Identify the function of an actual relative or content-clause word."""
    wh={"who","which","that","whom","whose","where","when","why","what","how","whether"}
    if t.dep_=="conj": return None
    relative="定语从句" in role_name and "谓语" not in role_name
    content=any(w in role_name for w in {"宾语从句","表语从句","主语从句","内容从句"})
    if not (relative or content): return None
    candidates=[]
    for w in t.subtree:
        if w.i>t.i or w.lower_ not in wh: continue
        if w.dep_=="det" and w.lower_=="that": continue
        if any(a.i in heads and a!=t for a in w.ancestors if a in list(t.subtree) and a!=t): continue
        candidates.append(w)
    if not candidates:
        if not relative: return None
        ss=own_subject(t)
        if len(ss)!=1 or ss[0].i>t.i: return None
        q=simple_phrase(t)
        if len(q.split())>17 or t.text not in q or ss[0].text not in q: return None
        return "省略关系词的定语从句",q,f"从句紧跟在 {t.head.text} 后。{ss[0].text} 是从句主语的中心词，关系词在原文中省略。"
    w=min(candidates,key=lambda x:x.i)
    if relative:
        q=w.text
        if w.dep_=="pobj":
            if w.head.i==w.i-1:
                q=w.doc[w.head.i:w.i+1].text
                return "介词与关系代词",q,f"{w.text} 是介词 {w.head.text} 的宾语，介词短语位于关系从句前部。"
            return "关系词作介词宾语",q,f"{w.text} 作后置介词 {w.head.text} 的宾语。"
        if w.lower_=="whose":
            return "关系限定词",q,f"{w.text} 表领属，和 {w.head.text} 组成从句内的名词短语。"
        if w.lower_ in {"where","when"}:
            return "关系副词",q,f"{w.text} 引出定语从句，在从句里交代"+("地点或所处情形。" if w.lower_=="where" else "时间。")
        if w.dep_ in SUBJECT:
            return "关系代词作主语",q,f"{w.text} 在关系从句中作 {t.text} 的主语。"
        if w.dep_ in {"dobj","dative"}:
            return "关系代词作宾语",q,f"{w.text} 在关系从句中作 {w.head.text} 的宾语。"
        return "定语从句的关系词",q,f"{w.text} 把这个从句和前面的 {t.head.text} 联系起来。"
    if w.lower_=="that" and w.dep_=="mark":
        return "内容从句的引导词",w.text,f"{w.text} 引出有独立主语和谓语的陈述内容，本身不充当该从句的主语或宾语。"
    if w.lower_=="whether":
        return "间接疑问",w.text,"whether 引出“是否……”这一问题，后面用陈述语序。"
    if w.lower_ in {"who","what","whom","how","why","when","where","which","whose"}:
        function={"nsubj":"主语","nsubjpass":"主语","dobj":"宾语","pobj":"介词宾语","poss":"领属限定语","det":"限定语","advmod":"状语"}.get(w.dep_)
        if function: return "名词性从句的引导词",w.text,f"{w.text} 引出整项内容，同时在从句内部充当{function}。"
    return None

def details_for(doc,heads,key):
    priority=[]
    seen=set()
    def add(rank,idx,label,quote,note):
        if not quote or quote not in doc.text: raise ValueError((key,quote))
        if rank>0 and quote.endswith(" as well as"):
            quote=quote[:-len(" as well as")]
        if rank>0 and quote.count("(")!=quote.count(")"):
            first=min([j for c in "()" if (j:=quote.find(c))>=0] or [len(quote)])
            if first:
                quote=quote[:first].rstrip(" ,")
            else:
                quote=quote[1:].strip()
        if not quote: return
        if (label,quote) in seen: return
        seen.add((label,quote))
        priority.append((rank,idx,label,quote,note))
    for label,quote,note in EXTRA.get(key,[]):
        position=doc.text.index(quote)
        anchor=doc.char_span(position,position+len(quote),alignment_mode="expand")
        add(0,anchor.start if anchor is not None else 0,label,quote,note)
    skip={ref(doc,x).i for x in OMIT_DETAIL.get(key,[])}
    tagged={ref(doc,w).i:v for w,v in OVERRIDES.get(key,{}).items()}
    for t in doc:
        if t.i in skip: continue
        h=t.head; dep=t.dep_
        if t.i in heads:
            r=tagged.get(t.i,{}).get("role",role(t,heads))
            evidence=clause_evidence(t,r,heads)
            if evidence and not any(x[0]==0 and (evidence[1] in x[3] or t.text in x[3]) for x in priority):
                label,quote,why=evidence
                add(3,t.i,label,quote,why)
            continue
        if dep in {"attr","acomp","oprd","dobj","dative"} and not verbal(t):
            q=simple_phrase(t)
            if dep=="dative" and t.pos_=="ADP":
                label="接受者介词短语";note=f"{t.text} 引出 {h.text} 涉及的接受者。"
            elif dep=="dobj":
                label="直接宾语"; note=f"{q if len(q.split())==1 else '这个名词性成分'} 作 {h.text} 的宾语。"
                if any(c.dep_=="dative" for c in h.children): note=f"这是 {h.text} 的直接宾语，表示所给予、传递或展示的内容。"
            elif dep=="dative":
                label="间接宾语";note=f"指出 {h.text} 这一动作的接受者。"
            elif dep=="oprd":
                if any(c.dep_ in {"nsubjpass","auxpass"} for c in h.children):
                    label="被动结构的主语补足语";note=f"补出被动谓语 {h.text} 的主语所处的状态。"
                else:
                    label="宾语补足语";note=f"跟在宾语之后，说明 {h.text} 的宾语所处的状态、身份或结果。"
            elif any(c.dep_=="expl" for c in h.children):
                label="存在句后置名词短语";note=f"{h.text} 后的成分指出存在的人、事物或情况。"
            else:
                label="表语";note=f"位于 {h.text} 后，说明主语的性质、身份或状态。"
            add(1,t.i,label,q,note)
        elif dep in {"prep","agent"} and t.pos_ in {"ADP","SCONJ"}:
            if any(c.i in heads for c in t.children): continue
            if t.lower_=="per" and any(c.lower_=="cent" for c in t.children): continue
            if not any(c.dep_ in {"pobj","pcomp"} for c in t.children): continue
            if any(c.tag_=="VBG" for c in t.children) and t.lower_ not in {"by","without"}: continue
            label,note=pp_note(t)
            pp_quote=t.text if label=="介词后置" else simple_phrase(t)
            add(4 if dep=="agent" or h.pos_ in {"VERB","AUX","ADJ"} else 6,t.i,label,pp_quote,note)
        elif dep in {"npadvmod","advmod"} and t.tag_!="WRB" and not verbal(t):
            w=t.lower_; label=note=None
            if w in FREQ: label,note="频率状语",f"{t.text} 限定动作或状态出现的频率。"
            elif w in SEQ: label,note="时间副词",f"{t.text} 标记动作发生的时间或先后关系。"
            elif w in DISCOURSE: label,note="句间衔接成分",f"{t.text} 提示本句与前文的逻辑关系。"
            elif w in DEGREE: label,note="程度或范围修饰语",f"{t.text} 限定相邻成分的程度、数量或范围。"
            elif dep=="npadvmod" and t.lemma_.lower() in TIME_NOUNS and t.lower_!="times":
                label,note="时间状语","这个名词短语直接说明动作的时间或持续时长。"
            elif dep=="npadvmod" and t.lower_=="times":
                label,note="次数或倍数","times 和前面的数量词共同表达次数或倍数。"
            elif t.tag_=="RB" and h.i in heads and w not in {"so","not","too","there","as","even","rather","either","both","also"}:
                label,note="副词状语",f"{t.text} 修饰 {h.text} 所表示的动作或状态。"
            if label: add(6,t.i,label,simple_phrase(t),note)
        elif verbal(t):
            nf=nonfinite(t)
            if nf:
                label,note=nf; q=simple_phrase(t)
                anchor=next((a for a in aux(t) if a.tag_=="TO"),None)
                if anchor is not None:
                    left=anchor.i
                    for c in t.children:
                        if c.i>=left: continue
                        if (c.lower_=="for" or c.tag_ in {"WP","WDT","WRB"} or
                            any(w.tag_ in {"WP","WDT","WRB"} for w in c.subtree)):
                            lo=min(w.i for w in c.subtree)
                            if not any(j in heads for j in range(lo,anchor.i)):
                                left=min(left,lo)
                    if doc.text.find(q,t.left_edge.idx)<doc[left].idx:
                        end=t.doc.text.find(q,t.left_edge.idx)+len(q)
                        if end>doc[left].idx: q=doc.text[doc[left].idx:end]
                elif label=="不带 to 的不定式":
                    end=t.doc.text.find(q,t.left_edge.idx)+len(q)
                    if end>t.idx: q=doc.text[t.idx:end]
                add(2,t.i,label,q,note)
        elif dep=="appos" and h.pos_ in {"NOUN","PROPN","PRON"} and t.pos_ in {"NOUN","PROPN","PRON"}:
            q=simple_phrase(t)
            if t.lower_ in {"each","both","all"}:
                add(5,t.i,"分配或总括词",t.text,f"{t.text} 对前面的名词性成分作分配或总括。")
            elif t.lower_.endswith(("self","selves")):
                add(5,t.i,"同位强调成分",t.text,f"反身代词强调 {h.text} 本身。")
            elif t.lower_ in {"difference","rise","figure","level","share","exception","example","reason","question","case","uk","span"} or q.startswith(("the highest","the lowest","a difference","a rise","a change")):
                add(5,t.i,"同位说明",q,"这个名词性成分给前面的对象、数值或比较结果补充说明。")
    # List essential arguments and non-finite phrases before optional modifiers.
    # The priority filter limits duplication inside already analysed expressions.
    priority.sort()
    selected=[]; phrases=set()
    for rank,idx,label,q,note in priority:
        if q in phrases: continue
        if rank>=6 and len(selected)>=7: continue
        if rank>=4 and len(selected)>=9: continue
        if rank>=4 and any(q==z[3] for z in selected): continue
        selected.append((rank,idx,label,q,note));phrases.add(q)
    selected.sort(key=lambda r:(r[1],r[0]))
    return [[lab,q,note] for _,_,lab,q,note in selected]

def model_data(source):
    candidates=[source,source/"逐句稿",source/"定稿精读"/"逐句稿",
        source/"精读视频"/"定稿精读"/"逐句稿",
        source/"雅思"/"学术写作"/"精读视频"/"定稿精读"/"逐句稿"]
    for path in candidates:
        files=sorted(path.glob("[0-9]*-[0-9]*-[0-9]*.json"))
        if files:
            return [json.loads(f.read_text(encoding="utf8")) for f in files]
    raise ValueError(f"找不到定稿逐句源：{source}")

def build_sentence(doc,key):
    doc=corrected(doc,key)
    memo={}
    heads={t.i for t in doc if finite(t,memo)}
    ov={ref(doc,w).i:x for w,x in OVERRIDES.get(key,{}).items()}
    predicates=sorted((doc[i] for i in heads),key=lambda x:(0 if x.dep_=="ROOT" else 1,x.i))
    clauses=[make_clause(t,heads,ov.get(t.i,{})) for t in predicates]
    for c in clauses:
        r=c["role"]
        if r=="while 引导的状语从句":
            c["role"]=("while 引导的时间状语从句" if key in WHILE_TIME else "while 引导的对照从句")
        elif r=="as 引导的状语从句" and key in AS_MEANING: c["role"]=AS_MEANING[key]
        elif r=="since 引导的状语从句": c["role"]="since 引导的原因状语从句"
    clauses.extend(ADDED_CLAUSES.get(key,[]))
    details=details_for(doc,heads,key)
    lesson, number = key.split(':')
    edit_file = HERE/'句法校订'/f'{lesson}.json'
    if edit_file.is_file():
        entry = json.loads(edit_file.read_text(encoding='utf-8')).get(number)
        if entry:
            if entry['en'] != doc.text:
                raise ValueError(f'Grammatical review no longer matches {key}')
            clauses, details = entry['clauses'], entry['details']
    # Verify source anchors before any record can enter a printable handout.
    if not clauses or not details or any(not all(c.values()) or "待核" in str(c) for c in clauses):
        raise ValueError(f"Missing analysis in {key}")
    for _,quote,note in details:
        if not quote or quote not in doc.text or not note:
            raise ValueError(f"Unanchored syntax in {key}: {quote!r}")
    return dict(en=doc.text,clauses=clauses,details=details),doc,heads

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source","--root",type=Path,default=HERE.parents[2])
    parser.add_argument("--output",type=Path,default=HERE/"句法数据")
    parser.add_argument("--only",type=str,default="",help="comma-separated essay IDs or books")
    parser.add_argument("--tokens",default="",help="essay:sentence, e.g. 17-1-2:9")
    parser.add_argument("--audit",action="store_true",help="compact clauses rather than write files")
    parser.add_argument("--cache",type=Path,help="optional disposable binary cache of raw parses")
    args=parser.parse_args()
    corpus=model_data(args.source)
    entries=[]
    for row in corpus:
        for ordinal,s in enumerate((s for p in row["paragraphs"] for s in p),1):
            entries.append((row["id"],ordinal,s["en"]))
    nlp=spacy.load("en_core_web_sm",exclude=["ner"])
    if nlp.meta["version"]!="3.8.0": raise ValueError("expected en_core_web_sm 3.8.0")
    if args.cache:
        fingerprint=hashlib.sha256("\n".join(s for _,_,s in entries).encode()).hexdigest()[:12]
        cache=args.cache.with_name(args.cache.name+"-"+fingerprint)
    else: cache=None
    if cache and cache.is_file():
        docs=list(DocBin().from_disk(cache).get_docs(nlp.vocab))
    else:
        docs=list(nlp.pipe((en for _,_,en in entries),batch_size=64))
        if cache: DocBin(docs=docs).to_disk(cache)
    if len(docs)!=len(entries): raise ValueError("source alignment")
    notes={}; report=Counter()
    only=set(args.only.split(",")) if args.only else set()
    for doc,(qid,num,en) in zip(docs,entries):
        key=f"{qid}:{num}"
        if args.tokens and key!=args.tokens: continue
        if only and qid not in only and qid.split("-")[0] not in only: continue
        if doc.text!=en: raise ValueError(key)
        row,doc,heads=build_sentence(doc,key)
        clauses=row["clauses"]; det=row["details"]
        if args.tokens:
            print(key,doc.text)
            for t in doc: print(t.i,t.text,t.tag_,t.dep_,t.head.i,t.head)
            print(json.dumps(row,ensure_ascii=False,indent=2));return
        if args.audit:
            print(key,doc.text)
            print(" | ".join(f"{x['subject']} > {x['predicate']}〔{x['role']}。{x['tense']}〕" for x in clauses))
            warnings=[]
            for t in doc:
                if t.i not in heads and t.tag_ in FINITE_TAG and t.dep_ not in AUX:
                    warnings.append("finite? "+t.text+"/"+t.dep_)
                if t.dep_=="ROOT" and t.i not in heads: warnings.append("nonverbal root "+t.text)
            if warnings or not det: print("!!"," / ".join(warnings) or "no details")
        notes[(qid,num)]=row
        report.update(sentences=1,clauses=len(clauses),details=len(det))
    if not args.audit and not args.tokens:
        args.output.mkdir(parents=True,exist_ok=True)
        for origin in corpus:
            qid=origin["id"]
            if (qid,1) not in notes: continue
            n=0; rows=[]
            for para in origin["paragraphs"]:
                current=[]
                for _ in para:
                    n+=1; current.append(notes[qid,n])
                rows.append(current)
            output={"id":qid,"paragraphs":rows}
            file=args.output/(qid+".json")
            data=json.dumps(output,ensure_ascii=False,indent=2)+"\n"
            if not file.is_file() or file.read_text()!=data:
                tmp=file.with_suffix(".tmp");tmp.write_text(data,encoding="utf8");tmp.replace(file)
            report["essays"]+=1
        print(dict(report))

if __name__=="__main__":
    main()
