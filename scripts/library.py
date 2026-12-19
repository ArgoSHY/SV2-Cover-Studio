"""Local intake, exclusive copy and mix naming. Never uploads files."""
from filecmp import cmp
from pathlib import Path

import shutil
import re

AUDIO = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".aac", ".wma", ".aif", ".aiff"}
VIDEO = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".mpg", ".mpeg", ".m2ts"}
LYRICS = {".lrc", ".txt", ".srt", ".vtt"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def local(path):
    if path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError(f"Unexpected link: {path}")
    return path


def transfer(pairs, move=False):
    # Check the whole batch before touching a matching audio/lyric pair.
    seen = set()
    for src, dst in pairs:
        if not local(src).is_file() or not src.stat().st_size:
            raise ValueError(f"Missing or empty: {src}")
        if local(dst) in seen or (dst.exists() and
                (not dst.is_file() or not cmp(src, dst, shallow=False))):
            raise FileExistsError(f"Conflicting destination: {dst}")
        seen.add(dst)
    for src, dst in pairs:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            with src.open("rb") as reader, dst.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
        if not cmp(src, dst, shallow=False):
            raise OSError(f"Copy verification failed: {dst}")
    if move:
        for src, dst in pairs:
            if not src.samefile(dst) and cmp(src, dst, shallow=False):
                src.unlink()
    return [str(dst) for _, dst in pairs]


def intake(root, song=None):
    root = root.resolve()
    files = sorted(p for p in root.iterdir() if p.is_file())
    songs = [p for p in files if p.suffix.lower() in AUDIO | VIDEO]
    if song is not None:
        if song not in songs:
            raise ValueError("Expected root audio or MV")
        songs = [song]
    pairs = []
    titles = {}
    for src in songs:
        title = src.stem.split(" - ", 1)[-1].strip()
        if not title.strip(". ") or title.lower() in {"_runs", "00_original"} or Path(title).is_reserved():
            raise ValueError(f"Invalid song title: {title}")
        previous = titles.setdefault(title.casefold(), src.stem)
        if previous != src.stem:
            raise ValueError(f"Ambiguous song title: {title}")
        folder = root / "work" / title / "00_original"
        pairs.append((src, folder / src.name))
        for lyric in files:
            if (lyric.suffix.lower() in LYRICS and lyric.stem.casefold() == src.stem.casefold()
                    and (lyric, folder / lyric.name) not in pairs):
                pairs.append((lyric, folder / lyric.name))
    return transfer(pairs, move=True)


def mix_target(job, song, version, label):
    """Reserve a sortable mix folder, never overwrite an existing take."""
    root = job / "06_mix"
    label = label.strip()
    for part in (song, label):
        if not part or re.search(r'[<>:"/\\|?*\x00-\x1f]', part) or part.endswith((".", " ")):
            raise ValueError(f"Invalid song or mix label: {part!r}")
    if version is None:
        numbers = [int(m[1]) for p in root.glob("*") if p.is_dir()
                   and (m := re.match(r"V(\d+)", p.name, re.I))]
        version = f"V{max(numbers, default=0)+1}"
    match = re.fullmatch(r"V?([0-9]+)([A-Z]?)", version.upper())
    if not match or not int(match[1]):
        raise ValueError("Expected a positive version such as V08 or V06B")
    tag = f"V{int(match[1]):02d}{match[2]}"
    pattern = fr"^V0*{int(match[1])}{match[2]}(?![A-Z0-9])"
    if any(re.match(pattern, p.name, re.I) for p in root.glob("*")):
        raise FileExistsError(f"{tag} already exists. Choose a new version or branch.")
    folder = root / f"{tag}_{label}"
    folder.mkdir(parents=True)
    return folder / f"{song}_{folder.name}.wav"
