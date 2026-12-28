"""Isolated CLI and FFmpeg checks. The separation and editor are synthetic fixtures."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import workflow as wf


def run(root):
    def cli(*args, blocked=False):
        result = subprocess.run([sys.executable, "-B", root / "cover.py", *args],
                                capture_output=True, cwd=root)
        data = json.loads(result.stdout.splitlines()[-1])
        if bool(result.returncode) != blocked:
            raise RuntimeError(data)
        return data

    ff = cli("doctor")["ffmpeg"]
    if not ff:
        raise RuntimeError("Set FFMPEG before running smoke.py")

    def tone(path, freq, channels=2):
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([ff, "-v", "error", "-n", "-f", "lavfi", "-i", f"sine=f={freq}:d=1",
                        "-ac", str(channels), path], check=True)

    work = root / "work"
    song = root / "試 曲.mkv"
    subprocess.run([ff, "-v", "error", "-n", "-f", "lavfi", "-i", "color=s=64x64:d=1",
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo:d=1",
                    "-f", "lavfi", "-i", "sine=f=220:d=1", "-map", "0:v", "-map", "1:a",
                    "-map", "2:a", "-c:v", "ffv1", "-c:a", "pcm_s16le", song], check=True)
    original_hash = wf.digest(song)
    song.with_suffix(".lrc").write_text("[00:00]test")
    archived = cli("archive", "--song", song)
    song = work / "0001_試 曲/00_original/試 曲.mkv"
    assert Path(archived["originals"][0]) == song
    assert wf.digest(song) == original_hash and song.with_suffix(".lrc").exists()
    result = cli("prepare", song, "--audio-track", "1")
    assert result["audio_track"] == 1 and result["stage"] == "CONVERTED"
    job = Path(result["job"])
    summary = cli("resume", job)
    assert summary["next"] == ["separate"] and summary["job"] == "work/0001_試 曲/v001"
    assert Path(cli("new", "--title", "another")["project"]).name == "0002_another"
    tone(song.parent / "off.wav", 880)
    official = ["--file", "off.wav", "--origin", "fixture", "--alignment", "0"]
    cli("official", job, *official, blocked=True)
    assert result["next"] == ["separate"] and result["waiting"] is None

    def yes(data):
        return cli("decide", job, "approve", "--revision", data["revision"], "--reply", "fixture")

    def request(step, tool):
        options = ["--version", "6b", "--label", "テスト"] if step == "mix" else []
        yes(cli("request", job, step, "--tool", tool, "--level", "custom", *options,
                "--reason", "fixture", "--license", "test", "--scope", "one"))

    def preview(target):
        result = cli("preview", job, target, "--checks", "fixture", "--listened", "test")
        for player, markup in zip(result["waiting"]["players"], result["player_markdown"], strict=True):
            assert (job / player).is_file()
            assert markup.startswith("![") and unquote(markup.split("](")[1][:-1]) == (job / player).as_posix()
        return result

    # Never invoke a model or open SV2. Simulate completed adapter output in this temp root only.
    f = wf.Flow(job, work)
    stems = {}
    for i, name in enumerate((wf.VOICE, wf.BACKING)):
        tone(job / name, 330+i*110)
        stems[name] = f.proof(name, "02_stems")
    f.append("separate", model=wf.MODEL, sha256=wf.HQ3, gain=1, **stems)
    cli("official", job, *official)
    review = preview("stems")
    assert review["waiting"]["tracks"] == [wf.SOURCE, wf.VOICE, wf.BACKING, wf.OFFICIAL]
    assert not review["sv2_allowed"]
    approved = cli("decide", job, "approve", "--revision", review["revision"],
                   "--reply", "fixture", "--use-official")
    assert approved["sv2_allowed"] and approved["backing"] == wf.OFFICIAL
    project = "04_sv2/test.svp"
    (job / "04_sv2").mkdir()
    score = {"tracks":[
        {"mainGroup":{"notes":[{"pitch":60, "onset":0, "duration":1000}]}},
        {"mainRef":{"isInstrumental": True, "audio":{"filename":"../02_stems/backing.wav"}}}
    ]}
    wf.create(job / "04_sv2/wrong.svp", score)
    cli("check-project", job, "--project", "04_sv2/wrong.svp", blocked=True)
    score["tracks"][1]["mainRef"]["audio"]["filename"] = str(job / wf.OFFICIAL)
    wf.create(job / project, score)
    assert cli("check-project", job, "--project", project)["backing_track"] == 2
    tone(job / "05_render/diagnostic.wav", 550, 1)
    cli("native", job, "--project", project, "--dry", "05_render/diagnostic.wav", "--settings", "test")
    yes(preview("score"))
    digest = wf.digest(job / project)
    wf.create(job / "03_analysis/lines.json", dict(score=digest, corrected=digest, source="fixture",
              score_revision=cli("status", job)["score_revision"],
              listened="fixture", repeats="none", tail="none", pitch="ok", rhythm="ok",
              lines=[dict(time="0-1", notes="1", recognized="a", actual="a", correction="none",
                          readback="a", phonemes="a", confirmed=True)]))
    cli("lyrics", job, "--project", project, "--report", "03_analysis/lines.json")
    tone(job / "05_render/lead.wav", 660, 1)
    cli("render", job, "--project", project, "--dry", "05_render/lead.wav",
        "--singer", "test", "--reopened", "ok", "--solo", "ok", "--zero", "ok", "--lyrics", "ok")
    request("mix", wf.MIXER)
    cli("mix", job, "--version", "6b", "--label", "テスト", "--gain", "4", blocked=True)
    cli("mix", job, "--version", "6b", "--label", "テスト")
    cli("release", job, blocked=True)
    final = preview("final")
    assert final["mix"]["backing"]["path"] == wf.OFFICIAL
    assert Path(final["mix"]["files"][0]["path"]).name.startswith("試 曲_V06B_")
    assert not (job / "07_final").exists()
    yes(final)
    result = cli("release", job)
    assert result["main_project"]["path"] == project
    assert result == cli("release", job)
    assert len(result["files"]) == 6
    assert all(Path(p).stat().st_size > 1000 and "V06B_テスト" in p for p in result["files"])
    assert wf.digest(job / result["approved"]) == final["waiting"]["master"]["sha256"]
    snapshot = subprocess.check_output([sys.executable, "-B", root / "scripts/handoff.py", job,
                                        "--approved", result["approved"]])
    saved = wf.read(Path(json.loads(snapshot)["handoff"]))
    assert "files" not in saved and cli("resume", job)["decisions_current"]
    assert saved["decisions"]["approved"] == result["approved"]
    assert saved["decisions"]["project"] == project
    assert saved["stage"] == "FINAL_APPROVED"
    retrospective = [sys.executable, "-B", root / "scripts/retrospective.py"]
    checks = [sys.executable, "-B", root / "scripts/cleanup.py", job]
    prior_status = cli("next", job)
    sign = json.loads(subprocess.check_output([*retrospective, "sign", job, "experience", "-",
                                               "--action", "test", "--source", "measured",
                                               "--observation", "uncertain", "--version", "V06B"]))
    subprocess.check_output([*retrospective, "decide", job, Path(sign["file"]).stem, "defer", "--reply", "test"])
    report = json.loads(subprocess.check_output([*retrospective, "report", job]))
    assert len(report["release_copies"]) == 6 and all(c["matches"] for c in report["release_copies"])
    assert report["signs"][0]["status"] == "defer"
    scratch = job / "03_analysis/preview_spare.wav"
    tone(scratch, 320)
    assert json.loads(subprocess.check_output([*checks, "--scan"]))["candidates"] == 1
    proposed = json.loads(subprocess.check_output([*checks, "--plan"]))
    response = json.loads(subprocess.check_output([*checks, "--apply", proposed["plan"],
                                                   "--confirm", proposed["sha256"], "--reply", "fixture"]))
    assert not scratch.exists() and response["files"] == 1 and cli("audit", job) == prior_status
    assert all(Path(p).exists() for p in result["files"])
    (job / result["approved"]).write_bytes(b"conflicting copy")
    report = json.loads(subprocess.check_output([*retrospective, "report", job]))
    assert not report["release_copies"][0]["matches"] and report["release_copies"][1]["matches"]
    assert json.loads(subprocess.check_output([*checks, "--scan"]))["blockers"]
    cli("release", job, blocked=True)
    shutil.copyfile(job / final["mix"]["files"][0]["path"], job / result["approved"])
    # The user can keep editing after acceptance. Old releases stay on disk only.
    tuned = "04_sv2/tuned.svp"
    score["tracks"][0]["mainGroup"]["notes"][0]["pitch"] = 61
    wf.create(job / tuned, score)
    # Segment numbers, audio modes and feedback remain independent of the workflow ledger.
    tone(job / "05_render/demo_V07_试验.wav", 720)
    tone(job / "06_mix/demo_V07_试验.wav", 770)
    plan = "03_analysis/compare.json"
    wf.create(job / plan, dict(baseline="V06B", candidates=["V07"], versions={
        "V06B": dict(project=project, dry="05_render/lead.wav"), "V07": dict(project=tuned)},
        sections=[dict(title="test </script>", change="gain", start=.2, end=.7,
                       previewIn=.1, previewOut=.9, steps=[8])],
        steps=[dict(step=8, version="V07", action="private technical log")]))
    status = cli("status", job)
    cmd = [sys.executable, "-B", root / "scripts/review.py", job, "--plan", plan, "--scan"]
    report = json.loads(subprocess.check_output(cmd))
    assert report["modes"] == ["dry", "mix"] and report["steps"] == 1
    assert len(report["player_markdown"]) == 4
    assert all(line.startswith("![") and line.endswith(".wav)") for line in report["player_markdown"])
    assert report["scan"]["dry"]["V07"]["compared_seconds"] == 1
    assert report["local_flags"]["dry"]["V07"] == 0
    page = Path(report["page"]).read_text(encoding="utf8")
    assert "test </script>" not in page and "private technical log" not in page
    content = page.split('<script id="review-data" type="application/json">')[1].split("</script>")[0]
    payload = json.loads(content)
    assert payload["rows"][0]["id"] == 1 and "steps" not in payload["rows"][0]
    for mode in report["modes"]:
        clips = payload["media"][0][mode]
        assert set(clips) == {"原唱", "V06B", "V07"}
        assert all(f'id="{c["clip"]}" type="audio/wav">UklGR' in page and c["lufs"] is not None
                   for c in clips.values())
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    feedback = "03_analysis/replies.json"
    wf.create(job / feedback, dict(schema=1, key=payload["key"], record=payload["record"],
                                 answers=[dict(id=1, pick="V07", note="test", matched=True, mode="mix")]))
    handoff = [sys.executable, "-B", root / "scripts/handoff.py", job]
    subprocess.check_output([*handoff, "--feedback", feedback])
    view = json.loads(subprocess.check_output([*handoff, "--show-guidance"]))
    assert view["round"]["feedback"][0]["answers"][0]["pick"] == "V07"
    assert cli("status", job) == status
    selected = cli("select-project", job, "--project", tuned)
    assert selected["stage"] == "BASE_VERIFIED" and selected["main_project"]["path"] == tuned
    assert all(selected[k] is None for k in ("render", "mix", "accepted"))
    cli("release", job, blocked=True)
    new_snapshot = subprocess.check_output([sys.executable, "-B", root / "scripts/handoff.py", job])
    assert wf.read(Path(json.loads(new_snapshot)["handoff"]))["decisions"] == {"project": tuned}
    assert wf.digest(job / result["approved"]) == final["waiting"]["master"]["sha256"]
    assert (job / final["mix"]["files"][0]["path"]).is_file()

    # The selected V07 already has a native mix. Do not run a mixer or require a registered solo.
    master = "06_mix/demo_V07_试验.wav"
    native_hash = wf.digest(job / master)
    native = cli("native-mix", job, "--project", tuned, "--master", master, "--reopened", "fixture",
                 "--tracks", "singer + official", "--zero", "full length")
    assert native["stage"] == "MIXED" and native["render"] is None
    assert native["mix"]["backing"]["path"] == wf.OFFICIAL
    pending = preview("final")
    subprocess.check_output([*handoff, "--delivered", "project", "mix", "--verified", "fixture"])
    view = cli("resume", job)
    assert view["delivery"]["status"] == "recorded" and view["audio"]["approval"] == "pending"
    assert view["delivery"]["files"]["mix"] == master and view["revision"] == pending["revision"]
    cli("release", job, blocked=True)
    yes(pending)
    live = cli("release", job)
    assert len(live["files"]) == 2 and all(wf.digest(Path(p)) == native_hash for p in live["files"])
    assert cli("resume", job)["audio"] == dict(method="SV2", approval="approved", archive="verified")
    assert wf.digest(job / result["approved"]) == final["waiting"]["master"]["sha256"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        repo = Path(__file__).resolve().parents[1]
        shutil.copy(repo / "cover.py", root)
        shutil.copytree(repo / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        run(root)
    print("PASS: isolated workflow and audio I/O. No model or SV2 inference.")
