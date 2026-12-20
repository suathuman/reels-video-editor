#!/usr/bin/env python3.12
"""Bir iş bittikten sonra ara dosyaları budar — disk disiplini.

Neden: 2026-08-31'de proje 23 GB'a şişmişti. Tek bir işin ~32 MB'lık final'i için
raw/edit/ altında aynı videonun 7-9 kopyası duruyordu (base, cut, enhanced,
beautified, graded, gazed, gazed_h264, clean + clips_graded/ segmentleri),
ARTI remotion/public/<job>/clean.mp4, ARTI ham MOV'un ikinci kopyası.
İş başına ~250-350 MB gereksiz.

Ne KORUNUR (asla silinmez):
  - projects/<job>/*.json  (package.json, word_timings.json, job.json)
  - projects/<job>/raw/edit/edl.json + transcripts/  (kesimin tarifi)
  - projects/<job>/raw/edit/clean.mp4  (Stage 2'nin girdisi — yeniden render için şart)
  - outputs/<job>.final.mp4 + thumbnail + qc.json
  - instagram-post*/ slaytları
Ne SİLİNİR: diğer tüm ara render'lar, segment klasörleri, ham MOV (--drop-raw ile).

Kullanım:
    python3.12 pipeline/cleanup_job.py <job>              # ara render'ları buda
    python3.12 pipeline/cleanup_job.py <job> --drop-raw   # ham MOV'u da sil (yedeklendiyse!)
    python3.12 pipeline/cleanup_job.py --all              # tüm işler
    python3.12 pipeline/cleanup_job.py <job> --dry-run    # sadece göster
"""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# raw/edit/ içinde korunacak dosya adları
KEEP_EDIT = {"clean.mp4", "edl.json", "word_timings.json", "gaze_windows.json"}
# tamamen silinecek alt klasörler
DROP_DIRS = {"clips_graded", "clips", "segments", "tmp"}
RAW_EXT = {".mov", ".mp4", ".m4v"}


def human(n: int) -> str:
    for unit in ("B", "K", "M", "G"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.1f}T"


def clean_job(job: str, drop_raw: bool, dry: bool) -> int:
    jdir = ROOT / "projects" / job
    if not jdir.is_dir():
        print(f"  ! {job}: proje klasörü yok, atlandı")
        return 0

    freed = 0
    edit = jdir / "raw" / "edit"

    if edit.is_dir():
        for sub in sorted(edit.iterdir()):
            if sub.is_dir() and sub.name in DROP_DIRS:
                size = sum(f.stat().st_size for f in sub.rglob("*") if f.is_file())
                print(f"  - {sub.relative_to(ROOT)}/ ({human(size)})")
                if not dry:
                    shutil.rmtree(sub)
                freed += size
            elif sub.is_file() and sub.suffix.lower() in RAW_EXT and sub.name not in KEEP_EDIT:
                size = sub.stat().st_size
                print(f"  - {sub.relative_to(ROOT)} ({human(size)})")
                if not dry:
                    sub.unlink()
                freed += size

    if drop_raw:
        rawdir = jdir / "raw"
        if rawdir.is_dir():
            for f in rawdir.iterdir():
                if f.is_file() and f.suffix.lower() in RAW_EXT:
                    size = f.stat().st_size
                    print(f"  - {f.relative_to(ROOT)} (HAM, {human(size)})")
                    if not dry:
                        f.unlink()
                    freed += size

    return freed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job", nargs="?", help="iş adı (projects/<job>)")
    ap.add_argument("--all", action="store_true", help="tüm işler")
    ap.add_argument("--drop-raw", action="store_true",
                    help="ham MOV/mp4'ü de sil — SADECE yedeği alındıysa")
    ap.add_argument("--dry-run", action="store_true", help="silme, sadece listele")
    a = ap.parse_args()

    if a.all:
        jobs = sorted(p.name for p in (ROOT / "projects").iterdir() if p.is_dir())
    elif a.job:
        jobs = [a.job]
    else:
        ap.error("bir <job> ver veya --all kullan")

    if a.dry_run:
        print("[DRY-RUN] hiçbir şey silinmiyor\n")

    total = 0
    for j in jobs:
        print(f"{j}:")
        f = clean_job(j, a.drop_raw, a.dry_run)
        total += f
        print(f"  = {human(f)}\n" if f else "  = temiz\n")

    print(f"{'Açılacak' if a.dry_run else 'Açılan'} toplam alan: {human(total)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
