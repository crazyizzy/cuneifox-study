# Cuneifox — Agent-Native Architecture

## Overview

Cuneifox is an **agent-native** intelligent learning companion organized
around a two-layer plugin model — single-shot **Tools** invoked by the
LLM, and multi-stage **Capabilities** that take over a turn — exposed
through three entry points: CLI, WebSocket API, and Python SDK. All three
enter the durable turn application service before the shared turn engine
routes a normalized context to the selected capability.

## Architecture

```
Entry Points:  CLI (Typer)  |  WebSocket /ws  |  Python SDK
                    ↓                   ↓                   ↓
              ┌─────────────────────────────────────────────────┐
              │          TurnApplicationService                 │
              │   persists, coordinates, and replays turns      │
              └──────────────────────┬──────────────────────────┘
                                     ↓
              ┌─────────────────────────────────────────────────┐
              │       TurnEngine → ChatOrchestrator              │
              │   routes UnifiedContext → selected Capability    │
              │   (defaults to `chat`)                           │
              └──────────┬──────────────┬───────────────────────┘
                         │              │
              ┌──────────▼──┐  ┌────────▼──────────┐
              │ ToolRegistry │  │ CapabilityRegistry │
              │  (Level 1)   │  │   (Level 2)        │
              └──────────────┘  └────────────────────┘
```

`TurnApplicationService` owns durable turn state and replay through the
session store and runtime coordinator. Each execution uses a per-turn
`StreamBus`; the orchestrator emits events, the turn runtime persists them,
and adapters replay them to consumers. Runtime settings live in
`data/user/settings/*.json` — project-root `.env` files are intentionally
ignored.

### Level 1 — Tools

Single-function tools the LLM picks on demand. Eight user-toggleable tools
surface in `/settings/tools`:

| Tool                 | Description                                   |
| -------------------- | --------------------------------------------- |
| `brainstorm`         | Breadth-first idea exploration with rationale |
| `web_search`         | Web search with citations                     |
| `paper_search`       | arXiv preprint search                         |
| `zotero_search`      | Search a configured Zotero library            |
| `reason`             | Dedicated deep-reasoning LLM call             |
| `geogebra_analysis`  | Analyze math images into GeoGebra commands    |
| `imagegen`           | Generate images                               |
| `videogen`           | Generate videos                               |

`USER_TOGGLEABLE_TOOL_NAMES` in `cuneifox/tools/builtin/__init__.py` is the
authoritative toggle list. Other built-ins are **context-gated** or
capability-owned: `CONFIGURABLE_BUILTIN_TOOL_NAMES` declares the context-gated
surface, while `cuneifox/agents/_shared/tool_composition.py` owns the mount
rules (`ToolMountFlags`) and the always-available workspace tools. Examples
include `rag`, memory and notebook tools, `read_skill`, deferred MCP/CLI tools,
`exec`, `ask_user`, and mastery navigation. `--tool` selects from the
user-toggleable whitelist; it does not bypass context or capability gates.

### Level 2 — Capabilities

Multi-stage pipelines that own the turn:

| Capability       | Stages                                                |
| ---------------- | ----------------------------------------------------- |
| `chat`           | exploring → responding (single agentic loop, default) |
| `ask_questions`  | responding (chat loop forced through `ask_user`)      |
| `deep_solve`     | responding (chat loop + solve planning tools)         |
| `deep_question`  | ideation → generation                                 |
| `deep_research`  | rephrasing → decomposing → researching → reporting    |
| `visualize`      | analyzing → generating → reviewing (SVG / Chart.js / Mermaid / HTML; or routes to Manim sub-stages via `render_type`) |
| `math_animator`  | concept_analysis → concept_design → code_generation → code_retry → summary → render_output |
| `mastery_path`   | responding (Guided Learning — chat loop + mastery tools, gated per topic type) |
| `immersive_reading` | responding (document- or timestamp-grounded media reading loop) |
| `video_lesson`   | code_generation → render_check → render_output (Remotion lesson played live in the browser, with TTS narration) |
| `audio_overview` | retrieving → script_writing → voice_generation → publishing (grounded two-voice audio overview + transcript from a knowledge base) |

Capabilities are declared per module in `cuneifox/modules/manifests/*.json`
(`capabilities` key); update this table when a manifest adds or renames one.

All capabilities converge on `emit_capability_result()` in
`cuneifox/agents/_shared/capability_result.py` so every turn emits the same envelope
(response payload + `cost_summary` from `UsageTracker`). Status copy and
prompts are i18n'd via `capabilities/prompts/{en,zh}/<name>.yaml`.

## CLI Usage

```bash
# Install from the current source checkout
python -m pip install -r requirements/full.txt
python -m pip install -e . --no-deps

# Or use locally built wheels in a separate environment (see docs-for-dev/MODULES.md)
python scripts/build_modules.py --output dist/modules
python -m pip install --find-links dist/modules "cuneifox[full]"  # Full app, CLI + Web/API
python -m pip install --find-links dist/modules cuneifox          # Core CLI/SDK (chat + ask_questions)
python -m pip install --find-links dist/modules cuneifox-cli      # Compatibility alias for core

# Run any capability
cuneifox run chat "Explain Fourier transform"
cuneifox run deep_solve "Solve x^2=4" --kb my-kb
cuneifox run visualize "Animate sine wave" --config render_mode=manim_video

# Interactive REPL
cuneifox chat
# (inside the REPL: /regenerate or /retry re-runs the last user message)

# Partners (IM-connected companions)
cuneifox partner list

# Knowledge bases, memory, server
cuneifox kb list
cuneifox kb create my-kb --doc textbook.pdf
cuneifox memory show
cuneifox serve --port 8001       # API server only
cuneifox start                   # backend + frontend together
```

Examples beyond core require their owning modules; use `cuneifox module list`
to inspect installed/enabled/ready states and `cuneifox plugin list` to discover
registered capabilities and tools. Source Web startup also needs Node.js 22 LTS
and `npm ci --legacy-peer-deps` in `web/`. CLI-only source users can skip frontend
setup, but still need the full Python dependencies. Follow
[Agent Setup](docs-for-dev/AGENT_SETUP.md) for credentials and verification.

## Key Files

| Path                                       | Purpose                              |
| ------------------------------------------ | ------------------------------------ |
| `cuneifox/runtime/orchestrator.py`        | `ChatOrchestrator` — unified entry   |
| `cuneifox/runtime/launcher.py`            | Backend + frontend lifecycle / port discovery |
| `cuneifox/runtime/registry/`              | Tool + Capability registries         |
| `cuneifox/runtime/bootstrap/builtin_capabilities.py` | Built-in capability class paths |
| `cuneifox/services/config/runtime_settings.py` | JSON settings + process-env overrides |
| `cuneifox/services/subagent/`             | Local/remote agent connectors; register each backend in `registry.py` and its model options in `models.py` (Grok CLI uses native `streaming-json`) |
| `cuneifox/core/stream.py`, `cuneifox/runtime/stream_bus.py` | StreamEvent protocol + async fan-out |
| `cuneifox/core/tool_protocol.py`          | `BaseTool` + `ToolDefinition`         |
| `cuneifox/core/capability_protocol.py`    | `TurnCapability` + `CapabilityManifest` |
| `cuneifox/core/context.py`                | `UnifiedContext` dataclass            |
| `cuneifox/tools/builtin/__init__.py`      | All built-in tool wrappers           |
| `cuneifox/capabilities/`                  | Built-in capability implementations  |
| `cuneifox/app/`                           | `CuneifoxApp` SDK facade + durable application service |
| `cuneifox_cli/main.py`                    | Typer CLI entry point                |
| `cuneifox/api/routers/unified_ws.py`      | Unified WebSocket endpoint           |
| `apps/desktop/`                            | Open Cuneifox desktop apps for MacOS and Windows (Electron shell + bundled core; per-target builds in `platforms/`) |

## Dependency Layers

The 1.7.0 layout is modular; 1.6.15 and earlier packages use the
previous layout. Core owns the CLI, SDK and shared runtime; feature wheels must
match its version. `cuneifox-cli` is a metadata-only compatibility alias.
For development, use source or [local wheels](docs-for-dev/MODULES.md).

Module manifests own dependency groups; generated requirements files support
source, Docker and CI installs. `pyproject.toml` stores extra templates under
`tool.cuneifox.optional-dependencies`; `build_metadata.py` resolves same-version
wheel pins. Source checkouts expose all modules and install external dependencies
through `requirements/full.txt`, followed by `pip install -e . --no-deps`.
Use the source helper for optional extras rather than installing feature wheels
over the checkout:

```bash
python scripts/install_extras.py partners       # Partner channel SDKs
python scripts/install_extras.py matrix         # Matrix channel without E2EE/libolm
python scripts/install_extras.py matrix-e2e     # Matrix with end-to-end encryption
python scripts/install_extras.py math-animator  # Manim; also needs system LaTeX/ffmpeg
python scripts/install_extras.py dev            # Test / lint tooling
python scripts/install_extras.py all            # Full + Manim + dev dependencies
```

Stop Cuneifox before module changes. Source supports `module enable/disable`;
wheel environments also support `module install/uninstall`. Upgrading a legacy
`cuneifox-cli` installation requires uninstalling it before installing the new
packages, preserving the same `CUNEIFOX_HOME`; see
[Modules](docs-for-dev/MODULES.md#upgrade-from-1615). Validate
with `python -m pip check`, `cuneifox module list`, and the setup readiness checks.

## Desktop packaging requirement

`apps/desktop/README.md` documents local builds for `macos-arm64`, `macos-x64`,
`windows-x64` and `linux-x64`. Build and verify each target you intend to ship;
the packaged artifacts are written to `apps/desktop/out/`. This checkout has no
publishing workflow or hosted downloads, so do not add remote release or
download URLs to documentation. If some targets were not built, report that
instead of presenting a partial set as a complete release.
