"""Lay each narration clip at its scene's start (cues.json) and add the voice to the silent video.

Run: python mix.py <silent.mp4> <narrated.mp4>
"""
import json
import pathlib
import subprocess
import sys
import wave

import numpy as np

FF = "ffmpeg"  # ffmpeg must be on the PATH
LEAD = 0.45  # the voice starts just after the caption fades in
RATE = 48000
here = pathlib.Path(__file__).parent
cues = json.loads((here / "cues.json").read_text())
silent, narrated = sys.argv[1], sys.argv[2]

clips = []
for c in cues:
    with wave.open(str(here / "voice" / f"{c['id']}.wav")) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).astype(np.float32)
    clips.append((c["at"] + LEAD, data))

total = max(at + len(d) / RATE for at, d in clips) + 2
track = np.zeros((int(total * RATE), 2), dtype=np.float32)
prev_end = 0.0
for at, d in clips:
    start = max(at, prev_end + 0.25)  # never let two lines overlap
    if start > at + 0.01:
        print(f"shifted a line by {start - at:.2f}s")
    i = int(start * RATE)
    track[i:i + len(d)] += d
    prev_end = start + len(d) / RATE

peak = np.abs(track).max()
track *= (0.89 * 32767 / peak) if peak else 1
out = here / "narration.wav"
with wave.open(str(out), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes(track.astype(np.int16).tobytes())

subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", silent, "-i", str(out),
                "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", narrated], check=True)
print("wrote", narrated, f"voice ends at {prev_end:.1f}s")
