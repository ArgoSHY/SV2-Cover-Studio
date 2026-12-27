"""Local, opt-in production notes, song retrospectives and a project audit queue."""
import argparse
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workflow as wf
import handoff

WORK = Path(__file__).resolve().parents[1] / "work"
NOTES = "03_analysis/signs"
KINDS = ("experience", "capability", "method", "rule", "agent")
MARKS = ("+", "-", "~", "?")
SOURCES = ("user", "heard", "measured", "readback", "idea")
OUTCOMES = ("adopt", "revise", "defer", "discard", "audit", "resolved")


def identity(job):
    job = wf.validate_job(job, WORK)
    meta = wf.read(job / ".workflow/manifest.json")
    wf.check(meta == wf.read(job / "job.json") and meta["schema"] == 2 and "stage" not in meta
             and (meta["song"], meta["batch"]) == (job.parent.name, job.name), "Invalid batch identity")
    return job, meta["id"]


def store(job, folder, prefix, data):
    parent = wf.inside(job, folder)
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = parent / f"{prefix}-{stamp}-{uuid.uuid4().hex[:8]}.json"
    wf.create(path, data)
    return dict(file=path.relative_to(job).as_posix(), sha256=wf.digest(path))


def validate_sign(data, batch):
    wf.check(data["schema"] == 1 and data["batch"] == batch, "Wrong sign batch")
    wf.check(data["kind"] in KINDS and data["mark"] in MARKS and data["source"] in SOURCES,
             "Invalid sign or evidence type")
    wf.required(data, "action", "observation")
    wf.check(not data["version"] or re.fullmatch(r"V\d{2,}[A-Z]?", data["version"]), "Expected V01 or V02B")
    wf.check(data["source"] != "idea" or data["mark"] == "?", "An idea is not a verified result")
    for proof in data["evidence"]:
        wf.required(proof, "path", "sha256")


def sign(job, kind, mark, *, action, observation, source, version=None, scope=None, hypothesis=None,
         environment=None, evidence=None):
    # A note has no effect on permissions. Do not replay the song or search old notes.
    job, batch = identity(job)
    refs = []
    for name in evidence or []:
        path = wf.inside(job, name)
        wf.check(path.is_file(), "Missing sign evidence")
        refs.append(dict(path=path.relative_to(job).as_posix(), sha256=wf.digest(path)))
    data = dict(schema=1, batch=batch, kind=kind, mark=mark, action=action, observation=observation,
                source=source, version=version, scope=scope, hypothesis=hypothesis,
                environment=environment, evidence=refs)
    validate_sign(data, batch)
    return store(job, NOTES, "sign", data)


def entries(job, *, verify=False):
    job, batch = identity(job)
    folder = wf.inside(job, NOTES)
    notes = {}
    for path in sorted(folder.glob("sign-*.json")):
        data = wf.read(path)
        validate_sign(data, batch)
        item = dict(id=path.stem, sha256=wf.digest(path), sign=data, decisions=[], issues=[])
        if verify:
            for ref in data["evidence"]:
                f = wf.inside(job, ref["path"])
                if not f.is_file() or wf.digest(f) != ref["sha256"]:
                    item["issues"].append(ref["path"])
        notes[path.stem] = item
    for path in sorted(folder.glob("decision-*.json")):
        decision = wf.read(path)
        item = notes.get(decision["id"])
        wf.check(item and decision["batch"] == batch and decision["sign_sha256"] == item["sha256"]
                 and decision["outcome"] in OUTCOMES, "Decision refers to a changed or foreign sign")
        wf.required(decision, "reply")
        item["decisions"].append(decision)
    for item in notes.values():
        if item["decisions"]:
            item["status"] = item["decisions"][-1]["outcome"]
        else:
            item["status"] = "pending" if item["sign"]["kind"] == "experience" else "audit"
    return notes


def decide(job, id, outcome, *, reply, note=None):
    job, batch = identity(job)
    item = entries(job, verify=True).get(id)
    wf.check(item and outcome in OUTCOMES and reply.strip(), "Need the sign ID and explicit user decision")
    if outcome in ("adopt", "revise"):
        wf.check(item["sign"]["kind"] == "experience", "Route global changes to project audit")
        wf.check(not item["issues"], "Missing or changed evidence. Recheck before adopting.")
    wf.check(outcome != "resolved" or item["status"] == "audit", "Only audit items can be closed")
    decision = dict(schema=1, batch=batch, id=id, sign_sha256=item["sha256"], outcome=outcome,
                    reply=reply, note=note)
    return store(job, NOTES, "decision", decision)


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


def report(job, save=False):
    job, batch = identity(job)
    flow = wf.Flow(job, WORK)
    notes = entries(job, verify=True)
    prior = handoff.latest(job)
    guidance = handoff.guidance(flow, prior)
    projects = []
    for event in sorted(flow.folder.glob("*.event.json")):
        data = wf.read(event)
        if data["kind"] in ("native", "alternative", "revise", "lyrics", "select-project", "render"):
            fields = data["data"]
            projects.append(dict(event=event.name, kind=data["kind"], project=fields["project"],
                                 dry=fields.get("dry")))
    pages = {}
    for path in sorted(job.glob("handoff-*.json"), reverse=True):
        snapshot = wf.read(path)
        for page in snapshot.get("guidance", {}).get("round", {}).get("feedback", []):
            key = page["record"]["sha256"]
            if key not in pages:
                refs = handoff.feedback_ref(page)
                active = next((p for p in guidance["round"].get("feedback", [])
                               if handoff.feedback_ref(p) == refs), None)
                issues = handoff.feedback_issues(flow, page)
                feedback = active or page
                if not issues and "answers" not in feedback:
                    # Historical references are evidence, never new approval.
                    answers = wf.read(job / refs["file"]["path"])["answers"]
                    rows = wf.read(job / refs["record"]["path"])["sections"]
                    feedback = dict(refs, answers=answers, sections=[
                        {k: r[k] for k in ("id", "title", "start", "end")} for r in rows])
                pages[key] = dict(handoff=path.name, current=active is not None,
                                  issues=issues, feedback=feedback)
    result = dict(schema=1, batch=batch, stage=flow.state, revision=flow.head, main_project=flow.main_project,
                  approvals=flow.accepted, release_copies=release_copies(job, flow.accepted),
                  retired_renders=sorted(flow.retired), project_issue=flow.project_issue, history=projects,
                  song=guidance["song"], feedback=list(pages.values()), signs=list(notes.values()),
                  decisions=prior.get("decisions", {}), decisions_current=handoff.decisions_current(flow, prior))
    if save:
        return store(job, "09_archive", "retrospective", result)
    return result


def queue():
    # Read only explicitly recorded notes. No project/audio scans during normal production.
    result = []
    for folder in sorted(WORK.glob("*/v[0-9]*/" + NOTES)):
        job = folder.parents[1]
        for item in entries(job).values():
            if item["status"] == "audit":
                result.append(dict(job=job.relative_to(WORK).as_posix(), id=item["id"],
                                   sign=item["sign"], decision=(item["decisions"] or [None])[-1]))
    return dict(audit=result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(required=True)

    def command(name, fn):
        sub = commands.add_parser(name)
        sub.set_defaults(fn=fn)
        if name != "queue":
            sub.add_argument("job", type=Path)
        return sub

    s = command("sign", sign)
    s.add_argument("kind", choices=KINDS)
    s.add_argument("mark", choices=MARKS)
    s.add_argument("--source", required=True, choices=SOURCES)
    for field in ("action", "observation", "version", "scope", "hypothesis", "environment"):
        s.add_argument("--" + field, required=field in ("action", "observation"))
    s.add_argument("--evidence", action="append", help="Optional job-relative file to retain")
    d = command("decide", decide)
    d.add_argument("id")
    d.add_argument("outcome", choices=OUTCOMES)
    d.add_argument("--reply", required=True)
    d.add_argument("--note")
    command("report", report).add_argument("--save", action="store_true")
    command("queue", queue)
    args = vars(p.parse_args())
    fn = args.pop("fn")
    try:
        print(json.dumps(fn(**args)))
    except (OSError, TypeError, ValueError, KeyError) as exc:
        print(json.dumps(dict(blocked=True, error=str(exc))))
        sys.exit(1)


if __name__ == "__main__":
    main()
