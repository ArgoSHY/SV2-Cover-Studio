# 第三方许可与致谢 · Third-party licenses and credits

感谢以下开发者、维护者和创作者。仓库仅发布本项目源代码、配置示例与文档。我们的 [MIT 许可](../LICENSE) 只覆盖原创部分。第三方软件、词典、模型、声库、歌曲、歌词及录音各自受其原有条款约束。

Thank you to the maintainers and creators below. This source-only snapshot includes no third-party runtimes, packages, model weights, dictionaries, recordings or voice databases. MIT covers this project's original material only. Check the actual release, bundled notices and media rights before redistribution.

## 核心与可选组件 · Core and optional components

| Project | License / terms | 用途 · Role |
| --- | --- | --- |
| [CPython](https://docs.python.org/3/license.html) | PSF License and bundled notices | 命令行 · runtime |
| [FFmpeg](https://ffmpeg.org/legal.html) | LGPL-2.1-or-later by default, GPL if enabled. Check `ffmpeg -buildconf` and avoid nonfree builds. | 转码、滤波、混音 · external audio tools |
| [LAME](https://lame.sourceforge.io/) | LGPL, see installed build | MP3 via FFmpeg |
| [NumPy](https://numpy.org/doc/stable/license.html) | BSD-3-Clause, plus wheel notices | 信号处理 · arrays and FFT |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) | MIT, plus third-party notices | CPU 推理 · inference |
| [SudachiPy](https://github.com/WorksApplications/sudachi.rs) and [SudachiDict Core](https://github.com/WorksApplications/SudachiDict) | Apache-2.0, retain dictionary source notices when redistributing data | 日语读音 · Japanese reading candidates |
| [Node.js](https://github.com/nodejs/node/blob/main/LICENSE) | MIT and bundled licenses | 可选桥接 · external runtime |
| [SynthV Agent Bridge](https://github.com/SynthVCopilot/synthv-agent-bridge) 0.3.2 | Apache-2.0 | MCP 与 SV2 Lua 通信 · editor integration |
| [MCP TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk) 1.32.2 and [Zod](https://github.com/colinhacks/zod) | MIT for the inspected releases | MCP 客户端与校验 · bridge client and validation |
| [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator) | MIT for upstream code, optional dependencies and models require separate review | 可选旧版接口 · legacy adapter only |

### 间接依赖 · Dependency notes

[MDX pins](../requirements/requirements-mdx.txt) and [Japanese pins](../requirements/requirements-ja.txt) record the local setup. NumPy 2.2.6 and ONNX Runtime 1.22.1 were used on Windows x64. For the Python dependency set, the following labels reflect the installed package metadata.

- MIT — [coloredlogs](https://pypi.org/project/coloredlogs/), [humanfriendly](https://pypi.org/project/humanfriendly/).
- Apache-2.0 — [FlatBuffers](https://github.com/google/flatbuffers).
- Apache-2.0 OR BSD-2-Clause — [packaging](https://github.com/pypa/packaging).
- BSD family — [mpmath](https://github.com/mpmath/mpmath), [SymPy](https://github.com/sympy/sympy), [pyreadline3](https://pypi.org/project/pyreadline3/) on Windows, [protobuf](https://github.com/protocolbuffers/protobuf) (BSD-3-Clause).

本机桥接项目的锁文件中声明了 MIT、ISC、Apache-2.0、BSD-2-Clause 和 BSD-3-Clause。升级后请复核上游锁文件及各包随附声明。<br>
The inspected bridge lockfile lists MIT, ISC, Apache-2.0, BSD-2-Clause and BSD-3-Clause. Recheck upstream lockfiles, LICENSE, NOTICE and bundled library notices when changing versions or packaging binaries.

## 分离模型与编辑器 · Model and editor

- 感谢 [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) 社区和 TRvlvr 提供的 [模型发布页](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) 与 [MDX 参数表](https://github.com/TRvlvr/application_data/blob/main/mdx_model_data/model_data.json)。本项目使用自己的本地推理脚本。UVR GUI 的 MIT 许可不自动适用于权重。<br>
  Thanks to the UVR community and TRvlvr for the release and model settings. The GUI's MIT license does not establish a license for the weights. No separate redistribution grant for HQ3 is assumed. Obtain the model independently and confirm permitted uses. SHA-256 identifies the expected file only.

  `UVR-MDX-NET-Inst_HQ_3.onnx`<br>
  `317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc`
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
