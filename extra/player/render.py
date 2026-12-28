"""Offline vinyl lyric video. Run from the repository root or with -m."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from extra.player.lyrics import load


RATE = 48000


def arguments():
    parser = argparse.ArgumentParser(description="将音频、封面和 LRC 渲染为黑胶歌词视频。")
    parser.add_argument("--audio", type=Path, required=True, help="本地音频")
    parser.add_argument("--cover", type=Path, required=True, help="唱片封面图")
    parser.add_argument("--lyrics", type=Path, required=True, help="UTF-8 单语或双语 LRC")
    parser.add_argument("--translation", type=Path, help="单独的同时间轴译文 LRC")
    parser.add_argument("--offset", type=int, default=0, help="歌词延时，毫秒；负数提前")
    parser.add_argument("--title", help="曲名，默认 LRC 的 ti 或音频文件名")
    parser.add_argument("--artist", help="艺人，默认 LRC 的 ar")
    parser.add_argument("--background", type=Path, help="背景图，省略时使用模糊封面")
    parser.add_argument("--blur", type=float, help="背景模糊半径，按 1080p 像素计")
    parser.add_argument("--mask-color", default="#081526", help="背景遮罩颜色 #RRGGBB")
    parser.add_argument("--mask-opacity", type=float, default=0.48, help="遮罩不透明度 0–1")
    parser.add_argument("--font", type=Path, help="主文字体文件")
    parser.add_argument("--translation-font", type=Path, help="译文字体文件")
    parser.add_argument("--period", type=float, default=28, help="唱片每圈秒数")
    parser.add_argument("--height", type=int, default=1080, choices=(720, 1080, 1440, 2160))
    parser.add_argument("--fps", type=int, default=30, choices=(24, 25, 30, 50, 60))
    parser.add_argument("--still", type=float, metavar="SECONDS", help="仅导出指定时刻的 PNG")
    parser.add_argument("--output", type=Path, required=True, help="新 MP4 文件，--still 时为 PNG")
    opts = parser.parse_args()
    if opts.blur is None:
        opts.blur = 0 if opts.background else 50
    for name, value, lo, hi in (("blur", opts.blur, 0, 200),
                                ("mask-opacity", opts.mask_opacity, 0, 1),
                                ("period", opts.period, 1, 3600)):
        if not lo <= value <= hi:
            parser.error(f"--{name} 应在 {lo}–{hi} 之间")
    if len(opts.mask_color) != 7 or not opts.mask_color.startswith("#") or any(
            c not in "0123456789abcdefABCDEF" for c in opts.mask_color[1:]):
        parser.error('请使用 --mask-color "#RRGGBB"')
    suffix = ".png" if opts.still is not None else ".mp4"
    if opts.output.suffix.lower() != suffix:
        parser.error(f"请指定 {suffix} 输出文件")
    if os.path.lexists(opts.output):
        parser.error(f"输出已存在，换一个文件名：{opts.output}")
    for path in (opts.audio, opts.cover, opts.background, opts.lyrics, opts.translation,
                 opts.font, opts.translation_font):
        if path and not path.is_file():
            parser.error(f"找不到输入文件 {path}")
    return opts


def media_input(path):
    return ["-protocol_whitelist", "file", "-format_whitelist",
            "wav,mp3,flac,ogg,mov,mp4,m4a,3gp,3g2,mj2,aac,aiff,asf",
            "-i", str(path.resolve())]


def analyze(ff, path):
    """Count decoded samples, keeping only one display level per 10 ms."""
    import numpy as np

    cmd = [*ff, *media_input(path), "-map", "0:a:0", "-ac", "1", "-ar", str(RATE),
           "-f", "f32le", "pipe:1"]
    count, levels = 0, []
    block = RATE // 100
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        while chunk := process.stdout.read(4 * RATE):
            pcm = np.frombuffer(chunk, dtype="<f4")
            count += len(pcm)
            pcm = np.pad(pcm, (0, -len(pcm) % block))
            levels.extend(np.sqrt(np.mean(pcm.reshape(-1, block) ** 2, axis=1)))
    if process.returncode or not count:
        raise ValueError("FFmpeg 无法完整读取音轨")
    return count, np.asarray(levels)


def encode(ff, cfg, scene, samples, out):
    w, h = scene.size
    frames = (samples * cfg.fps + RATE - 1) // RATE
    cmd = [*ff, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-framerate", str(cfg.fps), "-i", "pipe:0", *media_input(cfg.audio),
           "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1", "-map_chapters", "-1",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
           "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709",
           "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:a", "aac", "-ar", str(RATE), "-b:a", "256k", "-movflags", "+faststart", str(out)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
        try:
            for index in range(frames):
                process.stdin.write(scene.frame(index / cfg.fps).tobytes())
                if index % (cfg.fps * 5) == 0:
                    print(f"{index}/{frames} frames", file=sys.stderr, flush=True)
            process.stdin.close()
            if process.wait():
                raise ValueError("FFmpeg 编码失败，请检查 libx264 和 AAC 支持")
        except BaseException:
            process.kill()
            raise


def main():
    cfg = arguments()
    from extra.player.visuals import Scene

    exe = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not exe:
        raise ValueError("请设置 FFMPEG 或将 FFmpeg 加入 PATH")
    ff = [exe, "-nostdin", "-hide_banner", "-v", "error", "-xerror", "-n"]
    meta, lines = load(cfg.lyrics, cfg.translation, cfg.offset)
    cfg.title = cfg.title or meta.get("ti") or cfg.audio.stem
    cfg.artist = cfg.artist if cfg.artist is not None else meta.get("ar", "")
    samples, levels = analyze(ff, cfg.audio)
    duration = samples / RATE
    if cfg.still is not None and not 0 <= cfg.still < duration:
        raise ValueError(f"预览时刻必须在 0–{duration:g} 秒内")
    if not any(cue.text and cue.time < duration for cue in lines):
        raise ValueError("歌词时间超出了音频范围，请核对版本与偏移")
    scene = Scene(cfg, lines, duration, levels)
    dst = cfg.output.absolute()
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent, prefix=".player-") as folder:
        tmp = Path(folder) / dst.name
        if cfg.still is None:
            encode(ff, cfg, scene, samples, tmp)
        else:
            scene.frame(cfg.still).save(tmp)
        # Both operations fail if a competing render claimed the destination.
        if os.name == "nt":
            tmp.rename(dst)
        else:
            os.link(tmp, dst)
    print(dst)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ImportError) as error:
        sys.exit(f"player: {error}")
