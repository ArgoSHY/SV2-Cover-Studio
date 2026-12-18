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
- `scripts/synthv/prepare_import.py` 只检查导入计划。`scripts/synthv/write_draft.py` 会写入占位歌词。仅适用于 `scripts/analysis/melody.py` 生成的同版 JSON/MIDI 和未保存、停止播放、120 BPM 的空白单歌声轨工程。
- `scripts/synthv/prepare_import.py` checks the import plan. `scripts/synthv/write_draft.py` writes placeholder syllables to a blank, stopped, unsaved 120 BPM project with one vocal track. It expects matching JSON and MIDI from `scripts/analysis/melody.py`. Save manually.

## 日语校词 · Japanese review

先另存原生 Voice-to-MIDI 工程，120 BPM、单主唱组、零偏移。LRC 每行一个时间标签。<br>
Save a native Voice-to-MIDI snapshot first. This experiment assumes 120 BPM, one lead group at zero offset and one timestamp per LRC line.

```sh
python -m pip install --target .local/ja -r requirements/requirements-ja.txt
python scripts/lyrics/ja_review.py work/demo/v001/04_sv2/native.svp work/demo/00_original/song.lrc work/demo/v001/04_sv2/reviewed.svp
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

上述实验包含特定歌曲的时间、轨道布局、版本名及音符编号，依赖未发布的私人 JSON 和工程。请在副本上适配。SVP 直接编辑依赖文件格式，需在编辑器复核。基础混音请用 `cover.py mix`。<br>
These scripts assume song-specific timing, track layouts, filenames and note indices. Private JSON and projects are excluded. Adapt on copies and verify direct SVP edits in the editor. Use `cover.py mix` for general work.

`scripts/separation/separate.ps1` 和 `prepare --model` 是可选的外部 CLI 实验，未纳入核心验证。外部 CLI 可能下载权重。<br>
The legacy `scripts/separation/separate.ps1` and `prepare --model` adapters are outside the tested core. The external CLI may download weights. Review dependencies and model terms before enabling it.
