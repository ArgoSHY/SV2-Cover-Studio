"""Optional offline artwork brief builder. Search and painting belong to the agent."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

WORK = Path(__file__).resolve().parents[2] / "work"
sys.path.insert(0, str(WORK.parent / "scripts"))
import workflow


def extract(audio, out):
    ff = os.getenv("FFMPEG", "ffmpeg")
    args = [ff, "-nostdin", "-hide_banner", "-protocol_whitelist", "file", "-i", str(audio)]
    info = subprocess.run(args, capture_output=True).stderr.decode(errors="replace")
    match = re.search(r"Stream #0:(\d+).*?Video: .*?\(attached pic\)", info)
    if not match:
        return None
    subprocess.run(args + ["-v", "error", "-n", "-map", "0:"+match[1],
                           "-frames:v", "1", "-update", "1", str(out)], check=True)
    return out.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--artist", required=True)
    parser.add_argument("--character", action="append", required=True)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--mood", default="quiet and introspective")
    args = parser.parse_args()
    root = args.job.resolve(strict=True)
    art = root / "08_artwork"
    if (WORK.is_symlink() or not root.is_relative_to(WORK) or root == WORK or
            not (root / "job.json").is_file() or art.resolve() != art):
        parser.error("Expected a local work/ job and unlinked 08_artwork")
    if args.audio and not args.audio.is_file():
        parser.error("Audio file missing")
    workflow.Flow(root, WORK)  # legacy batches stay read-only
    folder = art / ("session-" + uuid4().hex[:10])
    refs = folder / "references"
    refs.mkdir(parents=True)
    (folder / "drafts").mkdir()
    cover = extract(args.audio.resolve(), refs/"cover.png") if args.audio else None
    terms = [f"{args.artist} {args.title} 公式 ジャケット MV"]
    terms += [x + " 公式 キャラクター 立ち絵" for x in args.character]
    sources = [dict(query=q, search="https://www.google.com/search?tbm=isch&q="+quote(q),
                    source="", file="", verified_features="") for q in terms]
    if cover:
        sources[0].update(source="embedded artwork", file="references/"+cover)
    prompt = (f"Square single cover. Exact title: {args.title}. Mood: {args.mood}. "
              "Use the cover for composition and typography. Match the supplied official "
              "character references for eyes, fringe, hair silhouette and accessories. "
              "No additional text. ")
    variants = {}
    for i, name in enumerate(args.character):
        variants[f"portrait-{i+1}"] = prompt + f"Portrait of {name}, original palette."
    variants["night"] = prompt + f"{args.character[0]}, moonlit palette, preserve iris color."
    if len(args.character) == 2:
        variants["mirror"] = prompt + "Diagonal mirror composition, left and right respectively: " + " / ".join(args.character)
    brief = dict(references=sources, prompts=variants, display_order=[], preferred=None)
    with (folder/"brief.json").open("x", encoding="utf8") as f:
        json.dump(brief, f, ensure_ascii=False, indent=2)
    print(json.dumps(dict(session=str(folder), embedded=bool(cover), variants=list(variants))))


if __name__ == "__main__":
    main()
