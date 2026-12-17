# Cuneifox measurements

Measured on **2026-12-17** on the local checkout:

- Linux `7.3.5-200.fc44.x86_64`, Intel Core i5-8365U (8 threads), **no NVIDIA GPU**
- Python 3.12.16, Node.js 24.22.1
- Web app at `http://127.0.0.1:3782`
- Cloud chat model: **DeepSeek Flash** with default reasoning **off**; background tasks follow the chat model

These are measurements of this checkout, not a controlled cross-provider or
cross-network benchmark. The script below measures local deterministic code;
the chat samples use the live app and the configured DeepSeek API.

## Deterministic Feynman clarity diagnostics

`cuneifox/local/feynman_feedback.py` scores a learner explanation without a
model call. The fixed sample here is:

```text
explanation: "It is when stuff happens because of the thing."
objective:   "Osmosis"
covered:     "water moves across a semipermeable membrane"
```

Result: **15/100, `needs_work`**, with weaknesses:
`too_brief`, `missing_terms`, `no_example`, `vague_language`.

Repeated 10,000 times:

| Metric | Result |
| --- | ---: |
| Differing outputs | **0** |
| Mean time per analysis | 0.0695 ms |
| Median time per analysis | 0.0617 ms |
| 95th percentile | 0.1095 ms |

The new feature has **5 new tests**; the Feynman diagnostic and mastery
semantic-assessment suites together passed **47 tests**:

```bash
python -m pytest tests/cuneifox/test_feynman_feedback.py \
  tests/capabilities/test_mastery_semantic_assessment.py -q
```

A broader mastery regression run (`pytest tests/cuneifox/test_feynman_feedback.py
tests/capabilities/test_mastery* -q`) passed **582 tests**.

The failed semantic check receives the diagnosis in `feynman_feedback`; its
`next_step` and `instruction` name the weak spots and tell the tutor to teach
the most important one before asking again. The semantic assessment still
decides the mastery gate; the clarity score is diagnostic evidence.

## Deterministic math drills

`scripts/measure_cuneifox.py` generated 20 seeds × 7 families × 15 questions =
**2,100 drills**:

| Validation | Result |
| --- | ---: |
| Deterministic mismatches between identical requests | **0** |
| Answer-checker failures | **0** |
| Generation time | 0.116 s |
| Throughput | ~18,110 questions/s |

The checker validates against the module's exact/equivalent answer rules; the
independent family-specific correctness tests are in
`tests/cuneifox/test_math_practice.py`.

## Interactive chat latency

Method: headless Chromium, send one prompt in a fresh conversation, then poll
the page every 250 ms until the answer text is visible. Timings include the
app's normal tool/loop overhead.

Three runs of:

> Translate 'hello' into French. Reply with one word.

| Run | Time to visible answer | Tokens |
| ---: | ---: | ---: |
| 1 | 1.159 s | 180 |
| 2 | 1.403 s | 180 |
| 3 | 1.176 s | 180 |
| **Median** | **1.176 s** | **180** |

One web-grounded question:

> What is the capital of France? Reply with the city name only.

took **13.66 s** and **388 tokens**, with three web sources attached. Web
lookup time varies with the search/fetch path, so this is one observed sample,
not a median.

## Token runway at 1.5 billion tokens

Assumptions: **1.5B total tokens**, DeepSeek Flash, reasoning off, and that
"heavy learning" means sustained tutor turns with some web/source use
(100–150 turns/day at roughly 5k–10k tokens/turn). The short measured turns
above are not heavy-learning turns and are not used for this estimate.

| Heavy-learning shape | Tokens/day | 1.5B lasts |
| --- | ---: | ---: |
| 100 turns/day × 5k | 500k | ~8.2 years |
| 150 turns/day × 10k | 1.5M | ~2.7 years |
| 200 turns/day × 20k (long research/tool days) | 4M | ~1 year |

Formula: `days = 1,500,000,000 / (turns per day × tokens per turn)`.

Background titles, starter suggestions and quizzes add calls. Turning
reasoning back on adds hidden reasoning tokens. If the 1.5B allowance is
monthly rather than total, ordinary heavy study is unlikely to exhaust it.

## Mobile layout checks

Automated Chromium checks ran with the longest rotating home greeting forced
and measured the heading's clipping container, composer bounds, pet bounds,
and horizontal overflow.

Checked widths/heights:

- phones: 320×568, 360×640, 375×667, 390×844, 414×736
- mobile-shell landscape: 667×375
- tablet/small window: 768×1024, 844×390
- desktop: 1200×900, 1440×1000

Result: the heading is not clipped and no horizontal overflow occurs. The pet
dock uses the mobile header below 768px, is hidden at 768–1199px where it would
collide with the composer, and returns as the floating dock at 1200px and
above. On viewports shorter than 520px the decorative home hero is hidden
rather than clipped. These are browser-emulated checks, not physical-device
tests.

## Reproduce the local measurements

```bash
python scripts/measure_cuneifox.py --iterations 10000 --math-seeds 20
```

The live chat samples were taken through the running app with the provider
configured in `data/user/settings/model_catalog.json`; no key or prompt content
is stored in this repository.
