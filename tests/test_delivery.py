"""Native output and independent handoffs, on disposable projects only."""
import wave
from unittest.mock import patch
from zipfile import ZipFile

from test_workflow import Fixture, editable, handoff, wav, wf
import retrospective


class DeliveryTest(Fixture):
    project = "04_sv2/song_V24_take.svp"
    master = "06_mix/V24/song_V24_live.wav"
    dry = "05_render/song_V24_take.wav"
    package = "06_mix/V24/song_V24_delivery.zip"

    def ready(self, dry=True):
        self.base()
        wf.create(self.job / self.project, editable(62))
        self.cli("select-project", "--project", self.project)
        wav(self.job / self.master, 22)
        if dry:
            wav(self.job / self.dry, 13)
            self.render(self.dry, self.project)

    def register(self, *, project=None, master=None, tracks="singer and backing, reference muted"):
        return self.cli("native-mix", "--project", project or self.project, "--master", master or self.master,
                        "--reopened", "reopened and editable", "--tracks", tracks, "--zero", "full from zero")

    def pack(self, omit=()):
        with ZipFile(self.job / self.package, "w") as archive:
            for name in (self.project, wf.BACKING, self.dry, self.master):
                if name not in omit:
                    archive.write(self.job / name, "V24/" + name)

    def deliver(self):
        return handoff.snapshot(self.job, delivered=["project", "dry", "mix"], package=self.package,
                                verified="V24 full song and local ZIP handed over")

    def test_native_delivery_before_acceptance_and_reopen(self):
        self.ready()
        handoff.snapshot(self.job, verified="local ZIP supplied", pending="no final approval")
        self.assertIn("native-mix", self.cli("resume")["next"])
        self.assertEqual(self.cli("resume")["delivery"]["status"], "unrecorded")
        self.assertEqual(self.cli("resume")["delivery"]["check"], "notes.verified")
        result = self.register()
        self.assertEqual(result["stage"], "MIXED")
        self.assertEqual(result["mix"]["method"], "SV2")
        self.assertEqual(result["mix"]["project"], result["main_project"])
        self.assertEqual(result["mix"]["lead"], result["render"]["dry"])
        self.pack()
        preview = self.cli("preview", "final", "--checks", "sync", "--listened", "full")
        self.assertEqual(preview["waiting"]["players"], [self.master])
        receipt = self.deliver()
        self.assertEqual(receipt, self.deliver())
        view = self.cli("resume")
        self.assertEqual(view["revision"], preview["revision"])
        self.assertEqual(view["delivery"]["status"], "recorded")
        self.assertEqual(view["delivery"]["version"], "V24")
        self.assertEqual(view["delivery"]["files"]["package"], self.package)
        self.assertEqual(view["audio"]["approval"], "pending")
        with self.assertRaises(ValueError):
            self.cli("release")
        self.decide()
        self.assertEqual(self.cli("resume")["audio"]["archive"], "missing")
        release = self.cli("release")
        self.assertEqual(release, self.cli("release"))
        self.assertEqual(wf.digest(self.job / release["approved"]), wf.digest(self.job / self.master))
        view = self.cli("resume")
        self.assertEqual(view["audio"]["approval"], "approved")
        self.assertEqual(view["audio"]["archive"], "verified")
        self.assertEqual(view["delivery"]["status"], "recorded")
        new = "04_sv2/song_V25_new.svp"
        wf.create(self.job / new, editable(63))
        self.cli("select-project", "--project", new)
        view = self.cli("resume")
        self.assertEqual(view["stage"], "BASE_VERIFIED")
        self.assertEqual(view["delivery"]["status"], "previous")
        self.assertEqual(view["delivery"]["version"], "V24")
        self.assertNotIn("mix", view)
        self.assertNotEqual(view["audio"]["approval"], "approved")
        self.assertTrue((self.job / release["approved"]).exists())
        with self.assertRaises(ValueError):
            self.cli("release")

    def test_native_export_needs_no_dry_but_external_mix_still_does(self):
        self.ready(dry=False)
        result = self.register()
        self.assertIsNone(result["render"])
        self.assertNotIn("request mix", result["next"])
        self.assertIsNone(result["authorized"])
        with self.assertRaises(ValueError):
            self.request("mix", wf.MIXER)
        self.cli("preview", "final", "--checks", "edit", "--listened", "full")
        self.decide("reject")
        self.assertEqual(self.flow().state, "MIXED")
        self.assertEqual(self.cli("resume")["audio"]["approval"], "rejected")
        with self.assertRaises(ValueError):
            self.cli("release")

    def test_new_master_and_later_solo_do_not_inherit_approval(self):
        self.ready(dry=False)
        self.register()
        self.cli("preview", "final", "--checks", "test", "--listened", "test")
        self.decide()
        self.cli("release")
        duplicate = "05_render/mix-as-dry.wav"
        wav(self.job / duplicate, 22)
        with self.assertRaises(ValueError):
            self.render(duplicate, self.project)
        wav(self.job / self.dry, 19)
        self.render(self.dry, self.project)
        self.assertIsNone(self.register()["accepted"])
        self.cli("preview", "final", "--checks", "test", "--listened", "test")
        self.decide()
        other = "06_mix/song_V24_revision.wav"
        wav(self.job / other, 23)
        result = self.register(master=other)
        self.assertEqual(result["stage"], "MIXED")
        self.assertIsNone(result["accepted"])
        with self.assertRaises(ValueError):
            self.cli("release")
        new = "04_sv2/another.svp"
        wf.create(self.job / new, editable(65))
        self.cli("select-project", "--project", new)
        with self.assertRaises(ValueError):
            self.register(project=new, master=other)

    def test_native_rejects_wrong_source_and_unverified_exports(self):
        with self.assertRaises(ValueError):
            self.register()
        self.ready()
        before = self.cli("status")
        for kw in (dict(project="04_sv2/test.svp"), dict(master=self.dry), dict(tracks="  ")):
            with self.assertRaises(ValueError):
                self.register(**kw)
        for value in (0, 4, 5, 7, 10, 13):
            wav(self.job / self.master, value)
            with self.assertRaises(ValueError):
                self.register()
        with wave.open(str(self.job / self.master), "wb") as out:
            out.setparams((1, 2, 44100, 0, "NONE", ""))
            out.writeframes(b"ab" * 4410)
        with self.assertRaisesRegex(ValueError, "full native"):
            self.register()
        wrong = "06_mix/song_V23_live.wav"
        wav(self.job / wrong, 31)
        with self.assertRaises(ValueError):
            self.register(master=wrong)
        self.assertEqual(before, self.cli("status"))
        wav(self.job / self.master, 22)
        self.register()
        self.cli("preview", "final", "--checks", "edit", "--listened", "full")
        with self.assertRaises(ValueError):
            self.register()
        wav(self.job / self.master, 40)
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            self.flow()

    def test_delivery_items_are_bound_to_verified_outputs(self):
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, delivered=["project"], verified="test")
        self.ready(dry=False)
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, delivered=["dry"], verified="test")
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, delivered=["mix"], verified="test")
        handoff.snapshot(self.job, delivered=["project"], verified="reopened and handed over")
        view = self.cli("resume")
        self.assertEqual(view["stage"], "BASE_VERIFIED")
        self.assertEqual(view["delivery"]["files"], {"project": self.project, "backing": wf.BACKING})
        wav(self.job / self.dry, 21)
        self.render(self.dry, self.project)
        self.register()
        self.pack(omit=[self.dry])
        with self.assertRaises(ValueError):
            self.deliver()
        with ZipFile(self.job / self.package, "a") as archive:
            archive.write(self.job / self.master, self.dry)
        with self.assertRaisesRegex(ValueError, "Different version"):
            self.deliver()
        self.pack()
        self.deliver()
        (self.job / self.package).write_bytes(b"replaced")
        self.assertEqual(self.cli("resume")["delivery"]["status"], "needs_check")

    def test_receipt_is_scoped_and_cannot_race_a_project_switch(self):
        self.ready()
        with wf.transaction(self.job, self.work):
            with self.assertRaises(FileExistsError):
                handoff.snapshot(self.job, delivered=["project"], verified="test")
        self.assertEqual(self.cli("resume")["delivery"]["status"], "unrecorded")
        path = handoff.snapshot(self.job, delivered=["dry"], verified="test")
        prior = wf.read(path)
        prior["delivery"]["batch"] = "foreign"
        with patch.object(handoff, "latest", return_value=prior):
            view = self.cli("resume")
        self.assertEqual(view["delivery"]["status"], "needs_check")
        self.assertEqual(view["stage"], "RENDERED")
        self.assertEqual(view["audio"]["approval"], "unrecorded")

    def test_companion_stays_outside_approval_and_is_not_silently_replaced(self):
        self.ready()
        self.register()
        old = "06_mix/song_V23_live.mp3"
        name = self.master.replace(".wav", ".mp3")
        for filename in (old, name):
            (self.job / filename).write_bytes(b"test only")
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, delivered=["mix"], companion=[old], verified="test")
        handoff.snapshot(self.job, delivered=["mix"], companion=[name], verified="test")
        self.assertEqual(self.cli("resume")["delivery"]["files"]["mp3"], name)
        self.assertEqual(len(self.flow().mix["files"]), 1)
        (self.job / name).write_bytes(b"changed")
        self.assertEqual(self.cli("resume")["delivery"]["status"], "needs_check")
        self.assertIsNone(self.flow().accepted)

    def test_optional_work_does_not_approve_or_change_song(self):
        self.ready()
        before = self.cli("status")
        with patch.object(retrospective, "WORK", self.work):
            report = retrospective.report(self.job, save=True)
        self.assertEqual(self.cli("resume")["extras"]["retrospective"]["status"], "report_saved")
        art = "08_artwork/session-1/drafts/cover.png"
        (self.job / art).parent.mkdir(parents=True)
        (self.job / art).write_bytes(b"image fixture")
        handoff.snapshot(self.job, artwork=art, retrospective="Reviewed the last phrase with the user")
        self.assertEqual(self.cli("status"), before)
        result = self.cli("resume")
        self.assertEqual(result["extras"]["artwork"]["path"], art)
        self.assertEqual(result["extras"]["retrospective"]["status"], "completed")
        self.assertEqual(result["extras"]["retrospective"]["report"], report["file"])
        self.assertEqual(result["delivery"]["status"], "unrecorded")
        self.assertEqual(result["audio"]["approval"], "unrecorded")
        (self.job / art).write_bytes(b"another version")
        self.assertEqual(self.cli("resume")["extras"]["artwork"]["status"], "needs_check")
