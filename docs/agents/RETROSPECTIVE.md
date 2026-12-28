# 单曲复盘与 Sign

仅当用户要求复盘、整理经验时进行完整复盘。制作、试听、交付和下次开工都不依赖复盘。命令使用仓库根目录和指定受管批次 `$j`，最后一行是 JSON。未受管旧批次保持只读。

## 制作时轻量记录

正常制作可以完全不写 Sign。有值得保留的发现时，只追加一条，无需回读旧条目、搜索经验库或立即判断是否通用。可用现有版本、试听页记录或技术步骤定位。示例只演示语法。

```powershell
python scripts/retrospective.py sign $j experience "+" --version V03 --scope "12.4–15.8 秒 主唱" --action "减轻过渡元音" --source heard --observation "词组更连贯" --hypothesis "也可能受同时调整的响度影响"
python scripts/retrospective.py sign $j capability "?" --action "查阅接口" --source readback --observation "出现文档未列的参数" --environment "填写实际工具与版本"
```

| 字段 | 选择 |
|---|---|
| 类别 | `experience` 音乐经验，`capability` 技术差异，`method` 方法问题，`rule` 规则歧义，`agent` 特定模型或执行问题 |
| 标记 | `+` 支持、`-` 质疑、`~` 修订适用条件、`?` 新想法或待验证 |
| 依据 | `user` 用户原话、`heard` Agent 实听、`measured` 测量、`readback` 操作或接口记录、`idea` 未验证想法。想法用 `?` |
| 可选定位 | `--version`、`--scope`、`--environment`、`--hypothesis`。需要保留原证据可重复传 `--evidence 03_analysis/...`，记录相对路径和摘要。证据越大，计算摘要越久 |

记录保存在本批次 `03_analysis/signs/`。每条独立新建，文件名去掉扩展名即 ID。只核对批次身份及指定证据，不推进流程，不代表已经通过检查。缺少依据的判断明确标为想法。不要把新的用户锁定、授权、验收只写在这里。

## 用户要求复盘时

```powershell
python scripts/retrospective.py report $j
python scripts/retrospective.py report $j --save
```

默认只读，`--save` 在 `09_archive/` 创建独立快照。报告串联本批工程、交付、分段反馈、用户方向、Sign、取舍和证据异常。`decisions_current=false` 表示交接备注缺失或已失效。历史答复不能当作当前选择。无 Sign 也可复盘。完成用户要求的复盘后用 `python scripts/handoff.py $j --retrospective "<复盘结论>"` 记录。保存报告本身不代表已完成取舍。

建议先给用户一张精简表。每行陈述做了什么、谁在什么条件下听到或测到了什么、可能解释与未排除变量、建议取舍。把相似发现合并展示，保留信号相反的版本和来源。听者选择了候选，只证明这个版本受到偏好。涉及音素与响度同时变化时，不能直接断言哪项导致改善。

收到明确决定后，按 ID 追加取舍记录。下例的变量来自报告和用户实际答复。

```powershell
python scripts/retrospective.py decide $j $signId adopt --reply $reply --note "保留适用条件与反例"
```

- 音乐经验可采纳 `adopt`、修订 `revise`、暂存 `defer`、舍弃 `discard` 或转审计 `audit`。证据变化时先核实。单曲复盘到记录用户决定为止。若用户还要求更新[公共经验索引](EXPERIENCE.md)，将这部分作为开发任务，按确认范围提炼，检查隐私与适用性。
- 其他类别默认进入 `python scripts/retrospective.py queue`，供[项目审计](AUDIT.md)按需读取。无需先完成单曲复盘。审计核实、记录去向并取得用户取舍后可用 `resolved` 结项。新决定取代当前显示状态，旧记录保留。
- 复盘只需处理用户关心的内容，清理磁盘另按[清理说明](CLEANUP.md)确认对应清单。
