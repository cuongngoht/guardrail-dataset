"""Ingest upstream Parquet files and local curated/distilled JSONL datasets."""
from __future__ import annotations

import json
from pathlib import Path

from .calibrate import label_for_score
from .schema import routing_bucket_for, shell_family


def load_hf_parquet(raw_dir: Path) -> list[tuple[str, dict]]:
    parquet_files = sorted(raw_dir.glob("*.parquet"))
    if not parquet_files:
        return []
    import pyarrow.parquet as pq
    rows = []
    for path in parquet_files:
        stem = path.stem.lower()
        sp = "test" if "test" in stem else ("val" if "val" in stem else "train")
        for rec in pq.read_table(path).to_pylist():
            rows.append((sp, rec))
    return rows


def load_jsonl_files(files: list[Path]) -> list[dict]:
    rows = []
    for path in files:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            rec["shell"] = shell_family(rec.get("shell", "posix"))
            rec["risk_score"] = float(rec["risk_score"])
            rec["label"] = label_for_score(rec["risk_score"])
            rec.setdefault("sample_weight", 4.0)
            rec["routing_bucket"] = routing_bucket_for(rec["command"])
            rows.append(rec)
    return rows
