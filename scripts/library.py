"""Local intake, exclusive copy and mix naming. Never uploads files."""
from filecmp import cmp
import os
from pathlib import Path
from urllib.parse import quote

import shutil
import re
import unicodedata

AUDIO = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".aac", ".wma", ".aif", ".aiff"}
VIDEO = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".mpg", ".mpeg", ".m2ts"}
LYRICS = {".lrc", ".txt", ".srt", ".vtt"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def audio_player(path, label):
    """Build reply Markdown from a verified local path. Keep it out of portable records."""
    return f"![{label}]({quote(path.absolute().as_posix(), safe='/:')})"


def local(path):
    if path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError(f"Unexpected link: {path}")
    return path


def publish_new(temp, target):
    """Publish a complete file without replacing an existing target."""
    if os.name == "nt":
        os.rename(temp, target)  # Windows rename fails when target exists
    else:
        os.link(temp, target)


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


NUMBERED = re.compile(r"([0-9]{4})_(.+)")


def display_title(folder):
    match = NUMBERED.fullmatch(folder)
    return match[2] if match else folder


def version(path):
    """Use an explicit take ID in the filename, never a batch name or mtime."""
    found = re.search(r"(?:^|[_ -])(V[0-9]{2,}[A-Z]?)(?=[_. -]|$)", Path(path).name)
    return found[1] if found else None


def clean_title(value):
    """Remove recognizable media labels. Leave the original filename intact."""
    name = " ".join(unicodedata.normalize("NFC", value).split())
    name = display_title(name)
    name = re.sub(r"^《[^》]+》\s*(?:OP|ED|片头曲|片尾曲|主题曲)\d*\s*[-–—:：]?\s*",
                  "", name, flags=re.I)
    name = re.sub(r"(?:(?:\s+|\s*[(（【\[])(?:TV\s*(?:size|ver\.?|version)|(?:official\s+)?(?:MV|music video))"
                  r"\s*[)）】\]]?)+$", "", name, flags=re.I).strip()
    if re.fullmatch(r"《[^》]+》", name):
        name = name[1:-1].strip()
    if (not name or name.startswith(("_", ".")) or name.endswith(".") or Path(name).is_reserved()
            or re.search(r'[<>:"/\\|?*\x00-\x1f《》]', name) or re.fullmatch(r"(?i)[0-9a-f]{32,64}", name)
            or re.fullmatch(r"(?i)(?:OP|ED|MV|TV\s*size)", name) or NUMBERED.fullmatch(name)):
        raise ValueError("Specify the verified song title only with --title")
    return name


def project_names(work):
    # Allocation needs only first-level directory names, never song contents.
    with os.scandir(local(work)) as entries:
        return [e.name for e in entries if e.is_dir(follow_symlinks=False)
                and not e.name.startswith(("_", ".")) and not re.fullmatch(r"(?i)[0-9a-f]{32,64}", e.name)]


def new_project(work, title):
    title = clean_title(title)
    local(work).mkdir(exist_ok=True)
    lock = local(work / ".sv2-number.busy")
    lock.mkdir()
    try:
        names = project_names(work)
        if any(display_title(name).casefold() == title.casefold() for name in names):
            raise FileExistsError("Song title already exists. Select --project explicitly or disambiguate --title.")
        numbers = [int(m[1]) for name in names if (m := NUMBERED.fullmatch(name))]
        # Reserve a slot per existing unnumbered directory without renaming it or guessing its order.
        number = max([len(names) - len(numbers), *numbers]) + 1
        if number > 9999:
            raise ValueError("No free four-digit song number")
        project = local(work / f"{number:04d}_{title}")
        project.mkdir()
        (project / "00_original").mkdir()
        return project
    finally:
        lock.rmdir()


def check_first_batch(project):
    match = NUMBERED.fullmatch(project.name)
    if not match or int(match[1]) == 0 or clean_title(match[2]) != match[2]:
        raise ValueError("New projects need NNNN_Title. Run cover.py new --title TITLE first.")
    if sum(name.startswith(match[1] + "_") for name in project_names(project.parent)) != 1:
        raise ValueError("Duplicate song number. Check the project directory.")


def intake(root, song=None, *, title=None, project=None):
    root = root.resolve()
    files = sorted(p for p in root.iterdir() if p.is_file())
    songs = [p for p in files if p.suffix.lower() in AUDIO | VIDEO]
    if song is not None:
        song = local(song.absolute())
        if song not in songs:
            raise ValueError("Expected root audio or MV")
        songs = [song]
    elif len(songs) > 1:
        raise ValueError("Multiple root recordings. Select one with archive --song FILE")
    if not songs:
        return []
    src = local(songs[0])
    inputs = [src] + [local(p) for p in files if p.suffix.lower() in LYRICS
                      and p.stem.casefold() == src.stem.casefold()]
    work = root / "work"
    if project is not None:
        if (Path(project).name != project or project in ("", ".", "..") or project.startswith((".", "_"))
                or any(c in project for c in ":/\\") or not local(work / project / "00_original").is_dir()):
            raise ValueError("Use the exact existing project folder name under work/")
        folder = work / project / "00_original"
    else:
        name = title if title is not None else src.stem.split(" - ", 1)[-1]
        folder = new_project(work, name) / "00_original"
    return transfer([(p, local(folder / p.name)) for p in inputs], move=True)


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
