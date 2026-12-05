"""Spoken-only corrections for the teacher. Keep the printed script intact."""
import re

# In 这几个词一加 the adverbial 一 precedes first-tone 加 and is pronounced yì.
# Keep literal numbers (一加一), proper names and numbered items untouched.
ADD_WORDS = re.compile(r'(这几个词|这几个字|这个词|这些词)(?:[，、]?[ \t]*)一加')

NECESSITY = re.compile(r'续写得从|(?:我们|咱们|你|我)得(?:从|把|先|想|看|说|写|交代|回答)|还得你往下写')

def pronunciation_targets(text):
    targets = [{'text': m.group(), 'character': '得', 'pinyin': 'děi', 'tone': 3} for m in NECESSITY.finditer(text)]
    targets.extend({'text': m.group(), 'character': '一', 'pinyin': 'yì', 'tone': 4} for m in ADD_WORDS.finditer(text))
    return targets

def teaching_tones(text):
    # Give the voice an explicit subject for modal 得; the written version stays verbatim.
    text = text.replace('续写得从这个难处往下讲', '续写，我们得从这个难处往下讲')
    return ADD_WORDS.sub(r'\1意加', text)

def take_text(text):
    spoken = teaching_tones(text)
    targets = pronunciation_targets(text)
    if not targets:
        return text
    return text + '\nspoken: ' + spoken + '\ntones: ' + ' '.join(item['pinyin'] for item in targets)
