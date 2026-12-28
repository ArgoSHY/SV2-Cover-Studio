# SV2 Cover Studio

## 🚧 项目仍处于早期开发阶段

> **部分功能仍在完善中，暂不保证能稳定完成从原曲到成品的全部制作流程。**
>
> 欢迎试用！遇到问题或有改进建议，请通过 [GitHub Issues](https://github.com/ArgoSHY/SV2-Cover-Studio/issues) 告诉我们。

[English](README.en.md) · [代理约定](AGENTS.md) · [许可与致谢](docs/THIRD_PARTY.md)

在本机制作可编辑的 Synthesizer V Studio 2 Pro 翻唱工程。推荐使用 **Codex**。可直接说「生产模式，继续这首歌」或「开发模式，检查交接脚本」。未指定时按任务判断。

在仓库根目录使用 Python 3.10+ 运行命令，主要测试平台为 Windows x64。仓库脚本无需配置 Codex API 密钥。

## 开发

普通开发只需相关代码和测试。按影响选择检查，不依赖私人歌曲、SV2 或声库。隔离音频冒烟测试另需带 libmp3lame 的 FFmpeg，加入 PATH 或设置 FFMPEG。

```powershell
python -m unittest discover -s tests
python scripts/project_audit.py
python tests/smoke.py
```

[项目审计](docs/agents/AUDIT.md) · [知识维护](docs/agents/KNOWLEDGE.md) · [工作流状态](docs/agents/STATE.md)

## 生产

**歌曲制作必须使用支持 MCP 工具调用和原生听觉的多模态模型。** 开工前确认当前会话能调用 MCP，也能直接听取音频，判断音准、节奏、咬字和动态。语音转写、频谱和响度读数只能辅助判断。任一能力缺失时，说明限制并暂停制作。

`doctor` 只检查本地环境，无法验证上述两项能力。用户试听确认分离结果后，才为本曲打开 SV2 并检查[桥接连接](docs/agents/MCP.md)。

[首次配置](docs/agents/QUICKSTART.md)后按[标准流程](docs/agents/PIPELINE.md)分阶段制作。若有 `.local/run.cmd`，可代替 `python cover.py`。

**已有歌曲**用已知批次接手。确认 `waiting`、`project_issue` 与主工程，详见[交接](docs/agents/HANDOFF.md)。不要重复 prepare。

```powershell
python cover.py resume "work/0001_曲名/v001"
```

**新歌**使用正式曲名，目录自动编号。根目录原曲或 MV 如下归档。若需先建空目录，改用 `python cover.py new --title "曲名"`。路径以实际返回为准，每次 prepare 仅转码并新建批次。

```powershell
python cover.py doctor
python cover.py archive --song "song.mkv" --title "曲名"
python cover.py prepare "work/0001_曲名/00_original/song.mkv"
python cover.py separate "work/0001_曲名/v001"
```

按[分离试听流程](docs/agents/PIPELINE.md#1-分离与第一次用户试听)展示同一片段的原曲、人声和伴奏。原生扒谱后再次请用户试听确认，校词后自由调教。交付可编辑歌姬与伴奏同播的 SVP，音频按需导出。原生成品用 `native-mix` 登记。用 `resume` 分别查看[本地交付](docs/agents/HANDOFF.md#本地交付)、验收和归档。

可选的[黑胶歌词视频](extra/player/README.md)用本地音频、封面和单语或双语 LRC 离线生成 MP4，背景图和遮罩可调。

原创代码采用 [MIT](LICENSE)。社区独立开发，与 Dreamtonics 无官方隶属关系。
