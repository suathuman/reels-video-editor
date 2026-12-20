"""Regression tests for bugs that really happened. Run with the venv python (needs numpy/mediapipe for the media tests):

  source pipeline/ssd_env.sh && $VE_PY -m unittest discover -s tests -v

No network, no credits, no transcription: the model is replaced by a fake `claude` on PATH. Media tests use the fixtures
in $VE_TESTS/r5cases and are skipped when the SSD is not there.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import batch_queue  # noqa: E402
import cut_planner  # noqa: E402
import hook_lift  # noqa: E402
import second_opinion  # noqa: E402
import verify_opening  # noqa: E402
import gen_images  # noqa: E402
import hook_lab  # noqa: E402
import plan_beats  # noqa: E402
import scenes  # noqa: E402
import speech_profile  # noqa: E402

CASES = Path(os.environ.get("VE_TESTS", "/nonexistent")) / "r5cases"
SYS_PY = shutil.which("python3.12") or sys.executable


def words(text: str, step: float = 0.5) -> list[dict]:
    return [{"word": w, "start_sec": i * step, "end_sec": i * step + step * 0.8} for i, w in enumerate(text.split())]


class Plan(unittest.TestCase):
    W = words("Eine Agentur wollte neunzehntausend Euro. Ich zahle nur zwanzig Euro dafür und spare sehr viel Zeit damit.")

    def errs(self, panels):
        return "\n".join(plan_beats.validate({"panels": panels}, self.W, None)[0])

    def test_valid(self):
        self.assertEqual(self.errs([{"word_index": 0, "type": "stat_counter", "title": "19.000 €"},
                                    {"word_index": 8, "type": "brand_card", "brand_name": "Agentur"}]), "")

    def test_invented_number(self):
        self.assertIn("never spoken", self.errs([{"word_index": 0, "type": "stat_counter", "title": "25.000 €"}]))

    def test_same_panel_twice_in_a_row(self):
        p = {"type": "checklist", "status_lines": ["a", "b"]}
        self.assertIn("both checklist", self.errs([{"word_index": 0, **p}, {"word_index": 8, **p}]))

    def test_blank_cube_is_gone(self):
        self.assertIn("unknown type", self.errs([{"word_index": 0, "type": "object_showcase", "object_label": "Kit"}]))


class Meaning(unittest.TestCase):
    def test_caption_never_turns_the_meaning_around(self):
        self.assertTrue(plan_beats.flips_meaning("dein", "kein"))
        self.assertTrue(plan_beats.flips_meaning("nicht", "nichts") is False)
        self.assertFalse(plan_beats.flips_meaning("Cloudcode", "Claude"))

    def test_read_in_two_halves(self):
        import recording_notes
        w = words("Ich verbinde ein Tool. Fertig bin ich.")
        t = w[2]["start_sec"]
        r = [{"start": 0, "end": t}, {"start": t + 8, "end": t + 12, "inner": True}]
        self.assertEqual(recording_notes.halves(w, r)[0]["said"], "Ich verbinde | ein Tool.")
        g = (r[0]["end"] + r[1]["start"]) / 2   # another attempt was cut out there: that is not a stop
        self.assertEqual(recording_notes.halves(w, r, [{"start": g - 0.2, "end": g + 0.2}])[0]["stop"], 0.0)


class OneBreath(unittest.TestCase):
    """A sentence read in two halves must come out as one: short join, no framing change inside it."""
    def test_full_stop_set_by_a_reading_pause(self):
        import cut_planner as cp
        def go(text, at):
            ws = [cp.Word(i, t, i, i + .5) for i, t in enumerate(text.split())]
            return cp.goes_on(ws, at - 1, at)
        self.assertTrue(go("Das macht den Unterschied. Wenn du kein Geld hast. Du brauchst es nicht.", 4))
        self.assertTrue(go("Er produziert. Ganz ohne Werbebudget.", 2))
        self.assertFalse(go("Das ist gut. Wenn du willst, schreib mir.", 3))
        self.assertFalse(go("Das ist gut. Und die Reichweite kommt.", 3))
        self.assertTrue(go("So kommen Beiträge raus. Ohne dass ich davor sitze.", 4))
        self.assertFalse(go("Das ist gut. Ohne Plan scheitert jeder.", 3))
        self.assertFalse(go("Das ist gut. Denn das ist der Punkt.", 3))

    def test_join(self):
        import compose_cut
        import cut_planner as cp
        ws = [cp.Word(i, t, a, b) for i, (t, a, b) in enumerate([("Ich", 0, .3), ("verbinde", .35, .8), ("ein", 9, 9.2), ("Tool.", 9.25, 9.7), ("Und", 20, 20.3), ("fertig.", 20.35, 21)])]
        r, _ = cp.build_ranges(ws, "source")
        self.assertEqual([x.get("inner", False) for x in r], [False, True, False])
        self.assertLess((r[0]["end"] - .8) + (9 - r[1]["start"]), 0.12)
        self.assertGreater((r[1]["end"] - 9.7) + (20 - r[2]["start"]), 0.25)
        self.assertEqual(compose_cut.framings(r, 1.075), [1.0, 1.0, 1.075])


class Mixed(unittest.TestCase):
    """Edits that change between speaker, small graphics, full-screen inserts and split screen (scenes.py)."""
    W = words(" ".join(f"wort{i}" for i in range(60)) + " Schreib jetzt KALT in die Kommentare bitte sofort.")   # 34 s
    CLOSE = {"full": {"crop": {"x": 0, "y": 0, "w": 1, "h": 1}, "face": {"x0": 0.229, "x1": 0.897, "y0": 0.123, "y1": 0.55}}}
    LOW_HEAD = {"full": {"crop": {"x": 0, "y": 0, "w": 1, "h": 1}, "face": {"x0": 0.244, "x1": 0.811, "y0": 0.3, "y1": 0.672}}}
    FAR = {"full": {"crop": {"x": 0, "y": 0, "w": 1, "h": 1}, "face": {"x0": 0.4, "x1": 0.62, "y0": 0.35, "y1": 0.5}}}

    def plan(self, *ps, **k):
        return {"style": "natural", "analysis": {"peak": 22}, "panels": [{"word_index": i, "layout": l, "type": t, **x} for i, l, t, x in ps], **k}

    GOOD = [(0, "solo", "speaker", {}), (12, "card", "prompt_bar", {"prompt_text": "Erst testen"}), (18, "solo", "speaker", {}),
            (27, "full", "claude_window", {"prompt_text": "Bau mir ein System", "status_lines": ["Ablauf bauen"]}), (35, "solo", "speaker", {}), (42, "split", "file", {"title": "Plan", "status_lines": ["Idee", "Text"]}), (50, "solo", "speaker", {}),
            (55, "full", "chat", {"status_lines": ["> Passt das?"]}), (61, "solo", "speaker", {})]

    def errs(self, plan, framing=None):
        return "\n".join(plan_beats.validate(plan, self.W, None, True, scenes.stage_of(framing or self.CLOSE))[0])

    def test_good_plan(self):
        self.assertEqual(self.errs(self.plan(*self.GOOD)), "")

    def test_first_graphic_shows_something(self):
        ps = list(self.GOOD); ps[1] = (12, "card", "label", {"title": "Erst testen"})
        self.assertIn("first graphic is a text card", self.errs(self.plan(*ps)))

    def test_big_window_is_not_empty(self):
        ps = list(self.GOOD); ps[3] = (27, "full", "claude_window", {"prompt_text": "Bau mir ein System"})
        self.assertIn("stays empty", self.errs(self.plan(*ps)))

    def test_long_nothing_and_cluster_are_refused(self):
        late = [(0, "solo", "speaker", {}), (36, "card", "stat_counter", {"title": "kalt"}), (42, "split", "checklist", {"status_lines": ["a", "b"]}), (50, "full", "claude_window", {"prompt_text": "Bau mir ein System"}), (58, "solo", "speaker", {})]
        e = self.errs(self.plan(*late))
        self.assertIn("without any graphic", e)
        self.assertIn("directly after each other", e)
        self.assertIn("at least 4 in style", e)

    def test_text_cards_alone_are_not_enough(self):
        """Owner 2026-12-17: too little material, all the same."""
        ps = list(self.GOOD); ps[3] = (27, "full", "text_mask", {"title": "wort29"}); ps[7] = (55, "card", "stat_counter", {"title": "kalt"})
        self.assertIn("must SHOW something", self.errs(self.plan(*ps)))

    def test_a_working_screen_never_covers_the_cover_frame(self):
        ps = list(self.GOOD); ps[0] = (0, "split", "claude_window", {"prompt_text": "Bau mir ein System"})
        self.assertIn("panel 0", self.errs(self.plan(*ps)))

    def test_same_lines_twice(self):
        ps = list(self.GOOD); ps[3] = (27, "full", "claude_window", {"prompt_text": "Bau mir ein System", "status_lines": ["Idee", "Text"]})
        self.assertIn("its lines are the ones of panel", self.errs(self.plan(*ps)))

    def test_logo_does_not_split_the_screen(self):
        ps = list(self.GOOD); ps[1] = (12, "side", "brand_card", {"brand_name": "n8n"})
        self.assertIn("a side scene can only show", self.errs(self.plan(*ps)))

    def test_split_needs_something_that_fills_it(self):
        for t, x in (("strike_card", {"brand_name": "Blind bauen", "subtitle": "erst testen"}), ("prompt_bar", {"prompt_text": "Bau mir eine App"}), ("flow", {"status_lines": ["a", "b"]})):
            ps = list(self.GOOD); ps[5] = (42, "split", t, x)
            self.assertIn("not enough for 40 %", self.errs(self.plan(*ps)), t)
        ps = list(self.GOOD); ps[1] = (12, "card", "prompt_bar", {"prompt_text": "Bau mir eine App"})
        self.assertEqual(self.errs(self.plan(*ps)), "")

    def test_contrast_card_waits_for_the_word(self):
        w = [dict(x) for x in self.W]; w[15]["word"], w[20]["word"] = "Automatik", "Ergebnis"   # the card runs from #12 to #18
        st = scenes.stage_of(self.CLOSE)
        def plan(sub):
            q = list(self.GOOD); q[1] = (12, "card", "strike_card", {"brand_name": "Mehr Zeit", "subtitle": sub}); return self.plan(*q)
        self.assertIn("gives the answer away", "\n".join(plan_beats.validate(plan("Ergebnis"), w, None, True, st)[0]))
        self.assertEqual(plan_beats.validate(plan("Automatik"), w, None, True, st)[0], [])
        self.assertEqual(scenes.build(plan("Automatik"), w, st, None)[1]["line_secs"], [round(w[15]["start_sec"], 2)])

    def test_no_generated_pictures(self):
        """Refused for new plans, also when the picture already exists; finished videos still render."""
        for x in ({"image_prompt": "a pile of coins", "title": "Geld"}, {"src": "/public/job/gen/ab12.png", "title": "Geld"}):
            ps = list(self.GOOD); ps[5] = (42, "split", "ui_screenshot", x)
            self.assertIn("generated pictures are not used", self.errs(self.plan(*ps)))
            old = plan_beats.validate(self.plan(*ps), self.W, None, False, scenes.stage_of(self.CLOSE))[0]
            self.assertNotIn("generated pictures", "\n".join(old))

    def setUp(self):
        self._waiting = scenes.WAITING_SKINS, scenes.WAITING_PANELS
        scenes.WAITING_SKINS = scenes.WAITING_PANELS = ()

    def tearDown(self):
        scenes.WAITING_SKINS, scenes.WAITING_PANELS = self._waiting

    def test_a_look_waits_for_the_owner(self):
        scenes.WAITING_SKINS = ("studio",)
        self.assertIn("wait for the yes", self.errs(self.plan(*self.GOOD, skin="studio")))
        self.assertEqual(self.errs(self.plan(*self.GOOD, skin="glass")), "")
        by_hand = plan_beats.validate(self.plan(*self.GOOD, skin="studio"), self.W, None, False, scenes.stage_of(self.CLOSE))[0]
        self.assertNotIn("wait for the yes", "\n".join(by_hand))

    def test_trend_only_shows_a_spoken_movement(self):
        w = [dict(x) for x in self.W]; w[29]["word"], w[30]["word"] = "Preis", "fällt"
        st = scenes.stage_of(self.CLOSE)
        def e(d, ws):
            ps = list(self.GOOD); ps[3] = (27, "full", "trend", {"title": "Preis fällt", "direction": d})
            return "\n".join(plan_beats.validate(self.plan(*ps), ws, None, True, st)[0])
        self.assertEqual(e("down", w), "")
        self.assertIn("is not said there", e("up", w))
        self.assertIn("is not said there", e("down", self.W))
        ps = list(self.GOOD); ps[3] = (27, "full", "trend", {"title": "Preis fällt", "direction": "down"})
        self.assertEqual(scenes.build(self.plan(*ps), w, st, None)[3]["direction"], "down")

    def test_reveal_opens_with_the_voice(self):
        x = {"status_lines": ["Idee eins", "Idee zwei"]}
        ps = list(self.GOOD); ps[3] = (27, "full", "reveal", x)
        self.assertIn("line_words", self.errs(self.plan(*ps)))
        ps[3] = (27, "full", "reveal", {**x, "line_words": [28, 31]})
        self.assertEqual(self.errs(self.plan(*ps)), "")

    def test_captions_follow_the_mood(self):
        self.assertIn("goes with captions", self.errs(self.plan(*self.GOOD, mood="drive", captions="key")))
        self.assertEqual(self.errs(self.plan(*self.GOOD, mood="drive", captions="karaoke")), "")

    def test_shot_sizes_keep_the_head(self):
        for f in (self.CLOSE, self.LOW_HEAD, self.FAR):
            st, face = scenes.stage_of(f), f["full"]["face"]
            for name, c in scenes.frames_of(st, f).items():
                self.assertLessEqual(c["y"], face["y0"], name)
                self.assertGreaterEqual(c["y"] + c["h"], face["y1"], name)
                self.assertTrue(0 <= c["x"] and c["x"] + c["w"] <= 1.0001 and 0 <= c["y"] and c["y"] + c["h"] <= 1.0001, name)
                self.assertLessEqual((face["y1"] - c["y"]) / c["h"] * 1920, max(st["caption_y"] - 40, (face["y1"]) * 1920 + 1), name)

    def test_camera_stands_still(self):
        """Owner 2026-12-17: far too much zooming in and out."""
        w = words("Eins zwei drei vier. " * 24)   # 48 s
        plan = {"analysis": {"peak": 40}, "hook_band_text": "Hallo", "panels": [{"word_index": 0, "layout": "solo", "type": "speaker"}]}
        win = scenes.times(plan, w, w[-1]["end_sec"])
        self.assertEqual(len(scenes.shots(plan, w, win, [], None)), 1)   # no cut to hide, no change
        cuts = [scenes.start_of(w, i, []) for i in range(4, len(w), 4)]
        sh = scenes.shots(plan, w, win, cuts, None)
        self.assertGreater(len(sh), 2)
        for a, b in zip(sh, sh[1:]):
            self.assertGreaterEqual(b["t"] - a["t"], scenes.SHOT_HOLD - 0.01)
            self.assertTrue(any(abs(b["t"] - c) < 0.05 for c in cuts), b)
        self.assertLessEqual(sum(x["size"] == "close" for x in sh), 1)

    def test_a_change_of_size_hides_the_bigger_jump(self):
        w = words("Eins zwei drei vier. " * 24)
        plan = {"analysis": {}, "hook_band_text": "Hallo", "panels": [{"word_index": 0, "layout": "solo", "type": "speaker"}]}
        win = scenes.times(plan, w, w[-1]["end_sec"])
        cuts = [scenes.start_of(w, i, []) for i in range(4, len(w), 4)]
        first = scenes.shots(plan, w, win, cuts, None)[1]["t"]
        later = next(c for c in cuts if c > first + 0.5)
        self.assertAlmostEqual(scenes.shots(plan, w, win, cuts, None, {first: 10, later: 70})[1]["t"], later, places=2)
        self.assertIn("(70 px)", "".join(scenes.jump_brief(w, {first: 10, later: 70})))
        self.assertEqual(scenes.jump_brief(w, {first: 10}), [])

    def test_nothing_ever_lies_on_the_face(self):
        for f in (self.CLOSE, self.LOW_HEAD, self.FAR, None):
            st = scenes.stage_of(f)
            free = scenes.slots(st)
            self.assertTrue(free)
            for name, r in free.items():
                self.assertFalse(scenes.overlaps(r, st["face"]), name)
                self.assertGreaterEqual(r["y"], 288); self.assertLessEqual(r["y"] + r["h"], 1500)
                self.assertFalse(r["y"] < st["caption_y"] < r["y"] + r["h"], "covers the caption")
        self.assertEqual(set(scenes.slots(scenes.stage_of(self.LOW_HEAD))), {"top"})
        self.assertIn("left", scenes.slots(scenes.stage_of(self.FAR)))

    def test_split_all_the_way_is_refused(self):
        p = self.plan(*[(i * 13, "split", t, {"status_lines": ["a", "b"]}) for i, t in enumerate(["checklist", "flow", "checklist", "flow", "checklist"])])
        e = self.errs(p)
        self.assertIn("three times in a row", e); self.assertIn("solo takes 0%", e)

    def test_cta_place_is_kept_free(self):
        p = self.plan(*self.GOOD[:-1], (61, "card", "label", {"title": "Kalt testen"}), cta_text="Schreib „KALT“ in die Kommentare")
        self.assertIn("CTA bar", self.errs(p))

    def test_seconds_and_pixels(self):
        st = scenes.stage_of(self.CLOSE)
        sc = scenes.build(self.plan(*self.GOOD), self.W, st, None)
        self.assertEqual(sc[0]["start"], 0); self.assertEqual(sc[-1]["end"], round(self.W[-1]["end_sec"], 4))
        self.assertTrue(all(a["end"] == b["start"] for a, b in zip(sc, sc[1:])))
        self.assertEqual(sc[1]["rect"], scenes.slots(st)["low"])

    def test_peak_is_shown_whole(self):
        p = self.plan(*self.GOOD); p["analysis"]["peak"] = 13
        self.assertIn("strongest moment", self.errs(p))

    def test_scene_changes_on_the_cut_next_to_its_word(self):
        w = [{"word": "a", "start_sec": 0.0, "end_sec": 1.0}, {"word": "b", "start_sec": 1.3, "end_sec": 1.6}]
        self.assertAlmostEqual(scenes.start_of(w, 1, [1.1]), 1.1, 2)    # one jump, not two
        self.assertAlmostEqual(scenes.start_of(w, 1, []), 1.2, 2)       # 0.1 s early, the eye is there when it is said
        w[1]["start_sec"] = 1.02
        self.assertGreaterEqual(scenes.start_of(w, 1, []), 1.0 - 1 / 60)   # never into the word before

    def test_pauses_are_measured_on_the_raw_clip(self):
        r = [{"start": 10.0, "end": 11.0}, {"start": 12.5, "end": 14.0}]
        self.assertAlmostEqual(speech_profile.raw_time(1.0, r, end=True), 11.0)
        self.assertAlmostEqual(speech_profile.raw_time(1.0, r), 12.5)
        self.assertEqual(speech_profile.real_pause([1] * 8000 * 14, 11.0, 12.5, -20), 1.5)
        self.assertIsNone(speech_profile.real_pause([9000] * 8000 * 14, 11.0, 12.5, -20))   # somebody speaks in between: another take

    def test_text_card_goes_with_its_sentence(self):
        w = words("Eins zwei drei vier. Fuenf sechs sieben acht neun zehn elf zwoelf dreizehn vierzehn fuenfzehn sechzehn.")
        p = {"panels": [{"word_index": 0, "layout": "card", "type": "label", "title": "Kurz"}, {"word_index": 14, "layout": "solo", "type": "speaker"}]}
        t = scenes.times(p, w, w[-1]["end_sec"])
        self.assertLess(t[0][1], w[14]["start_sec"] - 0.4); self.assertGreaterEqual(t[0][1], 1.5)
        self.assertEqual(t[0][1], t[1][0])

    def test_label_that_repeats_the_caption_is_refused(self):
        p = self.plan(*self.GOOD); p["panels"][1].update(type="label", title="wort13 wort12?")
        self.assertIn("repeats the words", self.errs(p))

    def test_nothing_is_said_twice(self):
        def r(*ps, **k):
            full = [{"word_index": i, "layout": "card", **p} for i, p in enumerate(ps)]
            return " ".join(scenes.repeats({"panels": full, **k}, [(i * 3, i * 3 + 3) for i in range(len(ps))], k.pop("at", None)))
        a, b = {"type": "label", "title": "Kalt testen"}, {"type": "label", "title": "Erst danach zahlen"}
        self.assertEqual(r(a, b), "")
        self.assertIn("repeats panel 0", r(a, {"type": "stat_counter", "title": "kalte teste"}))
        self.assertIn("hook text", r(b, a, hook_band_text="Immer kalt testen"))
        self.assertIn("say the same", r({"type": "label", "title": "Alles im Hintergrund", "subtitle": "im Hintergrund"}))
        self.assertIn("CTA bar", " ".join(scenes.repeats({"panels": [{"word_index": 0, "layout": "split", "type": "prompt_bar", "prompt_text": "kalt"}],
                                                          "cta_text": "Schreib \"kalt\" in die Kommentare"}, [(0, 5)], 2.0)))

    def test_landscape_recordings_stand_above_the_speaker(self):
        for name, bad in (("liste-a1b2c3.mp4", True), ("liste-a1b2c3-hoch.mp4", False), ("challenge-vollbild-a1b2c3.mp4", False)):
            self.assertEqual(scenes.wide_own({"src": f"/public/x/own/{name}"}), bad, name)
        self.assertFalse(scenes.wide_own({"src": "/public/x/gen/bild.png"}))

    def test_old_plans_are_not_mixed(self):
        self.assertFalse(scenes.is_mixed({"panels": [{"word_index": 0, "type": "brand_card"}]}))


class Hooks(unittest.TestCase):
    W = Plan.W

    def why(self, text):
        return hook_lab.reject(text, self.W, plan_beats.spoken_numbers(self.W))

    def test_knock_outs(self):
        self.assertIsNone(self.why("Webseite für 20 € gebaut"))
        self.assertIn("never spoken", self.why("Webseite für 25 € gebaut"))
        self.assertIn("copies", self.why("Eine Agentur wollte"))
        self.assertIn("length", self.why("Das hier ist eine viel zu lange Zeile für das Band"))

    def test_untrue_or_wrong_language_never_wins(self):
        def c(total, truth, lang, by="F1"):
            return {"by": by, "total": total, "scores": {"truth": truth, "language": lang}}
        self.assertEqual(hook_lab.pick([c(9, 4, 10), c(8, 10, 6), c(5, 8, 9)])["total"], 5)
        self.assertEqual(hook_lab.pick([c(7, 9, 9), c(7, 9, 9, "planner")])["by"], "planner")
        self.assertIsNone(hook_lab.pick([c(9, 4, 10)]))


class WordFix(unittest.TestCase):
    def test_panel_may_use_the_word_before_its_caption_fix(self):
        """"Ein" -> "Eine" in word_fixes used to reject every plan whose panel still said "Ein"."""
        import argparse, contextlib, io
        old = plan_beats.ROOT
        with tempfile.TemporaryDirectory() as d:
            job = Path(d) / "projects/j"; job.mkdir(parents=True)
            (job / "word_timings.json").write_text(json.dumps(words("Ein Agentur wollte viel Geld von mir haben.")))
            (job / "p.json").write_text(json.dumps({"word_fixes": {"0": "Eine"}, "panels": [{"word_index": 0, "word": "Ein", "type": "nope"}]}))
            plan_beats.ROOT, buf = Path(d), io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                  for _ in range(2):   # make_reel applies a plan again after auto_plan did
                    plan_beats.cmd_apply(argparse.Namespace(job="j", plan=str(job / "p.json"), public_dir=d, profile="default"))
            finally:
                plan_beats.ROOT = old
        self.assertIn("unknown type", buf.getvalue())       # the plan is still checked ...
        self.assertNotIn("expects word", buf.getvalue())    # ... but not rejected for the fixed word


class Flow(unittest.TestCase):
    def test_station_length(self):
        def ok(*st):
            return "flow needs" not in "\n".join(plan_beats.validate({"panels": [{"word_index": 0, "type": "flow", "status_lines": list(st)}]}, Plan.W, None)[0])
        self.assertTrue(ok("Design", "Backend", "Analyse"))
        for bad in (("Design",), ("Schreiben", "Verschicken", "Antworten", "Anzeige"), ("a", "b", "c", "d", "e")):
            self.assertFalse(ok(*bad), bad)


class HookLift(unittest.TestCase):
    R = [{"source": "s", "start": 0.0, "end": 2.0}, {"source": "s", "start": 5.0, "end": 9.0}, {"source": "s", "start": 12.0, "end": 14.0}]
    T = {"words": [{"type": "word", "text": t, "start": s, "end": s + 0.4} for t, s in (
        ("Eins", .2), ("zwei.", .8), ("Drei", 5.2), ("vier.", 5.8), ("Fünf", 7.0), ("sechs.", 7.6), ("Sieben", 12.2), ("acht.", 12.8))]}

    def test_nothing_lost_nothing_twice(self):
        words = hook_lift.kept_words(self.T, self.R)
        sents = hook_lift.sentences(words)
        total = sum(r["end"] - r["start"] for r in self.R)
        for k in range(1, len(sents)):
            new = hook_lift.lift(self.R, words, sents[k])
            got = [w["text"] for w in hook_lift.kept_words(self.T, new)]
            want = [words[i]["text"] for s in [sents[k]] + sents[:k] + sents[k + 1:] for i in s]
            self.assertEqual(got, want)
            self.assertAlmostEqual(sum(r["end"] - r["start"] for r in new), total, places=2)

    def test_no_pause_no_lift(self):
        t = {"words": [dict(w) for w in self.T["words"]]}
        t["words"][4]["start"] = 6.22
        words = hook_lift.kept_words(t, self.R)
        self.assertFalse(hook_lift.separable(words, hook_lift.sentences(words)[2]))


class Opening(unittest.TestCase):
    def test_judge(self):
        j = verify_opening.judge
        self.assertEqual(j([0.04, 0.05], 0.15), [])
        self.assertIn("open from frame 2", j([0.26, 0.26, 0.16], 0.1)[0])   # measured on a real clip
        self.assertIn("no face", j([None], 0.1)[0])
        self.assertIn("first word", j([0.04], 0.8)[0])


class SecondOpinion(unittest.TestCase):
    A = [{"word": w, "start_sec": s, "end_sec": s + .3, "p": p} for w, s, p in (
        ("wieder", .8, .95), ("raten,", 1.2, .93), ("weil", 1.9, .68), ("eine", 2.2, .66), ("App", 2.5, .9), ("mit", 2.8, .63), ("dir", 3.1, .9), ("wirklich", 3.4, .99))]
    B = [{"word": w, "start_sec": s, "end_sec": s + .3, "p": .9} for w, s in (
        ("wieder", .8), ("raten,", 1.2), ("welche", 1.9), ("App", 2.4), ("-Idee", 2.7), ("wirklich", 3.4))]

    def test_misheard_hook(self):
        b = second_opinion.join_hyphens(self.B)
        c, = second_opinion.conflicts(self.A, b)
        got = second_opinion.merged(self.A, b, c, "welche App-Idee")
        self.assertEqual([w["word"] for w in got], ["welche", "App-Idee"])
        self.assertTrue(all(x["start_sec"] < x["end_sec"] for x in got))
        self.assertIsNone(second_opinion.merged(self.A, b, c, "welche Geschäftsidee"))    # nobody heard that

    def test_splices(self):
        got = second_opinion.splices("raten, weil eine App mit dir".split(), "erraten, welche App-Idee".split())
        self.assertIn("raten, welche App-Idee", got)
        self.assertEqual(len(got), len(set(got)))

    def test_sure_words_are_left_alone(self):
        sure = [{**w, "p": .95} for w in self.A]
        self.assertEqual(second_opinion.conflicts(sure, self.B), [])


class Retakes(unittest.TestCase):
    """raw video6, 2026-12-16: "R...," (cut-off word with a comma) was not seen as broken, both bad takes stayed in."""

    def kept(self, text, pauses=()):
        t, ws = 0.0, []
        for i, w in enumerate(text.split()):
            ws.append({"text": w, "start": t, "end": t + 0.3, "type": "word"}); t += 0.35 + (2.0 if i in pauses else 0)
        w = cut_planner.load_words({"words": ws})
        cut_planner.mark_fillers(w); cut_planner.mark_retakes(w)
        return " ".join(x.text for x in w if not x.drop), w

    def test_cut_off_word_with_comma(self):
      for pauses in ((5, 19), (5, 18), (5, 15, 19)):
        out, w = self.kept("Eine Rolle, die deinen eigenen R..., eine Rolle, die deinen eigenen Code prüft und Schwachstellen findet, "
                           "bevor du sie f..., bevor du sie merkst.", pauses=pauses)
        self.assertEqual(out, "eine Rolle, die deinen eigenen Code prüft und Schwachstellen findet, bevor du sie merkst.")

    def test_broken_word_left_over_is_reported(self):
        _, w = self.kept("Ich erzähle dir heute von einem ganz besonderen Erlebni-- und danach machen wir einfach weiter.")
        self.assertIn("BROKEN-OFF", "\n".join(cut_planner.self_eval([{"start": 0, "end": 5}], 6, w)))


class Looks(unittest.TestCase):
    SRC = (ROOT / "remotion/src/motion/looks.ts").read_text()

    @staticmethod
    def contrast(a, b):
        def lum(h):
            c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            r, g, b_ = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b_
        hi, lo = sorted((lum(a), lum(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    def test_every_look_is_readable(self):
        rows = re.findall(r"^  (\w+): \{ fill: \"(#\w+)\".*?textOnLight: \"(#\w+)\", textOnDark: \"(#\w+)\", light: (\[.*?\]), dark: (\[.*?\])", self.SRC, re.M)
        self.assertEqual({r[0] for r in rows}, {t["look"] for t in plan_beats.TOPICS.values()})
        for name, fill, on_light, on_dark, light, dark in rows:
            self.assertGreaterEqual(min(self.contrast(on_light, c) for c in json.loads(light)), 4.5, name)
            self.assertGreaterEqual(min(self.contrast(on_dark, c) for c in json.loads(dark)), 4.5, name)
            self.assertGreaterEqual(self.contrast(fill, "#FFFFFF"), 4.0, name)   # large white text on the accent card


class ChecklistTiming(unittest.TestCase):
    def test_line_words_become_seconds_or_are_dropped(self):
        def go(lw):
            panels = [{"word_index": 0, "type": "checklist", "status_lines": ["a", "b"], "line_words": lw},
                      {"word_index": 8, "type": "brand_card", "brand_name": "Agentur"}]
            _, warns, args = plan_beats.validate({"panels": panels}, Plan.W, None)
            return args[0].split("|")[-1], any("line_words" in w for w in warns)
        self.assertEqual(go([1, 4]), ("0.50;2.00", False))
        for bad in ([4, 1], [1], [1, 9], ["1", 2]):
            self.assertEqual(go(bad), ("a;b", True), bad)


class Credits(unittest.TestCase):
    def test_daily_cap_and_planner_note(self):
        with tempfile.TemporaryDirectory() as d:
            old, gen_images.CACHE = gen_images.CACHE, Path(d)
            try:
                import datetime as dt
                for i, day in enumerate((dt.date.today().isoformat(), dt.date.today().isoformat(), "2020-01-01")):
                    (Path(d) / f"{i}.json").write_text(json.dumps({"credits": 4, "created": day + "T10:00:00"}))
                (Path(d) / "broken.json").write_text("{")
                self.assertEqual(gen_images.spent_today(), 8)
            finally:
                gen_images.CACHE = old

    def test_paid_path_without_paying(self):
        """The whole image branch with a fake `higgsfield`: caps, look palette, and money on record even if the download dies."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / "bin").mkdir(); (d / "projects/real-job").mkdir(parents=True)
            png = d / "src.png"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", str(png)], check=True)
            for name, body in (("higgsfield", 'echo "$@" >> "%s/calls"; case "$2" in cost) echo \'{"credits": 4}\';; *) cat "%s/answer";; esac' % (d, d)),
                               ("ocr", 'echo \'{"legible": false, "lines": []}\'')):
                (d / "bin" / name).write_text("#!/bin/sh\n" + body + "\n"); (d / "bin" / name).chmod(0o755)
            keep = {k: getattr(gen_images, k) for k in ("CACHE", "OCR_BIN", "ROOT", "urllib", "_urls", "config")}
            path = os.environ["PATH"]
            try:
                os.environ["PATH"] = f"{d}/bin:{path}"
                gen_images.CACHE, gen_images.OCR_BIN, gen_images.ROOT = d / "cache", d / "bin/ocr", d
                gen_images._urls = lambda o: [o["url"]]
                gen_images.config = lambda p: {**gen_images.DEFAULTS, "enabled": True, "max_credits_per_video": 8, "max_credits_per_day": 10}

                def go(url, *subjects):
                    (d / "answer").write_text(json.dumps({"url": url}))
                    plan = {"panels": [{"type": "ui_screenshot", "word_index": i, "title": "T", "image_prompt": s} for i, s in enumerate(subjects)]}
                    gen_images.run(plan, "real-job", d / "public", "default", "cobalt")
                    return [p["type"] for p in plan["panels"]]
                self.assertEqual(go("file:///gone.png", "a cup"), ["pixel_terminal"])            # paid, download failed ...
                self.assertEqual(gen_images.spent_today(), 4)                                    # ... but on record
                self.assertEqual(go(png.as_uri(), "a box", "a lamp"), ["ui_screenshot", "pixel_terminal"])   # 4+4 = video cap
                self.assertEqual(gen_images.spent_today(), 8)
                self.assertEqual(go(png.as_uri(), "a box"), ["ui_screenshot"])                   # cache: free
                self.assertEqual(gen_images.spent_today(), 8)
                (d / "projects/real-job/gen_images.json").unlink()
                self.assertEqual(go(png.as_uri(), "a tree"), ["pixel_terminal"])                 # day cap 10: 8+4 is too much
                # a later video without credits: the picture nobody used lately is offered and costs nothing
                (d / "projects/real-job/gen_images.json").unlink()
                self.assertIn("- a box", gen_images.planner_note("other-job", "default"))
                os.environ["VE_IMAGE_CREDITS"] = "1"
                self.assertEqual(go(png.as_uri(), "a box", "a car"), ["ui_screenshot", "pixel_terminal"])
                self.assertEqual(gen_images.spent_today(), 8)
                self.assertNotIn("- a box", gen_images.planner_note("other-job", "default"))   # real-job shows it now
                self.assertIn("cobalt blue", (d / "calls").read_text()); self.assertNotIn("terracotta", (d / "calls").read_text())
            finally:
                os.environ["PATH"] = path; os.environ.pop("VE_IMAGE_CREDITS", None)
                for k, v in keep.items():
                    setattr(gen_images, k, v)

    def test_planner_note(self):
        """Owner 2026-12-17: no generated pictures; the planner is not even told that they could be made."""
        self.assertEqual(gen_images.planner_note("_test-x", "default"), "")
        self.assertFalse(gen_images.config("default")["enabled"])


class FrozenPanel(unittest.TestCase):
    """A panel that stands still is sent to the reviser; only if it stays does a person have to look."""

    def go(self, renders_until_ok: int) -> dict:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); job = d / "projects/j"
            for x in ("pipeline", "profiles", "projects/j", "w/outputs", "w/logs", "w/jobs"):
                (d / x).mkdir(parents=True)
            shutil.copy2(ROOT / "pipeline/make_reel.py", d / "pipeline")
            shutil.copy2(ROOT / "pipeline/own_media.py", d / "pipeline")
            (d / "profiles/default.json").write_text("{}")
            (job / "job.json").write_text('{"status": "stage1-verified"}')
            (job / "plan.json").write_text('{"panels": []}'); (job / "word_timings.json").write_text("[]"); (job / "opening.json").write_text('{"findings": []}')
            ok = "import sys; sys.exit(0)"
            stubs = {"plan_beats.py": ok, "second_opinion.py": ok, "verify_opening.py": ok, "hook_lab.py": ok, "recording_notes.py": ok,
                     "revise.py": f"import sys; open({str(d / 'asked')!r}, 'a').write(sys.argv[-1] + chr(10))",
                     "visual_review.py": f"import json; open({str(job / 'visual_review.json')!r}, 'w').write(json.dumps(dict(status='ok', findings=[])))",
                     "render_reel.py": f"""import json, os
n = {str(d / 'n')!r}; k = (int(open(n).read()) if os.path.exists(n) else 0) + 1; open(n, 'w').write(str(k))
f = {str(d / 'w/outputs/j.final.mp4')!r}; open(f, 'w').write('x')
bad = k < {renders_until_ok}
json.dump(dict(status='FAIL' if bad else 'PASS', video_mtime=os.path.getmtime(f), freezes_top_region=[[11.6, 13.6]] if bad else [],
               holds=[dict(panel='brand_card', start=10.8, end=14.6, ok=True)]), open({str(job / 'motion_m8.json')!r}, 'w'))"""}
            for n, body in stubs.items():
                (d / "pipeline" / n).write_text(body)
            env = {**os.environ, "VE_WORK": str(d / "w"), "VE_LOGS": str(d / "w/logs"), "VE_JOBS": str(d / "w/jobs"), "VE_PY": SYS_PY}
            subprocess.run([SYS_PY, str(d / "pipeline/make_reel.py"), "--job", "j", "--auto"], env=env, capture_output=True, text=True, timeout=60)
            res = json.loads((job / "result.json").read_text())
            res["asked"] = (d / "asked").read_text() if (d / "asked").exists() else ""
            return res

    def test_revised_then_done(self):
        r = self.go(2)
        self.assertEqual(r["state"], "done"); self.assertIn("brand_card panel stands still from 11.6", r["asked"])

    def test_stays_frozen(self):
        self.assertEqual(self.go(99)["state"], "needs_review")


class RecordingNotes(unittest.TestCase):
    def test_only_what_both_readings_quote_word_for_word(self):
        import recording_notes as rn
        w = [{"word": x, "start_sec": i, "end_sec": i + 1} for i, x in enumerate("Wenn du dein Startkapital hast. Schreib mir Flow.".split())]
        s = rn.sentences(w)
        self.assertEqual([t for t, _ in s], [0, 5])
        slip = {"quote": "dein Startkapital", "meant": "Wenn du kein Startkapital hast.", "why": "x"}
        made_up = {"quote": "mein Startkapital", "meant": "y", "why": "x"}
        once = {"quote": "Schreib mir", "meant": "Schreib uns Flow.", "why": "x"}
        got = rn.agree([{"slips": [slip, made_up, once]}, {"slips": [slip, made_up]}], s)
        self.assertEqual([(g["t"], g["meant"]) for g in got], [(0, "Wenn du kein Startkapital hast.")])
        same = {"quote": "Schreib mir Flow", "meant": "Schreib mir „Flow“.", "why": "x"}   # only punctuation: nobody has to record that again
        self.assertEqual(rn.agree([{"slips": [same]}] * 2, s), [])


class OwnMedia(unittest.TestCase):
    def test_recordings_beside_the_clip(self):
        import own_media
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); pub = t / "public"; clip = t / "video12.MOV"; clip.write_bytes(b"x")
            self.assertEqual(own_media.collect(clip, "j", pub), ([], []))
            d = t / "video12-ekran"; d.mkdir()
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x640:d=1:r=25", str(d / "Umsatz Liste.mov")], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x64:d=1:r=1", "-frames:v", "1", str(d / "Screenshot.png")], check=True)
            (d / "kaputt.mp4").write_bytes(b"half")
            before = {p.name: p.read_bytes() for p in d.iterdir()}
            added, problems = own_media.collect(clip, "j", pub)
            self.assertEqual(len(added), 2); self.assertEqual(len(problems), 1); self.assertIn("kaputt.mp4", problems[0])
            self.assertEqual(sorted(added), own_media.listed(pub, "j"))   # nothing half-written is offered
            film = next(x for x in added if "Umsatz-Liste" in x)
            self.assertTrue(film.endswith("-hoch.mp4")); self.assertFalse(any("-hoch" in x for x in added if x != film))
            self.assertGreater(batch_queue.seconds_of(pub / film[len("/public/"):]), 9.5)   # short recordings repeat
            self.assertEqual(own_media.collect(clip, "j", pub)[0], [])    # taken over once
            self.assertEqual(before, {p.name: p.read_bytes() for p in d.iterdir()})


class PlanLimits(unittest.TestCase):
    def test_stock_clips_and_a_third_strike_are_refused(self):
        w = [{"word": f"Wort{i}x", "start_sec": i * 1.0, "end_sec": i + 0.9} for i in range(24)]
        strike = {"type": "strike_card", "brand_name": "Alt", "subtitle": "neu"}
        brand = {"type": "brand_card", "brand_name": "Ding"}
        seq = [strike, brand, strike, brand, strike]
        plan = {"panels": [{**p, "word_index": i * 4} for i, p in enumerate(seq)]}
        self.assertTrue(any("strike_card is used more than twice" in e for e in plan_beats.validate(plan, w, None, new=True)[0]))
        self.assertEqual(plan_beats.validate(plan, w, None)[0], [])   # a finished video can still be rendered again
        plan["panels"][4] = {"type": "ui_screenshot", "src": "/public/shared-mockups/videos/a.mp4", "word_index": 16}
        errs = plan_beats.validate(plan, w, None, new=True)[0]
        self.assertEqual(len(errs), 1); self.assertIn("stock clip", errs[0])


class Share(unittest.TestCase):
    def test_credits_are_shared_between_waiting_videos(self):
        import sqlite3
        c = sqlite3.connect(":memory:"); c.execute(batch_queue.SCHEMA)
        old = gen_images.spent_today, gen_images.config
        gen_images.config = lambda p: {**gen_images.DEFAULTS, "max_credits_per_video": 10, "max_credits_per_day": 100}
        try:
            for waiting, spent, want in ((1, 0, 10), (50, 0, 2), (20, 0, 5), (50, 99, 1), (5, 100, 0)):
                c.execute("DELETE FROM jobs")
                c.executemany("INSERT INTO jobs(job,src,fp,profile,added) VALUES(?,'x',?,'default','x')", [(f"j{i}", str(i)) for i in range(waiting)])
                gen_images.spent_today = lambda s=spent: s
                self.assertEqual(batch_queue.image_share(c, "default"), want, (waiting, spent))
        finally:
            gen_images.spent_today, gen_images.config = old


class Websites(unittest.TestCase):
    def test_every_site_has_a_sign_for_the_address_bar(self):
        import brand_sites, brand_logos
        if not brand_logos.ICON_DIR.is_dir():
            self.skipTest("Simple Icons not vendored in $VE_WORK/vendor/simple-icons (see README)")
        for k in brand_sites.SITES:
            self.assertTrue(k in brand_sites.OWN or (brand_logos.ICON_DIR / f"{k}.svg").exists(), k)   # a missing file stops the render

    def test_own_site_is_heard(self):
        import brand_sites
        ws = [{"word": w} for w in "Es gibt eine Seite namens Trust MRR.".split()]
        self.assertTrue(brand_sites.spoken("trustmrr", ws))
        self.assertFalse(brand_sites.spoken("trustmrr", ws[:5]))


class Queue(unittest.TestCase):
    """The real runner, with make_reel.py replaced by a script that writes the result we want."""

    FAKE = '''import argparse, json, os, pathlib, sys
ap = argparse.ArgumentParser()
for f in ("--job", "--raw", "--profile"): ap.add_argument(f)
ap.add_argument("--auto", action="store_true"); a = ap.parse_args()
root = pathlib.Path(__file__).resolve().parent.parent; j = root / "projects" / a.job; j.mkdir(parents=True, exist_ok=True)
with open(root / "calls", "a") as f: f.write(a.job + "\\n")
state = next((s for k, s in (("bad", "failed"), ("look", "needs_review")) if k in a.job), "done")
(j / "result.json").write_text(json.dumps({"state": state, "stages": {}, "next_action": None if state == "done" else "why", "outputs": {}}))
sys.exit({"done": 0, "needs_review": 10}.get(state, 1))
'''

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        for x in ("pipeline", "profiles", "work/inbox", "work/jobs", "work/logs"):
            (self.d / x).mkdir(parents=True)
        for f in ("batch_queue.py", "gen_images.py", "own_media.py"):
            shutil.copy(ROOT / "pipeline" / f, self.d / "pipeline" / f)
        (self.d / "pipeline/make_reel.py").write_text(self.FAKE)
        w = self.d / "work"
        self.env = {**os.environ, "VE_MAC_FREE_GB": "0", "VE_WORK": str(w), "VE_JOBS": str(w / "jobs"), "VE_LOGS": str(w / "logs")}

    def tearDown(self):
        shutil.rmtree(self.d)   # only this test's own temp folder

    def clip(self, name, tone):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=64x64:d=1:r={tone}", str(self.d / "work/inbox" / name)], check=True)

    def q(self, *args):
        return subprocess.run([SYS_PY, str(self.d / "pipeline/batch_queue.py"), *args], env=self.env, capture_output=True, text=True, timeout=120)

    def rows(self):
        import sqlite3
        c = sqlite3.connect(self.d / "work/queue/queue.db"); c.row_factory = sqlite3.Row
        return {re.sub(r"-[0-9a-f]{6}$", "", r["job"]): dict(r) for r in c.execute("SELECT * FROM jobs")}

    def test_inbox_to_report(self):
        self.clip("gut.mp4", 10); self.clip("bad.mp4", 11); self.clip("look.mp4", 12)
        shutil.copy(self.d / "work/inbox/gut.mp4", self.d / "work/inbox/kopie.mp4")
        (self.d / "work/inbox/kaputt.mp4").write_bytes(b"half a file")
        (self.d / "work/inbox/gut-ekran").mkdir(); self.clip("gut-ekran/liste.mp4", 13)   # belongs to gut.mp4, is no video of its own
        before = {p.name: p.stat().st_size for p in (self.d / "work/inbox").iterdir()}
        r = self.q("run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rows = self.rows()
        self.assertEqual({k: v["status"] for k, v in rows.items()}, {"gut": "done", "bad": "failed", "look": "needs_review"})
        self.assertEqual(len((self.d / "calls").read_text().split()), 4)   # bad: one retry, the others once
        self.assertEqual(before, {p.name: p.stat().st_size for p in (self.d / "work/inbox").iterdir()})
        self.assertIn("Hazır: 1 / 3", next((self.d / "work/queue").glob("rapor-*.md")).read_text())
        self.q("run")
        self.assertEqual(len((self.d / "calls").read_text().split()), 4)   # nothing is processed twice

    def test_general_failure_stops_the_queue(self):
        for i in range(5):
            self.clip(f"bad{i}.mp4", 10 + i)
        self.assertEqual(self.q("run").returncode, 2)
        self.assertEqual(len((self.d / "calls").read_text().split()), batch_queue.BREAKER)

    def test_interrupted_jobs_resume_but_not_forever(self):
        import sqlite3
        self.clip("gut.mp4", 10); self.clip("gut2.mp4", 11); self.q("add", *map(str, sorted((self.d / "work/inbox").iterdir())))
        c = sqlite3.connect(self.d / "work/queue/queue.db")
        c.execute("UPDATE jobs SET status='running'"); c.execute("UPDATE jobs SET interrupts=2 WHERE job LIKE 'gut2%'"); c.commit()
        self.q("run")
        self.assertEqual({k: v["status"] for k, v in self.rows().items()}, {"gut": "done", "gut2": "failed"})


class VisualReview(unittest.TestCase):
    """A review that did not run must never look like a pass."""

    def review(self, answer):
        job, video = "_test-r5-v8", Path(os.environ.get("VE_WORK", "/nonexistent")) / "outputs/_test-r5-v8.final.mp4"
        if not video.exists() or not (ROOT / "projects" / job / "package.json").exists():
            self.skipTest("no rendered test video")
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "claude"
            fake.write_text("#!/bin/sh\ncat >/dev/null\ncat <<'X'\n" + json.dumps({"type": "result", "result": answer}) + "\nX\n")
            fake.chmod(0o755)
            return subprocess.run([SYS_PY, str(ROOT / "pipeline/visual_review.py"), "--job", job, "--video", str(video), "--out", d + "/r.json"],
                                  env={**os.environ, "PATH": d + ":" + os.environ["PATH"]}, capture_output=True, text=True).returncode

    def test_exit_codes(self):
        f = {"t": 1, "panel": 0, "kind": "overlap", "what": "x", "fix": "y", "fix_by": "plan"}
        self.assertEqual(self.review('{"findings": []}'), 0)
        self.assertEqual(self.review(json.dumps({"findings": [{**f, "severity": "minor"}]})), 0)
        self.assertEqual(self.review(json.dumps({"findings": [{**f, "severity": "block"}]})), 2)
        self.assertEqual(self.review("I could not look at it"), 1)


@unittest.skipUnless((CASES / "hlg.mov").exists(), "fixtures not on this machine")
class Compose(unittest.TestCase):
    """Sync, HDR, rotation: every input must come out like the plain SDR original."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        for n, ext in (("sdr", "mov"), ("hlg", "mov"), ("rot", "mov")):
            r = subprocess.run([sys.executable, str(ROOT / "pipeline/compose_cut.py"), "--edl", str(CASES / "edl.json"), "--raw",
                                str(CASES / f"{n}.{ext}"), "--work", str(cls.d / n), "--out", str(cls.d / f"{n}.mp4")], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr[-800:]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)

    def test_exact_frame_grid_and_tags(self):
        for n in ("sdr", "hlg", "rot"):
            o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                           "stream=width,height,color_transfer,r_frame_rate,avg_frame_rate", "-of", "json", str(self.d / f"{n}.mp4")],
                                          capture_output=True, text=True).stdout)["streams"][0]
            self.assertEqual((o["width"], o["height"], o["color_transfer"], o["r_frame_rate"], o["avg_frame_rate"]),
                             (1080, 1920, "bt709", "30/1", "30/1"), n)

    def test_hdr_and_rotation_match_the_original(self):
        for n in ("hlg", "rot"):
            e = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(self.d / f"{n}.mp4"), "-i", str(self.d / "sdr.mp4"), "-lavfi", "psnr",
                                "-f", "null", "-"], capture_output=True, text=True).stderr
            self.assertGreater(float(re.search(r"average:([\d.]+)", e).group(1)), 40, n)

    def test_sync(self):
        r = subprocess.run([sys.executable, str(ROOT / "pipeline/verify_sync.py"), "--edl", str(self.d / "sdr/edl_render.json"), "--raw",
                            str(CASES / "sdr.mov"), "--video", str(self.d / "sdr.mp4")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
