# Cuneifox

Cuneifox is an agent-native, local-first learning companion. It combines a
multi-model tutor (chat, deep solving, research, quizzes, visualizations,
mastery paths and more) with **Cuneifox Core**, a deterministic local layer
that answers unambiguous requests and runs supporting tools without calling a
language model. The application runs from your own checkout: learning data,
settings and credentials stay in a local runtime home you control, and model
providers are whichever ones you configure.

Source: <https://github.com/crazyizzy/cuneifox-study>

## Screenshots

Captured from the built-in `synthwave-84` theme. More in
[`docs/screenshots/`](docs/screenshots/).

| Home | Cuneifox Core |
| --- | --- |
| ![Cuneifox home with the synthwave-84 theme](docs/screenshots/home-synthwave.png) | ![Cuneifox Core local-first dashboard](docs/screenshots/core-ai-relief.png) |

| Local math drills | Data Studio |
| --- | --- |
| ![Deterministic local math drills in Quiz Studio](docs/screenshots/local-math-drills.png) | ![Data Studio chart built locally from sample study data](docs/screenshots/data-studio.png) |

![Cuneifox pet fox asleep](docs/screenshots/pet-asleep.png)

Mobile: [home](docs/screenshots/mobile-home.png) · [Cuneifox Core](docs/screenshots/mobile-core.png)

### Advert

[![Cuneifox advert poster](docs/media/cuneifox-advert-poster.jpg)](docs/media/cuneifox-advert-16x9.mp4)

A 35.5-second silent 16:9 film: the local-first pitch, adaptive Feynman clarity,
all 22 appearance styles, and the fox companion. [Watch/download the MP4](docs/media/cuneifox-advert-16x9.mp4).

## Major features

- **Cuneifox Core (local-first tools)** at `/cuneifox`: safe, network-free
  local tools answer simple arithmetic, percentages, clock questions and common
  unit conversions before any AI path; the Web Scout search planner builds
  queries deterministically by default; new conversations on local model
  providers use local-first titles. The Core page toggles tools, runs examples
  and shows AI-call savings; the extension registry lists the built-in local
  features and accepts user manifests. See
  [`docs-for-dev/CUNEIFOX_CORE.md`](docs-for-dev/CUNEIFOX_CORE.md).
- **Data Studio** at `/data-studio`: paste or upload CSV/TSV/JSON, inspect the
  preview and summary statistics, build bar, line, area, pie, doughnut and
  scatter charts, and export PNG or CSV. Parsing, computation and rendering
  happen in the browser with no model calls.
- **Quiz Studio** at `/quizzes`: create and save quizzes, run them, keep attempt
  history, and download score reports compiled from LaTeX to PDF with Tectonic
  (the `.tex` source is kept when compilation fails). PDFs cover a single quiz
  or a combined report, and can also be generated with
  `scripts/generate_quiz_score_pdfs.py`. Math practice can also be generated
  locally with the deterministic **Local math drills** engine — no model call.
- **Themes and pet**: 22 selectable themes with original CSS/SVG art, plus a
  fox pet that can be put to sleep and woken. Sleep/wake state syncs across
  devices and tabs through the account's Cuneifox Core API, with local storage
  as an instant/offline cache.
- **AI minimization**: deterministic paths (local tools, query planning, local
  titles, local math drills, Data Studio, LaTeX score reports, theme art and
  the pet) avoid model calls where they can. The Core page shows actual model
  usage (calls, tokens, generation time today and over 30 days) next to local
  savings; counters are stored in `data/user/settings/cuneifox-*.json`.
- **Deterministic Feynman clarity feedback**: guided-mastery failures get a
  local clarity diagnosis — too brief, missing objective/source terms, no
  mechanism, no example, vague/hedging wording, repetition — and a 0–100
  score. The diagnosis is included in the failed check and injected into the
  tutor's next-step instruction, so it teaches the weak spot before asking
  again. The semantic assessment still decides the mastery gate; the diagnosis
  makes no extra model call. See `cuneifox/local/feynman_feedback.py`.
- **Agent-native capabilities**: single-shot Tools and multi-stage
  Capabilities behind the CLI, WebSocket API and Python SDK. Built-ins include
  `chat`, `ask_questions`, `deep_solve`, `deep_question`, `deep_research`,
  `visualize`, `math_animator`, `mastery_path`, `immersive_reading`,
  `video_lesson` and `audio_overview`, with knowledge bases/RAG, notebooks,
  memory, partners and optional modules.

## Measured

Methods, environment and caveats are in
[`docs/MEASUREMENTS.md`](docs/MEASUREMENTS.md). Highlights from 2026-12-17:

- **DeepSeek Flash chat** (reasoning off, local UI, three short prompts):
  median **1.18 s** to the visible answer, **180 tokens** per turn. One
  web-grounded question took **13.66 s** and **388 tokens** with three sources.
- **Deterministic Feynman clarity diagnostics**: **10,000** repeated runs
  produced **0** differing outputs; median **0.06 ms** per run, no model call.
- **Local math drills**: **2,100** generated drills across 7 families, with
  **0** answer-check failures and **0** determinism mismatches.
- **Mobile layout**: phone portrait sizes from 320×568 to 430×932 checked for
  greeting clipping, overflow and composer overlap; the pet uses the mobile
  header below 768px and is hidden at tablet widths where it would cover the
  composer.

## Quick start

### Requirements

- Python 3.11–3.14 and Node.js 22 LTS for the Web UI.
- An LLM provider: a local runtime such as Ollama, or a configured cloud
  provider. Embeddings are additionally required for knowledge bases/RAG.
- Optional: Tectonic for LaTeX score PDFs, FFmpeg/LaTeX/Manim for media and
  math-animation capabilities, and optional partner SDKs.
- For Docker deployment, Docker or Podman with Compose (the image is built
  locally from this checkout; no prebuilt image is downloaded).

### Run from source

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements/full.txt
python -m pip install -e . --no-deps
(cd web && npm ci --legacy-peer-deps)
```

Initialize, then start the backend and Web frontend together:

```bash
cuneifox init          # guided wizard: ports, LLM, embedding, search, review
cuneifox start         # backend http://127.0.0.1:8001, frontend http://127.0.0.1:3782
```

`cuneifox init --cli` skips the Web port questions for a CLI-only setup,
`cuneifox init --non-interactive` only creates missing defaults, and
`cuneifox stop` stops a detached launcher. Project-root `.env` files are not
loaded; settings live under `data/user/settings/`. For CLI-only use, skip the
Node/npm step and verify a real turn with
`cuneifox run chat "Reply with a short greeting." --format json`.

Useful checks and commands:

```bash
cuneifox doctor --format json           # local readiness
cuneifox doctor --online --format json  # one small real model request
cuneifox module list                    # installed / enabled / ready states
cuneifox chat                           # interactive REPL
cuneifox run deep_solve "Solve x^2 = 4" --kb textbook
cuneifox kb create physics --doc ch1.pdf
```

The 1.7.x modular package layout (core `cuneifox` plus feature modules and
local wheels) is documented in [`docs-for-dev/MODULES.md`](docs-for-dev/MODULES.md).

### Use any provider

Cuneifox is provider-agnostic. The **Settings → Quick setup** flow is the
shortest path: pick a provider, paste an API key when the provider needs one,
and choose a model. It includes presets for OpenAI, Anthropic, Google Gemini,
DeepSeek, OpenRouter and other popular endpoints, plus **Custom** for any
OpenAI-compatible API. Local runtimes such as Ollama and LM Studio are
available in **Settings → Providers** and need no key.

The active chat model powers the conversation. Background task models follow
it by default, so switching providers needs no extra work unless you have
explicitly pinned a task. If you did pin any task in **Settings → Task models**,
set it back to **Follow the chat model** when you change providers.

Provider credentials are stored locally under `data/user/settings/` (owner-only
files, masked by the settings API). `data/` is gitignored; never commit it or
share it.

### Docker (local build)

Build the all-in-one image from this checkout and run it on loopback:

```bash
docker build --target production -t cuneifox:local .
docker run --rm --name cuneifox \
  -p 127.0.0.1:3782:3782 \
  -v cuneifox-data:/app/data \
  cuneifox:local
```

Open <http://127.0.0.1:3782>. Compose variants build the same local image:
`docker-compose.yml` adds the PocketBase, Redis and sandbox-runner sidecars
(run through `python scripts/docker_compose.py up -d`), `compose.yaml` is the
rootless-Podman/read-only-rootfs starting point, and `docker-compose.ghcr.yml`
keeps its historical name but builds locally without sidecars. See
[`docs-for-dev/CONTAINERIZATION.md`](docs-for-dev/CONTAINERIZATION.md) for
runtime configuration, bind mounts, ports and security notes. For the
containerized OpenAI Codex login flow, see
[Temporary local Codex OAuth bridge](docs-for-dev/CONTAINERIZATION.md#temporary-local-codex-oauth-bridge).

## Data and configuration

`CUNEIFOX_HOME` names the directory that owns `data/`; it defaults to the
current working directory, and `cuneifox start --home` / `cuneifox init --home`
accept an explicit path. Keep it consistent for every command. The main paths:

| Path | Contents |
| --- | --- |
| `data/user/settings/` | JSON/YAML settings and provider credentials |
| `data/user/workspace/` | Default Content Workspace and generated artifacts |
| `data/user/chat_history.db` | SQLite sessions, messages, turns and practice data |
| `data/knowledge_bases/` | Knowledge-base indexes and versioned source data |
| `data/system/` | Accounts, grants, audit records and owner credentials |

The Open Cuneifox desktop app uses its own runtime home under
`~/Library/Application Support/Open Cuneifox/workspace/data` on macOS and
`%LOCALAPPDATA%\Open Cuneifox\workspace\data` on Windows. Back up the whole
`data/` tree to preserve settings, sessions, memory and knowledge bases. See
[`docs-for-dev/DATA_STORAGE.md`](docs-for-dev/DATA_STORAGE.md) and
[`docs-for-dev/workspaces.md`](docs-for-dev/workspaces.md).

Provider auth (`openai-codex` OAuth login; `github-copilot` GitHub device login; `codebuddy` validates CodeBuddy SDK auth and starts login when needed)
is available from the CLI (`cuneifox provider login <provider>`) or Web
Settings. The guided `cuneifox init` wizard and `cuneifox config apply` can
configure complete provider profiles without putting literal keys in files;
see [`docs-for-dev/AGENT_SETUP.md`](docs-for-dev/AGENT_SETUP.md).

## Documentation

- [`docs-for-dev/README.md`](docs-for-dev/README.md) — developer and agent
  handbook index.
- [`docs-for-dev/AGENT_SETUP.md`](docs-for-dev/AGENT_SETUP.md) — installation,
  configuration, verification and troubleshooting.
- [`docs-for-dev/CUNEIFOX_CORE.md`](docs-for-dev/CUNEIFOX_CORE.md) — local-first
  layer, local tools, extension registry and API surface.
- [`docs-for-dev/CONTAINERIZATION.md`](docs-for-dev/CONTAINERIZATION.md) —
  locally built containers, Compose, remote/reverse-proxy deployments and
  security notes.
- [`docs-for-dev/MODULES.md`](docs-for-dev/MODULES.md) — module ownership,
  source development and local wheel installs.
- [`SKILL.md`](SKILL.md) — compact CLI reference and agent skill.
- [`apps/desktop/README.md`](apps/desktop/README.md) — Open Cuneifox desktop
  builds for macOS and Windows.
- [`plugins/`](plugins) and [`examples/`](examples) — agent skills and runnable
  examples.

Cuneifox has no hosted service in this checkout: run it locally, and do not
expect published downloads or container registries.

## Repository layout

| Path | Purpose |
| --- | --- |
| `cuneifox/` | Python package: runtime, capabilities, tools, services, modules and `cuneifox/local/` local-first layer |
| `cuneifox_cli/` | Typer CLI entry point and setup/doctor commands |
| `web/` | Next.js Web app (chat, Data Studio, Quiz Studio, Core, themes, pet) |
| `apps/desktop/` | Open Cuneifox Electron shell and per-platform packaging |
| `docs-for-dev/` | Developer and agent documentation |
| `examples/` | Runnable examples, including memory evaluation |
| `scripts/` | Installation, module, Docker and maintenance helpers |

## License and third-party notices
## License and third-party notices

Cuneifox is licensed under the Apache License 2.0; see [`LICENSE`](LICENSE).
Cuneifox builds on upstream **DeepTutor** (`https://github.com/HKUDS/DeepTutor`,
Apache-2.0), with modifications noted in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
Third-party components, vendored code and their license texts are listed in
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). The version is defined
in [`cuneifox/__version__.py`](cuneifox/__version__.py).
