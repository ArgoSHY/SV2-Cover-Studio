# SV2 Cover Studio

[简体中文](README.md) · [Agent instructions](AGENTS.md) · [CLI and review schema](docs/agents/PIPELINE.md) · [Licenses](docs/THIRD_PARTY.md)

Local workflow for Synthesizer V Studio 2 Pro. Use Python 3.10+ and FFmpeg with libmp3lame. Install the editor, authorized voices and approved model separately. No paid API is required. Keep private media under work/ and never upload it.

```powershell
python cover.py doctor
python -m unittest discover -s tests
python tests/smoke.py
python cover.py prepare work/demo/00_original/song.mp3
python cover.py next work/demo/v001
```

Run from the repository root. Use archive first for new root audio. Replace v001 with the returned job. Each prepare creates a new batch and only converts the recording. Tests are isolated synthetic checks. Null means missing. The retired separator adapter is optional. Check mdx_runtime and hq3_model for HQ3.

Local music videos are valid prepare inputs. Use --audio-track 1 for the second audio stream. Agents may look up and download permitted matching LRC, original audio and official backing from public sources. Keep provenance locally. After separation, register an aligned official backing with official before preview. Only use --use-official on the stems decision if the user explicitly chooses it.

1. Separate vocals before opening SV2, even with an official backing. Run separate directly with the default UVR HQ3 pipeline. No per-job tool approval is needed. Reuse local assets or fetch missing weights and pinned runtime packages. The model checksum must match. Present an inline comparison of the same excerpt in the original, isolated voice and backing, plus both full stems. Stop for explicit user approval.
2. Import both tracks from zero into a new project. Save the native Voice-to-MIDI snapshot and diagnostic solo. Existing scores are optional references only after this step. Present a playable comparison and wait for a second user decision. For persistent severe failures, research mature community projects and compare them with GAME (L2.1). Prefer GAME (L2.2) unless another tool better fits the recording. Keep SOME (L2.3) as backup. Record --research and --game-comparison. Public research is allowed before approval. Installation, model downloads and trials require explicit approval.
3. Review every lyric line against the recording, including phonemes, repeats and the ending. Verify pitch and timing. Any language is supported by manual review. Japanese tools are optional. Preserve the base, then tune freely.
4. Verify the reopened project and solo render from zero. Register the dry track, obtain scoped mixer authorization, review the mix and wait for final user approval. Only release copies accepted files to 07_final and the local song folder. Handoff records progress separately.

Use native SV2 capabilities first where applicable, then mature open-source tools, then custom implementations. Check the UI if MCP lacks a capability. Obtain explicit user approval before every downgrade, including trials. Never infer approval from silence. See [state and recovery](docs/agents/STATE.md) and [editor setup](docs/WORKFLOW.md). Legacy projects stay read-only. The CLI cannot authenticate human statements or police direct editor access.

Original code is [MIT licensed](LICENSE). This independent project is unaffiliated with Dreamtonics.
