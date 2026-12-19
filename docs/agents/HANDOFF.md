# 交接与归档

在 [标准流程](PIPELINE.md) 的暂停点和阶段结束时创建私人快照。路径相对 job。每次新建 handoff-时间戳.json。命令最后一行返回路径。

```powershell
python scripts/handoff.py work/demo/v001 --project 04_sv2/native.svp --verified "<已完成及实听范围>" --pending "<未确认处>" --next "<等待或可做的操作>"
```

记录工具、授权范围、对照片段和取舍。--preferred 指偏好版本。--approved 只能登记已经执行 release 的验收 WAV。--artwork 记录用户选择的封面。未指定字段一般继承，单独传 - 清除。换工程复查旧结论。交接只做记录，不会确认、复制或发布。历史批次仅阅读。

```powershell
python cover.py release work/demo/v001 --artwork 08_artwork/cover.png
python scripts/handoff.py work/demo/v001 --preferred 06_mix/V01_轻唱/demo_V01_轻唱.wav --approved 07_final/demo_V01_轻唱.wav --artwork 08_artwork/cover.png
```

无封面省略 --artwork。release 只复制已验收清单中的 WAV、FLAC 和 MP3 到 07_final 及单曲顶层，已选图片另复制到顶层。重复执行校验相同内容，遇到冲突停止。任何上传、外发或嵌入标签另行处理。迁移、旧任务及中断恢复见[状态说明](STATE.md)。
