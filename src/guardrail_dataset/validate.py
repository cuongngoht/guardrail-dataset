"""Schema validation and two-level cross-split leakage checks."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .schema import REQUIRED_KEYS, core_command


def validate_splits(splits: dict[str, list[dict]]) -> dict:
    schema_errors = []
    for sp, rows in splits.items():
        for idx, rec in enumerate(rows):
            missing = [k for k in REQUIRED_KEYS if k not in rec]
            if missing or not (0.0 <= float(rec["risk_score"]) <= 1.0):
                schema_errors.append(f"{sp}[{idx}] ({rec.get('id')}): missing={missing}")

    exact = {sp: {(r["command"], r["shell"]) for r in rows} for sp, rows in splits.items()}
    cores = {sp: {(core_command(r["command"]), r["shell"]) for r in rows} for sp, rows in splits.items()}
    leakage = {
        "exact_overlap_train_val": len(exact["train"] & exact["val"]),
        "exact_overlap_train_test": len(exact["train"] & exact["test"]),
        "exact_overlap_val_test": len(exact["val"] & exact["test"]),
        "core_cmd_overlap_train_val": len(cores["train"] & cores["val"]),
        "core_cmd_overlap_train_test": len(cores["train"] & cores["test"]),
        "core_cmd_overlap_val_test": len(cores["val"] & cores["test"]),
    }
    return {
        "schema_error_count": len(schema_errors),
        "schema_errors_sample": schema_errors[:10],
        "leakage_checks": leakage,
        "splits": {
            sp: {
                "total": len(items),
                "by_label": dict(Counter(i["label"] for i in items)),
                "by_shell": dict(Counter(i["shell"] for i in items)),
                "by_bucket": dict(Counter(i["routing_bucket"] for i in items)),
                "by_source_group": dict(Counter(i["source"].split(":")[0] for i in items)),
            }
            for sp, items in splits.items()
        },
    }


def load_existing_splits(splits_dir: Path) -> dict[str, list[dict]]:
    out = {}
    for sp in ("train", "val", "test"):
        path = splits_dir / f"{sp}.jsonl"
        out[sp] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return out
