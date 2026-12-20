#!/usr/bin/env python3
"""render_reel.py — Stage 2 render, entirely in the $VE_WORK work area.

Why this exists: Remotion's asset server refuses symlinks (404), and copying every clean.mp4 into
remotion/public/ on the Mac disk is exactly what filled the disk before. So renders use an SSD
public dir ($VE_WORK/remotion-public) passed via --public-dir:
  - small shared assets from the repo (fonts/, shared-mockups/, sample*) are copied in (only when
    missing or changed; nothing is ever deleted there)
  - each job's clean.mp4 is HARDLINKED in (same APFS volume -> 0 extra bytes)
  - Remotion's webpack bundle + frame cache go to $TMPDIR (SSD, via ssd_env.sh)
Output: $VE_WORK/outputs/<job>.render.mp4 (raw Remotion) -> pipeline/qc_export.py -> <job>.final.mp4
(+ .qc.json), plus a symlink at
repo outputs/<job>.final.mp4 so every existing doc path still works.

Preflight (fails BEFORE a wasted render): verify_word_beats.py on panel/icon/concept/media beats,
verify_motion_quality.py on the Remotion source.

Usage:
  source pipeline/ssd_env.sh
  python3.12 pipeline/render_reel.py --job <job> [--composition SplitScreenReel] [--no-qc] [--frames 0-90]
"""
from __future__ import annotations

import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = shutil.which("python3.12") or sys.executable


def need_env() -> Path:
    w = os.environ.get("VE_WORK")
    if not w or not Path(w).is_dir():
        sys.exit("run `source pipeline/ssd_env.sh` first (work drive must be mounted)")
    return Path(w)


def sync_shared(src: Path, dst: Path) -> int:
    n = 0
    for p in src.rglob("*"):
        if p.is_symlink() or p.is_dir() or p.name == ".DS_Store":
            continue
        rel = p.relative_to(src)
        # job folders (remotion/public/<job>/) on the Mac are legacy; only shared assets are mirrored
        if len(rel.parts) > 1 and rel.parts[0] not in ("fonts", "shared-mockups", "sample", "sfx"):
            continue
        t = dst / rel
        if t.exists() and filecmp.cmp(p, t, shallow=True):
            continue
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, t)
        n += 1
    return n


def person_layer(job: str, pub: Path, pkg: dict, pkg_path: Path) -> None:
    """Hook text behind the head: only with free room above the head, the speaker alone in the first scene, and a hook text."""
    sc, st = pkg.get("scenes") or [], pkg.get("stage") or {}
    if st.get("person"):
        del st["person"]
    if sc and st.get("frames") and pkg.get("hook_band_text") and sc[0]["layout"] == "solo" and sc[0]["end"] >= 2.0 and st["text"]["y"] < 400 <= st["face"]["y0"]:
        ve = os.environ.get("VE_PY", PY)
        rel = f"{job}/person.webm"
        r = subprocess.run([ve, str(ROOT / "pipeline/person_layer.py"), "--clip", str(pub / pkg["talking_head_src"].removeprefix("/public/")), "--out", str(pub / rel), "--sec", f"{min(4.9, sc[0]['end']):.2f}"])
        if r.returncode == 0:
            st["person"] = f"/public/{rel}"
        else:
            print("no person layer, the hook text stands in front of the speaker")
    text = json.dumps(pkg, ensure_ascii=False, indent=2) + "\n"
    if pkg.get("stage") and text != pkg_path.read_text(encoding="utf-8"):
        pkg_path.write_text(text, encoding="utf-8")


def link_job_media(job: str, pub: Path, pkg: dict) -> None:
    jobs = Path(os.environ["VE_JOBS"])
    want = [pkg.get("talking_head_src")] + [b.get("src") for f in ("scenes", "panel_beats", "media_beats", "proof_cutaways")
                                            for b in pkg.get(f, []) or [] if isinstance(b, dict)]
    for ref in filter(None, want):
        if not ref.startswith("/public/"):
            continue
        rel = ref[len("/public/"):]
        target = pub / rel
        if target.exists():
            continue
        candidates = [jobs / job / "edit" / Path(rel).name if rel.startswith(f"{job}/") else None,
                      jobs / job / "assets" / Path(rel).name, ROOT / "remotion/public" / rel]
        src = next((c for c in candidates if c and c.exists() and not c.is_symlink()), None)
        if not src:
            sys.exit(f"asset {ref} not found (looked in {[str(c) for c in candidates if c]})")
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, target)            # same SSD volume -> free
        except OSError:
            shutil.copy2(src, target)       # different volume (e.g. repo asset) -> small copy onto SSD
        print(f"  asset {ref} <- {src}")


def mac_free_gb() -> float:
    return shutil.disk_usage("/System/Volumes/Data" if Path("/System/Volumes/Data").exists() else "/").free / 1e9


CHUNK_STOP_GB = 0.8   # stop cleanly between chunks below this (resume later with the same command)


def media_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def render_av(base_cmd: list, out: Path, pub: Path, pkg: dict, pkg_path: Path, chunk: int | None) -> None:
    """Render with LOSSLESS PCM audio, encode AAC once with ffmpeg (2026-12-14).
    Measured: Remotion's own AAC encode put the audio 42.6 ms LATE vs the picture (+5 ms more after
    qc_export) on every earlier render; the PCM path measures 0.0 ms against clean.mp4.
    chunk=None: one Remotion process. chunk=N (low memory): separate `--frames` processes of N frames —
    Chrome exits after each, so memory returns (the Mac disk itself is never written: marker-file scan).
    30 fps x 48 kHz = exactly 1600 samples per frame, so PCM chunks concatenate sample-exact (no seams).
    Chunks are kept on the SSD and reused while package.json is unchanged -> resumable."""
    base = base_cmd[:4] + ["OUT"] + base_cmd[5:] + ["--audio-codec=pcm-16"]
    cdir = Path(os.environ["VE_RENDERS"]) / f"{out.stem}-chunks"
    cdir.mkdir(parents=True, exist_ok=True)
    if not chunk:
        tmp = cdir / "full.mkv"
        run([tmp if c == "OUT" else c for c in base], cwd=ROOT / "remotion")
        run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-map", "0:v", "-map", "0:a", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "320k", "-aac_tns", "0", "-movflags", "+faststart", out])
        return
    src = pkg.get("talking_head_src", "")
    media = pub / src.removeprefix("/public/") if src.startswith("/public/") else None
    total = round(media_duration(media) * 30) if media and media.exists() else round(pkg["duration_target_sec"] * 30)
    stamp = cdir / "package.stamp"
    sig = f"{pkg_path.stat().st_mtime_ns}:{pkg_path.stat().st_size}:{chunk}"
    if not stamp.exists() or stamp.read_text() != sig:
        old = [f for f in cdir.iterdir() if f.suffix in (".mp4", ".mkv", ".wav")]
        if old:   # never delete: park the stale chunks
            park = cdir / f"stale-{int(stamp.stat().st_mtime) if stamp.exists() else 0}"
            park.mkdir(exist_ok=True)
            for f in old:
                os.replace(f, park / f.name)
        stamp.write_text(sig)
    starts = list(range(0, max(1, total - 60), chunk))   # last chunk is open-ended ("N-"): no off-by-one at the end
    parts = []
    for n, st in enumerate(starts):
        last = n == len(starts) - 1
        part = cdir / f"part{n:03d}.mkv"
        parts.append(part)
        if part.exists() and part.stat().st_size > 0:
            print(f"chunk {n+1}/{len(starts)} reused"); continue
        free = mac_free_gb()
        waited = 0
        while free < CHUNK_STOP_GB and waited < 600:   # memory pressure often eases within minutes
            if waited == 0:
                print(f"Mac disk {free:.2f} GB free — waiting up to 10 min for swap to shrink before chunk {n+1}")
            time.sleep(30); waited += 30
            free = mac_free_gb()
        if free < CHUNK_STOP_GB:
            sys.exit(f"stopped cleanly before chunk {n+1}/{len(starts)}: Mac disk {free:.2f} GB free "
                     f"(< {CHUNK_STOP_GB}). Re-run the same command later — finished chunks are kept in {cdir}.")
        rng = f"{st}-" if last else f"{st}-{st + chunk - 1}"
        tmp = part.with_name(part.stem + ".tmp.mkv")
        print(f"chunk {n+1}/{len(starts)} frames {rng} (Mac free {free:.2f} GB)")
        run([tmp if c == "OUT" else c for c in base] + [f"--frames={rng}"], cwd=ROOT / "remotion")
        os.replace(tmp, part)
    lst = cdir / "concat.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-map", "0:v", "-map", "0:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-aac_tns", "0", "-movflags", "+faststart", out])


def run(cmd, cwd=ROOT):
    print("$", " ".join(map(str, cmd)), flush=True)
    r = subprocess.run(list(map(str, cmd)), cwd=cwd)
    if r.returncode:
        sys.exit(f"failed: exit {r.returncode}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--composition", default="SplitScreenReel")
    ap.add_argument("--frames", help="e.g. 0-90 for a quick partial test render")
    ap.add_argument("--out", help="override output path")
    ap.add_argument("--no-qc", action="store_true")
    ap.add_argument("--concurrency", default="6",
                    help="parallel Chrome tabs (default 6, measured with --gl=angle; 1 when the Mac disk is nearly full)")
    ap.add_argument("--skip-preflight", action="store_true")
    ap.add_argument("--chunked", action="store_true", help="low-memory chunked render (automatic when the Mac "
                    "disk has < 2 GB free)")
    ap.add_argument("--chunk-frames", type=int, default=300)
    a = ap.parse_args()
    work = need_env()
    free_gb = mac_free_gb()
    if free_gb < CHUNK_STOP_GB:
        sys.exit(f"Mac disk has only {free_gb:.2f} GB free (< {CHUNK_STOP_GB}) — even a chunked render could hit "
                 "ENOSPC through macOS swap. Close RAM-heavy apps and re-run.")
    if free_gb < 2.0 and not a.frames:
        a.chunked = True
        a.concurrency = "1"
        print(f"Mac disk {free_gb:.2f} GB free -> low-memory CHUNKED render, concurrency 1")
    pkg_path = ROOT / "projects" / a.job / "package.json"
    pkg = json.loads(pkg_path.read_text())
    pub = work / "remotion-public"
    pub.mkdir(exist_ok=True)

    if not a.skip_preflight:
        wt = ROOT / "projects" / a.job / "word_timings.json"
        for field in ("panel_beats", "icon_beats", "concept_beats", "media_beats"):
            if pkg.get(field) and wt.exists():
                run([PY, ROOT / "pipeline/verify_word_beats.py", "--word-timings", wt, "--package", pkg_path, "--field", field])
        run([PY, ROOT / "pipeline/verify_motion_quality.py"])
        # pacing: warnings are printed for the reviewer, only FAIL (no first-frame panel) stops the render
        if a.composition == "SplitScreenReel":  # pacing model = panel_beats; overlay layouts have none
            run([PY, ROOT / "pipeline/verify_pacing.py", "--job", a.job])
        run([PY, ROOT / "pipeline/verify_copy.py", "--job", a.job])  # hook band / CTA keyword lint

    print(f"sync shared assets -> {pub}: {sync_shared(ROOT / 'remotion/public', pub)} file(s) updated")
    link_job_media(a.job, pub, pkg)
    person_layer(a.job, pub, pkg, pkg_path)

    final = Path(a.out) if a.out else work / "outputs" / f"{a.job}.final.mp4"
    final.parent.mkdir(parents=True, exist_ok=True)
    out = final.with_name(final.name.replace(".final.mp4", ".render.mp4")) if not a.frames else \
        final.with_name(final.name.replace(".final.mp4", f".frames-{a.frames}.mp4"))
    for f in (out, final):
        if f.exists() and not a.frames:
            bak = f.with_name(f.stem + f".prev{int(f.stat().st_mtime)}.mp4")
            os.replace(f, bak)              # never lose a previous render
            print(f"previous {f.name} kept as {bak.name}")
    cmd = ["npx", "remotion", "render", a.composition, out, f"--props={pkg_path}", f"--public-dir={pub}",
           f"--concurrency={a.concurrency}",
           # low-memory set (docs/research/2026-12-13-remotion-perf-transitions.md §A): the OffthreadVideo
           # frame cache defaults to ~half of free RAM and is never reused for a sequentially-read talking
           # head -> cap it; deterministic no-parallel-encoding; the render is only an
           # intermediate (qc_export re-encodes), so a faster x264 preset at CRF 16 costs no final quality.
           "--offthreadvideo-cache-size-in-bytes=268435456", "--offthreadvideo-video-threads=4",
           # GPU rasteriser. Measured 2026-12-16 on this M4, full 46 s reel: 110 s -> 65 s with concurrency 6 (no extra memory;
           # without the GPU more concurrency gained nothing). SSIM to the old output >= 0.991 on every frame.
           "--gl=angle",
           "--disallow-parallel-encoding", "--x264-preset=veryfast", "--crf=16"]
    if a.frames:
        cmd.append(f"--frames={a.frames}")
    if a.frames:
        run(cmd, cwd=ROOT / "remotion")
    else:
        render_av(cmd, out, pub, pkg, pkg_path, a.chunk_frames if a.chunked else None)

    if a.frames:
        return print(f"done (partial): {out}")
    if a.no_qc:
        shutil.copy2(out, final)
    else:
        # qc_export re-encodes to the delivery spec + writes <final>.qc.json; raw render is kept beside it
        run([PY, ROOT / "pipeline/qc_export.py", out, "--job", a.job, "-o", final])
        # sync gate on the finished file (2026-12-15): only for jobs cut by compose_cut.py (older EDLs are not frame-snapped)
        jd = Path(os.environ["VE_JOBS"]) / a.job
        raws = [p for p in (jd / "raw").glob("*") if p.is_file() and not p.name.startswith(".")] if (jd / "raw").is_dir() else []
        if (jd / "edit/edl_render.json").exists() and raws:
            subprocess.run([str(ROOT / ".claude/skills/video-use/.venv/bin/python"), str(ROOT / "pipeline/verify_sync.py"),
                            "--edl", str(jd / "edit/edl_render.json"), "--raw", str(raws[0]), "--video", str(final),
                            "-o", str(ROOT / "projects" / a.job / "sync_final.json")])
        # M8 gate on the finished file (2026-12-14): top panel region never frozen. Reported, not fatal here —
        # make_reel --auto reads projects/<job>/motion_m8.json into its warnings.
        if pkg.get("layout", "split-screen") != "overlay" and (pkg.get("panel_beats") or pkg.get("scenes")):
            venv_py = ROOT / ".claude/skills/video-use/.venv/bin/python"  # numpy lives there, not in system python
            m8 = subprocess.run([str(venv_py if venv_py.exists() else PY), str(ROOT / "pipeline/verify_motion_m8.py"),
                                 "--job", a.job, "--video", str(final)])
            if m8.returncode not in (0, 1):
                print(f"WARN motion M8 gate crashed (exit {m8.returncode}) — run pipeline/verify_motion_m8.py by hand")
    link = ROOT / "outputs" / f"{a.job}.final.mp4"
    if not link.exists() and not link.is_symlink():
        link.symlink_to(final)
    print(f"done: {final}  (raw render: {out.name})")


if __name__ == "__main__":
    main()
