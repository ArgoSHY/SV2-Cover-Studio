# SV2 Cover Studio

**简体中文** · [English](README.en.md) · [许可与致谢](docs/THIRD_PARTY.md) · [代理操作约定](AGENTS.md)

把一首歌从本地音频整理成可编辑的 **Synthesizer V Studio 2 Pro** 工程，再用歌姬干声和伴奏混音。每次制作都保留中间文件，方便回听、换歌手和比较不同唱法。

**首个公开版本 · Windows x64 实测 · 日语优先**<br>
已用 HALO AI 2 完成过一首日语歌曲的分离、校词、调教、重唱和混音。通用命令能完成音频准备、指定模型分离和基础混音。音符提取、选声库、保存和渲染仍需操作 SV2。V9 是单曲实验，暂未提供通用一键翻唱。

```text
音频 + 可选 LRC → 准备分轨 → SV2 Voice-to-MIDI → 校词与基础校正 → 选唱 → 精调 → 从零点导出人声 → 混音 → 验收
```

## 选择你的工作方式

| 使用者 | 怎么开始 | 编辑器由谁操作 |
| --- | --- | --- |
| **Codex** | 在仓库根目录打开项目，读 [AGENTS.md](AGENTS.md)，按下文检查环境。可选配项目级 MCP | 有 Computer Use 权限时可协助导入、保存和渲染。没有时按第三行交接 |
| **支持 Computer Use 的其他 Agent** | 使用同一套 CLI 和 JSON。按客户端要求配置 MCP，或使用 `node scripts/synthv/bridge.mjs` | 代理按实际窗口操作，写入前核对工程名，另存新版本 |
| **无 Computer Use 的 Agent 或纯终端用户** | CLI 准备音频并返回任务目录。MCP 可选，能连接时可读写部分工程数据 | 人工完成下文 3 个编辑器步骤，然后把导出的 WAV 路径交回 |

可直接给 Codex 的任务示例：

> 先读 README.md 和 AGENTS.md，运行 doctor。检查 work/demo/00_original 的歌曲和歌词，优先复用已有分轨。保存 job 路径，遇到需要 SV2 的步骤时说明当前工程、输入文件和下一步。不要覆盖工程、上传素材或自动发布。

核心脚本不需要 Codex 账号、模型 API 或云端服务。使用外部代理时，请自行确认其文件和音频访问设置。

## 第一次运行

在仓库根目录执行。准备 Python 3.10+、带 libmp3lame 的 FFmpeg，加入 PATH 或将 `FFMPEG` 指向可执行文件。编辑和合成需要自行安装、授权 SV2 Pro 和声库。

```powershell
python cover.py doctor
python tests/smoke.py
```

`ffmpeg` 应返回路径。`separator: null` 指可选的外部 CLI 缺失，不影响内置 MDX 流程。冒烟测试使用合成测试音，只检查文件和混音流程。

把自己有权使用的音频放进 `work/demo/00_original/`，歌词可放在同目录。以下两条路线**任选一条**。每次 `prepare` 都会新建版本。命令最后一行是 JSON，后续请把 `work/demo/v001` 换成实际返回的 `job`。

### A · 已有从同一零点开始的两条分轨

```powershell
python cover.py prepare work/demo/00_original/song.mp3 --vocal work/demo/00_original/vocal.wav --backing work/demo/00_original/backing.wav
```

### B · 只有完整歌曲

在独立环境安装 [分离依赖](requirements/requirements-mdx.txt)。从 [UVR 模型发布页](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) 自行核对使用条件并取得 `UVR-MDX-NET-Inst_HQ_3.onnx`，放在 `models/`。脚本会核对 SHA-256。权重不随仓库分发。

```powershell
python -m pip install --target .local/pkgs -r requirements/requirements-mdx.txt
python cover.py doctor
python cover.py prepare work/demo/00_original/song.mp3
python cover.py separate work/demo/v001
```

确认 `mdx_runtime` 和 `hq3_model` 均为 true。`converted` 仅完成转码。`sv2` 表示分轨已就绪。检查 `02_stems/` 中的伴奏和参考人声，后者可能含和声及分离残留。

### 编辑器交接与混音

基础校正后按[选唱与精调流程](docs/agents/TUNING.md)比较原唱法和按需生成的 AI 重唱，保存选定版本再精调。精调后仅针对具体问题局部重唱，重新导出并连听前句、目标句和后句，确认整段唱感连贯再采用。

1. 从零点导入 `02_stems/reference.wav` 和 `02_stems/backing.wav`。选歌手与语言，对参考人声使用 [Voice-to-MIDI](https://sv2.docs.dreamtonics.com/en/voice-to-midi)。
2. 保存识别快照。对照同版本歌词文件或原曲歌词逐句纠错，核实原唱中的重复和尾声，再校对音符、读音与延音，另存到 `04_sv2/`。见[校词流程](docs/agents/PIPELINE.md)、[英文调教](docs/agents/ENGLISH.md)和[日语校词与 MCP](docs/WORKFLOW.md)。
3. 静音参考人声和伴奏，只[导出](https://sv2.docs.dreamtonics.com/en/render)歌姬独唱，保留开头静音，从工程零点写入 `05_render/lead.wav`。

```powershell
python cover.py mix work/demo/v001 work/demo/v001/05_render/lead.wav --gain -2 --version V06B --label 笑声改旋律
```

`--gain` 为歌姬音量调整值，单位 dB。结果如 `06_mix/V06B_笑声改旋律/demo_V06B_笑声改旋律.mp3`，另含同名 WAV、FLAC 和来源记录 mix.json。v001 是任务批次，V06B 是第六轮 B 方案。指定已用版号会报错。兼容旧命令，缺省版号按已有 V 编号递增，缺省描述取干声文件名和增益。正式交付请显式填写两项。检查起唱、尾音、咬字、音量跳变和原唱残留。仅在验收后复制到 `07_final/`。

## 私人素材与版本

也可把歌曲与同名歌词放在项目根目录。运行 `python cover.py archive` 批量归档，或直接用 `prepare` 指定根目录歌曲自动归档该曲。按“歌手 - 歌名”提取歌名，保留原始文件名，逐字节核对后移入 `work/歌名/00_original/`。歌词支持 LRC、TXT、SRT 和 VTT。

确认完结并[登记验收](docs/agents/HANDOFF.md)后，单曲目录顶层会出现以「歌名_版号_改动」命名的成品音频和选定封面（若有）。已有验收记录可运行 `python cover.py release work/demo/v001` 补齐。遇到同名不同内容会停止，先另存旧副本再重试。文件仅留在本地。

```text
work/demo/
  00_original/           只读原曲、LRC、已有分轨
  v001/
    job.json             当前阶段与路径
    01_audio/            统一格式音频
    02_stems/            参考人声与伴奏
    03_analysis/         音高、校词、MIDI、乐句配置
    04_sv2/              工程快照与逐曲参数
    05_render/           从零点导出的分轨
    06_mix/              各版本试听稿
    07_final/            已验收成品
```

目录按需创建。外部输入会进入 `work/_runs/`。迁移时保留完整任务目录并重新检查素材链接。

## 目录导航

根目录保留 `cover.py` 作为入口。分离、分析、歌词、编辑器桥接、调教和混音分别放在 [scripts](scripts/) 下的 `separation/`、`analysis/`、`lyrics/`、`synthv/`、`tuning/` 和 `mixing/`。另见 [文档](docs/)、[依赖](requirements/)、[测试](tests/) 与 [可选扩展](extra/)。

## 参与开发

欢迎 fork。优先改进跨歌曲乐句识别、多语言发音和声库配置。提交前运行 `python tests/smoke.py`、`git status --short` 和 `git diff --cached --name-only`。不要提交歌曲、歌词、声库、工程、模型、个人配置或凭据。

原创代码采用 [MIT](LICENSE)。请阅读[第三方许可与致谢](docs/THIRD_PARTY.md)。本项目由社区独立开发，与 Dreamtonics 无官方隶属关系。

## 换电脑继续制作

从 [Codex 新机指南](docs/agents/QUICKSTART.md) 开始。仓库提供制作、调教、复核三个项目技能。用 [scripts/handoff.py](docs/agents/HANDOFF.md) 保存本地进度，跨设备时自行迁移私人歌曲目录。

## Extra · 封面

需要封面时调用 [$sv2-artwork](.agents/skills/sv2-artwork/SKILL.md)。[操作说明](extra/artwork/README.md)包含内嵌封面提取、官方立绘检索、角色核对与多版生成。联网检索和绘图由代理或用户完成，音频流程不受影响。
