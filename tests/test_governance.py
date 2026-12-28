"""Check documented routes, scenario coverage and room for creative decisions."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_workflow import Fixture, wf, editable
import project_audit


class DevelopmentTest(unittest.TestCase):
    def test_static_audit_without_production_runtime(self):
        # Give the audit only documentation, test sources and the link targets.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = project_audit.ROOT
            for folder in ("docs", ".agents/skills", "tests", "requirements", "examples"):
                for file in (source / folder).rglob("*"):
                    if file.suffix in (".md", ".json", ".py", ".txt"):
                        dest = root / file.relative_to(source)
                        dest.parent.mkdir(exist_ok=True, parents=True)
                        shutil.copyfile(file, dest)
            for name in ("README.md", "README.en.md", "AGENTS.md", "LICENSE", "scripts/project_audit.py",
                         "extra/artwork/README.md", "extra/player/README.md"):
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(source / name, root / name)
            result = subprocess.run([sys.executable, "-B", "scripts/project_audit.py"],
                                    cwd=root, capture_output=True)
            report = json.loads(result.stdout)
            self.assertEqual(report["errors"], [])
            self.assertEqual(result.returncode, 0)
            self.assertFalse((root / "work").exists())


class GovernanceTest(Fixture):
    def test_review_skill_keeps_the_inline_audio_instruction(self):
        root = project_audit.ROOT
        skill = (root / ".agents/skills/sv2-review/SKILL.md").read_text(encoding="utf8")
        rules = (root / "docs/agents/PIPELINE.md").read_text(encoding="utf8")
        common = rules.split("## 共同规则", 1)[1].split("\n## ", 1)[0]
        for text in (skill, common):
            self.assertIn("内嵌", text)
            self.assertIn("player_markdown", text)
        self.assertIn("![", common)

    def test_document_routes_and_blind_prompts(self):
        result = project_audit.check()
        self.assertEqual(result["errors"], [])
        sizes = result["route_characters"]
        self.assertLess(sizes["entry"], sizes["resume"])
        self.assertLess(sizes["resume"], sizes["new_song"])
        for key in result["scenarios"]:
            prompt = project_audit.scenario(project_audit.ROOT, key)
            self.assertEqual(set(prompt), {"id", "prompt"})
            criteria = project_audit.scenario(project_audit.ROOT, key, True)
            self.assertIn(criteria["prompt"], prompt["prompt"])
            self.assertTrue(criteria["free"] and criteria["avoid"])

    def test_creative_candidate_needs_no_recipe(self):
        self.base()
        original = self.flow().main_project
        for tag, count in (("A", 0), ("B", 3)):
            trial = editable()
            trial["tracks"][0]["mainGroup"]["notes"][0]["attributes"] = {"expValueX": .2 * count}
            trial["tracks"][0]["mainGroup"]["parameters"] = {"loudness": {"points": [0, count]}}
            path = f"04_sv2/song_V20{tag}_trial.svp"
            wf.create(self.job / path, trial)
            before = self.flow().status()
            self.cli("check-project", "--project", path)
            self.assertEqual(self.flow().status(), before)
            changed = self.cli("select-project", "--project", path)
            self.assertEqual(changed["main_project"]["path"], path)
            self.assertIn("tune freely", changed["next"])
            self.assertIsNone(changed["render"])
            self.assertIsNone(changed["authorized"])
        self.assertEqual(wf.digest(self.job / original["path"]), original["sha256"])
