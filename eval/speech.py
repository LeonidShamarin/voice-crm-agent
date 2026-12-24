# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Test phrases as 16 kHz PCM, cached as WAV.

Two sources: the voice of Windows ("windows") and open Piper voices, which run locally.
A Piper voice is written as "model:speaker", for example "en_US-l2arctic-medium:ASI".
Models are downloaded once by scripts/get_voices.sh. Audio is used for tests only: the
L2-Arctic voices have a non-commercial licence.
"""

import functools
import hashlib
import json
import os
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".artifacts"
CACHE, MODELS = ROOT / "speech", Path(os.environ.get("VOICE_MODELS", ROOT / "voices"))
L2, UK, GB = "en_US-l2arctic-medium", "uk_UA-ukrainian_tts-medium", "en_GB-vctk-medium"
# People for whom English is a second language, and two native speakers.
MIXED = {
    f"{L2}:ASI": "Hindi",
    f"{L2}:SVBI": "Hindi",
    f"{L2}:EBVS": "Spanish",
    f"{L2}:NJS": "Spanish",
    f"{L2}:YBAA": "Arabic",
    f"{L2}:ZHAA": "Arabic",
    f"{L2}:BWC": "Chinese",
    f"{L2}:LXC": "Chinese",
    f"{L2}:HKK": "Korean",
    f"{L2}:YDCK": "Korean",
    f"{L2}:HQTV": "Vietnamese",
    f"{L2}:PNV": "Vietnamese",
    f"{GB}:p239": "British",
    f"{GB}:p259": "British",
}
UKRAINIAN = {f"{UK}:{name}": "Ukrainian" for name in ("lada", "mykyta", "tetiana")}
SCRIPT = """
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, 'Sixteen', 'Mono')
$s.SetOutputToWaveFile($env:TTS_OUT, $f); $s.Speak($env:TTS_TEXT); $s.Dispose()
"""


@functools.cache
def _model(name: str):
    from piper import PiperVoice

    path = MODELS / f"{name}.onnx"
    speakers = json.loads(Path(f"{path}.json").read_text(encoding="utf-8"))["speaker_id_map"]
    return PiperVoice.load(path), speakers


def _piper(text: str, voice: str) -> bytes:
    import numpy as np
    from piper import SynthesisConfig

    name, speaker = voice.split(":")
    if name == UK:
        text = text.lower()  # this model does not know capital letters and skips them
    model, speakers = _model(name)
    config = SynthesisConfig(speaker_id=speakers[speaker])
    sound = np.concatenate([c.audio_float_array for c in model.synthesize(text, config)])
    rate = model.config.sample_rate
    # Resample through the spectrum: cutting it removes everything above 8 kHz.
    size = len(sound) * 16000 // rate
    spectrum = np.fft.rfft(sound)[: size // 2 + 1]
    sound = np.fft.irfft(spectrum, size) * size / len(sound)
    peak = max(abs(sound).max(), 1e-6)
    return (sound / peak * 0.7 * 32767).astype("<i2").tobytes()


def _windows(text: str, out: Path) -> None:
    env = {**os.environ, "TTS_OUT": str(out), "TTS_TEXT": text}
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", SCRIPT], env=env, check=True, timeout=30
    )


def speech(text: str, voice: str = "windows") -> bytes:
    """PCM 16 kHz mono of the phrase, without the silence at the end."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha256(f"{voice}|{text}".encode()).hexdigest()[:20] + ".wav")
    if not path.exists():
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        if voice == "windows":
            _windows(text, tmp)
        else:
            with wave.open(str(tmp), "wb") as w:
                w.setparams((1, 2, 16000, 0, "NONE", ""))
                w.writeframes(_piper(text, voice))
        tmp.replace(path)
    with wave.open(str(path)) as w:
        pcm = w.readframes(w.getnframes())
    while len(pcm) > 3200 and max(map(abs, memoryview(pcm[-640:]).cast("h"))) < 200:
        pcm = pcm[:-640]
    return pcm
