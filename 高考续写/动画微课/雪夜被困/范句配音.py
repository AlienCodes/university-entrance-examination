"""Render only the eleven new example sentences in the archived US English voice blend."""
import argparse
import json
import wave
from pathlib import Path
import numpy as np
import onnxruntime as rt
from kokoro_onnx import Kokoro

def record(work):
    cfg=rt.SessionOptions();cfg.intra_op_num_threads=3;cfg.inter_op_num_threads=1
    session=rt.InferenceSession(str(work/'kokoro-v1.0.onnx'),sess_options=cfg,providers=['CPUExecutionProvider'])
    speaker=Kokoro.from_session(session,str(work/'voices-v1.0.bin'))
    style=(speaker.get_voice_style('af_heart')+speaker.get_voice_style('af_sarah'))*.5
    essay=json.loads((work/'lesson.json').read_text())
    clips=work/'english';clips.mkdir(exist_ok=True)
    count=0
    for paragraph in essay['paragraphs']:
        for sentence in paragraph:
            if sentence.get('given'):continue
            count+=1
            text=sentence['en'].translate(str.maketrans({'“':'"', '”':'"', '’':"'"}))
            audio,hz=speaker.create(text,voice=style,speed=1.,lang='en-us')
            assert hz==24000 and len(audio)>hz
            with wave.open(str(clips/f'{count:02}.wav'),'wb') as f:
                f.setparams((1,2,hz,0,'NONE','not compressed'))
                f.writeframes(np.clip(np.rint(audio*32767),-32768,32767).astype('<i2').tobytes())
            print(count,round(len(audio)/hz,2),flush=True)
    assert count==11

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('work',type=Path);record(p.parse_args().work)
