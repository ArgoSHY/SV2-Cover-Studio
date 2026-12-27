"""Optional offline test for the pinned Windows Vocal2Midi installation."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1] / ".local/vocal2midi/Vocal2Midi-main"
CASES = ("game", "pitch", "kashi", "romaji", "pinyin", "hfa", "tifa", "qwen", "gui")


def check(case, audio):
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    if case == "game":
        import mido
        import json
        output = audio.parent / "output"
        subprocess.run([
            sys.executable, "scripts/auto_lyric_cli.py", str(audio), "-o", str(output),
            "--device", "cpu", "--no-lyrics", "--pitch-curve", "--formats", "mid", "svp",
        ], check=True)
        midi = mido.MidiFile(output / "probe.mid")
        pitches = [m.note for m in midi if m.type == "note_on" and m.velocity]
        svp = json.loads((output / "probe.svp").read_bytes().rstrip(b"\0"))
        notes = svp["tracks"][0]["mainGroup"]["notes"]
        assert pitches and pitches == [n["pitch"] for n in notes]
    elif case == "gui":
        import app_fluent  # noqa: F401
    elif case == "pitch":
        import soundfile as sf
        from inference.API.rmvpe_api import RmvpeTranscriber
        result = RmvpeTranscriber("models/RMVPE", "cpu").infer(*sf.read(audio))
        assert result.voiced_mask.any()
    elif case == "kashi":
        import pyopenjtalk
        from inference.kashi_g2p_ja.g2p_onnx_runtime import G2POnnxRuntime
        assert pyopenjtalk.g2p("日本語")
        model = G2POnnxRuntime("models/kashi-g2p-onnx", prefer_dml=False)
        assert model.predict("日本語")["reading"]
    elif case in ("romaji", "pinyin"):
        from inference.API.asr_api import load_romaji_asr_model, load_pinyin_asr_model
        loader = load_romaji_asr_model if case == "romaji" else load_pinyin_asr_model
        model = loader(f"models/{case}ASR", "cpu")["model"]
        assert len(model.transcribe(str(audio))) == 1
    elif case == "hfa":
        from inference.API.hfa_api import load_hfa_model
        assert load_hfa_model("models/1218_hfa_model_new_dict", "cpu") is not None
    elif case == "tifa":
        import unidic
        import fugashi
        from inference.TiFA.runtime import load_tifa_model
        from inference.TiFA.aligner import run_tifa_fa
        dictionary = Path(unidic.DICDIR)
        for filename in ("sys.dic", "mecabrc"):
            if not (dictionary / filename).is_file():
                raise FileNotFoundError(dictionary / filename)
        assert fugashi.Tagger()("日本語")
        path = "models/tifa-1.0-onnx"
        model = load_tifa_model(path, "cpu")
        assert len(model.sessions) == 5
        chunks = audio.parent / "chunks"
        chunks.mkdir(exist_ok=True)
        (chunks / "chunk_0.wav").write_bytes(audio.read_bytes())
        (chunks / "chunk_0.txt").write_text("日本語", encoding="utf-8")
        predictions, display = run_tifa_fa(model, chunks, language="ja")
        assert predictions["chunk_0"][2] and display["chunk_0"]
    elif case == "qwen":
        from inference.qwen3asr_dml.runtime import Qwen3ASRDmlModel
        model = Qwen3ASRDmlModel.from_model_path(
            ROOT / "models/Qwen3-ASR-1.7B-dml", "cpu", max_decode_tokens=8, llama_backend="cpu"
        )
        try:
            assert model.transcribe(str(audio), language="ja") is not None
        finally:
            model.shutdown()
    else:
        raise ValueError(case)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    if sys.argv[1:2] == ["--child"]:
        check(sys.argv[2], Path(sys.argv[3]))
    else:
        import numpy as np
        import soundfile as sf
        with tempfile.TemporaryDirectory() as temp:
            wav = Path(temp) / "probe.wav"
            t = np.arange(44100 * 4) / 44100
            phase = 2 * np.pi * 220 * (t + .00055 * np.sin(31 * t))
            signal = sum(.25 / k * np.sin(k * phase) for k in range(1, 9))
            sf.write(wav, signal * np.minimum(1, 15 * np.minimum(t, 4 - t)), 44100)
            for name in sys.argv[1:] or CASES:
                subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                "--child", name, str(wav)], check=True, timeout=300)
                print(f"PASS {name}", flush=True)
