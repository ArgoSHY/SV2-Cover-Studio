"""All projects, opinions and listening records here are synthetic."""
from pathlib import Path

from test_workflow import Fixture, editable, handoff, wav, wf
import review


class GuidanceTest(Fixture):
    def test_limits_and_read_only_preflight(self):
        self.base()
        old = self.flow().status()
        candidate = "04_sv2/demo_V15_候选.svp"
        wf.create(self.job / candidate, editable(62))
        path = handoff.snapshot(self.job, direction="明亮", praise=[["句尾", "第二段", "很好"]],
                                temporary=[["音色", "第二段", "暂用 V14"]],
                                lock=[["M", "旋律", "第一句", "以后不要改这句的旋律"]],
                                candidate=[candidate])
        first = wf.read(path)
        before = wf.digest(path)
        view = handoff.guidance(self.flow(), first)
        self.assertEqual(view["song"]["locks"], {"M": dict(target="旋律", scope="第一句", quote="以后不要改这句的旋律")})
        self.assertEqual(view["global_preferences"], [])
        self.assertEqual(view["round"]["candidates"][0]["path"], candidate)
        self.assertEqual(len(view["round"]["temporary"]), 1)
        checkpoint = wf.read(handoff.snapshot(self.job))
        self.assertNotIn("global_preferences", checkpoint["guidance"])
        self.assertEqual(handoff.guidance(self.flow(), checkpoint), {**view, "lock_events":[]})
        self.assertEqual(self.flow().status(), old)
        self.assertEqual(wf.digest(path), before)
        self.cli("select-project", "--project", candidate)
        # Even a switch back to the same SVP begins another round.
        self.cli("select-project", "--project", old["main_project"]["path"])
        updated = handoff.guidance(self.flow(), handoff.latest(self.job))
        self.assertEqual(updated["round"], {"baseline":old["main_project"]})
        self.assertEqual(updated["song"], view["song"])
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, unlock=[["M", " "]])
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, lock=[["M", "音色", "全段", "扩大"]])
        released = wf.read(handoff.snapshot(self.job, unlock=[["M", "可以再改"]]))["guidance"]
        self.assertEqual(released["song"]["locks"], {})
        self.assertEqual(released["lock_events"][0]["previous"]["target"], "旋律")
        self.assertEqual(wf.digest(path), before)

    def test_song_batches_are_separate_from_workspace(self):
        pref = [{"target":"试听", "quote":"每个项目都听原音量"}]
        wf.create(self.work / ".sv2-preferences.json", pref)
        handoff.snapshot(self.job, direction="清晰", praise=[["音色", "第一句", "很好"]],
                         lock=[["word", "歌词", "尾句", "保留此处不再动"]],
                         temporary=[["音高", "第二句", "暂用"]])
        same = self.job.parent / "v002"
        wav(same / wf.SOURCE, 10)
        wf.initialize(same, self.original)
        view = handoff.guidance(wf.Flow(same, self.work))
        self.assertEqual(view["song"]["direction"], "清晰")
        self.assertEqual(view["song"]["praise"][0]["scope"], "第一句")
        self.assertIn("word", view["song"]["locks"])
        self.assertNotIn("temporary", view["round"])
        handoff.snapshot(same, unlock=[["word", "可以了"]])
        self.assertEqual(handoff.guidance(self.flow())["song"]["locks"], {})
        other = self.work / "other/v001"
        original = other.parent / "00_original/song.wav"
        wav(original, 22)
        wav(other / wf.SOURCE, 22)
        wf.initialize(other, original)
        separate = handoff.guidance(wf.Flow(other, self.work))
        self.assertEqual(separate["song"], {"locks": {}, "praise": []})
        self.assertEqual(separate["global_preferences"], pref)
        retired = wf.read(handoff.snapshot(self.job, end_round=True))
        self.assertEqual(handoff.guidance(self.flow(), retired)["round"], {"baseline":None})


class ReviewTest(Fixture):
    def setUp(self):
        super().setUp()
        self.base()
        self.baseline = "04_sv2/demo_V14_原版.svp"
        self.candidate = "04_sv2/demo_V15B_候选.svp"
        wf.create(self.job / self.baseline, editable(61))
        wf.create(self.job / self.candidate, editable(62))
        self.cli("select-project", "--project", self.baseline)
        handoff.snapshot(self.job, candidate=[self.candidate])
        wav(self.job / "05_render/demo_V14_原版.wav", 101)
        wav(self.job / "05_render/demo_V15B_候选.wav", 102)

    def test_discovery_refuses_ambiguity_or_missing_mix(self):
        flow = self.flow()
        found = review.exports(flow, {})
        self.assertEqual(list(found), ["V14", "V15B"])
        self.assertEqual(found["V14"]["project"], flow.main_project)
        self.assertNotIn("mix", found["V15B"])
        wav(self.job / "06_mix/V14/demo_V14_原版.wav", 103)
        with self.assertRaisesRegex(ValueError, "Missing mixes"):
            review.exports(flow, {})
        duplicate = "05_render/demo_V14_重复.wav"
        wav(self.job / duplicate, 104)
        with self.assertRaisesRegex(ValueError, "2 matches"):
            review.exports(flow, {"dry_only":True})
        found = review.exports(flow, {"dry_only": True, "versions":{"V14":{"dry":duplicate}}})
        self.assertEqual(found["V14"]["dry"]["path"], duplicate)
        with self.assertRaises(ValueError):
            review.exports(flow, {"versions":{"V14":{"dry":"../test.wav"}}})
        with self.assertRaises(ValueError):
            handoff.snapshot(self.job, candidate=[self.baseline])
        (self.job / self.candidate).write_text("{}")
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            review.exports(flow, {})

    def test_section_ids_are_independent_of_steps(self):
        row = dict(start=.2, end=.6, previewIn=.1, previewOut=.8, title="起音", change="力度", steps=[3,9])
        plan = dict(sections=[row], steps=[dict(step=i, action="edit", version="V15B") for i in [3,9]])
        self.assertEqual(review.intervals(plan, ["V14","V15B"])[0]["id"], 1)
        for change in ({"steps":[2]}, {"steps":[True]}, {"previewIn":.3}, {"end":float("nan")},
                       {"versions":["V15B","V14"]}, {"versions":["V14","V16"]}):
            with self.assertRaises(ValueError):
                review.intervals(dict(plan, sections=[dict(row, **change)]), ["V14","V15B"])
        sample = wf.read(Path(__file__).resolve().parents[1] / "examples/review-plan.json")
        self.assertTrue(review.intervals(sample, [sample["baseline"], *sample["candidates"]]))

    def test_scan_does_not_flag_uniform_gain_or_shared_rests(self):
        report = review.level_flags([-22,-23,-22,-24,-22,-23,-88,-21],
                                    [-20,-21,-49,-89,-20,-21,-70,-10])
        self.assertEqual(report["median_offset_db"], 2)
        self.assertEqual([(s["start"],s["end"]) for s in report["listen_only"]], [(.4,.8),(1.4,1.6)])
        self.assertFalse(report["length_mismatch"])
        self.assertTrue(review.level_flags([-12], [-15,-15])["length_mismatch"])

    def test_scan_flags_an_inherited_dip_that_cancels_in_a_b(self):
        old = [-24]*195 + [-36]*10 + [-24]*25 + [-12] + [-24]*10
        new = [db+2 for db in old]
        self.assertEqual(review.level_flags(old, new)["listen_only"], [])
        for levels in (old, new):
            flags = review.local_flags(levels)["listen_only"]
            self.assertEqual(flags, [dict(start=39, end=41, delta_db=-12),
                                     dict(start=46, end=46.2, delta_db=12)])
        self.assertEqual(review.local_flags([-90]*4 + [-25]*2 + [-90]*4)["listen_only"], [])
        self.assertEqual(review.local_flags([-12]*50 + [-28]*25)["listen_only"], [])

    def test_feedback_is_data_only_and_bound_to_revision_and_exports(self):
        flow = self.flow()
        key = "abcd1234abcd1234"
        record = self.job / "03_analysis/reviews" / key / "record.json"
        record.parent.mkdir(parents=True)
        versions = review.exports(flow, {})
        wf.create(record, dict(job_id=wf.read(self.job / "job.json")["id"], revision=flow.head,
                               baseline="V14", versions=versions, reference={},
                               sections=[dict(id=1, title="连读", start=.1, end=.9, versions=list(versions))],
                               media=[dict(dry={"V14":dict(lufs=None)})]))
        answer = dict(id=1, pick="V15B", note="同意", mode="dry", matched=False)
        path = "03_analysis/feedback.json"
        data = dict(schema=1, key=key, record=wf.digest(record), answers=[answer])
        wf.create(self.job / path, data)
        for i, override in enumerate(({"pick":"V15"}, {"id":2}, {"lock":True}, {"mode":"mix"},
                                      {"matched":1}, {"matched":True})):
            bad = f"03_analysis/bad{i}.json"
            wf.create(self.job / bad, dict(data, answers=[dict(answer, **override)]))
            with self.assertRaises(ValueError):
                handoff.snapshot(self.job, feedback=bad)
        wrong = "03_analysis/wrong.json"
        wf.create(self.job / wrong, dict(data, record="0"*64))
        with self.assertRaisesRegex(ValueError, "mismatch"):
            handoff.snapshot(self.job, feedback=wrong)
        checkpoint = wf.read(handoff.snapshot(self.job, feedback=path))
        self.assertEqual(set(checkpoint["guidance"]["round"]["feedback"][0]), {"file", "record"})
        self.assertEqual(self.cli("resume")["feedback"], [path])
        notes = handoff.guidance(self.flow(), checkpoint)
        self.assertEqual(notes["round"]["feedback"][0]["answers"], [answer])
        extra = dict(data, key="abcd1234abcd5678")
        extra_record = record.parent.parent / extra["key"] / "record.json"
        extra_record.parent.mkdir()
        wf.create(extra_record, dict(wf.read(record), sections=[dict(id=1, title="副歌", start=.1, end=.5,
                                                                    versions=list(versions))]))
        extra["record"] = wf.digest(extra_record)
        wf.create(self.job / "03_analysis/extra.json", extra)
        combined = wf.read(handoff.snapshot(self.job, feedback=["03_analysis/extra.json", path]))
        pages = handoff.guidance(self.flow(), combined)["round"]["feedback"]
        self.assertEqual([page["sections"][0]["title"] for page in pages], ["连读", "副歌"])
        self.assertEqual(pages[0]["projects"]["V15B"], versions["V15B"]["project"])
        other = "04_sv2/demo_V16_替换.svp"
        wf.create(self.job / other, editable(63))
        with self.assertRaisesRegex(ValueError, "different candidate"):
            handoff.snapshot(self.job, candidate=[other], feedback=path)
        replaced = wf.read(handoff.snapshot(self.job, candidate=[other]))
        self.assertNotIn("feedback", replaced["guidance"]["round"])
        self.assertEqual(notes["song"]["locks"], {})
        self.assertEqual(self.flow().status(), flow.status())
        self.cli("select-project","--project",self.candidate)
        with self.assertRaisesRegex(ValueError, "historical"):
            handoff.snapshot(self.job, feedback=path)
        self.assertNotIn("feedback", handoff.guidance(self.flow(), handoff.latest(self.job))["round"])
        import retrospective
        self.addCleanup(setattr, retrospective, "WORK", retrospective.WORK)
        retrospective.WORK = self.work
        history = retrospective.report(self.job)["feedback"]
        self.assertEqual(len(history), 2)
        for item in history:
            self.assertFalse(item["current"])
            self.assertEqual(item["feedback"]["answers"], [answer])
        wav(self.job / versions["V15B"]["dry"]["path"], 110)
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            review.read_feedback(flow, path)
