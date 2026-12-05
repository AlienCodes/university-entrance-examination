"""Produce three different illustrations from this paper's story and its actual continuation."""
from pathlib import Path
import argparse
import hashlib
from lesson import load,save
def draw(d,out):
    import torch
    from diffusers import AutoPipelineForText2Image
    torch.set_num_threads(4)
    pipe=AutoPipelineForText2Image.from_pretrained('stabilityai/sd-turbo',revision='b261bac6fd2cf515557d5d0707481eafa0485ec2',variant='fp16',torch_dtype=torch.float32)
    pipe.set_progress_bar_config(disable=True)
    out.mkdir(parents=True,exist_ok=True)
    unique=set()
    for i,scene in enumerate(d['story']['scenes']):
        path=out/f'scene-{i}.png'
        prompt='Narrative editorial illustration, natural gestures, gentle gouache texture. '+scene
        for attempt in range(3):
            g=torch.Generator().manual_seed(15000+int(d['id'][1:])*10+i+attempt*100)
            plate=pipe(prompt,num_inference_steps=3,guidance_scale=0.0,width=640,height=512,generator=g).images[0].convert('RGB')
            if max(plate.convert('L').getextrema())-min(plate.convert('L').getextrema())<70:continue
            digest=hashlib.sha256(plate.tobytes()).hexdigest()
            if digest in unique:continue
            unique.add(digest);plate.save(path);break
        else:raise ValueError('Illustration failed: '+scene)
    save(out/'scenes.json',{'lesson':d['id'],'prompts':d['story']['scenes']})
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lesson',type=Path);p.add_argument('out',type=Path);a=p.parse_args();draw(load(a.lesson),a.out)
