"""Record the revised Snow Night lines from the same sources as the lesson."""
from pathlib import Path
import os

from audio import pronunciation_targets, synth
from lesson import HERE, load, save

SOURCE = HERE.parent / '雪夜被困/自然配音'


def revised_turns():
    records = {}
    turns = []
    for name, *keys in load(SOURCE / '本轮补录位置.json'):
        if name not in records:
            records[name] = load(SOURCE / (name + '.json'))
        text = records[name]
        for key in keys:
            text = text[key]
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f'补录位置未指向讲稿正文：{name}, {keys}')
        turns.append(text)
    if not turns or len(set(turns)) != len(turns):
        raise ValueError('请检查补录位置是否为空或重复')
    return turns


if __name__ == '__main__':
    selected = revised_turns()
    out = Path('pickups')
    synth({}, 'zh', out, selected=selected)
    shard = int(os.environ.get('CLIP_SHARD', '0'))
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    save(out / f'复听位置-{shard}.json', [dict(text=s, targets=pronunciation_targets(s)) for s in selected[shard::count]])
