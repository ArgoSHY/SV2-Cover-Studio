# Mel-Band RoFormer 人声对比

这是 MDX HQ3 后的第二顺位候选。仅在用户要求比较时运行。已有 HQ3 分轨的受管批次直接用下列命令，保留现有工程、审批、原始分轨和已选伴奏。--start 和 --seconds 仅限对比试听，模型读取整曲。

```powershell
.local/run.cmd doctor
.local/run.cmd compare-mel work/0001_曲名/v001 --revision "<当前修订>" --reply "<明确授权原话>" --start 39 --seconds 12
```

新机可用 python cover.py 代替 .local/run.cmd。实际批次与有声区间按本曲替换。对比顺序与试听方式见[制作流程](PIPELINE.md#可选对比mel-band-roformerkim)。若已存在对比目录，不再生成或覆盖，先检查 comparison.json。默认不会将这组分轨用于制作。

## 独立安装参考

- Windows x64，独立 CPython 3.12 venv 位于 .local/mel/env。不要修改其他软件的 Python 或沿用其他模型的 site-packages。FFmpeg 需可执行。
- 用独立环境的 pip install --only-binary=:all: --no-deps -r requirements/requirements-melband-win.txt 安装[锁定清单](../../requirements/requirements-melband-win.txt)。仅为 Kim 分支准备。audio-separator 0.49.1 声明的 Windows 依赖 diffq-fixed 0.2.4 限非商业，特意不安装，pip check 会报告这项缺失。不要自动补齐或在此环境运行 Demucs。PyTorch 使用 CUDA 12.8 版，驱动及 NVIDIA 组件条款单独管理。ONNX Runtime 为 CPU 版，Kim 的推理由 PyTorch 执行。
- 模型和配置放在 models/melband-kim/。从[作者仓库](https://huggingface.co/KimberleyJSN/melbandroformer)取得 MelBandRoformer.ckpt，保存为 vocals_mel_band_roformer.ckpt。另取[配套配置](https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/vocals_mel_band_roformer.yaml)和[模型索引](https://raw.githubusercontent.com/TRvlvr/application_data/main/filelists/download_checks.json)，保持原文件名。推理前校验权重与 YAML 的 SHA-256。运行时阻止 Python 网络连接。
- [Kim 模型](https://huggingface.co/KimberleyJSN/melbandroformer)与[推理项目](https://github.com/nomadkaraoke/python-audio-separator)均标注 MIT。第三方依赖及配置遵循各自条款。不随 Git 分发模型或运行环境。
- doctor 的 melband_files 只检查文件存在性。可用安装 HQ3 的主解释器运行 python tests/melband_smoke.py 对两个模型做本地合成音集成检查，读取 device、peak_mb 和输出时长。此检查无法判断真实人声质量。
