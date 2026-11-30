#!/usr/bin/env bash
set -euo pipefail
interpreter="${1:?expected the Python interpreter used for this check}"
if [[ -s tools/tts/models/ielts-phoneme-ctc/model_int8.onnx || -s tools/tts/models/ielts-turkish-ctc/model_int8.onnx ]]; then
  if ! "$interpreter" -c 'import onnxruntime' 2>/dev/null; then
    "$interpreter" -m pip install -q onnxruntime==1.32.0
    "$interpreter" -c 'import onnxruntime'
  fi
fi
