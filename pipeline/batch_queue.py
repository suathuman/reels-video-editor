#!/usr/bin/env python3
"""Unattended queue: drop clips into a folder, get finished reels (2026-12-16, ROADMAP 3).

  python3.12 pipeline/batch_queue.py run            # work through everything in the inbox, then exit
  python3.12 pipeline/batch_queue.py run --watch    # keep running and pick up new clips
  python3.12 pipeline/batch_queue.py add FILE...    # queue files that live elsewhere
  python3.12 pipeline/batch_queue.py status | report | retry JOB

Inbox: $VE_WORK/inbox/ (a sub-folder named like a creator profile, inbox/<profile>/, selects that profile).
Source files are only read: never moved, renamed or deleted. State: $VE_WORK/queue/queue.db (SQLite).

Why it looks like this
- ONE video at a time: this Mac runs with nearly full swap; make_reel.py already uses all cores.
- Crash-safe: a job marked running with no runner alive is resumed (make_reel reuses finished steps).
- Every clip is queued once (content fingerprint), even if renamed or dropped twice.
- Before every job: SSD and Mac disk space, memory pressure, the day's paid transcription minutes. Image credits have
  their own daily cap (gen_images.py, profile auto_images.max_credits_per_day).
- Three problems in a row that are not about the video (failed / no plan / review unavailable) stop the queue:
  something general is broken (network, quota), and burning through 50 clips would not help.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import gen_images  # noqa: E402
import own_media  # noqa: E402
MEDIA = {".mov", ".mp4", ".m4v", ".mkv", ".webm"}
LIMITS = {"ssd_free_gb": 20, "mac_free_gb": float(os.environ.get("VE_MAC_FREE_GB", 4)), "transcribe_minutes_per_day": 180, "memory_wait_s": 900}
MAX_TRIES = 2          # runs that end in failure; an interrupted run does not count ...
MAX_INTERRUPTS = 3     # ... but a clip that takes the machine down again and again does
BREAKER = 3

SCHEMA = """CREATE TABLE IF NOT EXISTS jobs(
 job TEXT PRIMARY KEY, src TEXT NOT NULL, fp TEXT UNIQUE NOT NULL, profile TEXT NOT NULL, seconds REAL,
 status TEXT NOT NULL DEFAULT 'queued', tries INTEGER NOT NULL DEFAULT 0, interrupts INTEGER NOT NULL DEFAULT 0,
 added TEXT NOT NULL, started TEXT, finished TEXT, work_s REAL NOT NULL DEFAULT 0, peak_swap_mb REAL, note TEXT, final TEXT)"""


def now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def say(m: str) -> None:
    print(f"[queue {dt.datetime.now():%H:%M:%S}] {m}", flush=True)


def work() -> Path:
    if "VE_WORK" not in os.environ:
        sys.exit("error: source pipeline/ssd_env.sh first")
    w = Path(os.environ["VE_WORK"])
    if not w.is_dir():
        sys.exit(f"error: work area {w} not found — is the SSD connected and unlocked?")
    return w


def db() -> sqlite3.Connection:
    d = work() / "queue"
    d.mkdir(exist_ok=True)
    c = sqlite3.connect(d / "queue.db", timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA synchronous=FULL")
    c.execute(SCHEMA)
    if "touched" not in {r["name"] for r in c.execute("PRAGMA table_info(jobs)")}:
        c.execute("ALTER TABLE jobs ADD COLUMN touched INTEGER NOT NULL DEFAULT 0")
    return c


def by_hand(r: sqlite3.Row) -> bool:
    """Retried by a person, or make_reel ran again after the queue was done with it."""
    res = ROOT / "projects" / r["job"] / "result.json"
    late = r["finished"] and res.exists() and res.stat().st_mtime > dt.datetime.fromisoformat(r["finished"]).timestamp() + 30
    return bool(r["touched"] or late)


# ------------------------------------------------------------------ intake
def fingerprint(p: Path) -> str:
    size = p.stat().st_size
    h = hashlib.sha256(str(size).encode())
    with open(p, "rb") as f:
        h.update(f.read(4 << 20))
        f.seek(max(0, size - (4 << 20)))
        h.update(f.read())
    return h.hexdigest()


def seconds_of(p: Path) -> float | None:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type:format=duration",
                        "-of", "json", str(p)], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        return float(d["format"]["duration"]) if d.get("streams") else None
    except (json.JSONDecodeError, KeyError, ValueError):
        return None


def add(c: sqlite3.Connection, p: Path, profile: str) -> str | None:
    """Queue one file. Returns the job name, or None if it is already known / not a finished video."""
    p = p.resolve()
    fp = fingerprint(p)
    if c.execute("SELECT 1 FROM jobs WHERE fp=?", (fp,)).fetchone():
        return None
    secs = seconds_of(p)
    if not secs:
        say(f"skipped {p.name}: not a readable video (still copying?)")
        return None
    tr = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "ı": "i", "ş": "s", "ğ": "g", "ç": "c"})
    slug = re.sub(r"[^a-z0-9]+", "-", p.stem.lower().translate(tr)).strip("-")[:40] or "clip"
    job = f"{'_' if p.stem.startswith('_test') else ''}{slug}-{fp[:6]}"
    c.execute("INSERT INTO jobs(job,src,fp,profile,seconds,added) VALUES(?,?,?,?,?,?)", (job, str(p), fp, profile, secs, now()))
    say(f"queued {job} ({secs:.0f}s, profile {profile})")
    return job


def scan(c: sqlite3.Connection, seen: dict[Path, tuple]) -> None:
    """Queue inbox files whose size and mtime did not change since the previous look (= copying has finished)."""
    inbox = work() / "inbox"
    inbox.mkdir(exist_ok=True)
    for p in sorted(inbox.rglob("*")):
        rel = p.relative_to(inbox)
        if not p.is_file() or p.suffix.lower() not in MEDIA or any(x.startswith(".") for x in rel.parts) \
                or any(x.endswith(own_media.SUFFIX) for x in rel.parts[:-1]):   # the creator's screen recordings belong to a clip
            continue
        st = p.stat()
        sig = (st.st_size, st.st_mtime)
        if seen.get(p) == ("done", sig):
            continue
        if seen.get(p) != sig:
            seen[p] = sig
            continue
        prof = rel.parts[0] if len(rel.parts) > 1 and (ROOT / "profiles" / f"{rel.parts[0]}.json").exists() else "default"
        try:
            add(c, p, prof)
        except OSError as e:
            say(f"skipped {p.name}: {e}")
            continue
        seen[p] = ("done", sig)


# ------------------------------------------------------------------ guards
def swap_mb() -> float:
    m = re.search(r"used = ([\d.]+)M", subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout)
    return float(m.group(1)) if m else 0.0


def pressure() -> int:
    """macOS memory pressure: 1 normal, 2 warning, 4 critical."""
    r = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True)
    return int(r.stdout.strip() or 1)


def needs_transcript(job: str) -> bool:
    return not any((Path(os.environ["VE_JOBS"]) / job / "edit/transcripts").glob("*.json"))


def minutes_today(c: sqlite3.Connection) -> float:
    r = c.execute("SELECT COALESCE(SUM(seconds),0) FROM jobs WHERE started>=? AND substr(job,1,5)<>'_test'", (dt.date.today().isoformat(),)).fetchone()
    return r[0] / 60


def image_share(c: sqlite3.Connection, profile: str) -> float:
    """Image credits for one video: what is left of the day, divided by the videos still waiting. Without this the first ten
    videos of a big day get three pictures each and the other forty none."""
    cfg = gen_images.config(profile)
    waiting = c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
    left = max(0.0, cfg["max_credits_per_day"] - gen_images.spent_today())
    return min(cfg["max_credits_per_video"], max(left / max(1, waiting), min(left, 1.5)))


def blocked(c: sqlite3.Connection, row: sqlite3.Row) -> str | None:
    for path, key, name in ((work(), "ssd_free_gb", "SSD"), (Path("/System/Volumes/Data"), "mac_free_gb", "Mac")):
        free = shutil.disk_usage(path).free / 1e9
        if free < LIMITS[key]:
            return f"{name} diskinde {free:.1f} GB boş, en az {LIMITS[key]} GB gerekli"
    if needs_transcript(row["job"]) and minutes_today(c) + (row["seconds"] or 0) / 60 > LIMITS["transcribe_minutes_per_day"]:
        return f"günlük transkripsiyon sınırı ({LIMITS['transcribe_minutes_per_day']} dk) doldu"
    t0 = time.time()
    while pressure() >= 4:
        if time.time() - t0 > LIMITS["memory_wait_s"]:
            return "bellek 15 dakikadır kritik seviyede"
        time.sleep(15)
    return None


# ------------------------------------------------------------------ run
class Stop(Exception):
    pass


def run_job(c: sqlite3.Connection, row: sqlite3.Row) -> str:
    job = row["job"]
    c.execute("UPDATE jobs SET status='running', started=COALESCE(started,?), note=NULL WHERE job=?", (now(), job))
    t0, peak = time.time(), swap_mb()
    cmd = [sys.executable, str(ROOT / "pipeline/make_reel.py"), "--job", job, "--raw", row["src"], "--profile", row["profile"], "--auto"]
    log = Path(os.environ["VE_LOGS"]) / f"queue-{job}.log"
    result = ROOT / "projects" / job / "result.json"
    before = result.stat().st_mtime if result.exists() else 0
    jl = ROOT / "projects" / job / ".make_reel.lock"
    if jl.exists():   # a make_reel that outlived a killed runner: let it finish instead of failing on its lock
        with open(jl) as f:
            fcntl.flock(f, fcntl.LOCK_EX)
    env = {**os.environ, "VE_IMAGE_CREDITS": f"{image_share(c, row['profile']):.2f}"}
    with open(log, "a") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, cwd=ROOT, start_new_session=True, env=env)
        try:
            while p.poll() is None:
                time.sleep(3)
                peak = max(peak, swap_mb())
        except BaseException:
            p.terminate()          # make_reel turns SIGTERM into a clean stop of its own children
            try:
                p.wait(60)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
            c.execute("UPDATE jobs SET status='queued', work_s=work_s+?, note='durduruldu, kaldığı yerden devam eder' WHERE job=?",
                      (time.time() - t0, job))
            raise
    res = {}
    if result.exists() and result.stat().st_mtime != before:
        res = json.loads(result.read_text(encoding="utf-8"))
    state = res.get("state") or "failed"
    note = res.get("next_action") or ("" if state == "done" else f"make_reel exit {p.returncode}, see {log}")
    if state == "failed" and res.get("warnings"):
        note = f"{res['warnings'][-1]} | {note}"
    if state == "done" and res.get("footage_wanted"):
        note = f"daha iyi olur, kendi kaydını '{own_media.folder_of(Path(row['src'])).name}' klasörüne koy, sonra retry: " + "; ".join(res["footage_wanted"])
    general = state in ("failed", "needs_plan") or \
        (res.get("stages", {}).get("visual_review") or {}).get("status") == "did_not_run"
    tries = row["tries"] + (1 if general else 0)
    status = "queued" if general and tries < MAX_TRIES else state
    c.execute("UPDATE jobs SET status=?, tries=?, finished=?, work_s=work_s+?, peak_swap_mb=MAX(COALESCE(peak_swap_mb,0),?), note=?, final=? "
              "WHERE job=?", (status, tries, now(), time.time() - t0, peak, note[:1500], (res.get("outputs") or {}).get("final"), job))
    say(f"{job}: {state} in {(time.time() - t0) / 60:.1f} min" + (f" — {note[:200]}" if note else "") +
        (" (will retry once)" if status == "queued" else ""))
    return "general" if general else "ok"


def cmd_run(a) -> int:
    c = db()
    lock = open(work() / "queue/runner.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("error: the queue is already running", file=sys.stderr)
        return 1

    def stop(_n, _f):
        raise Stop
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, stop)
    awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])  # ends by itself with this process
    # we hold the lock, so anything still marked running belongs to a runner that died
    for r in c.execute("SELECT job, interrupts FROM jobs WHERE status='running'").fetchall():
        n = r["interrupts"] + 1
        st, note = ("queued", "yarıda kesildi, devam ediyor") if n < MAX_INTERRUPTS else \
            ("failed", f"{n} kez yarıda kesildi (bilgisayar bu videoda mı kapanıyor?)")
        c.execute("UPDATE jobs SET status=?, interrupts=?, note=? WHERE job=?", (st, n, note, r["job"]))
        say(f"{r['job']}: was interrupted -> {st}")
    seen: dict = {}
    trouble, told = 0, None
    try:
        while True:
            scan(c, seen)
            # interrupted jobs first, then first tries, then retries
            row = c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY tries, interrupts DESC, rowid LIMIT 1").fetchone()
            if not row:
                pending = any(v[0] != "done" for v in seen.values())
                if not a.watch and not pending:
                    break
                time.sleep(6 if pending else 10)
                continue
            why = blocked(c, row)
            if why:
                if why != told:
                    say(f"paused: {why}")
                    write_report(c, why)
                    told = why
                if not a.watch:
                    return 2
                time.sleep(300)
                continue
            told = None
            trouble = trouble + 1 if run_job(c, row) == "general" else 0
            write_report(c)
            if trouble >= BREAKER:
                why = f"art arda {BREAKER} genel hata: internet, Claude veya ElevenLabs kotası kontrol edilmeli"
                say(f"stopped: {why}")
                write_report(c, why)
                return 2
    except Stop:
        say("stopped on request; `run` continues where it left off")
        write_report(c)
        return 130
    finally:
        awake.terminate()
    say("inbox finished")
    return 0


# ------------------------------------------------------------------ report
LABEL = {"done": "hazır", "needs_review": "insan baksın", "needs_cut_review": "kesime bak", "needs_plan": "plan yok",
         "failed": "hata", "queued": "bekliyor", "running": "işleniyor"}


def recording_notes(job: str) -> list[str]:
    """What the speaker should know before posting or record again; facts from the job's own check files, newest cut only."""
    d, out = ROOT / "projects" / job, []
    try:
        n = json.loads((d / "recording_notes.json").read_text(encoding="utf-8"))
        out += [f"{s['t']} sn: „{s['said']}“ → „{s['meant']}“ {s['why']}" for s in n["slips"]]
        if n["rehook_missing"]:
            out.append("10-20. saniyede merak tazeleyen cümle yok" + (f", örnek: „{n['rehook_suggestion']}“" if n["rehook_suggestion"] else ""))
    except (OSError, ValueError, KeyError):
        pass
    try:
        o = json.loads((d / "opening.json").read_text(encoding="utf-8"))["findings"]
        out += ["ilk karede gözler kapalı ya da yarı kapalı"] * any("eyes" in x for x in o)
        out += ["söz geç başlıyor"] * any("first word" in x for x in o)
    except (OSError, ValueError, KeyError):
        pass
    return out


def write_report(c: sqlite3.Connection, banner: str | None = None) -> Path:
    today = dt.date.today().isoformat()
    rows = c.execute("SELECT * FROM jobs WHERE finished>=? OR status IN ('queued','running') ORDER BY rowid", (today,)).fetchall()
    rows = [r for r in rows if not r["job"].startswith("_test")]   # tests are not production figures
    ended = [r for r in rows if r["status"] not in ("queued", "running")]
    ready = [r for r in ended if r["status"] == "done"]
    wanted = [r for r in ready if r["note"]]   # fine to post, but the speaker points at something only the creator can film
    lines = [f"# Günlük rapor {today}", ""] + ([f"**DURDU: {banner}**", ""] if banner else []) + [
        f"- Hazır: {len(ready)} / {len(ended)} biten video" + (f"; {sum(not by_hand(r) for r in ready)} tanesi hiç elle dokunulmadan" if ended else "") +
        (f"; {len(wanted)} tanesinde senin ekran kaydın eksik" if wanted else ""),
        f"- Bekleyen: {len(rows) - len(ended)}",
        f"- Video başına ortalama: {sum(r['work_s'] for r in ended) / len(ended) / 60:.1f} dk" if ended else "- Henüz biten yok",
        f"- En yüksek swap: {max((r['peak_swap_mb'] or 0 for r in rows), default=0) / 1024:.1f} GB",
        f"- Görsel kredisi bugün: {gen_images.spent_today():g}",
        f"- İşlenen ham süre bugün: {minutes_today(c):.0f} dk (transkripsiyon sınırı {LIMITS['transcribe_minutes_per_day']} dk)", "",
        "| Video | Durum | dk | Not |", "|---|---|---|---|"]
    for r in rows:
        note = (r["note"] or "").replace("|", "/").replace("\n", " ")[:300]
        lines.append(f"| {r['job']} | {LABEL.get(r['status'], r['status'])} | {r['work_s'] / 60:.1f} | {note or r['final'] or ''} |")
    notes = [(r["job"], recording_notes(r["job"])) for r in ended]
    if any(n for _, n in notes):
        lines += ["", "## Çekim notları", "", "Videoda düzeltilemez, yalnız yeniden çekimle değişir. Yayınlamadan önce bak.", ""]
        lines += [f"- **{j}** {x}" for j, n in notes for x in n]
    out = work() / "queue" / f"rapor-{today}.md"
    tmp = out.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--watch", action="store_true")
    ad = sub.add_parser("add"); ad.add_argument("files", nargs="+", type=Path); ad.add_argument("--profile", default="default")
    sub.add_parser("status"); sub.add_parser("report")
    rt = sub.add_parser("retry"); rt.add_argument("job")
    a = ap.parse_args()
    if a.cmd == "run":
        return cmd_run(a)
    c = db()
    if a.cmd == "add":
        bad = [f for f in a.files if not f.is_file()]
        if bad:
            print(f"error: not a file: {bad[0]}", file=sys.stderr)
            return 1
        for f in a.files:
            if not add(c, f, a.profile):
                say(f"{f.name}: not added (already known or unreadable)")
    elif a.cmd == "retry":
        n = c.execute("UPDATE jobs SET status='queued', tries=0, interrupts=0, note=NULL, touched=1 WHERE job=? AND status NOT IN ('running','queued')",
                      (a.job,)).rowcount
        print("queued again" if n else "no finished job with that name")
        return 0 if n else 1
    elif a.cmd == "report":
        p = write_report(c)
        print(p.read_text(encoding="utf-8") + f"\n{p}")
    else:
        for s, n in c.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status"):
            print(f"{LABEL.get(s, s):<14} {n}")
        for x in c.execute("SELECT * FROM jobs WHERE status!='done' ORDER BY rowid"):
            print(f"  {x['job']:<48} {LABEL.get(x['status'], x['status']):<13} {(x['note'] or '')[:100]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
