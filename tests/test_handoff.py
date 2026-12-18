import json
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import handoff


class HandoffTest(unittest.TestCase):
    def test_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve() / "work"
            job = work / "demo/v001"
            (job / "04_sv2").mkdir(parents=True)
            (job / "job.json").write_text('{"stage":"sv2"}')
            (job / "04_sv2/test.svp").touch()
            self.addCleanup(setattr, handoff, "WORK", handoff.WORK)
            handoff.WORK = work
            old = handoff.snapshot(job, project="04_sv2/test.svp", pending="check")
            before = old.read_bytes()
            self.assertNotIn(str(work).encode(), before)
            new = job.rename(work / "demo/v002")
            data = json.loads(handoff.snapshot(new, pending="-").read_text())
            self.assertEqual(data["decisions"], {"project": "04_sv2/test.svp"})
            self.assertEqual(data["files"]["04_sv2"], ["04_sv2/test.svp"])
            self.assertEqual((new / old.name).read_bytes(), before)
            with self.assertRaises(FileNotFoundError):
                handoff.snapshot(new, approved="missing.wav")
            with self.assertRaises(ValueError):
                handoff.snapshot(new, project=str(Path(__file__).resolve()))
            with self.assertRaises(ValueError):
                handoff.snapshot(Path(tmp))


if __name__ == "__main__":
    unittest.main()
