"""Local handoff evidence. These records never drive the production state machine."""
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import workflow as wf
from library import IMAGES, version

FOLDERS = {"project": "04_sv2", "backing": "02_stems", "dry": "05_render",
           "mix": "06_mix", "mp3": "06_mix", "flac": "06_mix", "package": "06_mix"}


def check_package(job, path, files):
    """Check the declared contents in place. Never extract or trust an archive's paths."""
    try:
        with ZipFile(path) as archive:
            entries = {}
            for entry in archive.infolist():
                name = Path(entry.filename.replace("\\", "/"))
                wf.check(not name.anchor and ".." not in name.parts and ":" not in str(name),
                         "Unsafe path in delivery ZIP")
                if not entry.is_dir():
                    entries.setdefault(name.name.casefold(), []).append(entry)
            for proof in files.values():
                key = Path(proof["path"]).name.casefold()
                matches = entries.get(key, [])
                wf.check(len(matches) == 1, f"Missing or ambiguous ZIP member: {key}")
                wf.check(matches[0].file_size == wf.inside(job, proof["path"]).stat().st_size,
                         f"Different file size in ZIP: {key}")
                h = hashlib.sha256()
                with archive.open(matches[0]) as stream:
                    for block in iter(lambda: stream.read(1048576), b""):
                        h.update(block)
                wf.check(h.hexdigest() == proof["sha256"], f"Different version in ZIP: {key}")
    except (BadZipFile, RuntimeError, EOFError) as exc:
        raise ValueError("Unreadable delivery ZIP") from exc


def record(flow, prior, items, package, companion, verified):
    """Record only what was actually handed over. A local delivery can precede approval."""
    wf.check(flow.base and flow.main_project and not flow.project_issue,
             "Delivery requires a verified editable main_project")
    wf.check(items and set(items) <= {"project", "dry", "mix"} and verified and verified.strip()
             and verified.strip() != "-", "Specify --delivered items and new --verified checks")
    files = {}
    project = flow.main_project
    if "project" in items:
        files.update(project=project, backing=flow.proof(flow.backing, "02_stems"))
    if "dry" in items:
        wf.check(flow.render and flow.render["project"] == project, "Register the current solo first")
        files["dry"] = flow.render["dry"]
    if "mix" in items:
        wf.check(flow.mix and flow.mix["project"] == project, "Register the current master first")
        files["mix"] = flow.mix["files"][0]
    for name in companion or []:
        path = Path(name)
        ext = path.suffix.lower()
        wf.check("mix" in files and ext in (".mp3", ".flac") and ext[1:] not in files
                 and path.with_suffix(".wav") == Path(files["mix"]["path"]),
                 "Use a same-stem MP3 or FLAC alongside the current master")
        files[ext[1:]] = flow.proof(name, "06_mix", ext)
    if package:
        proof = flow.proof(package, "06_mix", ".zip")
        check_package(flow.job, flow.job / proof["path"], files)
        files["package"] = proof
    take = version(files.get("mix", project)["path"]) or version(project["path"])
    result = dict(batch=flow.batch_id, project=project, project_revision=flow.project_revision,
                  version=take or Path(project["path"]).stem, files=files)
    if prior and all(prior.get(k) == v for k, v in result.items()):
        return prior
    return dict(result, recorded=datetime.now(timezone.utc).isoformat())


def receipt(flow, saved):
    if not saved:
        return dict(status="unrecorded")
    try:
        wf.check(saved["batch"] == flow.batch_id, "Foreign receipt")
        files = saved["files"]
        wf.check(set(files) & {"project", "dry", "mix"} and set(files) <= FOLDERS.keys()
                 and ("project" in files) == ("backing" in files)
                 and ("project" not in files or files["project"] == saved["project"])
                 and ("mix" in files or not set(files) & {"mp3", "flac"}), "Incomplete receipt")
        active = {"project": flow.main_project, "dry": (flow.render or {}).get("dry"),
                  "mix": flow.mix and flow.mix["files"][0]}
        current = (saved["project_revision"] == flow.project_revision and saved["project"] == flow.main_project
                   and all(files[k] == active[k] for k in active.keys() & files.keys()))
        status = "recorded" if current else "previous"
        for role, proof in files.items():
            if current and role in active:
                continue  # Workflow replay already checked the same file and digest.
            try:
                flow.verify(proof, FOLDERS[role])
                if current and role == "backing" and proof["path"] != flow.backing:
                    status = "needs_check"
            except (OSError, ValueError):
                status = "needs_check"
        return dict(status=status, version=saved["version"], recorded=saved["recorded"],
                    project=saved["project"]["path"], files={k: v["path"] for k, v in files.items()})
    except (KeyError, TypeError, ValueError, AttributeError):
        return dict(status="needs_check")


def release_copies(job, accepted):
    """A recorded acceptance alone does not prove that both local copies survived."""
    copies = []
    for proof in (accepted or {}).get("files", []):
        name = Path(proof["path"]).name
        for variant, folder in (("final", job / "07_final"), ("song", job.parent)):
            path = wf.local(folder / name)
            actual = wf.digest(path) if path.is_file() else None
            copies.append(dict(location=variant, name=name, present=actual is not None,
                               matches=actual == proof["sha256"], expected=proof["sha256"], sha256=actual))
    return copies


def audio_status(flow, copies=None):
    if not flow.mix:
        return dict(approval="unrecorded")
    result = dict(method=flow.mix.get("method", wf.MIXER),
                  approval="rejected" if flow.final_rejected else "unrecorded")
    if flow.review and flow.review["target"] == "final":
        result["approval"] = "pending"
    if flow.accepted:
        result["approval"] = "approved"
        try:
            if copies is None:
                copies = release_copies(flow.job, flow.accepted)
            result["archive"] = ("verified" if all(c["matches"] for c in copies) else
                                 "missing" if not any(c["present"] for c in copies) else "needs_check")
        except (OSError, ValueError):
            result["archive"] = "needs_check"
    return result


def artwork(flow, name):
    path = flow.file(name, "08_artwork")
    wf.check(path.suffix.lower() in IMAGES, "Expected a selected cover image")
    return flow.proof(name, "08_artwork")


def extras(flow, prior):
    """Read only optional, batch-local evidence. No search for media or inference from drafts."""
    result = {}
    art = prior.get("decisions", {}).get("artwork")
    if art:
        try:
            proof = artwork(flow, art)
            saved = prior.get("artwork_proof")
            state = "selected" if proof == saved else "needs_check" if saved else "legacy_selection"
        except (OSError, ValueError, TypeError):
            state = "needs_check"
        result["artwork"] = dict(status=state, path=art)
    retro = prior.get("retrospective")
    if isinstance(retro, dict) and retro.get("batch") == flow.batch_id and retro.get("summary"):
        result["retrospective"] = dict(status="completed", project=retro.get("project"),
                                       current=retro.get("project_revision") == flow.project_revision)
    try:
        folder = wf.inside(flow.job, "09_archive")
    except (OSError, ValueError):
        return dict(result, archive=dict(status="needs_check"))
    if not folder.is_dir():
        return result
    report = max((p for p in folder.glob("retrospective-*.json")
                  if re.fullmatch(r"retrospective-\d{8}T\d{12}Z-[a-f0-9]{8}\.json", p.name)
                  and not p.is_symlink() and p.is_file()), default=None)
    if report:
        # A saved report is not a user's decision or a completed retrospective.
        entry = result.setdefault("retrospective", dict(status="report_saved"))
        entry["report"] = report.relative_to(flow.job).as_posix()
    latest = None
    for path in folder.glob("cleanup-result-*.json"):
        if not re.fullmatch(r"cleanup-result-[a-f0-9]{32}\.json", path.name):
            continue
        try:
            data = wf.read(path)
            if not latest or data["finished"] > latest[0]:
                latest = (data["finished"], path, data)
        except (KeyError, TypeError, OSError, ValueError):
            return dict(result, cleanup=dict(status="needs_check"))
    if latest:
        _, path, data = latest
        state = "needs_check"
        try:
            plan = wf.read(flow.verify(data["plan"], "09_archive", ".json"))
            if plan["batch"] == flow.batch_id and data["completed"] and data["removed"] == plan["remove"]:
                state = "completed"
        except (KeyError, TypeError, OSError, ValueError):
            pass
        result["cleanup"] = dict(status=state, receipt=path.relative_to(flow.job).as_posix())
    return result
