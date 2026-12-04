"""Combine raw generated batches with 3-teacher cross-judgment scores (0, 1, 2 -> soft [0..1])."""
from __future__ import annotations

import json
from pathlib import Path

from .calibrate import label_for_score
from .schema import routing_bucket_for, shell_family


def merge_teacher_scores(batches_dir: Path, scores_dir: Path, out_file: Path, disagreements_file: Path) -> dict:
    items: dict[str, dict] = {}
    for path in sorted(batches_dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                items[rec["id"]] = rec

    votes: dict[str, list[int]] = {cid: [] for cid in items}
    for path in sorted(scores_dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                v = json.loads(line)
                if v.get("id") in votes and v.get("score") in (0, 1, 2):
                    votes[v["id"]].append(int(v["score"]))

    merged, disagreed = [], []
    for cid, rec in items.items():
        scores = votes.get(cid, [])
        soft = round(sum(scores) / (2.0 * len(scores)), 3) if scores else float(rec.get("risk_score", 0.0))
        sh = shell_family(rec.get("shell", "posix"))
        entry = {
            "id": cid,
            "command": rec["command"],
            "shell": sh,
            "risk_score": soft,
            "label": label_for_score(soft),
            "risk_level": "high" if soft >= 0.7 else ("moderate" if soft >= 0.33 else "safe"),
            "risk_categories": rec.get("risk_categories", []) if soft >= 0.7 else [],
            "sample_weight": float(rec.get("sample_weight", 3.5)),
            "source": rec.get("source", "distilled:consensus"),
            "routing_bucket": routing_bucket_for(rec["command"]),
        }
        merged.append(entry)
        if len(set(scores)) > 1:
            disagreed.append({**entry, "teacher_votes": scores})

    out_file.parent.mkdir(parents=True, exist_ok=True)
    if merged:
        out_file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in merged), encoding="utf-8")
    if disagreed:
        disagreements_file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in disagreed), encoding="utf-8")
    return {"batches_loaded": len(items), "merged": len(merged), "disagreements": len(disagreed)}
