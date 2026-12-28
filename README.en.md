# SV2 Cover Studio

## 🚧 This project is in early development

> **Some features may be incomplete. We can’t yet guarantee a reliable workflow from the original recording to the finished track.**
>
> We’d love for you to try it out! Please report bugs or suggest improvements on [GitHub Issues](https://github.com/ArgoSHY/SV2-Cover-Studio/issues).

[简体中文](README.md) · [Agent instructions](AGENTS.md) · [CLI and review schema](docs/agents/PIPELINE.md) · [Licenses](docs/THIRD_PARTY.md)

Local workflow for Synthesizer V Studio 2 Pro. We recommend **Codex**. Choose a mode explicitly or let the requested deliverable determine it. Keep private media local.

Run commands from the repository root with Python 3.10+. Windows x64 is the primary test platform. The repository scripts require no Codex API key.

The optional [vinyl lyric video renderer](extra/player/README.md) turns local audio, cover art and single-language or bilingual LRC into an MP4 offline. You can supply a separate background and customize its tint and opacity.

## Development Mode

For code, tools, documentation, workflow design and [repository audits](docs/agents/AUDIT.md), inspect relevant sources and tests. Private jobs, production skills, editor access and music tools are unnecessary by default. Run only the checks appropriate to the change. Audio I/O tests use synthetic fixtures and require FFmpeg with libmp3lame.

```powershell
python -m unittest discover -s tests
python scripts/project_audit.py
python tests/smoke.py
```

## Production Mode

**Song production requires a multimodal model with MCP tool calling and native audio understanding.** Before starting, verify that the current session can call MCP tools and listen directly to recordings to assess pitch, timing, diction and dynamics. Transcripts, spectra and loudness readings are supplementary. If either capability is missing, report the limitation and pause production.

`doctor` checks the local environment only. It cannot verify either capability. Wait for the user to approve the separated stems before opening SV2 for the song and checking the [bridge connection](docs/agents/MCP.md).

For making, reviewing or delivering a song and for song retrospectives, use the corresponding production skill. Prepare the editor, authorized voices and FFmpeg separately. For an existing job run `python cover.py resume JOB`. For a new recording in the repository root use the following steps.

```powershell
python cover.py doctor
python cover.py archive --song song.mp3 --title Demo
python cover.py prepare work/0001_Demo/00_original/song.mp3
python cover.py separate work/0001_Demo/v001
```

Run from the repository root. Use the returned directory and job paths. A new project gets a four-digit ID and the actual song title without media labels. Use `new --title Demo` for an empty directory or `archive --song FILE --project FOLDER_NAME` for a known project. Keep existing folders in place. Each prepare creates a new batch and only converts the recording. Tests are isolated synthetic checks. Null means missing. Check mdx_runtime and hq3_model for HQ3.

Local music videos are valid prepare inputs. Use --audio-track 1 for the second audio stream. Agents may look up and download permitted matching LRC, original audio and official backing from public sources. Keep provenance locally. After separation, register an aligned official backing with official before preview. Only use --use-official on the stems decision if the user explicitly chooses it.

1. Separate vocals before opening SV2, even with an official backing. Run separate directly with the default UVR HQ3 pipeline. No per-job tool approval is needed. Reuse local assets or fetch missing weights and pinned runtime packages. The model checksum must match. Present an inline comparison of the same excerpt in the original, isolated voice and backing, plus both full stems. Stop for explicit user approval.
2. Import both tracks from zero into a new project. Save the native Voice-to-MIDI snapshot and diagnostic solo. Existing scores are optional references only after this step. Present a playable comparison and wait for a second user decision. For persistent severe failures, request Vocal2Midi first with --tool Vocal2Midi and --research covering its source and version. If unsuitable, evaluate community options including SOME and record --vocal2midi-comparison. Public research is allowed before approval. Installation, model downloads and trials require explicit approval.
3. Review every lyric line against the recording, including phonemes, repeats and the ending. Verify pitch and timing. Any language is supported by manual review. Japanese tools are optional. Preserve the base, then tune freely.
4. Keep one current editable SVP with live singer notes and the selected backing playing together from zero. Mute the reference. Never replace the singer with a bounced WAV. Reopen and verify the project. Use `check-project` for inspection and `select-project` for a new tuned revision after lyric review. Switching retires earlier audio and approvals. SVP delivery and live playback require neither `render` nor `mix`.
5. Register an existing full SV2 mix with `native-mix`. Use `render` only for a solo export or before an explicitly authorized external mix. Restore live playback after solo export. Present the full master and wait for approval before `release` copies it to `07_final/` and the local song folder. Record the [items handed over](docs/agents/HANDOFF.md#本地交付) separately. Use `resume` to check delivery, approval, archived copies and optional work.

Use native SV2 capabilities first where applicable, then mature open-source tools, then custom implementations. Check the UI if MCP lacks a capability. Obtain explicit user approval before every downgrade, including trials. Never infer approval from silence. See [state and recovery](docs/agents/STATE.md) and [editor setup](docs/WORKFLOW.md). Unmanaged batches stay read-only. The CLI cannot authenticate human statements or police direct editor access.

Prefer one conversation per song with as many review turns as needed. To continue, run `python cover.py resume JOB`. Keep [handoffs](docs/agents/HANDOFF.md) brief and save only facts the ledger cannot recover. Read only the selected source, current batch, song preferences and explicit workspace preferences. Do not search other songs or older batches without a specific request. Check [native capabilities](docs/agents/SV2_CAPABILITIES.md) and tune by ear. The optional [offline review page](docs/agents/REVIEW.md) compares exports and saves feedback separately from approvals.

Normal production does not require a knowledge search, retrospective or repository audit. Append optional [observations](docs/agents/RETROSPECTIVE.md) during production. Use `python scripts/retrospective.py report JOB` for a requested retrospective. Keep song evidence private and distinguish user judgments from hypotheses. [Cleanup](docs/agents/CLEANUP.md) starts with a read-only `python scripts/cleanup.py JOB --scan`. Deletion requires explicit approval of the exact plan.

Original code is [MIT licensed](LICENSE). This independent project is unaffiliated with Dreamtonics.
