"""Isolated offline audio-separator worker for the optional HQ3 comparison."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models" / "melband-kim"
MODEL = "vocals_mel_band_roformer.ckpt"
FILES = {
    MODEL: "87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e",
    "vocals_mel_band_roformer.yaml": "b958b29c8f7195f0d86bee6759a33980db675c4ecaf2fcaa80fa125828e6cd38",
}


def run(source, output):
    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise PermissionError("Mel-Band comparison requires cached local assets")
    sys.addaudithook(offline)
    for name, expected in FILES.items():
        with (MODELS / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected file: {name}")
    if not (MODELS / "download_checks.json").is_file():
        raise FileNotFoundError("Missing offline model index")
    os.environ["AUDIO_SEPARATOR_MODEL_DIR"] = str(MODELS)
    os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
    import torch
    from audio_separator.separator import Separator
    from importlib.metadata import version

    separator = Separator(model_file_dir=str(MODELS), output_dir=str(output),
                          use_soundfile=True, use_autocast=torch.cuda.is_available(),
                          normalization_threshold=1.0,
                          mdxc_params=dict(segment_size=256, override_model_segment_size=False,
                                           batch_size=1, overlap=2, pitch_shift=0))
    separator.load_model(model_filename=MODEL)
    separator.separate(str(source), custom_output_names={
        "Vocals": "reference", "Other": "backing", "Instrumental": "backing",
    })
    print(json.dumps(dict(model=MODEL, sha256=FILES[MODEL], package=version("audio-separator"),
                          overlap=2, batch_size=1, autocast=torch.cuda.is_available(),
                          torch=torch.__version__, device=str(separator.torch_device),
                          peak_mb=torch.cuda.max_memory_allocated() // 1048576 if torch.cuda.is_available() else 0)))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
