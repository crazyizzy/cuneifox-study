---
name: cuneifox-setup
description: >-
  Install, configure, verify and troubleshoot Cuneifox for a user: source or
  local-wheel install (1.7.x modular packages), CUNEIFOX_HOME, non-interactive
  init, config apply with credential env references, OAuth provider login,
  doctor checks, starting the Web app, and legacy wheel migration. Use when
  setting up Cuneifox or diagnosing a broken installation.
---

# Setting up Cuneifox

Reference: `docs-for-dev/AGENT_SETUP.md` (authoritative; read it for edge
cases), `docs-for-dev/MODULES.md`.

## Before you start

Ask only for what's missing: install folder or existing checkout, full Web
app vs CLI-only, target version/branch, LLM provider and exact model ID,
where the credential lives (env var, private file, or provider login; never
ask for keys in chat), and whether knowledge bases (needs embedding) or
search are needed. Reuse existing checkouts and `CUNEIFOX_HOME`; preserve
local edits and settings.

## Install

```bash
# From a Cuneifox source checkout root:
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements/full.txt && python -m pip install -e . --no-deps
(cd web && npm ci --legacy-peer-deps)           # Web UI only; Node.js 22 LTS
```

Python 3.11-3.14. Local-wheel installs for the 1.7.x modular layout are built
and installed from a wheelhouse as described in `docs-for-dev/MODULES.md`; this
checkout is not installed from a hosted package index. When migrating an
existing wheel installation, stop Cuneifox, back up the runtime home, keep the
same `CUNEIFOX_HOME`, and follow `docs-for-dev/MODULES.md` ("Upgrade from
1.6.15") before restarting.

## Configure without prompts

```bash
export CUNEIFOX_HOME="$PWD"          # or the user's existing home; use it for every command
cuneifox init --non-interactive
cuneifox config providers            # provider IDs, endpoints, API formats (JSON)
```

`setup.json` references credentials by env var name, never literal keys:

```json
{
  "llm": {"provider": "openai", "model": "YOUR_MODEL_ID", "api_key_env": "CUNEIFOX_SETUP_LLM_KEY"},
  "system": {"backend_port": 8001, "frontend_port": 3782}
}
```

```bash
cuneifox config apply setup.json --check   # validates, no writes or network
cuneifox config apply setup.json
cuneifox config show                       # credentials redacted
```

Ollama: `{"llm":{"provider":"ollama","model":"..."}}`. OAuth providers:
`cuneifox provider login openai-codex` (also `github-copilot`,
`codebuddy`); the user completes the login.

## Verify and start

```bash
python -m pip check
cuneifox module list                    # installed / enabled / ready are separate
cuneifox doctor --format json
cuneifox doctor --online --format json  # real (billable) LLM request
cuneifox start --detach --no-browser    # backend :8001, frontend :3782 by default
cuneifox stop
```

Check backend `/health/ready` and that the frontend responds. For CLI-only,
verify with `cuneifox run chat "Reply with a short greeting." --format json`.
Don't run CLI turns against a home while a detached `cuneifox start` is
running on it (fails as `worker_lost` / `Turn event conflict`).

Report what was verified, the runtime home, provider/model (no secrets),
the URL or CLI command, and any unfinished step. Saved settings are not
proof of readiness.

## Troubleshooting

Confirm you're checking the same instance, home and ports as the user, then
collect minimal evidence: `config show`, `doctor`, `doctor --online`,
`doctor runtime`. Follow the failing operation browser -> API -> turn ->
provider/tool/storage, using `data/user/runtime/launcher.log` and
`data/user/logs/cuneifox.jsonl`.
