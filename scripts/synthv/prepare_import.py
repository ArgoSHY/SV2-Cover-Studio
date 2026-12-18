"""Prepare a guarded SynthV import. Does not change an editor project."""
import argparse
import json
import subprocess
from pathlib import Path

def call(tool, payload):
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("bridge.mjs")), tool, "-"],
        input=json.dumps(payload).encode(), stdout=subprocess.PIPE)
    if result.returncode:
        raise SystemExit(result.stdout.decode("utf8") or "Bridge unavailable")
    return json.loads(result.stdout)

def prepare(job):
    score = (job / "03_analysis/melody_draft.mid").resolve(strict=True)
    data = call("sv_query", {"action":"inspect_score_file","args":{"filePath":str(score)}})
    track, = data["tracks"]
    lane, = track["channels"]
    if (lane["hasOverlap"] or not 0 < lane["noteCount"] <= 512 or
            track["danglingNoteOnCount"] or track["orphanNoteOffCount"] or track["warnings"]):
        raise ValueError("Check score before import")
    schema = call("sv_describe", {"action":"import_monophonic_score"})["actions"][0]["inputSchema"]
    args = {k:v["default"] for k,v in schema["properties"].items() if "default" in v}
    args.update(filePath=str(score), expectedFileFingerprint=data["fileFingerprint"],
                midiChannel=lane["channel"], midiTrackIndex=track["trackIndex"],
                trackIndex=1, defaultLyric="ら")
    plan = dict(action="import_monophonic_score",args=args)
    output = score.with_name("import_plan.json")
    output.write_text(json.dumps(plan, indent=2, ensure_ascii=False),encoding="utf8")
    return dict(plan=str(output), sourceTempo=data["tempoMap"], lane=lane, writesProject=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("job",type=Path)
    print(json.dumps(prepare(parser.parse_args().job)))
