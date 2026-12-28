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

from library import local, transfer, publish_new, version
from svp import inspect_main, sung_text

SOURCE = "01_audio/source.wav"
VOICE = "02_stems/reference.wav"
BACKING = "02_stems/backing.wav"
OFFICIAL = "02_stems/official.wav"
MODEL = "UVR-MDX-NET-Inst_HQ_3.onnx"
HQ3 = "317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc"
MDX = "mdx.py/HQ3"
MIXER = "cover.py/ffmpeg"
PROJECT_GUIDANCE = (
    "SV2 主工程必须保留可编辑歌姬音符轨和从零点播放的选定伴奏，参考人声静音。"
    "加伴奏、实时试听、交付 SVP 都不需要 render 或 mix。禁止用干声回灌替换演唱轨。"
    "校词后另存调教版用 select-project 切换，旧音频失效。render 登记独唱，native-mix 登记 SV2 原生同播，mix 仅供获准的外部混音。"
)
STEPS = {
    "CONVERTED": ["separate"],
    "STEMS_READY": ["preview stems"],
    "STEMS_REJECTED": ["prepare new batch"],
    "STEMS_APPROVED": ["native"],
    "NATIVE_READY": ["preview score"],
    "CANDIDATE_READY": ["preview score"],
    "SCORE_REJECTED": ["native", "revise", "request transcription"],
    "SCORE_APPROVED": ["lyrics", "native", "request lyrics"],
    "BASE_VERIFIED": ["tune freely", "native-mix", "render", "native", "request tuning", "lyrics"],
    "RENDERED": ["native-mix", "request mix", "render", "native", "lyrics"],
    "MIXED": ["preview final", "native-mix", "render", "request mix", "native", "lyrics"],
    "FINAL_APPROVED": ["release", "native-mix", "render", "native", "lyrics"],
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
        self.main_project = self.project_issue = self.selected = None
        self.render_paths = set()
        self.renders = {}
        self.mixed_paths = set()
        self.master_samples = {}
        self.final_rejected = False
        self.retired = set()
        self._archived = {}
        self.batch_id = meta["id"]
        self.diagnostics = set()
        self.score_revision = None
        self.project_revision = None
        self.original_hash = meta["original_sha256"]
        self.audio_track = meta.get("audio_track", 0)
        self.official = None
        self.backing = BACKING
        duration, pcm = audio_info(job / SOURCE)
        self.samples = {pcm}
        self.durations = {SOURCE: duration}
        self._replaying = True
        history = []
        previous = self.head
        for seq, path in enumerate(sorted(self.folder.glob("*.event.json")), 1):
            event = read(path)
            check(path.name == f"{seq:08d}.event.json" and event["previous"] == previous,
                  "Broken workflow history")
            previous = digest(path)
            history.append((event, previous))
            if event["kind"] == "retire-renders":
                for item in self.retirement_items(event["data"], event["previous"]):
                    check(item["path"] not in self._archived, "Duplicate retirement")
                    self._archived[item["path"]] = item
        for event, revision in history:
            self.apply(event["kind"], event["data"])
            self.head = revision
            self.seq += 1
        self._replaying = False

    def retirement_items(self, data, previous):
        """Only a ledger-linked, hash-checked plan can account for a missing old render."""
        required(data, "reply")
        plan = read(self.verify(data["plan"], "09_archive", ".json"))
        check(plan["schema"] == 1 and plan["revision"] == previous and plan["batch"] == self.batch_id
              and plan["options"]["retired"] is True, "Foreign or stale retirement")
        items = [item for item in plan["remove"] if item["reason"] == "retired-render"]
        check(items, "No retired renders")
        for item in items:
            path = inside(self.job, item["path"])
            check(path.is_relative_to(self.job / "05_render") and path.suffix.lower() == ".wav"
                  and re.fullmatch("[0-9a-f]{64}", item["pcm"]), "Invalid retired render")
        return items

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

    def inspect_project(self, proof):
        path = self.verify(proof, "04_sv2", ".svp")
        return inspect_main(read(path), path, self.job / self.backing)

    def lyrics_changed(self, proof):
        if not self.base:
            return None
        def text_of(project):
            return sung_text(read(self.verify(project, "04_sv2", ".svp")))
        return text_of(proof) != text_of(self.base["project"])

    def project(self, proof):
        # Old v2 snapshots may lack backing or contain stale absolute links after
        # migration. Keep history readable, without certifying them for new output.
        path = self.verify(proof, "04_sv2", ".svp")
        self.selected = proof  # Retain identity on replay even when a moved SVP needs relinking.
        data = read(path)
        try:
            inspect_main(data, path, self.job / self.backing)
        except ValueError as exc:
            if not self._replaying:
                raise
            self.main_project = None
            self.project_issue = dict(path=proof["path"], error=str(exc))
        else:
            self.main_project = proof
            self.project_issue = None

    def invalidate_audio(self):
        self.render = self.mix = self.accepted = None
        self.final_rejected = False

    def stem_tracks(self):
        return [SOURCE, VOICE, BACKING] + ([OFFICIAL] if self.official else [])

    def status(self):
        actions = STEPS[self.state].copy()
        if not self.render and "request mix" in actions:
            actions.remove("request mix")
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
        # A deliberate project switch supersedes pending tuning/mix work, but
        # cannot bypass score review or initial lyric verification.
        if self.base and not (self.review or pending):
            actions.append("select-project")
        if self.project_issue and not self._replaying:
            actions = [a for a in actions if a not in {
                "tune freely", "request tuning", "render", "native-mix", "request mix", "mix", "preview final", "release"
            }]
        sv2_allowed = self.state not in ("CONVERTED", "STEMS_READY", "STEMS_REJECTED")
        return dict(job=str(self.job), schema=2, stage=self.state, revision=self.head,
                    waiting=pending or self.review, authorized=self.grant, next=actions,
                    default_separator=MDX,
                    transcription_guidance=(
                        "L2.1 Vocal2Midi is the first fallback after native Voice-to-MIDI. "
                        "Request approval with --tool Vocal2Midi --research <version-and-source>. "
                        "If unsuitable, compare community options including SOME using --vocal2midi-comparison. "
                        "See docs/agents/PIPELINE.md"
                        if "request transcription" in actions else None),
                    sv2_allowed=sv2_allowed, main_project=self.main_project,
                    project_issue=self.project_issue,
                    project_guidance=PROJECT_GUIDANCE if sv2_allowed else None,
                    audio_track=self.audio_track, official=self.official, backing=self.backing,
                    score=self.score, score_revision=self.score_revision, project_revision=self.project_revision,
                    base=self.base, render=self.render, mix=self.mix, accepted=self.accepted,
                    retired_renders=sorted(self.retired))

    def append(self, kind, **data):
        if kind == "select-project" and (self.request or self.review):
            required(data, "reply")
            check(data.get("revision") == self.head, "Switch during a pending decision requires current --revision")
        # Require selection evidence on new requests without invalidating old event chains.
        if kind == "request" and data.get("step") == "transcription":
            self.allowed("request transcription")
            required(data, "tool", "research")
            if data["tool"].casefold() != "vocal2midi":
                required(data, "vocal2midi_comparison")
        self.apply(kind, data)
        event = dict(previous=self.head, timestamp=datetime.now(timezone.utc).isoformat(),
                     kind=kind, data=data)
        path = self.folder / self.filename()
        temp = self.folder / (uuid.uuid4().hex + ".tmp")
        create(temp, event)
        try:
            publish_new(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        self.seq += 1
        self.head = digest(path)
        return self.status()

    def allowed(self, action):
        if action == "select-project" and self.base:
            # Deliberately superseding a pending request requires a user redirect in append().
            return
        actions = self.status()["next"]
        if action not in actions:
            detail = self.project_issue["error"] if self.project_issue else ""
            raise ValueError(f"Blocked {action}. {detail} Next: {actions}")

    def require_tool(self, step, tool):
        check(self.grant and self.grant["step"] == step and self.grant["tool"] == tool,
              f"Explicit per-job approval required for {step} / {tool}")

    def check_mix_scope(self, version, label, gain):
        self.require_tool("mix", MIXER)
        check((version, label, gain) == tuple(self.grant[k] for k in ("version", "label", "gain")),
              "Mix parameters differ from the approved request")

    def check_native_mix(self, data):
        """Check an existing SV2 live export. Never run the external mixer here."""
        required(data, "reopened", "tracks", "zero")
        check(data["method"] == "SV2" and self.base and data["project"] == self.selected
              and data["backing"] == self.proof(self.backing, "02_stems")
              and data["lead"] == (self.render["dry"] if self.render else None),
              "Expected current editable main_project, selected backing and current solo if registered")
        check(len(data["files"]) == 1, "Expected one original SV2 master")
        master = data["files"][0]
        path = self.verify(master, "06_mix", ".wav")
        tags = {version(p) for p in (self.selected["path"], path, path.parent)}
        check(len(tags - {None}) <= 1, "Project and native master versions differ")
        seconds, pcm = audio_info(path)
        check(seconds + .1 >= self.durations[self.backing],
              "Use the full native export from zero, including the backing")
        check(master["sha256"] != self.original_hash and pcm not in self.samples | self.diagnostics
              and all(pcm != item[1] for item in self.renders.values()),
              "Source, stem, diagnostic or solo used as native mix")
        # A later solo export may retire this mix. Re-registering the exact same
        # take on the same project still requires a fresh preview and decision.
        origin = (self.selected, data["backing"], master)
        check(pcm not in self.master_samples or (not self.mix and self.master_samples[pcm] == origin),
              "Already registered or exported from a different mix or project")
        self.master_samples[pcm] = origin
        if self.render:
            self.mixed_paths.add(self.render["dry"]["path"])

    def apply(self, kind, d):
        if kind == "retire-renders":
            check(self.render and not (self.request or self.review or self.grant)
                  and (self._replaying or not self.project_issue),
                  "Retirement requires a current render and no pending action")
            for item in self.retirement_items(d, self.head):
                name = item["path"]
                check(name not in self.retired and name not in self.mixed_paths
                      and name != self.render["dry"]["path"]
                      and self.renders.get(name) == (item["sha256"], item["pcm"]),
                      "Only superseded, unmixed renders may be retired")
                self.retired.add(name)
            return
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
            if yes and not self._replaying and self.project_issue and (
                (self.review and self.review["target"] == "final")
                or (self.request and self.request["step"] in ("mix", "tuning"))
            ):
                raise ValueError(self.project_issue["error"])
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
                if target == "final":
                    self.final_rejected = not yes
                    self.accepted = self.mix if yes else None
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
                check(seconds == self.durations[SOURCE] and pcm not in self.samples,
                      "Identical or misaligned stem")
                self.samples.add(pcm)
                self.durations[name] = seconds
            self.state = "STEMS_READY"
        elif kind == "official":
            required(d, "origin", "alignment")
            src = inside(self.job.parent / "00_original", d["original"])
            check(digest(src) == d["sha256"] != self.original_hash and d["audio"]["path"] == OFFICIAL,
                  "Official source changed or identical to song")
            seconds, pcm = audio_info(self.verify(d["audio"], "02_stems", ".wav"))
            check(abs(seconds - self.durations[SOURCE]) <= .1 and pcm not in self.samples,
                  "Check official backing alignment and identity")
            self.samples.add(pcm)
            self.durations[OFFICIAL] = seconds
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
            self.project_revision = self.head
            self.base = None
            self.invalidate_audio()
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
            self.project_revision = self.head
            self.invalidate_audio()
            self.state = "BASE_VERIFIED"
        elif kind == "select-project":
            check(d["project"] != self.main_project, "Already the selected main project")
            if not self._replaying:
                self.inspect_project(d["project"])
                check(not self.lyrics_changed(d["project"]),
                      "Lyrics, phonemes or sung parts differ from the checked base. Review and register via lyrics.")
            self.project(d["project"])
            self.project_revision = self.head
            self.invalidate_audio()
            self.request = self.review = None
            self.state = "BASE_VERIFIED"
        elif kind == "render":
            if not self._replaying:
                check(d["project"] == self.main_project,
                      "Render from main_project. Use select-project first for a new tuned SVP.")
                check(Path(d["dry"]["path"]) not in self.render_paths,
                      "Already registered dry WAV. Export from the selected SVP to a new file.")
            self.project(d["project"])
            required(d, "singer", "reopened", "solo", "zero", "lyrics")
            name = d["dry"]["path"]
            item = self._archived.get(name) if self._replaying else None
            if item and not inside(self.job, name).exists():
                check(name not in self.retired and item["sha256"] == d["dry"]["sha256"],
                      "Retirement does not match render")
                pcm = item["pcm"]
            else:
                _, pcm = audio_info(self.verify(d["dry"], "05_render", ".wav"))
            check(d["dry"]["sha256"] != self.original_hash and pcm not in self.samples | self.diagnostics
                  and (self._replaying or pcm not in self.master_samples),
                  "Source, stem, diagnostic or master used as lead")
            self.renders[name] = (d["dry"]["sha256"], pcm)
            self.render_paths.add(Path(d["dry"]["path"]))
            self.invalidate_audio()
            self.render = d
            self.state = "RENDERED"
        elif kind == "native-mix":
            self.check_native_mix(d)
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
            self.mixed_paths.add(d["lead"]["path"])
            self.master_samples[audio_info(self.job / d["files"][0]["path"])[1]] = None
        else:
            raise ValueError("Unsupported transition")
        if kind in ("mix", "native-mix"):
            self.mix = d
            self.accepted = None
            self.final_rejected = False
            self.state = "MIXED"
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
        return dict(files=transfer(pairs), approved=master.relative_to(job).as_posix(),
                    main_project=flow.main_project)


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
        lrc = local(Path(args[1]).absolute())
        check((lrc.is_relative_to(job.parent / "00_original") or lrc.is_relative_to(job))
              and lrc.is_file(), "Use lyrics from this song's originals or the current batch")
        dst = local(Path(args[2]).absolute())
        check(dst.parent == job / "04_sv2" and dst.suffix.lower() == ".svp" and not dst.exists(),
              "Save a new SVP in 04_sv2")
        check(not (job / "03_analysis/ja_review.json").exists(), "Existing review must be preserved")
