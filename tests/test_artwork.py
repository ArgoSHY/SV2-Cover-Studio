"""Run the optional artwork CLI against a private synthetic tree only."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from test_workflow import Fixture


class ArtworkTest(Fixture):
    def setUp(self):
        super().setUp()
        self.root = self.work.parent
        self.art = self.root / "extra/artwork"
        self.library = self.art / "references"
        source = Path(__file__).resolve().parents[1]
        for name in ("extra/artwork/prepare.py", "scripts/workflow.py", "scripts/library.py", "scripts/svp.py"):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, self.root / name)

    def prepare(self, *args, blocked=False):
        result = subprocess.run([sys.executable, "-B", self.art / "prepare.py", self.job,
                                 "--title", "demo", "--artist", "test", "--character", "A",
                                 "--character", "B", *args], cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, 2 if blocked else 0, result.stderr)
        if not blocked:
            return json.loads(result.stdout)

    def test_default_does_not_touch_library(self):
        # Any attempt to descend into the library would fail.
        self.library.write_text("not a directory")
        self.assertNotIn("local_candidates", self.prepare())
        self.assertEqual(self.library.read_text(), "not a directory")

    def test_one_set_returns_paths_only_without_binding_people(self):
        for name in ("HALO/one.PNG", "HALO/sub/two.jpg", "HALO/注意.txt", "HALO/.hidden/three.jpg",
                     "other/private.webp"):
            path = self.library / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"fixture")
        status = self.cli("next")
        data = self.prepare("--reference-set", "HALO")
        self.assertEqual(data["local_candidates"], [
            "extra/artwork/references/HALO/one.PNG", "extra/artwork/references/HALO/sub/two.jpg"])
        session = Path(data["session"])
        brief = json.loads((session / "brief.json").read_text(encoding="utf8"))
        self.assertEqual([row["character"] for row in brief["references"][1:]], ["A", "B"])
        self.assertFalse(any(row["file"] or row["source"] for row in brief["references"]))
        self.assertNotIn("local_candidates", brief)
        self.assertFalse(list((session / "references").iterdir()))
        self.assertEqual(self.cli("next"), status)

    def test_missing_set_and_out_of_scope_paths(self):
        for name in ("..", "../other", "HALO/other", "C:\\private"):
            self.prepare("--reference-set", name, blocked=True)
        self.prepare("--audio", self.root / "scripts/library.py", blocked=True)
        self.assertFalse((self.job / "08_artwork").exists())
        self.assertEqual(self.prepare("--reference-set", "HALO")["local_candidates"], [])
        self.assertFalse(self.library.exists())
