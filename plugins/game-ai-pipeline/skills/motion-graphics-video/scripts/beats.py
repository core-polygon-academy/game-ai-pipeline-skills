#!/usr/bin/env python3
"""Estimate BPM, beat and downbeat times of an audio file.

Usage: python3 scripts/beats.py <audio> [--json out.json] [--beats-per-bar 4]

Uses librosa beat tracking. Downbeats are estimated by picking the beat phase
(0..bpb-1) whose beats carry the most low-frequency onset energy (kick/bass on
the "one"). It is an estimate: confirm by ear against a click track or the waveform.
"""
import argparse
import json
import sys

import numpy as np
import librosa


def analyse(path, bpb=4):
    y, sr = librosa.load(path, sr=22050, mono=True)
    dur = len(y) / sr
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, units="frames")
    tempo = float(np.atleast_1d(tempo)[0])
    beat_t = librosa.frames_to_time(beats, sr=sr)
    # low-band onset strength for downbeat phase
    S = np.abs(librosa.stft(y))
    freqs = librosa.fft_frequencies(sr=sr)
    low = S[freqs < 200].sum(axis=0)
    low_on = np.maximum(0, np.diff(low, prepend=low[0]))
    scores = []
    for ph in range(bpb):
        idx = beats[ph::bpb]
        idx = idx[idx < len(low_on)]
        scores.append(float(low_on[idx].mean()) if len(idx) else 0.0)
    phase = int(np.argmax(scores))
    downbeats = beat_t[phase::bpb]
    # interval-based BPM (median beat interval) as a cross-check
    ibi = np.diff(beat_t)
    bpm_ibi = 60.0 / float(np.median(ibi)) if len(ibi) else 0.0
    return {
        "file": path,
        "duration_s": round(dur, 3),
        "bpm_librosa": round(tempo, 2),
        "bpm_median_ibi": round(bpm_ibi, 2),
        "beats_s": [round(float(t), 3) for t in beat_t],
        "downbeat_phase": phase,
        "downbeat_phase_scores": [round(s, 2) for s in scores],
        "downbeats_s": [round(float(t), 3) for t in downbeats],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--json")
    ap.add_argument("--beats-per-bar", type=int, default=4)
    a = ap.parse_args()
    r = analyse(a.audio, a.beats_per_bar)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(r, f, indent=1)
    print(f"{a.audio}: dur={r['duration_s']}s bpm={r['bpm_librosa']} (ibi {r['bpm_median_ibi']}) "
          f"first beats={r['beats_s'][:4]} downbeats={r['downbeats_s'][:6]}")


if __name__ == "__main__":
    sys.exit(main())
