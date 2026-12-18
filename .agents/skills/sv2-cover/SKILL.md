---
name: sv2-cover
description: 接手歌曲、准备分轨、完成 SV2 编辑器交接和本地进度保存。
---

从仓库根目录读 [AGENTS](../../../AGENTS.md) 和 [README](../../../README.md)。先检查环境与最新交接，复用已有 job。核对分轨和工程零点。优先 MCP，必要时用桌面或列明人工步骤。记录任务路径、验证与下一步。

每次转出 MIDI 和歌词后，先对照同版本歌词文件或原曲歌词修正错词、漏词和重复，再回读工程并核实原唱尾声。校对结果随交接保存。英文歌曲另见[英文调教](../../../docs/agents/ENGLISH.md)。

根目录有新歌时先运行 `python cover.py archive`。确认完结后按 HANDOFF 指定已验收音频和选定封面，检查单曲目录顶层的发布副本。

- [QUICKSTART](../../../docs/agents/QUICKSTART.md)
- [PIPELINE](../../../docs/agents/PIPELINE.md)
- [基础校正后选唱，再精调；局部补救后连续复听前后句](../../../docs/agents/TUNING.md)
- [MCP](../../../docs/agents/MCP.md)
- [HANDOFF](../../../docs/agents/HANDOFF.md)
