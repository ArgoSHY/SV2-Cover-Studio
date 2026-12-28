"""Local fixtures only. Rendering remains optional for the core test suite."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

from extra.player.lyrics import Line, load


ROOT = Path(__file__).resolve().parents[1]
FF = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
GRAPHICS = importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL")


class LyricTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "歌 詞.lrc"

    def test_metadata_dual_repeats_gap_and_offsets(self):
        self.path.write_text("[ti:海]\n[00:00.2][00:07.050]<00:00.20>波\n"
                             "[00:00.20][00:07.05]浪\n[00:04]\n[offset:+200]",
                             encoding="utf-8-sig")
        meta, lines = load(self.path, delay_ms=50)
        self.assertEqual(meta["ti"], "海")
        self.assertEqual(lines, [Line(.05, "波", "浪"), Line(3.85, ""), Line(6.9, "波", "浪")])

    def test_translation_matches_time_not_row_index(self):
        self.path.write_text("[00:03]B\n[00:01]A", encoding="utf8")
        other = self.path.with_name("translation.lrc")
        other.write_text("[00:03.150]乙\n[offset:150]", encoding="utf8")
        self.assertEqual(load(self.path, other)[1], [Line(0, ""), Line(1, "A"), Line(3, "B", "乙")])
        other.write_text("[00:02]乙", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "2000 ms"):
            load(self.path, other)

    def test_bad_input_is_not_silently_dropped(self):
        for text in ("[ti:Title]", "[01:61]bad", "[00:00]a\n[00:00]b\n[00:00]c",
                     "[00:01]one\nuntimed"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.path.write_text(text, encoding="utf8")
                load(self.path)


@unittest.skipUnless(GRAPHICS, "optional player dependencies")
class VideoTest(unittest.TestCase):
    def test_overlay_and_cropping(self):
        from PIL import Image
        from extra.player.visuals import backdrop

        bg = Image.new("RGB", (8, 8), "#ffff00")
        bg.paste("#0066cc", (0, 2, 8, 6))
        for opacity, expected in [(0, (0, 102, 204)), (.5, (120, 51, 102)), (1, (240, 0, 0))]:
            pixels = backdrop(bg, (8, 4), 0, "#f00000", opacity)
            self.assertEqual(pixels.getcolors(), [(32, expected)])

    def test_short_intervals_do_not_reverse_or_skip(self):
        from extra.player.visuals import playhead

        times = [0, 2, 2.045, 2.1, 5]
        indices = [playhead(times, i / 1000) for i in range(5500)]
        self.assertEqual(indices, sorted(indices))
        self.assertEqual(indices[0], 0)
        self.assertEqual(indices[-1], 4)
        self.assertEqual(indices[2024], 1)
        self.assertEqual(indices[2071], 2)

    def test_light_and_dark_art_and_wrapped_lyrics(self):
        from PIL import Image
        from extra.player.visuals import ink, palette

        image = Image.new("RGB", (960, 540), "white")
        image.paste("black", (0, 0, 480, 540))
        dark, accent = palette(image, (960, 0, 1920, 1080), .5)
        light, _ = palette(image, (0, 0, 960, 1080), .5)
        self.assertLess(max(dark), 100)
        self.assertLess(max(accent), 150)
        self.assertGreater(min(light), 200)
        ink(image, Image.new("L", (200, 240), 255), 500, 430, dark, 1, fade_edges=True)
        self.assertEqual(image.getpixel((510, 400)), dark)
        self.assertEqual(image.getpixel((510, 480)), (255, 255, 255))

    @unittest.skipUnless(FF, "needs FFmpeg")
    def test_cli_still_movie_and_preservation(self):
        from PIL import Image
        from extra.player.visuals import system_font
        try:
            system_font()
        except ValueError:
            self.skipTest("no system font")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cover = Image.new("RGB", (100, 100), "blue")
            cover.paste("red", (0, 0, 50, 100))
            cover.save(root / "封面.png")
            Image.new("RGB", (18, 5), "#0066cc").save(root / "bg.png")
            (root / "demo.lrc").write_text("[00:00]A\n[00:00]a\n[00:00.37]B", encoding="utf8")
            with wave.open(str(root / "my mix.wav"), "wb") as out:
                out.setparams((1, 2, 44100, 0, "NONE", ""))
                out.writeframes(bytes(44100))

            def render(name, *args, success=True):
                result = subprocess.run([sys.executable, "-B", ROOT / "extra/player/render.py",
                                         "--audio", "my mix.wav", "--cover", "封面.png",
                                         "--background", "bg.png", "--lyrics", "demo.lrc",
                                         "--height", "720", "--fps", "24", "--period", "1",
                                         "--output", name, *args], cwd=root, capture_output=True)
                self.assertEqual(result.returncode == 0, success, result.stderr)

            render("bad.mp4", "--mask-opacity", "nan", success=False)
            render("missing.png", "--still", "1", success=False)
            render("封面.png", "--still", "0", success=False)
            render("start.png", "--still", "0", "--mask-opacity", "0")
            render("middle.png", "--still", ".25", "--mask-opacity", "1", "--mask-color", "#182a30")
            with Image.open(root / "start.png") as a, Image.open(root / "middle.png") as b:
                self.assertEqual(a.size, (1280, 720))
                self.assertEqual(a.getpixel((2, 2)), (0, 102, 204))
                self.assertEqual(b.getpixel((2, 2)), (24, 42, 48))
                self.assertEqual(a.getpixel((255, 335)), (255, 0, 0))
                self.assertEqual(b.getpixel((255, 335)), (0, 0, 255))
            render("out/movie.mp4")
            movie = root / "out/movie.mp4"
            original = movie.read_bytes()
            render("out/movie.mp4", success=False)
            self.assertEqual(movie.read_bytes(), original)
            self.assertEqual(list(movie.parent.iterdir()), [movie])
            with Image.open(root / "封面.png") as untouched:
                self.assertEqual(untouched.tobytes(), cover.tobytes())
            for stream, fmt, size in (("a", "s16le", 0), ("v", "rawvideo", 12 * 1280 * 720 * 3 // 2)):
                raw = subprocess.check_output([FF, "-v", "error", "-i", str(movie),
                                               "-map", "0:" + stream, "-f", fmt, "-"])
                if size:
                    self.assertEqual(len(raw), size)
                else:
                    self.assertLess(abs(len(raw) // 2 - 24000), 1024)
