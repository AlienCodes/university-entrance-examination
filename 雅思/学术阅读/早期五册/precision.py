"""Targeted word endings and abbreviated names. Auditions only, never auto-release."""
import json,hashlib,sys
from pathlib import Path
from read import v,np,spell,B
from extract import select

ROUND43={'C5T4P3-3': ('only, and so', 'only. And so'), 'C5T4P3-15': ('Thus many', 'Thus, many'), 'C5T4P3-19': ('over winter', 'overwinter'), 'C5T4P3-20': ('reproduction and day length', 'reproduction and day-length'), 'C5T4P3-26': ('known, but', 'known. But'), 'C5T4P3-28': ('organisms is', 'organisms, is'), 'C3T3P3-36': ('Sceptics', 'Skeptics'), 'C2T4P3-28': ('Foetuses', 'Fetuses'), 'C4T1P1-19': ('three concerned', 'three, concerned'), 'C5T3P1-26': ('or parents', 'OR parents')}
ROUND44={'C4T1P1-3': ('what endangers them', 'what ENDANGERS them'), 'C4T1P1-17': ('commonest', 'COMMONEST'), 'C4T1P1-21': ('and even fewer', 'AND even fewer'), 'C4T1P1-39': ('appreciate, value and evaluate', 'appreciate, value, and evaluate'), 'C4T1P1-40': ('decision-makers', 'decision makers'), 'C1T2P1-30': ('foetus', 'fetus'), 'C4T2P3-2': ('Bryant', 'BRYANT'), 'C2T2P3-16': ('Port', 'PORT')}
ROUND45={'C2T2P3-8': ('hinterland even more', 'hinterland, even more'), 'C2T2P3-19': ('wide world, samples', 'wide world. Samples'), 'C2T2P3-31': ('one to four to one to eight', 'one to four, to one to eight'), 'C2T2P3-34': ('raw materials or turning', 'raw materials, or turning')}
OLD={
    'C3T2P2-15':'d4dbd496fc12b2700367336b2eac251e4cc2937584926fa73095524f9908b1d6',
    'C3T2P2-36':'771c5776eeda36f8b77158d3d056ed2157d6e3e1ab7d8bad4a4069a60decb67d',
    'C3T2P2-48':'c1bcab32d8090b249fe1c0b6b4e3cae7c543900841e776511fdac9d93c542744',
    'C3T2P2-51':'886188792ac3bcd85951bfeeca30b78c11b2b5c35efacb0587059abc9bc5140c',
    'C3T2P2-52':'0f58df96c07a7b7792a993eebcc7d9012b314ee374730867cf8b1c8e22882e09',
    'C2T4P3-10':'0ae650a7bd7e1496745fc003604aea73ce0e99f9c242c914de5efdc72d11d813',
    'C2T4P3-19':'4b3cfb182d6129eb6ef5ac0cbe0048dc2008ebb1d767f2e2112dd5c0a7c1c1fd',
    'C5T2P3-5':'c426dc4ea58bcc0c0017fbe6f4bf7d82fe1ec7cab1153e701498b3eb5e7cdb24',
    'C2T2P3-8':'375851d5a6bce86033d67b62785ad667235d6a323687e5a565b18ce0550c74ed',
    'C2T2P3-19':'f4bc90bd5ec1350b2bf5b095f488a1957a4e57af9a9dd2412bdee19e98b699f8',
    'C2T2P3-31':'3d6b0085e6db83ee31a46e17eca0c6141ad49485ee34b1d0c14e3ca8dd0a6673',
    'C2T2P3-34':'f82536175b437c7ff1e90e3d8da6fd7e0c1c3fcc2b8345b54a08cc9210211e3f',
    'C4T1P1-3':'817775670b22c185e754db75c583353cbd618d84a4e15bf24c036bfd327f157d',
    'C4T1P1-17':'2d9be4490aca5ef21ce1b647c6d507bc737a81fe0389b1104e8562d35893f8a4',
    'C4T1P1-21':'3665e6e2737eb6bb1d47400101abc7f77a44b30fdf3206449ff60e55d8bbfac1',
    'C4T1P1-39':'7112ad920cfa03d9c8bd45b51b166a924ebd8d1551252ccca4ddc6cab01323ef',
    'C4T1P1-40':'bc1fb00770ab6b688c56f925ff492d0597cd314b3c6e3fe6a9f2e29d1a7256a4',
    'C1T2P1-30':'3e88f66920e2cf1563ef80db6219cb279624e59e934c585503b4e2c53fe57228',
    'C4T2P3-2':'bc6691179eab12f278ef025251cf454fd30d62ba5085b2637b7224bb42b9e4c9',
    'C2T2P3-16':'e8a9b5c29652497ee9afcbb68a977fd3e7bf5fe516955166eb4c3b1d406d43c7',
    'C5T4P3-3':'91cced3ac4cfaa5236d58b0d8070633300d9533e68835c9496a863b7baaaed22',
    'C5T4P3-15':'6847962f3a91d97e3ed50ba34aa7a803071000abbf6eee9b3e441e96a0b2e5df',
    'C5T4P3-19':'184f51b6b66c13de3f39283d1748d5398296557449ffa48dd1934101d4f5e0c5',
    'C5T4P3-20':'279317167cf52cae9ec3c019389e530700d64a34886af69c2dd69501fa7209f4',
    'C5T4P3-26':'4d99a79ac566dd08e8bb8d796ca143b5330020a73522f75ab0b91f48ba80dab4',
    'C5T4P3-28':'00cb60bf008c3a72c8960903188f3e1199a964d8fc34b31218f5eb52096ebccb',
    'C3T3P3-36':'f01ec077f05380adbf26eb8316f89ecb14aca4e74dfec27d6bef6c79d9e3d8c1',
    'C2T4P3-28':'266753d4a8ba8d75c21c729536fa8eda994a78eb45637d5c0cb3409381524228',
    'C4T1P1-19':'34dd59a11dc1244a3c2c81fb9b7b4116d4d3c814f2ab5460b7ad7b2c40158e6c',
    'C5T3P1-26':'33aa3bcf78da4c56cf15cc10eba645a4012cfd69b433b791d501951c729c9b76',
    'C3T1P3-24':'da0eb241726b88a25400d6ff7b71597faa3fdddceeda6397b988240f4faba8cb',
    'C3T1P3-20':'dbcf9f470139e91a58393c1e2062393566b7f5214df553d9967f7514b0758e04',
    'C3T1P3-19':'05224d209183043b6214b890e7c906b60ef752e1c2c19b598f84cca8452a2913',
    'C5T3P3-33':'d8f164532f7a561bd4a138ade5385f8b3f425c7adcb07f4c7c9915407c03bc0e',
    'C1T1P2-7':'862c0b8ff8608ae9b433d890a02886019b02d5a873515e159607890af4bac600',
    'C1T1P2-11':'d7fe31cfb368f7c8a1bde7486100d544bc13d9b174959a8a65c44020a6065489',
    'C2T1P1-42':'00194f2faeb3ee0b4ee0829a4cf2ec7fb5866e3fe38320ab4fa86d8349f9fe92',
    'C5T3P3-28':'c586753226e05676aec9f9e330adf18f3d9c23b222f5652bc1e5c3babb4c9706',
    'C5T3P3-36':'bfa24ac47d1f65268ef10a9f7075e1e0a924859f7bc0f6057b8273b76012fe9e',
    'C2T4P1-7':'42c8671ffd7b08f137534f83b940df8114c5e91ce94c8fc663b1d34ef243a23c',
    'C2T4P1-20':'d0d3912d359a6e11f2c96fb7310023d88b97d1cbde73df85602d33d7b334a820',
    'C1T2P2-20':'b1817cab58dc885d61f677ed7092f9606e273a9fe2a85a783d07c2914aaae981',
    'C1T1P2-20':'b04f9d15bb24137a54eb6f59b8701dd0eabe739162ca642a934bdafe1413b491',
    'C2T3P1-10':'549a4c9dc3b67f25bbb9cf8b662a50483979d7d55f49012238e1dbaa5ad63777',
    'C4T4P2-2':'5f9c0b459fd508f3c54c998291c955db339856397cd2671e9aacfcf9fcad8740',
    'C4T4P2-21':'9cfc0d08feaaa0646c65ffcdfd2b681a28b602c3d4415d0ec75bcb0d10a460a7',
    'C1T3P1-23':'7843d7712da71f18409b92fa22b791cf69cd20635b1b0806423ff745dc203a32',
    'C2T1P1-7':'5b2ae50d2cb0aacde40cd2b9a0804657b98bacf07bceeefcde5d8b0d904fadf4',
    'C2T1P1-9':'35d7b9b55ead8e20de0d31acedc51af3f2a2db7e1febceef82b6cc4cb07f335b',
    'C2T1P1-11':'ab797a1829fd67c24808bc00d837f2ad5e63a554166e6f37f59fddaa22a1939f',
    'C2T1P1-17':'a0644b4468bc4703fe43a157a8d55c862343bfb783e45341128b16817fa73a1b',
    'C2T1P1-29':'9c913f148fddab793ad481981af7e18abbd280c0ae7d2f31011e3d2dfe5717c3',
    'C2T2P1-21':'8831bf6ffc8ac49411892d252ab38ed1174d8d20ed9c110cf7d456b4c577d704',

    'C2T1P3-21':'c555dd030889717eb841dc94c14c3a765a39efc4e8825f3d6e75dd1c65465afe',
    'C1T1P3-23':'2e95b608c7fe6f8361f8563756214769377dd108b8f6fcfd8d15810aab65b76e',
    'C4T1P1-15':'bb07e046baaed3d024e3b2083a8fa1daca32a8bffaac015b2aa00a2698ff62fb',
    'C4T1P1-24':'7dae79896bf785e98c7958d15d2e380518a7832f8f747d0c42dffc8967e4ba5e',
    'C4T4P1-45':'73a1ecb7d6dc6a5bb588b6828a4fdab4910f6209a1dcf20ba235a78da1a0e736',
    'C5T2P2-24':'49686fdcf8d424278d2d8af9ad460428b5b5abfe679f57142fddbe626dc5405f',
    'C1T3P2-32':'f088030deacf8c65bf324ca948477c2ac6ce71c9c567accf2b6bf45444204600',
    'C5T3P1-21':'4650fab47a6e6100cb1fc3bfad7daf8b76f28e22a216834f9fa3600d0eaf28af',
    'C5T2P1-21':'0f106f69aa8729b647974614f00fd40374a0598a190d990d23648e7f4f205bc8',
    'C5T3P3-42':'a33504ed17434bc2ce1d07f315d07d67c758ffd35177faa680951ce679b3be3f',
    'C4T1P3-27':'ae5ffd2ce8f559e4356f447c7e11df368961a5180ab9d2b023ecc193c312224e',
    'C4T1P3-36':'7a80d92e8afc1b78b05a7bb3677437768c11505bc8498005a813bc90d7341563',
}
TAIL={"C3T4P1-34":[16623999967,"02a1375def1c4e359f12df8c77df07f3db349d78ef9ec3172302a7f95e7b5291"],"C3T4P1-2":[16632942778,"ed7b82683e54b2834e37226348df8e42bd9bb01642360c873b515568ca702e24"],"C3T4P1-13":[16623999967,"02a1375def1c4e359f12df8c77df07f3db349d78ef9ec3172302a7f95e7b5291"],"C1T3P2-34":[16628480951,"439182ce913641fbb1078b6417804b769fdd161f67c2b42fb73ce1264cdb0928"],"C1T1P3-7":[16627261872,"97822eee80d8596d822820345dec7b0cb0ef0dfe94cf3034d42795041d0d351d"]}
def cues(k,s):
    if k in TAIL:
        if k=='C1T3P2-34':return [s,s.replace('Patrizia Vallecchi','Patrizia Vallekki'),s.replace('Patrizia Vallecchi','Pa-tree-tsia Val-lek-ki')]
        return [s]*3
    if k in ('C3T2P2-15','C3T2P2-36','C3T2P2-48','C3T2P2-51','C3T2P2-52'):return [s]*3
    if k=='C5T2P3-5':
        assert 'c. fourteenth to sixteenth century' in s
        # Preserve the abbreviation on the screen. Read it as a date qualifier.
        return [s.replace('c. fourteenth',w+' fourteenth').replace("knowledge' of","knowledge of")
                for w in ('circa','circa','circa')]
    if k in ROUND45:
        changed=s.replace(*ROUND45[k])
        return [s,changed,s]
    if k in ROUND44:
        changed=s.replace(*ROUND44[k])
        assert changed!=s,(k,s)
        return [changed]*3 if k=='C1T2P1-30' else [s,changed,s]
    if k in ROUND43:
        changed=s.replace(*ROUND43[k])
        return [changed]*3 if k in ('C3T3P3-36','C2T4P3-28') else [s,changed,s]
    if k=='C2T1P1-42':
        assert s.startswith('The sand dredged')
        return [s]*3
    if k=='C1T1P2-7':
        assert 'of which around' in s
        return [s.replace('WZCS',w) for w in ('W Z C S','WZCS','W Z C S')]
    if k=='C1T1P2-11':
        assert 'carefully examined, but' in s
        return [s,s.replace('examined, but','examined. But'),s]
    if k=='C5T3P3-28':
        assert "If it works, it can't be AI" in s
        return [s.replace("AI,'","A I,").replace("works,",punct) for punct in ("works,","works —","works,")]
    if k=='C5T3P3-33':
        assert s.endswith('according to Doctor Leake.')
        return [s.replace('Doctor Leake.',last) for last in ('Doctor Leek.','Doctor Leake.','Dr. Leek.','Doctor Leek.')]
    if k=='C5T3P3-36':
        assert s.endswith('Doctor Leake.')
        return [s.replace('Doctor Leake.',last).replace("development,'","development,") for last in ('Doctor Leek.','Doctor Leake.','Dr. Leek.')]
    if k=='C2T4P1-7':
        assert 'this percentage' in s
        return [s,s.replace('although this','although, this'),s]
    if k=='C2T4P1-20':
        assert 'product if it had' in s
        return [s,s.replace('product if it','product, if it'),s.replace('product if it','product IF it')]
    if k=='C1T2P2-20':
        assert 'up to seven nights' in s
        return [s,s.replace('seven nights','SEVEN nights'),s.replace('nights to pack','nights, to pack')]
    if k=='C1T3P1-23':
        return [s.replace('“it’s a question of”',a).replace("“it's a question of”",a) for a in ("it's a question of,", "it's a question of —", "it's a question of,")]
    if k=='C1T1P2-20':
        return [s.replace("if the world's zoos",phrase) for phrase in ("if the world's zoos","if the WORLD’S zoos","if the world's, zoos")]
    if k=='C4T4P2-2':
        return [s.replace('Middle East, it',text) for text in ('Middle East. It','Middle East — it','Middle East. It')]
    if k=='C4T4P2-21':
        return [s.replace('archaeologist today',text) for text in ('archaeologist, today','archaeologist today','archaeologist today')]
    if k=='C2T3P1-10':
        return [s.replace('examined the',a) for a in ('EXAMINED the','examined, the','examined the')]
    if k.startswith('C2T1P1-'):
        assert 'Chek Lap Kok' in s
        return [s.replace('Chek Lap Kok',a) for a in ('Check Lap Kock','Chek Lap Kock','Chek Lap Cock')]
    if k=='C2T2P1-21':
        assert 'by SAH was' in s
        return [s.replace('by SAH was','by '+a+' was') for a in ('S A H','S. A. H.','S A H')]
    if k=='C1T1P3-23':
        return [s.replace('Mass produced','Mass-produced').replace('seemed to',a) for a in ('seemed to','SEEMED to','seemed, to','seemed — to','SEEMED to')]
    if k=='C5T2P2-24':
        return [s.replace("ah, ah'",a) for a in ('“ah! ah!”','ahh, ahh','“Ah, ah”')]
    if k=='C4T1P1-15':
        return [s.replace('described',a) for a in ('described','DESCRIBED','described')]
    if k=='C4T1P1-24':
        return [s.replace('views which seem to',a) for a in ('views, which seem to','views which seem, to','views which SEEM to')]
    if k=='C2T1P3-21':
        return [s.replace('Hewson',a) for a in ('Hughson','Hugh-son','Hugh sun')]
    if k=='C5T2P1-21':
        return [s.replace('which increase',a).replace('moisture resistance,','moisture resistance;') for a in ('which INCREASE','which increase')]
    if k=='C5T3P1-21':
        return [s.replace("Headstart'",'Head Start').replace('returned',a) for a in ('returned,','returned —','RETURNED,','returned')]
    if k=='C5T3P3-42':
        return [s.replace('HAL thus',a) for a in ('Hal thus','Hal thus','Hal thus','Hal, thus','Hal thus','Hal thus')]
    if k=='C4T1P3-27':
        return [s.replace('Chang Hong Liu',a) for a in ('Chang Hong Lyou','Chang Hong Lee-oo')]
    if k=='C4T1P3-36':return [s.replace('Fig. two,','Figure two.')]
    if k=='C4T4P1-45':return ["We've got a long way to go.", "We've got a LONG way to go.", "We've got a long way, to go.", "We've got a long way to go!"]
    if k=='C1T3P2-32':
        return [s.replace('one-bedroomed',a).replace('house/ hotel','house-hotel') for a in ('one bedroomed','one-BEDROOMED','one-bedroomed')]
    raise ValueError(k)

def trim_context(x,prefix,expected):
    # Cut inside a measured inter-sentence pause only. Do not edit the word.
    width=v.HZ//100
    peak=np.max(abs(x[:len(x)//width*width].reshape(-1,width)),axis=1)
    pauses=np.flatnonzero(np.diff(np.r_[0,(peak<.003).astype(int),0])).reshape(-1,2)
    for i,j in sorted(pauses,key=lambda pair:pair[0]-pair[1]):
        if j-i<14 or i<100 or len(peak)-j<360:continue
        start=int((j-6)*width)
        if v.diff(prefix,v.hear(x[:start])):continue
        suffix=x[start:]
        if not v.diff(expected,v.hear(suffix)):return start
    return None

def trim_leake(x,expected,tail):
    # The final /k/ needs the same release as in the middle of a phrase.
    # Keep the whole last word and cut only a pause before the next sentence.
    step=v.HZ//100
    peak=np.max(abs(x[:len(x)//step*step].reshape(-1,step)),axis=1)
    pauses=np.flatnonzero(np.diff(np.r_[0,(peak<.003).astype(int),0])).reshape(-1,2)
    min_cs=215 if expected.startswith('But the tide may now be turning') else 650
    for i,j in reversed(pauses):
        if j-i<12 or i<min_cs or len(peak)-j<130:continue
        end=int((i+6)*step)
        if v.diff(tail,v.hear(x[end:])):continue
        if all(a in (['emphasising','emphasizing'],['leake','leek'],['leake','leak']) for a in v.diff(expected,v.hear(x[:end]))):
            return end
    return None

def previous_environment(k):
    """Bind edits to the signed FLAC files in 分段核听.json before trying a new reading."""
    from zipfile import ZipFile
    from io import BytesIO
    import os, subprocess
    assert k in TAIL or k in ('C3T2P2-15','C3T2P2-36','C3T2P2-48','C3T2P2-51','C3T2P2-52')
    assert os.environ['GITHUB_REPOSITORY']=='AlienCodes/university-entrance-examination'
    n=int(k.split('-')[1])
    aid,digest=TAIL[k] if k in TAIL else [[16628631698,"cc40f0e6ad3cc6ad5e958289945d3cb5c1872c8c4fbc1d3e98add87e4f1767bb"],[16632770555,"a66d6b60bc2159901ffb84d81ce6aec4a9a7e35edd0645c7318167b4a1503808"],[16639165342,"90059100fdf9f5f2fda08c82a787f6af9222a0f9c33f4b411031aba72c7ab96f"]][(n-1)%3]
    blob=subprocess.check_output(['gh','api',f'repos/AlienCodes/university-entrance-examination/actions/artifacts/{aid}/zip'])
    assert hashlib.sha256(blob).hexdigest()==digest
    with ZipFile(BytesIO(blob)) as z:
        file,=[p for p in z.namelist() if Path(p).name==f'{n:03}.json']
        old=json.loads(z.read(file))
        assert old['k']==k and old['speaker']==v.SPEAKER=='Aiden' and old['profile']==v.IDENTITY
        assert old['text']==json.loads((B/'备选'/(k.split('-')[0]+'.json')).read_bytes())[n-1]['en']
        assert old['sha']==hashlib.sha256(z.read(file[:-4]+'flac')).hexdigest()
    print('SOURCE_SHA',k,old['sha'],flush=True)
    return old['sha']

def run(k):
    if k in TAIL:OLD[k]=previous_environment(k)
    if k in ('C3T2P2-15','C3T2P2-36'):assert OLD[k]==previous_environment(k)
    elif k in ('C3T2P2-48','C3T2P2-51','C3T2P2-52'):assert OLD[k]==previous_environment(k)
    pid,num=k.split('-')
    n=int(num)
    src=json.loads((B.parent/'原稿'/f'{pid}.json').read_bytes())
    raw=json.loads((B/'备选'/f'{pid}.json').read_bytes())
    assert sum(src['paragraphs'],[])==[r['en'] for r in raw] and k in OLD
    rows=select(pid,raw)
    row=rows[n-1]
    # This is an audition for an explicitly marked editorial reading, not
    # a change to the book or to the approved lecture. See the source record.
    if k=='C3T4P1-34':
        assert row['en'].count('death, so it did')+row['en'].count('death, as it did')==1
        row=dict(row,en=row['en'].replace('death, so it did','death, as it did'))
    if k=='C1T1P3-7' and 'concrete strengthened with steel bars' not in row['en']:
        assert row['en'].count('concrete strengthened steel bars')==1
        row=dict(row,en=row['en'].replace('concrete strengthened steel bars','concrete strengthened with steel bars'))
    assert row['n']==n
    expected=spell(row['en'])
    candidates=0
    for i,cue in enumerate(cues(k,expected)):
        prompt=spell(rows[n-2]['en']) if k=='C1T1P3-23' and i in (0,1,4) else ''
        if k=='C5T3P3-42':prompt=('HAL nine thousand.','The computer is called Hal.','HAL nine thousand.','HAL nine thousand.','His name is Hal.','HAL nine thousand.')[i]
        tail='Another factor that may boost the prospects for AI.' if k in ('C5T3P3-36','C5T3P3-33') else ''
        line=' '.join(a for a in (prompt,cue,tail) if a)
        nonce='context-4' if k=='C5T3P3-42' else ('quiet-1' if k in ('C2T1P1-42','C1T1P2-7','C1T1P2-11') else 'focus-2')
        seed=int(hashlib.sha256(f'{nonce}/{k}/{i}/{line}'.encode()).hexdigest()[:7],16)
        x=v.record(line,k,seed)
        if tail:
            end=trim_leake(x,expected,tail)
            if end is None:
                print('Hold ending',k,i,v.hear(x),flush=True)
                continue
            x=x[:end]
        offset=trim_context(x,prompt,expected) if prompt else 0
        if offset is None:
            print('skip context',k,i,v.hear(x),flush=True)
            continue
        x=x[offset:]
        rate=v.HZ*len(expected.split())/len(x)
        if not 1.1<rate<4.1 or v.breath_check(x,v.HZ):
            print('Hold',k,i,rate,v.breath_check(x,v.HZ),v.hear(x),flush=True)
            continue
        f=Path('auditions')/pid/f'{n:03}-{i}.flac'
        f.parent.mkdir(exist_ok=True,parents=True)
        v.cache_take(f,x)
        a,hz=v.sf.read(f,dtype='float32')
        assert hz==v.HZ and not v.breath_check(a,hz)
        asr=v.hear(a)
        edits=v.diff(expected,asr)
        print(k,i,asr,edits,flush=True)
        m=dict(n=n,p=row['p'],text=row['en'],read=expected,k=k,sha=v.sha(f),previous=OLD[k],asr=asr,diff=edits,
               clips=[dict(cue=cue,seed=seed,asr=asr,wps=rate,leading=prompt,offset=offset)],gap=0,profile=v.IDENTITY,speaker=v.SPEAKER)
        if tail:m['clips'][0].update(context_after=tail,cut_after=end)
        f.with_suffix('.json').write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')
        candidates+=1
        if not edits and k not in TAIL and ((k not in ROUND43 and k not in ROUND44 and k not in ROUND45) or i>=1) and k not in ('C5T3P3-42','C2T1P1-42','C1T1P2-7','C1T1P2-11'):return
        if k=='C1T1P3-23' and edits:
            # None of the attempts may qualify on a "seem" transcript.
            continue
    if not candidates:raise ValueError(k)
    print('held for review',k)

if __name__=='__main__':
    for k in sys.argv[1:]:run(k)
