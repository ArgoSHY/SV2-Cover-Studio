"""Isolated CLI and FFmpeg checks. The separation and editor are synthetic fixtures."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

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
    cli("archive")
    song = work / "試 曲/00_original/試 曲.mkv"
    assert wf.digest(song) == original_hash and song.with_suffix(".lrc").exists()
    result = cli("prepare", song, "--audio-track", "1")
    assert result["audio_track"] == 1 and result["stage"] == "CONVERTED"
    job = Path(result["job"])
    tone(song.parent / "off.wav", 880)
    official = ["--file", "off.wav", "--origin", "fixture", "--alignment", "0"]
    cli("official", job, *official, blocked=True)
    cli("separate", job, blocked=True)

    def yes(data):
        return cli("decide", job, "approve", "--revision", data["revision"], "--reply", "fixture")

    def request(step, tool):
        options = ["--version", "6b", "--label", "テスト"] if step == "mix" else []
        yes(cli("request", job, step, "--tool", tool, "--level", "custom", *options,
                "--reason", "fixture", "--license", "test", "--scope", "one"))

    def preview(target):
        result = cli("preview", job, target, "--checks", "fixture", "--listened", "test")
        for player in result["waiting"]["players"]:
            assert (job / player).is_file()
        return result

    request("separation", wf.MDX)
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
    wf.create(job / project, {"tracks":[{"mainGroup":{"notes":[{"pitch":60}]}}]})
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
    assert not (job / "07_final").exists()
    yes(final)
    result = cli("release", job)
    assert result == cli("release", job)
    assert len(result["files"]) == 6
    assert all(Path(p).stat().st_size > 1000 and "V06B_テスト" in p for p in result["files"])
    assert wf.digest(job / result["approved"]) == final["waiting"]["master"]["sha256"]
    snapshot = subprocess.check_output([sys.executable, "-B", root / "scripts/handoff.py", job,
                                        "--approved", result["approved"]])
    saved = wf.read(Path(json.loads(snapshot)["handoff"]))
    assert saved["decisions"]["approved"] == result["approved"]
    assert saved["stage"] == "FINAL_APPROVED"
    (job / result["approved"]).write_bytes(b"conflicting copy")
    cli("release", job, blocked=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        repo = Path(__file__).resolve().parents[1]
        shutil.copy(repo / "cover.py", root)
        shutil.copytree(repo / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        run(root)
    print("PASS: isolated workflow and audio I/O. No model or SV2 inference.")
