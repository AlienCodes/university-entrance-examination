"""Condition a returned phrase on an acoustically checked recording from its own lesson."""
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import re

import aiden_turkish
from aiden_profile import IDENTITY, SPEAKER


ROOT = Path(__file__).resolve().parents[1] / '审校/Aiden/13-6/阶段存档/发音参照'
MODE = 'recorded-context-v1'
PHONETIC_MODE = 'recorded-phonetic-v1'
SOURCE_TEXT_MODE = 'recorded-source-text-v1'
CLIP_MODE = 'recorded-words-v1'
GIVEN_NAME_MODE = 'spoken-given-name-v1'


@lru_cache(maxsize=1)
def manifest():
    data = json.loads((ROOT / '已核原声.json').read_bytes())
    if data['narrator'] != IDENTITY:
        raise ValueError('Reference belongs to another narrator')
    return data


def original_spelling(ref):
    if ref['synthesis']['text'] == ref['quote']:
        return ref['term']
    return ref['phonetic_spelling']


def clip_seed(ref, clip, form):
    if form == clip.get('original_seed_for'):
        return ref['synthesis']['seed']
    return None


def attempt_key(key, printed, example):
    identity = (key, printed, example['term'], example['sha256'], example.get('mode', 'context'))
    if 'printed_lead' in example:
        identity += (example['printed_lead'],)
    if 'course_reading' in example:
        identity += (example['course_reading'],)
    if example.get('mode') == GIVEN_NAME_MODE:
        return (*identity, example['clip_sha256'], example['lead'], example['spoken_form'])
    if example.get('mode') == CLIP_MODE:
        return (*identity, example['clip_sha256'], example['spoken_form'])
    return identity


def recorded_examples(row):
    target = dict(key=row['key'], phrase=row['position'] + 1, text=row['text'])
    for ref in manifest()['references']:
        if target not in ref['targets']:
            continue
        if ref['key'].split(':')[0] != row['key'].split(':')[0]:
            raise ValueError('Reference belongs to another passage')
        example = {k: ref[k] for k in ('key', 'phrase', 'quote', 'term', 'sha256')}
        for clip in ref.get('context_clips', []):
            for lead in clip.get('spoken_leads', []):
                if lead not in (clip['text'], clip['text'] + '.') or not ref['quote'].startswith(clip['text'] + ' ' + ref['term'] + ' '):
                    raise ValueError('The spoken cue does not match the checked name in this passage')
                for form in clip['target_forms']:
                    yield dict(example, mode=GIVEN_NAME_MODE, clip_sha256=clip['pcm_sha256'],
                               source_text=clip['text'], spoken_form=form, lead=lead, seed=ref['synthesis']['seed'])
            for form in clip['target_forms']:
                clip_example = dict(example, mode=CLIP_MODE, clip_sha256=clip['pcm_sha256'],
                                    source_text=clip['text'], spoken_form=form, seed=clip_seed(ref, clip, form))
                if form in clip.get('paper_guided_forms', ()):
                    if not aiden_turkish.example_spelling(row['text']):
                        raise ValueError('The Turkish pronunciation guide requires its complete printed phrase')
                    clip_example['course_reading'] = aiden_turkish.HINT
                for lead in clip.get('printed_leads', ()):
                    from aiden_stepwells import patron_in_context
                    guided = dict(clip_example, printed_lead=lead)
                    patron_in_context(guided, row['text'])
                    yield guided
                yield clip_example
        if ref.get('clips_only'):
            continue
        if 'synthesis' in ref:
            synthesis = ref['synthesis']
            if type(synthesis['seed']) is not int or synthesis['seed'] < 0:
                raise ValueError('Missing seed for the checked original rendering')
            pattern = r'(?<!\w)' + re.escape(ref['term']) + r'(?!\w)'
            spelling = original_spelling(ref)
            rendered, count = re.subn(pattern, lambda _: spelling, ref['quote'], flags=re.I)
            if count != 1 or rendered != synthesis['text']:
                raise ValueError('The rendering differs from the checked word or its printed neighbours')
            yield dict(example, mode=SOURCE_TEXT_MODE, spoken_form=spelling,
                       source_text=rendered, seed=synthesis['seed'])
        yield dict(example, mode=MODE, spoken_form=ref['term'])
        yield dict(example, mode=PHONETIC_MODE, spoken_form=ref['phonetic_spelling'])


@lru_cache(maxsize=1)
def excluded_guides():
    return {row['sha256'] for row in manifest()['excluded_guides']}


@lru_cache(maxsize=1)
def rechecked_transport_takes():
    data = json.loads((ROOT / '运输篇第六句与激光篇补读复核.json').read_bytes())
    if data['narrator'] != IDENTITY:
        raise ValueError('The reviewed recordings belong to a different voice')
    return {(r['sha256'], r['printed'], r['prior_review']) for r in data['recordings']
            if r.get('recheck_previous_master') and r['key'] == 'C7T2P3:6'}


@lru_cache(maxsize=2)
def rechecked_master_takes(lesson):
    reports = {'C10T4P2': '12月4日第二天性第36句的姓名与停顿.json',
               'C11T4P3': '12月4日语言篇整篇音轨两处实段复核.json',
               'C12T2P1': '12月4日农业篇整篇音轨三处实段复核.json',
               'C9T1P3': '12月4日陆龟篇整篇音轨与第15句原有停顿.json',
               'C13T1P2': '12月1日无聊篇原声恢复与所有格跟读.json',
               'C13T2P2': '12月2日催产素整篇录音中三处人名复核.json',
               'C12T3P1': '12月2日飞行的象龟整篇录音与第19句地名复核.json',
               'C10T1P1': '12月3日阶梯井第33句整篇MP3实段复核.json',
               'C10T2P2': '12月2日天赋儿童篇整篇增益后四处录音复核.json',
               'C10T3P3': '12月1日航行篇两处岛名在整篇母带的复核.json',
               'C9T2P2': '12月3日金星凌日整篇录音三处姓名复核.json',
               'C8T3P1': '激光篇三处母带原音复核.json',
               'C8T4P2': '12月3日害虫篇整篇录音三处复核.json',
               'C8T1P3': '心灵感应篇第十五和二十九句母带复核.json',
               'C7T3P1': '12月1日蚂蚁篇第39句停顿两侧原声复核.json',
               'C7T4P1': '12月2日风筝篇完整录音的编码延迟与词尾复核.json',
               'C6T2P3': '12月2日计数法整篇录音中两处数词复核.json'}
    data = json.loads((ROOT / reports[lesson]).read_bytes())
    if data['narrator'] != IDENTITY or data['lesson'] != lesson:
        raise ValueError('The reviewed master belongs to another speaker or passage')
    return {(row['key'], row['source_sha256'], row['printed'], row.get('checkpoint_issue', row['prior_review']))
            for row in data['recordings']}


def check_separate_examples(ref, wave):
    """Verify the Aiden excerpts and separators used to coach the Turkish example."""
    import numpy as np

    target, = ref['targets']
    if (not ref.get('clips_only') or ref['key'] != target['key'] or ref['phrase'] != target['phrase']
            or not aiden_turkish.example_spelling(target['text']) or len(ref['separate_examples']) not in (2, 3)):
        raise ValueError('The pronunciation examples require their complete Turkish target')
    excerpts = []
    labels = []
    for part in ref['separate_examples']:
        parent = next((r for r in manifest()['references'] if r['sha256'] == part['source_sha256']), None)
        if (parent is None or 'separate_examples' in parent or parent['key'] != ref['key']
                or target not in parent['targets']):
            raise ValueError('The pronunciation excerpt belongs to another recording or passage')
        clip = next((c for c in parent['context_clips'] if c['pcm_sha256'] == part['pcm_sha256']), None)
        if clip is None:
            raise ValueError('The pronunciation excerpt was not reviewed in its original recording')
        form = clip['target_forms'][0]
        example = {k: parent[k] for k in ('key', 'phrase', 'quote', 'term', 'sha256')}
        excerpts.append(reference_wave(dict(example, mode=CLIP_MODE, clip_sha256=clip['pcm_sha256'],
                                            source_text=clip['text'], spoken_form=form, seed=clip_seed(parent, clip, form))))
        labels.append(clip['text'])
    if len(labels) == 3 and ''.join(labels) != aiden_turkish.PRINTED:
        raise ValueError('The three word parts do not cover the printed Turkish example')
    separated = [excerpts[0]]
    for excerpt in excerpts[1:]:
        separated.extend((np.zeros(9600, dtype='float32'), excerpt))
    expected = np.concatenate(separated)
    if ref['quote'] != '. '.join(labels) + '.' or not np.array_equal(wave, expected):
        raise ValueError('The spoken examples, their order, or the 0.4 second separation changed')
    return target['text']


def reference_wave(example):
    import numpy as np
    import soundfile as sf

    if 'course_reading' in example and example.get('mode') != CLIP_MODE:
        raise ValueError('The Turkish reading instruction requires its checked audio excerpt')
    digest = example['sha256']
    ref = next((r for r in manifest()['references'] if r['sha256'] == digest), None)
    if (ref is None or not re.fullmatch('[a-f0-9]{64}', digest)
            or any(ref[k] != example[k] for k in ('key', 'phrase', 'quote', 'term'))):
        raise ValueError('Unrecognized recorded pronunciation reference')
    if ref.get('clips_only') and example.get('mode') not in (CLIP_MODE, GIVEN_NAME_MODE):
        raise ValueError('Only the reviewed excerpt of this recording can serve as a reference')
    if example.get('mode') == SOURCE_TEXT_MODE and (
        ref.get('synthesis') != {'text': example.get('source_text'), 'seed': example.get('seed')}
        or example.get('spoken_form') != original_spelling(ref)
    ):
        raise ValueError('The recorded seed or original synthesis text does not match')
    raw = (ROOT / (digest + '.flac')).read_bytes()
    if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Recorded pronunciation reference has changed')
    wave, rate = sf.read(io.BytesIO(raw), dtype='float32')
    if rate != 24000 or wave.ndim != 1 or not len(wave) or not np.isfinite(wave).all():
        raise ValueError('Invalid recorded pronunciation reference audio')
    course_context = check_separate_examples(ref, wave) if 'separate_examples' in ref else ref['quote']
    if example.get('mode') in (CLIP_MODE, GIVEN_NAME_MODE):
        clip = next((c for c in ref.get('context_clips', []) if c['pcm_sha256'] == example['clip_sha256']), None)
        if 'printed_lead' in example and (clip is None or example['printed_lead'] not in clip.get('printed_leads', ())):
            raise ValueError('The printed lead differs from the verified pronunciation reference')
        if clip is None or example['source_text'] != clip['text'] or example['spoken_form'] not in clip['target_forms']:
            raise ValueError('The reference words do not match the checked audio excerpt')
        if 'course_reading' in example and (
            example['spoken_form'] not in clip.get('paper_guided_forms', ())
            or example['course_reading'] != aiden_turkish.HINT or not aiden_turkish.example_spelling(course_context)
        ):
            raise ValueError('The reading instruction does not match the checked Turkish example')
        if example['mode'] == GIVEN_NAME_MODE:
            valid = example.get('lead') in clip.get('spoken_leads', []) and example.get('seed') == ref['synthesis']['seed']
        else:
            valid = example.get('seed') == clip_seed(ref, clip, example['spoken_form'])
        if not valid:
            raise ValueError('The reference words or seed do not match the checked audio excerpt')
        start, end = clip['start_sample'], clip['end_sample']
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(wave):
            raise ValueError('The reference words exceed their source recording')
        wave = wave[start:end]
        if hashlib.sha256(wave.astype('<f4', copy=False).tobytes()).hexdigest() != clip['pcm_sha256']:
            raise ValueError('The reference excerpt differs from its measured samples')
    return wave


def prompt(wrapper, example):
    wave = reference_wave(example)
    text = example['source_text'] if example.get('mode') in (SOURCE_TEXT_MODE, CLIP_MODE, GIVEN_NAME_MODE) else example['quote']
    return waveform_prompt(wrapper, wave, text)


def waveform_prompt(wrapper, wave, text):
    import torch

    core = wrapper.model
    ref_ids = wrapper._tokenize_texts([wrapper._build_ref_text(text)])
    codes = core.speech_tokenizer.encode([wave], sr=24000).audio_codes[0]
    if codes.ndim != 2 or not len(codes) or codes.shape[1] != core.talker.config.num_code_groups:
        raise ValueError('Invalid reference codes for the pinned speech tokenizer')
    # Use the built-in Aiden speaker embedding, exactly as the CustomVoice
    # generator does when no reference is supplied. Only the target is decoded.
    speaker = torch.tensor(core.config.talker_config.spk_id[SPEAKER.lower()],
                           device=core.talker.device, dtype=ref_ids[0].dtype)
    embedding = core.talker.get_input_embeddings()(speaker)
    return dict(ref_ids=ref_ids, voice_clone_prompt=dict(ref_code=[codes], ref_spk_embedding=[embedding],
                                                       x_vector_only_mode=[False], icl_mode=[True]))
