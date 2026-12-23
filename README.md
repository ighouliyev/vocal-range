# vocal-range

**What's my voice type, and how well did I hit the notes?** Send it a recording of
yourself singing (any format ffmpeg reads, even a Telegram voice message) and it
tells you your working range, the voice type that range fits best, and how close
each sustained note landed to an actual note.

```
$ ./vocal_range.py demo.wav
Recording 9.5 s, singing 8.7 s, 19 notes
Working range: A2–E4 (19 semitones), extremes A2–E4
Sounds like: bass (or baritone)
Intonation: 10.7 cents from the nearest note on average, 89% of notes within ±25 cents, clearly off (>35): 1
Most used notes: A2, C3, E3, G3, A3, C4
```

`--ru` prints the same in Russian, `--json` gives machine-readable output. My Telegram
agent runs it on singing voice messages and replies with the result.

## How it works

1. ffmpeg converts the audio to 16 kHz mono.
2. [Praat](https://www.fon.hum.uva.nl/praat/) (via `parselmouth`) tracks pitch with
   autocorrelation, 65–1100 Hz. Octave jumps are penalised, so the track doesn't flip
   an octave on a breathy note.
3. **Range** is the 3rd–97th percentile of the voiced pitch, so one cracked note
   doesn't stretch it. The true extremes are printed separately.
4. The track is cut into **steady notes**: a note is a stretch of at least 150 ms
   that stays within 0.6 semitone of its median. Each note's centre is the median of
   its middle half, which ignores the scoop at the start and the release at the end.
5. **Intonation** is how far each note centre is from the nearest equal-tempered
   semitone, in cents.
6. **Voice type** is the classical range (bass E2–E4 … soprano C4–C6) that overlaps
   your working range the most.

## Honest limits

- It measures how steady and close to *some* note you were, not whether you sang
  the *right* note of the melody. That would need the score.
- Range alone doesn't decide voice type. Timbre and where your voice switches
  registers matter more. Treat the guess as a starting point, not a verdict.
- A noisy room or a backing track confuses the pitch tracker. Sing a cappella
  for best results.

## Install

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt   # + ffmpeg on PATH
.venv/bin/python vocal_range.py my-song.ogg
```

## License

MIT
