# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Makes the demo video shorter: speech a little faster, silence much faster, nothing is cut out.

Usage: python scripts/shorten_video.py IN.mp4 OUT.mp4 [speech speed] [silence speed]
"""

import re
import subprocess
import sys

MARGIN = 0.3  # seconds of silence left around speech, so that the talk does not sound rushed


def silences(path: str) -> list[tuple[float, float]]:
    """Silent stretches without their margins."""
    args = ["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "silencedetect=n=-45dB:d=0.9"]
    log = subprocess.run([*args, "-f", "null", "-"], capture_output=True, text=True, timeout=120)
    log.check_returncode()
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log.stderr)]
    return [(a + MARGIN * (a > 0), b - MARGIN) for a, b in zip(starts, ends, strict=False)]


def main() -> None:
    source, out = sys.argv[1:3]
    speech, silence = [float(x) for x in (*sys.argv[3:5], "1.08", "3")[:2]]
    parts, at = [], 0.0
    for a, b in silences(source):
        parts += [(at, a, speech), (a, b, silence)]
        at = b
    parts.append((at, 1e4, speech))
    parts = [(a, b, speed) for a, b, speed in parts if b - a > 0.04]
    chains, names = [], ""
    for i, (a, b, speed) in enumerate(parts):
        cut = f"start={a:.3f}:end={b:.3f}"
        chains.append(f"[0:v]trim={cut},setpts=(PTS-STARTPTS)/{speed}[v{i}]")
        chains.append(f"[0:a]atrim={cut},asetpts=PTS-STARTPTS,atempo={speed}[a{i}]")
        names += f"[v{i}][a{i}]"
    chains.append(f"{names}concat=n={len(parts)}:v=1:a=1[v][a]")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", source, "-filter_complex", ";".join(chains),
         "-map", "[v]", "-map", "[a]", "-r", "25", "-c:v", "libx264", "-crf", "23", "-preset",
         "medium", "-pix_fmt", "yuv420p", "-threads", "4", "-c:a", "aac", "-b:a", "112k",
         "-movflags", "+faststart", out],
        check=True, timeout=400,
    )  # fmt: skip


if __name__ == "__main__":
    main()
