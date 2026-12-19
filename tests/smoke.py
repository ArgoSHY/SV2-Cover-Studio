import json, os, subprocess, sys, tempfile
from pathlib import Path

def cli(*args):
    return json.loads(subprocess.check_output([sys.executable, Path(__file__).resolve().parents[1] / "cover.py", *args]))

with tempfile.TemporaryDirectory() as temp:
    files = [Path(temp)/name for name in ("song demo.mp3","v.wav","b.wav")]
    for path, freq in zip(files,(220,440,330)):
        subprocess.run([cli("doctor")["ffmpeg"],"-v","error","-f","lavfi","-i",f"sine=f={freq}:d=1",path],check=True)
    job = cli("prepare", files[0], "--vocal", files[1], "--backing", files[2])
    assert job["stage"] == "sv2"
    out = Path(cli("mix",job["job"],files[1])["output"])
    for ext in ("mp3","flac","wav"):
        assert (out / f"song demo_{out.name}.{ext}").stat().st_size > 1000
    assert out.name.startswith("V01_v_")
    take = cli("mix",job["job"],files[1],"--version","6b","--label","笑声改旋律")
    assert Path(take["output"]).name == "V06B_笑声改旋律"
    assert all(Path(p).is_file() for p in take["files"])
    assert Path(cli("mix",job["job"],files[1])["output"]).name.startswith("V07_")
    print("PASS",out)
