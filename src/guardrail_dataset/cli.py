"""CLI entrypoint: `build`, `merge-distilled`, and `validate`."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .calibrate import calibrate_hf_risk
from .ingest import load_hf_parquet, load_jsonl_files
from .merge_distilled import merge_teacher_scores
from .schema import WRAPPER_PREFIXES, core_command, routing_bucket_for, shell_family, split_by_core, stable_hash
from .validate import load_existing_splits, validate_splits

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def build_dataset(root: Path, wrapper_keep_pct: int = 15) -> dict:
    data_dir = root / "data"
    splits_dir = data_dir / "splits"
    extra_paths = sorted((data_dir / "curated").glob("*.jsonl"))
    merged_consensus = data_dir / "distilled" / "merged_consensus.jsonl"
    if merged_consensus.is_file():
        extra_paths.append(merged_consensus)
    curated_rows = load_jsonl_files(extra_paths)
    hf_raw = load_hf_parquet(data_dir / "raw")

    hf_unique, seen_hf, core_owner = [], set(), {}
    for sp, rec in hf_raw:
        cmd = rec.get("command", "")
        if isinstance(cmd, str) and cmd.strip() and not cmd.startswith(WRAPPER_PREFIXES):
            core = core_command(cmd)
            if core not in core_owner or sp in ("test", "val"):
                core_owner[core] = sp

    for sp, rec in hf_raw:
        cmd = rec.get("command", "")
        if not isinstance(cmd, str) or not cmd.strip():
            continue
        sh = shell_family(rec.get("shell", "bash"))
        if (cmd, sh) not in seen_hf:
            seen_hf.add((cmd, sh))
            core = core_command(cmd)
            assigned = core_owner.get(core, sp)
            core_owner[core] = assigned
            hf_unique.append((assigned, rec))

    all_hf_cmds = {r["command"] for _, r in hf_unique}
    splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    seen_final = set()

    for rec in curated_rows:
        key = (rec["command"], rec["shell"])
        if key not in seen_final:
            seen_final.add(key)
            core = core_command(rec["command"])
            sp = core_owner.get(core) or split_by_core(rec["command"])
            core_owner[core] = sp
            splits[sp].append(rec)

    dropped_wrappers, recalibrated_safe, hf_kept = 0, 0, 0
    for sp, rec in hf_unique:
        cmd = rec["command"]
        sh = shell_family(rec.get("shell", "bash"))
        if (cmd, sh) in seen_final:
            continue
        redundant = any(cmd.startswith(p) and cmd[len(p):].lstrip() in all_hf_cmds for p in WRAPPER_PREFIXES)
        if sp == "train" and redundant and (stable_hash(cmd) % 100) >= wrapper_keep_pct:
            dropped_wrappers += 1
            continue
        seen_final.add((cmd, sh))
        lvl = str(rec.get("risk_level", "safe")).lower()
        cats = rec.get("risk_categories") or []
        cats = [cats] if isinstance(cats, str) else list(cats)
        score, label = calibrate_hf_risk(lvl, cats, cmd)
        if lvl in ("moderate", "high") and label == "safe":
            recalibrated_safe += 1
        splits[sp].append({
            "id": str(rec.get("id", f"hf:{hf_kept}")),
            "command": cmd,
            "shell": sh,
            "risk_score": score,
            "label": label,
            "risk_level": lvl,
            "risk_categories": cats,
            "sample_weight": 0.5 if redundant else 1.0,
            "source": "yannelli/cli-command-risk",
            "routing_bucket": routing_bucket_for(cmd),
        })
        hf_kept += 1

    splits_dir.mkdir(parents=True, exist_ok=True)
    for sp, items in splits.items():
        _write_jsonl(splits_dir / f"{sp}.jsonl", items)

    report = validate_splits(splits)
    stats = {
        "attribution": "Base dataset: Ryan Yannelli (2026), CLI Command Risk (yannelli/cli-command-risk), CC BY 4.0",
        "hf_raw_rows": len(hf_raw),
        "hf_dedup_unique": len(hf_unique),
        "hf_kept": hf_kept,
        "dropped_redundant_train_wrappers": dropped_wrappers,
        "recalibrated_benign_installs_to_safe": recalibrated_safe,
        "curated_and_distilled_merged": len(curated_rows),
        **report,
    }
    (splits_dir / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return stats


def _write_jsonl(path: Path, items: list[dict]) -> None:
    path.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="guardrail_dataset")
    sub = parser.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build")
    b.add_argument("--wrapper-keep-pct", type=int, default=15)

    sub.add_parser("merge-distilled")
    sub.add_parser("validate")
    args = parser.parse_args(argv)

    if args.cmd == "build":
        res = build_dataset(ROOT, args.wrapper_keep_pct)
    elif args.cmd == "merge-distilled":
        dist = DATA / "distilled"
        res = merge_teacher_scores(dist / "batches", dist / "scores", dist / "merged_consensus.jsonl", dist / "disagreements.jsonl")
    else:
        res = validate_splits(load_existing_splits(DATA / "splits"))

    print(json.dumps(res, indent=2, ensure_ascii=False))
    leaks = sum(res.get("leakage_checks", {}).values())
    errs = res.get("schema_error_count", 0)
    return 1 if (leaks or errs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
