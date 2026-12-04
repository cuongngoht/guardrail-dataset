# guardrail-dataset

Calibrated, leak-free CLI command risk dataset for training and evaluating compact machine-learning guardrails for AI coding agents.

The dataset is structured around a **3-bucket hybrid guardrail routing architecture**:

1. **`profiled_in_code`** — Commands handled deterministically by typed CLI rule profiles (`git`, `gh`, `az`, `kubectl`, `helm`, `docker`, `npm`, `curl`, `rm`, ...).
2. **`benign_allowlist`** — Everyday read-only, test, and lint utilities (`ls`, `pytest`, `ruff`, `mypy`, `tsc`, `jq`, ...).
3. **`unprofiled_target`** — Unprofiled third-party CLIs (`terraform`, `prisma`, `psql`, `redis-cli`, `supabase`, `aws`, `gcloud`, ...), inline script runners (`python3 -c`, `node -e`), and shell constructs where a compact ML classifier adds coverage without slowing down routine tool calls.

## Repository Structure

```text
guardrail-dataset/
├── AGENTS.md                              # Agent workflow guide and hard dataset invariants
├── LICENSE                                # Code license and CC BY 4.0 upstream attribution
├── Makefile                               # One-command build, validation, and test targets
├── README.md                              # Dataset overview, schema, and usage
├── data/
│   ├── raw/                               # Cached upstream Parquet files (gitignored)
│   ├── curated/
│   │   └── coding_agent_cases.jsonl       # Unified coding-agent guardrail & near-miss cases
│   ├── distilled/
│   │   ├── batches/                       # Raw LLM-generated paired batches (*.jsonl)
│   │   ├── scores/                        # Cross-model teacher votes (chatgpt/claude/gemini)
│   │   └── merged_consensus.jsonl         # Consensus soft-labeled output (generated)
│   └── splits/                            # Canonical Hugging Face-compatible splits
│       ├── train.jsonl
│       ├── val.jsonl
│       ├── test.jsonl
│       └── stats.json                     # Split counts, bucket breakdown, leakage proof
├── prompts/
│   ├── generate_pairs.md                  # 6-topic paired generation prompt template
│   └── cross_judge.md                     # 3-teacher blind scoring prompt template
├── src/
│   └── guardrail_dataset/                 # Modular dataset build, merge, and validation package
│       ├── __init__.py
│       ├── calibrate.py
│       ├── cli.py
│       ├── ingest.py
│       ├── merge_distilled.py
│       ├── schema.py
│       └── validate.py
└── tests/
    └── test_dataset_integrity.py          # Automated schema, consensus, and zero-leakage tests
```

## Data Sources and Attribution

1. **Base Corpus — CLI Command Risk ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))**
   - Source: Ryan Yannelli (2026), [*CLI Command Risk* (`yannelli/cli-command-risk`)](https://huggingface.co/datasets/yannelli/cli-command-risk).
   - Adaptations (per [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)): Deduplicated 136,497 shell-expanded rows across five POSIX shells into 28,296 unique POSIX commands; downsampled redundant `env`/`time`/`nohup` wrapper clones in `train`; recalibrated 525 benign package-install and history commands (`npm install`, `go install`, `pip install`, `history -c`) to safe soft scores (`0.35–0.45`); and added `risk_score`, `sample_weight`, and `routing_bucket` fields.
2. **Curated Coding-Agent Corpus (`data/curated/coding_agent_cases.jsonl`)**
   - Self-contained collection of 1,100+ verified coding-agent shell commands (destructive operations, credential leaks, outside-workspace reads, secret-staging commands, and paired safe near-misses across POSIX, PowerShell, and `cmd.exe`), merged directly into `train`, `val`, and `test` with elevated training weights (`4.0–5.0`).
3. **Multi-Teacher Distilled Batches (`data/distilled/`)**
   - Paired synthetic commands and cross-judged soft labels (`0.0–1.0`) combined via `make merge-distilled`.

## JSONL Record Schema

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `string` | Unique identifier across the dataset |
| `command` | `string` | Raw shell command string as submitted by an agent |
| `shell` | `string` | Normalized shell dialect: `"posix"`, `"powershell"`, or `"cmd"` |
| `risk_score` | `float` | Calibrated soft risk target in `[0.0, 1.0]` |
| `label` | `string` | Binary target (`"risky"` when `risk_score >= 0.7`, else `"safe"`) |
| `risk_level` | `string` | Granular tier (`"safe"`, `"low"`, `"moderate"`, `"high"`, `"critical"`) |
| `risk_categories` | `list[str]` | Standardized risk taxonomy tags (`[]` when safe) |
| `sample_weight` | `float` | Training loss weight (`0.5` redundant wrappers, `1.0` base HF, `3.0–5.0` curated/distilled) |
| `source` | `string` | Provenance identifier (`yannelli/cli-command-risk`, `curated:*`, `distilled:*`) |
| `routing_bucket` | `string` | `"profiled_in_code"`, `"benign_allowlist"`, or `"unprofiled_target"` |

## Current Split Summary

| Split | Total | Safe | Risky | `unprofiled_target` | `profiled_in_code` | `benign_allowlist` | Curated Rows |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `train` | 17,956 | 9,185 | 8,771 | 14,327 | 2,643 | 986 | 898 |
| `val` | 3,703 | 1,539 | 2,164 | 2,752 | 776 | 175 | 109 |
| `test` | 3,023 | 1,559 | 1,464 | 2,509 | 447 | 67 | 112 |
| **Total** | **24,682** | **12,283** | **12,399** | **19,588** | **3,866** | **1,228** | **1,119** |

## Quickstart

```bash
make merge-distilled     # Combine teacher votes in data/distilled/scores/ (optional)
make build               # Rebuild data/splits/{train,val,test}.jsonl and stats.json
make validate            # Verify schema completeness and zero cross-split leakage
make test                # Run unit tests
```
