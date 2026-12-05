"""Record the affected turns of the Snow Night lesson with its original narrator."""
import argparse
from pathlib import Path

from audio import pronunciation_targets, synth
from lesson import HERE, load, save

SOURCE = HERE.parent / '雪夜被困/自然配音'


def revised_turns():
    script = load(SOURCE / '配音稿.json')
    evidence = load(SOURCE / '原文照应.json')['sentences']
    checkpoint = load(SOURCE / '逐句要点.json')[0]
    return [script[1][0], evidence[0]['spoken'], script[9][2], checkpoint['spoken'],
            evidence[2]['spoken'], evidence[3]['spoken']]


if __name__ == '__main__':
    selected = revised_turns()
    assert selected[1].endswith('那我们就可以这样写：')
    assert {target['pinyin'] for line in selected for target in pronunciation_targets(line)} == {'děi', 'yì'}
    parser = argparse.ArgumentParser()
    parser.add_argument('--checkpoint-only', action='store_true')
    if parser.parse_args().checkpoint_only:
        selected = [load(SOURCE / '逐句要点.json')[0]['spoken']]
    out = Path('pickups')
    synth({}, 'zh', out, selected=selected)
    save(out / '复听位置.json', [dict(text=s, targets=pronunciation_targets(s)) for s in selected])
