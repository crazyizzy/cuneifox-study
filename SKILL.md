---
name: cuneifox-cli
description: Configure, manage, and use Cuneifox through its CLI, including capabilities, knowledge bases, partners, memory, sessions, notebooks, providers, skills, and the server or Web app.
---

# Cuneifox CLI Skill

> Teach your AI agent to configure, manage, and use Cuneifox — an intelligent learning platform — entirely through the command line.

## When to Use

Use this skill when the user wants to:
- Set up or configure Cuneifox
- Diagnose problems in an existing Cuneifox installation
- Chat with Cuneifox or run a capability (deep solve, quiz generation, deep research, visualize, math animation, mastery path)
- Create, manage, or search knowledge bases
- Create, manage, or run Partners (IM-connected companions)
- Search, install, or manage skills from configured skill hubs (`clawhub` is the
  built-in default)
- Inspect or maintain interactive Books
- View or manage learning memory, sessions, or notebooks
- Start the Cuneifox API server or the full Web app

## Prerequisites

- Python 3.11–3.14
- In the 1.7.x modular layout, bare `cuneifox` (or the `cuneifox-cli` compatibility alias) is core CLI/SDK only; other capabilities and Web assets are installed per module. For development, use source or local wheels. Source installs require `pip install -r requirements/full.txt` followed by `pip install -e . --no-deps`; add Node.js 22 LTS and `npm ci --legacy-peer-deps` in `web/` for the Web UI. See [Agent setup](docs-for-dev/AGENT_SETUP.md) for installation, verification and wheel migration without changing the runtime home.
- Run `cuneifox init` for first-time interactive setup. It walks a guided wizard (ports → LLM → embedding → search → review) and writes the same settings as the Web Settings page under `data/user/settings`. Add `--cli` to skip the ports step for CLI-only use, or `--home <path>` to target a specific workspace.

## Agent Setup

Start with the [developer and agent handbook](docs-for-dev/README.md) to find
the relevant setup, architecture, development, testing, or feature guide.
When the user asks you to install, configure, or troubleshoot Cuneifox, follow
[docs-for-dev/AGENT_SETUP.md](docs-for-dev/AGENT_SETUP.md). It covers source installation,
environment preparation, credential sources, optional RAG/search, startup,
and verification, plus a [troubleshooting approach](docs-for-dev/AGENT_SETUP.md#6-troubleshooting)
for existing installations. Read it before changing settings; reuse existing checkouts
and preserve the user's files. Keep `CUNEIFOX_HOME` consistent for all commands.

```bash
cuneifox init --non-interactive          # Create missing defaults; no model selected
cuneifox config providers               # Discover supported providers as JSON
cuneifox config apply setup.json --check # Validate without settings writes/network
cuneifox config apply setup.json         # Apply complete setup profiles from JSON
cuneifox config show                    # Inspect configuration with credentials redacted
cuneifox doctor --format json           # Check local readiness
cuneifox doctor --online --format json  # Small live LLM request (provider usage)
```

Use the guide's setup JSON schema, with `api_key_env` referencing a credential
in the CLI process's environment. Never print keys or place literal keys in
the setup JSON. For missing credentials/model choices, ask the user for the
source/selection; continue independent preparation. Use the installed CLI's
`--help` to confirm commands when working with an older release. Saving settings
is not proof of readiness: report actual verification and any unfinished step.

## Commands

Examples below cover the full installation and optional add-ons. Core provides
`chat` and `ask_questions`; other capabilities and resource commands require
their owning modules. Check `cuneifox module list` for installed/enabled/ready
states and `cuneifox plugin list` for registered capabilities and tools. Stop
Cuneifox before changing modules. Source checkouts use `module enable/disable`
and `python scripts/install_extras.py <extra>` for optional dependencies;
wheel installations also support `module install/uninstall`. For local builds,
pass `--wheelhouse /path/to/wheels` to `module install` (see [Modules](docs-for-dev/MODULES.md)).

### Chat & Capabilities

```bash
# Interactive REPL
cuneifox chat
cuneifox chat --capability deep_solve --kb my-kb --tool web_search

# One-shot capability execution
cuneifox run chat "Explain Fourier transform"
cuneifox run deep_solve "Solve x^2 = 4" --kb textbook
cuneifox run deep_question "Linear algebra" --config num_questions=5
cuneifox run deep_research "Attention mechanisms" --kb papers --config mode=report --config depth=standard
cuneifox run visualize "Plot the unit circle"
cuneifox run math_animator "Visualize a Fourier series"

# Capabilities accepted by `run` / `chat -c`:
# Discover current capabilities and tool availability with `cuneifox plugin list`.

# Options for `run`:
#   --session <id>         Resume existing session
#   --tool/-t <name>       Enable tool (repeatable)
#   --kb <name>            Knowledge base (repeatable)
#   --notebook-ref <ref>   Notebook reference, "<notebook_id>:<rec1>,<rec2>" (repeatable)
#   --history-ref <id>     Referenced session id (repeatable)
#   --language/-l <code>   Response language (default: en)
#   --config <key=value>   Capability config (repeatable)
#   --config-json <json>   Capability config as JSON
#   --format/-f <fmt>      Output format: rich | json (default: rich)
```

`cuneifox chat` accepts the same `--session / --tool / --kb / --notebook-ref / --history-ref / --language / --config / --config-json` options, plus `--capability/-c <name>` to set the initial capability.

**Tools** for `--tool` / `-t`: user-toggleable tools are `brainstorm`, `web_search`, `paper_search`, `zotero_search`, `reason`, `geogebra_analysis`, `imagegen`, and `videogen`. Context-gated tools (`rag`, `exec`, memory, notebook, …) mount according to context/capability rules; `--tool` does not bypass those rules. Mount a knowledge base with `--kb` for RAG; Knowledge Frontier also needs the research module. Run `cuneifox plugin list` for the registered set.

### Knowledge Bases

```bash
cuneifox kb list [--format rich|json]              # List all knowledge bases
cuneifox kb info <name>                            # Show knowledge base details (JSON)
cuneifox kb create <name> --doc file.pdf           # Create from documents (--doc/-d repeatable)
cuneifox kb create <name> --docs-dir ./papers      # ...or from a directory of documents
cuneifox kb add <name> --doc more.pdf              # Add documents incrementally
cuneifox kb search <name> "query text" [--mode hybrid] [--format rich|json]
cuneifox kb eval <name> --dataset qa.jsonl [--top-k 5] [--mode hybrid] [--save report.json]
#   Scores retrieval quality against a QA set (JSONL: {"query": ..., "gold": [...]});
#   reports Recall@k / Precision@k / nDCG@k / MRR / MAP / Hit@k per case and averaged.
cuneifox kb set-default <name>                     # Set as default KB
cuneifox kb delete <name> [--force]                # Delete a knowledge base
```

### Partners

Partners are IM-connected learning companions (the former "TutorBot").

```bash
cuneifox partner list                              # List all partners
cuneifox partner create <id> -n "My Tutor"         # Create and start a new partner
#   -n/--name <text>   Display name
#   -s/--soul <md>     Soul markdown (the persona)
#   -m/--model <id>    Model override
cuneifox partner start <id>                        # Start a partner
cuneifox partner stop <id>                         # Stop a running partner
```

### Skills

Install and manage skills from configured skill hubs. `clawhub` is the built-in
default hub; additional hubs and the default hub are declared in
`data/user/settings/skill_hubs.json`. Hub refs use `<hub>:<slug>[@version]`; a
bare `<slug>` resolves through the default hub.

```bash
cuneifox skill search "flashcards" [--hub clawhub] [--limit 10]
cuneifox skill install clawhub:some-skill[@1.2.0] [--name local-name] [--force] [--allow-unverified]
cuneifox skill list                                # List local skills (with hub provenance)
cuneifox skill remove <name>                       # Remove a user-layer skill
```

### Books

Maintenance commands for the BookEngine (authoring/reading is via the Web app).

```bash
cuneifox book list                                 # List all books (flags stale pages)
cuneifox book health <book_id>                     # Inspect KB drift + log.md health
cuneifox book refresh-fingerprints <book_id>       # Re-snapshot KB fingerprints
```

### Memory

```bash
cuneifox memory show [<target>]    # target: L3 (all global docs, default) | L2 (all surfaces) | a doc name (e.g. profile, chat)
cuneifox memory clear [<target>]   # target: all (default) | trace (all L1) | a surface name (clears that surface's L1)
#   --force/-f   Skip confirmation
```

### Sessions

```bash
cuneifox session list [--limit 20]                 # List sessions
cuneifox session show <id> [--format rich|json]    # View session messages
cuneifox session open <id>                         # Resume session in the REPL
cuneifox session rename <id> --title "..."         # Rename a session
cuneifox session delete <id>                       # Delete a session
```

### Notebooks

```bash
cuneifox notebook list                             # List notebooks
cuneifox notebook create <name> [--description "..."]
cuneifox notebook show <notebook_id> [--format rich|json]
cuneifox notebook add-md <notebook_id> <file.md> [--title "..."] [--type chat|question|research|solve]
cuneifox notebook replace-md <notebook_id> <record_id> <file.md>
cuneifox notebook remove-record <notebook_id> <record_id>
```

### Providers

```bash
cuneifox provider login openai-codex               # OAuth login for OpenAI Codex
cuneifox provider login github-copilot             # Sign in through GitHub device flow
cuneifox provider login codebuddy                  # Validate CodeBuddy SDK login / open login
```

### System

```bash
cuneifox config show [--home <path>]               # Print resolved configuration (redacted)
cuneifox config providers                          # Supported setup providers as JSON
cuneifox config apply <file.json> [--check] [--home <path>] # Apply/validate setup JSON
cuneifox plugin list                               # List registered tools and capabilities
cuneifox plugin info <name>                         # Show a tool/capability's schema + availability
cuneifox module list                               # Inspect installed / enabled / ready states
cuneifox serve [--host 0.0.0.0] [--port 8001] [--reload]   # Start the API server
cuneifox start [--home <path>] [--detach] [--no-browser] # Launch backend + frontend
cuneifox stop [--home <path>]                      # Stop a detached launcher
cuneifox init [--cli] [--home <path>] [--non-interactive] # Wizard or missing defaults
cuneifox doctor [--online] [--format json]         # Local readiness / optional live LLM probe
```

## REPL Slash Commands

Inside `cuneifox chat`, use these:

| Command | Effect |
|:---|:---|
| `/quit` | Exit REPL |
| `/session` | Show current session id |
| `/status` | Print the current REPL state |
| `/new` or `/clear` | Start a new session context |
| `/regenerate` or `/retry` | Re-run the last user message |
| `/tool on\|off <name>` | Toggle a tool |
| `/cap <name>` | Switch capability |
| `/kb <name>\|none` | Set or clear knowledge base |
| `/history add <id>` / `/history clear` | Manage history references |
| `/notebook add <ref>` / `/notebook clear` | Manage notebook references |
| `/show last\|<n>` | Expand a captured tool result or thinking block |
| `/refs` | Show all active references |
| `/config show\|set\|clear` | Manage capability config |

## Typical Workflows

**First-time source setup (after preparing the environment in the setup guide):**
```bash
# From the Cuneifox source checkout root:
python -m pip install -r requirements/full.txt
python -m pip install -e . --no-deps
python -m pip check
cuneifox module list
cuneifox init        # Interactive guided setup (add --cli for CLI-only)
```

For the Web UI, install Node.js 22 LTS and run `npm ci --legacy-peer-deps`
in `web/` before starting. CLI-only users can skip frontend setup. Follow the
setup guide's readiness checks; initialization alone does not verify the model.

**Daily learning:**
```bash
cuneifox chat --kb textbook --tool web_search
```

**Build a knowledge base from documents:**
```bash
cuneifox kb create physics --doc ch1.pdf --doc ch2.pdf
cuneifox run chat "Explain Newton's third law" --kb physics
```

**Generate quiz questions:**
```bash
cuneifox run deep_question "Thermodynamics" --kb physics --config num_questions=5
```

**Run the full Web app locally:**
```bash
cuneifox start       # backend + frontend; Ctrl+C to stop
```
