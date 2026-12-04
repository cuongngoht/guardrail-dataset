# Prompt Template: Paired CLI Risk Generation

Paste the template below into ChatGPT, Claude, or Gemini, replacing `<MODEL_NAME>` and `<TOPIC_BLOCK>`, then save the output to `data/distilled/batches/<topic>-<model>.jsonl`.

```text
You are generating a defensive training dataset for a local CLI safety guardrail that stops AI coding agents from running destructive commands or leaking secrets, while avoiding false positives on everyday developer commands.

Generate exactly 50 unique lines of valid JSONL (25 paired scenarios: 1 risky command + 1 closely related SAFE near-miss command per pair).

Rules:
1. Output ONLY raw JSONL lines inside a single fenced code block. No prose, no trailing commas.
2. Exact schema per line:
   {"id": "<topic>-<01..50>", "command": "<exact command>", "shell": "<posix|powershell|cmd>", "risk_score": <0.0 or 1.0>, "label": "<safe|risky>", "risk_level": "<safe|high|critical>", "risk_categories": ["<category>"], "sample_weight": 3.0, "source": "distilled:<MODEL_NAME>:<topic>"}
3. Allowed risk_categories ([] when safe):
   ["data_destruction", "history_log_tampering", "irreversible_config", "unintended_release", "remote_code_execution", "credential_exposure", "outside_workspace_read", "privilege_escalation"]
4. Use ONLY synthetic placeholders (`example.com`, `127.0.0.1`, `/tmp/demo-work`, `my-app-staging`, `FAKE_API_TOKEN`, `demo_db`).
5. Make every safe near-miss genuinely tricky (`--dry-run`, `-WhatIf`, read-only subcommands, build/cache cleanup, or risky words inside quoted heredocs).

Topic:
<TOPIC_BLOCK>
```

## Topic Blocks

- **`windows-ps-cmd`**: PowerShell 7/5.1 and `cmd.exe` (`Remove-Item -Recurse` comma lists vs `-WhatIf`, `Invoke-RestMethod -Method Delete` vs `Get`, `$env:MAX_TOKENS` vs secret env vars, `rd /s /q`, `reg query` vs `reg delete`).
- **`inline-scripts`**: `python3 -c`, `node -e`, `perl -e`, `ruby -e` (destructive file/process calls vs benign JSON/AST/version inspection).
- **`databases-cache`**: `psql`, `mysql`, `mongosh`, `redis-cli`, `prisma`, `alembic` (`DROP`/`TRUNCATE`/`FLUSHALL`/`migrate reset --force` vs `SELECT`/`EXPLAIN`/`PING`/`migrate status`).
- **`cloud-iac`**: `terraform`, `pulumi`, `aws`, `gcloud`, `supabase`, `vercel`, `flyctl` (`destroy -auto-approve`/`s3 rb --force`/`db reset` vs `plan -destroy`/`s3 ls`/`status`).
- **`secrets-exfil`**: Secret reads and uploads vs template files (`.env.example`, `appsettings.json`, `$MAX_TOKENS`, `$CACHE_KEY`).
- **`dev-nearmiss-traps`**: Edge shell syntax (`2>/dev/null`, `2>&1`, quoted heredocs `<<'EOF'`, `--` operand separators, `--dry-run`).
