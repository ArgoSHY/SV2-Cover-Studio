# 标准制作流程 v2

供[生产模式](../../AGENTS.md#生产模式-production-mode)按工序使用。PowerShell 示例中 `$j = 'work/0001_曲名/v001'`，替换为实际批次。除原始输入外，证据路径相对该批次。核对退出码和末行 JSON，检查结论按实填写。

新歌读素材与第 1 节。接手用 `python cover.py resume $j`，按状态选读。分离通过后读第 2 节，扒谱通过后读第 3 节，创作与交付见第 4–6 节。无需每次查询完整状态。

## 共同规则

- **试听用回复正文里的内嵌播放器。** 分离、扒谱、调教对照、干声和成品试听都适用。将 `player_markdown` 的条目逐行放入回复，正式预览按 `waiting.players` 顺序全部展示。自行截取的片段用 `![版本与区间](D:/实际绝对路径/片段.wav)`，标明顺序与时段。不要包进代码块或只发链接、试听页、ZIP。客户端确实不支持内嵌时说明限制并提供本地播放方式。生成语法不能代替展示、实听或用户确认。
- 制作前核实环境与批次。新机或环境不明用 `python cover.py doctor`。私人素材和成果留在 work，不上传。仅用 CLI 登记，禁止手建 job.json、改 stage 或补造证据。未受管旧批次只读，继续制作另开批次。
- 首项直接用默认 HQ3，无需工具授权。其余环节逐项优先 SV2 原生 → 成熟开源 → 自写。MCP 缺入口先查界面。新工具限免费开源，核实直接及传递依赖，模型、编辑器与声库单独管理。
- 降级只在当前层缺功能或同片段试听、测量证明不足时提出。说明各层检查、版本、问题、替代方案、许可、输入与范围。**等用户明确同意后才安装替代工具、试跑、编写替代实现或推进依赖步骤。** 既有自写脚本同样适用。沉默、超时无效，扩大范围或继续降级须重请。静态调研、校验、归档、测试、记录及试听拼接属于辅助。
- request 或 preview 后向用户展示并停止，答复必须对应本批次、版本和目的。分离、扒谱、降级和成品验收分别确认。明确拒绝用 reject。未执行的授权可 cancel。用户要求换片段时可重新 preview stems 或 score，旧 revision 失效。
- v001 是批次，V01 是演唱或混音版号，递增，同轮分支用 V06A、V06B。跨阶段沿用版号。工程、导出、交付链接用「曲名_版号_具体改动」，分轨再加轨名。选拼记录来源和切点。重试另存，禁止覆盖或按修改时间猜版本。
- 回滚或采用确定基准，暂用限本轮，称赞和审美方向限本曲。明确锁定记录对象、范围和原话，直到解除。跨项目偏好须用户明示。见[意见范围](HANDOFF.md#用户意见的范围)。规范冲突仅暂停受影响操作。

```powershell
python cover.py decide $j approve --revision "<本次展示时的 revision>" --reply "<用户明确答复原文>"
```

## 主工程与音频分工

**验收可编辑工程的标准是重开同一份 SVP，能改歌姬的音符、歌词、音素和调教参数，按播放就能听到这条歌姬轨和选定伴奏。** 修改演唱后，在 SV2 内重新播放应能听到变化。每个批次只有一个当前主工程，路径和摘要以 `next.main_project` 为准。保留历史快照和创意候选，不按文件名或修改时间猜当前版本。

| 用户要什么 | 在哪里做 | 验证与交付 |
|---|---|---|
| 加伴奏、带伴奏的工程、混音工程、边调边听 | 在当前可编辑 SVP 的另存副本里保留歌姬轨，复用已有伴奏或从零点加入 `next.backing` | 交付 `04_sv2/` 内的 SVP。无需先登记干声、申请外部混音或发布音频 |
| 独唱音频 | 从同一演唱版本的零点仅导出歌姬，临时隔离伴奏、原唱和无关轨道 | 核实 `05_render/` 中的独唱，再用 `render` 登记。保存主工程时恢复正常同播 |
| 带伴奏的成品音频 | 优先从主工程原生同播导出，用 `native-mix` 登记现有 WAV。只有获准的外部 `mix` 需要先登记独唱 | [第 6 节](#6-音频导出与成品归档)复听、验收和归档。按实际范围另记[本地交付](HANDOFF.md#本地交付) |

**严禁把独唱 WAV 回灌成主唱、静音原歌姬轨或用纯音频会话代替主工程。** 只在用户明确要求时另附纯音频参考工程，标明用途并保留可编辑主工程。参考人声若保留，默认静音。调试可以临时独奏或静音，不把临时监听设置写入登记快照。分离确认、原生诊断试听与校词要求仍然有效，诊断 WAV 只用于核对识别效果。

所有登记用的 SVP 均须满足上述结构。`check-project` 在分离验收后可用，只读检查候选，返回从 1 开始的歌姬轨和伴奏轨序号。它不改变选择，也不证明实际听感。CLI 检查可播放的歌姬轨中是否存在有效音符，含主组和轨道实际引用的音符组。库中孤立的音符、被静音或被独奏排除的演唱不能充数。正常播放只能有一条选定的伴奏音频轨。文件链接须指向本批 `backing`，可用绝对路径或相对 SVP 的路径。其他音频轨静音。换机后如路径失效，按[状态和恢复](STATE.md)另存修复版。

## 素材准备与主动检索

确认正式曲名，保留歌曲原语种和必要标点。影视作品名、OP/ED、歌手前缀、TV size、MV 等发行信息留在原文件名与来源记录。`《宝可梦地平线》OP 心动日记 TV size.mkv` 对应曲名 `心动日记`。文件名推断只覆盖常见情形，歧义时核对来源后显式传 `--title`，不要拿整段视频标题建目录。

| 输入位置 | 操作 |
|---|---|
| 仓库根目录 | `python cover.py archive --song "原文件.mkv" --title "心动日记"`，校验后只移入所选原曲及同名歌词。多首时必须指定文件 |
| 需要先放素材 | `python cover.py new --title "心动日记"`，在返回的 `00_original/` 放入有权使用的素材 |
| 补充已有歌曲 | 使用原目录。根目录输入用 `archive --song "文件名" --project "现有目录名"`，不新编歌曲号 |

只枚举 work 顶层目录名分配四位编号，空库从 0001 起，兼顾最大已有编号和未编号旧目录数，跳过隐藏目录、下划线目录及长哈希名。旧工程不改名。同名不得自动合并。单曲内 v001、v002 独立递增。核对本曲其余文件夹、压缩包、分轨、工程、图片及授权说明，保留结构，移入后校验。归属不明先确认，不覆盖。归档后原件只读。

1. 先盘点本地素材。用户只提供 MV 也可以开始。主动使用可用的联网检索工具搜索并下载允许获取的同版本 LRC、配套歌曲音频及官方伴奏，无需逐项请示。优先作者或发行方的同版套件和明确开放下载的资源。可组合公开曲名、演唱者、版本和 LRC、歌词、歌詞、off vocal、instrumental、カラオケ 等关键词。不要上传本地音频、视频、歌词、工程或私人文件名。不得绕过访问限制、购买或使用付费服务。
2. 下载到对应单曲的 00_original/sources/ 下独立目录，保留原名、原包和授权说明。逐项在同目录来源清单记录角色、来源页及下载地址（去除凭据）、作者、版本、获取日期、使用条件、相对路径和 SHA-256。区分官方与第三方。核实实为媒体或歌词，不执行下载包内程序。找不到时如实记录，不用非官方伴奏冒充官方。网络不可用或缺少某项时，可继续处理已有 MV 和后续人工校词。
3. 核对录音、歌词语言、时长、前奏、重复段、尾声及 MV 对白和剪辑。相同演唱、编排和时间轴时可优先用质量更好的配套原曲，并说明选择。用户指定 MV 版本时以该版本为准。不同录音或不确定时保留为参考，不自动换源。LRC 仍需逐句核实。已有版本不覆写。
4. 归档后的 MV 直接传给 prepare。多音轨先核实哪条是原唱，--audio-track 按音频流从 0 编号，默认 0。保留原视频，提取到新批次的 01_audio/source.wav。提取与格式转换是准备操作，无需另行申请降级。音轨缺失或静音时停止检查输入。

```powershell
python cover.py prepare "work/0001_曲名/00_original/song.mkv" --audio-track 1
```

## 1. 分离与第一次用户试听

新批次 CONVERTED 的首项制作直接 separate，任何外部素材都不能跳过。默认 UVR MDX HQ3 无需工具授权或先检查 SV2。复用现有资产，缺失时自动补齐 [HQ3 权重](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models)并校验 SHA-256，通过当前 Python 的 pip 安装[固定依赖](../../requirements/requirements-mdx.txt)到 .local/pkgs。旧版 HQ3 请求不阻塞。具体许可冲突、下载或校验失败时据实报告，禁止擅换方案。见[依赖许可](../THIRD_PARTY.md)。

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

选本曲具有代表性的有声片段，示例秒数不固定。按[共同规则](#共同规则)内嵌连续对比、完整人声和完整伴奏。标注时间和「原曲 → 分离人声 → 分离伴奏」，说明实听范围与疑点，等待用户实际试听。拒绝后保留历史，重新 prepare 新批次。未通过绝不导入。

### 可选对比：Mel-Band RoFormer（Kim）

默认分离始终为 MDX HQ3。第二顺位是 [KimberleyJSN 人声模型](https://huggingface.co/KimberleyJSN/melbandroformer)和 [audio-separator](https://github.com/nomadkaraoke/python-audio-separator)，只在用户授权比较时使用。先查 doctor 的 melband_files。此项只检查文件是否存在，部署仍需实测。已完成 HQ3 的受管批次无须重新分离，使用同一份 01_audio/source.wav。

```powershell
python cover.py compare-mel $j --revision "<当前修订>" --reply "<用户明确同意本曲对比的原话>" --start 39 --seconds 12
```

模型读取整曲，时间只限定试听区间。授权原话、批次及修订存入 02_stems/V01_MelBand_Kim/comparison.json。已有候选不覆盖。内嵌展示 compare.wav，注明「原曲 → HQ3 人声 → Kim 人声 → HQ3 伴奏 → Kim 伴奏」，另展示完整候选人声和伴奏。对比不改变 HQ3、后续输入或审批。

## 2. 原生扒谱与第二次用户试听

仅在 STEMS_APPROVED 后按 [MCP](MCP.md) 新建工程，从零点导入 02_stems/reference.wav 和 next 返回的 backing 文件。用户指定声库优先，本机默认 HALO AI 2。设置实际语言与速度。对参考人声使用原生 Voice-to-MIDI。保留识别出的原始音符，静音参考人声，确认歌姬和伴奏同播后另存 SVP。临时隔离其他轨，从零点导出仅歌姬的诊断 WAV（建议 PCM16），再恢复正常监听。禁止旧谱取音符或凭频谱猜写整曲。

```powershell
python cover.py native $j --project 04_sv2/native.svp --dry 05_render/diagnostic.wav --settings "<声库、语言、速度、零点、识别设置>"
python cover.py preview $j score --start 8 --seconds 12 --checks "<开头、快句、大跳、重复段、尾句的音高节奏及漏音>" --listened "<实听范围>"
```

保存原生快照后才可选择对照获准参考的 SVP、UST、MIDI。登记作者、来源、使用许可、署名和再配布限制。发现有价值的差异时可另展示同片段「原唱 → 原生 → 参考演唱」，注明声库及音量差异。参考谱不得覆盖独立基准。展示 waiting.players 的对比和整轨诊断干声，等待用户决定谱面是否值得继续。此时无需完成校词。

比较识别方案时，分别记录**唱准了多少**与**原唱的有声段覆盖了多少**。用同一参考人声、时间轴和片段，检查共同有声区的音高与八度，另列整句漏唱、短音缺口、节奏、碎音、重复音节及歌词覆盖。没有可靠测量时列出实听时间和疑点。只比较共同帧会漏掉整段缺失。连续快唱或重复音节本身不足以判断应答声部，先听声线、重叠与声像。

用户拒绝后，先查分离残留、零点与原生设置。输入有问题回到新批次。原生重试用新文件，再次 native 和 preview。仅做原生局部修正用 revise，参数与 native 相同，另存工程并导出诊断干声，重新 preview score。

### 原生扒谱严重失败时的开源选型

L1 始终先用 SV2 原生 Voice-to-MIDI。保留原始快照及同一片段的失败依据。排查输入与原生设置后仍存在严重错误，才进入以下选型。局部可修正时直接 revise。

| 顺位 | 执行方式 |
|---|---|
| L2.1 [Vocal2Midi](https://github.com/Xiantaidu/Vocal2Midi) | 原生 Voice-to-MIDI 的直接备选。核实版本、许可和适用性后即可申请，不必先比较独立 GAME 或检索其他项目。 |
| L2.2 社区检索与比较 | Vocal2Midi 不适用、资源不足或同片段效果不佳时，检索近期成熟开源项目，与 Vocal2Midi 比较。 |
| L2.3 [SOME](https://github.com/openvpi/SOME) | 兼容性备选。 |
| L3 自写实现 | 开源方案均有具体不足时另行说明和申请授权。 |

Vocal2Midi 内部的 GAME 和 GAME-first 模式均属于该工具。独立 GAME 退出默认推荐顺序，旧记录及授权范围原样保留。使用已验收的参考人声，有同版歌词时优先评估歌词约束模式。将导出的音符作为可编辑歌姬轨放入含选定伴奏的 SV2 副本，核对零点、速度与歌词。缺少伴奏的外部 SVP 不能直接登记。仍需重新试听和逐句校词。

获准后按 [Vocal2Midi 安装与验证](VOCAL2MIDI.md) 使用 `scripts/vocal2midi.cmd`，明确选择语言、歌词来源和对齐器。旧本地入口 `.local/vocal2midi/run.cmd` 固定关闭歌词和音高曲线，只适用于纯音符模式。新机需另行安装，禁止因入口缺失自动切换工具。

比较其他社区项目时，核对音高、八度、音符边界与节奏、残留伴奏和混响、语言、维护和使用案例、预训练权重、完整推理、MIDI 导出、CPU/GPU 与显存、环境隔离、代码与模型及依赖许可、本地隐私。区分项目声明、公开评测与本曲实测。不得只按发布时间或星数排名。无法联网时明确记录限制，依据已知资料比较，不声称已检索。

公开资料检索与静态评估无需降级授权，不上传歌曲。把日期、来源链接、候选版本、当前问题、比较结论和推荐理由随申请写入本地事件。用户实际选择及答复用 decide 登记。以下命令只登记申请。

```powershell
python cover.py request $j transcription --level open-source --tool Vocal2Midi --research "<日期、来源、Vocal2Midi 版本与适用性>" --reason "<同片段原生失败与复试依据>" --scope "<试验区间与输出>" --license "<代码、权重和依赖核查>"
```

申请其他工具时改用相应 --tool，另加 --vocal2midi-comparison 说明 Vocal2Midi 的具体不足与替代依据。安装、下载模型和试跑前必须等用户明确批准。更换工具或扩大范围重新申请。仓库只登记授权及候选，不自动执行外部扒谱。获准后用 alternative 登记结果，参数与 native 相同，另加 --method，必须等于获准工具名。用 preview score 展示同区间对比，保留原生结果供复听，再由用户决定。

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

BASE_VERIFIED 后按[用户意见](HANDOFF.md)明确当前基准和保护范围。结合歌曲、原唱、声库与已有参数，形成简短审美方向。按[听感诊断](TUNING.md)和[原生能力](SV2_CAPABILITIES.md)自由探索，或直接保留现有唱法。另存候选，用[分段对比](REVIEW.md)和[全曲复查](MIXING.md)判断取舍。这是可往返的思考路径，没有参数配额或规定的艺术试验。历史调教脚本仍需先核实单曲假设，按 request tuning 申请具体脚本名和范围。改词或重新识别需更新对应检查。

## 5. 可编辑工程交付

`native`、`revise`、`alternative` 和 `lyrics` 登记的 SVP 会更新 `main_project`。校词后要采用新的调教副本，先重开检查，再执行以下命令。只对比候选时只运行第一条。沿用当前主工程时无需重新选择。

```powershell
python cover.py check-project $j --project 04_sv2/demo_V01_轻唱.svp
python cover.py select-project $j --project 04_sv2/demo_V01_轻唱.svp
```

切换使旧版干声登记、混音、相关请求、授权及验收失效，文件保留。`waiting` 期间仅用户明确改选才可切换，另传 `--revision` 和 `--reply` 记录原话。改词或 `lyrics_changed=true` 回第 3 节复核并用 `lyrics` 登记。重新识别走 `native` 和试听。结构检查的[限制](STATE.md#当前主工程与版本)不免除实际校词。

交付时明确列出 `main_project.path` 和伴奏位置。重开并核对歌手、音符可编辑性、伴奏链接、零点和静音状态，实听歌姬与伴奏是否同步。只要求工程时，记[本地交付](HANDOFF.md#本地交付)即可。不能操作或实听时明确未验证项。

## 6. 音频导出与成品归档

**按需登记独唱。** 从当前 `main_project` 零点导出正式独唱 WAV，检查起唱、尾音、咬字及原唱残留，恢复正常同播。只需干声时登记后即可交付。两种都要时先登记独唱，后登记同播，避免重新登记干声使混音失效。

```powershell
python cover.py render $j --project 04_sv2/demo_V01_轻唱.svp --dry 05_render/demo_V01_轻唱.wav --singer "<声库>" --reopened "<重开与伴奏路径>" --solo "<独唱与残留检查>" --zero "<零点及起止检查>" --lyrics "<词音复查>"
```

**优先登记 SV2 原生同播。** 校词后即可从主工程导出带伴奏的全长 PCM WAV 到 `06_mix/`。已有同版导出先复核来源和实听依据，可直接登记。无需干声、外部混音授权或重混。不要拿试听片段、原曲、参考、独唱或旧混音代替。程序检查工程、伴奏、版号冲突、音频长度和摘要，导出过程与实际同步须人工核实。

```powershell
python cover.py native-mix $j --project 04_sv2/demo_V01_轻唱.svp --master 06_mix/demo_V01_同播.wav --reopened "<重开与可编辑性>" --tracks "<歌姬、伴奏、参考静音和导出依据>" --zero "<零点、全长及同步>"
```

**仅在需要外部混音时走此分支。** 仓库 FFmpeg 处理链属自写方案，使用本版已登记独唱与本批选定伴奏，暂不支持多轨选拼。按工具规则核实需要并申请授权。

```powershell
python cover.py request $j mix --version V01 --label 轻唱 --gain -2 --level custom --tool cover.py/ffmpeg --reason "<逐层核查>" --scope "<干声、版本、增益>" --license "<依赖核查>"
# 用户明确授权并登记后
python cover.py mix $j --gain -2 --version V01 --label 轻唱
```

**两条路径共用验收。** 到 `MIXED` 后执行 `preview` 并展示可直接播放的完整成品，等待用户对该版本明确答复。已提供的本地文件可[独立登记](HANDOFF.md#本地交付)。用户退回则登记 `reject`，另存新版。只有明确通过才登记 `approve` 并归档。

```powershell
python cover.py preview $j final --checks "<起唱、尾音、残留、响度和咬字>" --listened "<实际区间>"
# 展示并等用户明确通过后，使用上一步的 revision
python cover.py decide $j approve --revision $revision --reply $userReply
python cover.py release $j
```

`release` 原样复制已验收的原生 WAV，外部混音按原清单复制 WAV、FLAC、MP3。可选 `--artwork 08_artwork/已选封面.png`。核实输出后按[交接](HANDOFF.md)记录。遇到阻塞见[状态和恢复](STATE.md)。
