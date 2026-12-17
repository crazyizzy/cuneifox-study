# Cuneifox Core — local-first outer architecture

Cuneifox Core is the deterministic layer around the tutor model: tools that run
entirely on this machine, an extension registry that advertises the Cuneifox
features, counters for the model calls those paths replace, and a frontend
dashboard at `/cuneifox`. Nothing in the local tools imports a language model.

The Python package and CLI are both named `cuneifox` (`cuneifox run`, `cuneifox
start`). **Cuneifox** is the product name shown in the UI, browser metadata,
documentation, login, mascot, and pet.

## What avoids an AI call

| Path | Behaviour | Where |
| --- | --- | --- |
| Local chat tools | Unambiguous arithmetic, percentages, clock questions, and common unit conversions are answered locally before any AI path. | `cuneifox/local/integration.py`, `cuneifox/agents/chat/capability.py` |
| Web Scout query planning | Search queries are built locally by default. An opt-in switch restores the old model-written planner. | `cuneifox/capabilities/web_scout/capability.py` |
| Session titles | On local providers with no configured session-title task model, every new conversation gets a deterministic title (concise openings keep their clean headline; arithmetic-only, code-only, URL-only and longer openings fall back to safe local labels/truncated headlines). Cloud providers and configured/pinned title models keep using the title model. | `cuneifox/services/session/turns/title_service.py`, `titles.local_first` |
| Data Studio | CSV/TSV/JSON parsing, six chart types, statistics, PNG/CSV export — all in the browser. | `/data-studio`, `web/components/data-studio/`, `web/lib/data-studio/` |
| Quiz score reports | Deterministic LaTeX → PDF compilation with Tectonic, plus a CLI script. | `/quizzes`, `cuneifox/services/quiz_studio/score_pdf.py`, `scripts/generate_quiz_score_pdfs.py` |
| Local math drills | Deterministic arithmetic, percent, equation and factorable-quadratic drills with generated answers, step explanations and exact/equivalent answer checking. | `cuneifox/services/math_practice.py`, `POST /api/quizzes/local-math`, Quiz Studio |
| Theme art | 22 original CSS/SVG treatments, no runtime network assets. | `web/app/theme-art.css`, `web/public/theme-art/` |
| Fox pet | Account-scoped sleep/wake state syncs across devices/tabs via `/api/cuneifox/pet`; localStorage is an immediate/offline cache. No model calls. | `web/components/pet/PetFox.tsx`, `web/components/pet/usePetSleep.ts`, `cuneifox/local/pet.py` |

### Deterministic Feynman clarity diagnostics

`cuneifox/local/feynman_feedback.py` reads a learner explanation with the
objective name and the source facets that the assessment was allowed to use,
then returns a deterministic 0–100 clarity score and ordered weaknesses: too
brief, missing key terms, no mechanism or relationship, no concrete example,
vague wording, hedging, and repetition. It is pure standard-library Python and
never calls a model.

When a guided-mastery Feynman check fails, the failed `mastery_assess` result
carries this diagnosis (`feynman_feedback`) and the tutor's next-step
instruction names the weak spots to teach before asking for another
explanation. The semantic assessment remains the mastery gate; the clarity
score is diagnostic evidence, not a pass flag. The behaviour is covered by
`tests/cuneifox/test_feynman_feedback.py` and
`tests/capabilities/test_mastery_semantic_assessment.py`.

## Backend layout

- `cuneifox/local/tools.py` — safe AST calculator, clock, and unit converter
  with strict matchers and metadata. Calculator input never goes through `eval`.
- `cuneifox/local/settings.py` — persisted tool toggles and the
  `search.ai_planner` and `titles.local_first` switches in
  `data/user/settings/cuneifox.json`.
- `cuneifox/local/metrics.py` — local counters in
  `data/user/settings/cuneifox-metrics.json`: local answers served, planner
  bypasses, title-model bypasses, derived AI calls avoided, and per-tool runs.
- `cuneifox/local/ai_relief.py` — read-only usage aggregation over the existing
  durable LLM usage ledger; only numeric totals plus model/task names leave it.
- `cuneifox/local/pet.py` — account-scoped pet sleep state, written atomically;
  exposed through `/api/cuneifox/pet`.
- `cuneifox/local/registry.py` and `cuneifox/local/extensions/*.json` —
  built-in extension manifests for the local tool pack, Data Studio, quiz
  reports, theme art, and the fox pet. Feature entries are discovery/link-only;
  only the wired local tools are toggleable from the Core page.
- `cuneifox/local/integration.py` — the chat preflight used by
  `ChatCapability`. It only handles a bare message that matches an enabled tool,
  does not receive attachments, file/source context, side-chat context, or
  action requests, and emits a normal streamed answer with a `cuneifox_local`
  result engine.
- `cuneifox/api/routers/cuneifox.py` — the `/api/cuneifox` API, mounted through
  `cuneifox/modules/manifests/server.json` and mapped to the chat learning
  surface in `cuneifox/api/routers/auth.py`.

### API surface

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/cuneifox/status` | Core version, enabled tool count, planner mode, AI relief totals |
| GET | `/api/cuneifox/tools` | Local tool metadata and example queries |
| PATCH | `/api/cuneifox/tools/{tool_id}` | Enable or disable a local tool for this account |
| POST | `/api/cuneifox/tools/{tool_id}/run` | Deterministic tool invocation used by the Core dashboard |
| GET | `/api/cuneifox/extensions` | Extension registry cards and links |
| GET | `/api/cuneifox/metrics` | AI-call savings and per-tool counters |
| GET | `/api/cuneifox/usage?days=30&timezone=…` | Actual model calls/tokens/generation time today and over a recent window |
| GET | `/api/cuneifox/pet` | Current account's cross-device pet sleep state |
| PUT | `/api/cuneifox/pet` | Set sleep/wake state (`{"asleep": bool}`) |
| PATCH | `/api/cuneifox/settings` | Toggle the opt-in AI search planner and local-first titles |

## Adding local extensions

Built-in extension metadata lives in `cuneifox/local/extensions/*.json`; user
metadata can live in `data/user/cuneifox/extensions/*.json`. Both are listed by
the registry and shown on the Core page. A new **local tool** also needs a
matcher/handler and entry in `cuneifox/local/tools.py` so the registry and
chat preflight can wire it; metadata alone does not execute code. Chat-facing
tools must remain deterministic, network-free, and safe by default.

## Frontend surfaces

- `/cuneifox` — local tool switches, example runs, local vs actual AI usage,
  planner/title switches, and the extension registry.
- `/data-studio` — deterministic chart/stats workspace.
- `/quizzes` — checkbox “Generate LaTeX score PDF,” the auto-export control,
  per-quiz/combined PDF downloads, `.tex` fallback links, and the **Local math
  drills** quiz generator.
- `/settings/appearance` — 22 art-backed themes.
- Everywhere in the app shell — the cross-device sleepable fox pet, plus the fox
  brand mark and Cuneifox wordmark/logo assets.

## Quiz score PDFs from the command line

Tectonic is used when available; if compilation fails the `.tex` source is kept
and a clear error is returned.

```bash
.venv/bin/python scripts/generate_quiz_score_pdfs.py --list
.venv/bin/python scripts/generate_quiz_score_pdfs.py --all
.venv/bin/python scripts/generate_quiz_score_pdfs.py --quiz <quiz-id> --pdf --out ./reports
.venv/bin/python scripts/generate_quiz_score_pdfs.py --all --combined --tex-only
```

PDFs are also downloadable through `/api/quizzes/{id}/score-pdf` and
`/api/quizzes/reports/combined`, and exports are stored under the workspace's
`chat/deep_question/quiz_studio/exports/` directory.
