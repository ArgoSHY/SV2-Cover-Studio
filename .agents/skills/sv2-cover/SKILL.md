---
name: sv2-cover
description: 生产模式。新建或接手单曲，完成归档、分离、原生扒谱、校词和工程交付。开发或测试这些功能时不触发。
---

遵守 [AGENTS](../../../AGENTS.md) 的读取范围与[制作共同规则](../../../docs/agents/PIPELINE.md#共同规则)。沿用当前会话，按工序选读，无需通读。

- 新歌只看[素材准备](../../../docs/agents/PIPELINE.md#素材准备与主动检索)和[第 1 节](../../../docs/agents/PIPELINE.md#1-分离与第一次用户试听)。确认正式曲名，用 new 或 archive 自动编号。分离直接用 HQ3。按[共同规则](../../../docs/agents/PIPELINE.md#共同规则)展示播放器、等待用户。
- 接手用 `python cover.py resume JOB`。先处理 waiting 或 [project_issue](../../../docs/agents/STATE.md#当前主工程与版本)。不翻旧交接，不重新 prepare。
- 分离确认后才按第 2 节与 [MCP](../../../docs/agents/MCP.md)进 SV2。原生结果待用户确认。严重失败才看[备选与授权](../../../docs/agents/PIPELINE.md#原生扒谱严重失败时的开源选型)。
- 第 3 节校词，确认基础后按需精调。第 5 节交付可编辑 SVP，仅音频成品读第 6 节。要保存未登记的信息时看[交接](../../../docs/agents/HANDOFF.md)。
