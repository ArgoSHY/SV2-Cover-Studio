# 标准制作流程 v2

在根目录运行，先读 [README](../../README.md)、[AGENTS](../../AGENTS.md)。以下 PowerShell 示例使用 `$j = 'work/demo/v001'`，必须替换成实际 job。除 job 和原始输入外，证据路径均相对 job。检查退出码和最后一行 JSON。每次接手运行 `python cover.py next $j`，查看 next、waiting、authorized 和 revision。不要照抄例子中的检查结论。

## 共同规则

- 归档和转码属于准备工作。**第一项歌曲制作必为人声分离。用户确认分离效果前，不打开 SV2 处理该曲。** 官方伴奏、外部人声、旧批次或现成工程均不能跳过此步。只读盘点参考工程的作者、来源、使用许可、署名和再配布限制。
- 分离后的制作逐环节优先 SV2 原生，其次成熟开源项目，最后自写方案。MCP 缺少入口时先查界面。仅在当前层确实缺功能或同片段实听、测量显示效果不足时提出降级。记录已检查的层级、工具版本、具体不足、拟用工具、许可、输入和影响范围。
- **降级必须先暂停并取得用户明确许可。** 请求前不得试跑、编写替代实现或推进依赖步骤。既有脚本也适用。沉默、超时、他曲授权和前一层授权均无效。扩大范围须重请。文件校验、归档、测试、记录及试听拼接属于工程辅助。
- 每次 request 或 preview 后停止。将实际请求或试听结果给用户。收到针对当前项目和版本的明确答复后才用 decide。等待时可写交接。若用户要求另听片段，可对相同目标重新 preview，旧 revision 随即失效。若没有决定，保持等待。用户拒绝用 reject。已授权但未执行时可用 cancel 撤销。工具授权、分离确认、扒谱确认和成品验收各自独立。

```powershell
python cover.py decide $j approve --revision "<本次展示时的 revision>" --reply "<用户明确答复原文>"
```

## 素材准备与主动检索

1. 先盘点本地素材。用户只提供 MV 也可以开始。主动使用可用的联网检索工具搜索并下载允许获取的同版本 LRC、配套歌曲音频及官方伴奏，无需逐项请示。优先作者或发行方的同版套件和明确开放下载的资源。可组合公开曲名、演唱者、版本和 LRC、歌词、歌詞、off vocal、instrumental、カラオケ 等关键词。不要上传本地音频、视频、歌词、工程或私人文件名。不得绕过访问限制、购买或使用付费服务。
2. 下载到对应单曲的 00_original/sources/ 下独立目录，保留原名、原包和授权说明。逐项在同目录来源清单记录角色、来源页及下载地址（去除凭据）、作者、版本、获取日期、使用条件、相对路径和 SHA-256。区分官方与第三方。核实实为媒体或歌词，不执行下载包内程序。找不到时如实记录，不用非官方伴奏冒充官方。网络不可用或缺少某项时，可继续处理已有 MV 和后续人工校词。
3. 核对录音、歌词语言、时长、前奏、重复段、尾声及 MV 对白和剪辑。相同演唱、编排和时间轴时可优先用质量更好的配套原曲，并说明选择。用户指定 MV 版本时以该版本为准。不同录音或不确定时保留为参考，不自动换源。LRC 仍需逐句核实。已有版本不覆写。
4. 归档后的 MV 直接传给 prepare。多音轨先核实哪条是原唱，--audio-track 按音频流从 0 编号，默认 0。保留原视频，提取到新批次的 01_audio/source.wav。提取与格式转换是准备操作，无需另行申请降级。音轨缺失或静音时停止检查输入。

```powershell
python cover.py prepare "work/demo/00_original/song.mkv" --audio-track 1
```

## 1. 分离与第一次用户试听

先 doctor、archive、prepare。检查原始录音版本。**UVR MDX HQ3 是标准分离工具，直接 separate，无需 request 或 decide 工具授权。** 不需要先检查 SV2 或其他分离器。已有合格模型和运行环境直接复用，缺失时自动从指定来源补齐并校验。旧版待确认的 HQ3 工具请求不再阻塞。若确有具体使用限制、下载失败或摘要异常则停止排查，不能自行替换模型。见[模型说明](../../README.md)和[依赖许可](../THIRD_PARTY.md)。

```powershell
python cover.py separate $j
# 若有已核验的官方伴奏，在此处先执行下文 official 命令
python cover.py preview $j stems --start 39 --seconds 12 --checks "<版本、零点、伴奏残留、人声损失、和声>" --listened "<实际听过的区间或未实听>"
```

若有同版官方伴奏，在 separate 成功后、首次 preview stems 前可执行下列命令。--file 相对本曲 00_original。先核对来源及许可，实测起唱、转折和结尾均对齐。程序检查时长差不超过 100 ms，时长相近不能证明对齐。不同步时先保留为参考，当前命令不自动拉伸或裁切。不得用官方伴奏代替分离或与原曲相减冒充分离人声。

```powershell
python cover.py official $j --file "sources/official/off.wav" --origin "<作者、官方来源及许可>" --alignment "<同版及首中尾对齐依据>"
```

存在官方候选时，连续对比增加第四段「官方伴奏」，并内嵌完整官方伴奏。询问分离效果和伴奏选择。仅当用户确认分离且明确选用官方伴奏时，在此次 decide approve 命令追加 --use-official。否则默认使用分离伴奏。两份均保留，next 的 backing 字段决定导入和混音使用的文件。

选本曲具有代表性的有声片段，示例秒数不固定。按 waiting.players 的顺序，用客户端内嵌音频显示连续对比、完整人声、完整伴奏。标注时间和「原曲 → 分离人声 → 分离伴奏」，说明实听范围与疑点。支持本地媒体的客户端用 `![连续对比](绝对路径)` 等播放器语法。禁止只发下载链接。无法内嵌时说明限制，提供本地播放方式，等待用户实际试听。拒绝后保留历史，重新 prepare 新批次。未通过绝不导入。

## 2. 原生扒谱与第二次用户试听

仅在 STEMS_APPROVED 后按 [MCP](MCP.md) 新建工程，从零点导入 02_stems/reference.wav 和 next 返回的 backing 文件。用户指定声库优先，本机默认 HALO AI 2。设置实际语言与速度。使用原生 Voice-to-MIDI，另存未修改的 SVP，并从零点导出仅歌姬的诊断 WAV（建议 PCM16）。禁止旧谱取音符或凭频谱猜写整曲。

```powershell
python cover.py native $j --project 04_sv2/native.svp --dry 05_render/diagnostic.wav --settings "<声库、语言、速度、零点、识别设置>"
python cover.py preview $j score --start 8 --seconds 12 --checks "<开头、快句、大跳、重复段、尾句的音高节奏及漏音>" --listened "<实听范围>"
```

保存原生快照后才可选择对照获准参考的 SVP、UST、MIDI。发现有价值的差异时可另展示同片段「原唱 → 原生 → 参考演唱」，注明声库及音量差异。参考谱不得覆盖独立基准。展示 waiting.players 的对比和整轨诊断干声，等待用户决定谱面是否值得继续。此时无需完成校词。

用户拒绝后，先查分离残留、零点与原生设置。输入有问题回到新批次。原生重试用新文件，再次 native 和 preview。仅做原生局部修正用 revise，参数与 native 相同，另存工程并导出诊断干声，重新 preview score。

### 原生扒谱严重失败时的开源选型

L1 始终先用 SV2 原生 Voice-to-MIDI。保留原始快照及同一片段的失败依据。排查输入与原生设置后仍存在严重错误，才进入以下选型。局部可修正时直接 revise。

| 顺位 | 执行方式 |
|---|---|
| L2.1 社区检索与比较 | 主动查询 GitHub、Hugging Face、论文和官方文档，查找近期仍维护、已有实际使用证据的歌声扒谱项目。将最合适的候选与 GAME 用相同标准比较，说明针对当前歌曲更推荐哪个。 |
| L2.2 [GAME](https://github.com/openvpi/GAME) | 当前比较基准。社区候选有明确优势时优先推荐该候选，证据不足时优先推荐适用的 GAME。无需把所有候选逐个跑完。 |
| L2.3 [SOME](https://github.com/openvpi/SOME) | GAME 不兼容、资源不合适或效果不足时的备选。 |
| L3 自写实现 | 开源方案均有具体不足时另行说明和申请授权。 |

比较音高、八度、音符边界与节奏、残留伴奏和混响、语言、维护和使用案例、预训练权重、完整推理、MIDI 导出、CPU/GPU 与显存、环境隔离、代码与模型及依赖许可、本地隐私。区分项目声明、公开评测与本曲实测。不得只按发布时间或星数排名。无法联网时明确记录限制，依据已知资料比较，不声称已检索。

公开资料检索与静态评估无需降级授权，不上传歌曲。把日期、来源链接、候选版本、当前问题、比较结论和推荐理由随申请写入本地事件。用户实际选择及答复用 decide 登记。以下命令只登记申请。

```powershell
python cover.py request $j transcription --level open-source --tool "<推荐项目及版本>" --research "<日期、来源、候选版本或联网限制>" --game-comparison "<与 GAME 比较、适用性和推荐理由>" --reason "<同片段原生失败与复试依据>" --scope "<试验区间与输出>" --license "<代码、权重和依赖核查>"
```

安装、下载模型和试跑前必须等用户明确批准。更换工具或扩大范围重新申请。仓库只登记授权及候选，不自动执行外部扒谱。获准后用 alternative 登记结果，参数与 native 相同，另加 --method，必须等于获准工具名。用 preview score 展示同区间对比，保留原生结果供复听，再由用户决定。

## 3. 校词与基础校正

通过扒谱试听后按实际演唱语言校词。可用同版 LRC、可靠原词或逐句听写，记录来源并区分译文、注音。对照音符时间、延续符、拆分音节和实际读音逐句核实错词、同音字、漏词、多词、顺序和重复，不能只比词数。听完整个原唱有声区间，含间奏后和歌词结束后的衬词、吟唱、换气与和声。副本修正后回读歌词、实际音素及覆盖，复查相邻句。检查开头、快句、大跳、节奏、休止及尾句。未确认处不得填 true。

通用报告如下，每句一行。score 和 corrected 为原生或已选替代快照、校正工程的 SHA-256 小写十六进制，可用 Get-FileHash 取得。重识别先登记 native 并重新试听，校词变化重新提交报告。保留历史文件。

```json
{
  "score_revision": "<next 返回的 score_revision，每轮识别唯一>",
  "score": "<识别工程摘要>",
  "corrected": "<校正工程摘要>",
  "source": "<歌词依据与版本>",
  "listened": "<实际覆盖区间>",
  "repeats": "<重复、漏唱检查>",
  "tail": "<尾声及无词段检查>",
  "pitch": "<音高、大跳与修正>",
  "rhythm": "<节奏及休止核实>",
  "lines": [
    {"time":"起止秒","notes":"轨道、组、音符范围","recognized":"原识别","actual":"实唱","correction":"修正或无需修改","readback":"回读词","phonemes":"实际音素","confirmed":false}
  ]
}
```

```powershell
python cover.py lyrics $j --project 04_sv2/base.svp --report 03_analysis/lines.json
```

无语言插件也可人工完成。日语 [SudachiPy](../WORKFLOW.md) 与[英文建议](ENGLISH.md)均可选。自写日语脚本需 request lyrics，工具名 ja_review.py，层级 custom，授权后只在适用的工程副本上运行。

## 4. 创作空间

BASE_VERIFIED 后自由探索。 [选唱与调教](TUNING.md)、[呼吸](BREATHING.md)和[混音](MIXING.md)是建议。可以直接保留原唱法、自由调整顺序或跳过任何艺术试验。保护基准，另存候选，说明实听与取舍。若要使用历史调教脚本，先核实单曲假设，再按 request tuning 申请具体脚本名和范围，不能自动套用。改词或重新识别需更新对应检查。

## 5. 交付

重开工程检查声库、伴奏路径、轨道、静音和零点，导出独唱 WAV（建议 PCM16），检查起唱、尾音、咬字及原唱残留。只登记已核实的正式干声。通用混音使用已登记干声与本批经确认的伴奏，暂不支持多轨选拼。仓库 FFmpeg 处理链属自写方案，按工具规则核实需要并申请授权。

```powershell
python cover.py render $j --project 04_sv2/demo_V01_轻唱.svp --dry 05_render/demo_V01_轻唱.wav --singer "<声库>" --reopened "<重开与伴奏路径>" --solo "<独唱与残留检查>" --zero "<零点及起止检查>" --lyrics "<词音复查>"
python cover.py request $j mix --version V01 --label 轻唱 --gain -2 --level custom --tool cover.py/ffmpeg --reason "<逐层核查>" --scope "<干声、版本、增益>" --license "<依赖核查>"
# 用户明确授权并登记后
python cover.py mix $j --gain -2 --version V01 --label 轻唱
python cover.py preview $j final --checks "<起唱、尾音、残留、响度和咬字>" --listened "<实际区间>"
# 展示完整混音并取得用户明确验收，登记 decide 后
python cover.py release $j
```

release 可选 --artwork 08_artwork/已选封面.png。核实输出后按 [交接](HANDOFF.md)记录。退回后另存新版本。遇到阻塞见[状态和恢复](STATE.md)。
