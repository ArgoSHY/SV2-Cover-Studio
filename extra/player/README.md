# 黑胶歌词视频 · Vinyl lyric video

在仓库根目录运行。只读取指定的本地文件，生成横屏 MP4 或单帧 PNG。无需打开编辑器、连接网络或调用模型。不会改动原音频、歌曲批次状态或已有输出。

## 安装一次

使用独立的 Python 3.10+ 环境和具备 libx264、AAC 编码器的 FFmpeg。FFmpeg 可由 `FFMPEG` 环境变量指定，也可放在 PATH 上。无需 ffprobe。

```powershell
python -m venv .local/player-env
$py = ".local/player-env/Scripts/python.exe"
& $py -m pip install -r extra/player/requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
$env:FFMPEG = "D:\Tools\ffmpeg.exe"   # 替换为本机路径，已加入 PATH 时省略
```

## 生成视频

封面工具和视频脚本共用本地素材库 `extra/references/<组名>/`。用 `--cover "extra/references/HALO/封面.png"` 或 `--background "extra/references/HALO/背景.png"` 指定实际文件名。脚本只读取选中的图片，不扫描素材库。素材由 Git 忽略，发布前请确认图片的使用权。

下面以 PowerShell 为例。将路径替换为自己的文件。有单独的背景图时画面保持清晰，省略 `--background` 时使用模糊后的封面。封面与背景均按比例居中裁切，建议封面主体靠中间。曲名、歌词、波形各自按遮罩后所在区域的亮度选用深色或浅色。明暗反差大的照片建议先预览，再调整遮罩。

```powershell
$py = ".local/player-env/Scripts/python.exe"
& $py extra/player/render.py --audio "mix.wav" --cover "cover.png" --lyrics "song.lrc" --output "song.mp4"
```

需要先确认取景和排版时，可以复用同一组参数预览第 12 秒，再输出整曲。

```powershell
$scene = @(
  "--audio", "mix.wav", "--cover", "cover.png", "--lyrics", "song.lrc",
  "--background", "coast.jpg", "--mask-color", "#061027", "--mask-opacity", "0.41",
  "--title", "海からの手紙", "--artist", "Letters from the Sea",
  "--period", "30", "--height", "1080", "--fps", "60"
)
& $py extra/player/render.py @scene --still 12 --output "preview.png"
& $py extra/player/render.py @scene --output "video.mp4"
```

| 参数 | 用法 |
| --- | --- |
| `--audio` | 本地音频，建议使用已完成混音的 WAV。也可使用 MP3、FLAC 或 M4A。读取第一条音轨，按实际解码样本计时。 |
| `--cover`、`--background` | 两张图片独立设置，可用 PNG、JPEG、WebP。 |
| `--mask-color`、`--mask-opacity` | 只给背景着色。默认 `"#081526"`、`0.48`。0 完全透明，1 完全不透明。PowerShell 中给颜色加引号。 |
| `--blur` | 背景模糊半径按 1080p 像素计，范围 0–200。独立背景默认 0，复用封面默认 50。 |
| `--period` | 每转一圈所用秒数，默认 28。 |
| `--title`、`--artist` | 默认从 LRC 的 `ti`、`ar` 读取。无曲名时显示音频文件名去掉扩展名，无艺人时留空。 |
| `--font`、`--translation-font` | 主文与译文字体文件。默认查找系统字体。日中混排可分别指定 `C:/Windows/Fonts/YuGothB.ttc` 和 `C:/Windows/Fonts/msyh.ttc`。缺字时换用覆盖对应语言的字体。 |
| `--height`、`--fps` | 16∶9 横屏，高度 720、1080、1440 或 2160，帧率 24、25、30、50 或 60。默认 1080p30。 |
| `--offset` | 歌词整体延时，单位为毫秒。歌词早了 0.2 秒可传 `--offset 200`，晚了则传 `--offset -200`。 |

## 歌词时间轴

用 UTF-8 LRC。每个时间戳一行即为单语。同一时间戳写两行，先原文后译文。另一种方式是通过 `--translation zh.lrc` 指定译文文件，按时间戳匹配，允许部分原句没有译文。多余或重复的译文会报错。以下为原创示例。

```text
[ti:海からの手紙]
[00:00.00]赤いリボンがほどけた
[00:00.00]风解开了我的红丝带
[00:02.50]君の町まで、あと何駅
[00:02.50]离你的小城，还有几站
[00:05.00]
```

- 毫秒、百分秒、多时间戳和 `[offset:毫秒]` 均可用。LRC 内的正 offset 表示提前，在命令行延时之前应用。
- 空时间行显示间奏圆点。长句自动换行。增强型 LRC 的词级时间标签会被移除，按整句切换。不自动翻译或识别人声。
- 输出 H.264 / AAC，画面帧数按音频时长向上取整。底部波形来自音频，仅影响画面。正式制作前请校对歌词时间及素材使用权。

## English

Run from the repository root. Install `extra/player/requirements.txt` in a dedicated Python environment and make FFmpeg with libx264 and AAC available via PATH or `FFMPEG`. The commands above render a new 16∶9 MP4 or preview a single PNG with `--still SECONDS`. Use UTF-8 LRC. A second line with the same timestamp supplies a translation, or pass a separate time-matched file via `--translation`. Positive `--offset` delays display in milliseconds. The optional background is center-cropped. `--mask-opacity 0` keeps it untinted and `1` replaces it with the mask color. No runtime downloads, external player, model or SV2 project access are needed.
