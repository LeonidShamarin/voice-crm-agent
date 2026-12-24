#!/usr/bin/env bash
# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
# Downloads open Piper voices for the evaluation (230 MB) into .artifacts/voices.
set -e
unset SSLKEYLOGFILE
base=https://huggingface.co/rhasspy/piper-voices/resolve/main
mkdir -p .artifacts/voices
for v in en/en_US/l2arctic/medium/en_US-l2arctic-medium en/en_GB/vctk/medium/en_GB-vctk-medium uk/uk_UA/ukrainian_tts/medium/uk_UA-ukrainian_tts-medium; do
  for e in onnx.json onnx; do
    out=".artifacts/voices/$(basename "$v").$e"
    [ -s "$out" ] || { curl -sSfL --retry 2 -o "$out.part" "$base/$v.$e" && mv "$out.part" "$out"; }
  done
done
