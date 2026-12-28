"""Offline SV2 workflow. Machine-readable result on the last stdout line."""
import argparse
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
sys.path.insert(0, str(ROOT / "scripts"))
import workflow as wf
from library import (AUDIO, VIDEO, audio_player, intake, local, mix_target, transfer, publish_new,
                     new_project, check_first_batch, display_title)

FF = os.getenv("FFMPEG") or shutil.which("ffmpeg")
MEL_PY = ROOT / ".local/mel/env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def audio(out, *args):
    wf.check(FF, "Set FFMPEG or add ffmpeg to PATH")
    subprocess.run([FF, "-v", "error", "-n", *map(str, args), "-ar", "44100", "-ac", "2",
                    str(local(out))], check=True, stdin=subprocess.DEVNULL)


def doctor():
    sys.path.insert(0, str(ROOT / ".local/pkgs"))
    ff = shutil.which(FF) if FF else None
    ready = all(importlib.util.find_spec(x) for x in ("numpy", "onnxruntime"))
    model = ROOT / "models" / wf.MODEL
    return dict(python=sys.version.split()[0], ffmpeg=ff, separator=shutil.which("audio-separator"),
                mdx_runtime=ready, hq3_model=model.is_file() and wf.digest(model) == wf.HQ3,
                melband_files=MEL_PY.is_file() and all((ROOT / "models/melband-kim" / name).is_file()
                    for name in ("vocals_mel_band_roformer.ckpt", "vocals_mel_band_roformer.yaml", "download_checks.json")),
                workflow=2, sv2="requires separate desktop check after stem approval")


def extract_audio(original, source, track):
    wf.check(track >= 0 and original.suffix.lower() in AUDIO | VIDEO, "Invalid local media or audio track")
    audio(source, "-protocol_whitelist", "file", "-i", original, "-map", f"0:a:{track}",
          "-vn", "-sn", "-dn", "-c:a", "pcm_s16le")
    return wf.audio_info(source)


def prepare(song, track=0):
    original = local(song.absolute())
    wf.check(original.is_file() and original.is_relative_to(WORK), "Archive the original in work/<song>/00_original first")
    parts = original.relative_to(WORK).parts
    wf.check(len(parts) >= 3 and parts[1] == "00_original" and parts[0] != "_runs", "Expected 00_original")
    base = WORK / parts[0]
    versions = [int(p.name[1:]) for p in base.glob("v*") if p.name[1:].isdigit() and p.is_dir()]
    if not versions:
        check_first_batch(base)
    job = base / f"v{max(versions, default=0)+1:03d}"
    job.mkdir()
    source = job / wf.SOURCE
    source.parent.mkdir()
    print(f"Job: {job}", file=sys.stderr)
    extract_audio(original, source, track)
    wf.initialize(job, original, track)
    return wf.Flow(job, WORK).status()


def official(flow, a):
    flow.allowed("official")
    original = wf.inside(flow.job.parent / "00_original", a.file)
    wf.required(vars(a), "origin", "alignment")
    output = local(flow.job / wf.OFFICIAL)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        candidate = Path(folder) / "candidate.wav"
        duration, pcm = extract_audio(original, candidate, a.audio_track)
        wf.check(abs(duration - wf.audio_info(flow.job / wf.SOURCE)[0]) <= .1
                 and pcm not in flow.samples and wf.digest(original) != flow.original_hash,
                 "Official backing must be distinct and aligned within 100 ms")
        transfer([(candidate, output)])
    return flow.append("official", original=Path(a.file).as_posix(), sha256=wf.digest(original),
                       audio_track=a.audio_track, origin=a.origin, alignment=a.alignment,
                       audio=flow.proof(wf.OFFICIAL, "02_stems"))


def ensure_hq3():
    model = local(ROOT / "models" / wf.MODEL)
    if model.exists():
        wf.check(model.is_file() and wf.digest(model) == wf.HQ3,
                 "Unexpected HQ3 file. Preserved existing file, check model source.")
        return
    model.parent.mkdir(exist_ok=True)
    url = "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/" + wf.MODEL
    with tempfile.TemporaryDirectory(dir=model.parent) as folder:
        part = Path(folder) / wf.MODEL
        with urllib.request.urlopen(url, timeout=90) as response, part.open("xb") as f:
            shutil.copyfileobj(response, f)
        wf.check(wf.digest(part) == wf.HQ3, "HQ3 download failed SHA-256 verification")
        publish_new(part, model)


def ensure_runtime():
    packages = local(ROOT / ".local/pkgs")
    sys.path.insert(0, str(packages))
    if not all(importlib.util.find_spec(x) for x in ("numpy", "onnxruntime")):
        subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:",
                        "--no-deps", "--target", str(packages), "-r",
                        str(ROOT / "requirements/requirements-mdx.txt")], check=True)
        importlib.invalidate_caches()


def separate(flow):
    flow.allowed("separate")
    job = flow.job
    local(job / "02_stems").mkdir(exist_ok=True)
    for name in (wf.VOICE, wf.BACKING):
        wf.check(not local(job / name).exists(), "Stem already exists. Prepare a fresh batch.")
    ensure_hq3()
    ensure_runtime()
    from separation import mdx
    info = mdx.run(flow)
    for name in (wf.VOICE, wf.BACKING):
        info[name] = flow.proof(name, "02_stems")
    return flow.append("separate", **info)


def compare_mel(flow, a):
    """Produce a side-by-side trial without changing existing evidence or decisions."""
    wf.check(flow.state != "CONVERTED", "Run default HQ3 separation first")
    job = flow.job
    stem_dir = local(job / "02_stems")
    output = local(stem_dir / "V01_MelBand_Kim")
    wf.check(not output.exists(), "Mel-Band trial already exists. See comparison.json")
    wf.check(a.revision == flow.head and a.reply and a.reply.strip(),
             "Mel-Band comparison requires the current --revision and explicit user --reply")
    wf.check(FF and shutil.which(FF), "Set FFMPEG or add ffmpeg to PATH")
    wf.check(MEL_PY.is_file(), "Missing isolated Mel-Band environment")
    source = job / wf.SOURCE
    length = wf.audio_info(source)[0]
    wf.check(math.isfinite(a.start) and math.isfinite(a.seconds) and
             0 <= a.start < length and a.seconds > 0, "Choose a valid comparison interval")
    env = os.environ.copy()
    env["PATH"] = str(Path(FF).parent) + os.pathsep + env.get("PATH", "")
    with tempfile.TemporaryDirectory(dir=stem_dir) as temp:
        folder = Path(temp)
        result = subprocess.run([MEL_PY, "-I", ROOT / "scripts/separation/melband.py", source, folder],
                                cwd=folder, env=env, stdout=subprocess.PIPE, check=True)
        info = json.loads(result.stdout.splitlines()[-1])
        tracks = [source, job / wf.VOICE, folder / "reference.wav", job / wf.BACKING, folder / "backing.wav"]
        for path in tracks:
            wf.check(abs(wf.audio_info(path)[0] - length) < .01, "Trial length differs from original")
        end = min(a.start + a.seconds, length)
        args, filters = [], []
        for i, path in enumerate(tracks):
            args.extend(["-i", path])
            filters.append(f"[{i}:a]atrim=start={a.start}:end={end},asetpts=PTS-STARTPTS,"
                           f"aresample=44100,aformat=channel_layouts=stereo[a{i}]")
        filters.append("[a0][a1][a2][a3][a4]concat=n=5:v=0:a=1")
        audio(folder / "compare.wav", *args, "-filter_complex", ";".join(filters))
        wf.check(abs(wf.audio_info(folder / "compare.wav")[0] - 5*(end-a.start)) < .02,
                 "Incomplete five-part trial")
        info.update(start=a.start, end=end, revision=flow.head, reply=a.reply, batch=flow.batch_id,
                    order=["source", "HQ3 vocals", "Kim vocals", "HQ3 backing", "Kim backing"],
                    hashes=[wf.digest(path) for path in tracks])
        wf.create(folder / "comparison.json", info)
        names = ["compare.wav", "reference.wav", "backing.wav", "comparison.json"]
        output.mkdir()
        transfer([(folder / name, output / name) for name in names])
    return dict(trial=info, players=[str(output / name) for name in names[:3]], stage=flow.state)


def preview(flow, a):
    flow.allowed("preview " + a.target)
    data = dict(target=a.target, checks=a.checks, listened=a.listened)
    if a.target == "final":
        data["master"] = flow.mix["files"][0]
        data["players"] = [data["master"]["path"]]
    else:
        tracks = (flow.stem_tracks() if a.target == "stems"
                  else [wf.VOICE, flow.score["dry"]["path"]])
        duration = min(wf.audio_info(flow.job / p)[0] for p in tracks)
        start, end = a.start, min(a.start+a.seconds, duration)
        wf.check(math.isfinite(start) and math.isfinite(a.seconds) and 0 <= start < end,
                 "Select an audible interval within the recording")
        name = f"03_analysis/{a.target}-{flow.seq+1:08d}-compare.wav"
        path = wf.inside(flow.job, name)
        path.parent.mkdir(exist_ok=True)
        args, parts = [], []
        for i, track in enumerate(tracks):
            args.extend(["-i", flow.job / track])
            parts.append(f"[{i}:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS,"
                         f"aresample=44100,aformat=channel_layouts=stereo[a{i}]")
        parts.append("".join(f"[a{i}]" for i in range(len(tracks))) + f"concat=n={len(tracks)}:v=0:a=1")
        audio(path, *args, "-filter_complex", ";".join(parts))
        data.update(start=start, end=end, tracks=tracks, compare=flow.proof(name, "03_analysis"),
                    players=[name, *tracks[1:]])
    return flow.append("preview", **data)


def mix(flow, a):
    flow.allowed("mix")
    flow.check_mix_scope(a.version, a.label, a.gain)
    wf.check(math.isfinite(a.gain), "Invalid gain")
    job = flow.job
    lead = flow.verify(flow.render["dry"], "05_render", ".wav")
    backing = job / flow.backing
    local(job / "06_mix")
    master = mix_target(job, display_title(job.parent.name), a.version, a.label)
    graph = (f"[0:a]volume=-4dB[b];[1:a]volume={a.gain}dB[v];"
             "[b][v]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.94:level=false:latency=true")
    audio(master, "-i", backing, "-i", lead, "-filter_complex", graph)
    wf.audio_info(master)
    audio(master.with_suffix(".mp3"), "-i", master, "-b:a", "320k")
    audio(master.with_suffix(".flac"), "-i", master)
    files = [flow.proof(master.with_suffix(ext).relative_to(job), "06_mix") for ext in (".wav", ".flac", ".mp3")]
    record = master.parent / "mix.json"
    data = dict(lead=flow.render["dry"], gain_db=a.gain, backing_db=-4, files=files,
                version=a.version, label=a.label,
                backing=flow.proof(flow.backing, "02_stems"), project=flow.render["project"])
    wf.create(record, data)
    return flow.append("mix", record=flow.proof(record.relative_to(job), "06_mix"), **data)


def dispatch(a):
    # Resolve links on this machine, including after resume. Never change review evidence.
    result = _dispatch(a)
    waiting = result.get("waiting") or {}
    if waiting.get("players"):
        labels = {
            "stems": ("同段分离对比", "完整人声", "完整伴奏", "官方伴奏"),
            "score": ("参考人声与扒谱对比", "完整诊断干声"),
            "final": ("完整成品",),
        }[waiting["target"]]
        players = waiting["players"]
    elif a.action == "compare-mel":
        labels = ("HQ3 与 MelBand 对比", "MelBand 完整人声", "MelBand 完整伴奏")
        players = result["players"]
    elif a.action == "render":
        labels, players = ("歌姬独唱",), [result["render"]["dry"]["path"]]
    elif a.action == "release":
        labels, players = ("已验收成品",), [result["approved"]]
    else:
        return result
    result["player_markdown"] = [audio_player(a.job / path, labels[i]) for i, path in enumerate(players)]
    return result


def _dispatch(a):
    action = a.action
    if action == "doctor":
        return doctor()
    if action == "new":
        project = new_project(WORK, a.title)
        return dict(project=str(project), originals=str(project / "00_original"))
    if action == "archive":
        return dict(originals=intake(ROOT, a.song, title=a.title, project=a.project))
    if action == "prepare":
        return prepare(a.song, a.audio_track)
    job = wf.validate_job(a.job, WORK)
    if action == "check-project":
        flow = wf.Flow(job, WORK)
        wf.check(flow.status()["sv2_allowed"], "Approve the stems before SV2 work")
        proof = flow.proof(a.project, "04_sv2", ".svp")
        return dict(candidate=proof, backing=flow.backing, **flow.inspect_project(proof),
                    lyrics_changed=flow.lyrics_changed(proof))
    if action in ("resume", "status", "next", "audit"):
        if not local(job / ".workflow").is_dir():
            wf.check(local(job / "job.json").is_file(), "Missing job")
            return dict(job=str(job), stage="LEGACY_OR_UNMANAGED", sv2_allowed=False,
                        next=["prepare new batch"])
        flow = wf.Flow(job, WORK)
        if action == "resume":
            from handoff import resume
            return resume(flow)
        return flow.status()
    if action == "release":
        return wf.release(job, WORK, a.artwork)
    with wf.transaction(job, WORK) as flow:
        if action == "separate":
            return separate(flow)
        if action == "compare-mel":
            return compare_mel(flow, a)
        if action == "official":
            return official(flow, a)
        if action == "preview":
            return preview(flow, a)
        if action == "mix":
            return mix(flow, a)
        if action == "native-mix":
            flow.allowed(action)
            return flow.append(action, method="SV2", project=flow.proof(a.project, "04_sv2", ".svp"),
                               backing=flow.proof(flow.backing, "02_stems"),
                               lead=flow.render["dry"] if flow.render else None,
                               files=[flow.proof(a.master, "06_mix", ".wav")],
                               reopened=a.reopened, tracks=a.tracks, zero=a.zero)
        data = {k: v for k, v in vars(a).items() if k not in ("action", "job")}
        if action in ("native", "alternative", "revise", "lyrics", "select-project", "render"):
            flow.allowed(action)
            data["project"] = flow.proof(a.project, "04_sv2", ".svp")
            if action == "lyrics":
                data["report"] = flow.proof(a.report, "03_analysis", ".json")
            elif action != "select-project":
                data["dry"] = flow.proof(a.dry, "05_render", ".wav")
            if action == "native":
                data["method"] = "SV2 Voice-to-MIDI"
            if action == "revise":
                data.update(method="SV2 correction", parent=flow.score["project"])
        return flow.append(action, **data)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)

    def command(name, *fields, description=None):
        sub = commands.add_parser(name, help=description, description=description)
        sub.add_argument("job", type=Path)
        for field in fields:
            sub.add_argument("--" + field, required=True, help={
                "project": "04_sv2 editable singer notes + selected backing at zero, reference muted",
                "dry": "05_render solo WAV exported from zero, never a substitute for the singer track",
            }.get(field))
        return sub

    commands.add_parser("doctor")
    commands.add_parser("new", help="Reserve a numbered song folder").add_argument("--title", required=True)
    archive = commands.add_parser("archive")
    archive.add_argument("--song", type=Path, help="One root recording and matching lyrics")
    target = archive.add_mutually_exclusive_group()
    target.add_argument("--title", help="Verified song title without media labels")
    target.add_argument("--project", help="Exact existing project folder name under work/")
    prep = commands.add_parser("prepare")
    prep.add_argument("song", type=Path)
    for sub in (prep, command("official", "file", "origin", "alignment")):
        sub.add_argument("--audio-track", type=int, default=0, help="Zero-based audio stream index")
    for name in ("status", "next", "audit", "separate", "cancel"):
        command(name)
    command("resume", description="Read current workflow, handoff notes and scoped preferences for one job.")
    r = command("request", "tool", "reason", "scope", "license")
    r.add_argument("step", choices=("transcription", "lyrics", "tuning", "mix"))
    r.add_argument("--level", required=True, choices=("open-source", "custom"))
    r.add_argument("--research", help="Transcription only: candidate versions and sources or offline limits")
    r.add_argument("--vocal2midi-comparison", help="Required for other transcription tools: explain why Vocal2Midi is unsuitable")
    r.add_argument("--version", help="Required for mix")
    r.add_argument("--label", help="Required for mix")
    r.add_argument("--gain", type=float, default=0)
    d = command("decide", "revision", "reply")
    d.add_argument("answer", choices=("approve", "reject"))
    d.add_argument("--use-official", action="store_true", help="Only when user selects reviewed official backing")
    v = command("preview", "checks", "listened")
    trial = command("compare-mel")
    trial.add_argument("--revision", help="Current job revision required for the trial")
    trial.add_argument("--reply", help="User's explicit approval to compare this whole recording")
    trial.add_argument("--start", type=float, default=0)
    trial.add_argument("--seconds", type=float, default=12)
    v.add_argument("target", choices=("stems", "score", "final"))
    v.add_argument("--start", type=float, default=0)
    v.add_argument("--seconds", type=float, default=12)
    command("native", "project", "dry", "settings")
    command("revise", "project", "dry", "settings")
    command("alternative", "project", "dry", "settings", "method")
    command("lyrics", "project", "report")
    command("check-project", "project", description="Inspect an editable SVP without selecting it.")
    select = command("select-project", "project", description=(
        "Select a new tuned SVP after lyric review. Retire previous audio and mix approvals."))
    select.add_argument("--reply", help="User's change of direction while waiting for a decision")
    select.add_argument("--revision", help="Pending revision superseded by that change of direction")
    command("render", "project", "dry", "singer", "reopened", "solo", "zero", "lyrics",
            description="Register a solo export from main_project. Not needed for SVP live playback.")
    command("native-mix", "project", "master", "reopened", "tracks", "zero",
            description="Register an existing full SV2 live PCM WAV in 06_mix. Verify audible tracks, "
                        "muted reference and sync from zero. No solo, remix or approval implied.")
    command("mix", "version", "label", description=(
        "Mix exported audio files only. For SV2 playback add backing to the editable SVP directly."
    )).add_argument("--gain", type=float, default=0)
    command("release", description="Copy approved audio and return the editable SVP path.").add_argument("--artwork")
    return p


if __name__ == "__main__":
    try:
        print(json.dumps(dispatch(parser().parse_args())))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, EOFError,
            ImportError, wave.Error, subprocess.CalledProcessError) as exc:
        print(json.dumps(dict(blocked=True, error=str(exc))))
        sys.exit(1)
