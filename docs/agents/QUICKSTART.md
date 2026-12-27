# 新电脑上的生产环境

仅在准备制作或明确验证生产环境时使用。普通开发见 [README](../../README.md#开发)。在仓库根目录操作，确认任务是继续制作、新歌还是仅检查环境。

1. 运行 `python cover.py doctor`。Python 3.10+，Windows 上若 python 指向商店占位符，试 `py -3.11` 或实际解释器路径。不要照搬旧机器的 .local 或修改其他应用的环境。
2. null 表示缺失。`ffmpeg` 需有效，安装带 libmp3lame 的版本并加入 PATH 或设置 FFMPEG。默认分离看 mdx_runtime 和 hq3_model，旧 separator 可缺省。新环境可用 `python tests/smoke.py` 隔离验证音频 I/O。依赖版本不可用时报告具体包，不静默降级。
3. 分离且取得用户试听确认后，再打开 SV2 核实声库、[MCP 状态](MCP.md)和桌面权限。其他带桌面的代理同样遵守交接点。没有桌面时交给用户操作，不得跳过缺失的操作或确认。
4. Git 不带歌曲和工程。接手指定批次用 [resume](HANDOFF.md#接手)。若只有源文件，走[新歌流程](PIPELINE.md#素材准备与主动检索)。没有素材时只报告就绪状态和输入位置，不扫描旧歌寻找输入。

可直接发给另一台电脑的 Codex：

> 请用 $sv2-cover 接手我指定的批次。先检查本机环境和 resume，只读本曲必要资料，说明当前能做什么和缺什么。

| 任务 | 指南 |
|---|---|
| 校词、选唱、声线 | [听感诊断](TUNING.md)、[原生能力](SV2_CAPABILITIES.md) |
| 分段试听与反馈 | [试听工具](REVIEW.md)、[意见继承](HANDOFF.md) |
| 吸气与气声 | [BREATHING](BREATHING.md) |
| 音量突变、混音、试听 | [MIXING](MIXING.md) |
| 用户要求单曲复盘、清理 | [复盘取舍](RETROSPECTIVE.md)、[只读扫描与审批](CLEANUP.md) |
| 审计项目或迁移到新模型 | [知识边界](KNOWLEDGE.md)、[项目自审与场景](AUDIT.md) |
| 异常处理 | [TROUBLESHOOTING](TROUBLESHOOTING.md) |
