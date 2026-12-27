"""Synthetic fixtures only. No model, desktop, user media or actual approvals."""
import json
import io
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cover
import workflow as wf
import handoff


def wav(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setparams((2, 2, 44100, 0, "NONE", ""))
        f.writeframes(bytes([value, 0, value, 0]) * 44100)


def editable(pitch=60):
    return dict(library=[], tracks=[
        dict(mainGroup=dict(uuid="lead", notes=[dict(pitch=pitch, onset=0, duration=1000)]),
             mainRef=dict(groupID="lead", isInstrumental=False), groups=[]),
        dict(mainRef=dict(isInstrumental=True, blickOffset=0,
                          audio=dict(filename="../02_stems/backing.wav")),
             mixer=dict(mute=False, solo=False), renderEnabled=False),
        dict(mainRef=dict(isInstrumental=True, audio=dict(filename="../02_stems/reference.wav")),
             mixer=dict(mute=True)),
    ])


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve() / "work"
        self.job = self.work / "試 曲/v001"
        self.original = self.job.parent / "00_original/song.wav"
        wav(self.original, 10)
        wav(self.job / wf.SOURCE, 10)
        wf.initialize(self.job, self.original)
        for module in (cover, handoff):
            self.addCleanup(setattr, module, "WORK", module.WORK)
            module.WORK = self.work
        self.parser = cover.parser()

    def cli(self, action, *args):
        return cover.dispatch(self.parser.parse_args([action, str(self.job), *args]))

    def flow(self):
        return wf.Flow(self.job, self.work)

    def decide(self, answer="approve"):
        return self.cli("decide", answer, "--revision", self.flow().head, "--reply", "synthetic fixture")

    def request(self, step="separation", tool=wf.MDX, level="custom"):
        if step == "separation":  # old v2 records, no longer emitted by the CLI
            with wf.transaction(self.job, self.work) as f:
                return f.append("request", step=step, tool=tool, level=level,
                                reason="test", scope="one", license="fixture")
        return self.cli("request", step, "--tool", tool, "--reason", "test",
                        "--level", level, "--scope", "one", "--license", "fixture")

    def separated(self):
        f = self.flow()
        data = dict(model=wf.MODEL, sha256=wf.HQ3, gain=1)
        for i, name in enumerate((wf.VOICE, wf.BACKING)):
            wav(self.job / name, 4+i)
            data[name] = f.proof(name, "02_stems")
        f.append("separate", **data)

    def preview(self, target):
        name = "03_analysis/" + target + ".wav"
        f = self.flow()
        tracks = [wf.SOURCE, wf.VOICE, wf.BACKING] if target == "stems" else [wf.VOICE, f.score["dry"]["path"]]
        wav(self.job / name, 3)
        f.append("preview", target=target, checks="fixture", listened="none",
                 players=[name, *tracks[1:]],
                 start=0, end=1/len(tracks), tracks=tracks, compare=f.proof(name, "03_analysis"))

    def native(self):
        self.separated()
        self.preview("stems")
        self.decide()
        (self.job / "04_sv2").mkdir()
        wf.create(self.job / "04_sv2/test.svp", editable())
        wav(self.job / "05_render/diagnostic.wav", 7)
        self.cli("native", "--project", "04_sv2/test.svp", "--dry", "05_render/diagnostic.wav",
                 "--settings", "fixture")

    def lyrics(self, confirmed=True):
        score = self.flow().score["project"]["sha256"]
        row = dict(time="0-1", notes="1", recognized="a", actual="a", correction="none",
                   readback="a", phonemes="a", confirmed=confirmed)
        wf.create(self.job / "03_analysis/lines.json", dict(score=score, corrected=score,
                  score_revision=self.flow().score_revision,
                  source="test", listened="fixture", repeats="none", tail="none", pitch="ok",
                  rhythm="ok", lines=[row]))
        self.cli("lyrics", "--project", "04_sv2/test.svp", "--report", "03_analysis/lines.json")

    def base(self):
        self.native()
        self.preview("score")
        self.decide()
        self.lyrics()

    def render(self, dry, project="04_sv2/test.svp"):
        return self.cli("render", "--project", project, "--dry", dry, "--singer", "test",
                        "--reopened", "ok", "--solo", "ok", "--zero", "ok", "--lyrics", "ok")



class WorkflowTest(Fixture):
    def test_mel_trial_requires_scoped_user_request_before_inference(self):
        self.separated()
        revision = self.flow().head
        for args in [(), ("--reply", "yes", "--revision", "old"), ("--revision", revision, "--reply", " ")]:
            with self.assertRaisesRegex(ValueError, "explicit user"):
                self.cli("compare-mel", *args)
        self.assertEqual(self.flow().head, revision)
        self.assertFalse((self.job / "02_stems/V01_MelBand_Kim").exists())

    def test_mel_trial_requires_hq3(self):
        before = self.flow().head
        with self.assertRaisesRegex(ValueError, "HQ3"):
            self.cli("compare-mel")
        self.assertEqual(self.flow().head, before)

    def test_mel_trial_does_not_replace_stems(self):
        self.separated()
        self.preview("stems")
        before = self.cli("status")
        self.addCleanup(setattr, cover, "MEL_PY", cover.MEL_PY)
        cover.MEL_PY = Path(sys.executable)
        (self.job / "02_stems/V01_MelBand_Kim").mkdir()
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.cli("compare-mel")
        self.assertEqual(self.cli("status"), before)

    def test_stage_and_cache_cannot_advance(self):
        wf.create(self.job / ".workflow/state.json", {"stage":"sv2"})
        self.assertFalse(self.cli("next")["sv2_allowed"])
        (self.job / "job.json").write_text('{"stage":"sv2"}')
        for action in ("audit", "separate", "release"):
            with self.assertRaises(ValueError):
                self.cli(action)

    def test_default_separation_and_manual_stems(self):
        self.assertEqual(self.cli("next")["next"], ["separate"])
        wav(self.job / wf.VOICE, 2)
        wav(self.job / wf.BACKING, 3)
        for action in ("native", "preview stems", "mix", "release", "lyrics"):
            with self.assertRaises(ValueError):
                self.flow().allowed(action)
        with self.assertRaises(ValueError):
            self.cli("separate")

    def test_pending_old_hq3_request_needs_no_decision(self):
        self.request()
        self.assertIsNone(self.cli("status")["waiting"])
        self.separated()
        self.assertFalse(self.cli("next")["sv2_allowed"])

    def test_model_download_once_and_verify_before_install(self):
        self.addCleanup(setattr, cover, "ROOT", cover.ROOT)
        self.addCleanup(setattr, cover.urllib.request, "urlopen", cover.urllib.request.urlopen)
        self.addCleanup(setattr, wf, "HQ3", wf.HQ3)
        cover.ROOT = self.work.parent
        target = cover.ROOT / "models" / wf.MODEL
        calls = []
        def download(url, timeout):
            calls.append(url)
            return io.BytesIO(self.original.read_bytes())
        cover.urllib.request.urlopen = download
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            cover.ensure_hq3()
        self.assertFalse(target.exists())
        wf.HQ3 = wf.digest(self.original)
        cover.ensure_hq3()
        cover.ensure_hq3()
        self.assertEqual(len(calls), 2)
        target.write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "Unexpected HQ3"):
            cover.ensure_hq3()
        self.assertEqual(target.read_bytes(), b"unexpected")

    def test_scope_and_revision(self):
        revision = self.request()["revision"]
        with self.assertRaises(ValueError):
            self.cli("decide", "approve", "--revision", "old", "--reply", "test")
        self.decide()
        with self.assertRaises(ValueError):
            self.flow().require_tool("mix", wf.MIXER)
        self.cli("cancel")
        self.request()
        with self.assertRaises(ValueError):
            self.cli("decide", "approve", "--revision", revision, "--reply", "test")

    def test_mandatory_human_review(self):
        self.separated()
        with self.assertRaises(ValueError):
            self.decide()
        self.preview("stems")
        self.assertFalse(self.cli("next")["sv2_allowed"])
        with self.assertRaisesRegex(ValueError, "Official backing"):
            self.cli("decide", "approve", "--revision", self.flow().head, "--reply", "test", "--use-official")
        self.decide("reject")
        with self.assertRaises(ValueError):
            self.flow().allowed("native")

    def test_changed_stems(self):
        self.native()
        wav(self.job / wf.VOICE, 12)
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            self.cli("status")

    def test_vocal2midi_first_after_native_rejection(self):
        self.native()
        args = ["request", "transcription", "--tool", "Vocal2Midi", "--level", "open-source",
                "--reason", "fixture", "--license", "fixture", "--scope", "fixture",
                "--research", "Xiantaidu/Vocal2Midi test version"]
        with self.assertRaises(ValueError):
            self.cli(*args)
        self.preview("score")
        self.decide("reject")
        self.assertIn("L2.1 Vocal2Midi", self.cli("next")["transcription_guidance"])
        self.assertEqual(self.cli(*args)["next"], ["decide"])
        self.decide()
        self.flow().require_tool("transcription", "Vocal2Midi")
        with self.assertRaises(ValueError):
            self.flow().require_tool("transcription", "GAME")

    def test_fallback_only_after_rejection(self):
        self.native()
        with self.assertRaises(ValueError):
            self.request("transcription", "SOME", "open-source")
        self.preview("score")
        self.decide("reject")
        self.assertIn("L2.1", self.cli("next")["transcription_guidance"])
        with self.assertRaisesRegex(ValueError, "Missing research"):
            self.request("transcription", "SOME", "open-source")
        args = ["request", "transcription", "--tool", "candidate-v1", "--level", "open-source",
                "--reason", "fixture", "--license", "fixture", "--scope", "fixture",
                "--research", "candidate-v1 and Vocal2Midi, synthetic sources"]
        with self.assertRaisesRegex(ValueError, "Missing vocal2midi_comparison"):
            self.cli(*args)
        self.cli(*args, "--vocal2midi-comparison", "candidate addresses the observed timing issue")
        self.assertIn("Vocal2Midi", self.cli("status")["waiting"]["research"])
        self.decide()
        self.assertEqual(self.flow().grant["tool"], "candidate-v1")
        self.assertIn("alternative", self.cli("status")["next"])
        with self.assertRaises(ValueError):
            self.flow().allowed("lyrics")

    def test_no_unresolved_lyrics(self):
        self.native()
        self.preview("score")
        self.decide()
        with self.assertRaises(ValueError):
            self.flow().allowed("render")
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            self.lyrics(False)

    def test_rerecognition_resets_base(self):
        self.base()
        self.cli("native", "--project", "04_sv2/test.svp", "--dry", "05_render/diagnostic.wav",
                 "--settings", "new")
        self.assertIsNone(self.flow().base)
        with self.assertRaises(ValueError):
            self.flow().allowed("render")
        self.preview("score")
        self.decide()
        with self.assertRaisesRegex(ValueError, "Stale lyric"):
            self.cli("lyrics", "--project", "04_sv2/test.svp", "--report", "03_analysis/lines.json")

    def test_original_diagnostic_and_renamed_stems(self):
        self.base()
        for p in (wf.SOURCE, wf.VOICE, wf.BACKING, "05_render/diagnostic.wav"):
            shutil.copyfile(self.job / p, self.job / "05_render/copy.wav")
            with self.assertRaises(ValueError):
                self.render("05_render/copy.wav")
        wav(self.job / "05_render/lead.wav", 9)
        self.render("05_render/lead.wav")
        with self.assertRaises(ValueError):
            self.flow().allowed("mix")
        with self.assertRaises(ValueError):
            self.cli("release")

    def test_concurrent_access_and_gap(self):
        with wf.transaction(self.job, self.work):
            with self.assertRaises(FileExistsError):
                self.request()
        self.request()
        self.decide()
        (self.job / ".workflow/00000001.event.json").rename(self.job / "missing")
        with self.assertRaisesRegex(ValueError, "Broken"):
            self.flow()

    def test_legacy_read_only(self):
        self.job = self.job.parent / "v002"
        self.job.mkdir()
        wf.create(self.job / "job.json", {"stage":"sv2"})
        self.assertEqual(self.cli("status")["stage"], "LEGACY_OR_UNMANAGED")
        self.assertEqual(self.cli("resume")["next"], ["prepare new batch"])
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, approved="07_final/song.wav")
        with self.assertRaises(ValueError):
            self.cli("release")
        self.assertEqual(len(list(self.job.iterdir())), 1)

    def test_silent(self):
        wav(self.job / "silent.wav", 0)
        with self.assertRaises(ValueError):
            wf.audio_info(self.job / "silent.wav")

    def test_revised_score_requires_new_review(self):
        self.native()
        self.preview("score")
        self.decide("reject")
        wf.create(self.job / "04_sv2/revision.svp", editable(64))
        wav(self.job / "05_render/revision.wav", 16)
        result = self.cli("revise", "--project", "04_sv2/revision.svp", "--dry",
                          "05_render/revision.wav", "--settings", "local correction")
        self.assertEqual(result["next"], ["preview score"])
        self.assertEqual(result["score"]["parent"]["path"], "04_sv2/test.svp")

    def test_no_cross_batch_decisions(self):
        decision = self.request()["revision"]
        self.job = self.job.parent / "v002"
        wav(self.job / wf.SOURCE, 10)
        wf.initialize(self.job, self.original)
        self.request()
        with self.assertRaisesRegex(ValueError, "Stale decision"):
            self.cli("decide", "approve", "--revision", decision, "--reply", "test")

    def test_no_external_or_traversal_evidence(self):
        for name in ("../00_original/song.wav", str(self.original)):
            with self.assertRaises(ValueError):
                self.flow().proof(name, "05_render")

    def test_approval_requires_actual_reply_field(self):
        revision = self.request()["revision"]
        with self.assertRaisesRegex(ValueError, "Missing reply"):
            self.cli("decide", "approve", "--revision", revision, "--reply", " ")

    def test_bad_adapter_and_unapproved_experiment(self):
        with self.assertRaisesRegex(ValueError, "Unsupported adapter"):
            self.request("separation", "arbitrary.py")
        with self.assertRaises(ValueError):
            self.flow().require_tool("tuning", "arrange_halo.py")

    def test_lyric_helper_cannot_read_another_song_or_batch(self):
        self.native()
        self.preview("score")
        self.decide()
        self.request("lyrics", "ja_review.py")
        self.decide()
        script = self.work.parent / "scripts/lyrics/ja_review.py"
        src = self.job / self.flow().score["project"]["path"]
        out = self.job / "04_sv2/reviewed.svp"
        for folder in (self.work / "other/00_original", self.job.parent / "v002", self.original.parent):
            folder.mkdir(parents=True, exist_ok=True)
            lyrics = folder / "song.lrc"
            lyrics.write_text("fixture")
            if folder == self.original.parent:
                wf.guard_experiment(script, [src, lyrics, out])
            else:
                with self.assertRaisesRegex(ValueError, "current batch"):
                    wf.guard_experiment(script, [src, lyrics, out])
        self.assertFalse(out.exists())
