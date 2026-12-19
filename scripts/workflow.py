"""Local workflow v2. Replay checked events, never trust a mutable stage flag."""
import hashlib
import json
import math
import os
import re
import uuid
import wave
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from library import local, transfer

SOURCE = "01_audio/source.wav"
VOICE = "02_stems/reference.wav"
BACKING = "02_stems/backing.wav"
OFFICIAL = "02_stems/official.wav"
MODEL = "UVR-MDX-NET-Inst_HQ_3.onnx"
HQ3 = "317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc"
MDX = "mdx.py/HQ3"
MIXER = "cover.py/ffmpeg"
STEPS = {
    "CONVERTED": ["separate"],
    "STEMS_READY": ["preview stems"],
    "STEMS_REJECTED": ["prepare new batch"],
    "STEMS_APPROVED": ["native"],
    "NATIVE_READY": ["preview score"],
    "CANDIDATE_READY": ["preview score"],
    "SCORE_REJECTED": ["native", "revise", "request transcription"],
    "SCORE_APPROVED": ["lyrics", "native", "request lyrics"],
    "BASE_VERIFIED": ["tune freely", "render", "native", "request tuning", "lyrics"],
    "RENDERED": ["request mix", "render", "native", "lyrics"],
    "MIXED": ["preview final", "render", "request mix", "native", "lyrics"],
    "FINAL_APPROVED": ["release", "render", "native", "lyrics"],
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(local(path).read_text(encoding="utf-8-sig").rstrip("\0"))


def digest(path):
    h = hashlib.sha256()
    with local(path).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def create(path, data):
    with local(path).open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())


def required(data, *keys):
    for key in keys:
        check(isinstance(data.get(key), str) and data[key].strip(), f"Missing {key}")


def inside(root, name):
    p = Path(name)
    check(not p.anchor and ".." not in p.parts and ":" not in str(p), "Expected local relative path")
    return local(root / p)


def audio_info(path):
    """Validate PCM and fingerprint samples separately from WAV metadata."""
    h = hashlib.sha256()
    audible = False
    with wave.open(str(local(path)), "rb") as f:
        check(f.getsampwidth() in (2, 3, 4) and f.getnchannels() in (1, 2), "Expected PCM WAV")
        n = f.getnframes()
        size = 0
        while block := f.readframes(65536):
            size += len(block)
            audible |= bool(block.strip(b"\0"))
            h.update(block)
        check(audible and size == n * f.getnchannels() * f.getsampwidth(), f"Silent/truncated WAV: {path}")
        return n / f.getframerate(), h.hexdigest()


def validate_job(job, work):
    job = local(job.absolute())
    check(job.parent.parent == work and job.parent.name != "_runs"
          and re.fullmatch(r"v\d{3,}", job.name), "Expected work/<song>/vNNN")
    return job


def initialize(job, original, audio_track=0):
    ledger = local(job / ".workflow")
    ledger.mkdir()
    meta = dict(schema=2, id=uuid.uuid4().hex, song=job.parent.name, batch=job.name,
                original=original.relative_to(job.parent / "00_original").as_posix(),
                original_sha256=digest(original), source_sha256=digest(job / SOURCE),
                audio_track=audio_track)
    create(job / "job.json", meta)
    create(ledger / "manifest.json", meta)


class Flow:
    def __init__(self, job, work):
        self.job = validate_job(job, work)
        self.folder = local(self.job / ".workflow")
        check(self.folder.is_dir(), "LEGACY_OR_UNMANAGED: read only. Prepare a new batch.")
        meta = read(self.folder / "manifest.json")
        check(meta == read(self.job / "job.json") and meta["schema"] == 2 and "stage" not in meta
              and (meta["song"], meta["batch"]) == (job.parent.name, job.name), "Invalid job identity")
        original = inside(job.parent / "00_original", meta["original"])
        check(digest(original) == meta["original_sha256"] and digest(job / SOURCE) == meta["source_sha256"],
              "Source changed. Restore the exact input or prepare a new batch.")
        self.head = digest(self.folder / "manifest.json")
        self.seq = 0
        self.state = "CONVERTED"
        self.request = self.review = self.grant = None
        self.score = self.base = self.render = self.mix = self.accepted = None
        self.diagnostics = set()
        self.score_revision = None
        self.original_hash = meta["original_sha256"]
        self.audio_track = meta.get("audio_track", 0)
        self.official = None
        self.backing = BACKING
        self.samples = {audio_info(job / SOURCE)[1]}
        for path in sorted(self.folder.glob("*.event.json")):
            event = read(path)
            check(path.name == self.filename() and event["previous"] == self.head,
                  "Broken workflow history")
            self.apply(event["kind"], event["data"])
            self.head = digest(path)
            self.seq += 1

    def filename(self):
        return f"{self.seq+1:08d}.event.json"

    def file(self, name, folder, suffix=None):
        p = inside(self.job, name)
        check(p.is_relative_to(self.job / folder) and p.is_file() and p.stat().st_size
              and (not suffix or p.suffix.lower() == suffix), f"Invalid {folder} evidence: {name}")
        return p

    def proof(self, name, folder, suffix=None):
        path = self.file(name, folder, suffix)
        return {"path": path.relative_to(self.job).as_posix(), "sha256": digest(path)}

    def verify(self, proof, folder, suffix=None):
        check(proof == self.proof(proof["path"], folder, suffix), f"Changed evidence: {proof['path']}")
        return self.job / proof["path"]

    def project(self, proof):
        data = read(self.verify(proof, "04_sv2", ".svp"))
        tracks = data["tracks"]
        groups = data.get("library", []) + [t.get("mainGroup", {}) for t in tracks]
        check(tracks and any(g.get("notes") for g in groups), "Empty SVP")

    def stem_tracks(self):
        return [SOURCE, VOICE, BACKING] + ([OFFICIAL] if self.official else [])

    def status(self):
        actions = STEPS[self.state].copy()
        if self.state == "STEMS_READY" and not self.official:
            actions.append("official")
        # Earlier v2 jobs could be paused on an unnecessary HQ3 request.
        pending = self.request
        if pending and pending["step"] == "separation":
            pending = None
        if self.review or pending:
            actions = ["decide"]
            if self.review and self.review["target"] != "final":
                actions.append("preview " + self.review["target"])
        elif self.grant:
            actions = [{"separation":"separate", "transcription":"alternative",
                        "mix":"mix", "lyrics":"lyrics", "tuning":"render"}[self.grant["step"]], "cancel"]
        return dict(job=str(self.job), schema=2, stage=self.state, revision=self.head,
                    waiting=pending or self.review, authorized=self.grant, next=actions,
                    default_separator=MDX,
                    transcription_guidance=(
                        "L2.1 research mature community tools and compare with GAME. "
                        "L2.2 GAME is the baseline, L2.3 SOME is a backup. "
                        "Record --research and --game-comparison before requesting approval. "
                        "See docs/agents/PIPELINE.md"
                        if "request transcription" in actions else None),
                    sv2_allowed=self.state not in ("CONVERTED", "STEMS_READY", "STEMS_REJECTED"),
                    audio_track=self.audio_track, official=self.official, backing=self.backing,
                    score=self.score, score_revision=self.score_revision,
                    base=self.base, render=self.render, mix=self.mix, accepted=self.accepted)

    def append(self, kind, **data):
        # Require selection evidence on new requests without invalidating old event chains.
        if kind == "request" and data.get("step") == "transcription":
            self.allowed("request transcription")
            required(data, "research", "game_comparison")
        self.apply(kind, data)
        event = dict(previous=self.head, timestamp=datetime.now(timezone.utc).isoformat(),
                     kind=kind, data=data)
        path = self.folder / self.filename()
        temp = self.folder / (uuid.uuid4().hex + ".tmp")
        create(temp, event)
        try:
            os.link(temp, path)  # publish a complete record exclusively
        finally:
            temp.unlink()
        self.seq += 1
        self.head = digest(path)
        return self.status()

    def allowed(self, action):
        check(action in self.status()["next"], f"Blocked {action}. Next: {self.status()['next']}")

    def require_tool(self, step, tool):
        check(self.grant and self.grant["step"] == step and self.grant["tool"] == tool,
              f"Explicit per-job approval required for {step} / {tool}")

    def check_mix_scope(self, version, label, gain):
        self.require_tool("mix", MIXER)
        check((version, label, gain) == tuple(self.grant[k] for k in ("version", "label", "gain")),
              "Mix parameters differ from the approved request")

    def apply(self, kind, d):
        if kind == "request":
            if d["step"] == "separation":
                self.allowed("separate")  # replay legacy HQ3 requests only
            else:
                self.allowed("request " + d["step"])
            required(d, "tool", "reason", "scope", "license")
            step = d["step"]
            if step in ("separation", "mix"):
                check(d["tool"] == (MDX if step == "separation" else MIXER), "Unsupported adapter")
            if step == "transcription":
                check(d["level"] == "open-source", "Only reviewed open-source fallback supported")
            if step == "mix" or step == "separation":
                check(d["level"] == "custom", "Repository implementation requires custom approval")
            if step == "mix":
                required(d, "version", "label")
                check(math.isfinite(d["gain"]), "Invalid requested gain")
            self.request = d
            return
        if kind == "decide":
            if not (self.request and self.request["step"] == "separation"):
                self.allowed("decide")
            required(d, "reply")
            check(d["revision"] == self.head and d["answer"] in ("approve", "reject"), "Stale decision")
            yes = d["answer"] == "approve"
            if d.get("use_official"):
                check(yes and self.review and self.review["target"] == "stems" and self.official,
                      "Official backing requires a reviewed stems comparison and explicit selection")
                self.backing = OFFICIAL
            if self.request:
                self.grant = self.request if yes else None
                self.request = None
            else:
                target = self.review["target"]
                self.state = {"stems": ("STEMS_REJECTED", "STEMS_APPROVED"),
                              "score": ("SCORE_REJECTED", "SCORE_APPROVED"),
                              "final": ("MIXED", "FINAL_APPROVED")}[target][yes]
                if target == "final" and yes:
                    self.accepted = self.mix
                self.review = None
            return
        if kind == "cancel":
            self.allowed("cancel")
            self.grant = None
            return
        if kind == "preview":
            self.allowed("preview " + d["target"])
            target = d["target"]
            required(d, "checks", "listened")
            if target != "final":
                path = self.verify(d["compare"], "03_analysis", ".wav")
                tracks = self.stem_tracks() if target == "stems" else [VOICE, self.score["dry"]["path"]]
                check(d["tracks"] == tracks and 0 <= d["start"] < d["end"] <= audio_info(self.job / SOURCE)[0] + .001,
                      "Invalid audition interval")
                check(abs(audio_info(path)[0] - len(tracks)*(d["end"]-d["start"])) < .02,
                      "Incomplete comparison")
                check(d["players"] == [d["compare"]["path"], *tracks[1:]], "Unexpected playback list")
            else:
                check(d["master"] == self.mix["files"][0], "Wrong mix")
                check(d["players"] == [d["master"]["path"]], "Wrong final player")
            self.review = d
            return
        self.allowed(kind)
        if kind == "separate":
            self.request = None
            check(d["model"] == MODEL and d["sha256"] == HQ3 and 0 < d["gain"] <= 1, "Unexpected separation")
            for name in (VOICE, BACKING):
                check(d[name]["path"] == name, "Wrong stem")
                seconds, pcm = audio_info(self.verify(d[name], "02_stems", ".wav"))
                check(seconds == audio_info(self.job / SOURCE)[0] and pcm not in self.samples,
                      "Identical or misaligned stem")
                self.samples.add(pcm)
            self.state = "STEMS_READY"
        elif kind == "official":
            required(d, "origin", "alignment")
            src = inside(self.job.parent / "00_original", d["original"])
            check(digest(src) == d["sha256"] != self.original_hash and d["audio"]["path"] == OFFICIAL,
                  "Official source changed or identical to song")
            seconds, pcm = audio_info(self.verify(d["audio"], "02_stems", ".wav"))
            check(abs(seconds - audio_info(self.job / SOURCE)[0]) <= .1 and pcm not in self.samples,
                  "Check official backing alignment and identity")
            self.samples.add(pcm)
            self.official = d
        elif kind in ("native", "alternative", "revise"):
            if kind == "alternative":
                self.require_tool("transcription", d["method"])
            elif kind == "revise":
                check(d["method"] == "SV2 correction" and d["parent"] == self.score["project"]
                      and d["project"] != d["parent"], "Save corrections as a new project")
            else:
                check(d["method"] == "SV2 Voice-to-MIDI", "Native snapshot required")
            check(d["dry"]["sha256"] != self.original_hash, "Original used as diagnostic")
            self.project(d["project"])
            required(d, "settings")
            _, pcm = audio_info(self.verify(d["dry"], "05_render", ".wav"))
            check(pcm not in self.samples, "Input used as diagnostic")
            self.diagnostics.add(pcm)
            self.score = d
            self.score_revision = self.head
            self.base = self.render = self.mix = None
            self.state = "NATIVE_READY" if kind == "native" else "CANDIDATE_READY"
        elif kind == "lyrics":
            self.project(d["project"])
            report = read(self.verify(d["report"], "03_analysis", ".json"))
            check(report.get("score_revision") == self.score_revision
                  and report["score"] == self.score["project"]["sha256"]
                  and report["corrected"] == d["project"]["sha256"], "Stale lyric report")
            required(report, "source", "listened", "repeats", "tail", "pitch", "rhythm")
            check(isinstance(report["lines"], list) and report["lines"], "No reviewed lines")
            for row in report["lines"]:
                required(row, "time", "notes", "recognized", "actual", "correction", "readback", "phonemes")
                check(row["confirmed"] is True, "Unresolved lyrics")
            self.base = d
            self.render = self.mix = None
            self.state = "BASE_VERIFIED"
        elif kind == "render":
            self.project(d["project"])
            required(d, "singer", "reopened", "solo", "zero", "lyrics")
            _, pcm = audio_info(self.verify(d["dry"], "05_render", ".wav"))
            check(d["dry"]["sha256"] != self.original_hash and pcm not in self.samples | self.diagnostics,
                  "Source, stem or diagnostic used as lead")
            self.render = d
            self.mix = None
            self.state = "RENDERED"
        elif kind == "mix":
            self.check_mix_scope(d["version"], d["label"], d["gain_db"])
            check(d["lead"] == self.render["dry"] and math.isfinite(d["gain_db"]), "Wrong lead")
            check(len(d["files"]) == 3, "Incomplete mix")
            for proof, ext in zip(d["files"], (".wav", ".flac", ".mp3")):
                path = self.verify(proof, "06_mix", ext)
                check(path.with_suffix(".wav") == self.job / d["files"][0]["path"], "Inconsistent mix")
            record = self.verify(d["record"], "06_mix", ".json")
            check(read(record) == {k:v for k,v in d.items() if k != "record"}
                  and d["backing"] == self.proof(self.backing, "02_stems")
                  and d["project"] == self.render["project"], "Inconsistent mix provenance")
            self.mix = d
            self.state = "MIXED"
        else:
            raise ValueError("Unsupported transition")
        self.grant = None


@contextmanager
def transaction(job, work):
    folder = local(validate_job(job, work) / ".workflow")
    check(folder.is_dir(), "Unmanaged job. Inspect only.")
    lock = local(folder / "busy")
    lock.mkdir()
    try:
        yield Flow(job, work)
    finally:
        lock.rmdir()


def release(job, work, artwork=None):
    with transaction(job, work) as flow:
        flow.allowed("release")
        pairs = []
        master = None
        for proof in flow.accepted["files"]:
            src = flow.verify(proof, "06_mix")
            dst = local(job / "07_final" / src.name)
            pairs.extend([(src, dst), (src, job.parent / src.name)])
            if master is None:
                master = dst
        if artwork:
            image = flow.file(artwork, "08_artwork")
            check(image.suffix.lower() in {".jpg", ".png", ".jpeg", ".webp"}, "Invalid artwork")
            pairs.append((image, job.parent / master.with_suffix(image.suffix.lower()).name))
        return dict(files=transfer(pairs), approved=master.relative_to(job).as_posix())


def guard_experiment(script, args):
    """Optional song-specific writers require a scoped grant before loading dependencies."""
    check(args, "Missing job or project")
    script = script.resolve()
    root = script.parents[2]
    step = script.parent.name
    src = local(Path(args[0]).absolute())
    job = src.parent.parent if src.suffix.lower() == ".svp" else src
    flow = Flow(job, root / "work")
    flow.require_tool(step, script.name)
    check(flow.grant["level"] == "custom", "Custom script authorization required")
    if step == "lyrics":
        check(len(args) == 3 and src == job / flow.score["project"]["path"],
              "Expected the current score snapshot")
        dst = local(Path(args[2]).absolute())
        check(dst.parent == job / "04_sv2" and dst.suffix.lower() == ".svp" and not dst.exists(),
              "Save a new SVP in 04_sv2")
        check(not (job / "03_analysis/ja_review.json").exists(), "Existing review must be preserved")
