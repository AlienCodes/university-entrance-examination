#!/usr/bin/env bash
set -euo pipefail
speech="$RUNNER_TEMP/speech/bin/python"
verify=/opt/ttsenv/bin/python
if [[ -x "$speech" ]]; then verify="$speech"; fi
if ! "$verify" -c 'import pocketsphinx' 2>/dev/null; then "$verify" -m pip install -q pocketsphinx==5.0.4; fi
if [[ "$IELTS_LESSON" =~ ^(C11T4P3|C12T4P2|C13T3P3)$ ]] && ! "$verify" -c 'import onnxruntime' 2>/dev/null; then
  "$verify" -m pip install -q onnxruntime==1.32.0
fi
for pass in 1 2 3; do
  if "$verify" "$TARGET/tools/aiden_before_video.py"; then exit 0; else status=$?; fi
  if [[ "$status" != 42 || "${1:-}" == --check-only || "$pass" == 3 ]]; then exit "$status"; fi
  if [[ "$pass" == 1 ]] && ! compgen -G "$IELTS_WORK/aiden-takes/*.flac" >/dev/null; then
    python "$TARGET/tools/aiden_checkpoint.py"
  fi
  if [[ ! -x "$speech" ]]; then bash .github/install-ielts-native-speech.sh; fi
  verify="$speech"
  "$speech" "$TARGET/tools/audio_lesson.py"
  touch "$IELTS_WORK/native-aac-repaired"
  python .github/check-audio-cert.py "$TARGET/audio"
  python "$TARGET/tools/aiden_profile.py" verify "$IELTS_LESSON"
done
