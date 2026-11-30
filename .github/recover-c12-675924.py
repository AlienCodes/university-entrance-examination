"""Replay one 2026-11-30 render and release it only if its bytes match the recorded digest."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import sys
import zipfile

os.environ['IELTS_AIDEN_BATCH']='13-6'
project=Path('雅思/学术阅读').resolve()
sys.path.insert(0,str(project/'tools'))
from aiden_before_video import record_failures
from aiden_boundaries import MasteredPhraseError
from aiden_audio import Aiden, save_raw_take, take_path
from aiden_checkpoint import recover
from aiden_preflight import prepare
from audio_lesson import Reader, load, cet

lesson='C12T2P2'
key=lesson+':4'
work=Path(os.environ['IELTS_WORK'])
output=work/'verified-source';output.mkdir(parents=True,exist_ok=True)
expected='1b8e88f7ef3efdc102909f7ccb3ae8fd6e2a38fd0c3f8770e7d7b981709d5156'
old_digest='d3c8faabc4a30ae7e62447583a9f507cf4dcbdc0f053360f4e3be01ec0e37673'
script="and Bingham's plan was to descend from this plateau along the valley of the Urubamba river,"
reported='Words surrounding urubamba differ: "and Bingham\'s plan was to descend from this plateau along the valley of the Uoro Bamba River," / "And Bingham\'s plan was to descend from this plateau along the valley of the Uru Bamba River." / [\'and\', \'binghams\', \'plan\', \'was\', \'to\', \'descend\', \'from\', \'this\', \'plateau\', \'along\', \'the\', \'valley\', \'of\', \'the\', \'uoro\', \'bamba\', \'river\']'
with zipfile.ZipFile(project/'审校/Aiden/13-6/复验整篇录音/C12T2P2.zip') as z:
    original=json.loads(z.read('audio/timings.json'))['cet4_male'][lesson]
assert original['phrase_audio_check']['sha256']=='9af043404b277f8a1bbaaee07c9d9b2f3b562e3986a20798c85c5d34fd6389c8'
assert original['narration_review'][key]['phrases'][1]['sha256']==old_digest
error=MasteredPhraseError(4,2,40.685,46.395,ValueError(reported))
record_failures(work/'native-aac-retakes.json',original,[error]);recover()
engine=Aiden();read=Reader();read.lexicon.update(json.loads((project/'篇目'/lesson/'篇目信息.json').read_bytes())['pronunciation'])
paper=load();paper['sents']=[[row['en'] for row in paragraph] for paragraph in paper['paras']]
config=json.loads((cet.G.HERE/'voices.json').read_bytes())[cet.VOICE]
original_take=engine.take;original_render=engine.render;state={'lesson':lesson,'sentence':4,'phrase':2,'seed':675924,'expected_sha256':expected,'original_run':46439634630,'original_job':141922191690,'original_revision':'a5a2daabf47ffc4b342e1a41e7aab9153afcd56a','target_completed':False,'render_calls':[]}
def save_state():
    (output/'replay.json').write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
def only_target(text,phrase_key,variant,reader,position=0,**options):
    if (phrase_key,position)!=(key,1):return None
    assert text==script
    slot=take_path(engine.folder,text,phrase_key,variant,reader.lexicon)
    state['slot']=slot.stem
    old=json.loads(slot.with_suffix('.json').read_bytes())
    assert old['sha256']==old_digest and old['seed']==670939
    state['preflight']={'phase':options['phase'],'focus':options.get('initial_focus'),'pronunciation':options.get('initial_pronunciation'),'variant':variant}
    save_state()
    wave,meta=original_take(text,phrase_key,variant,reader,position,**options)
    assert meta['seed']==675924 and meta['sha256']==expected
    assert hashlib.sha256(slot.read_bytes()).hexdigest()==expected
    shutil.copyfile(slot,output/'675924.flac')
    shutil.copyfile(slot.with_suffix('.json'),output/'675924.json')
    state['target_completed']=True
    return wave,meta

def one_render(text,seed,reader,*,focus=None,pronunciation_cue=None):
    if state['render_calls'] or seed!=675924:raise RuntimeError(f'Unexpected render count or seed {seed}')
    call=dict(seed=seed,text=text,focus=focus,pronunciation_cue=pronunciation_cue);state['render_calls'].append(call);save_state()
    wav=original_render(text,seed,reader,focus=focus,pronunciation_cue=pronunciation_cue)
    temp=output/'candidate.flac';save_raw_take(temp,wav)
    call['sha256']=hashlib.sha256(temp.read_bytes()).hexdigest();call['samples24k']=len(wav)
    save_state()
    if call['sha256']!=expected:raise RuntimeError('The replay does not match the original FLAC digest')
    # The native production path still performs its ASR and lossless write.
    temp.unlink()
    return wav
engine.take=only_target;engine.render=one_render
try:
    prepare(engine,paper,config,read)
    if not state['target_completed'] or len(state['render_calls'])!=1:raise RuntimeError('Missing verified single render')
finally:save_state()
