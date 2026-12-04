# Audio: BGM, beat grid, SFX, VO, cue sheet

Sourcing (Pixabay music and SFX, Google AI Studio voice, licence checks, provenance) follows the `browser-audio-production` skill. This file covers what turns those files into a film soundtrack.

## BGM and the beat grid

1. **Choose a track** with:
   - a steady tempo that divides the frame rate cleanly; at 30 fps, 120 BPM is ideal (1 beat = 15 frames, 1 bar = 60 frames, 2 s);
   - a clear drop or section change you can put on the first big moment;
   - one continuous section across the body of the film.

   Instrumental only under voice.
2. **Measure, don't guess:**

   ```sh
   python3 scripts/beats.py audio/bgm/track_v01.mp3 --json audio/bgm/track_v01.beats.json
   ```

   Confirm by ear: render a click on the reported beats, or look at the waveform.
3. **Choose `start_offset_s`**, the point in the track that plays at video t = 0, so the track's drop lands on a CANON shot boundary (for example the logo sting ends on the drop).
4. **Snap the edit to the grid:** move CANON's shot boundaries and big hits (reward, CTA chord) onto downbeats, and pops and text entrances onto beats. Change CANON first, then the shots.
5. **Plan the ending:** a final hit on a downbeat about 2 s before the end, then a fade (`fade_out_s`) that finishes exactly on the last frame. Cutting at a natural section change sounds best.

**Licence watch:** many free-library tracks are registered with YouTube Content ID. Using them is allowed, but an upload may get an automated claim. Record the flag and the licence-certificate link in the sidecar and in the hand-off report, or pick an unregistered track if the film is going to YouTube.

## SFX

- Keep a small, consistent palette: pop, whoosh, tap, chime, sparkle, coin, thud/bounce, cheer, plus one or two signature sounds for the subject. A close substitute is fine (car honk for a tuk-tuk, motorbike pass-by); record the substitution in the sidecar.
- **Measure each file's attack:** `file_onset_s` is the time of the first transient inside the file. The mixer subtracts it, so the hit lands exactly on its frame. Read it from `ffmpeg -af silencedetect` or from the waveform.
- Hits that repeat on beats (typing, decoration drops) get one cue per hit, not a long loop.

## VO

- Keep lines short; one line holds a bubble for 2.5–4 s. Use stable cue IDs (`VO-01`…) matching CANON's voice table.
- Use one voice per speaker across all lines. Record the model, voice and style prompt in `audio/vo/VO.md`.
- **Listen to every take** against the exact text. Regenerate wrong words or wrong tones.
- For language-learning content, flag every line for native-speaker review in the hand-off.
- Trim leading and trailing silence, or measure `file_onset_s`. Time the bubble's type-on to the line's real length.

## Cue sheet: `audio/cue-sheet.json`

Paths are relative to `audio/`. Times are on the video timeline.

```json
{
  "fps": 30, "duration_s": 60,
  "bgm": {"file": "bgm/track_v01.mp3", "start_offset_s": 4.036, "gain_db": -4, "fade_out_s": 1.5,
          "duck": {"db": -9, "pre_s": 0.15, "post_s": 0.35},
          "bpm": 120, "downbeats_s": [0, 2, 4]},
  "sfx": [{"id": "pop-1", "file": "sfx/pop-1_v01.mp3", "shot": "S01", "frame": 18, "gain_db": -8, "file_onset_s": 0.025, "note": "bubble pops"}],
  "vo":  [{"id": "VO-01", "file": "vo/VO-01_mayor_v01.wav", "shot": "S02", "frame": 150, "gain_db": 0, "file_onset_s": 0.08}]
}
```

`tools/mix.py` reads `file`, `frame`, `gain_db` and `file_onset_s` from each cue, and from the BGM entry `file`, `start_offset_s`, `gain_db`, `fade_in_s`, `fade_out_s` and `duck`. Other keys are notes for people.

Once the shots exist, re-time every cue to the frame where its visual actually happens: scrub with `tools/serve.mjs` `?f=N`, or grep the shot's `ctx.at(...)` calls. A designed cue frame and a built cue frame drift apart unless someone reconciles them.

## Mix

```sh
python3 -I tools/mix.py audio/cue-sheet.json renders/<film>-mix_v01.wav --stems renders/stems   # --lufs -14 --tp -1.5
```

- Each cue is delayed to `frame/fps − file_onset_s`. The BGM dips by `duck.db` over each VO line, which is a deterministic envelope, not a compressor.
- The buses are summed, then a two-pass loudnorm targets −14 LUFS with true peak −1.5 dBTP, leaving headroom for the AAC encode to stay ≤ −1.
- The script prints the measured result.
- Listen to the stems: VO is intelligible over the BGM; no SFX masks a VO line; nothing clips at the big hits.
- Lower a cue's `gain_db` rather than the whole bus.
