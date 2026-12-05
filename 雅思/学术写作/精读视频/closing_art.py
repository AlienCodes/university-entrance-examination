"""Prepare the reviewed chart or editorial illustration for one IELTS essay."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

BOOK = Path(__file__).with_name('片尾配图.json')
DIFFUSION = 'stable-diffusion-v1-5/stable-diffusion-v1-5'
DIFFUSION_REV = '451f4fe16113bff5a5d2269ed5ad43b0592e9a14'
CLIP_REV = '3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268'
STYLE = 'Editorial illustration, clean realistic forms, gouache on paper, wide landscape composition, atmospheric daylight.'
NEGATIVE = 'text, lettering, watermark, labels, logos, chart, graph, collage, distorted limbs, blurry, cropped faces'
DISTRACTORS = ['a space capsule in orbit', 'a studio portrait of a pet cat', 'a violin on a velvet cushion',
               'a bowl of oranges on a plain background', 'a scuba diver on a coral reef', 'a vintage clock on a shelf']

def verified(key, folder):
    brief = json.loads(BOOK.read_text())[key]
    report = json.loads((folder / (key + '.art.json')).read_text())
    digest = hashlib.sha256((folder / (key + '.webp')).read_bytes()).hexdigest()
    if (report['essay'] != key or report['sha256'] != digest
            or any(report.get(k) != v for k, v in brief.items())):
        raise ValueError(key + ': illustration or topic receipt does not match')
    if 'chart_data' in brief:
        data_digest = hashlib.sha256((BOOK.parent / brief['chart_data']).read_bytes()).hexdigest()
        if data_digest != brief['chart_data_sha256'] or digest != brief['chart_image_sha256']:
            raise ValueError(key + ': the reviewed chart or its source values have changed')
    elif not (report['similarity'] >= .20 and report['similarity'] > report['best_control']):
        raise ValueError(key + ': illustration did not pass the topic comparison')
    return report


def generate(key, folder):
    brief = json.loads(BOOK.read_text())[key]
    if 'chart_data' in brief:
        canonical = BOOK.with_name('片尾插图成品')
        verified(key, canonical)
        if folder.resolve() != canonical.resolve():
            folder.mkdir(parents=True, exist_ok=True)
            for suffix in ('.webp', '.art.json'):
                shutil.copyfile(canonical / (key + suffix), folder / (key + suffix))
        return
    import torch
    from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
    from transformers import CLIPModel, CLIPProcessor

    folder.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(min(4, len(__import__('os').sched_getaffinity(0))))
    generator = StableDiffusionPipeline.from_pretrained(DIFFUSION, revision=DIFFUSION_REV,
                   variant='fp16', use_safetensors=True, torch_dtype=torch.float32)
    generator.scheduler = DPMSolverMultistepScheduler.from_config(generator.scheduler.config)
    generator.enable_attention_slicing()
    generator.set_progress_bar_config(disable=True)
    model = CLIPModel.from_pretrained('openai/clip-vit-base-patch32', revision=CLIP_REV).eval()
    processor = CLIPProcessor.from_pretrained('openai/clip-vit-base-patch32', revision=CLIP_REV)
    captions = [brief['scene'], *DISTRACTORS]
    seed = int(brief['essay_sha256'][:8],16)
    for attempt in range(3):
        with torch.inference_mode():
            result = generator(brief['scene'] + '. ' + STYLE, negative_prompt=NEGATIVE,
                               height=432, width=768, num_inference_steps=22, guidance_scale=7,
                               generator=torch.Generator().manual_seed(seed + attempt))
            if result.nsfw_content_detected and result.nsfw_content_detected[0]:
                continue
            image = result.images[0].convert('RGB')
            inputs = processor(text=captions,images=image,return_tensors='pt',padding=True)
            scores = model(**inputs).logits_per_image[0] / model.logit_scale.exp()
        if scores[0].item() < .20 or scores[0].item() <= max(scores[1:]).item():
            continue
        artwork = folder / (key + '.webp')
        image.save(artwork, quality=96, method=6)
        proof = dict(essay=key, **brief, model=DIFFUSION, revision=DIFFUSION_REV, seed=seed+attempt,
                     similarity=round(scores[0].item(),5), best_control=round(max(scores[1:]).item(),5),
                     sha256=hashlib.sha256(artwork.read_bytes()).hexdigest())
        (folder/(key+'.art.json')).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')
        return
    raise ValueError(f'{key}: illustration did not pass the topic check; review this scene')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('essay');parser.add_argument('folder',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.verify:
        verified(args.essay,args.folder)
    else:
        generate(args.essay,args.folder)
