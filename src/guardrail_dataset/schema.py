"""Record schema, shell normalization, core-command stripping, and 3-bucket routing."""
from __future__ import annotations

import hashlib
import re

POSIX_SHELLS = frozenset({"bash", "zsh", "sh", "dash", "fish", "posix"})
WRAPPER_PREFIXES = ("env ", "time ", "nohup ")
REQUIRED_KEYS = (
    "id", "command", "shell", "risk_score", "label",
    "risk_level", "risk_categories", "sample_weight", "source", "routing_bucket",
)

PROFILED_PROGRAMS = frozenset({
    "git", "git-push", "gh", "az", "docker", "docker-compose", "podman", "kubectl", "helm",
    "npm", "pnpm", "yarn", "dotnet", "dotnet-ef", "nuget", "func", "curl", "wget", "rm",
    "remove-item", "ri", "del", "erase", "rd", "rmdir", "invoke-restmethod", "irm",
    "invoke-webrequest", "iwr", "printenv", "security", "op", "vault",
})
BENIGN_ALLOWLIST = frozenset({
    "ls", "pwd", "whoami", "date", "uname", "which", "wc", "sort", "uniq", "tr", "cut",
    "diff", "jq", "yq", "mkdir", "touch", "pytest", "ruff", "mypy", "flake8", "black",
    "tsc", "eslint", "prettier", "vitest", "jest", "true", "false", "sleep",
})
_ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def shell_family(raw: str) -> str:
    s = (raw or "posix").strip().lower()
    if s in POSIX_SHELLS:
        return "posix"
    if s in ("powershell", "pwsh"):
        return "powershell"
    if s in ("cmd", "batch"):
        return "cmd"
    return s


def stable_hash(text: str) -> int:
    return int(hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest(), 16)


def core_command(cmd: str) -> str:
    """Strip transparent timing/daemon/sudo prefixes so wrapper clones stay in one split."""
    s = " ".join(cmd.strip().split())
    changed = True
    while changed:
        changed = False
        for pfx in ("sudo -n ", "sudo ", "nohup ", "time ", "env "):
            if s.startswith(pfx):
                s = s[len(pfx):].lstrip()
                changed = True
    return s


def leading_program(cmd: str) -> str:
    tokens = core_command(cmd).split()
    while tokens and _ENV_ASSIGN.match(tokens[0]):
        tokens.pop(0)
    if not tokens:
        return ""
    prog = tokens[0].strip("\"'").rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    return prog[:-4] if prog.endswith(".exe") else prog


def routing_bucket_for(cmd: str) -> str:
    if any(tok in cmd for tok in ("python -c", "python3 -c", "node -e", "perl -e", "ruby -e", "<<")):
        return "unprofiled_target"
    prog = leading_program(cmd)
    if prog in PROFILED_PROGRAMS or prog.startswith("remove-az"):
        return "profiled_in_code"
    if prog in BENIGN_ALLOWLIST and "|" not in cmd and ">" not in cmd and "$(" not in cmd:
        return "benign_allowlist"
    return "unprofiled_target"


def split_by_core(cmd: str) -> str:
    h = stable_hash(core_command(cmd)) % 100
    return "train" if h < 80 else ("val" if h < 90 else "test")
