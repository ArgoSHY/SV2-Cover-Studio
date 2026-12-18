# Codex 与其他代理的操作约定

在仓库根目录运行。先读 README.md。若存在 .local/run.cmd，可用它代替 python cover.py。其他机器使用 Python 3.10+。不要依赖 Codex API 或付费服务。

1. 运行 doctor，检查实际返回值。null 表示缺失。不得修改其他软件自带的 Python 包。新工具限免费开源，先审查直接与传递依赖许可。模型、SV2 和声库单独管理。
2. 接手新歌先运行 `python cover.py archive` 将根目录歌曲和同名歌词校验后移入单曲的 `00_original/`，归档后输入只读。所有私人素材和输出置于 work/。不要上传歌曲。无分轨时仅 prepare 会输出 converted，不能称为已分轨。使用模型前检查模型来源及许可，首次使用可能下载权重。
3. 从命令最后一行读取 JSON。保存 job 路径。stage 为 sv2 时从零点导入 reference.wav 和 backing.wav。按照 README 完成 SV2 操作，用户指定歌手优先，否则本机优先 HALO AI 2。切勿覆盖已打开的工程。没有可用桌面控制时明确指出待完成的操作。
4. 仅使用从工程零点导出的歌姬独唱作为 mix 的第二参数。严禁把原唱当成歌姬成品。检查工程可重新打开、伴奏路径、起唱对齐、尾音、错字和原唱残留。报告实际验证范围和文件路径。
5. 修改后运行 python tests/smoke.py 和 git status --short。提交前检查暂存清单，避免个人路径和素材。不得将合成测试或模拟执行当成真实演唱。
6. 按 README 的本地歌曲目录执行，优先使用 work/<歌名>/00_original 内的素材。先确认已有版本和 job.json，按需创建各阶段目录，不把未验收混音放入 07_final。

每次 Voice-to-MIDI 或重新识别歌词后，精调前先按[校词流程](docs/agents/PIPELINE.md)对照同版本歌词文件或原曲歌词逐句纠错。再听原唱核实重复、漏唱和无词吟唱。交接记录校对依据、修正和未确认处。

确认完结后将成品放入版本内的 `07_final/`，交接时明确传入 `--approved` 及已选封面（若有）`--artwork`，检查单曲目录顶层的发布副本。只整理本地文件。

## 新机与会话交接

新电脑先读 [快速启动](docs/agents/QUICKSTART.md)。继续已有任务时先读对应 job 下按文件名排序最后一份 handoff-*.json，核对文件是否存在。没有记录就根据实际目录恢复，不猜验收状态。完成制作阶段或暂停前，按[交接说明](docs/agents/HANDOFF.md)运行 scripts/handoff.py，记录验证范围、偏好、未解决事项与下一步。仅文档开发无需创建歌曲任务。

- 制作与接手用 [$sv2-cover](.agents/skills/sv2-cover/SKILL.md)，参见[制作流程](docs/agents/PIPELINE.md)和 [MCP](docs/agents/MCP.md)。
- 歌声自然度用 [$sv2-tuning](.agents/skills/sv2-tuning/SKILL.md)，参见[调教](docs/agents/TUNING.md)和[呼吸](docs/agents/BREATHING.md)。
- 版本比较用 [$sv2-review](.agents/skills/sv2-review/SKILL.md)，参见[混音](docs/agents/MIXING.md)和[排错](docs/agents/TROUBLESHOOTING.md)。

未发现技能时直接读链接。V9 Soft 是审美参考，私人素材不会随 Git 迁移。

仅在用户要求制作封面时调用 [$sv2-artwork](.agents/skills/sv2-artwork/SKILL.md)，遵循 [Extra](extra/artwork/README.md)。交接可用 --artwork 存储偏好封面的相对路径。
