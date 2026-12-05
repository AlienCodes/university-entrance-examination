"""Rerecord only the returned English clips with the locked Aiden model; audition the result before mixing."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from faster_whisper import WhisperModel
from pocketsphinx import Decoder, get_model_path
from scipy.signal import resample_poly
from 重配 import sentences,clip_id,IDENTITY,DIRECTION,SPEAKER
from aiden_model import restore
from qwen_tts import Qwen3TTSModel


def words(t):
    return re.findall(r"[a-z]+(?:'[a-z]+)?",t.lower().replace('’',"'"))


def read_past(y, text):
    phrase=words(text)
    idx=phrase.index('read')
    phrase[idx]='(past | present | third | extra)'
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        model=Path(get_model_path())/'en-us'
        dic={line.split(' ',1)[0]:line for line in (model/'cmudict-en-us.dict').read_text().splitlines()}
        keep=[dic[w] for w in dict.fromkeys(words(text)) if w!='read']
        (d/'terms').write_text('\n'.join(keep+['past R EH D','present R IY D','third R IY D Z','extra R EH D Z'])+'\n')
        (d/'grammar').write_text('#JSGF V1.0;\ngrammar curriculum;\npublic <sentence> = '+' '.join(phrase)+';')
        decoder=Decoder(hmm=str(model/'en-us'),dict=str(d/'terms'),jsgf=str(d/'grammar'),samprate=16000,loglevel='ERROR')
        pcm=np.clip(np.rint(np.pad(y,(2400,2400))*32767),-32768,32767).astype('<i2')
        decoder.start_utt();decoder.process_raw(pcm.tobytes(),False,True);decoder.end_utt()
        return bool(decoder.hyp() and 'past' in decoder.hyp().hypstr.split())


def main(out):
    torch.set_num_threads(min(4,len(os.sched_getaffinity(0))))
    asr=WhisperModel('small.en',device='cpu',compute_type='int8',cpu_threads=3)
    model=Qwen3TTSModel.from_pretrained(str(restore(Path(os.environ['RUNNER_TEMP'])/'ielts-aiden-model')),device_map='cpu',dtype=torch.float32,attn_implementation='sdpa')
    todo={t for t,l in sentences().items() if l=='en' and ('card that read' in t or t in ('what anyone would do','but two strangers had made it the warmest of her life'))}
    assert len(todo)==4
    def recognize(y):
        result,_=asr.transcribe(resample_poly(y,2,3),language='en',beam_size=5,temperature=0,word_timestamps=True,condition_on_previous_text=False)
        return [w for seg in result for w in seg.words]
    out.mkdir(parents=True,exist_ok=True)
    for text in sorted(todo):
        key=clip_id(text);required=words(text)
        cue=re.sub(r'\bread\b','red',text).strip('“”').replace('’',"'")
        context={'what anyone would do':'We just did ', 'but two strangers had made it the warmest of her life':'The storm had nearly ruined her Christmas, '}.get(text,'')
        for attempt in range(6):
            src=(context if attempt%2 else '')+cue
            if not src.endswith(('.','!','?')):src+='.'
            src=src[0].upper()+src[1:]
            torch.manual_seed(51270+int(key[:5],16)+attempt)
            with torch.inference_mode():
                ww,sr=model.generate_custom_voice(text=src,speaker=SPEAKER,language='English',instruct=DIRECTION+' Read the first word clearly, with natural connected speech.',max_new_tokens=120+15*len(src.split()))
            y=np.asarray(ww[0],dtype=np.float32);assert sr==24000
            if attempt%2 and context:
                tokens=recognize(y)
                context_words=words(context);flat=[w for tok in tokens for w in words(tok.word)]
                if flat!=context_words+required or len(flat)!=len(tokens):continue
                y=y[max(0,round((tokens[len(context_words)].start-.025)*sr)):].copy()
            tokens=recognize(y)
            heard=' '.join(x.word.strip() for x in tokens)
            normalized=words(heard)
            if 'card that read' in text:normalized=['read' if w=='red' else w for w in normalized]
            passed=normalized==required and ('card that read' not in text or read_past(resample_poly(y,2,3),text))
            print(text,'|',heard,'|',passed,flush=True)
            if not passed:continue
            path=out/(key+'.wav');sf.write(path,y,sr,subtype='PCM_16')
            path.with_suffix('.json').write_text(json.dumps(dict(text=text,spoken=src,lang='en',speaker=SPEAKER,profile=IDENTITY,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),seconds=len(y)/sr,recognized=heard,past_read_checked='card that read' in text),ensure_ascii=False))
            break
        else:raise ValueError('Could not verify '+text)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);main(p.parse_args().out)
