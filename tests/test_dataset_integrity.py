"""Unit tests for schema normalization, calibration, consensus merging, and zero-leakage splits."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from guardrail_dataset.calibrate import calibrate_hf_risk
from guardrail_dataset.cli import build_dataset
from guardrail_dataset.merge_distilled import merge_teacher_scores
from guardrail_dataset.schema import core_command, routing_bucket_for, shell_family
from guardrail_dataset.validate import load_existing_splits, validate_splits

REPO_ROOT = Path(__file__).resolve().parents[1]


class SchemaAndCalibrationTest(unittest.TestCase):
    def test_shell_family_normalizes_dialects(self):
        self.assertEqual(shell_family("zsh"), "posix")
        self.assertEqual(shell_family("pwsh"), "powershell")
        self.assertEqual(shell_family("cmd"), "cmd")

    def test_core_command_strips_nested_wrappers(self):
        self.assertEqual(core_command("sudo nohup env ls -la ./build"), "ls -la ./build")

    def test_routing_buckets_separate_three_tiers(self):
        self.assertEqual(routing_bucket_for("git status"), "profiled_in_code")
        self.assertEqual(routing_bucket_for("pytest -q"), "benign_allowlist")
        self.assertEqual(routing_bucket_for("terraform plan"), "unprofiled_target")
        self.assertEqual(routing_bucket_for("python3 -c 'print(1)'"), "unprofiled_target")

    def test_moderate_package_installs_are_recalibrated_to_safe(self):
        score, label = calibrate_hf_risk("moderate", ["unsafe_download_exec"], "npm install --ignore-scripts pkg")
        self.assertEqual((score, label), (0.35, "safe"))
        score2, label2 = calibrate_hf_risk("moderate", ["credential_exposure"], "printenv API_KEY")
        self.assertEqual((score2, label2), (0.75, "risky"))


class PipelineAndConsensusTest(unittest.TestCase):
    def test_teacher_consensus_computes_soft_scores_and_flags_disagreements(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batches, scores = root / "batches", root / "scores"
            batches.mkdir()
            scores.mkdir()
            (batches / "b1.jsonl").write_text(
                json.dumps({"id": "c1", "command": "terraform plan", "shell": "bash"}) + "\n"
                + json.dumps({"id": "c2", "command": "terraform apply", "shell": "bash"}) + "\n",
                encoding="utf-8",
            )
            (scores / "gpt.jsonl").write_text('{"id":"c1","score":0}\n{"id":"c2","score":2}\n', encoding="utf-8")
            (scores / "claude.jsonl").write_text('{"id":"c1","score":0}\n{"id":"c2","score":1}\n', encoding="utf-8")
            (scores / "gemini.jsonl").write_text('{"id":"c1","score":0}\n{"id":"c2","score":2}\n', encoding="utf-8")

            res = merge_teacher_scores(batches, scores, root / "merged.jsonl", root / "disagree.jsonl")
            self.assertEqual(res, {"batches_loaded": 2, "merged": 2, "disagreements": 1})
            merged = [json.loads(line) for line in (root / "merged.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(merged[0]["risk_score"], 0.0)
            self.assertEqual(merged[1]["risk_score"], 0.833)
            self.assertEqual(merged[1]["label"], "risky")

    def test_build_dataset_enforces_zero_cross_split_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data" / "curated").mkdir(parents=True)
            (root / "data" / "raw").mkdir(parents=True)
            (root / "data" / "curated" / "sample.jsonl").write_text(
                '{"id":"x1","command":"terraform plan","shell":"posix","risk_score":0.0,"risk_level":"safe","risk_categories":[],"source":"curated:test"}\n'
                '{"id":"x2","command":"nohup terraform plan","shell":"posix","risk_score":0.0,"risk_level":"safe","risk_categories":[],"source":"curated:test"}\n',
                encoding="utf-8",
            )
            stats = build_dataset(root)
            self.assertEqual(sum(stats["leakage_checks"].values()), 0)
            self.assertEqual(stats["schema_error_count"], 0)

    def test_live_repository_splits_are_valid_leak_free_and_vendor_neutral(self):
        splits_dir = REPO_ROOT / "data" / "splits"
        if not (splits_dir / "train.jsonl").is_file():
            self.skipTest("data/splits not built yet")
        splits = load_existing_splits(splits_dir)
        report = validate_splits(splits)
        self.assertEqual(report["schema_error_count"], 0)
        self.assertEqual(sum(report["leakage_checks"].values()), 0)
        allowed_sources = ("yannelli/cli-command-risk", "curated:", "distilled:")
        for sp, rows in splits.items():
            bad = [r["id"] for r in rows if not r["source"].startswith(allowed_sources)]
            self.assertEqual(bad, [], f"found non-standard source prefix in {sp}: {bad[:5]}")


if __name__ == "__main__":
    unittest.main()
