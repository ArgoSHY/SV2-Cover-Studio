# SV2 Cover Studio

[English](README.en.md) · [代理约定](AGENTS.md) · [标准流程与命令](docs/agents/PIPELINE.md) · [许可与致谢](docs/THIRD_PARTY.md)

在本机从原曲建立 Synthesizer V Studio 2 Pro 工程，保留试听、选择和交付记录。支持 Python 3.10+，Windows x64 为主要测试环境。无需 Codex API。SV2、声库、模型和私人素材需单独准备。

**原曲 → 人声分离 → 用户试听确认 → SV2 原生 Voice-to-MIDI → 用户试听确认 → 校词和基础校正 → 自由调教 → 干声检查 → 混音 → 用户验收 → 本地归档**

即使有官方伴奏，也先分离原唱。分离确认前不要为这首歌打开 SV2。旧谱只能在保存原生快照后用来比较。没有 LRC、日语插件或参考工程也可以完成流程。

## 首次使用

在仓库根目录运行。安装带 libmp3lame 的 FFmpeg 并加入 PATH，或设置 FFMPEG。若本机提供 `.local/run.cmd`，它可代替 `python cover.py`，测试与交接脚本仍用实际解释器。

```powershell
python cover.py doctor
python -m unittest discover -s tests
python tests/smoke.py
```

doctor 的 null 表示缺失。separator 是旧适配器，HQ3 查看 mdx_runtime 和 hq3_model。后者核对文件摘要。测试只使用临时合成数据，不检验真实分离效果、声库和编辑器。新设备见[快速启动](docs/agents/QUICKSTART.md)。

将有权使用的音频或 MV 放在 `work/demo/00_original/`。根目录有新素材时先执行 `python cover.py archive`，检查是否还有未归档的分轨、子目录和说明。归档后输入只读。

```powershell
python cover.py prepare work/demo/00_original/song.mp3
python cover.py next work/demo/v001
python cover.py separate work/demo/v001
```

本地 MP4、MKV、WebM、MOV 等 MV 可直接传入 prepare，默认提取第一条音轨，第二条用 --audio-track 1。Agent 可主动搜索并下载允许获取的同版 LRC、配套原曲和官方伴奏。官方伴奏可加入试听供选择。详见[素材准备与主动检索](docs/agents/PIPELINE.md#素材准备与主动检索)。下载由 Agent 操作，CLI 只读取本地文件。

将示例批次替换为 prepare 最后一行 JSON 的 job。prepare 只转码，每次新建批次。继续已有任务先看 [HANDOFF](docs/agents/HANDOFF.md) 和 next。工作流 v2 取消导入外部分轨直接放行、手填 stage 和任意干声混音。旧任务只读保留。

## 工具和交接

- [标准流程](docs/agents/PIPELINE.md)列出授权、试听、校词表和交付命令。用户必须明确确认当次结果。遇到不支持内嵌播放器的客户端，报告限制并等待实际试听。
- 默认分离工具为仓库 MDX 推理及 [UVR HQ3 权重](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models)。无需逐曲申请降级。separate 优先复用已有文件，缺少权重时从上游下载并核对 SHA-256，缺少运行依赖时通过当前 Python 的 pip 安装[固定依赖](requirements/requirements-mdx.txt)至 .local/pkgs。损坏的权重不会被覆盖。分离后仍须展示试听并等用户确认。禁止上传私人音频。
- 编辑器操作可由人、MCP 或桌面协助完成，见 [MCP](docs/agents/MCP.md)。CLI 检查文件和记录，无法替用户听音或控制外部程序。
- [调教建议](docs/agents/TUNING.md)、[混音复核](docs/agents/MIXING.md)、[日语专项与实验目录](docs/WORKFLOW.md)、[可选封面](extra/artwork/README.md)。仓库提供制作、调教、复核及封面四个技能。

## 开发

测试和 git status --short 通过后检查 git diff --cached --name-only。不要提交私人文件、模型、工程、个人配置或凭据。测试范围见[自审记录](docs/agents/AUDIT.md)。工作流的信任边界和恢复方式见[状态说明](docs/agents/STATE.md)。

原创代码采用 [MIT](LICENSE)。社区独立开发，与 Dreamtonics 无官方隶属关系。
