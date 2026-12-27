# 进阶工作流 · Advanced workflow

[中文](../README.md) · [English](../README.en.md) · [Licenses](THIRD_PARTY.md)

## SynthV Agent Bridge · optional

推荐在 Windows 上用同一用户运行 SV2 和 MCP。Node.js 20.10+，已测试上游 0.3.2。将审阅过的上游源码放入下列目录，确认版本和安装脚本后运行。<br>
Run SV2 and the bridge as the same Windows user with the same temp directory. Use Node.js 20.10+. Place reviewed [upstream source](https://github.com/SynthVCopilot/synthv-agent-bridge) in the directory below. Check the version (tested with 0.3.2) and install scripts first.

```sh
cd .local/synthv-agent-bridge-main
npm ci
npm run build
npm run install:synthv -- --target "<SV2 scripts folder>"
cd ../..
```

用 SV2 的脚本菜单打开脚本文件夹，将占位符替换为实际路径。安装后重新扫描，启动 **Start SynthV Agent Bridge**。<br>
Find the actual target via **Scripts → Open Scripts Folder**. Replace the placeholder above. Rescan scripts after installation and start **Start SynthV Agent Bridge**.

```sh
node scripts/synthv/bridge.mjs sv_status "{}"
```

确认 `connected` 和 `fresh` 均为 true。Codex 可在信任本项目后使用 `.codex/config.toml`。其他客户端从项目根目录启动 `node .local/synthv-agent-bridge-main/dist/src/cli.js`。<br>
Check that both flags are true. Review the project MCP settings before trusting them in Codex. Other clients can run the Node command above from the repository root.

- 先用 `sv_describe` 查看功能，再核对 `get_project_info` 的文件名。写入前使用同一客户端针对目标查询 `writeIntent`。不要跨进程复用上下文。
- Inspect capabilities with `sv_describe` and verify the filename with `get_project_info`. Query only the intended target with `writeIntent` in the same client before editing. Separate CLI invocations do not share contexts.
历史 draft 写入和自制旋律入口已停用。分离获用户确认后才可进入编辑器。遵循[标准流程](agents/PIPELINE.md)。

## 日语校词 · Japanese review

可选自写模块，先通过扒谱试听、核实许可，并对 ja_review.py 单独取得工具授权。输出不能代替逐句校词报告。先另存原生 Voice-to-MIDI 工程，120 BPM、单主唱组、零偏移。LRC 每行一个时间标签。<br>
Save a native Voice-to-MIDI snapshot first. This experiment assumes 120 BPM, one lead group at zero offset and one timestamp per LRC line.

```sh
python -m pip install --target .local/ja -r requirements/requirements-ja.txt
python scripts/lyrics/ja_review.py work/0001_demo/v001/04_sv2/native.svp work/0001_demo/00_original/song.lrc work/0001_demo/v001/04_sv2/reviewed.svp
```

查看 `03_analysis/ja_review.json`。音符数相同仍可能读错。可在 `03_analysis/ja.json` 指定规则。<br>
Check `03_analysis/ja_review.json`. Counts alone cannot validate sung readings. Optional `03_analysis/ja.json` keys:

| Key | 用途 · Purpose |
| --- | --- |
| `readings` | 单词读音 · word to katakana |
| `substitutions` | 补充唱词 · line substitutions |
| `phrases` | 从 1 开始的行号 · one-based lines, space-separated syllables, underscores within explicit dot-prefixed phonemes |
| `split` | 从 0 开始的音符编号 · zero-based original note indices |
| `exclude` | 排除区间 · time ranges in seconds |

重新扒谱后复核所有索引。Recheck indices after transcription changes.

## 研究代码 · Song-specific experiments

| Files | Scope |
| --- | --- |
| `scripts/tuning/arrange_halo.py`, `scripts/tuning/phrase_halo.py` | 分段与表现曲线 · section layout and expression |
| `scripts/synthv/capture_halo.py`, `scripts/tuning/refine_halo.py`, `scripts/analysis/compare_halo.py` | 音高读取与对照 · pitch sampling, adjustment and comparison |
| `scripts/tuning/take_bank.py` | 多版重唱和选唱 · native take variants and comping |
| `scripts/tuning/breathe_halo.py`, `scripts/mixing/air_mix.py` | 独立 br 轨和参考动态 · synthesized breaths and reference envelope |
| `scripts/mixing/vocal_ride.py`, `scripts/mixing/mix_halo.py` | 人声电平与多轨混音 · level riding and stem mixing |

以上为历史实验，包含歌曲专属假设和私人配置。历史混音、外部分离和自制音符入口已停用。调教脚本需通过基础检查并获对应授权。标准入口见 [PIPELINE](agents/PIPELINE.md)。
