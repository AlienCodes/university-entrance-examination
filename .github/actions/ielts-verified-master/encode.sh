#!/usr/bin/env bash
if [[ -n "${IELTS_WORK:-}" ]]; then exec > >(tee "$IELTS_WORK/native-video.log") 2>&1; fi
set -euo pipefail
/opt/ttsenv/bin/python "$TARGET/tools/series_render.py" align
export IELTS_SYSTEM_FFMPEG="$(command -v ffmpeg)"
if [[ "${IELTS_AIDEN_BATCH:-}" == 13-6 && -n "${IELTS_WORK:-}" && -s "$IELTS_WORK/native-aac-preview.json" ]]; then
  export IELTS_AAC_BEFORE_VIDEO="$IELTS_WORK/native-aac-preview.json"
fi
export PATH="$PWD/$TARGET/tools/静帧编码:$PATH"
/opt/ttsenv/bin/python "$TARGET/tools/pilot_video.py" video
mkdir -p "$RUNNER_TEMP/out"
files=("$TARGET"/最终视频/*.mp4)
test "${#files[@]}" -eq 1
/opt/ttsenv/bin/python "$TARGET/tools/check_ending.py" "${files[0]}" "$RUNNER_TEMP/out/ending.json"
if [[ "${IELTS_NARRATOR:-}" == Aiden ]]; then
  /opt/ttsenv/bin/python -m pip install -q pocketsphinx==5.0.4
  case "$IELTS_LESSON" in
    C11T4P3|C12T4P2|C13T3P3) /opt/ttsenv/bin/python -m pip install -q onnxruntime==1.32.0 ;;
  esac
  /opt/ttsenv/bin/python "$TARGET/tools/aiden_encoded_audio.py" "${files[0]}" "$RUNNER_TEMP/out/phrase-playback.json"
  if [[ -n "${IELTS_AAC_BEFORE_VIDEO:-}" ]]; then
    /opt/ttsenv/bin/python "$TARGET/tools/aiden_before_video.py" --verify-mux "${files[0]}"
  fi
fi
