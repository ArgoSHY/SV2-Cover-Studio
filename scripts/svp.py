"""Read-only structural checks for the editable SV2 project, not an audio render."""
import os
from pathlib import Path


def _notes(group, ref):
    if ref.get("mute") or ref.get("isInstrumental") or ref.get("audio", {}).get("filename"):
        return []
    if ref.get("groupID") and ref["groupID"] != group.get("uuid"):
        return []
    return [note for note in group.get("notes", [])
            if type(note.get("pitch")) is int and 0 <= note["pitch"] <= 127
            and type(note.get("onset")) is int and type(note.get("duration")) is int and note["duration"] > 0]


def sung_text(data):
    """Compare playing lyric sequences, ignoring pitch, expression, breaths and exact doubles."""
    library = {g["uuid"]: g for g in data.get("library", []) if g.get("uuid")}
    solo = any(t.get("mixer", {}).get("solo") for t in data["tracks"])
    lines = set()
    for track in data["tracks"]:
        mixer = track.get("mixer", {})
        if mixer.get("mute") or (solo and not mixer.get("solo")):
            continue
        groups = [(track.get("mainGroup", {}), track.get("mainRef", {}))]
        groups.extend((library.get(ref.get("groupID"), {}), ref) for ref in track.get("groups", []))
        tokens = []
        for group, ref in groups:
            for note in _notes(group, ref):
                lyric = note.get("lyrics", "").strip()
                phonemes = note.get("phonemes", "").strip()
                if lyric == "br" and phonemes in ("", "br"):
                    continue
                tokens.append((ref.get("blickOffset", 0) + note["onset"], lyric, phonemes))
        if tokens:
            lines.add(tuple((word, phones) for _, word, phones in sorted(tokens)))
    return lines


def inspect_main(data, path, backing):
    """Follow live track references only. A library entry alone is not a singer."""
    tracks = data["tracks"]
    library = {}
    for group in data.get("library", []):
        uid = group.get("uuid")
        if uid:
            if uid in library:
                raise ValueError("Ambiguous SVP library group ID")
            library[uid] = group

    solo = any(t.get("mixer", {}).get("solo") for t in tracks)
    singers, accompaniment = [], []
    for index, track in enumerate(tracks, 1):
        mixer = track.get("mixer", {})
        if mixer.get("mute"):
            continue
        playing = not solo or mixer.get("solo")
        main = track.get("mainRef", {})
        filename = main.get("audio", {}).get("filename")
        if any(not ref.get("mute") and (ref.get("isInstrumental") or ref.get("audio", {}).get("filename"))
               for ref in track.get("groups", [])):
            raise ValueError(f"SVP track {index}: mute extra audio groups before saving")
        if main.get("isInstrumental") or filename:
            if main.get("mute"):
                continue
            # Compare the recorded link, never open arbitrary paths from an SVP.
            link = Path(str(filename or "").replace("\\", "/"))
            target = Path(os.path.normpath(path.parent / link))
            if not main.get("isInstrumental") or target != backing:
                raise ValueError(f"SVP track {index}: mute reference/printed audio. "
                                 f"Only the selected backing may play: {backing.name}")
            if main.get("blickOffset", 0) != 0 or main.get("blickAbsoluteBegin", 0) != 0:
                raise ValueError(f"SVP track {index}: align the selected backing at zero")
            if playing:
                accompaniment.append(index)
            continue
        if not playing:
            continue
        # renderEnabled controls export, not what the editor plays.
        if _notes(track.get("mainGroup", {}), main) or any(
            _notes(library.get(ref.get("groupID"), {}), ref)
            for ref in track.get("groups", [])
        ):
            singers.append(index)
    if not singers:
        raise ValueError("SVP needs an audible, editable singer track with linked notes. "
                         "Open the note project, not a printed vocal WAV session.")
    if len(accompaniment) != 1:
        raise ValueError(f"SVP needs one audible backing track linked to {backing.name} "
                         "at zero. Restore playback after solo export and check mute/solo.")
    return dict(singer_tracks=singers, backing_track=accompaniment[0])
