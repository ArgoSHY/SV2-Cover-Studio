"""Optional offline artwork brief builder. Search and painting belong to the agent."""
import argparse
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

WORK = Path(__file__).resolve().parents[2] / "work"
sys.path.insert(0, str(WORK.parent / "scripts"))
import workflow
from library import IMAGES, local


def local_candidates(group):
    """List images only in the named artwork set. Never copy or decode the library."""
    if not re.fullmatch(r"[\w-]+", group) or Path(group).is_reserved():
        raise ValueError("Expected one artwork set name, e.g. HALO")
    repo = WORK.parent
    base = local(repo / "extra/artwork/references" / group)
    if not base.exists():
        return []
    images = []
    pending = [base]
    while pending:
        for path in pending.pop().iterdir():
            if path.name.startswith("."):
                continue
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif stat.S_ISREG(info.st_mode) and info.st_size and path.suffix.lower() in IMAGES:
                images.append(path.relative_to(repo).as_posix())
    return sorted(images)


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
    parser.add_argument("--reference-set", help="List local character images in one set for cover creation or editing")
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--mood", default="quiet and introspective")
    args = parser.parse_args()
    try:
        root = workflow.validate_job(args.job, WORK)
        art = local(root / "08_artwork")
        if args.audio:
            audio = args.audio.absolute()
            if not (audio.is_relative_to(root.parent / "00_original") or audio.is_relative_to(root)):
                parser.error("Use the specified song's original recording or current batch")
            if not local(audio).is_file():
                parser.error("Audio file missing")
        workflow.Flow(root, WORK)  # legacy batches stay read-only
        candidates = local_candidates(args.reference_set) if args.reference_set is not None else None
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    folder = art / ("session-" + uuid4().hex[:10])
    refs = folder / "references"
    refs.mkdir(parents=True)
    (folder / "drafts").mkdir()
    cover = extract(audio, refs/"cover.png") if args.audio else None
    terms = [f"{args.artist} {args.title} 公式 ジャケット MV"]
    terms += [x + " 公式 キャラクター 立ち絵" for x in args.character]
    sources = [dict(query=q, search="https://www.google.com/search?tbm=isch&q="+quote(q),
                    source="", file="", verified_features="") for q in terms]
    for item, character in zip(sources[1:], args.character):
        item["character"] = character
    if cover:
        sources[0].update(source="embedded artwork", file="references/"+cover)
    prompt = (f"Square single cover. Exact title: {args.title}. Mood: {args.mood}. "
              "Use the cover for composition and typography. Match the selected "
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
    result = dict(session=str(folder), embedded=bool(cover), variants=list(variants))
    if candidates is not None:
        result["local_candidates"] = candidates
    print(json.dumps(result))


if __name__ == "__main__":
    main()
