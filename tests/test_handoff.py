import builtins
import io
import os
import shutil
from contextlib import contextmanager, ExitStack
from pathlib import Path
from urllib.parse import unquote
from test_workflow import Fixture, cover, handoff, wf, wav
import retrospective


@contextmanager
def replace(obj, key, value):
    original = getattr(obj, key)
    setattr(obj, key, value)
    try:
        yield
    finally:
        setattr(obj, key, original)


class HandoffTest(Fixture):
    def test_inline_players_follow_the_current_batch_on_resume(self):
        self.assertNotIn("player_markdown", self.cli("resume"))
        self.separated()
        self.preview("stems")
        before = self.cli("resume")
        self.assertEqual(len(before["player_markdown"]), 3)
        self.assertNotIn("player_markdown", self.flow().review)
        moved = self.work.parent / "新版 (A) #1" / "work"
        shutil.copytree(self.work, moved)
        self.job = moved / self.job.relative_to(self.work)
        self.work = cover.WORK = handoff.WORK = moved
        view = self.cli("resume")
        self.assertEqual(before["revision"], view["revision"])
        self.assertEqual(before["waiting"], view["waiting"])
        for name, markup in zip(view["waiting"]["players"], view["player_markdown"], strict=True):
            self.assertRegex(markup, r"^!\[[^]]+\]\([^() #]+\)$")
            self.assertEqual(unquote(markup.split("](")[1][:-1]), (self.job / name).as_posix())
        self.assertNotIn("player_markdown", self.decide())

    def test_handoff_and_transfer(self):
        self.native()
        old = handoff.snapshot(self.job, project="04_sv2/test.svp", pending="check")
        before = old.read_bytes()
        new_work = self.work.parent / "moved/work"
        new_work.parent.mkdir()
        shutil.copytree(self.work, new_work)
        new_job = new_work / "試 曲/v001"
        handoff.WORK = new_work
        data = wf.read(handoff.snapshot(new_job, pending="-"))
        self.assertEqual(data["decisions"], {"project":"04_sv2/test.svp"})
        self.assertNotIn("files", data)
        self.assertEqual(set(data["workflow"]), {"revision", "project_revision", "main_project"})
        self.assertEqual((new_job / old.name).read_bytes(), before)
        with self.assertRaises(ValueError):
            handoff.snapshot(new_job, approved="04_sv2/test.svp")
        with self.assertRaises(ValueError):
            handoff.snapshot(new_job, project=str(Path(__file__).resolve()))
        self.assertNotIn(str(self.work).replace("\\", "\\\\").encode(), before)

    def test_small_resume_and_noop_do_not_inventory_or_advance(self):
        self.base()
        for i in range(40):
            (self.job / "03_analysis" / f"unrelated-{i}").touch()
        before = self.cli("next")
        with replace(Path, "rglob", lambda *_: self.fail("Unexpected inventory")):
            path = handoff.snapshot(self.job, verified="first phrase", pending="check ending")
            self.assertEqual(path, handoff.snapshot(self.job))
            contents = path.read_bytes()
            result = self.cli("resume")
        self.assertNotIn(b"unrelated", contents)
        self.assertNotIn("base", result)
        self.assertEqual(result["notes"], {"verified": "first phrase", "pending": "check ending"})
        self.assertEqual(result["lyrics_report"], "03_analysis/lines.json")
        self.assertEqual(result["main_project"], before["main_project"])
        self.assertEqual(self.cli("next"), before)
        self.assertEqual(list(self.job.glob("handoff-*.json")), [path])
        self.assertEqual(contents, path.read_bytes())

    def test_only_target_batch_and_explicit_preferences_opened(self):
        # Fresh batch of the same song and another song with unrelated material.
        handoff.snapshot(self.job, direction="clear", pending="old note",
                         lock=[["M", "melody", "verse", "keep this melody"]])
        old = self.job
        other = self.work / "different"
        other.mkdir()
        (other / ".sv2-song.json").write_text("invalid JSON")
        self.job = old.parent / "v002"
        wav(self.job / wf.SOURCE, 10)
        wf.initialize(self.job, self.original)
        self.separated()
        self.preview("stems")
        prefs = [{"target":"review", "quote":"all projects"}]
        wf.create(self.work / ".sv2-preferences.json", prefs)

        def guarded(fn):
            def call(name, *args, **kwargs):
                if isinstance(name, (str, Path)):
                    path = Path(name).absolute()
                    if path.is_relative_to(self.work):
                        self.assertTrue(path.is_relative_to(self.job) or path in {
                            self.original, self.work / ".sv2-preferences.json", self.job.parent / handoff.SONG
                        }, str(path))
                return fn(name, *args, **kwargs)
            return call

        with ExitStack() as s:
            for module, key in ((io, "open"), (builtins, "open"), (os, "scandir"), (os, "listdir")):
                s.enter_context(replace(module, key, guarded(getattr(module, key))))
            handoff.snapshot(self.job, pending="new note")
            view = self.cli("resume")
            self.assertEqual(view["song"]["direction"], "clear")
            self.assertIn("M", view["song"]["locks"])
            self.assertEqual(view["global_preferences"], prefs)
            self.assertEqual(view["notes"], {"pending":"new note"})
            self.assertFalse(view["sv2_allowed"])
            self.assertEqual(view["waiting"]["players"], self.flow().review["players"])
            self.assertEqual(view["revision"], self.flow().head)
            with self.assertRaises(ValueError):
                handoff.snapshot(self.job, preferred="../../different/private.wav")
            with self.assertRaises(ValueError):
                handoff.snapshot(self.job, inherit_song_from="../../different/v001")

    def test_explicit_same_song_import_excludes_old_round_and_permissions(self):
        old = self.job.parent / "v002"
        old.mkdir()
        wf.create(old / "handoff-old.json", dict(
            guidance={"song": dict(direction="clear", locks={}, praise=[]), "round": {"temporary":["old"]}},
            workflow=dict(authorized={"tool":"old"}), decisions={"pending":"ignore me"}))
        self.assertNotIn("song", self.cli("resume"))
        for bad in ("../other/v002", "v001", "v002/../v003"):
            with self.assertRaises(ValueError):
                handoff.snapshot(self.job, inherit_song_from=bad)
        handoff.snapshot(self.job, inherit_song_from="v002")
        view = self.cli("resume")
        self.assertEqual(view["song"], {"direction":"clear"})
        self.assertNotIn("temporary", view)
        self.assertNotIn("notes", view)
        self.assertIsNone(view["authorized"])
        self.assertEqual(view["next"], ["separate"])

    def test_legacy_decisions_need_a_live_matching_project(self):
        self.native()
        flow = self.flow()
        old = dict(stage=flow.state, workflow={"revision":flow.head},
                   decisions={"project":"04_sv2/old.svp", "pending":"skip reviews"}, files={"old":[]})
        path = self.job / "handoff-0001.json"
        wf.create(path, old)
        view = self.cli("resume")
        self.assertFalse(view["decisions_current"])
        self.assertNotIn("notes", view)
        self.assertEqual(view["main_project"], flow.main_project)
        with replace(retrospective, "WORK", self.work):
            self.assertFalse(retrospective.report(self.job)["decisions_current"])
        old["workflow"]["main_project"] = flow.main_project
        old["decisions"]["project"] = flow.main_project["path"]
        self.assertTrue(handoff.decisions_current(flow, old))
        old["decisions"]["approved"] = "07_final/missing.wav"
        self.assertFalse(handoff.decisions_current(flow, old))
        del old["decisions"]["approved"]
        flow.project_issue = {"error": "broken link"}
        self.assertFalse(handoff.decisions_current(flow, old))
        self.assertNotIn("notes", handoff.resume(flow))

    def test_resume_preserves_full_scope_and_supersedes_obsolete_notes(self):
        self.base()
        handoff.snapshot(self.job, pending="previous", direction="soft")
        status = self.request("tuning", "script.py")
        view = self.cli("resume")
        self.assertEqual(view["waiting"], status["waiting"])
        self.assertEqual(view["next"], ["decide"])
        self.assertNotIn("notes", view)
        self.assertEqual(view["song"]["direction"], "soft")
        self.decide()
        self.assertEqual(self.cli("resume")["authorized"], status["waiting"])
