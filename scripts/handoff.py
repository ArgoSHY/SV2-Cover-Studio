"""Create an immutable private handoff snapshot. No network or editor access."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import workflow as wf
WORK = Path(__file__).resolve().parents[1] / "work"


def snapshot(job, **updates):
    root = job.resolve(strict=True)
    if not root.is_relative_to(WORK) or root == WORK or WORK.is_symlink():
        raise ValueError("Expected a job inside work/")
    meta = root / "job.json"
    if meta.is_symlink():
        raise ValueError("Expected a local job.json")
    flow = wf.Flow(root, WORK)
    status = flow.status()
    status.pop("job")
    previous = sorted(root.glob("handoff-*.json"))
    state = {}
    if previous:
        last = previous[-1]
        if last.is_symlink():
            raise ValueError("Unexpected linked snapshot")
        state = json.loads(last.read_text(encoding="utf-8"))["decisions"]
    if updates.get("project") and updates["project"] != state.get("project"):
        for key in ("verified", "pending", "next"):
            state.pop(key, None)
    for key, value in updates.items():
        if value is None:
            continue
        if value == "-":
            state.pop(key, None)
            continue
        if key in ("project", "preferred", "artwork", "approved"):
            p = (root / value).resolve(strict=True)
            if not p.is_relative_to(root) or not p.is_file():
                raise ValueError("Selected file must belong to this job")
            value = p.relative_to(root).as_posix()
        state[key] = value
    if flow.accepted and not updates.get("approved") and state.get("approved") != "07_final/" + Path(flow.accepted["files"][0]["path"]).name:
        state.pop("approved", None)
    if state.get("approved"):
        wf.check(flow.accepted, "Missing user acceptance")
        proof = flow.accepted["files"][0]
        expected = "07_final/" + Path(proof["path"]).name
        wf.check(state["approved"] == expected and wf.digest(root / expected) == proof["sha256"],
                 "Use the released WAV from cover.py release")
    inventory = {}
    for folder in ("02_stems", "03_analysis", "04_sv2", "05_render", "05_vocals", "06_mix", "07_final", "08_artwork"):
        base = root / folder
        if base.is_dir() and not base.is_symlink():
            inventory[folder] = sorted(p.relative_to(root).as_posix()
                for p in base.rglob("*") if p.is_file() and p.resolve().is_relative_to(root))
    now = datetime.now(timezone.utc)
    data = dict(timestamp=now.isoformat(), stage=flow.state, workflow=status, decisions=state, files=inventory)
    path = root / now.strftime("handoff-%Y%m%dT%H%M%S%fZ.json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    for key in ("project", "preferred", "artwork", "approved", "verified", "pending", "next"):
        parser.add_argument("--" + key, help="Use - to clear a previous value")
    args = vars(parser.parse_args())
    print(json.dumps({"handoff": str(snapshot(args.pop("job"), **args))}))
