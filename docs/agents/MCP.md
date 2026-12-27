# SV2 的控制方式

按 [WORKFLOW](../WORKFLOW.md) 安装可选桥接。只启用目标窗口的桥接。先运行 `node scripts/synthv/bridge.mjs sv_status "{}"`，核对 connected 与 fresh。配置文件存在不能证明已连接。

- 查询先用 sv_describe，再用 sv_query 的 get_project_info 核对目标路径。音符组索引从 1 开始，主组也占序号。get_computed_group_data 可读取计算音高与音素，pending 时等计算完成。
- 写入前另存副本，在同一 MCP 客户端内对目标执行 writeIntent 查询，再用该上下文提交 sv_command。一次只做一项逻辑修改，复查结果。共享组或上下文过期时停止写入并重新核对。
- 用 get_note_retakes 和 generate_note_retake 对少量重点音符试唱。声线名以实际面板为准，不猜测。详情先查当前接口定义。
- 桥接不具备所需操作时再用 Computer Use。无桌面控制就列明目标工程、需要点击的操作、导出目录和预期文件。不要要求用户手动完成可由脚本执行的分析。
- 需要加伴奏时，核对当前 `main_project`，在演唱工程副本内保留原有歌姬音符轨，仅添加缺少的选定伴奏。若桥接不能导入音频，先查 SV2 界面。临时独唱导出后恢复同播再另存。重开回读发声轨的音符组、参考静音状态、伴奏路径与零点，并实听。不要改用纯音频工程。

## 局部音素试验

用 get_note_phoneme_data 同时读取原始属性和计算音素，核对词、延续音符、音素顺序和既有覆盖。仅对目标音符用 set_note_phoneme_properties 修改 phonemeAttributes 中的 strength，保留其他属性。写后回读并对照基准。局部力度与全局辅音时长、松弛辅音开关分开记录。用户限定 MCP 时不切换桌面。分别记录回读、另存、渲染和试听状态，未导出的试验单独留档。

## 例子与验证边界

按[能力清单的四种证据](SV2_CAPABILITIES.md#如何读证据)记录逐项进度。以下以局部响度为例，只有当前任务真的需要调整时才写。

1. **发现**。用 `sv_describe` 分别查 `get_automation`、`set_automation_points`。核对工程、轨道、组、引用数、已有曲线与保护范围。用 `get_time_axis`、`convert_time` 及组偏移换算组内位置，不能把秒直接写入 position。
2. **回读**。在另存副本中重新读取目标组的 `loudness`，获取当次写入上下文。只改所需点，慎用 clearMode，避免抹掉整组旧曲线。用 `get_automation` 及 `sample_automation` 核实变动点和两侧。记录实际前后值与技术步骤号。过期时重新读取，不将 contextId、Guard、会话令牌写进日志或页面。
3. **工程**。保存新版，重开同一路径，核对音符、曲线、伴奏和监听，导出对应区间或全曲并留路径、摘要。失败就停在已完成的证据等级。
4. **听感**。与基准在原有音量关系下连听前后句，记录版本、区间、纯人声或带伴奏、听者及判断。未听过只写测量。单个片段可关联多步写入，反馈按音乐片段收集。
