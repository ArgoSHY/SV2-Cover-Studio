# 第三方许可与致谢 · Third-party licenses and credits

感谢以下开发者、维护者和创作者。仓库仅发布本项目源代码、配置示例与文档。我们的 [MIT 许可](../LICENSE) 只覆盖原创部分。第三方软件、词典、模型、声库、歌曲、歌词及录音各自受其原有条款约束。

Thank you to the maintainers and creators below. This source-only snapshot includes no third-party runtimes, packages, model weights, dictionaries, recordings or voice databases. MIT covers this project's original material only. Check the actual release, bundled notices and media rights before redistribution.

## 核心与可选组件 · Core and optional components

| Project | License / terms | 用途 · Role |
| --- | --- | --- |
| [CPython](https://docs.python.org/3/license.html) | PSF License and bundled notices | 命令行 · runtime |
| [FFmpeg](https://ffmpeg.org/legal.html) | LGPL-2.1-or-later by default, GPL if enabled. Check `ffmpeg -buildconf` and avoid nonfree builds. | 转码、试听拼接、响度分析、获准的外部混音和视频编码 · media processing |
| [LAME](https://lame.sourceforge.io/) | LGPL, see installed build | MP3 via FFmpeg |
| [NumPy](https://numpy.org/doc/stable/license.html) | BSD-3-Clause, plus wheel notices | 信号处理 · arrays and FFT |
| [Pillow](https://github.com/python-pillow/Pillow/blob/main/LICENSE) | MIT-CMU, plus wheel notices | 可选歌词视频绘制 · offline video graphics |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) | MIT, plus third-party notices. Check the [DirectML](https://www.nuget.org/packages/Microsoft.AI.DirectML/) binary terms separately. | HQ3 用 CPU，Vocal2Midi 独立环境用 DirectML 包 · inference |
| [SudachiPy](https://github.com/WorksApplications/sudachi.rs) and [SudachiDict Core](https://github.com/WorksApplications/SudachiDict) | Apache-2.0, retain dictionary source notices when redistributing data | 日语读音 · Japanese reading candidates |
| [Node.js](https://github.com/nodejs/node/blob/main/LICENSE) | MIT and bundled licenses | 可选桥接 · external runtime |
| [SynthV Agent Bridge](https://github.com/SynthVCopilot/synthv-agent-bridge) 0.3.2 | Apache-2.0 | MCP 与 SV2 Lua 通信 · editor integration |
| [MCP TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk) 1.32.2 and [Zod](https://github.com/colinhacks/zod) | MIT for the inspected releases | MCP 客户端与校验 · bridge client and validation |
| [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator) 0.49.1 | MIT for upstream code | 可选 Kim 分离对比 · Mel-Band inference |
| [PyTorch](https://github.com/pytorch/pytorch/blob/v2.8.0/LICENSE) 2.8.0 and [TorchVision](https://github.com/pytorch/vision/blob/v0.23.0/LICENSE) 0.23.0 | BSD-style licenses and bundled notices. [NVIDIA CUDA](https://docs.nvidia.com/cuda/eula/) terms apply separately. | Kim 推理环境 · optional CUDA build |
| [Qt for Python / PySide6](https://doc.qt.io/qtforpython-6/licenses.html) | LGPL/GPL or commercial, depending on module and distribution. Check Qt WebEngine and Chromium notices. | Vocal2Midi 界面与可选试听页测试 · GUI and offline UI tests |

### 间接依赖 · Dependency notes

[MDX pins](../requirements/requirements-mdx.txt) and [Japanese pins](../requirements/requirements-ja.txt) record the base setup. NumPy 2.2.6 and ONNX Runtime 1.22.1 were used on Windows x64. The labels below refer to that environment only.

- MIT — [coloredlogs](https://pypi.org/project/coloredlogs/), [humanfriendly](https://pypi.org/project/humanfriendly/).
- Apache-2.0 — [FlatBuffers](https://github.com/google/flatbuffers).
- Apache-2.0 OR BSD-2-Clause — [packaging](https://github.com/pypa/packaging).
- BSD family — [mpmath](https://github.com/mpmath/mpmath), [SymPy](https://github.com/sympy/sympy), [pyreadline3](https://pypi.org/project/pyreadline3/) on Windows, [protobuf](https://github.com/protocolbuffers/protobuf) (BSD-3-Clause).

本机桥接项目的锁文件中声明了 MIT、ISC、Apache-2.0、BSD-2-Clause 和 BSD-3-Clause。升级后请复核上游锁文件及各包随附声明。<br>
The inspected bridge lockfile lists MIT, ISC, Apache-2.0, BSD-2-Clause and BSD-3-Clause. Recheck upstream lockfiles, LICENSE, NOTICE and bundled library notices when changing versions or packaging binaries.

可选环境分别见 [Kim 依赖](../requirements/requirements-melband-win.txt)、[Vocal2Midi 依赖](../requirements/requirements-vocal2midi-win.txt)和 `extra/player/requirements.txt`。清单记录安装范围，不包含全部二进制与数据许可。<br>
These are separate environments. Check the actual packages, bundled libraries, dictionaries and model releases for notices and redistribution terms.

## 人声分离 · Vocal separation

- 感谢 [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) 社区和 TRvlvr 提供的 [模型发布页](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) 与 [MDX 参数表](https://github.com/TRvlvr/application_data/blob/main/mdx_model_data/model_data.json)。本项目使用自己的本地推理脚本。UVR GUI 的 MIT 许可不自动适用于权重。<br>
  Thanks to the UVR community and TRvlvr for the release and model settings. The GUI's MIT license does not establish a license for the weights. No separate redistribution grant for HQ3 is assumed. Obtain the model independently and confirm permitted uses. SHA-256 identifies the expected file only.

  `UVR-MDX-NET-Inst_HQ_3.onnx`<br>
  `317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc`
- 默认使用 HQ3。可选[分离对比](agents/MELBAND.md)感谢 KimberleyJSN 的 [Mel-Band RoFormer 权重](https://huggingface.co/KimberleyJSN/melbandroformer)（模型卡标注 MIT）、Nomad Karaoke 的[推理代码和配置](https://github.com/nomadkaraoke/python-audio-separator/releases/tag/model-configs)及 TRvlvr 的[模型索引](https://github.com/TRvlvr/application_data/blob/main/filelists/download_checks.json)。Kim 专用环境排除了 Demucs 使用的 `diffq-fixed`。<br>
  HQ3 is the default. The optional Kim comparison uses a separately licensed checkpoint, configuration and model index. The Kim-only environment excludes `diffq-fixed`.

## 扒谱、识别与对齐 · Transcription, ASR and alignment

先用 SV2 原生 Voice-to-MIDI。[Vocal2Midi](agents/VOCAL2MIDI.md) 是需单独授权的首选开源备选。GAME 在此作为内部音符提取组件。感谢 Xiantaidu、OpenVPI 及各上游维护者。<br>
SV2 Voice-to-MIDI comes first. Vocal2Midi is the first optional fallback after user approval. The following credits distinguish source code from model files and data.

| 组件 · Component | 许可与适用范围 · License and scope |
| --- | --- |
| [Xiantaidu/Vocal2Midi](https://github.com/Xiantaidu/Vocal2Midi/tree/1f12dd11d0e55cf37d50b5513b134d759aa50d29) | Apache-2.0. See [NOTICE](https://github.com/Xiantaidu/Vocal2Midi/blob/1f12dd11d0e55cf37d50b5513b134d759aa50d29/NOTICE) and [acknowledgements](https://github.com/Xiantaidu/Vocal2Midi/blob/1f12dd11d0e55cf37d50b5513b134d759aa50d29/ACKNOWLEDGEMENTS.md) for embedded components including LyricFA, FunASR and Fluent UI icons. Its [bundled FFmpeg](https://github.com/Xiantaidu/Vocal2Midi/tree/1f12dd11d0e55cf37d50b5513b134d759aa50d29/third_party/ffmpeg) is a separate LGPL-2.1-or-later build. |
| [GAME](https://github.com/openvpi/GAME) · 音符提取 | MIT code. **[GAME 1.0 model files](https://github.com/openvpi/GAME/releases/tag/v1.0.0) — CC BY-NC-SA 4.0**. Check the [game.cpp v0.2.0 runtime and converted assets](https://github.com/KakaruHayate/game.cpp/releases/tag/v0.2.0) separately. |
| [TiFA](https://github.com/openvpi/TIFA) · 强制对齐 | MIT code. **[TiFA 1.0 model files](https://github.com/openvpi/TIFA/releases/tag/v1.0.0) — CC BY-NC-SA 4.0**. Upstream expressly distinguishes model files from data processed through them. [ONNX exporter](https://github.com/Xiantaidu/TIFA/tree/32a0a13aebce580844ad1dc281ea11ef1be94f14). |
| [kashi-g2p v1.1.0](https://github.com/Xiantaidu/kashi-g2p/releases/tag/v1.1.0) · 日语读音 | Apache-2.0 code and weights. **[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) lexicon** (`lexicon.txz`). Retain the bundled credits for JMdict/KANJIDIC2, UniDic and other dictionary sources. |
| [RomajiASR](https://github.com/Xiantaidu/RomajiASR), [PinyinASR](https://github.com/Xiantaidu/PinyinASR), [HubertFA](https://github.com/wolfgitpr/HubertFA) · 识别与对齐 | Apache-2.0 repositories. Check release assets independently, including the separate [RMVPE pitch model](https://huggingface.co/lj1995/VoiceConversionWebUI/blob/main/rmvpe.onnx). |
| [Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) · 可选识别 | Apache-2.0 original model. See the [ONNX/GGUF conversion](https://huggingface.co/xian-taidu/Qwen3-ASR-1.7B-DML/tree/ba77390c544ce36b6736d95a1c25adcf4651566c) and [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT) decoder notices separately. |

**商用前请核对模型许可。** GAME 和 TiFA 上述权重标注[署名－非商业性使用－相同方式共享 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。kashi-g2p 词典另按署名－相同方式共享 4.0 提供。使用转换版、商用或再分发前，逐项核对实际资产及授权范围。<br>
The noncommercial condition above concerns the identified model files. Do not infer permission for commercial use or redistribution from a code license, file conversion or workflow approval.

## 编辑器、封面与视频 · Editor, artwork and video

- [歌词视频](../extra/player/README.md)使用 NumPy、Pillow 和外部 FFmpeg 的 `libx264`、AAC 编码器。启用 [libx264 的 FFmpeg 构建](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md)适用 GPL。另行核对系统字体、译词、[封面参考](../extra/artwork/README.md)及背景图的使用许可。<br>
  The optional lyric-video renderer uses a GPL-enabled FFmpeg build with libx264. Check font, translation, artwork and background-image rights separately.
- [Synthesizer V Studio 2 Pro](https://sv2.docs.dreamtonics.com/) 与 HALO AI 2 是独立授权的商业产品。本项目不提供激活、软件或声库。请另行确认声库使用条款及作品发布权。<br>
  Dreamtonics software and the HALO AI 2 voice database require separate licenses. Check the applicable voice agreement and rights to the composition, lyrics and recording before releasing audio.
- Codex 与其他代理均为可选客户端，各自适用服务条款。<br>
  Agent clients are optional and subject to their own terms.

## 创作参考 · Further reading

感谢创作者分享经验。以下链接是调教思路参考，未打包文章、示例工程或音频。<br>
We learned from these public tutorials. No articles, demo projects or recordings are bundled.

- 十竜 — [气声与张力 · Breathiness](https://note.com/hiryukaoku/n/n81ad43416e35), [元音 · Vowels](https://note.com/hiryukaoku/n/nf7abd60519af)
- 中川和真 — [声乐 MIDI 与音素调整 · Vocal MIDI and phoneme editing](https://note.com/kazuma0877/n/n2fb96754ad91)
- Dreamtonics — [音符与吸气符号 · Notes and lyrics](https://sv2.docs.dreamtonics.com/ja/enter-notes), [RetakeList](https://resource.dreamtonics.com/scripting/RetakeList.html)
