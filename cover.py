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
from library import AUDIO, VIDEO, intake, local, mix_target, transfer

FF = os.getenv("FFMPEG") or shutil.which("ffmpeg")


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
    versions = [int(p.name[1:]) for p in base.glob("v*") if p.name[1:].isdigit()]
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
        os.link(part, model)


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
    master = mix_target(job, job.parent.name, a.version, a.label)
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
    action = a.action
    if action == "doctor":
        return doctor()
    if action == "archive":
        return dict(originals=intake(ROOT))
    if action == "prepare":
        return prepare(a.song, a.audio_track)
    job = wf.validate_job(a.job, WORK)
    if action in ("status", "next", "audit"):
        if not local(job / ".workflow").is_dir():
            wf.check(local(job / "job.json").is_file(), "Missing job")
            return dict(job=str(job), stage="LEGACY_OR_UNMANAGED", sv2_allowed=False,
                        next=["read latest handoff", "prepare new batch"])
        return wf.Flow(job, WORK).status()
    if action == "release":
        return wf.release(job, WORK, a.artwork)
    with wf.transaction(job, WORK) as flow:
        if action == "separate":
            return separate(flow)
        if action == "official":
            return official(flow, a)
        if action == "preview":
            return preview(flow, a)
        if action == "mix":
            return mix(flow, a)
        data = {k: v for k, v in vars(a).items() if k not in ("action", "job")}
        if action in ("native", "alternative", "revise", "lyrics", "render"):
            flow.allowed(action)
            data["project"] = flow.proof(a.project, "04_sv2", ".svp")
            if action == "lyrics":
                data["report"] = flow.proof(a.report, "03_analysis", ".json")
            else:
                data["dry"] = flow.proof(a.dry, "05_render", ".wav")
            if action == "native":
                data["method"] = "SV2 Voice-to-MIDI"
            if action == "revise":
                data.update(method="SV2 correction", parent=flow.score["project"])
        return flow.append(action, **data)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)

    def command(name, *fields):
        sub = commands.add_parser(name)
        sub.add_argument("job", type=Path)
        for field in fields:
            sub.add_argument("--" + field, required=True)
        return sub

    commands.add_parser("doctor")
    commands.add_parser("archive")
    prep = commands.add_parser("prepare")
    prep.add_argument("song", type=Path)
    for sub in (prep, command("official", "file", "origin", "alignment")):
        sub.add_argument("--audio-track", type=int, default=0, help="Zero-based audio stream index")
    for name in ("status", "next", "audit", "separate", "cancel"):
        command(name)
    r = command("request", "tool", "reason", "scope", "license")
    r.add_argument("step", choices=("transcription", "lyrics", "tuning", "mix"))
    r.add_argument("--level", required=True, choices=("open-source", "custom"))
    r.add_argument("--research", help="Transcription only: candidate versions and sources or offline limits")
    r.add_argument("--game-comparison", help="Transcription only: compare against GAME and justify the choice")
    r.add_argument("--version", help="Required for mix")
    r.add_argument("--label", help="Required for mix")
    r.add_argument("--gain", type=float, default=0)
    d = command("decide", "revision", "reply")
    d.add_argument("answer", choices=("approve", "reject"))
    d.add_argument("--use-official", action="store_true", help="Only when user selects reviewed official backing")
    v = command("preview", "checks", "listened")
    v.add_argument("target", choices=("stems", "score", "final"))
    v.add_argument("--start", type=float, default=0)
    v.add_argument("--seconds", type=float, default=12)
    command("native", "project", "dry", "settings")
    command("revise", "project", "dry", "settings")
    command("alternative", "project", "dry", "settings", "method")
    command("lyrics", "project", "report")
    command("render", "project", "dry", "singer", "reopened", "solo", "zero", "lyrics")
    command("mix", "version", "label").add_argument("--gain", type=float, default=0)
    command("release").add_argument("--artwork")
    return p


if __name__ == "__main__":
    try:
        print(json.dumps(dispatch(parser().parse_args())))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, EOFError,
            ImportError, wave.Error, subprocess.CalledProcessError) as exc:
        print(json.dumps(dict(blocked=True, error=str(exc))))
        sys.exit(1)
