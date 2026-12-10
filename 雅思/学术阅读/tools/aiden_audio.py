"""Read whole sentences with the auditioned voice and certify the original IELTS pauses."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from collections import deque
from difflib import SequenceMatcher

import numpy as np
import soundfile as sf
import soxr

from aiden_profile import DIRECTION, IDENTITY, SPEAKER
import aiden_recorded_reference
from aiden_boundaries import CHECKED_INFLECTIONS, RECHECKED_SPANS, POLICY, assess, words, reference, salmon_phrase
from aiden_word_review import POLICY as WORD_POLICY
from aiden_checkpoint import (PeriodicSnapshot, REVIEW_TAKES, diagnostic_reports, keep_alternate, previous_master_failures,
                              rejected_seed, reviewed_master_failures, save_master_failure)
import aiden_aniline
import aiden_cinchona
import aiden_pullar
import aiden_cork_oak
import aiden_cork_taint
import aiden_ceylonese
import aiden_inuktitut
import aiden_evolution_names
import aiden_fining
import aiden_printed_names
import aiden_pagoda
import aiden_tourism_names
import aiden_numeration
import aiden_tidal_names
import aiden_sms
import aiden_kandy_nannie
import aiden_ollantaytambo
import aiden_stepwells
import aiden_lostcity_places
import aiden_pachacuti
import aiden_sobchack
import aiden_de_dreu
import aiden_shamay
import aiden_le_gentil
import aiden_encke
import aiden_decans
from aiden_place_names import PURY_SENTENCE, READINGS as PLACE_READINGS
import aiden_india
from aiden_macfarlane import cited_phrase
from aiden_perkin import HOFMANN_CONTEXTS
import aiden_turkish
import aiden_heyerdahl
import make_audio as cet
import 听对


LLEWYN_READINGS = ('llewyn', 'Llewyn', 'llèwin', 'Llehwin', 'slehwin', 'Llewinn', 'llewyn')


def save_raw_take(path, samples):
    """Preserve an original 24 kHz take as lossless PCM for listening or rechecking."""
    if path.suffix != '.flac':
        raise ValueError('Raw Aiden takes must be stored as FLAC')
    sf.write(path, samples, 24000, subtype='PCM_24')


def keep_spoken_cue(folder, wave, key, printed, rendered, seed, transcript):
    """Keep the unabridged generated FLAC in the existing non-delivery archive."""
    import io

    buf = io.BytesIO()
    sf.write(buf, wave, 24000, format='FLAC', subtype='PCM_24')
    raw = buf.getvalue()
    digest = hashlib.sha256(raw).hexdigest()
    directory = folder / 'rejected'
    directory.mkdir(exist_ok=True)
    note = directory / (digest + '.json')
    if not note.is_file():
        note.with_suffix('.flac').write_bytes(raw)
        note.write_text(json.dumps(dict(accepted=False, key=key, printed=printed, rendered=rendered,
                                        seed=seed, sha256=digest, transcript=transcript, stage='spoken-cue-source',
                                        issue='The complete recording includes a spoken cue before the target phrase.')))
    elif rejected_seed(note, key, printed) is None:
        raise ValueError('The stored spoken cue does not match its original FLAC')
    return digest


class UnverifiedTake(ValueError):
    def __init__(self, key, position, reason, transcript=None):
        self.key = key
        self.position = position
        self.transcript = transcript
        super().__init__(f'{key}: {reason}')


def planned_takes(read,key,settings,variant=0):
    parts=cet.narration_phrases(read,key,settings['clause_pause'])
    return [(part,variant if len(parts)==1 else variant+1000*i) for i,part in enumerate(parts,1)]


WRITING_DIRECTIONS = {
    'W18T4A1': ('nickel still', ' Nickel is the metal, pronounced NICK-uhl. Finish the word on l, '
               'then begin the separate word still with a clear s.'),
    'W17T1A1': ('which now lie south', ' The subject is the factories. Read the plural verb lie as /laɪ/ '
               'and begin south with an unvoiced s.'),
    'W20T3A1': ('chalfont', ' Say Little Chalfont Library in natural English. Chalfont starts '
               'with the ch of chair and is stressed on its first syllable, CHAL-fuhnt.'),
    'W16T2A1': ('the stalks go into a crusher', ' These are plant stems. Read stalks with the long rounded '
               'vowel of thought, /stɔːks/, and keep the plural ending.'),
    'W12T5A1': ('zero point four percentage points', ' Read zero point four as one connected decimal, '
               'without a pause between point and four. Link it naturally to the unit percentage points.'),
    'W10T4A1': ('the fry move downstream', ' Describe the life cycle in the present tense. Read the verb '
               'move as /muːv/, ending clearly on v. Start the next word, downstream, with its own d.'),
}


def writing_direction(lesson, script):
    cue = WRITING_DIRECTIONS.get(lesson)
    return cue[1] if cue and cue[0] in script.casefold() else ''


def take_path(folder, script, key, variant, lexicon):
    inputs = [IDENTITY, script, key, variant, lexicon]
    if cue := writing_direction(key.split(':', 1)[0], script):
        inputs.append(cue)
    identity = json.dumps(inputs, sort_keys=True, ensure_ascii=False)
    return folder / (hashlib.sha256(identity.encode()).hexdigest() + '.flac')


def recognize(audio):
    rec=听对.recognizer()
    stream=rec.create_stream()
    stream.accept_waveform(16000,soxr.resample(audio,24000,16000).astype(np.float32))
    rec.decode_stream(stream)
    tokens=[]
    for tok,t in zip(stream.result.tokens,stream.result.timestamps):
        if not tokens or tok.startswith((' ','▁')):
            tokens.append([tok.lstrip(' ▁'),float(t)])
        else:tokens[-1][0]+=tok
    timed=[(w,t) for spelling,t in tokens for w in words(spelling)]
    return stream.result.text,timed


def reread_focus(printed, transcript):
    """Find a short stretch of the printed line surrounding a failed reading."""
    tokens = list(re.finditer(r"[^\W_]+(?:[-’'][^\W_]+)*", printed))
    expected = []
    locations = []
    for token in tokens:
        spoken = words(token[0])
        expected.extend(spoken)
        locations.extend([token.span()] * len(spoken))
    # Some dates, units and abbreviations acquire their reading from adjacent
    # words. Leave their existing pronunciation instructions in control.
    if not expected or not transcript or expected != words(printed):
        return None
    for kind, left, right, _, _ in SequenceMatcher(None, expected, words(transcript), autojunk=False).get_opcodes():
        if kind != 'equal':
            start = max(0, left - 1)
            stop = min(len(expected), max(left + 1, right) + 1, start + 6)
            return printed[locations[start][0]:locations[stop-1][1]]
    return None


class Aiden:
    def __init__(self):
        self.model=None
        self.review={}
        self.retry_context={}
        self.checked_alternates=set()
        self.probed_phrases = set()
        self.rejected_master_takes=reviewed_master_failures()
        self.folder=Path(os.environ.get('IELTS_WORK',os.environ.get('RUNNER_TEMP','/tmp')))/'aiden-takes'
        self.folder.mkdir(parents=True,exist_ok=True)
        self.snapshots=PeriodicSnapshot(self.folder)

    def style(self,_):
        return SPEAKER

    def record_master_failure(self, key, positions, issue):
        entry = self.review[key]
        phrases = entry['phrases']
        failed = {phrases[i]['sha256']: (phrases[i]['text'], entry['seeds'][i]) for i in positions}
        self.rejected_master_takes.update(dict.fromkeys(failed, issue))
        for note in self.folder.glob('*.json'):
            data = json.loads(note.read_bytes())
            digest = data.get('sha256')
            raw = note.with_suffix('.flac')
            if digest in failed and data.get('seed') == failed[digest][1] and raw.is_file():
                try:
                    save_master_failure(raw, data, key, failed[digest][0], issue)
                except (FileNotFoundError, ValueError) as error:
                    print(f'{key}: rejected source {digest} could not be archived: {error}', flush=True)
                    continue
                del failed[digest]
                if not failed:
                    return
        print(f'{key}: {len(failed)} rejected source(s) unavailable to archive; rerecording required', flush=True)

    def render(self,script,seed,pron,*,focus=None,pronunciation_cue=None,recorded_example=None,
               practice_language=None, turkish_reference=None):
        import torch
        if practice_language is not None and (
                (practice_language, script) not in aiden_turkish.REHEARSALS
                or recorded_example is not None or turkish_reference is not None):
            raise ValueError('Language switching is only available for the isolated Turkish rehearsal')
        if turkish_reference is not None and (recorded_example is not None or not aiden_turkish.example_spelling(script)):
            raise ValueError('The Turkish rehearsal can only guide the complete English phrase')
        if self.model is None:
            from aiden_model import restore
            from qwen_tts import Qwen3TTSModel
            torch.set_num_threads(min(4,len(os.sched_getaffinity(0))))
            # A previous complete recording is rechecked first. Fetch the
            # pinned weights only if that check actually calls for a new take.
            folder=restore(Path(os.environ['IELTS_AIDEN_MODEL_PATH']),
                           verify_only=os.getenv('IELTS_AIDEN_FETCH_IF_NEEDED') != 'true')
            self.model=Qwen3TTSModel.from_pretrained(str(folder),dtype=torch.float32,device_map='cpu',attn_implementation='sdpa')
        instruction = DIRECTION + writing_direction(os.getenv('IELTS_LESSON'), script)
        if script.casefold().startswith('than the content on which'):
            instruction += ' The comparison resumes here. Begin with a clear comparative than, /ðæn/, linked to the content.'
        if 'a lecture we listened to with great concentration' in script.casefold():
            instruction += ' This lecture was in the past. Finish listened with the soft d after n, then link it to the separate word to.'
        if practice_language is not None:
            instruction += ' ' + aiden_turkish.REHEARSAL_HINT
        elif aiden_turkish.example_spelling(script):
            # English ASR splits this word into unrelated English words. Its
            # retry focus otherwise asks Aiden to read the ASCII spelling again.
            instruction += ' ' + aiden_turkish.HINT
        else:
            if pronunciation_cue:
                instruction += ' ' + pronunciation_cue
            if focus:
                instruction += (f' In this line, say the printed words “{focus}” in order with clear word endings,'
                                ' at the same natural pace as the surrounding words.')
        if re.fullmatch(r'(?:Reed|Reid) (?:adds|adze)[,.]?',script,re.I):
            instruction += (' Read the two-word attribution smoothly: Reed rhymes with need.'
                            ' In adds, keep the d and finish with a short voiced z, without another syllable.')
        names=[f'{name} /{ipa}/' for name,ipa in pron.lexicon.items()
               if name.casefold() not in {'ceylonese', aiden_turkish.ORAL, aiden_turkish.PRINTED} and re.search(r'\b'+re.escape(name)+r'\b',script,re.I)]
        for spellings, guidance in PLACE_READINGS.values():
            if any(re.search(r'\b'+re.escape(form)+r'\b',script,re.I) for form in spellings):
                instruction += ' ' + guidance
        if names:instruction+=' Pronunciation of names in this sentence: '+', '.join(names)+'.'
        if any(name in script.casefold() for name in ('wendrich', 'vendrik', 'ven-drick', 'vendrick')):
            instruction += (' Say the Dutch name Willeke Wendrich in two connected groups: '
                            'VIL-uh-kuh VEN-drick. Keep both unstressed vowels in the first name short, '
                            'and finish the surname with k.')
        if 'cutty sark' in script.casefold():
            instruction += ' Read the ship name Cutty Sark as /ˈkʌti sɑrk/, stressing CUT. Articulate the unvoiced t clearly and keep both syllables together.'
        if 'taro seedlings' in script.casefold():
            instruction += ' Read taro in two syllables, /ˈter.oʊ/ in American English. Keep the plural of seedlings.'
        if 're-create those early voyages' in script.casefold():
            instruction += ' Re-create means create again here. Say ree-create with a long ee and a complete final t.'
        if 'dive voraciously' in script.casefold():
            instruction += ' Keep the v at the end of dive audible as you move into voraciously.'
        if 'ice pack spread' in script.casefold():
            instruction += ' Pack is singular. Finish pack with k, then read the initial sp of spread.'
        if 'coolant-lined jackets' in script.casefold():
            instruction += ' The jackets are lined. Finish lined with nd before continuing into jackets.'
        if 'carl cotman' in script.casefold():
            instruction += ' Read the surname Cotman as KOT-muhn, with an unstressed second syllable.'
        if script.strip(' ,.;:!?').casefold() in {s.casefold() for s in aiden_cork_oak.RENDERINGS}:
            instruction += ' ' + aiden_cork_oak.HINT
        if any(form.casefold() in script.casefold() for form in aiden_cork_taint.RENDERINGS):
            instruction += ' ' + aiden_cork_taint.HINT
        if re.search(r'\bLei Tzu\b',script,re.I):
            instruction += ' Pronounce Lei Tzu (Léi Zǔ) in two connected syllables: lay tsoo, with /ts/ at the start of tsoo.'
        if re.search(r'\b(?:Halley|Hally)\b',script,re.I):
            instruction += ' Read the astronomer’s surname Halley in two connected syllables /ˈhæli/, with an audible initial h.'
        if re.search(r'\bIsle of (?:Eigg|Egg)\b',script,re.I):
            instruction += ' Say the Scottish island Eigg like the English word egg, in one syllable /ɛɡ/. Link it naturally to shows.'
        if re.search(r'\bpithecanthropus\b',script,re.I):
            instruction += ' Say Pithecanthropus erectus in two complete words, /ˌpɪθɪˈkænθroʊpəs ɪˈrɛktəs/. Keep the final s of both words.'
        if re.search(r"\bDollo['’]s law\b",script,re.I):
            instruction += ' Pronounce the Belgian scientist’s name and possessive as /ˈdɑloʊz/, then say law.'
        if re.search(r"\bClemmons['’]s (?:interest|unlikely)\b",script,re.I):
            instruction += ' Say the possessive Clemmons’s /ˈklɛmənzɪz/ completely before the next word.'
        if re.search(r'\btoe-?less ancestors\b', script, re.I):
            instruction += (' Read re-evolved as /ˌriː.ɪˈvɑlvd/, with the long re- prefix and the past-tense d. '
                            'Link it to toes /toʊz/. Finish toeless /ˈtoʊləs/ with an unvoiced s.')
        if 'in eastern france' in script.casefold() and 'mountains in germany' in script.casefold():
            instruction += (' Read Vosges in one syllable, /voʊʒ/, with the consonant in measure. '
                            'The German range Harz sounds like hearts /hɑrts/. Finish the ts before mountains.')
        if 'expense of energy' in script.casefold():
            instruction += ' Link the noun expense to the separate word of /əv/ in the expense of energy.'
        if 'anticipate the two thousand eight crash' in script.casefold():
            instruction += ' Read the full year two thousand eight, with the diphthong and final t of eight before crash.'
        if 'chair of the remuneration committee' in script.casefold():
            instruction += ' Read the short article the /ðə/ before remuneration; keep its initial r on remuneration.'
        if words(script) == ['as', 'alison', 'carnwath']:
            instruction += ' Link as to Alison /ˈælɪsən/ and read the full surname Carnwath, including the final th, before pausing.'
        if script.casefold().startswith('the material of which the organism is formed'):
            instruction += ' Start with a clearly audible unstressed “the” /ðə/, linked naturally to “material”.'
        if re.search(r'\broad (?:hauliers|haul-ee-erz|hall-ee-erz) and railways\b',script,re.I):
            instruction += (' Use the vowel of haul or hall in hauliers /ˈhɔːliərz/, followed by lee-erz. '
                            'Keep the plural z and link it to and railways.')
        if script.casefold().startswith('gharib and graff set'):
            instruction += (' Say Gharib in two syllables, guh-REEB, with a voiced final b linked to and. '
                            'Graff rhymes with staff. Read the measurement as four point five meter.')
        elif re.search(r'\b(?:gharib|guh-reeb|gah-reeb|gha-reeb)\b', script, re.I):
            instruction += ' Say Gharib in two syllables, guh-REEB, and finish the voiced b before moving on.'
        if script.casefold().startswith('the existent organisms'):
            instruction += ' Pronounce existent as /ɪɡˈzɪstənt/, with a clear final nt linked to organisms.'
        if script.casefold().startswith('who was more than anyone else responsible'):
            instruction += ' Read the past tense was with an audible w in “who was more”, in a continuous phrase.'
        if re.search(r'\bPerkin (?:saw|set|spent)\b',script,re.I):
            instruction += ' William Perkin is singular. Finish the name on n, then begin the verb with its own s.'
        if re.search(r"\bPerkin['’]s\b",script,re.I):
            instruction += ' Read the possessive of Perkin as /ˈpɝkɪnz/: two syllables in total, ending in a single /z/.'
        if any(re.search(r'\b'+re.escape(name)+r'\b',script,re.I) for name in aiden_ceylonese.RENDERINGS):
            instruction += ' ' + aiden_ceylonese.HINT
        if 'I I N C E' in script:
            instruction += ' Read the five initials I, I, N, C, E clearly in one connected group, including both initial I sounds.'
        if words(script)[:5] == ['sugars','and','meats','or','oils']:
            instruction += ' Pronounce the opening word sugars /ˈʃʊɡɚz/, with a soft sh and a voiced final z.'
        if re.search(r'\bsock[ -]?eye\b', script, re.I):
            instruction += (' This is a list of Pacific salmon. Sockeye and red are two names for the same fish. '
                            'Say the compound SOCK-eye /ˈsɑk.aɪ/ as one word, with the beat on SOCK. '
                            'Link or red naturally and finish red with its d sound.')
        if words(script) == ['coho', 'or', 'silver']:
            instruction += ' Say the salmon name coho /ˈkoʊhoʊ/ in two connected syllables and link it naturally to or silver.'
        if re.search(r'^pump through Alaska\b', script, re.I):
            instruction += (' In this quotation the subject is salmon. The fish pump through Alaska. '
                            'Read only the supplied words. Finish the present-tense pump with the lips, '
                            'then let air flow between the teeth for through. Give through the same '
                            'voiceless th after blood.')
        if re.search(r'\b(?:fusee|fuzee|fyoo-zee)\b',script,re.I):
            instruction += ' Pronounce the clock term fusee in two connected syllables, fyoo-ZEE /fjuːˈziː/, with a clear final ee vowel.'
        if any(form.casefold() in script.casefold() for form in aiden_decans.RENDERINGS):
            instruction += ' In the Egyptian star name decans /ˈdɛkənz/, use the short e of deck, an unstressed second syllable and a final z. Keep both syllables together.'
        if any(form.casefold() in script.casefold() for form in aiden_inuktitut.RENDERINGS):
            instruction += ' ' + aiden_inuktitut.HINT
        if any(form.casefold() in script.casefold() for form in aiden_sobchack.RENDERINGS):
            instruction += ' Read the family name Sobchack in two syllables: sob-chack. Go directly from b to ch and pronounce the final k.'
        if any(form.casefold() in script.casefold() for form in aiden_de_dreu.RENDERINGS):
            instruction += ' ' + aiden_de_dreu.HINT
        if script.strip(' ,.;:!?').casefold() in {form.casefold() for form in aiden_heyerdahl.RENDERINGS}:
            instruction += ' ' + aiden_heyerdahl.HINT
        if "butterley engineering's steelworks" in script.casefold().replace('’', "'"):
            instruction += ' Preserve the possessive z in Engineering’s before the initial s of Steelworks. Read the words together naturally.'
        if words(script) == ['a','hydraulic','clamp']:
            instruction += ' End clamp with a short, clear p release after m, without adding a vowel.'
        if re.search(r'\b(?:Dowman|Dow Man)\b',script,re.I):
            instruction += ' Say Captain Dowman’s name with the vowel in cow, then man. Keep the two syllables joined.'
        if 'kasumigaseki skyscraper' in script.casefold():
            instruction += ' Read Kasumigaseki as the single place name kah-soo-mee-gah-seh-kee, flowing into skyscraper.'
        if re.search(r"\bwith (?:modell?ed|model['’]d|mah-duhld) birds\b",script,re.I):
            instruction += (' Here, modeled means shaped into a sculpture. Say the two connected syllables of '
                            'model as in “modelled on”, with a voiced middle d and a brief final d. '
                            'Carry the last consonant straight into birds at the same pace.')
        if words(script) == ['only','reality','moved']:
            instruction += ' In “only reality moved”, complete moved with a light audible final /d/ after the voiced /v/.'
        if words(script) == ['say','a','crumpled','bag','of','crisps']:
            instruction += (' Say the introductory word “say” with a clean open /eɪ/ ending. '
                            'Link it naturally to “a crumpled bag of crisps”; close crumpled with /pəld/.')
        if 'appreciate the mathematical way' in script.casefold():
            instruction += ' Link “appreciate the mathematical way” naturally, including the unstressed article the.'
        if re.search(r'\bDeane? dived down\b',script,re.I):
            instruction += ' In "Deane dived down", finish the past tense /daɪvd/ with an audible d release. Carry the voice through “down and found” in the same thought.'
        if re.search(r'\bwind[- ]lashed\b',script,re.I):
            instruction += ' In wind-lashed infertile fields, finish lashed with /ʃt/ before the first vowel of infertile.'
        if words(script)[:3] == ['the','team','theorizes']:
            instruction += ' Begin with the article the and the noun team /ðə tiːm/. Close the lips on m before continuing smoothly with theorizes.'
        if re.search(r'\bnorm[- ]',script,re.I):
            instruction += ' In norm-referenced, finish referenced with the final consonants /nst/, including a light t release.'
        if re.search(r"\bapproached the helicopter",script,re.I):
            instruction += ' The first verb is in the past. Finish approached with /tʃt/ before the following word.'
        if 'villamil' in script.casefold() or 'vee-yah-meel' in script.casefold():
            instruction += (' At Puerto Villamil, begin Puerto with a brief w glide after p, then the vowel of wet: '
                            'PWEHR-toh. Say the two syllables together. End Villamil with stressed meel and a final l. '
                            'Link the following words “on Isabela” without adding a vowel to the town name.')
        if any(name.casefold() in script.casefold() for name in LLEWYN_READINGS):
            instruction += ' For the Welsh word llewyn, start with the voiceless lateral fricative /ɬ/. ' \
                           'Keep the tongue in the l position and blow air around its sides into the short e of bed. ' \
                           'Glide directly from that e into the word win, in a single breath. ' \
                           'Read the two syllables as one word in the American English sentence.'
        if words(script)[:2]==['forested','hills']:
            instruction += ' In forested hills, start with a clear f followed by the stressed first syllable of forest. Sound the complete three-syllable adjective before hills.'
        if words(script)[-1:]==['bottlenecks']:
            instruction += ' Finish the plural bottlenecks with the whole final syllable, including the k and s sounds.'
        if 'Sommerkorn' in script or 'Zommerkorn' in script:
            instruction += ' Read Martin Sommerkorn with a voiced z, a short first vowel and the final consonants in korn, as in his own introduction. Use one connected surname.'
        if re.search(r'\b(?:Floris|Floor-iss)\b',script,re.I):
            instruction += ' Read the soil specialist’s surname Floris in two connected syllables, FLOOR-iss. In the possessive, add a short iz before mix.'
        if 'Doctor Phil Rasch' in script:
            instruction += ' Say "And Doctor" as two clearly distinguishable words. The scientist’s surname rhymes with rash.'
        if re.search(r'\b(?:Mac|Mc)farlane\b',script,re.I):
            instruction += ' In Macfarlane, end the surname with an n, as in a short unstressed “lun”. Do not add a d. Sound the z only for a written possessive.'
        if script.casefold().endswith('collects teddy bears,'):
            instruction += (' The teddy bear collector is pronounced ark-TOF-ih-list. '
                            'End ark with the k in park, use f as in off, and finish with list. '
                            'Say all four syllables as one word.')
        if re.search(r'Anthony\s+(?:Synott|Synnott|Sinnott|Sinnett|Sin-uht|Sinnutt)\b',script,re.I):
            instruction += (' Rhyme Anthony’s surname with the noun minute in “one minute”. '
                            'Change its initial m to s. Say the surname as one word, with the first syllable '
                            'stressed, a brief unstressed second vowel, and a light unvoiced final t.')
        if re.search(r'\b(?:auto[ -]?)?ganzfeld\b',script,re.I):
            from aiden_ganzfeld import HINT
            instruction += ' ' + HINT
            if re.search(r'\bauto[ -]?ganzfeld\b', script, re.I):
                instruction += ' Say auto as in automobile and link it to ganzfeld. Complete feld before tests or trials.'
        if re.search(r'\bSh(?:eng|ung)[- ]?(?:gen|gun) Fan\b',script,re.I):
            instruction += ' Shenggen has two syllables. End the first with ng in sing, begin the second with a hard g and end it with n. Then say Fan.'
        if re.search(r'\bJanzen\b',script,re.I):
            instruction += ' Read Janzen in two syllables, JAN-zuhn, with the vowel of jam and a voiced z in the middle.'
        if re.search(r'^Pepper(?:ell?|[- ]ell)\b',script,re.I):
            instruction += ' In the surname Pepperell, say pepper with both unvoiced p sounds, then a weak ul as in barrel. Connect the complete name naturally to and his.'
        if re.search(r'\bnotes of (?:Ind|Ynde|Eynd)\b', script, re.I):
            instruction += ' ' + aiden_india.HINT
        if 'Université du Québec à Montréal' in script:
            instruction += ' Say the university name in Canadian French. Keep du Québec à Montréal connected, with the vowel à before Montréal. Finish the final syllable before pausing.'
        if 'babies seem to like' in script.casefold():
            instruction += ' The verb seem is in the present tense. End it with a voiced m, then link directly to the separate word to.'
        if re.search(r'\bresearched the chemistry\b', script, re.I):
            instruction += ' Read researched in the past tense: end it with the sound cht, then link naturally to the chemistry.'
        if re.search(r'for girls in', script, re.I) and re.search(r'\b(?:[ÉE]cole|ay-kol)\b', script, re.I):
            instruction += ' Read the French school name École normale supérieure as /e.kɔl nɔʁ.mal sy.pe.ʁjœʁ/. ' \
                           'Then say the English location phrase “for girls in” with a clear /ɪn/ before the town. ' \
                           'The town Sèvres is /sɛvʁ/, or /ˈsɛvrə/ in English. ' \
                           'Finish on the vr sound with at most the light, unrounded final vowel of sofa. The written final s is silent.'
        if re.search(r'\b(?:Pithecanthropus|Pith-ih|pith-uh)\b', script, re.I):
            instruction += ' In Pithecanthropus erectus, say pith-ih-KAN-thruh-puhs ih-REK-tuhs. Both th sounds are as in thin. Read the scientific name in a single connected phrase.'
        torch.manual_seed(seed)
        cap=min(1800,max(200,len(script.split())*14+120))
        with torch.inference_mode():
            context = aiden_recorded_reference.prompt(self.model, recorded_example) if recorded_example else {}
            if (practice_language, script) == aiden_turkish.GUIDED_REHEARSAL:
                target = dict(key='C11T4P3:22', position=0, text='The Turkish word ' + aiden_turkish.ORAL + ',')
                label = '. '.join(aiden_turkish.WORD_PARTS) + '.'
                cue = next(ex for ex in aiden_recorded_reference.recorded_examples(target)
                           if ex.get('source_text') == label and ex.get('spoken_form') == aiden_turkish.PRINTED)
                context = aiden_recorded_reference.prompt(self.model, cue)
            if recorded_example:
                instruction = DIRECTION
                if reading := recorded_example.get('course_reading'):
                    instruction += ' ' + reading
            if 'baoris commissioned in the' in script.casefold() and 'area by' in script.casefold():
                instruction += (' Link baoris with its final voiced z, then commissioned with its past-tense d.'
                                ' Say the article the before all four syllables of intricately. Keep by linked to the name.'
                                ' Bundi has a rounded oo vowel. Say the patron’s name with the aspirated t'
                                ' and finish on a voiced jee, as in the same speaker’s previous sentence.')
            if turkish_reference is not None:
                context = aiden_recorded_reference.waveform_prompt(self.model, turkish_reference, aiden_turkish.PRINTED)
            waves,sr=self.model.generate_custom_voice(text=script,speaker=SPEAKER,language=practice_language or 'English',
                instruct=instruction,max_new_tokens=cap,**context)
        wave=np.asarray(waves[0],dtype=np.float32)
        if sr!=24000 or wave.ndim!=1 or len(wave)<.15*sr or not np.isfinite(wave).all() or not (np.max(np.abs(wave))>.01):
            raise ValueError('Invalid Aiden waveform')
        return cet.G.trim(wave,pad=.045)

    def recheck_diagnostic(self,file,report,script,seed,source_report):
        raw=source_report.with_suffix('.flac')
        recording=raw.read_bytes()
        digest=hashlib.sha256(recording).hexdigest()
        source_data = json.loads(source_report.read_bytes())
        if digest != source_data.get('sha256'):
            raise ValueError('The saved take differs from its accompanying source report')
        if digest in self.rejected_master_takes:return None
        wave,rate=sf.read(raw,dtype='float32')
        if rate!=24000 or wave.ndim!=1:return None
        transcript,timed=recognize(wave)
        audio=soxr.resample(wave,rate,16000)
        if not timed:
            return None
        try:
            assess(audio,script,transcript,recheck=True)
        except ValueError:
            return None
        file.write_bytes(recording)
        data=dict(transcript=transcript,timed=timed,seed=seed,sha256=digest,
                  policy=POLICY,word_policy=WORD_POLICY,rechecked_from_diagnostic=True)
        if 'source_edit' in source_data:
            data['source_edit'] = source_data['source_edit']
        report.write_text(json.dumps(data,ensure_ascii=False))
        return wave,data

    def take(self,script,key,variant,pron,position=0,*,phase=None,initial_focus=None,initial_pronunciation=None,
             fresh_seed=None, source_example=None):
        file=take_path(self.folder,script,key,variant,pron.lexicon);report=file.with_suffix('.json')
        # A split moves later phrases forward. Joining two groups moves them back
        # one slot. All cache candidates still bind the voice, text, key, speed and lexicon.
        source = file
        if not (source.is_file() and report.is_file()):
            offsets = [*range(-1, -position - 1, -1), 1]
            for offset in offsets:
                previous = take_path(self.folder, script, key, variant + 1000 * offset, pron.lexicon)
                if previous.is_file() and previous.with_suffix('.json').is_file():
                    source = previous
                    break
        previous_seed=None
        # A restored FLAC can pass in isolation yet have failed in the mastered
        # lesson. Read its recorded outcome before using even a valid raw cache.
        for digest, tried_seed, issue in previous_master_failures(self.folder,key,script):
            self.rejected_master_takes[digest] = issue
            previous_seed = max(previous_seed or 0, tried_seed)
        saved_report = source.with_suffix('.json')
        if source.is_file() and saved_report.is_file():
            data=json.loads(saved_report.read_text());wave,sr=sf.read(source,dtype='float32')
            if sr==24000 and hashlib.sha256(source.read_bytes()).hexdigest()==data['sha256']:
                if data['sha256'] in self.rejected_master_takes:
                    save_master_failure(source, data, key, script, self.rejected_master_takes[data['sha256']])
                    previous_seed=max(previous_seed or 0,data['seed'])
                elif fresh_seed is not None:
                    # A targeted new take keeps the prior wave and its evidence for recovery.
                    keep_alternate(self.folder, file.stem, data, source.read_bytes())
                    previous_seed = max(previous_seed or 0, data['seed'])
                elif (data.get('policy') == POLICY and data.get('word_policy') == WORD_POLICY
                      and tuple(words(script)) != PURY_SENTENCE
                      and tuple(words(script)) not in aiden_aniline.PHRASES
                      and tuple(words(script)) != aiden_cinchona.PHRASE
                      and tuple(words(script)) != aiden_pullar.PHRASE
                      and tuple(words(script)) != aiden_sms.CLAUSE
                      and tuple(words(script)) not in (aiden_stepwells.PHRASE, aiden_stepwells.PATRON,
                                                       aiden_stepwells.RANI, aiden_stepwells.QUEEN)
                      and tuple(words(script)) != aiden_ollantaytambo.PHRASE
                      and tuple(words(script)) not in aiden_lostcity_places.PHRASES
                      and tuple(words(script)) not in aiden_pachacuti.PHRASES
                      and tuple(words(script)) not in aiden_kandy_nannie.PHRASES
                      and tuple(words(script)) not in aiden_pagoda.PHRASES
                      and tuple(words(script)) != aiden_tourism_names.MEIS
                      and tuple(words(script)) != aiden_tidal_names.EU_RESEARCH
                      and aiden_printed_names.target(words(script)) is None
                      and not any(s in script.casefold() for s in ('taro seedlings', 're-create those early voyages'))
                      and not script.casefold().startswith(CHECKED_INFLECTIONS)
                      and 'vosges' not in words(script)
                      and not any(span in script.casefold() for span in RECHECKED_SPANS)
                      and words(script) not in (['quercus','suber'], ['the','ancient','craftsmen'])
                      and not {'llewyn','aleut','zappaterra','sevres','amagoalik','henri','kuhl','clemmons','willeke'}.intersection(words(script))
                      and words(script) != ['giel', 'ton']
                      and not salmon_phrase(words(script)) and words(script) != ['cod','sole','perch','and','pollock']
                      and words(script)[:3] != ['the','team','theorizes']
                      and words(script)[-2:] not in (['norm','referenced'], ['says','vandam'], ['percent','longer'])
                      and not cited_phrase(words(script))
                      and tuple(words(script)) not in HOFMANN_CONTEXTS
                      and tuple(words(script)) not in aiden_le_gentil.POSITIONS.values()
                      and tuple(words(script)) != aiden_encke.PHRASE
                      and tuple(words(script)) != aiden_shamay.PHRASE and 'declerck' not in words(script)
                      and not {'perkin','perkins','shenggen','janzen','hawley','ganzfeld','diels','dielss','dene','makete','monbusho','aleyska','ceylonese','fusee','decans','ynde','qaujimajatuqangit','sobchack','dreu','heyerdahl','butterley','dowman','sommerkorn','floris','floriss',aiden_cork_taint.TERM,aiden_turkish.ORAL}.intersection(words(script))):
                    return wave,data
                else:
                    try:
                        assess(soxr.resample(wave,sr,16000),script)
                    except ValueError:
                        previous_seed=max(previous_seed or 0,data['seed'])
                    else:
                        data['policy']=POLICY
                        data['word_policy']=WORD_POLICY
                        saved_report.write_text(json.dumps(data,ensure_ascii=False))
                        return wave,data
        number=int(key.split(':')[1]);seed=24830+number+variant*173
        if previous_seed is not None:
            seed=previous_seed+5*997
        candidates = []
        diagnostic_slots = list(diagnostic_reports(report))
        for candidate in diagnostic_slots:
            failed_seed = rejected_seed(candidate, key, script)
            if failed_seed is not None:
                candidates.append((failed_seed, candidate))
                seed = max(seed, failed_seed + 997)
        if fresh_seed is not None:
            seed = max(seed, fresh_seed)
        if phase not in ('resume', 'reference') and fresh_seed is None:
            for stem in dict.fromkeys([source.stem, file.stem, *(slot.stem for slot in diagnostic_slots)]):
                for alternate in sorted((self.folder / 'alternates' / stem).glob('*.json')):
                    if (key, script, alternate.stem) in self.checked_alternates:
                        continue
                    data = json.loads(alternate.read_bytes())
                    if data['sha256'] != alternate.stem or type(data.get('seed')) is not int:
                        continue
                    if data.get('accepted') is False:
                        if data.get('key') != key or data.get('printed') != script:
                            continue
                    elif data.get('policy') != POLICY:
                        continue
                    self.checked_alternates.add((key, script, alternate.stem))
                    checked = self.recheck_diagnostic(file, report, script, data['seed'], alternate)
                    if checked is not None:
                        print(f'{key}: verified another archived take of the same phrase ({alternate.stem[:12]})', flush=True)
                        return checked
            for failed_seed, candidate in sorted(candidates, reverse=True):
                checked=self.recheck_diagnostic(file,report,script,failed_seed,candidate)
                if checked is not None:return checked
        last_return = json.loads(max(candidates)[1].read_bytes()) if candidates else {}
        previous_transcript = last_return.get('transcript')
        if phase == 'restore' and last_return:
            # The archive has just been rechecked. Let other phrases supply a real
            # pronunciation example before generating more takes of this one.
            raise UnverifiedTake(key, position, last_return['issue'], previous_transcript)
        focus = reread_focus(script, previous_transcript)
        focus = focus or initial_focus
        spoken=script
        spellings=()
        phrase = tuple(words(script))
        turkish_example = aiden_turkish.example_spelling(script)
        wagner_bachia = key == 'C10T4P3:34' and phrase == aiden_evolution_names.WAGNER_BACHIA
        reviewed_name = {
            aiden_printed_names.EFATE_PHRASE: 'Efate',
            aiden_printed_names.EFATE_INTRO: 'Efate',
            aiden_printed_names.HANSHIN_PHRASE: 'Hanshin',
            aiden_printed_names.EPRI_PHRASE: 'EPRI',
            aiden_le_gentil.INTRO: 'Le Gentil',
            aiden_le_gentil.SIGHTING: 'Le Gentil',
            aiden_encke.PHRASE: 'Johann Franz Encke',
            ('on','a','recent','trip','to','the','cairngorm','mountains'): 'Cairngorm',
        }.get(phrase)
        if phrase in aiden_printed_names.EPRI_OTHER:
            reviewed_name = 'EPRI'
        if 'puerto villamil' in script.casefold():
            reviewed_name = 'Puerto Villamil'
        if key == 'C12T2P2:6' and 'ollantaytambo' in phrase:
            reviewed_name = 'Ollantaytambo'
        if key == 'C12T2P2:3' and phrase == tuple(words('His goal was to locate the remains of a city called Vitcos')):
            reviewed_name = 'Vitcos'
        if key == 'C12T2P2:4' and phrase == tuple(words("and Bingham's plan was to descend from this plateau along the valley of the Urubamba river")):
            reviewed_name = 'Urubamba'
        if key == 'C7T3P1:39' and phrase[:3] == ('ryabko','and','reznikova'):
            reviewed_name = 'Ryabko and Reznikova'
        if 'wemelsfelder' in words(script):
            reviewed_name = 'Wemelsfelder'
        if key == 'C10T2P2:27' and phrase == ('elshout', 'nineteen', 'ninety', 'five'):
            reviewed_name = 'Elshout'
        if key == 'C10T2P2:33' and phrase == ('in', 'boekaerts'):
            reviewed_name = 'Boekaerts'
        if key == 'C13T1P2:6' and phrase == ('peter','toohey','at','the','university','of','calgary'):
            reviewed_name = 'Toohey'
        if key == 'C13T1P2:43' and phrase == ('goetzs','group','has','one','suggestion'):
            reviewed_name = "Goetz's"
        if key == 'C6T2P3:19' and phrase == aiden_numeration.PHRASE:
            reviewed_name = 'tachund'
        if key == 'C13T2P2:19' and phrase == aiden_shamay.PHRASE:
            reviewed_name = 'Shamay-Tsoory'
        if phrase in aiden_tidal_names.TIDAL_READINGS:
            reviewed_name, spellings, initial_pronunciation = aiden_tidal_names.TIDAL_READINGS[phrase]
        elif phrase == aiden_tourism_names.MEIS:
            reviewed_name = 'Meis'
            spellings = aiden_tourism_names.RENDERINGS * 2
            initial_pronunciation = aiden_tourism_names.HINT
        elif key == 'C10T4P3:6' and phrase == aiden_evolution_names.ATAVUS_LATIN:
            reviewed_name = 'atavus'
            spellings = ('AH-tah-wuss',) * 5
            initial_pronunciation = aiden_evolution_names.ATAVUS_CUE
        elif key == 'C9T3P2:16' and phrase == aiden_tidal_names.EU_RESEARCH:
            reviewed_name = 'EU'
            spellings = aiden_tidal_names.EU_RENDERINGS
            initial_pronunciation = aiden_tidal_names.EU_CUE
        elif key == 'W18T1A1:10' and 'thais' in phrase:
            reviewed_name = 'Thais'
            spellings = ('ties',) * 5
            initial_pronunciation = 'Use the ordinary English plural Thais, rhyming with eyes. Finish on a voiced z.'
        elif key == 'W18T4A1:3' and 'metals' in phrase:
            focus = 'metals'
            initial_pronunciation = ('The materials are metals. Stress the first syllable as in met; '
                                     'release its voiceless t clearly into the unstressed second syllable. End in lz.')
            spellings = ('metals', 'met-uhls', 'MET-uhls', 'met-əlz', 'metals')
        elif key == 'W11T2A2:8' and 'fining' in phrase:
            focus = 'Fining residents'
            initial_pronunciation = ('Fining means charging a fine. Move directly from the vowel of fine '
                                     'to the n of the second syllable, with no d sound. Finish residents with nts.')
            spellings = ('Fining', 'fine-ing', 'FINE-ing', 'fye-ning', 'Fining')
        elif key == 'W18T4A1:3' and 'fell' in phrase:
            focus = 'fell'
            initial_pronunciation = 'Fell is the past tense of fall. Use the vowel in bell.'
        elif key == 'W16T1A2:10' and 'dated' in phrase:
            focus = 'dated'
            initial_pronunciation = 'These drawings carry a date. Say dated in two syllables, finishing the second with a d before drawings.'
            spellings = ('dated', 'DATED', 'day-tid', 'DATED', 'dated')
        elif key == 'W17T3A1:6' and 'halved' in phrase:
            focus = 'halved'
            initial_pronunciation = 'The shares were halved. Say halved in one syllable with a silent l. Clearly finish the voiced v with a final d.'
            spellings = ('halved', 'HALVED', 'havd', 'HALVED', 'halved')
        elif reviewed_name:
            # The master can return this group after preflight has finished.
            # Every new take, including a first probe, needs the reviewed cue.
            from aiden_preflight import saved_readings
            readings = saved_readings()
            spellings = tuple(readings['retry_spellings'][reviewed_name])
            initial_pronunciation = initial_pronunciation or readings['reviewed_phrases'][reviewed_name]
        elif wagner_bachia:
            initial_pronunciation = aiden_evolution_names.WAGNER_BACHIA_CUE
        elif words(script)==['reed','adds']:
            spellings=('Reed adds','Reed ADDS','Reid adds','Reed adze','Reed adds')
        elif words(script)==['quercus','suber']:
            spellings=aiden_cork_oak.RENDERINGS
        elif aiden_cork_taint.TERM in words(script):
            spellings=aiden_cork_taint.RENDERINGS
        elif 'ceylonese' in words(script):
            spellings=aiden_ceylonese.RENDERINGS
        elif 'fusee' in words(script):
            spellings=('fusee','fuzee','fyoo-ZEE','fusee','fyoo-zee')
        elif 'with modeled birds' in script.casefold():
            # The same narrator gave a clear reading of "modelled on" in C11T1P3.
            # Only the synthesis input varies. Each take is checked against the printed sentence.
            spellings=('modeled', 'modelled', 'MODELLED', "model'd", 'MAH-duhld')
        elif 'decans' in words(script):
            spellings=aiden_decans.RENDERINGS
        elif words(script)[-3:] == ['notes','of','ynde']:
            spellings=aiden_india.RENDERINGS
        elif words(script)[:3] == ['researched','the','chemistry']:
            spellings=('researched', 'RESEARCHED', 'researched', 'RESEARCHED', 'researched')
        elif words(script)[:3] == ['the','team','theorizes']:
            spellings=('The team theorizes','The TEAM theorizes','THE TEAM theorizes','The team theorizes','The TEAM theorizes')
        elif 'vosges' in words(script) and 'harz' in words(script):
            spellings=('Harz','Harts','HARTS','hearts','Harz')
        elif words(script) == ['gharib', 'realized']:
            spellings=('Gharib', 'guh-REEB', 'gah-REEB', 'gha-REEB', 'Gharib')
        elif words(script) == ['as', 'alison', 'carnwath']:
            spellings=('Alison Carnwath', 'Alison CARNWATH', 'ALISON Carnwath', 'Alison Carnwath', 'Alison Carnwath')
        elif 'the expense of energy' in script.casefold():
            spellings=('expense of energy','expense OF energy','expense of energy','EXPENSE of energy','expense of energy')
        elif 'the two thousand eight crash' in script.casefold():
            spellings=('two thousand eight','two thousand EIGHT','2008','two thousand eight','two thousand EIGHT')
        elif 'road hauliers and railways' in script.casefold():
            spellings=('hauliers','HAUL-ee-erz','hauliers','hall-ee-erz','hauliers')
        elif 're-evolved toes from toeless' in script.casefold():
            spellings=('re-evolved toes from toeless', 're-evolved toes from toe-less',
                       'reevolved toes from toe-less', 're-evolved TOES from toe-less',
                       'REE-evolved toes from toe-less')
        elif words(script) == ['sockeye','or','red']:
            spellings=('sockeye','sock-eye','SOCK-eye','sock eye','sockeye')
        elif words(script)[:3] == ['pump','through','alaska']:
            spellings=('pump through Alaska','PUMP through Alaska','Pump through Alaska','PUMP through Alaska','pump through Alaska')
        elif 'norm-referenced' in script.casefold():
            spellings=('norm-referenced','norm referenced','norm REH-fuh-renst','norm-referenced','norm REH-frenst')
        elif 'llewyn' in words(script):
            spellings=LLEWYN_READINGS
        elif 'willeke' in words(script):
            spellings=('Willeke Wendrich', 'Villeka Vendrik', 'VIL-uh-kuh VEN-drick', 'Villika Vendrick', 'Villeke Vendrik')
        elif 'autoganzfeld' in words(script):
            spellings=('autoganzfeld', 'auto-ganzfeld', 'auto ganzfeld', 'auto-GANZfeld', 'autoganzfeld')
        elif 'sevres' in words(script):
            spellings=('Ecole Normale Superieure for girls in Sevres',
                       'École Normale Supérieure for girls in Sèvres',
                       'École normale supérieure for girls in Sevra',
                       'École normale supérieure for girls in Sèvra',
                       'École normale supérieure for girls IN Sèvres',
                       'ay-KOL nor-MAL sü-pé-ryœur for girls IN Sevra')
        elif 'pithecanthropus' in words(script):
            spellings=('Pithecanthropus erectus','Pith-ih-KAN-thruh-puhs ih-REK-tuhs',
                       'Pithecanthropus erectus','Pith-uh-KAN-thruh-pus ih-REK-tus','Pithecanthropus erectus')
        elif 'qaujimajatuqangit' in words(script):
            spellings=aiden_inuktitut.RENDERINGS
        elif 'sobchack' in words(script):
            spellings=aiden_sobchack.RENDERINGS
        elif re.search(r'\bDe Dreu\b',script,re.I):
            spellings=aiden_de_dreu.RENDERINGS
        elif words(script)==['shenggen','fan']:
            spellings=('Shenggen Fan','Sheng-gen Fan','Sheng-gun Fan','Shung-gen Fan','Shenggen Fan')
        elif words(script)[:3]==['deane','dived','down']:
            spellings=('Deane dived down','Dean DIVED down','Deane DIVED down','Dean dived down','Deane dived down')
        elif words(script)[:3]==['approached','the','helicopters']:
            spellings=('approached','APPROACHED','approached','Approached','APPROACHED')
        elif "petrie and singh's team" in script.casefold():
            # CMUdict gives Petry and Petrie the same phones, and Sing's
            # the same possessive as Singh's. Keep the conjunction independent.
            spellings=("Petrie and Singh's", "Petry AND Singh's", "Petrie AND Sing's",
                       "Petree and Sing's", "Petry and Singh's")
        elif place := next((rule for name,rule in PLACE_READINGS.items() if re.search(r'\b'+name+r'\b',script,re.I)), None):
            spellings = place[0]
        elif 'Isle of Eigg' in script:
            spellings=('Isle of Eigg','Isle of Egg','Isle of egg','Isle of Egg','Isle of EGG')
        elif words(script)[:2]==['forested','hills']:
            spellings=('forested hills','Forested hills','FORESTED hills','Forested hills','forested hills')
        elif words(script) == ['dowman','was','determined']:
            spellings=('Dowman','Dow Man','Dowman','Dow-man','Dowman')
        elif 'sommerkorn' in words(script):
            spellings=('Sommerkorn','Zommerkorn','Sommerkorn','Zommer-korn','Sommerkorn')
        elif {'floris','floriss'}.intersection(words(script)):
            spellings=('Floris','Floor-iss','Floris','FLOOR-iss','Floris')
        elif words(script) == ['thor', 'heyerdahl']:
            spellings=aiden_heyerdahl.RENDERINGS
        elif cited_phrase(words(script)):
            spellings=('Macfarlane','McFarlane','Macfarlane','McFarlane','Macfarlane')
        elif script.casefold() == 'an archtophilist collects teddy bears,':
            spellings=('archtophilist','arctophilist','ark-TOF-ih-list','ark-toff-ill-ist','arctophilist')
        elif 'by anthony synott' in script.casefold():
            # Both Synnott and Sinnott are S IH1 N AH0 T in CMUdict.
            # The original spelling remains in the lesson and all listening checks.
            spellings=('Synott','Sinnott','Sinnett','Sin-uht','Sinnutt')
        elif script.casefold().startswith('pepperell and his'):
            spellings=('Pepperell','Pepperell','Pepper-ell','PEPPERELL','Pepperel')
        elif turkish_example:
            spellings=aiden_turkish.RENDERINGS
        attempts = deque(maxlen=REVIEW_TAKES)
        limit = len(spellings) if spellings else 5
        # A restore may return a rejected checkpoint before it ever calls the
        # synthesizer. Only skip the first rendering if this worker actually tried it.
        probe_key = (key, variant, script)
        first = 1 if phase == 'resume' and probe_key in self.probed_phrases else 0
        stop = 1 if phase in ('probe', 'restore', 'reference') else limit
        previous_issue = last_return.get('issue', '')
        rehearsal = None
        if turkish_example and key == 'C11T4P3:22' and position == 0 and phase in ('resume', 'repair') and last_return:
            rehearsal = aiden_turkish.rehearse_word(self.folder, seed,
                lambda form, s, lang: self.render(form, s, pron, practice_language=lang))
            self.snapshots.after_sentence()
        guided_seeds = set()
        for attempt in range(first, stop):
            # A resumed probe has already stored its seed in the rejected takes.
            # Continue with the next spelling and next unused seed.
            take_seed = seed + (attempt - first) * 997
            if wagner_bachia:
                spoken = re.sub(r'\bGunter Wagner\b', 'Günter Vahgner', script, flags=re.I)
                spoken = re.sub(r'\bBachia\b', 'Bah-kee-uh', spoken, flags=re.I)
            elif turkish_example:
                spoken = re.sub(re.escape(turkish_example), spellings[attempt], script, flags=re.I)
            elif reviewed_name:
                pattern = re.escape(reviewed_name).replace("'", "['’]")
                spoken = re.sub(r'\b'+pattern+r'\b', spellings[attempt], script, flags=re.I)
            elif spellings and attempt:
                # Preserve all surrounding printed words, even in a long phrase.
                spoken=re.sub(re.escape(spellings[0]),spellings[attempt],script,flags=re.I)
                paired = {'Na-Dene': 'Aleut', 'Na-Denes': 'Aleut',
                          'Proganochelys': 'Palaeochersis', 'Vernooij': 'Beukeboom'}.get(spellings[0])
                if paired:
                    spoken = re.sub(r'\b' + re.escape(paired) + r'\b', PLACE_READINGS[paired][0][attempt],
                                    spoken, flags=re.I)
                elif spellings[0] == 'Harz':
                    # Both names occur in this one phrase. The latest "Harts"
                    # takes retained the spurious second syllable of Vosges.
                    vosges = ('Vosges', 'Vohzh', 'Vozh', 'VOHZH', 'Vosges')
                    spoken=re.sub(r'\bVosges\b', vosges[attempt], spoken, flags=re.I)
            elif attempt in (1,3) and re.search(r'\bHalley\b',script,re.I):
                # CMUdict transcribes Halley and Hally identically. Verify the result against the paper.
                spoken=re.sub(r'\bHalley\b','Hally',script,flags=re.I)
            rendered_text=spoken
            pronunciation_cue = initial_pronunciation
            if reviewed_name == 'EPRI' and 'Incomplete or different pronunciation of epri: ' in previous_issue:
                phones = previous_issue.rsplit(': ', 1)[-1].split()
                if phones[:1] == ['AH']:
                    pronunciation_cue = (pronunciation_cue or '') + (
                        ' Open on the stressed vowel of the word app, as in a phone app.'
                        ' Keep that first syllable strong.')
                elif phones[1:2] == ['B']:
                    pronunciation_cue = (pronunciation_cue or '') + (
                        ' Release the silent lip closure of the p in app into ree.'
                        ' Start voicing again on the r.')
            if phase and previous_transcript:
                from aiden_preflight import dictionary_contrast, retry_text
                correction = dictionary_contrast(script, previous_transcript, pron.lexicon)
                pronunciation_cue = ' '.join(c for c in (pronunciation_cue, correction) if c) or None
                if not spellings and spoken == script:
                    rendered_text = retry_text(script, previous_transcript, pron.lexicon, attempt)
                if attempt % 2 and rendered_text.rstrip().endswith((',', ';', ':', '—')):
                    # These takes are recorded independently. A closing period gives
                    # the model an endpoint; the original group and pause stay in the master.
                    rendered_text = rendered_text.rstrip()[:-1].rstrip() + '.'
                context = self.retry_context.get((key, script))
                if context:
                    pronunciation_cue = ' '.join(part for part in (pronunciation_cue, context) if part)
            if key == 'C10T1P1:29' and phrase == aiden_stepwells.PATRON and source_example is None:
                rendered_text = aiden_stepwells.patron_reading(script, attempt)
            spoken_lead = source_example and source_example.get('mode') == aiden_recorded_reference.GIVEN_NAME_MODE
            printed_lead = source_example and 'printed_lead' in source_example
            recycling_lead = key == 'W11T2A2:8' and phrase == aiden_fining.PHRASE
            cue_edit = None
            if recycling_lead:
                rendered_text = aiden_fining.LEAD + ' ' + rendered_text.rstrip(' —,;:.') + '.'
                wav = self.render(rendered_text, take_seed, pron, pronunciation_cue=(
                    'Say the complete first sentence, then pause for a full beat. '
                    'Read the second sentence in the same voice. Fining means imposing a fine. '
                    'Link fine directly to ing without a d; say the plural residents clearly.'))
            elif printed_lead:
                rendered_text = aiden_stepwells.patron_in_context(source_example, script)
                if source_example.get('seed') is not None:
                    take_seed = source_example['seed']
                wav = self.render(rendered_text, take_seed, pron, recorded_example=source_example)
            elif spoken_lead:
                import aiden_goetz

                if key != 'C13T1P2:43' or phrase != aiden_goetz.PHRASE or source_example['source_text'] != 'Thomas':
                    raise ValueError('The spoken name cue belongs only to the checked Goetz sentence')
                aiden_recorded_reference.reference_wave(source_example)
                take_seed = source_example['seed']
                lead = source_example['lead']
                rendered_text = lead + ' ' + source_example['spoken_form'] + script[len(source_example['term']):]
                print(f'{key}: reading the target after the spoken cue {lead!r} with seed {take_seed}', flush=True)
                wav = self.render(rendered_text, take_seed, pron, recorded_example=source_example if lead.endswith('.') else None)
            elif source_example and source_example.get('mode') in (
                    aiden_recorded_reference.MODE, aiden_recorded_reference.PHONETIC_MODE,
                    aiden_recorded_reference.SOURCE_TEXT_MODE, aiden_recorded_reference.CLIP_MODE):
                if source_example.get('seed') is not None:
                    take_seed = source_example['seed']
                term = re.escape(source_example['term'])
                rendered_text = re.sub(r'(?<!\w)'+term+r'(?!\w)', lambda _: source_example['spoken_form'],
                                       script, count=1, flags=re.I)
                guide_digest = source_example.get('clip_sha256', source_example['sha256'])
                print(f"{key}: recording {source_example['spoken_form']!r} with the reference from "
                      f"{source_example['key']} ({source_example['mode']}, {guide_digest[:12]}, seed {take_seed})", flush=True)
                wav = self.render(rendered_text, take_seed, pron, recorded_example=source_example)
            elif source_example and source_example.get('mode') == 'original-direction':
                # Start from the approved voice direction and the seed of a checked
                # reading of the name. Synthesize and assess the whole printed target.
                take_seed = source_example['seed']
                rendered_text = script
                wav = self.render(script, take_seed, pron)
            elif source_example is not None:
                # Only the target goes to the speech input. No samples from the example are spliced in.
                term = re.escape(source_example['term'])
                rendered_text = re.sub(r'(?<!\w)' + term + r'(?!\w)',
                                       lambda _: source_example['spoken_form'], script, count=1, flags=re.I)
                guidance = (f'In this passage the same name occurs in “{source_example["quote"]}”. '
                            f'Give {source_example["term"]} the same connected pronunciation here. '
                            'Speak only the supplied passage words.')
                pronunciation_cue = ' '.join(filter(None, (pronunciation_cue, guidance)))
                wav = self.render(rendered_text, take_seed, pron, pronunciation_cue=pronunciation_cue)
            elif rehearsal is not None and attempt - first < 2:
                wav = self.render(rendered_text, take_seed, pron, turkish_reference=rehearsal[0])
                guided_seeds.add(take_seed)
            elif pronunciation_cue:
                # An instruction to repeat the printed acronym can conflict with its phonetic input.
                render_focus = None if reviewed_name in ('atavus', 'EPRI', 'Efate', 'Sizewell B', 'Campbeltown', 'Le Gentil', 'Johann Franz Encke', 'Thais') else focus
                wav=self.render(rendered_text,take_seed,pron,focus=render_focus,pronunciation_cue=pronunciation_cue)
            elif focus:
                wav=self.render(rendered_text,take_seed,pron,focus=focus)
            else:
                wav=self.render(rendered_text,take_seed,pron)
            if phase in ('probe', 'restore'):
                self.probed_phrases.add(probe_key)
            transcript,timed=recognize(wav)
            try:
                if recycling_lead:
                    parent = keep_spoken_cue(self.folder, wav, key, script, rendered_text, take_seed, transcript)
                    wav, start = aiden_fining.after_cue(wav)
                    cue_edit = dict(unabridged_flac_sha256=parent, first_retained_sample=start, rate=24000)
                    transcript, timed = recognize(wav)
                elif spoken_lead or printed_lead:
                    parent = keep_spoken_cue(self.folder, wav, key, script, rendered_text, take_seed, transcript)
                    source_example = dict(source_example, unabridged_flac_sha256=parent)
                    wav, boundary = aiden_stepwells.after_long(wav) if printed_lead else aiden_goetz.after_thomas(wav)
                    source_example['target_samples'] = boundary
                    transcript, timed = recognize(wav)
                assess(soxr.resample(wav,24000,16000),script,transcript)
                with tempfile.TemporaryDirectory(dir=self.folder) as temp:
                    candidate = Path(temp) / file.name
                    save_raw_take(candidate, wav)
                    digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
                    if digest in self.rejected_master_takes:
                        raise ValueError(self.rejected_master_takes[digest])
                    candidate.replace(file)
            except ValueError as error:
                issue=str(error)
                previous_issue = issue
                attempts.append((wav, rendered_text, take_seed, transcript, issue))
                previous_transcript = transcript
                focus = reread_focus(script,transcript)
                if attempt >= 1:
                    expected=words(script)
                    alignment=SequenceMatcher(None,expected,words(transcript),autojunk=False)
                    missing={w for op,a,b,_,_ in alignment.get_opcodes() if op in ('replace','delete')
                             for w in expected[a:b] if w in {'it','its','the','a','an','at','of','to','not'}}
                    spoken=re.sub(r'\b[a-z]+\b',lambda m:m[0].upper() if m[0] in missing else m[0],script)
                print(f'{key} rereading intact phrase: {issue}',flush=True)
                continue
            data=dict(transcript=transcript,timed=timed,seed=take_seed,sha256=digest,policy=POLICY,word_policy=WORD_POLICY)
            if cue_edit is not None:
                data['source_edit'] = cue_edit
            if take_seed in guided_seeds:
                data['rehearsal_sha256'] = rehearsal[1]
            if source_example is not None:
                data['source_example'] = source_example
            report.write_text(json.dumps(data,ensure_ascii=False))
            return sf.read(file,dtype='float32')[0],data
        # Preserve distinct attempts for comparison after a pronunciation correction.
        # Only recordings rechecked with the current rules can enter the master.
        (self.folder / 'rejected').mkdir(exist_ok=True)
        slots = list(diagnostic_reports(report))
        for old, new in reversed(list(zip(slots, slots[len(attempts):]))):
            if old.is_file() and old.with_suffix('.flac').is_file():
                old.with_suffix('.flac').replace(new.with_suffix('.flac'))
                old.replace(new)
        for target, take in zip(slots, reversed(attempts)):
            wave, rendered, take_seed, heard, reason = take
            candidate = target.with_suffix('.flac')
            save_raw_take(candidate, wave)
            evidence = dict(accepted=False, key=key, printed=script, rendered=rendered,
                            seed=take_seed, transcript=heard, issue=reason,
                            sha256=hashlib.sha256(candidate.read_bytes()).hexdigest())
            if take_seed in guided_seeds:
                evidence['rehearsal_sha256'] = rehearsal[1]
            if source_example is not None:
                evidence['source_example'] = source_example
                # Rolling slots turn over. Keep this failed cue with its actual source bytes.
                permanent = target.with_name(evidence['sha256'] + '.json')
                if not permanent.is_file():
                    permanent.with_suffix('.flac').write_bytes(candidate.read_bytes())
                    permanent.write_text(json.dumps(evidence, ensure_ascii=False))
                elif rejected_seed(permanent, key, script) is not None:
                    saved = json.loads(permanent.read_bytes())
                    other = saved.setdefault('other_source_examples', [])
                    if source_example != saved.get('source_example') and source_example not in other:
                        other.append(source_example)
                        permanent.write_text(json.dumps(saved, ensure_ascii=False))
            target.write_text(json.dumps(evidence, ensure_ascii=False))
        raise UnverifiedTake(key,position,issue,transcript)

    def save_remaining_takes(self,passage,config,pron,failure):
        first=int(failure.key.rsplit(':',1)[1])
        sentences=(text for paragraph in passage['sents'] for text in paragraph)
        failures=[str(failure)]
        for number,text in enumerate(sentences,1):
            if number<first:
                continue
            key=f'{passage["id"]}:{number}'
            read=pron.read_text(text,key)
            for index,(part,variant) in enumerate(planned_takes(read,key,config)):
                if number==first and index<=failure.position:
                    continue
                try:
                    self.take(part,key,variant,pron,index)
                except UnverifiedTake as error:
                    failures.append(str(error))
            self.snapshots.after_sentence()
        self.snapshots.after_sentence(force=True)
        print('Unverified recordings still required before mastering:',*failures,sep='\n',flush=True)

    def sentence(self,read,key,engine,pron,style,speed,settings):
        variant=round((speed/settings['speed']-1)*1000)
        plan=planned_takes(read,key,settings,variant)
        # Each pause is between whole takes. No word is cut at an ASR timestamp.
        takes=[self.take(part,key,offset,pron,i) for i,(part,offset) in enumerate(plan)]
        self.snapshots.after_sentence()
        chunks=[wave for wave,_ in takes]
        records=[data for _,data in takes]
        basis=POLICY
        self.review[key]=dict(recognized=True,method=basis,groups=len(plan),
            phrases=[dict(text=text,sha256=data['sha256'],reference=reference(soxr.resample(wave,24000,16000)))
                     for (text,_),(wave,data) in zip(plan,takes)],
            transcripts=[r['transcript'] for r in records],seeds=[r['seed'] for r in records])
        print(key,basis,len(chunks),'groups',flush=True)
        return cet.synth_sentence(read,key,engine,pron,style,speed,settings,recorded=chunks)
