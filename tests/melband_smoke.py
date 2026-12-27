"""Optional local integration check. Uses installed HQ3 and Kim on a synthetic signal."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cover


def run():
    ready = cover.doctor()
    for key in ("ffmpeg", "mdx_runtime", "hq3_model", "melband_files"):
        if not ready[key]:
            raise SystemExit(f"Missing {key}. Install offline assets first.")
    with tempfile.TemporaryDirectory(dir=cover.ROOT / ".local/mel") as tmp:
        cover.WORK = Path(tmp) / "work"
        song = cover.WORK / "0001_合成 test/00_original/test.wav"
        song.parent.mkdir(parents=True)
        signal = "aevalsrc=0.2*sin(2*PI*220*t+5*sin(30*t))+0.1*sin(2*PI*880*t):s=44100:d=14"
        cover.audio(song, "-f", "lavfi", "-i", signal)
        job = Path(cover.prepare(song)["job"])

        def call(action, *args):
            return cover.dispatch(cover.parser().parse_args([action, str(job), *args]))

        before = call("separate")
        result = call("compare-mel", "--start", "1", "--seconds", "2",
                      "--revision", before["revision"], "--reply", "synthetic test only")
        assert result["trial"]["reply"] == "synthetic test only"
        assert before == call("next"), "Trial changed the managed job"
        assert abs(cover.wf.audio_info(Path(result["players"][0]))[0] - 10) < .001
        print(json.dumps(result["trial"]))


if __name__ == "__main__":
    run()
