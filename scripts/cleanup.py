"""Review and prune derived WAVs in one managed batch. Default operation is read-only."""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workflow as wf
from handoff import feedback_issues, latest
from delivery import release_copies
from library import version

WORK = Path(__file__).resolve().parents[1] / "work"
TEMP_NAME = re.compile(r"听校|试听|导出核对|同播核对|对比|(?:^|[_ -])(preview|compare|audition)(?:[_ .-]|$)", re.I)
DELIVERY = re.compile(r"交付|发布|成品|选拼|定稿|最终|保留|同播|混音|伴奏|合唱版|"
                      r"(?:^|[/_ -])(final|release|master|keep|comp|mix(?:ed|down)?)(?:[/_ .-]|$)", re.I)


def tree(root):
    """Never follow junctions, symlinks or other reparse points, even outside the target."""
    def fail(exc):
        raise exc
    for folder, dirs, files in os.walk(wf.local(root), onerror=fail):
        for name in sorted(dirs + files):
            path = Path(folder) / name
            info = path.lstat()
            wf.check(not (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0)
                          & stat.FILE_ATTRIBUTE_REPARSE_POINT), "Link or reparse point in work/: " + str(path))
            if stat.S_ISREG(info.st_mode):
                yield path, info
            else:
                wf.check(stat.S_ISDIR(info.st_mode), "Unexpected file type in work/")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def project_links():
    # Protect by basename too. Relative links, disabled tracks and stale absolute
    # links from another computer may all resolve to this batch after migration.
    names, projects = set(), {}
    for path, _ in tree(WORK):
        if not re.search(r"\.svp(?:\..*bak)?$", path.name, re.I):
            continue
        data = wf.read(path)
        wf.check(isinstance(data, dict) and isinstance(data.get("tracks"), list),
                 "Cannot check SVP dependencies: " + str(path))
        projects[path.relative_to(WORK).as_posix()] = wf.digest(path)
        for value in strings(data):
            name = value.replace("\\", "/").rsplit("/", 1)[-1].strip()
            if name.lower().endswith(".wav"):
                names.add(name.casefold())
    return names, fingerprint(projects)


def protected(flow, keep):
    reserved = set()
    records = {}
    def collect(value):
        for text in strings(value):
            value = text.replace("\\", "/").strip()
            if value.lower().endswith(".wav"):
                reserved.add(value.rsplit("/", 1)[-1].casefold())

    root = flow.job
    for path in flow.folder.glob("*.event.json"):
        event = wf.read(path)
        if event["kind"] != "render":
            collect(event["data"])
    collect([flow.render, flow.mix, flow.score, flow.review, flow.accepted])
    for path in root.glob("handoff-*.json"):
        data = wf.read(path)
        # A snapshot's inventory lists every file, not just selections.
        collect(data.get("decisions", {}))
        collect(data.get("delivery", {}))
        collect(data.get("guidance", {}))
        for page in data.get("guidance", {}).get("round", {}).get("feedback", []):
            wf.check(not feedback_issues(flow, page), "Missing or changed historical feedback: " + path.name)
        records[path.name] = wf.digest(path)
    for folder in ("03_analysis", "06_mix"):
        for path in (root / folder).rglob("*.json"):
            collect(wf.read(path))
            records[path.relative_to(root).as_posix()] = wf.digest(path)
    for name in keep:
        path = wf.inside(root, name)
        wf.check(path.is_file(), "Missing --keep file")
        reserved.add(path.name.casefold())
    return reserved, fingerprint(records)


def inventory(job):
    files, totals = {}, Counter()
    for path, info in tree(job):
        rel = path.relative_to(job)
        if rel.parts[0] == "09_archive" or rel.parts[0] == ".workflow":
            continue
        totals[rel.parts[0] if len(rel.parts) > 1 else "metadata"] += info.st_size
        if path.suffix.lower() == ".wav":
            files[rel.as_posix()] = (info.st_size, info.st_nlink)
    return files, dict(totals)


def deliveries(root):
    files = [path for path in root.parent.iterdir() if path.is_file()]
    for sub in ("06_mix", "07_final"):
        files.extend(path for path in (root / sub).rglob("*") if path.is_file())
    return fingerprint({p.relative_to(root.parent).as_posix(): wf.digest(p) for p in files})


def assess(flow, *, retired=False, keep=(), duplicates_only=False):
    root = flow.job
    files, totals = inventory(root)
    blocked = []
    if not flow.base or not flow.main_project or flow.project_issue:
        blocked.append("No verified editable baseline")
    if flow.request or flow.review or flow.grant:
        blocked.append("Finish or cancel pending workflow action first")
    if retired and not flow.render:
        blocked.append("Retirement requires a current registered render")
    prior = latest(root)
    if flow.accepted and any(not c["matches"] for c in release_copies(root, flow.accepted)):
        blocked.append("Verify both approved release copies before removing audio")
    links, projects_hash = project_links()
    protected_names, records_hash = protected(flow, keep)
    registered = {k.casefold() for k in flow.renders}
    current = version(flow.main_project["path"]) if flow.main_project else None
    active = {current} if current else set()
    if prior.get("workflow", {}).get("project_revision") == flow.project_revision:
        for candidate in prior.get("guidance", {}).get("round", {}).get("candidates", []):
            flow.inspect_project(candidate)
            if tag := version(candidate["path"]):
                active.add(tag)
    projects = defaultdict(list)
    for path in (root / "04_sv2").rglob("*.svp"):
        if version(path):
            projects[version(path)].append(path.relative_to(root).as_posix())
    choices, pinned = {}, Counter()
    hashes = {}
    for name, (size, count) in sorted(files.items()):
        file = Path(name)
        folder = file.parts[0]
        tag = version(file)
        if folder not in {"03_analysis", "05_render"}:
            continue
        if file.name.casefold() in links:
            reason = "svp-link"
        elif file.name.casefold() in protected_names or name in flow.mixed_paths:
            reason = "evidence-or-selection"
        elif count != 1 or not size or DELIVERY.search(name):
            reason = "delivery-or-special"
        elif active.intersection(t.upper() for t in re.findall(r"[vV]\d{2,}[A-Z]?", name)):
            reason = "current-version"
        elif name.casefold() in registered:
            if retired and name in flow.renders and name not in flow.retired and tag and current and tag in projects:
                reason = "retired-render"
            else:
                reason = "registered"
        elif folder == "03_analysis" and TEMP_NAME.search(file.name):
            reason = "audition"
        elif folder == "05_render" and tag and current and tag in projects and any(
                file.stem == Path(p).stem or file.stem.startswith(Path(p).stem + "_") for p in projects[tag]):
            reason = "old-export"
        else:
            reason = "unclassified"
        hashes[name] = wf.digest(root / name)
        if reason in ("retired-render", "old-export", "audition"):
            item = dict(path=name, bytes=size, sha256=hashes[name], reason=reason)
            if reason == "old-export":
                item["projects"] = sorted(projects[tag])
            if reason == "retired-render":
                item["pcm"] = flow.renders[name][1]
            choices[name] = item
        else:
            pinned[reason] += 1

    # Report exact duplicates, without turning identical content into permission to delete.
    groups = defaultdict(list)
    for name, digest in hashes.items():
        groups[digest].append(name)
    duplicates = [paths for paths in groups.values() if len(paths) > 1]
    if duplicates_only:
        choices = {p:e for p, e in choices.items() if len(groups[e["sha256"]]) > 1}
    for paths in duplicates:
        if all(p in choices for p in paths):
            keeper = next((p for p in paths if choices[p]["reason"] == "retired-render"), paths[0])
            del choices[keeper]
            pinned["duplicate-original"] += 1
    return dict(schema=1, batch=flow.batch_id, revision=flow.head, stage=flow.state, blockers=blocked,
                options=dict(retired=retired, keep=sorted(keep), duplicates_only=duplicates_only),
                totals=totals, pinned=dict(pinned), deliveries=deliveries(root),
                projects=projects_hash, records=records_hash, audio=fingerprint(hashes),
                duplicates=duplicates, remove=list(choices.values()) if not blocked else [])


def summary(plan):
    sizes = Counter()
    for entry in plan["remove"]:
        sizes[entry["reason"]] += entry["bytes"]
    return dict(stage=plan["stage"], blockers=plan["blockers"], totals=plan["totals"],
                candidates=len(plan["remove"]), bytes=sum(sizes.values()), by_reason=dict(sizes),
                duplicate_groups=len(plan["duplicates"]), pinned=plan["pinned"])


def plan_path(job, prefix):
    folder = wf.inside(job, "09_archive")
    folder.mkdir(exist_ok=True)
    return folder / f"{prefix}-{uuid.uuid4().hex}.json"


def plan_removal(flow, **options):
    plan = assess(flow, **options)
    wf.check(not plan["blockers"], ", ".join(plan["blockers"]))
    wf.check(plan["remove"], "Nothing eligible")
    path = plan_path(flow.job, "cleanup")
    wf.create(path, plan)
    return dict(**summary(plan), plan=path.relative_to(flow.job).as_posix(), sha256=wf.digest(path))


def validate_target(job, item):
    path = wf.inside(job, item["path"])
    rel = path.relative_to(job)
    wf.check(rel.parts[0] in {"03_analysis", "05_render"} and path.suffix.lower() == ".wav"
             and path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size == item["bytes"]
             and wf.digest(path) == item["sha256"], "Target changed since planning")
    return path


def apply_plan(job, name, confirm, reply):
    wf.check(re.fullmatch(r"09_archive/cleanup-[a-f0-9]{32}\.json", name) and confirm and reply and reply.strip(),
             "Use the generated plan, its SHA-256 and the user's approval")
    job = wf.validate_job(job, WORK)
    with wf.transaction(job, WORK) as flow:
        path = flow.verify(dict(path=name, sha256=confirm), "09_archive", ".json")
        plan = wf.read(path)
        wf.check(plan["remove"] and not plan["blockers"]
                 and plan["options"].keys() == {"retired", "keep", "duplicates_only"}
                 and type(plan["options"]["duplicates_only"]) is bool
                 and type(plan["options"]["retired"]) is bool and isinstance(plan["options"]["keep"], list),
                 "Invalid plan options")
        live = assess(flow, **plan["options"])
        wf.check(fingerprint(live) == fingerprint(plan), "Plan no longer matches batch, dependencies or files")
        for entry in live["remove"]:
            validate_target(job, entry)
        proof = dict(path=name, sha256=confirm)
        log = plan_path(job, "cleanup-result")
        intent = log.with_suffix(".intent.json")
        wf.create(intent, dict(plan=proof, reply=reply, started=datetime.now(timezone.utc).isoformat()))
        removed = []
        result = dict(plan=proof, completed=False, removed=removed)
        try:
            if any(e["reason"] == "retired-render" for e in live["remove"]):
                flow.append("retire-renders", plan=proof, reply=reply)
            for entry in live["remove"]:
                path = validate_target(job, entry)
                path.unlink()
                removed.append(entry)
            after = wf.Flow(job, WORK)
            wf.check(after.head == flow.head and after.main_project == flow.main_project
                     and after.accepted == flow.accepted and project_links()[1] == live["projects"]
                     and deliveries(job) == live["deliveries"],
                     "Post-cleanup verification failed")
            result.update(completed=True, stage=after.state, revision=after.head)
        finally:
            result.update(bytes=sum(e["bytes"] for e in removed), finished=datetime.now(timezone.utc).isoformat())
            wf.create(log, result)
        return dict(receipt=log.relative_to(job).as_posix(), files=len(removed), bytes=result["bytes"],
                    stage=after.state, revision=after.head)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--scan", action="store_true")
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--apply", metavar="PLAN")
    p.add_argument("--details", action="store_true", help="List individual files during a scan")
    p.add_argument("--keep", action="append", default=[], help="Additional relative file to protect")
    p.add_argument("--duplicates-only", action="store_true", help="Restrict eligible files to byte-identical copies")
    p.add_argument("--retired", action="store_true", help="Also propose superseded, unmixed registered WAVs")
    p.add_argument("--confirm", help="Exact approved plan SHA-256")
    p.add_argument("--reply", help="User approval of this specific plan")
    args = p.parse_args()
    job = args.job.absolute()
    if args.apply:
        if args.keep or args.retired or args.details or args.duplicates_only:
            p.error("Selection is fixed at planning time")
        return apply_plan(job, args.apply, args.confirm, args.reply)
    if args.confirm or args.reply:
        p.error("Approval applies only to --apply")
    if args.plan:
        with wf.transaction(job, WORK) as flow:
            return plan_removal(flow, keep=args.keep, retired=args.retired, duplicates_only=args.duplicates_only)
    wf.validate_job(job, WORK)
    if not (job / ".workflow").is_dir():
        return dict(stage="legacy", blockers=["Read only"], totals=inventory(job)[1], candidates=0, bytes=0)
    plan = assess(wf.Flow(job, WORK), keep=args.keep, retired=args.retired, duplicates_only=args.duplicates_only)
    return plan if args.details else summary(plan)


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        print(json.dumps(dict(blocked=True, error=str(exc))))
        sys.exit(1)
