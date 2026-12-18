# 新电脑的第一轮操作

从仓库根目录开始。读 [README](../../README.md)、[AGENTS](../../AGENTS.md)。用 `git status -sb` 确认分支与本地改动，未经要求不自动拉取或发布。先判断任务是继续制作、新歌还是仅检查环境。

1. 运行 `python cover.py doctor`。Python 3.10+，Windows 上若 python 指向商店占位符，试 `py -3.11` 或实际解释器路径。不要照搬旧机器的 .local 或修改其他应用的环境。
2. `ffmpeg` 需有效。运行 `python tests/smoke.py`，它用人工生成的音频验证格式与混音。只做已有分轨时可跳过 MDX。需要分离再按 README 配置依赖和自行取得的模型。依赖版本不可用时报告具体包，不静默降级。
3. 核实 SV2 Pro、可用声库、[MCP 状态](MCP.md)和桌面权限。其他带桌面的代理同样遵守交接点。没有桌面时交给用户操作，仍可继续校词、分析与混音。
4. Git 不带歌曲和工程。若有 work 目录，先看[私人进度](HANDOFF.md)。若只有源文件，走[新歌流程](PIPELINE.md)。没有素材时只报告就绪状态和输入位置。

可直接发给另一台电脑的 Codex：

> 请用 $sv2-cover 接手。先检查本机环境和最近的交接记录。优先参考 V9 Soft 的自然度，保留原始版本。只在本地处理，先说明当前能做什么和缺什么。

| 任务 | 指南 |
|---|---|
| 校词、选唱、声线 | [TUNING](TUNING.md) |
| 吸气与气声 | [BREATHING](BREATHING.md) |
| 音量突变、混音、试听 | [MIXING](MIXING.md) |
| 异常处理 | [TROUBLESHOOTING](TROUBLESHOOTING.md) |
