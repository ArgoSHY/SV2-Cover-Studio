import shutil
from pathlib import Path
from test_workflow import Fixture, handoff, wf


class HandoffTest(Fixture):
    def test_handoff_and_transfer(self):
        (self.job / "04_sv2").mkdir()
        (self.job / "04_sv2/test.svp").touch()
        old = handoff.snapshot(self.job, project="04_sv2/test.svp", pending="check")
        before = old.read_bytes()
        new_work = self.work.parent / "moved/work"
        new_work.parent.mkdir()
        shutil.copytree(self.work, new_work)
        new_job = new_work / "試 曲/v001"
        handoff.WORK = new_work
        data = wf.read(handoff.snapshot(new_job, pending="-"))
        self.assertEqual(data["decisions"], {"project":"04_sv2/test.svp"})
        self.assertEqual(data["files"]["04_sv2"], ["04_sv2/test.svp"])
        self.assertEqual((new_job / old.name).read_bytes(), before)
        with self.assertRaises(ValueError):
            handoff.snapshot(new_job, approved="04_sv2/test.svp")
        with self.assertRaises(ValueError):
            handoff.snapshot(new_job, project=str(Path(__file__).resolve()))
        self.assertNotIn(str(self.work).replace("\\", "\\\\").encode(), before)
