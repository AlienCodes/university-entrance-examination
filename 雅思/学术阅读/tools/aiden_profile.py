"""Identity of the fixed IELTS narrator chosen from the recorded audition."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / '声音试听'))
from sample import DIRECTION, MODEL, REVISION

SPEAKER = 'Aiden'
PAUSE_POLICY = 'intact-phrase-v1'
PROFILE = dict(speaker=SPEAKER, model=MODEL, model_revision=REVISION, direction=DIRECTION,
               language='English', runtime='qwen-tts==0.1.1', inference='cpu-float32-sdpa',
               audition_sha256='f9173e2c7ff49ea3f8675ea9ab6784cf7d7e989c83b1da2da6bd6d2395ed52cf')
IDENTITY = hashlib.sha256(json.dumps(PROFILE, sort_keys=True).encode()).hexdigest()


class RejectedSource(ValueError):
    """A full-track review identified this exact source recording as unsuitable."""


def rejected_sources(pid):
    from lesson import WRITING_ID
    if not isinstance(pid, str) or not re.fullmatch(r'C\d+T\d+P\d+|' + WRITING_ID, pid):
        raise ValueError('Invalid lesson in Aiden source review')
    folder = (PROJECT.parent / '学术写作/精读视频/复验原声' if pid.startswith('W')
              else PROJECT / '审校/Aiden/13-6/复验原声')
    files = [folder / (pid + '.退回.json')]
    if os.getenv('IELTS_WORK') and os.getenv('IELTS_LESSON') == pid and os.getenv('IELTS_AIDEN_BATCH') == '13-6':
        files.append(Path(os.environ['IELTS_WORK']) / 'native-aac-retakes.json')
    failures = {}
    for file in files:
        if not file.is_file():
            continue
        review = json.loads(file.read_text(encoding='utf-8'))
        if review['lesson'] != pid or review['narrator'] != IDENTITY:
            raise ValueError('The mastered recording review belongs to a different lesson or voice')
        for row in review['takes']:
            digest = row['flac_sha256']
            encoded = ('mp3_sha256', 'aac_sha256') if row.get('kind') == 'decoded-phrase' else ('master_mp3_sha256',)
            if (not re.fullmatch(r'[0-9a-f]{64}', digest) or not row['issue']
                    or any(not re.fullmatch(r'[0-9a-f]{64}', row.get(field, '')) for field in encoded)):
                raise ValueError('Incomplete evidence for a rejected recording')
            failures[digest] = row['issue']
    return failures


def historical_checkers(profile_source):
    """Read the pronunciation inputs used by the recorded revision, in their original order."""
    function = next(node for node in ast.parse(profile_source).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'audio_asset')
    for stmt in function.body:
        if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'term_checkers' for t in stmt.targets):
            return ast.literal_eval(stmt.value)
        if isinstance(stmt, ast.For) and isinstance(stmt.iter, ast.List):
            return {word: (filename,) for word, filename in ast.literal_eval(stmt.iter)}
    # The first two versions respectively used zero extra files or only the oak checker.
    has_oak_checker = any(isinstance(node, ast.Constant) and node.value == 'tools/aiden_cork_oak.py'
                          for node in ast.walk(function))
    return {'quercus suber': ('aiden_cork_oak.py',)} if has_oak_checker else {}


def audio_asset(lesson_dir, *, source_revision=None):
    folder=Path(lesson_dir)
    rows=[line.split('\t')[0] for line in (folder/'双语精读.tsv').read_text().splitlines() if line]
    pron=json.loads((folder/'篇目信息.json').read_text()).get('pronunciation',{})
    root=PROJECT.parents[1]
    files=[Path(__file__),PROJECT/'tools/aiden_audio.py',PROJECT/'tools/aiden_boundaries.py',PROJECT/'tools/audio_lesson.py',PROJECT/'声音试听/sample.py',
           root/'六级/tools/make_audio.py',root/'tools/tts/textnorm.py',root/'tools/tts/voices.json',
           root/'tools/tts/pronunciations.json',root/'tools/tts/gaokao_tts.py']
    term_checkers = {
        'quenstedti': ('aiden_approved_readings.py',),
        'pedeleose': ('aiden_approved_readings.py',),
        'shehirlili': ('aiden_approved_readings.py',),
        'vernooij': ('aiden_approved_readings.py',),
        'tachund': ('aiden_numeration.py', 'aiden_indus_names.py', 'aiden_pronunciation.py', 'aiden_surnames.py'),
        'meis': ('aiden_tourism_names.py', 'aiden_indus_names.py', 'aiden_pronunciation.py', 'aiden_surnames.py'),
        'mcintosh and goeldner': ('aiden_tourism_names.py', 'aiden_indus_names.py',
                                  'aiden_pronunciation.py', 'aiden_surnames.py'),
        'shinbashira': ('aiden_pagoda.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'neemrana': ('aiden_stepwells.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'ollantaytambo': ('aiden_ollantaytambo.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'vitcos': ('aiden_lostcity_places.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'urubamba': ('aiden_lostcity_places.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'pachacuti': ('aiden_pachacuti.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'lynmouth': ('aiden_tidal_names.py', 'aiden_printed_names.py', 'aiden_ceylonese.py', 'aiden_indus_names.py'),
        'sizewell': ('aiden_tidal_names.py', 'aiden_printed_names.py', 'aiden_ceylonese.py', 'aiden_indus_names.py', 'aiden_pronunciation.py'),
        'epri': ('aiden_place_names.py', 'aiden_printed_names.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'allied themselves with kandy': ('aiden_kandy_nannie.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'witch called nannie': ('aiden_kandy_nannie.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'katherine hepburn': ('aiden_kandy_nannie.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'taro seedlings': ('aiden_voyages.py', 'aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'elshout': ('aiden_elshout.py', 'aiden_indus_names.py', 'aiden_pronunciation.py', 'aiden_surnames.py',
                    'aiden_encoded_audio.py', '读音对照/Elshout.flac', '读音对照/Elshout-master.npy'),
        'boekaerts': ('aiden_boekaerts.py', 'aiden_indus_names.py', 'aiden_pronunciation.py', 'aiden_surnames.py'),
        'shore and kanevsky': ('aiden_shore_kanevsky.py', 'aiden_indus_names.py',
                               'aiden_pronunciation.py', 'aiden_surnames.py'),
        'saqqara': ('aiden_kite_citation.py', 'aiden_indus_names.py', 'aiden_pronunciation.py'),
        'willeke wendrich': ('aiden_kite_citation.py', 'aiden_kite_names.py', 'aiden_indus_names.py', 'aiden_pronunciation.py'),
        'clemmons': ('aiden_kite_names.py', 'aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py',
                     '读音对照/Clemmons.flac', 'aiden_printed_names.py'),
        'vandam': ('aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'henri becquerel': ('aiden_place_names.py', 'aiden_surnames.py', 'aiden_pronunciation.py'),
        'quercus suber': ('aiden_cork_oak.py',),
        'peter toohey': ('aiden_toohey.py', 'aiden_printed_names.py', 'aiden_indus_names.py',
                        'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'group has one suggestion': ('aiden_goetz.py', 'aiden_printed_names.py', 'aiden_indus_names.py',
                                     'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'wemelsfelder': ('aiden_wemelsfelder.py', 'aiden_printed_names.py', 'aiden_indus_names.py',
                         'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'hanshin earthquake': ('aiden_printed_names.py', 'aiden_pronunciation.py'),
        'the ancient craftsmen': ('aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'llewyn': ('aiden_lynx.py','aiden_ceylonese.py','aiden_pronunciation.py'),
        'cod, sole, perch and pollock': ('aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'sockeye': ('aiden_pronunciation.py', 'aiden_ceylonese.py'),
        'ceylonese': ('aiden_ceylonese.py',),
        'decans': ('aiden_decans.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'perkin': ('aiden_perkin.py', 'aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'shenggen': ('aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'janzen': ('aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'zappaterra': ('aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'amagoalik': ('aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'sevres': ('aiden_sevres.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'hawley-dolan': ('aiden_surnames.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'ganzfeld': ('aiden_ganzfeld.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'autoganzfeld': ('aiden_printed_names.py', 'aiden_surnames.py'),
        'honorton': ('aiden_ganzfeld.py', 'aiden_printed_names.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'existent organisms': ('aiden_printed_names.py', 'aiden_surnames.py'),
        'road hauliers': ('aiden_printed_names.py', 'aiden_surnames.py'),
        'toeless ancestors': ('aiden_printed_names.py', 'aiden_surnames.py', 'aiden_toeless.py', 'aiden_indus_names.py'),
        'ynde': ('aiden_india.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'export sectors': ('aiden_sectors.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'diels': ('aiden_diels.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'monbusho': ('aiden_place_names.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'aleyska': ('aiden_place_names.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'vosges': ('aiden_place_names.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py', 'aiden_indus_names.py'),
        'makete': ('aiden_place_names.py','aiden_printed_names.py','aiden_pronunciation.py'),
        'pithecanthropus': ('aiden_printed_names.py',), 'isabela': ('aiden_printed_names.py',),
        'puerto villamil': ('aiden_villamil.py', 'aiden_indus_names.py'),
        'louis dollo': ('aiden_evolution_names.py', 'aiden_indus_names.py'),
        'dollo': ('aiden_printed_names.py',),
        'na-dene': ('aiden_place_names.py', 'aiden_boundaries.py', 'aiden_pronunciation.py'),
        'floris': ('aiden_floris.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'fusee': ('aiden_fusee.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'qaujimajatuqangit': ('aiden_inuktitut.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'sobochack': ('aiden_sobchack.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
        'macfarlane': ('aiden_macfarlane.py', 'aiden_ceylonese.py', 'aiden_pronunciation.py'),
    }
    if source_revision is not None:
        profile_path = Path(__file__).resolve().relative_to(root).as_posix()
        profile_source = subprocess.check_output(['git', 'show', f'{source_revision}:{profile_path}'], cwd=root)
        term_checkers = historical_checkers(profile_source)
    if source_revision is None or b"PROJECT/'tools/aiden_word_review.py'" in profile_source:
        files.append(PROJECT/'tools/aiden_word_review.py')
    for term, names in term_checkers.items():
        if not any(term in row.lower() for row in rows):
            continue
        checkers = [PROJECT/'tools'/name for name in names]
        files.extend(checker for checker in checkers if checker not in files)
    key=hashlib.sha256(json.dumps([rows,pron,IDENTITY],ensure_ascii=False).encode())
    for file in files:
        data=file.read_bytes() if source_revision is None else subprocess.check_output(
            ['git','show',source_revision+':'+file.relative_to(root).as_posix()],cwd=root)
        key.update(hashlib.sha256(data).digest())
    return f'{folder.name}-aiden-{key.hexdigest()[:16]}.zip'


def source_take_digests(pid, narration):
    return [phrase['sha256'] for n in range(1, len(narration) + 1)
            for phrase in narration[f'{pid}:{n}']['phrases']]


def verified_subject_terms(pid, receipt):
    failures = rejected_sources(pid)
    if failures:
        takes = receipt.get('source_take_sha256')
        if (not isinstance(takes, list) or not takes or len(takes) != receipt.get('verified_phrases')
                or any(not isinstance(d, str) or not re.fullmatch(r'[0-9a-f]{64}', d) or d in failures for d in takes)):
            return False
    # The three printed plurals in the timekeeping paper have each been read as
    # deacons on a previous track. Require the corrected vowel in the final AAC.
    return pid != 'C8T1P1' or receipt.get('decans_checked_in_mp3_and_aac') == [10, 11, 12]


def confirm(timing):
    if timing.get('narrator') != PROFILE or not timing['certificate'].get('passed'):
        raise ValueError('This recording does not have the approved Aiden voice and audio certificate')
    proof=timing.get('narration_review',{})
    if len(proof)!=len(timing['sentences']) or any(not x.get('recognized') for x in proof.values()):
        raise ValueError('Missing independent Aiden sentence checks')
    failures = rejected_sources(timing.get('lesson'))
    count=0
    for sentence in timing['sentences']:
        row=proof.get(f'{timing.get("lesson")}:{sentence["k"]}',{})
        phrases=row.get('phrases',[])
        if (row.get('method')!=PAUSE_POLICY or len(phrases)!=len(sentence['parts']) or not phrases
                or any(not p.get('text') or len(p.get('sha256',''))!=64 for p in phrases)):
            raise ValueError(f'Unconfirmed whole-phrase recordings in sentence {sentence["k"]}')
        for phrase in phrases:
            if phrase['sha256'] in failures:
                raise RejectedSource(failures[phrase['sha256']])
        count+=len(phrases)
    checks=timing.get('phrase_audio_check',{})
    if (checks.get('policy')!=PAUSE_POLICY or checks.get('passed') is not True
            or checks.get('sha256')!=timing['certificate']['mp3_sha256'] or checks.get('phrases')!=count):
        raise ValueError('The mastered audio has no matching phrase-boundary listening report')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['asset','verify']);p.add_argument('lesson');a=p.parse_args()
    if a.mode=='asset':print(audio_asset(PROJECT/'篇目'/a.lesson))
    else:confirm(json.loads((PROJECT/'audio/timings.json').read_text())['cet4_male'][a.lesson])
