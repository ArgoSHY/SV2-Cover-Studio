# Vocal2Midi 扒谱备选

SV2 原生 Voice-to-MIDI 仍排第一。安装和离线自检不授予任何歌曲的试跑许可。遵循[原生失败后的审批与登记](PIPELINE.md#原生扒谱严重失败时的开源选型)，只使用已验收且获准的分离人声。外部命令不会修改 job、检查授权或登记结果。每次使用新输出目录，保留原生快照。

## 获准后使用

在仓库根目录运行。下列变量分别代表获准片段、新候选目录和同版本 UTF-8 纯文本歌词。带时间戳的 LRC 先另存去除时间戳的副本。按曲目选择一条命令，避免使用同一目录重复执行。

```powershell
# 日语，给定歌词，使用神经网络读音和 TiFA 对齐
.\scripts\vocal2midi.cmd "$audio" -o "$out" --language ja --lyrics-file "$lyrics" --japanese-g2p kashi-g2p-onnx --aligner tifa --pitch-curve --formats mid svp
# 日语或普通话，没有可用文本时自动识别
.\scripts\vocal2midi.cmd "$audio" -o "$out" --language ja --japanese-asr romaji --aligner tifa --pitch-curve --formats mid svp
.\scripts\vocal2midi.cmd "$audio" -o "$out" --language zh --chinese-asr pinyin --aligner tifa --pitch-curve --formats mid svp
# 只提取音符
.\scripts\vocal2midi.cmd "$audio" -o "$out" --no-lyrics --no-pitch-curve --formats mid svp
```

日语或普通话可将对应 ASR 参数值改为 `qwen`。英语和粤语使用 `--language en` 或 `--language yue`。HubertFA 使用 `--aligner hfa`。按授权范围选用，切换模型时记录差异。需要图形界面时运行 `.\scripts\vocal2midi.cmd --gui`，核对 GUI 保存的模型路径。SVP 必须在 SV2 副本里复核零点、速度、漏音和歌词。按流程登记 alternative、展示同段试听并等待确认，自动识别不免除逐句校词。

**检查是否真的带词。** 给了歌词文件仍可能出现 `no usable ASR text`、`missing or empty alignment`、`without lyrics`。即使退出码为零，也要核对导出歌词、对齐覆盖范围和日志。若目标是带词扒谱，出现上述情况就暂停并报告涉及片段，不能将纯音符结果当作带词成功。

## 同段比较不同模式

按获准范围和实际疑点选用，记录开关、语言、模型、对齐器与区间。使用同一分离人声、零点和试听条件。

| 方向 | 可以回答的问题 | 重点复核 |
|---|---|---|
| 同版文本或 ASR 配合对齐 | 在歌词约束下，字句与音符能否对上 | 重复、无词吟唱、弱起和跨音延续。ASR 另查错词 |
| `--game-first` | 先独立提取音符再映射歌词，节奏和旋律是否更合适 | 漏音、碎音、快句与字音错位。此为 Vocal2Midi 内部选项 |
| `--no-lyrics` | 去掉文本因素后，音高与有声段覆盖是否改变 | 只作纯音符诊断，歌词覆盖不能记为通过 |

共同有声区的音准与参考人声的覆盖率分列，写清分母、八度错误、漏句和未评估处。再查节奏、碎音、重复音节与歌词覆盖。音准变好可能同时漏唱更多。没有可靠有声标注时列真实复听时间，避免报虚假精度。单曲结论只写入该曲记录。

## Windows x64 新机安装

使用独立 CPython 3.12。将 [Vocal2Midi 固定源码](https://github.com/Xiantaidu/Vocal2Midi/tree/1f12dd11d0e55cf37d50b5513b134d759aa50d29) 放到 `.local/vocal2midi/Vocal2Midi-main`，保留随附 FFmpeg 和许可文件。确认源码根目录直接包含 `app_fluent.py`。本地环境、模型均不随 Git 迁移。

```powershell
$d = ".local/vocal2midi"
$src = "$d/Vocal2Midi-main"
py -3.12 -m venv "$d/full"
$py = "$d/full/Scripts/python.exe"
& $py -m pip install -i https://mirrors.aliyun.com/pypi/simple/ -r requirements/requirements-vocal2midi-win.txt
& $py -m pip check
& $py -m unidic download 3.1.0+2021-08-31
& $py "$src/scripts/download_game_runtime.py"
```

依赖版本见[Windows 清单](../../requirements/requirements-vocal2midi-win.txt)。本机使用提供 `pyopenjtalk` 接口的 pyopenjtalk-plus 预编译包。使用 onnxruntime-directml，避免同一环境再装普通 onnxruntime。GAME 使用上游脚本固定的全精度 game.cpp v0.2.0 Vulkan 包，独立于 ONNX 的设备选择。

以下目录以源码下的 `models/` 为根。下载前核对版本及许可，按 GitHub 发行资产 digest 或 Hugging Face LFS SHA-256 校验，保留各自的说明和署名。不要把压缩包文件名作为额外目录层级。

| 目录 | 上游与文件 |
| --- | --- |
| `romajiASR` | [RomajiASR v1.0.0](https://github.com/Xiantaidu/RomajiASR/releases/tag/v1.0.0) 的 model_onnx.zip |
| `pinyinASR` | [PinyinASR v1.0.0](https://github.com/Xiantaidu/PinyinASR/releases/tag/v1.0.0) 的 model_onnx.zip，两个同名包分开保存 |
| `kashi-g2p-onnx` | [kashi-g2p v1.1.0](https://github.com/Xiantaidu/kashi-g2p/releases/tag/v1.1.0) 的 model.onnx 和 lexicon.txz，词典保持压缩 |
| `1218_hfa_model_new_dict` | [HubertFA v0.0.7](https://github.com/wolfgitpr/HubertFA/releases/tag/v0.0.7) 整个同名目录，VERSION 为 5 |
| `RMVPE` | [rmvpe.onnx](https://huggingface.co/lj1995/VoiceConversionWebUI/blob/main/rmvpe.onnx)，SHA-256 为 `5370e71ac80af8b4b7c793d27efd51fd8bf962de3a7ede0766dac0befa3660fd` |
| `Qwen3-ASR-1.7B-dml` | [作者的转换版](https://huggingface.co/xian-taidu/Qwen3-ASR-1.7B-DML/tree/ba77390c544ce36b6736d95a1c25adcf4651566c) 中两个 FP16 ONNX 编码器及 F16 GGUF 解码器 |
| `tifa-1.0-onnx` | [TIFA v1.0.0](https://github.com/openvpi/TIFA/releases/tag/v1.0.0) 的 TIFA-1.0.zip，按下文转换 |

Qwen 还需要 [llama.cpp b9453](https://github.com/ggml-org/llama.cpp/releases/tag/b9453) 的 `llama-b9453-bin-win-vulkan-x64.zip`。将除 `ggml-vulkan.dll` 外的 DLL 放到源码下的 `inference/qwen3asr_dml/bin/`。Python 绑定依赖该版本结构布局。本机即使指定 CPU，也会自动发现该 Vulkan 插件并报 `ErrorExtensionNotPresent`。因此 Qwen 解码使用 CPU，保留 GAME 自己的 Vulkan DLL。CLI 入口传入绝对模型路径，避免加载 DLL 时切换工作目录影响查找。

GAME 1.0 与 TiFA 1.0 的上游模型文件均标注 CC BY-NC-SA 4.0。TiFA 上游明确区分模型文件与经其处理的数据。kashi-g2p 的词典与权重适用不同许可。下载、转换或商用前查[许可与致谢](../THIRD_PARTY.md)和实际发行包声明，不提交或擅自再分发权重。

在单独的导出环境中使用[作者的 TIFA 导出器](https://github.com/Xiantaidu/TIFA/tree/32a0a13aebce580844ad1dc281ea11ef1be94f14)。安装其导出依赖，从该源码根目录运行以下命令，变量使用绝对路径。检查点、config.yaml 和 vocabulary.json 同目录。

```powershell
python deploy.py -m "$checkpoint/model.pt" -o "$destination" --opset-version 18
Copy-Item "$checkpoint/assets","$checkpoint/dictionaries" -Destination "$destination" -Recurse
Copy-Item "$src/models/kashi-g2p-onnx/lexicon.txz" "$destination/dictionaries/ja_lexicon.txz"
```

上例中 `$src` 也需转换为绝对路径。目标目录须包含 config.json、vocabulary.json、assets、dictionaries 和 spectrogram、prepare、score、select、model 五个 ONNX 图。本机导出使用 PyTorch 2.8.0、onnx 1.24.0、onnxscript 0.7.2、onnxslim 0.1.101。UniDic 供可选 MeCab 转换器使用，先确认词典就绪，避免首次运行时自动联网。

## 离线验证

在仓库根目录运行 `.\.local\vocal2midi\full\Scripts\python.exe tests/vocal2midi_smoke.py`。可在末尾指定单项或多项，如 `kashi tifa`。测试使用临时合成探测信号，模型分别在子进程加载。GUI 仅验证导入，ASR 只验证调用，不能据此判断真实唱词准确度或改变扒谱顺序。

本机 Windows x64 验证记录如下。迁移后重新执行测试，不沿用本机结论。

- 65 个 Python 包通过依赖检查。UniDic 3.1.0+2021-08-31 整包通过 S3 分段 ETag 和 ZIP CRC 检查，本次记录的 SHA-256 为 `638718c4c63625ab300de4c92c67925d54c0e9e3830009eaa992f29819d59c43`。
- 9 项通过，包括 GAME 导出 MIDI/SVP、RMVPE 有声音高检测、日语读音、RomajiASR、PinyinASR、HubertFA 加载、TiFA 配对文本对齐、Qwen CPU 推理和 GUI 模块导入。测试未操作 SV2，也未验收真实歌曲。
- 单独使用无歌词合成信号和外部文本调用 CLI 时，ASR 返回空结果，最终导出 8 个无歌词音符。只有直接传入配对文本的 TiFA 测试验证了对齐输出。实际带词扒谱仍须检查日志和导出内容。
