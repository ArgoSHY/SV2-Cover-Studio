"""Feedback and retrospective actions never move the workflow or alter project policy."""
from pathlib import Path

from test_workflow import Fixture, wf, handoff, wav
import retrospective as retro


class RetrospectiveTest(Fixture):
    def setUp(self):
        super().setUp()
        self.addCleanup(setattr, retro, "WORK", retro.WORK)
        retro.WORK = self.work

    def note(self, kind="experience", mark="+", **fields):
        saved = retro.sign(self.job, kind, mark, action="adjust a vowel", observation="sounds clearer",
                           source="heard", scope="0.0–0.8", version="V02", **fields)
        return Path(saved["file"]).stem

    def test_lightweight_append_no_history_or_knowledge_read(self):
        before = self.flow().head
        original = wf.read
        def limited(path):
            self.assertIn(path.name, {"manifest.json", "job.json"})
            return original(path)
        wf.read = limited
        try:
            self.note()
            self.note("agent", "-")
        finally:
            wf.read = original
        self.assertEqual(self.flow().head, before)
        self.assertFalse(self.cli("next")["sv2_allowed"])

    def test_sign_scope_and_decision_history(self):
        self.base()
        handoff.snapshot(self.job, direction="bright")
        before = self.cli("next")
        experience = self.note(hypothesis="could be timing instead", environment="demo")
        problem = self.note("method", "~")
        other = self.note("capability", "?")
        self.assertEqual({r["id"] for r in retro.queue()["audit"]}, {problem, other})
        for id, outcome, reply in ((problem, "adopt", "yes"), (experience, "adopt", " "),
                                   ("invented", "defer", "yes"), (experience, "resolved", "yes")):
            with self.assertRaises(ValueError):
                retro.decide(self.job, id, outcome, reply=reply)
        retro.decide(self.job, problem, "resolved", reply="audited")
        retro.decide(self.job, experience, "defer", reply="later")
        retro.decide(self.job, experience, "adopt", reply="use this as a suggestion")
        self.assertEqual([r["id"] for r in retro.queue()["audit"]], [other])
        report = retro.report(self.job)
        row = next(x for x in report["signs"] if x["id"] == experience)
        self.assertEqual(row["status"], "adopt")
        self.assertEqual(len(row["decisions"]), 2)
        self.assertEqual(report["song"]["direction"], "bright")
        self.assertEqual(report["history"][-1]["kind"], "lyrics")
        self.assertIsNone(report["approvals"])
        self.assertFalse((self.job / "09_archive").exists())
        snapshot = retro.report(self.job, save=True)
        self.assertEqual(wf.read(self.job / snapshot["file"]), report)
        self.assertEqual(self.cli("next"), before)

    def test_stale_evidence_and_foreign_notes(self):
        path = "03_analysis/demo.wav"
        wav(self.job / path, 5)
        sign = self.note(evidence=[path])
        wav(self.job / path, 6)
        self.assertEqual(retro.report(self.job)["signs"][0]["issues"], [path])
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            retro.decide(self.job, sign, "adopt", reply="yes")
        with self.assertRaises(ValueError):
            self.note(evidence=["../00_original/song.wav"])
        with self.assertRaises(ValueError):
            retro.sign(self.job, "experience", "+", source="idea", action="x", observation="y")
        data = wf.read(self.job / retro.NOTES / (sign + ".json"))
        data["batch"] = "foreign"
        wf.create(self.job / retro.NOTES / "sign-copy.json", data)
        with self.assertRaisesRegex(ValueError, "Wrong sign batch"):
            retro.report(self.job)
