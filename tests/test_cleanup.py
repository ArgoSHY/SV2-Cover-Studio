"""Exercise cleanup only on disposable synthetic jobs."""
import json
import os
from pathlib import Path

from test_workflow import Fixture, wf, wav, editable, handoff
import cleanup
import retrospective


class CleanupTest(Fixture):
    def setUp(self):
        super().setUp()
        for module in (cleanup, retrospective):
            self.addCleanup(setattr, module, "WORK", module.WORK)
            module.WORK = self.work

    def versions(self):
        self.base()
        for i, tag in enumerate(("V01", "V02")):
            project = f"04_sv2/song_{tag}_take.svp"
            wf.create(self.job / project, editable(62+i))
            self.cli("select-project", "--project", project)
            audio = f"05_render/song_{tag}_take.wav"
            wav(self.job / audio, 21+i)
            self.render(audio, project)
        self.old = "05_render/song_V01_take.wav"
        self.active = "05_render/song_V02_take.wav"
        self.clip = "03_analysis/听校_试验.wav"
        wav(self.job / self.clip, 31)

    def plan(self, **opts):
        return cleanup.plan_removal(self.flow(), **opts)

    def apply(self, result):
        return cleanup.apply_plan(self.job, result["plan"], result["sha256"], "synthetic decision")

    def test_historical_delivery_protects_solo_and_only_completed_cleanup_is_shown(self):
        self.versions()
        handoff.snapshot(self.job, delivered=["dry"], verified="delivered V02")
        project = "04_sv2/song_V03_take.svp"
        wf.create(self.job / project, editable(66))
        self.cli("select-project", "--project", project)
        wav(self.job / "05_render/song_V03_take.wav", 29)
        self.render("05_render/song_V03_take.wav", project)
        handoff.snapshot(self.job, delivered=["project"], verified="delivered V03")
        plan = self.plan(retired=True)
        remove = {item["path"] for item in wf.read(self.job / plan["plan"])["remove"]}
        self.assertIn(self.old, remove)
        self.assertNotIn(self.active, remove)
        self.assertNotIn("cleanup", self.cli("resume").get("extras", {}))
        result = self.apply(plan)
        view = self.cli("resume")
        self.assertEqual(view["extras"]["cleanup"], dict(status="completed", receipt=result["receipt"]))
        self.assertEqual(view["delivery"]["version"], "V03")
        self.assertTrue((self.job / self.active).is_file())

    def test_safe_cleanup_and_idempotent_protection(self):
        self.versions()
        extra = "05_render/song_V01_take_和声.wav"
        preserve = ["05_render/song_V02_take_和声.wav", "03_analysis/unknown.wav",
                    "06_mix/delivery.wav", "07_final/test.wav", "05_render/song_V01_take_交付.wav",
                    "05_render/song_V01_take_原生同播.wav", "05_render/song_V01_take_mix.wav",
                    "05_render/交付/song_V01_take_声部.wav", "05_render/song_V01_take_用户指定.wav"]
        for i, name in enumerate([extra, *preserve]):
            wav(self.job / name, 35+i)
        before = self.cli("next")
        files = {p: wf.digest(p) for p in self.job.parent.rglob("*") if p.is_file()}
        opts = dict(keep=[preserve[-1]])
        info = cleanup.assess(self.flow(), **opts)
        self.assertFalse((self.job / "09_archive").exists())
        self.assertEqual({e["path"] for e in info["remove"]}, {extra, self.clip})
        plan = self.plan(**opts)
        result = self.apply(plan)
        self.assertEqual(result["files"], 2)
        self.assertTrue(wf.read(self.job / result["receipt"])["completed"])
        for path, digest in files.items():
            if path not in {self.job / self.clip, self.job / extra}:
                self.assertEqual(wf.digest(path), digest)
            else:
                self.assertFalse(path.exists())
        self.assertEqual(self.cli("audit"), before)
        with self.assertRaises(ValueError):
            self.apply(plan)

    def test_approval_path_and_forged_or_stale_plan(self):
        self.versions()
        plan = self.plan()
        with self.assertRaises(ValueError):
            cleanup.apply_plan(self.job, plan["plan"], plan["sha256"], "")
        with self.assertRaises(ValueError):
            cleanup.apply_plan(self.job, "../other.json", plan["sha256"], "yes")
        with self.assertRaises(ValueError):
            cleanup.apply_plan(self.job, plan["plan"], "0"*64, "yes")
        target = self.job / plan["plan"]
        forged = wf.read(target)
        forged["remove"][0]["path"] = self.active
        target.write_text(json.dumps(forged))
        with self.assertRaises(ValueError):
            self.apply(dict(plan, sha256=wf.digest(target)))
        fresh = self.plan()
        wav(self.job / self.clip, 88)
        with self.assertRaises(ValueError):
            self.apply(fresh)
        self.assertTrue((self.job / self.clip).is_file())
        self.assertTrue((self.job / self.active).is_file())

    def test_protect_all_svp_links_even_in_another_batch(self):
        self.versions()
        plan = self.plan()
        sibling = self.job.parent / "v003/04_sv2"
        sibling.mkdir(parents=True)
        other = editable()
        other["tracks"][2]["mainRef"]["audio"]["filename"] = str(self.job / self.clip)
        wf.create(sibling / "other.svp", other)
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.assertEqual(cleanup.assess(self.flow())["remove"], [])
        self.assertTrue((self.job / self.clip).is_file())

    def test_protect_notes_feedback_and_choices(self):
        self.versions()
        preferred = "03_analysis/preview_1.wav"
        reviewed = "03_analysis/preview_2.wav"
        wav(self.job / preferred, 34)
        wav(self.job / reviewed, 35)
        handoff.snapshot(self.job, preferred=preferred)
        wf.create(self.job / "03_analysis/proof.json", {"evidence": [{"path":reviewed}]})
        retrospective.sign(self.job, "method", "?", action="try", source="idea", observation="check",
                           evidence=[self.clip, self.old])
        self.assertEqual(cleanup.assess(self.flow(), retired=True)["remove"], [])

    def test_retirement_does_not_relax_other_evidence_or_change_current_take(self):
        self.versions()
        prior = self.flow()
        before = {p:wf.digest(p) for p in prior.folder.glob("*.event.json")}
        plan = self.plan(retired=True)
        self.assertEqual(plan["by_reason"]["retired-render"], (self.job / self.old).stat().st_size)
        self.apply(plan)
        self.assertFalse((self.job / self.old).exists())
        now = self.flow()
        self.assertEqual(now.retired, {self.old})
        self.assertEqual(retrospective.report(self.job)["retired_renders"], [self.old])
        self.assertEqual(now.render, prior.render)
        self.assertEqual(now.main_project, prior.main_project)
        self.assertEqual(now.project_revision, prior.project_revision)
        self.assertNotEqual(now.head, prior.head)
        self.assertTrue(all(wf.digest(p) == d for p, d in before.items()))
        wav(self.job / "05_render/continued.wav", 57)
        self.render("05_render/continued.wav", now.main_project["path"])
        self.assertEqual(self.flow().state, "RENDERED")
        wav(self.job / self.active, 71)
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            self.flow()

    def test_missing_plan_or_tampered_restoration_blocks_replay(self):
        self.versions()
        plan = self.plan(retired=True)
        self.apply(plan)
        wav(self.job / self.old, 60)
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            self.flow()
        wav(self.job / self.old, 21)
        self.flow()
        (self.job / plan["plan"]).write_text("{}")
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            self.flow()

    def test_no_retiring_current_even_with_a_plan(self):
        self.versions()
        flow = self.flow()
        plan = self.plan(retired=True)
        path = self.job / plan["plan"]
        data = wf.read(path)
        item = next(e for e in data["remove"] if e["reason"] == "retired-render")
        item.update(path=self.active, sha256=flow.renders[self.active][0], pcm=flow.renders[self.active][1])
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Only superseded"):
            flow.append("retire-renders", plan=flow.proof(plan["plan"], "09_archive"), reply="bad")
        self.assertEqual(self.flow().head, flow.head)

    def test_block_unapproved_and_pending(self):
        self.assertTrue(cleanup.assess(self.flow())["blockers"])
        self.versions()
        self.cli("request", "mix", "--tool", wf.MIXER, "--level", "custom", "--scope", "one",
                 "--license", "fixture", "--reason", "test", "--version", "V02", "--label", "test")
        self.assertTrue(cleanup.assess(self.flow())["blockers"])
        with self.assertRaises(ValueError):
            self.plan()

    def test_duplicate_group_keeps_a_copy_and_excludes_hardlinks(self):
        self.versions()
        twin = self.job / "03_analysis/听校_同一.wav"
        wav(twin, 31)
        pair = self.job / "03_analysis/听校_共享.wav"
        try:
            os.link(self.job / self.active, pair)
        except PermissionError:
            # Windows app containers can forbid even intra-fixture hardlinks.
            wav(pair, 22)
            original = cleanup.inventory
            def synthetic_links(job):
                files, totals = original(job)
                for name in (self.active, pair.relative_to(job).as_posix()):
                    files[name] = (files[name][0], 2)
                return files, totals
            self.addCleanup(setattr, cleanup, "inventory", original)
            cleanup.inventory = synthetic_links
        independent = self.job / "03_analysis/听校_单份.wav"
        wav(independent, 30)
        result = self.plan(duplicates_only=True)
        self.assertEqual(result["candidates"], 1)
        self.apply(result)
        self.assertTrue(pair.exists())
        self.assertTrue(independent.exists())
        self.assertEqual(sum(p.exists() for p in (twin, self.job / self.clip)), 1)

    def test_case_variation_never_unpins_a_registered_export(self):
        self.versions()
        flow = self.flow()
        flow.renders[self.old[:-3]+"WAV"] = flow.renders.pop(self.old)
        for retired in (False, True):
            plan = cleanup.assess(flow, retired=retired)
            self.assertNotIn(self.old, [item["path"] for item in plan["remove"]])

    def test_protect_current_version_and_candidates_in_folder_or_comparison(self):
        self.versions()
        project = "04_sv2/song_V03B_候选.svp"
        wf.create(self.job / project, editable(66))
        handoff.snapshot(self.job, candidate=[project])
        for path in ("03_analysis/V02_新/试听.wav", "03_analysis/歌曲_V01与V02_对比.wav",
                     "03_analysis/听校_v02_5.wav", "05_render/song_V03B_候选_声部.wav"):
            wav(self.job / path, 77)
        self.assertEqual([row["path"] for row in cleanup.assess(self.flow())["remove"]], [self.clip])

    def test_changed_delivery_same_length_invalidates_plan(self):
        self.versions()
        release = self.job / "07_final/song.wav"
        wav(release, 11)
        plan = self.plan()
        wav(release, 12)
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            self.apply(plan)
        self.assertTrue((self.job / self.clip).exists())

    def test_historical_review_still_protects_its_audio(self):
        self.versions()
        path = "03_analysis/record.json"
        feedback = "03_analysis/feedback.json"
        wf.create(self.job / path, dict(dry=self.clip))
        wf.create(self.job / feedback, {})
        page = dict(record=self.flow().proof(path, "03_analysis"),
                    file=self.flow().proof(feedback, "03_analysis"))
        wf.create(self.job / "handoff-0001.json",
                  dict(guidance={"round":dict(feedback=[page])}, decisions={}))
        self.assertFalse(cleanup.assess(self.flow())["remove"])
        (self.job / path).write_text("{}")
        with self.assertRaisesRegex(ValueError, "historical feedback"):
            self.plan()
        self.assertEqual(retrospective.report(self.job)["feedback"][0]["issues"], [path])

    def test_no_traversal_of_links(self):
        self.versions()
        link = self.job / "03_analysis/听校_外部.wav"
        try:
            link.symlink_to(self.original)
        except OSError:
            # Developer Mode may be disabled. Exercise the same reparse point check directly.
            from types import SimpleNamespace
            saved = Path.lstat
            def reparse(path):
                if path == self.job / self.clip:
                    return SimpleNamespace(st_mode=0, st_file_attributes=1024)
                return saved(path)
            self.addCleanup(setattr, Path, "lstat", saved)
            Path.lstat = reparse
        with self.assertRaisesRegex(ValueError, "Link|link"):
            self.plan()
