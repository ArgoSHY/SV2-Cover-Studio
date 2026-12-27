"""Synthetic SVP regressions. No editor or private projects required."""
import shutil

import test_workflow
from test_workflow import Fixture, cover, editable, handoff, wav, wf


def grouped():
    data = editable()
    track = data["tracks"][0]
    data["library"].append(track["mainGroup"])
    track.update(mainGroup={"uuid": "empty", "notes": []}, mainRef={"groupID": "empty"},
                 groups=[{"groupID": "lead", "isInstrumental": False}])
    return data


class MainProjectTest(Fixture):
    def test_changed_text_needs_review_but_tuning_and_breaths_do_not(self):
        self.base()
        data = grouped()
        note = data["library"][0]["notes"][0]
        note.update(lyrics="la", phonemes="l a")
        path = "04_sv2/new-text.svp"
        wf.create(self.job / path, data)
        before = self.cli("resume")
        self.assertTrue(self.cli("check-project", "--project", path)["lyrics_changed"])
        with self.assertRaisesRegex(ValueError, "via lyrics"):
            self.cli("select-project", "--project", path)
        self.assertEqual(self.cli("resume"), before)
        report = wf.read(self.job / "03_analysis/lines.json")
        report.update(corrected=wf.digest(self.job / path))
        wf.create(self.job / "03_analysis/recheck.json", report)
        self.cli("lyrics", "--project", path, "--report", "03_analysis/recheck.json")
        note.update(phonemes="l e")
        wf.create(self.job / "04_sv2/changed-phone.svp", data)
        with self.assertRaisesRegex(ValueError, "via lyrics"):
            self.cli("select-project", "--project", "04_sv2/changed-phone.svp")
        note.update(phonemes="l a", pitch=65, onset=222, attributes={"expValueX":.55})
        data["library"][0]["notes"].append(dict(pitch=50, onset=14, duration=99, lyrics="br"))
        data["tracks"].append(data["tracks"][0])
        wf.create(self.job / "04_sv2/tuned.svp", data)
        self.assertFalse(self.cli("check-project", "--project", "04_sv2/tuned.svp")["lyrics_changed"])
        self.cli("select-project", "--project", "04_sv2/tuned.svp")

    def test_waiting_switch_requires_user_redirect(self):
        self.base()
        path = "04_sv2/tuned.svp"
        wf.create(self.job / path, editable(63))
        status = self.request("tuning", "script.py")
        self.assertNotIn("select-project", status["next"])
        for args in [(), ("--reply", "switch", "--revision", "old")]:
            with self.assertRaises(ValueError):
                self.cli("select-project", "--project", path, *args)
        self.assertEqual(self.cli("next"), status)
        current = self.cli("select-project", "--project", path, "--revision", status["revision"],
                           "--reply", "switch to the alternative instead")
        self.assertIsNone(current["waiting"])
        self.assertIsNone(current["authorized"])
        self.assertEqual(current, self.cli("next"))

    def test_only_referenced_playing_notes_count(self):
        self.base()
        before = self.cli("next")
        self.assertIsNone(before["render"])
        self.assertEqual(before["main_project"], before["base"]["project"])
        self.assertIn("select-project", before["next"])
        self.assertIn("可编辑", before["project_guidance"])
        for name, change in (
            ("orphan", lambda t: t.update(groups=[])),
            ("missing", lambda t: t["groups"][0].update(groupID="absent")),
            ("muted", lambda t: t.update(mixer={"mute": True})),
            ("muted_group", lambda t: t["groups"][0].update(mute=True)),
            ("instrumental", lambda t: t["groups"][0].update(isInstrumental=True)),
        ):
            with self.subTest(name=name):
                data = grouped()
                change(data["tracks"][0])
                path = f"04_sv2/{name}.svp"
                wf.create(self.job / path, data)
                with self.assertRaisesRegex(ValueError, "editable|audio groups"):
                    self.cli("select-project", "--project", path)
        self.assertEqual(before, self.cli("audit"))
        path = "04_sv2/linked.svp"
        wf.create(self.job / path, grouped())
        self.assertEqual(self.cli("check-project", "--project", path)["singer_tracks"], [1])
        self.assertEqual(before, self.cli("status"))
        self.assertEqual(self.cli("select-project", "--project", path)["main_project"]["path"], path)

    def test_no_audio_session_as_project_even_with_orphan_library(self):
        self.base()
        wav(self.job / "05_render/lead.wav", 9)
        self.render("05_render/lead.wav")
        before = self.cli("next")
        data = grouped()
        data["tracks"][0] = dict(mainRef=dict(isInstrumental=True,
                                    audio=dict(filename="../05_render/lead.wav")))
        path = "04_sv2/audio-only.svp"
        wf.create(self.job / path, data)
        for action in ("select-project", "check-project"):
            with self.assertRaises(ValueError):
                self.cli(action, "--project", path)
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, project=path)
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, preferred=path)
        self.assertEqual(before, self.cli("status"))

    def test_native_rejects_printed_vocals_before_registering_diagnostic(self):
        self.separated()
        self.preview("stems")
        self.decide()
        (self.job / "04_sv2").mkdir()
        path = "04_sv2/printed.svp"
        data = editable()
        data["tracks"][0]["mixer"] = {"mute": True}
        data["tracks"].append(dict(mainRef=dict(isInstrumental=True,
                                   audio=dict(filename="../05_render/solo.wav"))))
        wf.create(self.job / path, data)
        wav(self.job / "05_render/solo.wav", 11)
        before = self.cli("next")
        with self.assertRaisesRegex(ValueError, "printed"):
            self.cli("native", "--project", path, "--dry", "05_render/solo.wav", "--settings", "test")
        self.assertEqual(self.cli("next"), before)

    def test_mix_in_editor_requires_only_chosen_backing_and_live_singer(self):
        self.native()
        for name, change in (
            ("absent", lambda t: t.pop(1)),
            ("wrong_batch", lambda t: t[1]["mainRef"]["audio"].update(
                filename="../../v002/02_stems/backing.wav")),
            ("muted_backing", lambda t: t[1]["mixer"].update(mute=True)),
            ("solo", lambda t: t[0].update(mixer={"solo": True})),
            ("shifted", lambda t: t[1]["mainRef"].update(blickOffset=100)),
            ("double", lambda t: t.append(t[1])),
            ("reference", lambda t: t[2]["mixer"].update(mute=False)),
            ("printed_group", lambda t: t[0]["groups"].append(
                {"isInstrumental": True, "audio": {"filename": "../05_render/solo.wav"}})),
            ("unlinked_main", lambda t: t[0]["mainRef"].update(groupID="missing")),
            ("empty_note", lambda t: t[0]["mainGroup"].update(notes=[{}])),
        ):
            with self.subTest(name=name):
                data = editable()
                change(data["tracks"])
                path = f"04_sv2/{name}.svp"
                wf.create(self.job / path, data)
                with self.assertRaises(ValueError):
                    self.cli("check-project", "--project", path)

    def test_switch_after_render_retires_audio_grant_and_old_handoff(self):
        self.base()
        old = "05_render/lead.wav"
        wav(self.job / old, 9)
        self.render(old)
        previous = handoff.snapshot(self.job, preferred=old, verified="old", pending="old")
        path = "04_sv2/tuned.svp"
        wf.create(self.job / path, editable(62))
        with self.assertRaisesRegex(ValueError, "select-project"):
            self.render(old, path)
        self.cli("request", "mix", "--tool", wf.MIXER, "--level", "custom", "--scope", "one",
                 "--license", "fixture", "--reason", "test", "--version", "V01", "--label", "test")
        self.decide()
        self.assertIn("mix", self.cli("next")["next"])
        result = self.cli("select-project", "--project", path)
        self.assertIsNone(result["authorized"])
        self.assertIsNone(result["render"])
        self.assertEqual(result["stage"], "BASE_VERIFIED")
        with self.assertRaises(ValueError):
            self.cli("mix", "--version", "V01", "--label", "test")
        with self.assertRaisesRegex(ValueError, "new file"):
            self.render(old, path)
        self.assertEqual(wf.read(handoff.snapshot(self.job))["decisions"], {"project": path})
        self.assertEqual(wf.read(previous)["decisions"]["preferred"], old)
        wav(self.job / "05_render/new.wav", 11)
        self.assertEqual(self.render("05_render/new.wav", path)["stage"], "RENDERED")

    def test_legacy_missing_backing_replay_and_repair(self):
        # Simulate the older check accepting a notes-only project.
        data = editable()
        data["tracks"].pop(1)
        original_check = wf.inspect_main
        try:
            test_workflow.editable = lambda: data
            wf.inspect_main = lambda *args: None
            self.base()
            wav(self.job / "05_render/old.wav", 9)
            self.render("05_render/old.wav")
        finally:
            test_workflow.editable = editable
            wf.inspect_main = original_check
        old = self.cli("audit")
        self.assertIsNone(old["main_project"])
        self.assertIn("backing", old["project_issue"]["error"])
        self.assertNotIn("request mix", old["next"])
        self.assertNotIn("render", old["next"])
        self.assertEqual(wf.read(handoff.snapshot(self.job))["decisions"], {})
        path = "04_sv2/relinked.svp"
        wf.create(self.job / path, editable())
        self.cli("select-project", "--project", path)
        self.assertIsNone(self.cli("next")["project_issue"])
        self.assertIsNone(self.cli("next")["render"])
        self.assertTrue((self.job / "05_render/old.wav").is_file())

    def test_migration_blocks_stale_absolute_link_even_if_old_file_still_exists(self):
        self.base()
        data = editable()
        data["tracks"][1]["mainRef"]["audio"]["filename"] = str(self.job / wf.BACKING)
        absolute = "04_sv2/absolute.svp"
        wf.create(self.job / absolute, data)
        self.cli("select-project", "--project", absolute)
        wav(self.job / "05_render/export.wav", 9)
        self.render("05_render/export.wav", absolute)
        old = handoff.snapshot(self.job, verified="old location")
        previous = old.read_bytes()
        moved = self.work.parent / "moved/work"
        shutil.copytree(self.work, moved)
        self.job = moved / self.job.relative_to(self.work)
        self.work = cover.WORK = handoff.WORK = moved
        status = self.cli("audit")
        self.assertEqual(status["project_issue"]["path"], absolute)
        self.assertNotIn("request mix", status["next"])
        self.assertIsNone(status["main_project"])
        self.assertNotIn("project", wf.read(handoff.snapshot(self.job))["decisions"])
        linked = "04_sv2/relinked.svp"
        wf.create(self.job / linked, editable())
        self.cli("select-project", "--project", linked)
        self.assertEqual(self.cli("next")["main_project"]["path"], linked)
        self.assertEqual(wf.read(handoff.snapshot(self.job))["decisions"], {"project": linked})
        self.assertEqual(previous, (self.job / old.name).read_bytes())

    def test_no_early_project_or_handoff_before_approval(self):
        (self.job / "04_sv2").mkdir()
        path = "04_sv2/test.svp"
        wf.create(self.job / path, editable())
        for action in ("select-project", "check-project"):
            with self.assertRaises(ValueError):
                self.cli(action, "--project", path)
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, project=path)
