"""Local SV2 handoff CLI. Python 3.10+, FFmpeg."""
import argparse, json, os, shutil, subprocess, sys, uuid, wave
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'scripts'))
from library import intake, release, mix_target

ROOT = Path(__file__).resolve().parent
FF = os.getenv("FFMPEG") or shutil.which("ffmpeg")
SEP = shutil.which("audio-separator")

def run(*args):
    subprocess.run(list(map(str, args)), check=True, stdin=subprocess.DEVNULL)

def audio(out, *args):
    if not FF:
        raise ValueError("Set FFMPEG or add ffmpeg to PATH")
    run(FF, "-v", "error", "-n", *args, "-ar", 44100, "-ac", 2, out)

def frames(path):
    with wave.open(str(path)) as f:
        if (f.getnchannels(), f.getframerate(), f.getsampwidth()) != (2,44100,2) or not f.getnframes():
            raise ValueError(f"Invalid WAV: {path}")
        return f.getnframes()

def prepare(a):
    if bool(a.vocal) != bool(a.backing):
        raise ValueError("Supply both --vocal and --backing")
    folder = Path(a.song).resolve().parent
    if folder == ROOT:
        a.song = intake(ROOT, Path(a.song).absolute())[0]
        folder = Path(a.song).parent
    work = (ROOT / "work").resolve()
    if folder.name == "00_original" and folder.parent.parent == work:
        base = folder.parent
        versions = [int(d.name[1:]) for d in base.glob("v*") if d.name[1:].isdigit()]
        job = base / f"v{max(versions, default=0)+1:03d}"
    else:
        job = work / "_runs" / uuid.uuid4().hex
    job.mkdir(parents=True)
    print(f"Job: {job}", file=sys.stderr)
    source = job / "01_audio" / "source.wav"
    source.parent.mkdir()
    audio(source, "-i", a.song, "-vn")
    n = frames(source)
    if a.model:
        if not SEP:
            raise ValueError("audio-separator missing")
        stems = job / "02_stems" / "raw"
        stems.mkdir(parents=True)
        run(SEP, source, "--model_filename", a.model, "--model_file_dir", ROOT / "models",
            "--output_dir", stems, "--output_format", "WAV")
        a.vocal, a.backing = [single(stems, x) for x in ("vocals", "instrumental")]
    if a.vocal:
        (job / "02_stems").mkdir(exist_ok=True)
        for src, name in [(a.vocal,"reference"),(a.backing,"backing")]:
            dest = job / "02_stems" / (name + ".wav")
            audio(dest, "-i", src, "-vn")
            if abs(frames(dest)-n) > 4410:
                raise ValueError("Stem length differs by >100 ms. Check alignment.")
    song = Path(a.song).stem if job.parent.name == "_runs" else job.parent.name
    result = dict(song=song, job=str(job), seconds=n/44100,
                  stage="sv2" if a.vocal else "converted", model=a.model)
    (job / "job.json").write_text(json.dumps(result), encoding="utf8")
    return result

def single(folder, label):
    matches = [p for p in folder.glob("*.wav") if f"({label})" in p.name.lower()]
    if len(matches) != 1:
        raise ValueError(f"Check {label} output in {folder}")
    return matches[0]

def mix(a):
    job = a.job.resolve()
    backing = job / "02_stems" / "backing.wav"
    if not backing.exists():
        backing = job / "backing.wav"  # legacy jobs
    meta = json.loads((job / "job.json").read_text(encoding="utf-8-sig"))
    if meta["stage"] != "sv2":
        raise ValueError("Missing stems")
    frames(backing)
    song = meta.get("song", "Demo") if job.parent.name == "_runs" else job.parent.name
    label = a.label if a.label is not None else f"{Path(a.render).stem}_人声{a.gain:+g}dB"
    master = mix_target(job, song, a.version, label)
    out = master.parent
    graph = (f"[0:a]volume=-4dB[b];[1:a]volume={a.gain}dB[v];"
             "[b][v]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.94:level=false:latency=true")
    audio(master, "-i", backing, "-i", a.render, "-filter_complex", graph)
    frames(master)
    audio(master.with_suffix(".mp3"), "-i", master, "-b:a", "320k")
    audio(master.with_suffix(".flac"), "-i", master)
    record = dict(render=os.path.relpath(a.render, job) if Path(a.render).resolve().is_relative_to(job)
                  else str(Path(a.render).resolve()), gain_db=a.gain, backing_db=-4)
    (out / "mix.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8")
    return dict(output=str(out), files=[str(master.with_suffix(ext)) for ext in (".wav", ".flac", ".mp3")])

def doctor(a):
    import importlib.util
    sys.path.insert(0, str(ROOT / ".local/pkgs"))
    ready = all(importlib.util.find_spec(x) for x in ("numpy","onnxruntime"))
    return dict(python=sys.version.split()[0], ffmpeg=FF, separator=SEP,
                mdx_runtime=ready, hq3_model=(ROOT / "models/UVR-MDX-NET-Inst_HQ_3.onnx").is_file())

def separate(a):
    run(sys.executable, ROOT / "scripts/separation/mdx.py", a.job)
    return json.loads((a.job / "job.json").read_text())

def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    commands.add_parser("doctor").set_defaults(fn=doctor)
    commands.add_parser("archive").set_defaults(fn=lambda a: dict(originals=intake(ROOT)))
    r = commands.add_parser("release")
    r.add_argument("job", type=Path)
    r.set_defaults(fn=lambda a: dict(files=release(a.job, work=ROOT / "work")))
    d = commands.add_parser("separate")
    d.add_argument("job", type=Path)
    d.set_defaults(fn=separate)
    p = commands.add_parser("prepare")
    p.add_argument("song")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--model")
    group.add_argument("--vocal")
    p.add_argument("--backing")
    p.set_defaults(fn=prepare)
    m = commands.add_parser("mix")
    m.add_argument("job", type=Path)
    m.add_argument("render")
    m.add_argument("--gain", type=float, default=0)
    m.add_argument("--version", help="V08 or V06B, defaults to next available number")
    m.add_argument("--label", help="Short description of the change")
    m.set_defaults(fn=mix)
    a = parser.parse_args()
    print(json.dumps(a.fn(a)))

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, wave.Error, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
