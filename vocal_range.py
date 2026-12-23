#!/usr/bin/env python3
"""Analyse a sung recording: range, likely voice type, intonation.

Usage: vocal_range.py <audio file> [--json] [--ru]

The audio is converted with ffmpeg to 16 kHz mono WAV, pitch is tracked with
Praat (parselmouth, autocorrelation, 65-1100 Hz). Intonation is measured as
the distance of each steady note from the nearest equal-tempered semitone,
which says nothing about whether the right note of the melody was sung.
"""
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import parselmouth

NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Typical comfortable ranges (MIDI numbers), common choral/vocal pedagogy values.
VOICE_TYPES = [
    ("bass", 40, 64),           # E2-E4
    ("baritone", 45, 69),       # A2-A4
    ("tenor", 48, 72),          # C3-C5
    ("contralto", 53, 77),      # F3-F5
    ("mezzo-soprano", 57, 81),  # A3-A5
    ("soprano", 60, 84),        # C4-C6
]
RU = {"bass": "бас", "baritone": "баритон", "tenor": "тенор", "contralto": "контральто",
      "mezzo-soprano": "меццо-сопрано", "soprano": "сопрано"}


def name(midi):
    m = int(round(midi))
    return f"{NOTES[m % 12]}{m // 12 - 1}"


def hz_to_midi(f):
    return 69 + 12 * np.log2(f / 440.0)


def load(path):
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-ac", "1", "-ar", "16000", str(wav)],
                       check=True)
        return parselmouth.Sound(str(wav))


def segments(midi, dt, min_len=0.15, max_jump=0.6):
    """Split the voiced pitch track into steady notes."""
    out, cur = [], []
    for v in midi:
        if np.isnan(v) or (cur and abs(v - np.median(cur)) > max_jump):
            if len(cur) * dt >= min_len:
                out.append(cur)
            cur = [] if np.isnan(v) else [v]
        else:
            cur.append(v)
    if len(cur) * dt >= min_len:
        out.append(cur)
    return out


def analyse(path):
    snd = load(path)
    pitch = snd.to_pitch_ac(time_step=0.01, pitch_floor=65, pitch_ceiling=1100,
                            voicing_threshold=0.5, octave_jump_cost=0.6)
    f0 = pitch.selected_array["frequency"]
    f0[f0 == 0] = np.nan
    midi = hz_to_midi(f0)
    voiced = midi[~np.isnan(midi)]
    dt = pitch.time_step
    if voiced.size * dt < 2:
        return {"error": "too little singing in the recording (less than 2 s of notes)"}

    lo, hi = np.percentile(voiced, [3, 97])
    segs = segments(midi, dt)
    centres = [float(np.median(s[len(s) // 4: len(s) - len(s) // 4] or s)) for s in segs]
    cents = [abs(c - round(c)) * 100 for c in centres]
    used = Counter(name(c) for c in centres)

    fits = []
    for vt, a, b in VOICE_TYPES:
        overlap = max(0, min(hi, b) - max(lo, a))
        fits.append((overlap / max(hi - lo, 1) - 0.02 * abs((lo + hi) / 2 - (a + b) / 2), vt))
    fits.sort(reverse=True)

    return {
        "duration_s": round(snd.duration, 1),
        "sung_s": round(voiced.size * dt, 1),
        "range": [name(lo), name(hi)],
        "extremes": [name(voiced.min()), name(voiced.max())],
        "range_semitones": round(float(hi - lo)),
        "voice_type": [fits[0][1], fits[1][1]],
        "notes": len(segs),
        "cents_mean": round(float(np.mean(cents)), 1) if cents else None,
        "in_tune_pct": round(100 * float(np.mean([c <= 25 for c in cents]))) if cents else None,
        "off_notes": sum(c > 35 for c in cents),
        "top_notes": [n for n, _ in used.most_common(6)],
    }


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    r = analyse(args[0])
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    ru = "--ru" in sys.argv
    if "error" in r:
        print("слишком мало пения в записи (меньше 2 секунд с нотами)" if ru else r["error"])
        return
    vt = [RU[v] for v in r["voice_type"]] if ru else r["voice_type"]
    if ru:
        print(f"Запись {r['duration_s']} с, пение {r['sung_s']} с, нот {r['notes']}")
        print(f"Рабочий диапазон: {r['range'][0]}–{r['range'][1]} ({r['range_semitones']} полутонов), "
              f"крайние {r['extremes'][0]}–{r['extremes'][1]}")
        print(f"Похоже на: {vt[0]} (или {vt[1]})")
        if r["cents_mean"] is not None:
            print(f"Точность: в среднем {r['cents_mean']} центов от ноты, {r['in_tune_pct']}% нот в пределах "
                  f"±25 центов, заметно мимо (>35) — {r['off_notes']}")
        print("Чаще всего: " + ", ".join(r["top_notes"]))
        return
    print(f"Recording {r['duration_s']} s, singing {r['sung_s']} s, {r['notes']} notes")
    print(f"Working range: {r['range'][0]}–{r['range'][1]} ({r['range_semitones']} semitones), "
          f"extremes {r['extremes'][0]}–{r['extremes'][1]}")
    print(f"Sounds like: {vt[0]} (or {vt[1]})")
    if r["cents_mean"] is not None:
        print(f"Intonation: {r['cents_mean']} cents from the nearest note on average, {r['in_tune_pct']}% of notes "
              f"within ±25 cents, clearly off (>35): {r['off_notes']}")
    print("Most used notes: " + ", ".join(r["top_notes"]))


if __name__ == "__main__":
    main()
