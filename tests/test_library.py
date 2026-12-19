import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from library import intake, transfer, mix_target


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

    def test_release_copy_safety(self):
        self.work.mkdir()
        src, dst = self.work / "master.wav", self.work / "copy.wav"
        src.write_bytes(b"audio")
        for _ in range(2):
            transfer([(src, dst)])
            self.assertEqual(src.read_bytes(), dst.read_bytes())
        dst.write_bytes(b"manual")
        with self.assertRaises(FileExistsError):
            transfer([(src, dst)])
        self.assertEqual(dst.read_bytes(), b"manual")


if __name__ == "__main__":
    unittest.main()
