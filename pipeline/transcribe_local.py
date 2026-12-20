#!/usr/bin/env python3
"""Local transcription in Scribe's JSON shape (2026-12-16, ROADMAP 7): for when ElevenLabs is unreachable or out of quota.

  $VE_PY pipeline/transcribe_local.py RAW --edit-dir DIR [--language de] [--model large-v3-turbo]
Writes <edit-dir>/transcripts/<stem>.json with "engine" set, no audio leaves the machine.

NOT a drop-in replacement. Measured 2026-12-16 against Scribe on two clips: clean speech 92 % same words, start times
0.12 s apart (median); a clip with retakes only 78 %, because Whisper (turbo and large-v3, with and without VAD) leaves
repeated takes out and then places words up to 7-10 s wrong. The cut planner can't remove a retake it doesn't see, so
make_reel --auto never accepts a cut made from a local transcript.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path


def to_scribe(segments, info, engine: str) -> dict:
    words, text = [], []
    for seg in segments:
        for w in seg.words or []:
            if not w.word.strip():
                continue
            start, end = round(w.start, 3), round(max(w.end, w.start + 0.02), 3)
            if words:
                start = max(start, words[-1]["end"])
                end = max(end, round(start + 0.02, 3))
                words.append({"text": " ", "start": words[-1]["end"], "end": start, "type": "spacing", "speaker_id": "speaker_0", "logprob": 0.0})
            words.append({"text": w.word.strip(), "start": start, "end": end, "type": "word", "speaker_id": "speaker_0",
                          "logprob": round(math.log(max(w.probability, 1e-4)), 3)})
            text.append(w.word.strip())
    return {"language_code": info.language, "language_probability": info.language_probability, "text": " ".join(text), "words": words,
            "audio_duration_secs": info.duration, "engine": engine}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", type=Path)
    ap.add_argument("--edit-dir", type=Path, required=True)
    ap.add_argument("--language", default="de")
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--vad", action="store_true", help="skip silence first (faster, but drops quiet speech)")
    a = ap.parse_args()
    from faster_whisper import WhisperModel
    with tempfile.TemporaryDirectory() as d:
        wav = f"{d}/a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(a.raw), "-map", "0:a:0", "-ac", "1", "-ar", "16000", wav], check=True)
        model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=6)
        # verbatim-leaning: the prompt shows hesitations, no conditioning on earlier text (stops repetition loops)
        segments, info = model.transcribe(wav, language=a.language, word_timestamps=True, beam_size=5, vad_filter=a.vad,
                                          condition_on_previous_text=False,
                                          initial_prompt="Ähm, also, äh, ich sag mal so." if a.language == "de" else None)
        res = to_scribe(segments, info, f"faster-whisper {a.model}")
    if not res["words"]:
        raise SystemExit("local transcription found no speech")
    out = a.edit_dir / "transcripts" / f"{a.raw.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, out)
    print(f"local transcript: {sum(w['type'] == 'word' for w in res['words'])} words -> {out}")


if __name__ == "__main__":
    main()
