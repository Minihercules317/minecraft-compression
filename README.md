# Minecraft spatial-representation research

How should a large language model be given Minecraft world data so that it can reason about it accurately and
cheaply? This repository is a research prototype that measures the options: text encodings of voxel regions,
prior-art formats from three existing projects, and a query-tool approach, compared on token cost (proxy and
real), losslessness, speed, and a ground-truth spatial-reasoning eval.

**Read [findings.md](findings.md) first.** Prior-art review: [docs/prior_art.md](docs/prior_art.md).

Nothing here is a Minecraft mod; it is a standalone Python study (numpy + two tokenizer libraries).

Written by Claude (Claude Code), November 2026: the code, experiments and write-ups. The project owner set the
question and direction and reviewed the results.

## Setup

```bash
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
./run.sh -m unittest discover -s tests          # 10 tests, ~1 s
```

`./run.sh` runs any script or module with `PYTHONPATH=src` and the local venv. No global packages are needed.
The first tokenizer use downloads two public BPE vocabularies via `tiktoken`; `vendor/claude-legacy-tokenizer.json`
is Anthropic's published Claude-2-era tokenizer (obtained from the `Xenova/claude-tokenizer` mirror on Hugging Face;
byte-identical to the copy the MIT-licensed Anthropic Python SDK shipped, see `vendor/NOTICE`).

## Reproduce every result

| command | writes | what it measures | needs a model? |
|---|---|---|---|
| `./run.sh experiments/tokenizer_probe.py` | `results/tokenizer_probe.md` | proxy-token cost of ids, runs, coordinates, box syntaxes | no |
| `./run.sh experiments/bench_encoders.py --sizes S M L` (and `--sizes XL --worlds terrain caves structures industrial modded`) | `results/bench_{S,M,L,XL}.md/.json` | bytes, proxy tokens, ratios vs both JSON baselines, encode/decode time, exact round trip, fidelity of lossy prior art | no |
| `./run.sh experiments/bench_tools.py` | `results/bench_tools.md` | local store performance; token cost of answering by tools (scripted plans) vs dumps | no |
| `./run.sh experiments/eval_build.py` | `eval/pack/`, `eval/key/`, `results/eval_prompt_tokens.md` | builds the reasoning eval: 5 worlds, 62 questions, one prompt per (representation, world): 70 prompts | no |
| `./run.sh experiments/eval_grade.py eval/runs/<run>` | `results/eval_<run>.md/.json` | grades a run against ground truth | no (grades existing replies) |
| `./run.sh scripts/collect_subagent_run.py eval/runs/sonnet_pilot` | `eval/runs/sonnet_pilot/*.txt`, `results/eval_sonnet_pilot_audit.md` | extracts replies + protocol audit from Claude Code subagent transcripts | reads transcripts of the pilot |
| `./run.sh experiments/eval_cost.py eval/runs/sonnet_pilot` | `results/eval_sonnet_pilot_cost.md` | real input/output tokens and cost per representation | same |
| `./run.sh scripts/token_probe_collect.py <agent id>` / `token_probe2_collect.py world=<agent id> ...` | `results/token_probe_real.md`, `results/real_tokens_by_format.md` | **real** Sonnet token costs from usage metadata | same |
| `./run.sh scripts/run_eval_anthropic.py --estimate` | – | prints the size of an API eval run without calling anything | no |
| `./run.sh scripts/run_eval_anthropic.py --i-approve-paid-api-calls ...` | `eval/runs/<name>/` | the same eval through the Claude API | **yes, billed — never run here** |
| `./run.sh scripts/count_tokens_anthropic.py --i-approve-api-calls` | `results/claude_tokens.md` | exact token counts for every encoder via `count_tokens` | API key — never run here |

All generators and question sets are seeded; re-running reproduces the tables exactly (timings aside). The
subagent pilot (`eval/runs/sonnet_pilot/`) is a recorded run: its replies and usage are checked in, its
transcripts live in the local Claude Code project folder, and `eval/runs/sonnet_pilot/NOTES.md` explains how it
was executed.

## Layout

```
src/mcspatial/
  world.py        World = uint16 [y,z,x] array + palette of full block-state strings; save/load
  generators.py   six seeded synthetic worlds: terrain, caves, structures, industrial, entropy, modded
  encoders.py     lossless text encodings + decoders (JSON baselines, grids, RLE, cuboids, octree,
                  hybrid, tokenizer-aware variants, opaque zlib+base64 reference); format primers
  priorart.py     re-implementations of the MCMCP / mc-agent-mcp / MCP-for-Minecraft region formats
  tokens.py       three PROXY tokenizers (cl100k, o200k, legacy Claude) behind one interface
  store.py        SectionStore: Minecraft-style 16³ sections, histograms, change log (the mod-side model)
  tools.py        ten LLM-facing query tools over the store + their JSON tool definitions
  toolcli.py      CLI wrapper so any agent harness can call the tools
  evals.py        eval worlds, question generators with programmatic ground truth, prompts, grader
experiments/      runnable experiments (see table above)
scripts/          gated API scripts and subagent-transcript collectors
tests/            round-trip, store, tools-vs-planted-defects, grader tests
eval/pack         prompts, worlds, questions      eval/key  answers (kept apart from prompts)
eval/runs         recorded model runs             eval/token_probe*  files used to measure real tokens
examples/         the same 24x8x24 factory in every format, plus a tool-call transcript
results/          every table quoted in findings.md
docs/prior_art.md review of the three existing projects
```

## Synthetic worlds

All built by `generators.py` (rules in each docstring), sizes S 16³, M 32³, L 64³, XL 128×64×128:

* **terrain** – noise heightmap, strata, water, ore veins, trees with correct `distance` leaf states
* **caves** – noise-carved voids, rock blobs, lava/water pools, ores, dripstone
* **structures** – a house (door halves, stair gable, panes), mine tunnel with one planted collapse, wall, tower, repeated huts
* **industrial** – GregTech-like factory: generator, cable trunk and branches, machines, a decoy fluid line, 3×4×3
  blast-furnace multiblocks; planted defects: cable gap, detached machine, pipe-only contact, missing coil, wrong coil
* **entropy** – i.i.d. uniform over 24 blocks (4.58 bits/block; incompressible)
* **modded** – 8×8 themed plots from a synthetic 40-mod registry; up to 6,923 distinct block states at XL

Modded block ids are illustrative, not real registry names.

## Conventions and decisions

* Coordinates: x east, y up, z south; encodings use region-local coordinates plus an `origin` header.
* "Lossless" means the exact block-state string at every cell survives decode(encode(w)); tests enforce it for
  every encoder on 11 worlds including odd sizes, a negative origin and >72-state palettes.
* Baselines are always named: **A** `json_naive` (every cell), **B** `json_sparse` (most common block omitted).
* Token counts in `results/bench_*.md` are **proxy** counts (default `o200k`). Real Sonnet 5.5 counts exist for
  the three eval worlds (`results/real_tokens_by_format.md`) and for format building blocks
  (`results/token_probe_real.md`); findings.md says which conclusions changed.
* The API eval runner deliberately does not enable server-side refusal fallbacks: a silent switch to another
  model would mix models inside one eval. A refusal is recorded instead.
* No paid API call was made. The model evidence comes from 23 Claude Code subagent runs (Sonnet 5.5) plus four
  file-reading runs used purely as a token meter, all approved by the project owner and audited for protocol
  compliance (`results/eval_sonnet_pilot_audit.md`).

## Regenerating the examples

```bash
./run.sh -c "
from mcspatial import evals; from mcspatial.encoders import by_name
w = evals.eval_worlds()['factory']
print(by_name('cuboids_paint').encode(w))"
```

## Licence

MIT, see `LICENSE`.
