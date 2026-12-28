"""Read the current job or record a small, private checkpoint."""
import argparse
import copy
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import workflow as wf
import delivery
WORK = Path(__file__).resolve().parents[1] / "work"
SONG = ".sv2-song.json"


def song_opinions(root, previous, inherit_song_from=None):
    """Never search sibling batches. An older batch is an explicit, one-time import."""
    path = wf.local(root.parent / SONG)
    saved = previous.get("guidance", {}).get("song")
    if path.exists():
        record = wf.read(path)
        wf.check(record["schema"] == 1 and record["song"] == root.parent.name,
                 "Check this song's preference file")
        saved = record["opinions"]
    if inherit_song_from is not None:
        wf.check(not path.exists() and not any((saved or {}).values()),
                 "This song already has preferences. Check them before changing them.")
        wf.check(re.fullmatch(r"v[0-9]{3,}", inherit_song_from) and inherit_song_from != root.name,
                 "Specify one other batch of this song, e.g. v001")
        source = wf.local(root.parent / inherit_song_from)
        saved = latest(source).get("guidance", {}).get("song")
        wf.check(saved, "No song preferences in the specified batch's latest handoff")
    if saved is None:
        return dict(praise=[], locks={})
    wf.check(isinstance(saved, dict) and set(saved) <= {"direction", "locks", "praise"}
             and isinstance(saved.get("locks"), dict) and isinstance(saved.get("praise"), list),
             "Invalid song preferences")
    return copy.deepcopy(saved)


def guidance(flow, previous=None, *, inherit_song_from=None, direction=None, praise=None, lock=None, unlock=None,
             temporary=None, candidate=None, feedback=None, end_round=False):
    """Only explicit song preferences survive a change of batch. Nothing here approves work."""
    root = flow.job
    previous = latest(root) if previous is None else previous
    shared = wf.local(root.parent.parent / ".sv2-preferences.json")
    preferences = wf.read(shared) if shared.is_file() else []
    wf.check(isinstance(preferences, list), "Expected an array of explicit global preferences")
    for item in preferences:
        wf.check(isinstance(item, dict) and set(item) == {"target", "quote"},
                 "Global preferences require only target and quote")
        wf.required(item, "target", "quote")
    song = song_opinions(root, previous, inherit_song_from)
    if direction is not None:
        wf.check(direction.strip(), "Empty song direction")
        song["direction"] = direction
    for target, scope, quote in praise or []:
        song["praise"].append(opinion(target, scope, quote))
    changes = []
    for key, quote in unlock or []:
        wf.check(key in song["locks"] and quote.strip(), "Name an active lock and quote its release")
        changes.append(dict(unlock=key, quote=quote, previous=song["locks"].pop(key)))
    for key, target, scope, quote in lock or []:
        wf.check(key.strip() and key not in song["locks"], "Missing or already active lock ID")
        song["locks"][key] = opinion(target, scope, quote)
        changes.append(dict(lock=key))

    # Neither a preference nor a page choice can replace the workflow's project.
    old = previous.get("workflow", {})
    same = (not flow.project_issue and old.get("main_project") == flow.main_project
            and old.get("project_revision") == flow.project_revision)
    current = copy.deepcopy(previous.get("guidance", {}).get("round", {})) if same and not end_round else {}
    current["baseline"] = flow.main_project
    if old.get("revision") != flow.head:
        current.pop("feedback", None)
    if candidate:
        wf.check(flow.base and flow.main_project, "Review candidates require a checked baseline")
        choices = [flow.proof(p, "04_sv2", ".svp") for p in candidate]
        wf.check(len({p["path"] for p in [flow.main_project, *choices]}) == len(choices)+1,
                 "Candidates must be distinct from each other and the baseline")
        if choices != current.get("candidates"):
            current.pop("feedback", None)
        current["candidates"] = choices
    for proof in current.get("candidates", []):
        flow.inspect_project(proof)
    for target, scope, quote in temporary or []:
        current.setdefault("temporary", []).append(opinion(target, scope, quote))
    if feedback or "feedback" in current:
        from review import read_feedback
        # Several pages can cover one round. A new export of the same page
        # supersedes its answers here, while the old handoff stays immutable.
        pages = {}
        for old_page in current.get("feedback", []):
            checked = read_feedback(flow, old_page["file"]["path"])
            wf.check(old_page in (checked, feedback_ref(checked)), "Feedback changed. Check the original snapshot.")
            pages[checked["record"]["sha256"]] = checked
        for path in ([feedback] if isinstance(feedback, str) else feedback or []):
            checked = read_feedback(flow, path)
            if current.get("candidates"):
                wf.check(all(v == checked["baseline"] or proof in current["candidates"]
                             for v, proof in checked["projects"].items()),
                         "Feedback refers to a different candidate set. Check the review record.")
            pages[checked["record"]["sha256"]] = checked
        current["feedback"] = list(pages.values())
    return dict(global_preferences=preferences, song=song, round=current, lock_events=changes)


def opinion(target, scope, quote):
    item = dict(target=target, scope=scope, quote=quote)
    wf.required(item, "target", "scope", "quote")
    return item


def latest(root):
    path = max(root.glob("handoff-*.json"), default=None)
    return wf.read(path) if path else {}


def feedback_ref(page):
    return {key: page[key] for key in ("file", "record")}


def decisions_current(flow, prior):
    """A matching ledger head alone cannot validate an old or unlinked SVP."""
    old = prior.get("workflow", {})
    project = flow.main_project["path"] if flow.main_project else None
    decisions = prior.get("decisions", {})
    if (flow.project_issue or old.get("project_issue") or prior.get("stage") != flow.state
            or old.get("stage", flow.state) != flow.state or old.get("revision") != flow.head
            or old.get("project_revision", flow.project_revision) != flow.project_revision
            or old.get("main_project") != flow.main_project or decisions.get("project") != project):
        return False
    if approved := decisions.get("approved"):
        if not flow.accepted:
            return False
        proof = flow.accepted["files"][0]
        if approved != "07_final/" + Path(proof["path"]).name:
            return False
        path = wf.inside(flow.job, approved)
        if not path.is_file() or wf.digest(path) != proof["sha256"]:
            return False
    return True


def resume(flow):
    """Return live constraints and a few job-local pointers. Never write a checkpoint."""
    status = flow.status()
    result = {key: status[key] for key in (
        "stage", "revision", "sv2_allowed", "waiting", "authorized", "next", "main_project",
        "project_issue", "backing")}
    result["job"] = flow.job.relative_to(flow.job.parents[2]).as_posix()
    if flow.review:
        result["waiting"] = {k: v for k, v in flow.review.items() if k not in ("compare", "tracks", "master")}
    if flow.base and not flow.project_issue:
        result["lyrics_report"] = flow.base["report"]["path"]
        if flow.render:
            result["dry"] = flow.render["dry"]["path"]
        if flow.mix:
            result["mix"] = flow.mix["files"][0]["path"]
    prior = latest(flow.job)
    result["audio"] = delivery.audio_status(flow)
    result["delivery"] = delivery.receipt(flow, prior.get("delivery"))
    if extras := delivery.extras(flow, prior):
        result["extras"] = extras
    effective = guidance(flow, prior)
    if prior:
        result["decisions_current"] = decisions_current(flow, prior)
        if result["decisions_current"]:
            notes = {k: v for k, v in prior.get("decisions", {}).items()
                     if k in ("verified", "pending", "next", "preferred", "approved", "artwork")}
            if result["waiting"] or result["authorized"]:
                notes.pop("next", None)
            if notes:
                result["notes"] = notes
                if result["delivery"]["status"] == "unrecorded" and notes.get("verified"):
                    result["delivery"]["check"] = "notes.verified"
    if effective["global_preferences"]:
        result["global_preferences"] = effective["global_preferences"]
    if any(effective["song"].values()):
        result["song"] = {k: v for k, v in effective["song"].items() if v}
    current = effective["round"]
    if current.get("temporary"):
        result["temporary"] = current["temporary"]
    if current.get("candidates"):
        result["candidates"] = [p["path"] for p in current["candidates"]]
    if current.get("feedback"):
        result["feedback"] = [page["file"]["path"] for page in current["feedback"]]
    return result


def feedback_issues(flow, page):
    """Historical pages may have older revisions. Their evidence must still be identifiable."""
    issues = []
    for key in ("record", "file"):
        proof = page[key]
        try:
            flow.verify(proof, "03_analysis", ".json")
        except (OSError, ValueError):
            issues.append(proof["path"])
    return issues


def snapshot(job, **updates):
    # Do not let a project switch or cleanup race a delivery check.
    with wf.transaction(job.absolute(), WORK) as flow:
        return _snapshot(flow, updates)


def _snapshot(flow, updates):
    root = flow.job
    prior = latest(root)
    delivered = updates.pop("delivered", None)
    package = updates.pop("package", None)
    companion = updates.pop("companion", None)
    retrospective = updates.pop("retrospective", None)
    wf.check(delivered or not (package or companion), "Declare --delivered items for this handoff")
    receipt = prior.get("delivery")
    if delivered:
        receipt = delivery.record(flow, receipt, delivered, package, companion, updates.get("verified"))
    options = {key: updates.pop(key) for key in (
        "inherit_song_from", "direction", "praise", "lock", "unlock", "temporary", "candidate", "feedback", "end_round"
    ) if key in updates}
    notes = guidance(flow, prior, **options)
    state = prior.get("decisions", {}).copy()
    if not decisions_current(flow, prior):
        state = {k: v for k, v in state.items() if k == "artwork"}
    # A handoff can describe the current selection, never change it.
    project = flow.main_project["path"] if flow.main_project else None
    specified = updates.pop("project", None)
    if specified is not None:
        wf.check(project and Path(specified).as_posix() == project,
                 "Use the current editable main_project. Register it in cover.py first.")
    if project:
        state["project"] = project
    for key, value in updates.items():
        if value is None:
            continue
        if value == "-":
            state.pop(key, None)
            continue
        if key in ("preferred", "artwork", "approved"):
            p = wf.inside(root, value)
            if not p.is_file():
                raise ValueError("Selected file must belong to this job")
            value = p.relative_to(root).as_posix()
            if key == "preferred" and p.suffix.lower() == ".svp":
                wf.check(value == project, "Only main_project can be handed off as the preferred SVP")
        state[key] = value
    if not updates.get("approved") and (not flow.accepted or not project or
            state.get("approved") != "07_final/" + Path(flow.accepted["files"][0]["path"]).name):
        state.pop("approved", None)
    if state.get("approved"):
        wf.check(flow.accepted and project, "Missing user acceptance or editable main project")
        proof = flow.accepted["files"][0]
        expected = "07_final/" + Path(proof["path"]).name
        wf.check(state["approved"] == expected and wf.digest(root / expected) == proof["sha256"],
                 "Use the released WAV from cover.py release")
    # Do not duplicate inventories, the ledger, workspace preferences or page contents.
    notes.pop("global_preferences")
    current = notes["round"]
    current.pop("baseline")
    if current.get("feedback"):
        current["feedback"] = [feedback_ref(page) for page in current["feedback"]]
    status = dict(revision=flow.head, project_revision=flow.project_revision, main_project=flow.main_project)
    if flow.project_issue:
        status["project_issue"] = flow.project_issue
    data = dict(stage=flow.state, workflow=status, decisions=state, guidance=notes)
    if receipt:
        data["delivery"] = receipt
    if state.get("artwork"):
        if updates.get("artwork"):
            data["artwork_proof"] = delivery.artwork(flow, state["artwork"])
        elif prior.get("artwork_proof"):
            data["artwork_proof"] = prior["artwork_proof"]
    if retrospective is not None:
        wf.check(retrospective.strip() and retrospective.strip() != "-", "Summarize the completed retrospective")
        data["retrospective"] = dict(batch=flow.batch_id, project=project, project_revision=flow.project_revision,
                                     summary=retrospective)
    elif prior.get("retrospective"):
        data["retrospective"] = prior["retrospective"]
    song_path = wf.local(root.parent / SONG)
    if (any(notes["song"].values()) or notes["lock_events"]) and (
            not song_path.exists() or wf.read(song_path)["opinions"] != notes["song"]):
        temp = root.parent / (SONG + "." + uuid.uuid4().hex + ".tmp")
        wf.create(temp, dict(schema=1, song=root.parent.name, opinions=notes["song"]))
        os.replace(temp, song_path)
    if prior and data == {k: v for k, v in prior.items() if k != "timestamp"}:
        return max(root.glob("handoff-*.json"))
    now = datetime.now(timezone.utc)
    path = root / now.strftime("handoff-%Y%m%dT%H%M%S%fZ.json")
    wf.create(path, dict(timestamp=now.isoformat(), **data))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--project", help="Optional check against main_project, not a project selector")
    parser.add_argument("--show-guidance", action="store_true", help="Read effective preferences without writing")
    parser.add_argument("--inherit-song-from", metavar="vNNN", help="Import only song opinions from one named older batch")
    parser.add_argument("--direction", help="This song's aesthetic direction")
    parser.add_argument("--candidate", action="append", help="Editable candidate SVP relative to job")
    parser.add_argument("--feedback", action="append", help="Exported review JSON in 03_analysis, repeat for pages")
    parser.add_argument("--end-round", action="store_true", help="Retire this round's temporary decisions")
    parser.add_argument("--delivered", choices=("project", "dry", "mix"), nargs="+",
                        help="Items actually handed over locally. Supply new --verified checks. Never approves audio.")
    parser.add_argument("--package", help="Optional 06_mix ZIP containing the declared items")
    parser.add_argument("--companion", action="append", help="Same-stem MP3/FLAC delivered alongside the mix")
    parser.add_argument("--retrospective", help="Brief outcome of a completed retrospective, independent of approval")
    for key in ("temporary", "praise"):
        parser.add_argument("--" + key, nargs=3, action="append", metavar=("TARGET", "SCOPE", "QUOTE"))
    parser.add_argument("--lock", nargs=4, action="append", metavar=("ID", "TARGET", "SCOPE", "QUOTE"))
    parser.add_argument("--unlock", nargs=2, action="append", metavar=("ID", "QUOTE"))
    for key in ("preferred", "artwork", "approved", "verified", "pending", "next"):
        parser.add_argument("--" + key, help="Use - to clear a previous value")
    args = vars(parser.parse_args())
    job = args.pop("job")
    if args.pop("show_guidance"):
        if any(args.values()):
            parser.error("--show-guidance cannot be combined with writes")
        flow = wf.Flow(job.absolute(), WORK)
        print(json.dumps(guidance(flow, latest(flow.job))))
    else:
        print(json.dumps({"handoff": str(snapshot(job, **args))}))
