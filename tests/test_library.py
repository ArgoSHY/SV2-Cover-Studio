import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import handoff
from library import intake, release, mix_target


class LibraryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.work = self.root / "work"

    def test_archive(self):
        audio = self.root / "Singer - 曲.mp3"
        audio.write_bytes(b"demo")
        audio.with_suffix(".LRC").write_text("line")
        other = self.root / "other.lrc"
        other.touch()
        paths = intake(self.root)
        self.assertEqual(len(paths), 2)
        self.assertEqual(Path(paths[0]).parent, self.work / "曲/00_original")
        self.assertTrue(other.exists())
        self.assertFalse(audio.exists())
        self.assertEqual(intake(self.root), [])
        audio.write_bytes(b"different")
        with self.assertRaises(FileExistsError):
            intake(self.root)
        self.assertEqual(audio.read_bytes(), b"different")

    def test_mix_names(self):
        job = self.work / "demo/v001"
        master = mix_target(job, "demo", "6a", "低音试唱")
        self.assertEqual(master.name, "demo_V06A_低音试唱.wav")
        with self.assertRaises(FileExistsError):
            mix_target(job, "demo", "V06A", "不同描述")
        (job / "06_mix/V7-legacy").mkdir()
        with self.assertRaises(FileExistsError):
            mix_target(job, "demo", "V07", "已有旧版")
        for bad in ("", "../outside", "a:b"):
            with self.assertRaises(ValueError):
                mix_target(job, "demo", None, bad)
        final = job / "07_final"
        final.mkdir()
        (job / "job.json").write_text("{}")
        (final / master.name).write_bytes(b"wav")
        release(job, {"approved": "07_final/" + master.name}, work=self.work)
        self.assertEqual((job.parent / master.name).read_bytes(), b"wav")

    def test_release(self):
        job = self.work / "demo/v001"
        final = job / "07_final/V1"
        final.mkdir(parents=True)
        (job / "job.json").write_text('{"stage":"sv2"}')
        for name in ("song.wav", "song.mp3", "ab.mp3", "cover.png"):
            (final / name).write_bytes(name.encode())
        self.addCleanup(setattr, handoff, "WORK", handoff.WORK)
        handoff.WORK = self.work
        handoff.snapshot(job, preferred="07_final/V1/song.wav")
        with self.assertRaises(ValueError):
            release(job, work=self.work)
        handoff.snapshot(job, approved="07_final/V1/song.wav")
        self.assertEqual((job.parent / "demo.png").read_bytes(), b"cover.png")
        self.assertEqual((job.parent / "demo.mp3").read_bytes(), b"song.mp3")
        self.assertEqual(len(release(job, work=self.work)), 3)
        (job.parent / "demo.wav").write_bytes(b"manual")
        with self.assertRaises(FileExistsError):
            release(job, work=self.work)


if __name__ == "__main__":
    unittest.main()
