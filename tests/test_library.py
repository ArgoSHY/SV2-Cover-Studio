import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from library import intake, transfer, mix_target, clean_title, check_first_batch, new_project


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
        self.assertEqual(Path(paths[0]).parent, self.work / "0001_曲/00_original")
        self.assertTrue(other.exists())
        self.assertFalse(audio.exists())
        self.assertEqual(intake(self.root), [])
        audio.write_bytes(b"different")
        with self.assertRaises(FileExistsError):
            intake(self.root)
        self.assertEqual(audio.read_bytes(), b"different")

    def test_scoped_archive_never_moves_unrelated_material(self):
        target, other = self.root / "new.mkv", self.root / "other.wav"
        for path in (target, other):
            path.write_bytes(b"synthetic")
            path.with_suffix(".lrc").write_text("fixture")
        with self.assertRaisesRegex(ValueError, "--song"):
            intake(self.root)
        self.assertEqual(len(intake(self.root, target)), 2)
        self.assertFalse(target.exists())
        self.assertTrue(other.exists() and other.with_suffix(".lrc").exists())
        self.assertFalse((self.work / "other").exists())

    def test_numbered_project_titles_and_existing_folders(self):
        first = new_project(self.work, "生きる")
        self.assertEqual(first.name, "0001_生きる")
        for name in ("_runs", "c"*32, "0004_demo"):
            (self.work / name).mkdir()
        mv = self.root / "《宝可梦地平线》OP 心动日记 TV size.mkv"
        mv.write_bytes(b"demo")
        path = Path(intake(self.root, mv)[0])
        self.assertEqual(path, self.work / "0005_心动日记/00_original" / mv.name)
        check_first_batch(path.parent.parent)
        self.assertEqual(clean_title("《作品》OP2 365 Days (TV size) [MV]"), "365 Days")
        for bad in ("", "../escape", "Movie/Track", "《节目》OP", "d" * 32):
            with self.assertRaises(ValueError):
                new_project(self.work, bad)
        with self.assertRaises(FileExistsError):
            new_project(self.work, "心动日记")
        with self.assertRaises(ValueError):
            check_first_batch(self.work / "unmanaged")
        (self.work / "0005_other").mkdir()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            check_first_batch(path.parent.parent)

    def test_legacy_paths_reserve_numbers_without_rewriting(self):
        old = self.work / "old/00_original"
        old.mkdir(parents=True)
        song = self.root / "old.wav"
        song.write_bytes(b"demo")
        self.assertEqual(Path(intake(self.root, song, project="old")[0]), old / "old.wav")
        song.write_bytes(b"other")
        with self.assertRaises(ValueError):
            intake(self.root, song, project="../old")
        dest = Path(intake(self.root, song, title="New Title")[0])
        self.assertEqual(dest.parent.parent.name, "0002_New Title")
        self.assertEqual((old / "old.wav").read_bytes(), b"demo")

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
