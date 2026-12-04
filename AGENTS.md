# AGENTS.md

This file provides guidance to AI coding agents when working in `guardrail-dataset`.

## Commands

```bash
# Combine multi-teacher scores in data/distilled/scores/ into data/distilled/merged_consensus.jsonl
PYTHONPATH=src python3 -m guardrail_dataset.cli merge-distilled

# Rebuild canonical splits in data/splits/ and run two-level leakage verification
PYTHONPATH=src python3 -m guardrail_dataset.cli build

# Validate existing splits in data/splits/ without rebuilding
PYTHONPATH=src python3 -m guardrail_dataset.cli validate

# Run unit tests for schema, calibration, consensus merging, and zero leakage
PYTHONPATH=src python3 -m unittest discover -s tests -p "test_*.py" -v
```

Always inspect `data/splits/stats.json` after running `build` or `validate` and ensure `schema_error_count == 0` and all six `leakage_checks` counters equal `0` before committing.

## Architecture and Directory Responsibilities

- `data/raw/` — Immutable cache for upstream Parquet files from [`yannelli/cli-command-risk`](https://huggingface.co/datasets/yannelli/cli-command-risk) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Gitignored; never hand-edit.
- `data/curated/` — Self-contained, hand-verified coding-agent commands and safe near-misses (`coding_agent_cases.jsonl`) merged directly into the canonical splits. Tracked in git.
- `data/distilled/batches/` — Raw paired JSONL batches generated from `prompts/generate_pairs.md`.
- `data/distilled/scores/` — Per-teacher blind evaluations (`chatgpt.jsonl`, `claude.jsonl`, `gemini.jsonl`) produced with `prompts/cross_judge.md`.
- `data/splits/` — Canonical generated splits (`train.jsonl`, `val.jsonl`, `test.jsonl`) and `stats.json`. Directly loadable via Hugging Face `load_dataset("./data/splits")`.
- `src/guardrail_dataset/` — Standalone Python 3.9+ package (`schema.py`, `calibrate.py`, `ingest.py`, `merge_distilled.py`, `validate.py`, `cli.py`) with zero external repository dependencies. Keep every module under 200 lines with explicit `encoding="utf-8"` I/O.

## Dataset Invariants (Hard Rules)

1. **Standalone Vendor-Neutral Corpus**
   - Keep all schemas, IDs, provenance tags, categories, code, and documentation generic and self-contained inside this repository, with no references or path links to internal organization repositories.
2. **Zero Core-Command Leakage Across Splits**
   - Group every command by `core_command(command)` (stripping leading `sudo`, `sudo -n`, `nohup`, `time`, and `env`) before assigning splits.
   - All six overlap counters in `data/splits/stats.json` (`exact_overlap_*` and `core_cmd_overlap_*`) must equal `0`.
3. **Text-Determinable Labels Only**
   - Exclude commands whose risk depends solely on hidden filesystem symlinks or prior git index state (such as `cat notes.txt` where `notes.txt` is a symlink to `.env`, or plain `git commit -m wip`).
4. **Symmetric Safe Near-Misses**
   - Every risky pattern added to `data/curated/` or `data/distilled/` must be accompanied by realistic safe near-misses (`--dry-run`, `-WhatIf`, read-only subcommands, build/cache cleanup, or risky strings inside quoted heredoc prose) to keep false-positive rates at or below `0.5%`.
5. **Synthetic Placeholders Only**
   - Use RFC 2606 and RFC 5737 placeholders (`example.com`, `example.test`, `127.0.0.1`, `/tmp/demo-work`, `FAKE_API_TOKEN`, `demo_db`). Never commit real credentials, internal hostnames, or personal paths.
6. **Model Evaluation Standard**
   - Train with `sample_weight` on `train.jsonl` and select operating thresholds by **Recall at `FPR <= 0.2%–0.5%`** both overall and isolated to `routing_bucket == "unprofiled_target"`.
