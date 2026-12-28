"""UTF-8 LRC with one clock for originals, translations and instrumental gaps."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Line:
    time: float
    text: str
    translation: str = ""


STAMP = re.compile(r"\[(\d+):([0-5]?\d)(?:[.:](\d{1,3}))?\]")
WORD = re.compile(r"<\d+:\d{1,2}(?:[.:]\d{1,3})?>")
META = re.compile(r"\[([a-zA-Z]+):(.*)\]")


def read_lrc(path: Path):
    metadata = {}
    groups = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        rest = raw.strip()
        if not rest or rest.startswith("#"):
            continue
        if tag := META.fullmatch(rest):
            metadata[tag[1].lower()] = tag[2].strip()
            continue
        times = []
        while match := STAMP.match(rest):
            fraction = (match[3] or "").ljust(3, "0")
            times.append(60000 * int(match[1]) + 1000 * int(match[2]) + int(fraction))
            rest = rest[match.end():].lstrip()
        if not times:
            raise ValueError(f"{path.name}:{number} 需要 [分:秒.毫秒] 时间标签")
        words = WORD.sub("", rest).strip()
        for stamp in times:
            group = groups.setdefault(stamp, [])
            if words and words not in group:
                group.append(words)
            if len(group) > 2:
                raise ValueError(f"{path.name}:{number} 同一时间最多两行（原文、译文）")
    if not any(groups.values()):
        raise ValueError(f"{path.name} 未找到带时间的歌词")
    # LRC offset is in milliseconds. A positive tag advances the timestamps.
    advance = int(metadata.get("offset", "0"))
    return metadata, {ms - advance: groups[ms] for ms in sorted(groups)}


def load(path: Path, translation: Path | None = None, delay_ms: int = 0):
    meta, rows = read_lrc(path)
    if translation:
        _, extra = read_lrc(translation)
        for stamp, group in extra.items():
            if not group:
                continue
            if not rows.get(stamp):
                raise ValueError(f"{translation.name} 在 {stamp} ms 的译文没有对应的原文")
            if len(group) != 1 or len(rows[stamp]) > 1:
                raise ValueError(f"{translation.name} 在 {stamp} ms 的译文重复")
            rows[stamp].extend(group)
    lines = [Line((stamp + delay_ms) / 1000, *(group or [""])) for stamp, group in rows.items()]
    if lines[0].time > 0.8 and lines[0].text:
        lines.insert(0, Line(0, ""))
    return meta, lines
