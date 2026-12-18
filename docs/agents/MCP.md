# SV2 的控制方式

按 [WORKFLOW](../WORKFLOW.md) 安装可选桥接。只启用目标窗口的桥接。先运行 `node scripts/synthv/bridge.mjs sv_status "{}"`，核对 connected 与 fresh。配置文件存在不能证明已连接。

- 查询先用 sv_describe，再用 sv_query 的 get_project_info 核对目标路径。音符组索引从 1 开始，主组也占序号。get_computed_group_data 可读取计算音高与音素，pending 时等计算完成。
- 写入前另存副本，在同一 MCP 客户端内对目标执行 writeIntent 查询，再用该上下文提交 sv_command。一次只做一项逻辑修改，复查结果。共享组或上下文过期时停止写入并重新核对。
- 用 get_note_retakes 和 generate_note_retake 对少量重点音符试唱。声线名以实际面板为准，不猜测。详情先查当前接口定义。
- 桥接不具备所需操作时再用 Computer Use。无桌面控制就列明目标工程、需要点击的操作、导出目录和预期文件。不要要求用户手动完成可由脚本执行的分析。

## 局部音素试验

用 get_note_phoneme_data 同时读取原始属性和计算音素，核对词、延续音符、音素顺序和既有覆盖。仅对目标音符用 set_note_phoneme_properties 修改 phonemeAttributes 中的 strength，保留其他属性。写后回读并对照基准。局部力度与全局辅音时长、松弛辅音开关分开记录。用户限定 MCP 时不切换桌面。分别记录回读、另存、渲染和试听状态，未导出的试验单独留档。
