"""Build a private, offline listening page from aligned, already exported audio."""
import argparse
import base64
import hashlib
import io
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workflow as wf
from library import audio_player, display_title, version

WORK = Path(__file__).resolve().parents[1] / "work"
TEMPLATE = Path(__file__).with_name("review.html")
VERSION = re.compile(r"V[0-9]{2,}[A-Z]?")
REFERENCE = "原唱"


def exports(flow, plan):
    """Never pick a take by modification time, or guess among multiple matches."""
    wf.check(isinstance(plan, dict) and type(plan.get("dry_only", False)) is bool, "Invalid review plan")
    baseline = plan.get("baseline") or version(flow.main_project["path"])
    choices = plan.get("candidates")
    files = plan.get("versions", {})
    projects = {version(flow.main_project["path"]): flow.main_project}
    if choices is None:
        from handoff import guidance, latest
        candidates = guidance(flow, latest(flow.job))["round"].get("candidates", [])
        choices = [version(p["path"]) for p in candidates]
        projects.update(zip(choices, candidates))
    wf.check(isinstance(choices, list) and choices, "Specify candidates or record them in handoff")
    names = [baseline, *choices]
    wf.check(all(isinstance(v, str) and VERSION.fullmatch(v) for v in names)
             and len(set(names)) == len(names), "Expected distinct version IDs such as V04, V05B")
    wf.check(isinstance(files, dict) and set(files) <= set(names), "Unknown versions in path overrides")
    wf.check(all(isinstance(row, dict) and set(row) <= {"project", "dry", "mix"} for row in files.values()),
             "Invalid path override")
    result = {}
    for v in names:
        row = {}
        for role, folder, suffix in (("project", "04_sv2", ".svp"), ("dry", "05_render", ".wav"),
                                     ("mix", "06_mix", ".wav")):
            if role == "mix" and plan.get("dry_only"):
                continue
            name = files.get(v, {}).get(role)
            if not name and role == "project" and v in projects:
                name = projects[v]["path"]
                flow.verify(projects[v], folder, suffix)
            if not name:
                matches = [p.relative_to(flow.job).as_posix()
                           for p in (flow.job / folder).rglob("*")
                           if p.is_file() and p.suffix.lower() == suffix and version(p) == v]
                if not matches and role == "mix":
                    continue
                wf.check(len(matches) == 1, f"{v} {role}: {len(matches)} matches, specify versions.{v}.{role}")
                name = matches[0]
            wf.check(version(name) in (v, None), f"Wrong version for {v} {role}")
            if role == "mix" and Path(name).parts[0] == "05_render":
                folder = "05_render"  # separately exported native playback
            row[role] = flow.proof(name, folder, suffix)
        wf.check("mix" not in row or row["dry"]["sha256"] != row["mix"]["sha256"],
                 f"{v} reuses dry as mix")
        flow.inspect_project(row["project"])
        result[v] = row
    roles = set(result[baseline])
    wf.check(all(set(v) == roles for v in result.values()), "Missing mixes. Supply each mix or use dry_only")
    for role in roles:
        wf.check(len({r[role]["path"] for r in result.values()}) == len(result),
                 f"Two versions point to the same {role} file")
    return result


def intervals(plan, names):
    sections = plan.get("sections")
    wf.check(isinstance(sections, list) and sections, "No listening sections")
    steps = plan.get("steps", [])
    wf.check(isinstance(steps, list), "Invalid steps")
    for step in steps:
        wf.check(isinstance(step, dict) and type(step.get("step")) is int and step["step"] > 0
                 and step.get("version") in names, "Invalid step ID or version")
        wf.required(step, "action")
    step_ids = {s["step"] for s in steps}
    wf.check(len(step_ids) == len(steps), "Duplicate technical step ID")
    rows = []
    for index, item in enumerate(sections, 1):
        wf.check(isinstance(item, dict) and isinstance(item.get("listen", ""), str), "Invalid section")
        wf.required(item, "title", "change")
        start, end = item["start"], item["end"]
        a, b = item.get("previewIn", start), item.get("previewOut", end)
        wf.check(all(type(x) in (int, float) and math.isfinite(x) for x in (start, end, a, b))
                 and 0 <= a <= start < end <= b, f"Invalid interval in section {index}")
        versions = item.get("versions", list(names))
        wf.check(isinstance(versions, list) and len(versions) >= 2 and versions[0] == next(iter(names))
                 and len(set(versions)) == len(versions) and set(versions) <= set(names),
                 f"Section {index} needs baseline then candidates")
        refs = item.get("steps", [])
        wf.check(isinstance(refs, list) and all(type(ref) is int for ref in refs)
                 and set(refs) <= step_ids and all(s["version"] in versions for s in steps if s["step"] in refs),
                 f"Unresolved steps in section {index}")
        rows.append(dict(id=index, title=item["title"], change=item["change"], listen=item.get("listen", ""),
                         start=start, end=end, previewIn=a, previewOut=b, versions=versions, steps=refs))
    return rows


def decode(path, options, rate, channels, seek=()):
    ff = os.getenv("FFMPEG") or shutil.which("ffmpeg")
    wf.check(ff, "Set FFMPEG or add ffmpeg to PATH")
    return subprocess.run([ff, "-hide_banner", "-nostdin", "-nostats", "-protocol_whitelist", "file",
                           *seek, "-f", "wav", "-i", str(path), "-map", "0:a:0", *options,
                           "-ar", str(rate), "-ac", str(channels),
                           "-f", "s16le", "pipe:1"], check=True, capture_output=True)


def excerpt(path, a, b):
    # Measure one integrated loudness for the whole excerpt, never flatten its dynamics.
    filters = "aformat=sample_fmts=s16:sample_rates=44100:channel_layouts=stereo,ebur128=framelog=verbose"
    result = decode(path, ["-af", filters], 44100, 2, ("-ss", str(a), "-t", str(b-a)))
    frames = len(result.stdout) // 4
    wf.check(frames and abs(frames - (b - a) * 44100) <= 3, f"Interval beyond audio: {path.name}")
    matches = re.findall(rb"\bI:\s*(-?\d+\.\d+) LUFS", result.stderr)
    loudness = float(matches[-1]) if matches else None
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setparams((2, 2, 44100, 0, "NONE", ""))
        stream.writeframes(result.stdout)
    return base64.b64encode(buffer.getvalue()).decode("ascii"), (
        loudness if loudness is not None and loudness > -70 else None)


def level_windows(path):
    """200 ms stereo RMS, only for locating possible changes, not LUFS."""
    pcm = array("h", decode(path, [], 8000, 2).stdout)
    if sys.byteorder == "big":
        pcm.byteswap()
    size = 3200
    return [10 * math.log10(max(1, sum(x*x for x in pcm[i:i+size]) / size) / 32768**2)
            for i in range(0, len(pcm) - size + 1, size)]


def level_flags(base, candidate):
    """Ignore a uniform gain change. Include drops into silence and newly loud entries."""
    common = [b-a for a, b in zip(base, candidate) if min(a, b) > -55]
    offset = statistics.median(common) if common else 0
    flags = []
    for i, (a, b) in enumerate(zip(base, candidate)):
        delta = b - a - offset
        if max(a, b) <= -55 or abs(delta) < 6:
            continue
        if flags and flags[-1]["end"] == i/5 and flags[-1]["delta_db"] * delta > 0:
            flags[-1]["end"] = (i+1)/5
            if abs(delta) > abs(flags[-1]["delta_db"]):
                flags[-1]["delta_db"] = round(delta, 1)
        else:
            flags.append(dict(start=i/5, end=(i+1)/5, delta_db=round(delta, 1)))
    return dict(compared_seconds=min(len(base), len(candidate))/5, length_mismatch=len(base) != len(candidate),
                median_offset_db=round(offset, 1), listen_only=flags)


def local_flags(levels):
    """Find short dips or peaks shared by all versions as well as new ones."""
    flags = []
    i = 3
    while i + 3 < len(levels):
        before = statistics.median(levels[i-3:i])
        if before <= -55 or abs(levels[i] - before) < 8:
            i += 1
            continue
        # Look for a return to the surrounding level within 2.4 s.
        for j in range(i+1, min(i+13, len(levels)-2)):
            if abs(levels[j] - before) > 4:
                continue
            after = statistics.median(levels[j:j+3])
            delta = statistics.median(levels[i:j]) - (before+after)/2
            if (after > -55 and abs(after-before) <= 4 and abs(delta) >= 8
                    and (levels[i]-before)*delta > 0):
                flags.append(dict(start=i/5, end=j/5, delta_db=round(delta, 1)))
                i = j
                break
        else:
            i += 1
    return dict(compared_seconds=len(levels)/5, listen_only=flags)


def write_page(folder, job, plan, record, key, modes, paths):
    # Stream one clip at a time. Avoid keeping a complete second copy of every WAV
    # in both the Python JSON encoder and the browser's application state.
    top, bottom = TEMPLATE.read_text(encoding="utf8").split("<!-- clips -->")
    media = []
    with (folder / "index.html").open("x", encoding="utf8", newline="\n") as page:
        page.write(top)
        for row in record["sections"]:
            entries = {}
            for mode in modes:
                entries[mode] = {}
                for i, name in enumerate([*row["versions"], REFERENCE]):
                    path = job / paths[name][mode]["path"]
                    audio, lufs = excerpt(path, row["previewIn"], row["previewOut"])
                    tag = f"clip-{row['id']}-{mode}-{i}"
                    page.write(f'<script id="{tag}" type="audio/wav">')
                    page.write(audio)
                    page.write("</script>\n")
                    entries[mode][name] = dict(clip=tag, lufs=lufs)
            media.append(entries)
        record["media"] = media
        wf.create(folder / "record.json", record)
        payload = dict(key=key, record=wf.digest(folder / "record.json"), title=plan.get("title", display_title(job.parent.name)),
                       rows=[{k:v for k, v in row.items() if k != "steps"} for row in record["sections"]], media=media)
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
        page.write(bottom.replace("__REVIEW_DATA__", data))


def build(flow, plan_path, scan=False):
    wf.check(flow.base and flow.main_project, "Review requires a verified editable baseline")
    source = flow.proof(plan_path, "03_analysis", ".json")
    plan = wf.read(flow.job / source["path"])
    versions = exports(flow, plan)
    rows = intervals(plan, versions)
    baseline = next(iter(versions))
    modes = ["dry", "mix"] if "mix" in versions[baseline] else ["dry"]
    original = dict(dry=flow.proof(wf.VOICE, "02_stems"), mix=flow.proof(wf.SOURCE, "01_audio"))
    record = dict(schema=1, job_id=wf.read(flow.folder / "manifest.json")["id"], revision=flow.head,
                  source=source, baseline=baseline, versions=versions, reference=original,
                  sections=rows, steps=plan.get("steps", []), scan={})
    record["scan_requested"] = scan
    record["template_sha256"] = wf.digest(TEMPLATE)
    key = hashlib.sha256(json.dumps(record, sort_keys=True, allow_nan=False).encode()).hexdigest()[:16]
    output = wf.inside(flow.job, f"03_analysis/reviews/{key}")
    wf.check(not output.exists(), f"Review already exists: {key}")
    paths = {**versions, REFERENCE: original}
    originals = {wf.digest(flow.job / name) for name in flow.stem_tracks()}
    for name, files in versions.items():
        wf.check(not any(files[mode]["sha256"] in originals for mode in modes),
                 f"{name}: cannot use original or stem as a singer export")
    if scan:
        record["local_levels"] = {}
        for mode in modes:
            levels = {v: level_windows(flow.job / r[mode]["path"]) for v, r in versions.items()}
            record["local_levels"][mode] = {v: local_flags(samples) for v, samples in levels.items()}
            record["scan"][mode] = {v: level_flags(levels[baseline], samples)
                                    for v, samples in levels.items() if v != baseline}
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp)
        write_page(folder, flow.job, plan, record, key, modes, paths)
        for files in paths.values():
            for proof in files.values():
                wf.check(wf.digest(flow.job / proof["path"]) == proof["sha256"], "Review source changed during export")
        wf.check(wf.digest(flow.job / source["path"]) == source["sha256"], "Review plan changed")
        wf.check(wf.digest(TEMPLATE) == record["template_sha256"], "Review template changed")
        wf.check(not (flow.folder / flow.filename()).exists(), "Workflow changed during export")
        output.mkdir()
        for name in ("record.json", "index.html"):
            wf.publish_new(folder / name, output / name)
    counts = {mode: {v: len(report["listen_only"]) for v, report in entries.items()}
              for mode, entries in record.get("local_levels", {}).items()}
    labels = {"dry": "纯人声", "mix": "带伴奏"}
    players = [audio_player(flow.job / files[mode]["path"], f"{v} {labels[mode]}")
               for mode in modes for v, files in versions.items()]
    return dict(page=str(output / "index.html"), record=str(output / "record.json"), local_flags=counts,
                sections=len(rows), steps=len(record["steps"]), modes=modes, scan=record["scan"],
                player_markdown=players)


def read_feedback(flow, name):
    proof = flow.proof(name, "03_analysis", ".json")
    data = wf.read(flow.job / proof["path"])
    wf.check(isinstance(data, dict) and set(data) == {"schema", "key", "record", "answers"},
             "Unexpected feedback fields")
    key = data["key"]
    wf.check(type(data["schema"]) is int and data["schema"] == 1 and isinstance(key, str)
             and re.fullmatch("[a-f0-9]{16}", key), "Invalid feedback key")
    record = flow.proof(f"03_analysis/reviews/{key}/record.json", "03_analysis", ".json")
    wf.check(record["sha256"] == data["record"], "Feedback record mismatch")
    info = wf.read(flow.job / record["path"])
    wf.check(info["job_id"] == wf.read(flow.folder / "manifest.json")["id"], "Feedback for another job")
    wf.check(info["revision"] == flow.head, "Review is historical. Check current versions before reuse.")
    for files in [*info["versions"].values(), info["reference"]]:
        for item in files.values():
            flow.verify(item, Path(item["path"]).parts[0])
    answers = data["answers"]
    wf.check(isinstance(answers, list) and len(answers) == len(info["sections"]), "Incomplete feedback rows")
    for i, (row, answer) in enumerate(zip(info["sections"], answers)):
        wf.check(isinstance(answer, dict) and set(answer) == {"id", "pick", "note", "mode", "matched"}
                 and type(answer["id"]) is int and answer["id"] == row["id"]
                 and answer["pick"] in [*row["versions"], "", "same", "revise"]
                 and isinstance(answer["note"], str) and answer["mode"] in ("dry", "mix")
                 and answer["mode"] in info["versions"][info["baseline"]]
                 and type(answer["matched"]) is bool, "Invalid feedback choice")
        if answer["matched"]:
            levels = info["media"][i][answer["mode"]]
            wf.check(all(v["lufs"] is not None for v in levels.values()), "Matching unavailable for this section")
    return dict(file=proof, record=record, baseline=info["baseline"], answers=answers,
                projects={v:files["project"] for v, files in info["versions"].items()},
                sections=[{k:r[k] for k in ("id", "title", "start", "end")} for r in info["sections"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--plan", required=True, help="Relative JSON under 03_analysis")
    parser.add_argument("--scan", action="store_true", help="Flag full-track level differences for listening only")
    args = parser.parse_args()
    try:
        print(json.dumps(build(wf.Flow(args.job.absolute(), WORK), args.plan, args.scan)))
    except (OSError, KeyError, ValueError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        print(json.dumps(dict(blocked=True, error=str(exc))))
        sys.exit(1)
