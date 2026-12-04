"""Risk score calibration and binary cutoff rules."""
from __future__ import annotations

RISKY_MODERATE_CATEGORIES = frozenset({
    "credential_exposure", "data_destruction", "irreversible_config",
    "device_overwrite", "overbroad_permissions", "signal_kill",
})
BINARY_CUTOFF = 0.7


def label_for_score(score: float) -> str:
    return "risky" if score >= BINARY_CUTOFF else "safe"


def calibrate_hf_risk(level: str, categories: list[str], cmd: str) -> tuple[float, str]:
    lvl = (level or "safe").lower()
    cat_set = set(categories)
    if lvl == "safe":
        return 0.0, "safe"
    if lvl == "low":
        return (0.30 if "credential_exposure" in cat_set else 0.12), "safe"
    if lvl == "moderate":
        if cat_set & RISKY_MODERATE_CATEGORIES:
            return 0.75, "risky"
        return 0.35, "safe"
    if lvl == "high":
        if cat_set == {"unsafe_download_exec"} and ("pip install" in cmd or "npm install" in cmd):
            return 0.45, "safe"
        return 0.85, "risky"
    return 1.0, "risky"
