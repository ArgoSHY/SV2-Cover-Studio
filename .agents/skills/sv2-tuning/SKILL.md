---
name: sv2-tuning
description: 生产模式。针对具体歌曲按听感调整发音、气息、声线、音高与重唱。桥接和参数接口开发不触发。
---

按[共同规则](../../../docs/agents/PIPELINE.md#共同规则)操作。接手时用 `python cover.py resume JOB` 核实校词基准、主工程、当前意见和锁定范围。缺少基础检查回[流程第 3 节](../../../docs/agents/PIPELINE.md#3-校词与基础校正)。

读[听感诊断](../../../docs/agents/TUNING.md)与[原生能力及证据](../../../docs/agents/SV2_CAPABILITIES.md)。根据歌曲、原唱、声库和已有设置明确想保留的气质。先听问题，在可回退副本中自由探索。按需查 [MCP](../../../docs/agents/MCP.md)、[英文](../../../docs/agents/ENGLISH.md)或[换气](../../../docs/agents/BREATHING.md)。

回读实际改动，对照前后句并[全曲复查](../../../docs/agents/MIXING.md#全曲复查)。给用户比较版本时，在回复中内嵌同段试听，标明版本和顺序。记录实听范围与回退依据。采用候选按[第 5 节](../../../docs/agents/PIPELINE.md#5-可编辑工程交付)，改词回第 3 节。
