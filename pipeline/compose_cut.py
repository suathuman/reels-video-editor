#!/usr/bin/env python3
"""Raw clip + EDL -> clean.mp4 in ONE encode generation, frame- and sample-exact (2026-12-15).

Replaces the chain render_cut -> punch-in -> beautify -> audio -> grade -> room tone -> finalize. Why:
  1. SYNC BUG in that chain (measured on video8, 20 cuts, by cross-correlating every segment with the raw):
     each segment was cut at an arbitrary time, its video rounded up to a whole frame and its audio padded by
     AAC frames, so every cut added ~20-35 ms. Captions/panels, computed from the exact EDL, ran up to
     390 ms EARLY at the end; the punch-in changed scale off the cut; the last ~0.5 s of speech was lost.
     Now every range is snapped to whole 1/30 s frames (= exactly 1600 audio samples at 48 kHz), so
     EDL time == picture time == audio time for any number of cuts.
  2. QUALITY: six H.264 + six AAC generations -> one each. The punch-in crops the SOURCE resolution
     (4K/3K) instead of enlarging an already downscaled 1080p frame.
  3. SPEED: one pass, segments in parallel, static face mask instead of a per-pixel formula per frame.
  4. CRASH SAFETY: every file is written to a temp name and renamed; finished segments are keyed by their
     exact inputs and reused, so a power loss costs one segment and an EDL edit re-encodes only what changed.

Writes next to --out: edl_render.json (the snapped EDL; word timings MUST be built from it).
  $VE_PY pipeline/compose_cut.py --edl edl.json --raw clip.MOV --work <edit dir> --out clean.mp4
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hdr_lut import sdr_filter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FPS, SR = 30, 48000
SPF = SR // FPS            # 1600 samples per frame, exact
PUNCH = 1.075              # CUT-SYSTEM.md 3.2: alternate 5-10 %
EYE_LINE = 0.35
GRADES = {"none": "", "neutral_punch": "eq=contrast=1.06:brightness=0.0:saturation=1.0,curves=master='0/0 0.25/0.23 0.75/0.77 1/1'"}
VERSION = "compose-8"      # bump when the picture pipeline changes: invalidates cached segments


def ff(args: list, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-y", *map(str, args)], capture_output=True, **kw)
    if r.returncode:
        raise RuntimeError(f"ffmpeg failed ({r.returncode}): {r.stderr.decode(errors='replace')[-1500:]}")
    return r


def probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,color_transfer:stream_side_data=rotation:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    w, h = v["width"], v["height"]
    if any(abs(int(sd.get("rotation", 0))) in (90, 270) for sd in v.get("side_data_list", [])):
        w, h = h, w
    if not any(s["codec_type"] == "audio" for s in j["streams"]):
        raise SystemExit("error: the clip has no audio track — nothing to cut or caption")
    return {"w": w, "h": h, "transfer": v.get("color_transfer", ""), "dur": float(j["format"]["duration"])}


def snap(edl: dict, dur: float) -> list[dict]:
    """Whole-frame durations; the rounding error is carried so the total never drifts from the plan."""
    out, err = [], 0.0
    for r in edl["ranges"]:
        want = (r["end"] - r["start"]) * FPS + err
        n = max(2, round(want))
        # recordings often stop in the middle of the last word: keep up to 0.3 s past the file end (the last
        # picture is held, the sound padded) so that word still gets its caption
        n = min(n, int((dur + 0.3 - r["start"]) * FPS))
        err = want - n
        if abs(err) > 1:
            err = 0.0
        if n >= 2:
            out.append({**r, "end": round(r["start"] + n / FPS, 6), "frames": n})
    return out


def framings(ranges: list[dict], punch: float) -> list[float]:
    """Wide / closer, changing only where a new sentence starts. Changing it at EVERY cut (until 2026-12-16) put a visible
    jump into the middle of sentences: 7 of 21 cuts of one video, 12 of 23 of another; they sounded like two halves."""
    out, close = [], False
    for i, r in enumerate(ranges):
        if i and not r.get("inner"):
            close = not close
        out.append(punch if close else 1.0)
    return out


# ------------------------------------------------------------------ picture
LONG = 2560                # keeps the pixels a 3K/4K source has, so stage 2 can move closer (scenes.py "shots") without enlarging


def out_size(w: int, h: int) -> tuple[int, int]:
    s = min(LONG, max(1920, max(w, h))) / max(w, h)
    return 2 * round(w * s / 2), 2 * round(h * s / 2)


def mask_png(path: Path, W: int, H: int, face: dict | None, scale: float, strength: float) -> None:
    """Soft oval on the measured face, moved along with the punch-in crop."""
    cx, cy, rx, ry = 0.5, 0.42, 0.30, 0.24
    if face:
        cx, cy = face["median_cx"], face["median_cy"]
        rx, ry = min(0.45, face["median_fw"] * 0.9), min(0.4, (face["chin_p98"] - face["hair_p2"]) * 0.65)
    k = 1 / scale
    cx, cy, rx, ry = (cx - (1 - k) / 2) * scale, (cy - (1 - k) * EYE_LINE) * scale, rx * scale, ry * scale
    y, x = np.mgrid[0:H, 0:W]
    m = 255 * strength * np.exp(-4 * (((x / W - cx) / rx) ** 2 + ((y / H - cy) / ry) ** 2))
    tmp = path.with_suffix(".tmp.png")
    ff(["-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-i", "-", "-frames:v", "1", tmp], input=m.round().astype(np.uint8).tobytes())
    os.replace(tmp, path)


def light_of(raw: Path, info: dict, face: dict, work: Path, W: int, H: int, k: float, cache: Path) -> dict:
    """What a camera operator does with a lamp and a grey card (owner 2026-12-16: "make me look better without it becoming unreal"): colour cast
    measured on neutral surfaces away from the face, a soft light on the face, the background a step back. The shape of the face is never touched."""
    w, h = 270, 2 * round(270 * H / W / 2)
    ts = [info["dur"] * q for q in (0.15, 0.35, 0.55, 0.75)]
    pics = []
    for t in ts:
        r = ff(["-ss", f"{t:.2f}", "-i", raw, "-frames:v", "1", "-vf", f"scale={w}:{h}," + (sdr_filter(info["transfer"], cache) or "null") + ",format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,format=rgb24", "-f", "rawvideo", "-"])
        if len(r.stdout) == w * h * 3:
            pics.append(np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3) / 255)
    cx, cy, fw, fh = face["median_cx"], face["median_cy"], face["median_fw"], face["median_face_h"]

    def soft(w_, h_, x0, y0, rx, ry, p=2.0):
        y, x = np.mgrid[0:h_, 0:w_]
        return np.exp(-1.6 * (((x / w_ - x0) / rx) ** 2 + ((y / h_ - y0) / ry) ** 2) ** (p / 2))
    gain = np.ones(3)
    if pics:
        a = np.stack(pics)
        mx, mn = a.max(-1), a.min(-1)
        m = (a.mean(-1) > 0.42) & (a.mean(-1) < 0.93) & (mx - mn < 0.11) & (soft(w, h, cx, cy, fw * 1.1, fh * 1.2) < 0.3)[None]
        if m.mean() > 0.06:   # no neutral surface in the picture: leave the colour alone
            n = a[m].mean(0)
            gain = 1 + np.clip((n.mean() * np.array([1.025, 1, 0.975]) / n - 1) * 0.6 * k, -0.06, 0.06)
            gain /= float((gain * [0.299, 0.587, 0.114]).sum())
    subject = np.maximum(soft(W, H, cx, cy + 0.05, fw * 1.35, fh * 1.9, 4), soft(W, H, cx, 1.0, 0.62, 0.5, 4))
    out = {"gain": [round(float(x), 4) for x in gain], "k": k}
    for name, m in (("light_face", soft(W, H, cx, cy + 0.01, fw * 0.95, fh * 1.05)), ("light_back", 1 - subject)):
        p = work / f"{name}.png"
        ff(["-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-i", "-", "-frames:v", "1", p], input=(m * 255).round().astype(np.uint8).tobytes())
        out[name] = p
    return out


def measure_face(raw: Path, info: dict, work: Path, cache: Path) -> dict | None:
    hdr = sdr_filter(info["transfer"], cache)
    if hdr:   # in the flat HLG picture no face was found, so skin and light went to a guessed place
        proxy = work / "face_proxy.mp4"
        ff(["-i", raw, "-an", "-vf", f"fps=1,scale=-2:960,{hdr},format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-c:v", "libx264", "-crf", "18", proxy])
        raw = proxy
    r = subprocess.run([sys.executable, str(ROOT / "pipeline/analyze_framing.py"), str(raw), "--every", "2", "--max-samples", "40"],
                       capture_output=True, text=True)
    try:
        return json.loads(r.stdout)["face"]
    except (ValueError, KeyError):
        return None


def encode_segment(i: int, r: dict, raw: Path, info: dict, scale: float, mask: Path | None, grade: str, segdir: Path, cache: Path, light: dict | None = None) -> Path:
    W, H = out_size(info["w"], info["h"])
    vf = []
    hdr = sdr_filter(info["transfer"], cache)
    vf.append(f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop_duration=1")
    if scale > 1:
        cw, ch = 2 * int(info["w"] / scale / 2), 2 * int(info["h"] / scale / 2)
        vf.append(f"crop={cw}:{ch}:{(info['w'] - cw) // 2}:{int((info['h'] - ch) * EYE_LINE)}")
    vf.append(f"scale={W}:{H}:flags=lanczos")
    vf.append(hdr or "format=yuv420p")
    chain = "[0:v]" + ",".join(vf)
    inputs = ["-hwaccel", "videotoolbox", "-ss", f"{r['start']:.6f}", "-i", raw]
    if mask:
        inputs += ["-loop", "1", "-framerate", FPS, "-i", mask]
        # smartblur: blur flat skin, keep edges (eyes, hair). The mask luma is reused at half size for chroma.
        chain += (",split[o][b];[b]smartblur=lr=1.6:ls=0.85:lt=12:cr=1.6:cs=0.85:ct=12[bl];"
                  f"[1:v]format=gray,split=3[m0][m1][m2];[m1]scale={W // 2}:{H // 2}[mu];[m2]scale={W // 2}:{H // 2}[mv];"
                  "[m0][mu][mv]mergeplanes=0x001020:yuv420p[mask];[o][bl][mask]maskedmerge")
    if light:
        n, k = 2 if mask else 1, light["k"]
        inputs += ["-loop", "1", "-framerate", FPS, "-i", light["light_face"], "-loop", "1", "-framerate", FPS, "-i", light["light_back"]]
        r_, g_, b_ = light["gain"]
        pts = lambda ys: "'" + " ".join(f"{x}/{y:.4f}" for x, y in zip((0, 0.25, 0.5, 0.75, 1), ys)) + "'"
        # the tags of an HDR source would pick the wrong YUV matrix on the way to RGB
        chain += (f",setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,colorchannelmixer=rr={r_}:gg={g_}:bb={b_},format=gbrp,split=3[l0][l1][l2];[l1]curves=master={pts((0, .25 + .035 * k, .5 + .065 * k, .75 + .045 * k, 1))}[lf];"
                  f"[l2]curves=master={pts((0, .25 - .045 * k, .5 - .09 * k, .75 - .115 * k, 1 - .1 * k))}[lb];"
                  f"[{n}:v]format=gbrp[mf];[{n + 1}:v]format=gbrp[mb];[l0][lf][mf]maskedmerge[l3];[l3][lb][mb]maskedmerge,format=yuv420p")
    if grade:
        chain += "," + grade
    # explicit tags: the HDR source's HLG/BT.2020 tags would otherwise survive on the SDR picture (washed out on phones)
    chain += ",format=yuv420p,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[v]"
    enc = ["-c:v", "libx264", "-preset", "medium", "-crf", "15", "-g", "30", "-bf", "0", "-pix_fmt", "yuv420p",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-threads", "4"]
    st = raw.stat()
    key = hashlib.sha1(json.dumps([VERSION, str(raw), st.st_size, int(st.st_mtime), r["start"], r["frames"], chain, enc,
                                   hashlib.sha1(mask.read_bytes()).hexdigest() if mask else "",
                                   *([hashlib.sha1(light[x].read_bytes()).hexdigest() for x in ("light_face", "light_back")] if light else [])], default=str).encode()).hexdigest()[:16]
    out = segdir / f"{key}.mp4"
    if not out.exists():
        tmp = segdir / f"{key}.{os.getpid()}.tmp.mp4"
        ff([*inputs, "-filter_complex", chain, "-map", "[v]", "-an", "-frames:v", r["frames"], *enc, tmp])
        got = frames(tmp)
        if got != r["frames"]:
            raise RuntimeError(f"segment {i} at {r['start']:.2f}s: {got} frames instead of {r['frames']}")
        os.replace(tmp, out)
    return out


def frames(p: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
                        "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return int(r.stdout.strip().split(",")[0] or 0)


# ------------------------------------------------------------------ sound
def read_pcm(path: Path) -> np.ndarray:
    # aresample async+first_pts=0: a track that starts late (phones: 20-50 ms) keeps its real offset to the picture
    r = ff(["-i", path, "-vn", "-af", f"aresample={SR}:async=1:first_pts=0", "-ac", "2", "-f", "f32le", "-"])
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)


def write_wav(path: Path, a: np.ndarray) -> None:
    tmp = path.with_suffix(".tmp.wav")
    ff(["-f", "f32le", "-ar", SR, "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", tmp], input=a.astype(np.float32).tobytes())
    os.replace(tmp, path)


def cut_audio(raw: Path, ranges: list[dict], fade: float = 0.02) -> np.ndarray:
    pcm, nf = read_pcm(raw), int(fade * SR)
    ramp = np.sin(np.linspace(0, np.pi / 2, nf))[:, None]
    parts = []
    for r in ranges:
        s, n = round(r["start"] * SR), r["frames"] * SPF
        seg = pcm[s:s + n]
        seg = np.vstack([seg, np.zeros((n - len(seg), 2), np.float32)]) if len(seg) < n else seg.copy()
        seg[:nf] *= ramp
        seg[-nf:] *= ramp[::-1]
        parts.append(seg)
    return np.vstack(parts)


def lag_samples(ref: np.ndarray, x: np.ndarray, max_ms: float = 120) -> int:
    """How many samples x is late vs ref (filter latency), from the whole track."""
    a, b = ref.mean(1), x.mean(1)
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    A, B = np.fft.rfft(a, n), np.fft.rfft(b, n)
    X = B * np.conj(A)
    c = np.fft.irfft(X / (np.abs(X) + 1e-9), n)     # PHAT: sharp peak, insensitive to EQ/compression
    m = int(max_ms * SR / 1000)
    c = np.r_[c[-m:], c[:m + 1]]
    return int(np.argmax(c)) - m


def fit(x: np.ndarray, lag: int, n: int) -> np.ndarray:
    x = x[lag:] if lag > 0 else np.vstack([np.zeros((-lag, 2), np.float32), x])
    return x[:n] if len(x) >= n else np.vstack([x, np.zeros((n - len(x), 2), np.float32)])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edl", required=True, type=Path)
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--beautify", type=float, default=0.3)
    ap.add_argument("--grade", default="neutral_punch", choices=list(GRADES))
    ap.add_argument("--room-tone-min-cuts", type=int, default=12)
    ap.add_argument("--punch", type=float, default=1.0, help=f"alternate framing baked into the cut ({PUNCH} for the classic split screen); 1 = stage 2 moves the camera")
    ap.add_argument("--light", type=float, default=0.9, help="colour cast, light on the face, darker background; 0 = off, 1 = full")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    a.edl, a.raw, a.work, a.out = (p.expanduser().resolve() for p in (a.edl, a.raw, a.work, a.out))
    t0 = time.time()
    edl = json.loads(a.edl.read_text(encoding="utf-8"))
    info = probe(a.raw)
    ranges = snap(edl, info["dur"])
    total = sum(r["frames"] for r in ranges)
    if not total:
        raise SystemExit("error: the EDL keeps nothing")
    segdir = a.work / "segments"
    segdir.mkdir(parents=True, exist_ok=True)
    cache = Path(os.environ.get("VE_WORK", a.work)) / "cache/luts"
    W, H = out_size(info["w"], info["h"])
    print(f"compose: {len(ranges)} segments, {total / FPS:.2f}s, {info['w']}x{info['h']} -> {W}x{H}, "
          f"{'HDR ' + info['transfer'] + ' -> SDR' if sdr_filter(info['transfer'], cache) else 'SDR'}", flush=True)

    if a.punch == 1 and len(ranges) > 1:   # with a framing change at every cut the jump is hidden anyway
        try:
            import match_cuts
            ranges = match_cuts.measure(ranges, a.raw, sdr_filter(info["transfer"], cache), ff)
        except (ImportError, OSError, RuntimeError, subprocess.CalledProcessError) as e:
            print(f"compose: head jumps not measured ({e})", flush=True)

    masks: dict[float, Path | None] = {1.0: None, a.punch: None}
    light = None
    if a.beautify > 0 or a.light > 0:
        face_p = a.work / "face.json"
        if not face_p.exists():
            face_p.write_text(json.dumps(measure_face(a.raw, info, a.work, cache)))
        face = json.loads(face_p.read_text())
        print(f"compose: face {'measured' if face else 'NOT found -> centred mask'}", flush=True)
        if a.light > 0 and face and a.punch == 1:   # the masks lie still, so not together with a baked-in framing change
            light = light_of(a.raw, info, face, a.work, W, H, a.light, cache)
            print(f"compose: light {a.light}, colour gain {light['gain']}", flush=True)
        for s in masks if a.beautify > 0 else []:
            masks[s] = a.work / f"mask_{int(s * 1000)}.png"
            mask_png(masks[s], W, H, face, s, a.beautify)

    scales = framings(ranges, a.punch)
    with cf.ThreadPoolExecutor(a.workers) as ex:
        segs = list(ex.map(lambda t: encode_segment(t[0], t[1], a.raw, info, scales[t[0]], masks[scales[t[0]]], GRADES[a.grade], segdir, cache, light),
                           enumerate(ranges)))
    print(f"compose: picture done {time.time() - t0:.0f}s", flush=True)

    voice = cut_audio(a.raw, ranges)
    write_wav(a.work / "voice.wav", voice)
    mastered = a.work / "mastered.wav"
    subprocess.run([sys.executable, str(ROOT / "pipeline/enhance_audio.py"), str(a.work / "voice.wav"), "-o", str(mastered)], check=True)
    m = read_pcm(mastered)
    lag = lag_samples(voice, m)
    final = fit(m, lag, total * SPF)
    print(f"compose: voice chain latency {1000 * lag / SR:+.1f} ms -> compensated", flush=True)
    if len(ranges) - 1 >= a.room_tone_min_cuts:
        write_wav(a.work / "aligned.wav", final)
        subprocess.run([sys.executable, str(ROOT / "pipeline/add_room_tone.py"), str(a.work / "aligned.wav"), "-o", str(a.work / "toned.wav")], check=True)
        final = fit(read_pcm(a.work / "toned.wav"), 0, total * SPF)
    write_wav(a.work / "final.wav", final)

    lst = a.work / "concat.txt"
    lst.write_text("".join("file '%s'\n" % str(p).replace("'", r"'\''") for p in segs))
    tmp = a.out.with_name(a.out.stem + ".tmp.mp4")
    # -aac_tns 0: with TNS the ffmpeg encoder put spikes into this voice that are not in the source (video6: +0.9 to +2.6 dB on the true peak,
    # which stopped the unattended run); without it the encode has the peak of the wav (measured 2026-12-17)
    ff(["-f", "concat", "-safe", "0", "-i", lst, "-i", a.work / "final.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "320k", "-aac_tns", "0", "-movflags", "+faststart", tmp])
    if frames(tmp) != total:
        raise SystemExit(f"error: concatenated {frames(tmp)} frames, expected {total}")
    os.replace(tmp, a.out)
    er = a.work / "edl_render.json"
    t = er.with_suffix(".tmp")
    t.write_text(json.dumps({**edl, "ranges": ranges, "_tool": VERSION, "punch": a.punch, "light": light and {"k": a.light, "gain": light["gain"]}}, ensure_ascii=False, indent=2))
    os.replace(t, er)
    print(f"compose: wrote {a.out} in {time.time() - t0:.0f}s ({total} frames)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
