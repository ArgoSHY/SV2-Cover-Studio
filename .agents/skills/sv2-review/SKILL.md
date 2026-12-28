---
name: sv2-review
description: 生产模式。比较实际演唱版本、收集分段反馈，复核 SVP 或音频交付。代码评审和试听工具开发不触发。
---

按[共同规则](../../../docs/agents/PIPELINE.md#共同规则)操作。接手用 `python cover.py resume JOB`，核对主工程、待决事项与实听依据。只选本次需要的检查。

- **在回复正文内嵌可直接播放的对照与成品。** 有 `player_markdown` 时直接使用对应条目。试听页、文件链接和 ZIP 只能补充播放器。
- 工程内试听或仅交 SVP，重开确认可编辑与同播。音频按[第 6 节](../../../docs/agents/PIPELINE.md#6-音频导出与成品归档)优先用 `native-mix` 登记原生同播。交付时按[实际范围](../../../docs/agents/HANDOFF.md#本地交付)记 `--delivered`。分开核对交付、用户验收和归档。
- 版本对照先核实来源、零点和增益。按需用[分段试听](../../../docs/agents/REVIEW.md)。页面选择不切换主工程、不授权或验收。实际试听与测量分开报告。
- 看[前后句](../../../docs/agents/TUNING.md#局部补救后的连续复听)及[全曲复查](../../../docs/agents/MIXING.md#全曲复查)。比较动态用原音量。保护用户明确锁定的内容，回退后复听两端。
