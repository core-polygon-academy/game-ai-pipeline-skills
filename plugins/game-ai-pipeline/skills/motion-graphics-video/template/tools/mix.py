#!/usr/bin/env python3
"""Mix the cue sheet into one master WAV (48 kHz stereo, loudness-normalised).

Usage: python3 -I tools/mix.py audio/cue-sheet.json renders/mix_v01.wav [--lufs -14] [--tp -1.5] [--stems DIR]

Cue sheet (paths relative to the cue sheet's folder; times on the video timeline):
  {"fps": 30, "duration_s": 60,
   "bgm": {"file": "bgm/x.mp3", "start_offset_s": 4.036, "gain_db": -4, "fade_in_s": 0, "fade_out_s": 1.5,
           "duck": {"db": -9, "pre_s": 0.15, "post_s": 0.35}},
   "sfx": [{"id": "pop", "file": "sfx/pop.mp3", "frame": 18, "gain_db": -8, "file_onset_s": 0.025}],
   "vo":  [{"id": "VO-01", "file": "vo/VO-01.wav", "frame": 150, "gain_db": 0, "file_onset_s": 0.08}]}
A cue starts at frame/fps - file_onset_s, so the file's attack lands on `frame`. BGM dips by duck.db over every
VO line (ramping pre_s before and post_s after), a deterministic envelope rather than a compressor. Two-pass loudnorm hits the integrated target; the result is re-measured and printed.
"""
import argparse, json, os, re, subprocess, sys


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"ffmpeg failed ({p.returncode}):\n{p.stderr[-3000:]}")
    return p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cues"); ap.add_argument("out")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--tp", type=float, default=-1.5, help="true-peak ceiling before AAC (AAC adds ~0.3 dB)")
    ap.add_argument("--lra", type=float, default=11.0)
    ap.add_argument("--stems", help="also write bgm/sfx/vo stems (pre-loudnorm) to this folder")
    a = ap.parse_args()

    cs = json.load(open(a.cues, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(a.cues))
    fps = cs.get("fps", 30)
    dur = cs.get("duration_s") or sys.exit("cue sheet needs duration_s")
    path = lambda f: f if os.path.isabs(f) else os.path.join(base, f)
    FMT = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"

    inputs, chains, labels = [], [], {"sfx": [], "vo": []}
    bgm = cs.get("bgm")
    n_in = 1 if bgm else 0
    vo_windows = []   # (start, end) seconds of each VO line, for the BGM dip
    if bgm:
        inputs += ["-ss", str(bgm.get("start_offset_s", 0)), "-i", path(bgm["file"])]
        fo, fi = bgm.get("fade_out_s", 1.5), bgm.get("fade_in_s", 0)
        c = f"[0:a]{FMT},atrim=0:{dur},asetpts=N/SR/TB,volume={bgm.get('gain_db', -4)}dB"
        if fi: c += f",afade=t=in:st=0:d={fi}"
        if fo: c += f",afade=t=out:st={dur - fo}:d={fo}"
        chains.append(c + "[bgm]")
    for kind in ("sfx", "vo"):
        for cue in cs.get(kind, []):
            i = n_in; n_in += 1
            inputs += ["-i", path(cue["file"])]
            t = cue["frame"] / fps - cue.get("file_onset_s", 0)
            c = f"[{i}:a]{FMT},volume={cue.get('gain_db', 0)}dB"
            c += f",atrim=start={-t},asetpts=N/SR/TB" if t < 0 else f",adelay={round(t * 1000)}:all=1"
            if kind == "vo":
                fd = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                           path(cue["file"])], capture_output=True, text=True).stdout.strip())
                vo_windows.append((max(t, 0) + cue.get("file_onset_s", 0), t + fd))
            lab = f"{kind}{len(labels[kind])}"
            chains.append(c + f"[{lab}]"); labels[kind].append(lab)

    buses = []
    for kind in ("sfx", "vo"):
        ls = labels[kind]
        if ls:
            mix = "".join(f"[{l}]" for l in ls) + (f"amix=inputs={len(ls)}:normalize=0:duration=longest" if len(ls) > 1 else "anull")
            chains.append(f"{mix},apad,atrim=0:{dur}[{kind}]"); buses.append(kind)
    if bgm and vo_windows:
        d = bgm.get("duck", {})
        db, pre, post = d.get("db", -9), d.get("pre_s", 0.15), d.get("post_s", 0.35)
        ramps = [f"clip((t-{s0 - pre:.3f})/{pre},0,1)*clip(({s1 + post:.3f}-t)/{post},0,1)" for s0, s1 in vo_windows]
        env = ramps[0]
        for r in ramps[1:]: env = f"max({env},{r})"
        chains.append(f"[bgm]volume='pow(10,{db}*({env})/20)':eval=frame[bgm]")
    if bgm: buses.insert(0, "bgm")
    if not buses: sys.exit("cue sheet has no audio")
    chains.append("".join(f"[{b}]" for b in buses) +
                  (f"amix=inputs={len(buses)}:normalize=0:duration=longest" if len(buses) > 1 else "anull") +
                  f",apad,atrim=0:{dur}[pre]")

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    pre = a.out + ".pre.wav"
    graph = ";".join(chains)
    run(["ffmpeg", "-y", "-hide_banner", *inputs, "-filter_complex", graph, "-map", "[pre]",
         "-c:a", "pcm_f32le", "-ar", "48000", pre])
    if a.stems:
        os.makedirs(a.stems, exist_ok=True)
        for b in buses:
            solo = [c for c in chains if not c.endswith("[pre]")]
            solo.append(f"[{b}]apad,atrim=0:{dur}[out]")
            for o in buses:
                if o != b: solo.append(f"[{o}]anullsink")
            run(["ffmpeg", "-y", "-hide_banner", *inputs, "-filter_complex", ";".join(solo), "-map", "[out]",
                 "-c:a", "pcm_s16le", "-ar", "48000", os.path.join(a.stems, f"{b}.wav")])

    target = f"I={a.lufs}:TP={a.tp}:LRA={a.lra}"
    err = run(["ffmpeg", "-hide_banner", "-i", pre, "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"])
    m = json.loads(re.findall(r"\{[^{}]*\}", err)[-1])
    ln = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    run(["ffmpeg", "-y", "-hide_banner", "-i", pre, "-af", f"{ln},aresample=48000,apad,atrim=0:{dur}",
         "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", a.out])
    os.remove(pre)

    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.out, "-af", "ebur128=peak=true", "-f", "null", "-"])
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1]
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)[-1]
    print(f"mixed {len(labels['sfx'])} sfx + {len(labels['vo'])} vo{' + bgm' if bgm else ''} → {a.out}: "
          f"{dur}s, integrated {I} LUFS, true peak {tp} dBTP")


if __name__ == "__main__":
    main()
