"""Illustrate this story, retaining each valid plate whose prompt still matches."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
from PIL import Image
from lesson import load, save


def plate_hash(path):
    with Image.open(path) as image:
        image.load()
        gray = image.convert('L')
        lo, hi = gray.getextrema()
        if image.size == (640, 512) and hi - lo >= 70:
            return hashlib.sha256(image.convert('RGB').tobytes()).hexdigest()


def check_previous(d, previous, out):
    out.mkdir(parents=True, exist_ok=True)
    prompts = d['story']['scenes']
    manifest = {'lesson': d['id'], 'prompts': prompts, 'plates': {}}
    old = load(previous / 'scenes.json') if (previous / 'scenes.json').is_file() else {}
    if old.get('lesson') == d['id']:
        for i, (new, before) in enumerate(zip(prompts, old.get('prompts', []))):
            name = f'scene-{i}.png'
            src = previous / name
            if new != before or not src.is_file():
                continue
            try:
                signature = plate_hash(src)
            except (OSError, ValueError):
                continue
            if not signature or signature in manifest['plates'].values():
                continue
            if 'plates' in old and old['plates'].get(name) != signature:
                continue
            if previous != out:
                shutil.copyfile(src, out / name)
            manifest['plates'][name] = signature
    save(out / 'scenes.json', manifest)
    return manifest


def draw(d, out):
    manifest = check_previous(d, out, out)
    if len(manifest['plates']) == len(manifest['prompts']):
        return
    import torch
    from diffusers import AutoPipelineForText2Image
    torch.set_num_threads(4)
    pipe = AutoPipelineForText2Image.from_pretrained('stabilityai/sd-turbo', revision='b261bac6fd2cf515557d5d0707481eafa0485ec2', variant='fp16', torch_dtype=torch.float32)
    pipe.set_progress_bar_config(disable=True)
    for i, scene in enumerate(manifest['prompts']):
        name = f'scene-{i}.png'
        if name in manifest['plates']:
            continue
        prompt = 'Narrative editorial illustration, natural gestures, gentle gouache texture. ' + scene
        for attempt in range(3):
            g = torch.Generator().manual_seed(15000 + int(d['id'][1:]) * 10 + i + attempt * 100)
            plate = pipe(prompt, num_inference_steps=3, guidance_scale=0.0, width=640, height=512, generator=g).images[0]
            path = out / name
            plate.convert('RGB').save(path)
            signature = plate_hash(path)
            if signature and signature not in manifest['plates'].values():
                manifest['plates'][name] = signature
                save(out / 'scenes.json', manifest)
                break
        else:
            raise ValueError('Illustration failed: ' + scene)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('lesson', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--restore', type=Path)
    a = p.parse_args()
    lesson = load(a.lesson)
    if a.restore:
        state = check_previous(lesson, a.restore, a.out)
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            print(f"pending={len(state['prompts']) - len(state['plates'])}", file=f)
    else:
        draw(lesson, a.out)
