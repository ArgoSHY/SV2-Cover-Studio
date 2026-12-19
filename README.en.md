# SV2 Cover Studio

[简体中文](README.md) · **English** · [Credits and licenses](docs/THIRD_PARTY.md) · [Advanced workflow](docs/WORKFLOW.md)

Prepare audio for **Synthesizer V Studio 2 Pro**, edit a vocal performance, then mix a zero-aligned vocal render with the backing track. Keep every intermediate file so you can compare takes or change singers later.

**First public snapshot · Tested on Windows x64 · Japanese first**<br>
One Japanese cover with HALO AI 2 has gone through separation, lyric review, tuning, retakes and mixing. The reusable CLI handles preparation, one supported separation model and basic mixing. Note extraction, singer selection, saving and rendering still require the editor. The V9 experiments depend on a specific song and are not a general automatic cover generator.

```text
Audio + optional LRC → stems → SV2 Voice-to-MIDI → lyric and score corrections → take selection → fine tuning → solo WAV from zero → mix → review
```

## Choose how to work

| Environment | Start here | Who operates SV2? |
| --- | --- | --- |
| **Codex** | Open the project root. Read [AGENTS.md](AGENTS.md), run the checks below and optionally enable the project MCP server. | Codex can assist with import, saving and export when desktop control is available. Otherwise use the third row. |
| **Other agents with Computer Use** | Use the same CLI and JSON output. Configure MCP for your client or use `node scripts/synthv/bridge.mjs`. | The agent checks the active project before editing and saves each revision separately. |
| **Agents without Computer Use or terminal users** | Prepare the audio locally. MCP optionally reads and edits supported project data. | A person completes the three editor steps below and returns the exported WAV path. |

Suggested first prompt for Codex:

> Read README.en.md and AGENTS.md. Run doctor, inspect work/demo/00_original and reuse aligned stems if available. Keep the job path. At each editor handoff report the current project, input files and next action. Never overwrite a project, upload media or publish a mix automatically.

The CLI requires no Codex subscription, LLM API or cloud account. Check the file and audio sharing settings of any external agent you choose.

## First run

Run from the repository root. Use Python 3.10+ and FFmpeg with libmp3lame. Add FFmpeg to PATH or set `FFMPEG` to its executable. Install and license SV2 Pro and a voice database separately for editing and synthesis.

```sh
python cover.py doctor
python tests/smoke.py
```

Check that `ffmpeg` is a path. `separator: null` means the optional external CLI is missing. It does not block the built-in MDX route. The smoke test uses generated tones to check file handling and mixing.

Place audio you have permission to use in `work/demo/00_original/` with an optional LRC. **Choose one** route below. Every `prepare` creates a version. Read the last JSON line and replace `work/demo/v001` throughout with the actual `job` path.

### A · You already have aligned stems

```sh
python cover.py prepare work/demo/00_original/song.mp3 --vocal work/demo/00_original/vocal.wav --backing work/demo/00_original/backing.wav
```

Both stems must start at the same zero and match the source length within 100 ms.

### B · You have the full song only

Use an isolated environment for the [MDX dependencies](requirements/requirements-mdx.txt). Review the terms at the [UVR model release](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) and obtain `UVR-MDX-NET-Inst_HQ_3.onnx` separately. Place it in `models/`. The script checks its SHA-256.

```sh
python -m pip install --target .local/pkgs -r requirements/requirements-mdx.txt
python cover.py doctor
python cover.py prepare work/demo/00_original/song.mp3
python cover.py separate work/demo/v001
```

Both `mdx_runtime` and `hq3_model` should be true. `converted` means transcoding only. `sv2` means the stems are ready for the editor. Listen for backing vocals or leakage in `02_stems/`.

### Editor handoff and mix

1. Import `02_stems/reference.wav` and `02_stems/backing.wav` from time zero. Select a singer and language. Use [Voice-to-MIDI](https://sv2.docs.dreamtonics.com/en/voice-to-midi) on the reference.
2. Save the raw transcription. Compare each line with the lyric file or published lyrics for the same recording. Check repeats and wordless endings against the vocal. Correct pronunciation, pitch and rhythm, then compare the original take with any AI retakes. Save the selected project under `04_sv2/` and export a solo reference before fine tuning. For later local fixes, render again and listen through the preceding, edited and following phrases with and without backing before accepting the change. See [advanced workflow](docs/WORKFLOW.md) for Japanese review and MCP.
3. Mute the reference and backing. [Render](https://sv2.docs.dreamtonics.com/en/render) only the synthesized solo from project zero, including leading silence, to `05_render/lead.wav`.

```sh
python cover.py mix work/demo/v001 work/demo/v001/05_render/lead.wav --gain -2 --version V06B --label LaughMelody
```

`--gain` adjusts the vocal in dB. Find WAV, FLAC and MP3 in `06_mix/V06B_LaughMelody/demo_V06B_LaughMelody.*`. Use a distinct version for each take. Omitting the version selects the next number. Omitting the label uses the vocal filename stem and gain. Versioned releases keep the title, version and label on audio and cover files. Check the entrance, last syllable, pronunciation, volume jumps and original-vocal leakage. Copy only approved exports to `07_final/`.

## Local files

```text
work/demo/
  00_original/           Read-only source, lyrics and supplied stems
  v001/
    job.json             Stage and paths
    01_audio/            Normalized file format
    02_stems/            Reference and backing
    03_analysis/         Pitch, lyric review, MIDI and phrase data
    04_sv2/              Project snapshots and per-song settings
    05_render/           Stems rendered from zero
    06_mix/              Listening copies
    07_final/            Approved masters
```

Create folders as needed. External inputs use `work/_runs/`. Move the whole job together and check linked audio paths after moving it.

## Repository layout

Run `cover.py` from the root. [scripts](scripts/) groups separation, analysis, lyrics, SynthV integration, tuning and mixing by task. See [docs](docs/), [dependencies](requirements/), [tests](tests/) and [extras](extra/).

## Contributing

Forks are welcome. Useful contributions include song-independent phrasing, multilingual pronunciation and voice profiles. Run `python tests/smoke.py`, `git status --short` and `git diff --cached --name-only` before committing. Keep songs, lyrics, voice databases, projects, weights, personal settings and credentials out of Git.

Original code is available under [MIT](LICENSE). See [third-party terms and acknowledgements](docs/THIRD_PARTY.md). This independent community project is unaffiliated with Dreamtonics.

## Continuing on another computer

Start with [agent onboarding](docs/agents/QUICKSTART.md) (Chinese). The repository includes cover, tuning and review skills. Run [scripts/handoff.py](docs/agents/HANDOFF.md) to record progress locally. Transfer private song folders separately.

## Extra · Cover artwork

Use [$sv2-artwork](.agents/skills/sv2-artwork/SKILL.md) on request. The [offline helper](extra/artwork/README.md) extracts embedded artwork and prepares a brief. Search and image generation require a capable agent or manual tools.

## Local intake and release copies

Run `python cover.py archive` to move root audio and matching lyrics into `work/<title>/00_original/` after byte verification. Preparing a root song also archives that song. Use matching stems such as `Artist - Title.mp3` and `Artist - Title.lrc`. Recording an approved master under `07_final/` via handoff copies matching formats and the selected cover to the song folder. Run `python cover.py release work/demo/v001` to restore copies from the latest approval. Conflicts stop without overwriting. Nothing is uploaded.
