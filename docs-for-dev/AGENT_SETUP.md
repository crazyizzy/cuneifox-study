# Set Up and Troubleshoot Cuneifox with Your Agent

[Handbook](README.md) · [Development](DEVELOPMENT.md) · [Modules](MODULES.md) · [Storage](DATA_STORAGE.md)

This guide is for an external agent installing, configuring, and verifying
Cuneifox for a user, or investigating problems in an existing installation.
For an existing problem, start with [Troubleshooting](#6-troubleshooting) rather
than repeating installation. Read [SKILL.md](../SKILL.md) for the CLI overview. You need
terminal and file access; this flow does not require MCP or an agent-specific
plugin.

## 1. Establish the target

Ask only for missing information and continue independent preparation while
waiting:

- Installation folder and any existing Cuneifox checkout.
- Full Web app or CLI-only; default to the full app for the README setup prompt.
- Target version or branch. This guide describes the current source checkout
  and its 1.7.x modular package layout.
- LLM provider, exact model ID, and any custom/local endpoint.
- Credential source: an existing environment variable, a private local file
  the user identifies, or provider login. Do not ask for keys in chat.
- Whether knowledge bases/RAG are needed now; these also require embedding.
  Search is optional.

Reuse suitable checkouts/environments and preserve local edits and settings.
Use the user's existing `CUNEIFOX_HOME`, or choose a runtime home explicitly.
It owns `data/`; it is not the `data/` directory itself or the Content Workspace
used for learning materials.

## 2. Install from a source checkout

For a full-app source installation (macOS/Linux example), run these commands
from the root of your Cuneifox checkout:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements/full.txt
python -m pip install -e . --no-deps
cd web
npm ci --legacy-peer-deps
cd ..
```

Use Python **3.11–3.14** and **Node.js 22 LTS** for this flow. Check the actual
interpreter before creating the environment; `python3` may be older. On
Windows, use a supported `py -3.X` and `.venv\Scripts\Activate.ps1`. If shell
state does not persist between tool calls, invoke the environment's Python
and `cuneifox` by absolute path and pass environment variables to each process.

For CLI use from source, keep the Python installation above and skip Node/npm.
A source tree exposes all checked-in modules, so it still needs their Python
dependencies. In the 1.7.x package layout, `cuneifox` provides the minimal
CLI/SDK; `cuneifox-cli` is a metadata-only compatibility alias for the same
core. Add feature modules as needed. This checkout is installed and upgraded
from source or from locally built wheels described in [Modules](MODULES.md);
no hosted package index or prebuilt download is assumed.

When migrating an existing wheel installation, stop Cuneifox, back up the
runtime home, keep the same `CUNEIFOX_HOME`, and follow
[Modules → Upgrade from 1.6.15](MODULES.md#upgrade-from-1615). Run
`python -m pip check` and `cuneifox module list` before restarting. Do not
reset settings or change the runtime-home directory during an upgrade. For an
existing checkout, inspect its branch, commit and local edits before updating;
do not silently switch branches or replace the environment to match this
example.

## 3. Initialize without prompts

Keep the same runtime home for initialization, configuration, diagnostics, and
startup. This example uses the checkout root; use the existing home instead
when the user has one:

```bash
export CUNEIFOX_HOME="$PWD"
cuneifox init --non-interactive
cuneifox config providers
```

`init --non-interactive` creates missing defaults without selecting a model or
contacting a provider and preserves saved settings. `--cli` is also accepted;
no wizard runs in either mode. Initialization alone does not establish model
readiness.

`config providers` prints supported LLM, embedding, and search providers with
default endpoints and LLM API formats as JSON. Use its provider IDs. `init`,
`config apply`, and `config show` also accept `--home PATH`; for other commands
use `CUNEIFOX_HOME` consistently.

## 4. Apply configuration

Provider stream idle reads default to 90 seconds. Set
`llm_stream_idle_timeout_seconds` in `data/user/settings/system.json` to
adjust it; values are clamped to 30–1800 seconds.
The process environment variable `CUNEIFOX_STREAM_IDLE_TIMEOUT_SECONDS`
overrides the saved setting. Invalid values fall back to 90 seconds, and
changes apply to the next provider call without a restart.

Write a UTF-8 JSON file such as `setup.json`, replacing the model placeholder
with the user's choice:

```json
{
  "llm": {
    "provider": "openai",
    "model": "YOUR_MODEL_ID",
    "api_key_env": "CUNEIFOX_SETUP_LLM_KEY"
  },
  "system": {
    "backend_port": 8001,
    "frontend_port": 3782
  }
}
```

The variable named by `api_key_env` must exist in the CLI process's environment.
Read it from the user's authorized source without echoing it. The JSON contains
a variable name, not a literal key. Resolved keys are saved in Cuneifox's
private settings for later launches. Project-root `.env` files are not loaded
automatically.

```bash
cuneifox config apply setup.json --check
cuneifox config apply setup.json
cuneifox config show
```

`--check` validates input, providers, named credentials, endpoints, and port
conflicts without writing settings or contacting providers. Both modes
emit JSON; invalid input exits with code 2. Application selects a dedicated
**Agent Setup** profile for each supplied service. Repeating it updates those
same profiles; other profiles and omitted services/settings are preserved.
Supply complete profiles, including credential references, each time. Port
changes take effect on restart.

| Section | Required fields | Optional fields |
| :--- | :--- | :--- |
| `llm` | `provider`, `model` | `base_url`, `api_key_env`, `api_version`, `api_format` |
| `embedding` | `provider`, `model` | `base_url`, `api_key_env`, `api_version`, positive integer `dimension` |
| `search` | `provider` | `base_url`, `api_key_env` |
| `system` | At least one port | `backend_port`, `frontend_port` (integers 1–65535, distinct) |

Remote key-authenticated LLM/embedding providers require `api_key_env`; local,
OAuth, and `custom` endpoints may omit it. Search requirements come from
`config providers`. Providers without default endpoints require `base_url`.
LLM API formats are `auto`, `openai_chat`, `openai_responses`, and `anthropic`,
subject to the provider's supported list. Unknown fields, literal `api_key`
fields, and credentials in URLs are rejected. Advanced settings and other
service types remain available in Web Settings.

For knowledge bases/RAG, also configure an accessible embedding model. For example:

```json
{
  "embedding": {
    "provider": "openai",
    "model": "text-embedding-3-small",
    "api_key_env": "CUNEIFOX_SETUP_EMBEDDING_KEY",
    "dimension": 1536
  },
  "search": { "provider": "duckduckgo" }
}
```

Embedding `base_url` is the full endpoint, such as
`https://api.openai.com/v1/embeddings`; the catalog normalizes it as the Web UI
does. Changing an existing KB's embedding model/dimensions requires planning
a rebuild. LlamaIndex also supports an unspecified dimension: a successfully
published fixed-width index records the stored vector width and an
`observed_dimension` on the unchanged selected catalog entry, without changing
the shared request dimension. Filling in a previously blank dimension does
not require rebuilding a legacy index if its original identity and actual
stored width can be verified. Legacy compatibility probes use bounded JSON
reads or a fixed-size Flat FAISS header check; unsupported, oversized JSON,
or unreadable stores remain unverified. Direct LlamaIndex callers without a
catalog binding retain the original signature and record the observed width
separately. Omit search when unnecessary, or choose `none` to disable it.
DuckDuckGo needs no key; availability depends on the user's network.

For local Ollama, use `{"llm":{"provider":"ollama","model":"YOUR_LOCAL_MODEL"}}`
and verify that Ollama is running and the model is available.

For OAuth, apply the provider ID/model from `config providers`, then use its
existing login command in the same runtime home. The user completes any login
interaction:

```bash
cuneifox provider login openai-codex
# Other supported flows: github-copilot, codebuddy
```

OpenAI Codex uses Cuneifox's own OAuth credentials; the external agent's login
is not automatically reused. Login does not select a model.

## 5. Verify and start

```bash
python -m pip check
cuneifox module list
cuneifox doctor --format json
cuneifox doctor --online --format json
```

`pip check` checks dependency consistency. Inspect `module list` for the modules
needed by the user: installed, enabled, and ready are separate states. The Web
app needs server and web; RAG needs knowledge and parsing; optional capabilities
need their owning modules. Core-only intentionally omits these modules. Source
checkouts use `module enable/disable`; wheel installs also support
`module install/uninstall`. Stop Cuneifox before changes, and use
`--wheelhouse /path/to/wheels` for unpublished modules. See [Modules](MODULES.md).

`doctor` checks local readiness; `doctor --online` makes a small real model request
and may incur provider usage. Inspect exit status and required failures. Fix
actionable failures and rerun affected checks. Saved settings alone are not
proof of readiness. The LLM probe does not verify optional embedding: when RAG
is requested, also test its connection in Settings and ingest/search a small
user-approved document.

For the full app:

```bash
cuneifox start --detach --no-browser
```

Read the actual launcher URLs, verify backend `/health/ready`, and confirm the
frontend responds. Defaults are backend `http://127.0.0.1:8001` and frontend
`http://127.0.0.1:3782`; use the reported ports if different. Inspect launcher
logs on failure. Choose free ports through `config apply` instead of stopping
unrelated processes. For CLI-only, skip Web startup and verify turn execution:

```bash
cuneifox run chat "Reply with a short greeting." --format json
```

This also uses the configured model. Check for a successful response and turn
completion, not merely a zero exit code or the first streamed event.

Keep one turn-owning process per runtime home. While a detached
`cuneifox start` instance is running, do not execute CLI turns
(`cuneifox run chat`, the REPL) against the same `CUNEIFOX_HOME`: in the
default memory-coordinator mode the server's recovery scan cannot see the
CLI process's lease and fails the live turn as `worker_lost`, surfacing in
the CLI as `Turn event conflict` (#2168). Stop the app first with
`cuneifox stop`, or run this verification turn before starting the Web app.

Finish with the checkout/environment, runtime home, provider/model without
credentials, passed checks, Web URL or CLI invocation, and any remaining user
action. Include `cuneifox stop` with the same home for a detached app. If
credentials or network access prevent verification, state the exact unfinished
step instead of declaring setup complete.

## 6. Troubleshooting

Use the following approach to investigate the user's symptom. Choose checks
based on evidence; there is no need to run every command for every problem.

1. **Identify the running instance and reproduce the symptom.** Establish the
   installation method, installed version or source commit, active Python
   environment, runtime home, and actual service URLs. For Docker, distinguish
   container paths/ports from host paths/ports. Ask for the failing action,
   expected result, approximate time, and relevant recent changes. Confirm
   that your CLI checks target the same instance, account, and workspace as
   the user; a healthy second installation tells you little about the failure.

2. **Collect the smallest useful evidence.** Use `config show` and `doctor`
   for configuration/readiness, `doctor --online` for a real LLM request, or
   `doctor runtime` for turn coordination, session storage, and migration
   preflight. Add `--format json` to either doctor mode. Inspect individual
   checks: top-level `ok: true` can coexist with optional failures such as RAG.
   A passing LLM probe does not prove that embedding, search, tools, or the
   browser's connection work.

3. **Follow the failing operation across its boundaries.** Start from the
   visible symptom and determine how far the operation got: browser → API →
   turn/capability → provider, tool, or storage. Inspect browser console and
   network errors for UI problems, and correlate server logs by time and
   `request_id`, `session_id`, or `turn_id` when present. For detached launches,
   check `<runtime-home>/data/user/runtime/launcher.log`; application logs
   normally live in `data/user/logs/cuneifox.jsonl`, subject to logging settings.
   Container deployments may also require container output. Read a narrow
   relevant excerpt and remove credentials and private content before sharing.

4. **Test one hypothesis at a time.** Reduce the failing action to a small
   reproduction and compare a working path with the failing one. For example,
   a successful CLI turn with a failing Web turn directs attention toward the
   browser/API path, provided both use equivalent settings and context. Use
   `--help`, `plugin info`, and the checked-out code to continue investigating.
   The root `AGENTS.md` maps the architecture; useful starting points include
   `cuneifox_cli/`, `cuneifox/api/`, `cuneifox/runtime/`,
   `cuneifox/capabilities/`, `cuneifox/services/`, and `web/`. Match source to
   the installed version before drawing conclusions.

5. **Make a focused fix and verify the original action.** Preserve existing
   data and configuration; avoid blanket reinstalls, resets, or KB rebuilds
   as exploratory steps. Rerun the user's failing operation after the change,
   not only a general health check. Report observations separately from
   hypotheses. If unresolved, provide a concise handoff: environment/version,
   reproduction, expected versus actual behavior, relevant redacted errors,
   checks already tried, and the next useful investigation.

## Implementation and verification

- [cuneifox_cli/setup_config.py](../cuneifox_cli/setup_config.py)
- [cuneifox_cli/doctor.py](../cuneifox_cli/doctor.py)
- [tests/cli/test_agent_setup.py](../tests/cli/test_agent_setup.py)


### Legacy text encodings

Prefer UTF-8 for knowledge-base text and chat attachments. For legacy Windows
ANSI files, the importer uses the account's interface language: Turkish prefers
Windows-1254 after UTF-8; other locales preserve the GBK/GB18030 fallback and use
Windows-1252 before Latin-1. This fixes Turkish text such as `Çiçek` whose bytes
are also valid Chinese text. The bytes alone cannot distinguish those encodings.
For mixed-language legacy collections, convert files to UTF-8 before uploading;
Python callers may pass a strict `encoding="cp1254"` or `encoding="gbk"` to
`FileTypeRouter.decode_bytes` / `read_text_file`. No decoding step rewrites the
original uploaded file.

### Side chats and independent questions

Side chats remain attached to their parent conversation. Open side-chat tabs
with saved messages are restored on reload for the same account; the command
palette also discovers side chats from other conversations. For an independent
image/file question without parent-conversation context, create a normal new
chat and attach the material there. An empty side tab has no saved server thread
until its first message and is not restored. Move a side chat by moving its
parent conversation.


### Provider progress and book editing

A live Responses stream now has a 300-second effective-progress limit, separate
from the 90-second read timeout. Repeated lifecycle events/sequence numbers do
not extend it. The first same-operation adapter supports the official OpenAI
Responses endpoint only when the request already opted into `store=true`.
Cuneifox still defaults to `store=false`; recovery never enables retention.
Lookup is bounded to 30 seconds total (8 seconds per query), and local stream
cleanup is bounded to 2 seconds. Completed output is reconciled against the
observed prefix and original tool identities. Unknown create outcomes,
unsupported retrieval, pending or inaccessible results stop the turn with
`provider_operation_paused`, without an automatic replacement or forced teaching
continuation. Remote cancellation is not claimed. This first slice only recovers
within the active call; it does not reopen provider jobs after a process restart.
The experimental TypeScript adapter has the same progress stop and no retrieval
adapter. These contracts are covered by synthetic transports, not live model runs.

In a generated book, **Edit book structure** previews chapter/section changes;
new empty sections generate when opened. The page chat can use
`propose_book_edit` to propose a section or text block. It cannot apply edits.
The reader reviews the diff and selects **Apply reviewed edit**. Every proposal
keeps its source session/turn and revision under the book's access policy.
The most recent unchanged edit can be undone; subsequent edits or generation
require a new preview instead of overwriting newer content. Interrupted applies
retain a rollback journal and recover before the next authoring operation.
Pause ongoing book generation before structural editing.
