# Findings

Status: first research pass, 2026-11-09. Everything below is tagged by how it is known:

* **[measured]** – produced by code in this repo; the file in `results/` is named.
* **[measured, real model]** – Claude Sonnet 5.5 actually did it (23 eval runs + 4 token-meter runs through
  Claude Code subagents; no API key, no paid API call).
* **[estimate]** – derived from measurements by arithmetic or a scripted stand-in; not directly observed.
* **[unverified]** – a hypothesis this project has not tested.

## 1. Bottom line

1. **Custom representations reduce size enormously, and it barely matters which good one you pick.** Against
   naive per-block JSON (18.7 proxy tokens/block), the better encodings are roughly 1,000–1,800× smaller on built
   and industrial areas, 70–275× on terrain, 20–50× on caves, and nothing beats ~0.5–0.8 tokens/block on random data
   [measured: `results/bench_L.md`]. On the real Sonnet tokenizer the five best lossless formats are within
   25% of each other (0.29–0.36 tokens/block on the eval worlds) [measured, real model:
   `results/real_tokens_by_format.md`].
2. **Compression cannot make "send the loaded world" viable.** Natural terrain and caves cost about 0.07–0.4
   tokens/block in the best formats, and that rate is flat from 262k to 1M blocks [measured:
   `results/bench_L.md`, `bench_XL.md`]. A client's loaded area holds tens of millions of blocks, i.e. millions
   of tokens per question [estimate]. The premise "find a compact enough encoding of the world" is the wrong
   target; the encoding question only matters for *small region views*.
3. **Query tools matched the best dump formats on accuracy and were the cheapest approach.** 41/42 correct, same as the best
   dump formats, at the lowest total cost, and their cost stays flat as the region grows (one `trace_network`
   answer: 439–955 tokens for factories from 4.6k to 410k blocks, while the best dump grows 744 → 18,571)
   [measured, real model: `results/eval_sonnet_pilot.md`, `eval_sonnet_pilot_cost.md`; measured:
   `results/bench_tools.md`].
4. **The cost that matters is the model's thinking, not the input.** Output (reasoning) tokens were 74–95% of
   the cost of every compact dump format (43% for naive JSON). Flat RLE had the cheapest input and the *highest*
   total cost (15k thinking tokens per run, 3–4× the other dump formats) and the worst accuracy [measured, real model].
5. **A representation can be token-cheap and unusable.** Flat RLE answered 29/29 on the two structured worlds
   and 4/13 on the irregular cave: all four block lookups wrong, all four connectivity questions answered "yes"
   (two are "no")
   [measured, real model].
6. **Proxy tokenizers mislead in one specific way.** OpenAI-style BPE merges runs of identical letters; the
   Sonnet tokenizer does not. A written-out run of one letter costs 1.0 real token per cell (proxy: 0.16), so
   "packed" letter grids save nothing over spaced grids (1.06 vs 1.15 real tokens/block). Dots do merge (0.12
   per cell). Digits behave as the proxy predicts [measured, real model: `results/token_probe_real.md`].
7. **Prior art already has the core techniques but not the evidence.** Greedy cuboid merging, labelled character
   slices, text RLE, palettes, change feeds and flood-fill tools all exist in the three reviewed projects. None
   measures tokens with a tokenizer or tests comprehension, two of them silently drop block states, and their
   envelopes cost 1.75–2× the tokens of a lean syntax for the same content
   ([docs/prior_art.md](docs/prior_art.md)).

Recommendation: build the mod around **a local section store plus query tools**, with `get_region` as an
escape hatch that returns exact, compact region views (lean cuboids for built areas, labelled dot-grids for small
irregular ones). Do not invest further in a general world-compression language.

## 2. What was implemented

* Six seeded world generators and a dense world model with full block-state strings (`generators.py`, `world.py`).
* 23 lossless text encoders/variants with decoders, plus 7 prior-art format re-implementations (3 exact, 4
  lossy or conditionally lossy by design); a per-section adaptive hybrid; a delta-coded palette; two tokenizer-aware variants designed after
  the real-tokenizer measurements (`encoders.py`, `priorart.py`).
* A Minecraft-style section store with histograms and a change log, ten query tools, and a CLI for them
  (`store.py`, `tools.py`, `toolcli.py`).
* A reasoning eval: 5 worlds, 62 questions (31 retrieval, 15 geometric, 10 topological, 6 structural) with
  ground truth computed from the raw voxels, prompts for 14 representations, exact-match grader (`evals.py`).
* Benchmarks for tokens/bytes/time/fidelity, tool cost, and real-token measurement through usage metadata.
* Tests: every lossless encoder round-trips exactly on 11 worlds (odd sizes, negative origin, >72 states); tool
  output agrees with the planted defects; the grader accepts the key and rejects near-misses.

## 3. Token efficiency

### 3.1 What a token buys (format building blocks)

Real = Claude Sonnet 5.5, measured by context growth when a subagent reads a 500-item file (method and error
bars in `results/token_probe_real.md`). Proxy = `o200k`.

| building block | real tokens / item | proxy | consequence |
|---|---:|---:|---|
| grid cell `a b c` (letter + space) | 1.01 | 1.00 | a spaced grid is exactly 1 token per block |
| grid cell packed, random letters `abgb` | 0.76 | 0.49 | packing saves 24%, not 51% |
| run of one letter written out `aaaa` | **1.01** | **0.16** | letter runs do not merge on the real tokenizer |
| run of dots `....` | 0.12 | 0.04 | punctuation runs do merge: use `.` for the dominant block |
| two-letter id `ab ` | 1.93 | 1.08 | the 27th block state doubles the per-cell cost |
| one-word mnemonic id `stone ` | 2.32 | 1.16 | readable ids are not free |
| RLE run `a12 ` | 2.96 | 2.00 | |
| number + separator `12 ` | 1.97 | 1.96 | **separators cost a full token** |
| range field `3-12 ` | 3.97 | 3.96 | |
| zero-padded 3-digit group `012` | **1.01** | 1.00 | one token per coordinate with no separator |
| MCMCP box `[3,0,0,0,15,5,15],` | 15.1 | 14.0 | vs 6 for six padded groups |
| full vanilla block state | 20.0 | 12.0 | state strings cost 1.6× the proxy estimate |
| full modded block state | 27.7 | 17.2 | a 1,000-state palette ≈ 28k tokens |
| naive JSON cell `{"x":..,"block":..}` | 31.5 | 19.7 | |

Hypothesis A verdict: **partly right.** Short ids are worth it (a full state costs 20–28 tokens, an id 1–2), but
the id alphabet barely matters beyond "single lowercase letters first". Base64/packed binary is a dead end: it is
unreadable, and base64 of zlib output is at best ~2× smaller than the best readable text and worse on noise
[measured: `zlib_b64` rows]. The real lever is the *palette*: in heavily modded areas it dominates (roughly 60% of all tokens at 64³
with 1,774 states). Delta-coding states against their block (`=<base> facing=south`) cuts that by 23% [measured,
proxy]; sending only the states present in the requested region cuts it more [unverified at scale].

### 3.2 Whole encodings, by world type

Proxy tokens per block at 64³ (262,144 blocks) [measured: `results/bench_L.md`]. Baseline A `json_naive` is
≈18.7 everywhere (measured at 16³ and 32³; too large to tokenize at 64³). `pa_` = prior-art formats.

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_sparse (baseline B) | 11.35 | 15.36 | 5.06 | 1.01 | 18.52 | 1.49 |
| grid (1 id per cell, spaced) | 1.018 | 1.017 | 1.018 | 1.018 | 1.017 | 1.151 |
| rle_rows_dedup | 0.091 | 0.421 | 0.016 | 0.015 | 1.016 | 0.214 |
| rle_flat | **0.068** | 0.397 | 0.017 | 0.018 | 0.999 | 0.216 |
| cuboids (exact partition) | 0.256 | 1.013 | 0.018 | 0.020 | 5.337 | 0.351 |
| cuboids_paint (ordered overwrite) | 0.127 | 0.698 | 0.014 | 0.014 | 6.090 | 0.297 |
| cuboids_p3 (paint + padded coords) | 0.097 | 0.515 | **0.011** | **0.010** | 4.755 | 0.257 |
| octree | 0.245 | 0.791 | 0.092 | 0.107 | 1.286 | 0.278 |
| hybrid (best body per 16³) | 0.082 | 0.415 | 0.018 | 0.018 | 0.603 | 0.218 |
| hybrid + delta palette | 0.081 | 0.415 | 0.018 | 0.018 | 0.603 | **0.168** |
| dotgrid | 0.138 | **0.350** | 0.017 | 0.013 | **0.556** | 0.222 |
| pa_mcmcp_boxes | 0.414 | 1.576 | 0.033 | 0.040 | 12.00 | 0.639 |
| pa_mcmcp_slice | 0.242 | 0.400 | 0.148 | 0.095 | 0.715 | 0.307 |
| pa_mcmcp_palette | 2.002 | 2.002 | 2.003 | 2.003 | 2.002 | 2.216 |
| pa_mcpfm_layers (+states) | 0.168 | 0.628 | 0.094 | 0.090 | 1.113 | 0.389 |
| *zlib+base64 (opaque reference)* | 0.036 | 0.176 | 0.006 | 0.004 | 0.670 | 0.173 |

Reading it:

* **No single winner.** Cuboids win where a player built things (1,300–1,900× smaller than baseline A, 70–460×
  smaller than baseline B), run-length wins on stratified terrain, per-cell grids win where there is no
  structure to exploit. Cuboids are catastrophic on noise (5–6 tokens/block, worse than a grid).
* **Why cuboids lose on terrain:** a box needs ≥6 numbers; a run needs one. Ragged surfaces produce many
  small boxes. Explicit positions cost tokens; implicit (ordered) positions are free but must be recomputed by
  the reader, which is what breaks flat RLE in section 5.
* **Ordered overwrite** ("paint": write stone as one box, carve ores afterwards) beats exact partition by
  15–50% on every world except pure noise.
* **Adaptive hybrid** is the robust choice (within 1.2–1.8× of the best single format on every world, never
  catastrophic; it picked flat RLE for 49/64 terrain sections and packed grid for all 64 entropy sections) but
  is never the cheapest, and larger
  sections (32³) beat 16³ sections. Complexity not justified by this evidence.
* **Octree text** is dominated everywhere. Abandon.
* Encode times in pure Python are 10–800 ms for 262k blocks; this is not a bottleneck for region views.

### 3.3 Real tokens for the same encodings

The three eval worlds (factory 24×8×24, village 24×16×16, cave 16³; 14,848 blocks), data only, on the real
tokenizer [measured, real model: `results/real_tokens_by_format.md`]:

| encoder | factory | village | cave | total | real / proxy |
|---|---:|---:|---:|---:|---:|
| cuboids_p3 | 971 | 955 | 2,389 | **4,315** | 1.05–1.25 |
| rle_flat | 1,056 | 1,172 | 2,639 | 4,867 | 1.42–1.45 |
| hybrid | 1,137 | 1,218 | 2,653 | 5,008 | 1.40–1.45 |
| cuboids_paint | 1,122 | 1,077 | 3,096 | 5,295 | 1.04–1.21 |
| rle_rows_dedup | 1,159 | 1,283 | 2,879 | 5,321 | 1.28–1.33 |
| dotgrid | 1,127 | 1,551 | 3,484 | 6,162 | 1.47–1.68 |
| cuboids | 1,204 | 1,295 | 4,304 | 6,803 | 1.03–1.18 |
| pa_mcmcp_boxes | 2,279 | 2,281 | 7,361 | 11,921 | 1.10–1.21 |
| pa_mcmcp_slice | 3,315 | 4,371 | 4,646 | 12,332 | 1.44–1.53 |
| grid_packed | 5,216 | 6,418 | 4,136 | 15,770 | **2.22–3.75** |
| grid | 5,362 | 6,967 | 4,696 | 17,025 | 1.02–1.04 |

Naive sparse JSON for the factory alone is about 28,000 real tokens (1.6× its proxy count). The proxy ranking
survives except for `grid_packed`, which drops from 7th to 10th. Number-heavy formats are predicted almost
exactly by the proxy; letter-run-heavy formats are not. So: **the proxy tables above are within ~5–25% for cuboid and box formats, about 1.3–1.5× low
for RLE and character-grid formats, 1.6× low for anything dominated by block-state strings or JSON, and wrong
for any format that writes out runs of letters.**

Two variants were designed from the building-block table and then measured: `cuboids_p3` (digits only, three
per coordinate) is the cheapest format measured, 18% below `cuboids_paint`; `dotgrid` (`.` for the dominant
block, z-labelled rows, row/layer dedup) is half the cost of MCMCP's `slice` and 2.6× cheaper than a letter
grid. **Neither has been tested for comprehension** [unverified].

## 4. Tools versus dumps (Hypothesis D)

[measured: `results/bench_tools.md`] unless noted.

* The store is cheap: vanilla-style packed sections need 40–100 KiB for 262k blocks; `get` and `set` are
  sub-microsecond to ~2 µs in Python, a 32³ region extract 30 µs, a histogram-pruned search 0.03–0.34 ms,
  labelling every air pocket in a 262k-block cave 28 ms.
* Ten tool definitions cost 1,447 proxy tokens once (cacheable). A scripted "competent agent" plan needs about
  one call and 92 tokens of tool traffic per question, and in all 62 cases the ground-truth answer is
  literally present in the tool output [estimate of what a model would spend; the pilot then confirmed the
  order of magnitude: 9.3 calls and ~3.5k tokens of traffic for 13–15 questions].
* On the tiny eval regions, total input for all 62 questions is about equal for tools and the best dump
  (10.7k vs 11.2k proxy tokens). The gap opens with size: the dump is O(region), the tool answer is O(answer).
* Updates: a block change is O(1) in the store. Re-encoding a 64³ view costs ~100 ms and resends ~4.7k tokens,
  invalidating any prompt cache from the first changed byte; appending `set x y z <state>` lines after the
  cached view costs ~10 tokens per change and keeps the cache valid.
* Specialised tools remove reasoning rather than just data: `trace_network(start, via, targets)` returns the
  machines *not* touching a cable network; `diff_regions` compares a broken multiblock with a working one
  (output for the planted defect: "1 of 36 cells differ … B 10 3 20 = minecraft:air"); `path_exists` reports
  where a search got stuck and what blocks it.

Hypothesis C (graph/semantic views): the useful form is a *tool result*, not a standing encoding. Every
network answer is computed by face adjacency and says so. Real mods break that assumption (cable sidedness,
covers, insulated vs bare, pipe filters live in block-entity data, which a client may or may not have). The
`decoy_contact` defect in the factory world (a machine touching a fluid pipe but no cable) is there to keep
that distinction testable.

## 5. Can the model actually read these? (pilot)

[measured, real model: `results/eval_sonnet_pilot.md`, `eval_sonnet_pilot_cost.md`, `eval_sonnet_pilot_audit.md`]

Setup: Claude Sonnet 5.5, three worlds, one run per (representation, world), each run answering all 13–15
questions of its world; 23 runs, all completed, all protocol-compliant (dump arms used no code or other files;
every dump run reproduced the tail of its data, so no prompt was truncated).

| representation | retrieval | geometric | topological | structural | all | real prompt tokens / run | thinking+answer tokens / run | est. cost / run |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| json_sparse (factory only) | 6/6 | 2/2 | 3/3 | 4/4 | 15/15 | 30,005 | 4,553 | $0.106 |
| grid | 16/18 | 9/9 | 9/10 | 5/5 | 39/42 | 8,519 | 5,218 | $0.069 |
| grid_packed | 18/18 | 8/9 | 9/10 | 5/5 | 40/42 | 8,115 | 4,702 | $0.063 |
| rle_flat | 14/18 | 6/9 | 8/10 | 5/5 | **33/42** | 3,798 | **15,369** | **$0.161** |
| cuboids | 18/18 | 9/9 | 9/10 | 5/5 | 41/42 | 4,969 | 4,324 | $0.053 |
| cuboids_paint | 17/18 | 8/9 | 10/10 | 5/5 | 40/42 | 4,556 | 5,714 | $0.066 |
| pa_mcmcp_slice | 18/18 | 9/9 | 9/10 | 5/5 | 41/42 | 6,406 | 3,696 | $0.050 |
| **tools** | 18/18 | 9/9 | 9/10 | 5/5 | **41/42** | 2,411 (5,921 incl. tool traffic) | **2,261** | **$0.035** |

What this does and does not show:

* **Ceiling effect.** At 4–6k blocks, Sonnet reads almost anything. 39/42 versus 41/42 is one or two
  questions; with one run per cell those differences are noise (a 95% interval for 41/42 is roughly 87–100%).
  The pilot cannot rank the top six.
* **The one robust separation is flat RLE on irregular data**: 4/13 on the cave after 29/29 on the two
  structured worlds. Finding a cell means summing hundreds of run lengths; on the factory it did that correctly
  at the price of 28,312 thinking tokens.
* **Structural and topological questions were not harder than retrieval** for any format that keeps positions
  explicit: all 36 multiblock-defect answers (every arm) and all 24 cave path answers outside flat RLE were right.
* **One question fooled six of nine arms, including tools**: "how many separate groups of cable?" (3; most said
  2). Two cable groups meet only through the generator block, which is not a cable. The tools run never called
  `connected_components`; on the small factory it made a single `get_region` call and reasoned from that.
* **Models take the dump when it is cheap.** Both tools runs on the 4.6k-block factory fetched the whole region
  once; on the village and cave the model used 13–14 targeted calls and got everything right. An early run
  told to "be economical" made the same single call and missed two questions (13/15). Tool descriptions and
  size guards steer this, and the wording of the instruction changed the outcome.
* **Cost is dominated by thinking.** Sonnet 5.5 bills output at 5× input. Formats that make the model compute
  positions pay for it in output; tools move that computation to the client.

Threats to validity: one model, one run per cell, tiny regions, 42 questions per arm; subagents carry Claude
Code's system prompt; prompts were delivered through a file reader that prefixes line numbers, which may help
row-indexed formats; 17 of 23 runs were interrupted by an account usage limit after reading their prompt and
resumed from their transcript; default reasoning effort.

## 6. Verdicts on the original hypotheses

| hypothesis | verdict | evidence |
|---|---|---|
| A. compact block ids | Keep, but it is a small lever. Single letters; `.` for the dominant block; the palette is the real cost in modded areas. Base64/ASCII packing: abandon. | §3.1 |
| B. spatial region encoding | Works (two to three orders of magnitude vs naive JSON), already exists in prior art, and is world-type dependent. Useful for region views only. | §3.2, §3.3 |
| C. semantic / graph representation | Valuable as computed tool results with explicit assumptions, not as a standing world encoding. | §4 |
| D. spatial querying | The best-supported direction: equal accuracy, lowest cost, the only approach whose cost does not grow with the loaded area. | §4, §5 |

## 7. What surprised me

* Plain flat RLE beats greedy cuboids on terrain by 2× in tokens, and then turned out to be the one format the
  model could not read on irregular data.
* Output tokens, not input tokens, decided the cost ranking. The most compact input was the most expensive run.
* The tokenizer proxy was right about digits and wrong about letters by up to 6×; a single design choice (`.`
  versus a letter for air) changes the cost of an air cell 8×, and MCMCP happens to have made the right one.
* Readable one-word ids cost 2.3 tokens against 1.0 for a letter; I had assumed they were free.
* Given good tools, the model still preferred one big `get_region` when the region was small enough.
* A usage-metadata side channel gives exact token counts for any text without an API key (context growth
  between consecutive requests), accurate to a few tokens once a one-time 1.8k-token overhead on the first tool
  result is calibrated out.

## 8. Keep, drop, undecided

**Promising**

* Section store + query tools as the primary interface; `trace_network`, `diff_regions`, `path_exists`,
  `connected_components` as the high-value tools.
* Lean cuboid views for built/industrial regions (exact partition was 41/42; paint is 22% cheaper and was 40/42).
* Labelled dot-grid slices for small irregular regions (MCMCP's design, minus the JSON envelope).
* Full block states always; region-local palettes; delta palette for large modded palettes.
* Delta lines appended after a cached view for incremental updates.

**Abandon**

* Whole-loaded-world dumps in any encoding.
* Naive JSON, JSON int-array palettes, octree text, base64/zlib "packed" forms as model input.
* Flat (whole-volume) RLE as something a model reads.
* Packed *letter* grids as a token saver; mnemonic word ids as "free".
* Any format that drops block states or has fewer symbols than block types.
* A per-section adaptive format: its robustness is real, but region views can simply choose cuboids or
  dot-grid by asking the tool.

**Undecided (needs the next experiment)**

* Whether `cuboids_p3` and `dotgrid` are read as accurately as their plainer relatives.
* Whether paint-order cuboids cause errors at larger sizes (overwrite semantics are a known risk).
* Row-wise RLE with dedup (cheap, positions still local to a row) as a middle ground.
* How accuracy degrades with region size for each view; where the tool approach starts to need planning help.

## 9. Proposed architecture for the mod

1. **Store:** reuse the client's own palette-packed sections; add per-section block histograms, a block-entity
   position index, and a change log keyed by a version counter. No custom compression is needed locally.
2. **Interface:** tools first. Keep the definition set small and cached. Every result in absolute world
   coordinates with full block states and a per-result legend, never a session-wide palette the model must
   remember.
3. **Region views** (`get_region`): cuboids for structure-like regions, labelled dot-grid for small irregular
   ones, with hard size limits that redirect to `summarize_region`/`find_blocks`. Report unloaded chunks as
   unloaded, never as air (MCMCP does this; mc-agent-mcp does not).
4. **Derived facts:** adjacency-based network tracing and structure diffing computed client-side and labelled
   as geometric. Add mod-specific adapters (GregTech cable connections, multiblock patterns from JEI/pattern
   APIs) behind the same tools where the client has the data; say so when it does not.
5. **Freshness:** answer from the live store on every call; for anything pinned in the prompt, append deltas.
6. **Budgeting:** measure with `count_tokens` for the shipped model and count output tokens; optimise for
   total cost per answered question.

## 10. Next experiments, in order of information per unit cost

1. **Break the ceiling.** Same harness, regions of 20k–110k blocks, ≥5 runs per cell, Haiku and Opus beside
   Sonnet, through the API (no line-number or harness confound), including `dotgrid`, `cuboids_p3`,
   `rle_rows_dedup`, `hybrid`. `scripts/run_eval_anthropic.py` is ready; `--estimate` reports 70 requests and
   ~387k proxy input tokens for the current pack (the two new variants are already in it) (real tokens ~1.3–1.6×, output extra). This is the experiment
   that decides the region-view format.
2. **Tools at realistic scale.** A multi-million-block store, questions that need exploration ("why is this line
   idle"), with and without `get_region` size guards; measure calls, tokens, accuracy, and how often the model
   over-fetches.
3. **Real data.** Export a few areas of a real GregTech/Create base (Anvil region files or a minimal client
   exporter) to check palette sizes, state diversity, and which block-entity data is actually synced to a
   client. The synthetic modded world is the least trustworthy part of this study.
4. **Exact token counts for every table** with `scripts/count_tokens_anthropic.py` (needs a key) or the
   usage-metadata meter used here.
5. **Mod-specific connectivity** for one mod, to measure how often face adjacency gives the wrong answer.

## 11. Novelty ledger

* **Established elsewhere** (credited in docs/prior_art.md): palette + index arrays; greedy cuboid merging;
  character-map layer slices with row labels and `.` for air; text and binary RLE; summaries and heightmaps;
  find/count/NBT tools; air and walkability flood fills; polled and pushed change feeds.
* **Developed here independently, later found in prior art:** greedy cuboid partition (same rule as MCMCP),
  per-row RLE (MCP-for-Minecraft), spaced/packed layer grids.
* **Not found in the reviewed projects, implemented and measured here:** ordered-overwrite cuboids with
  don't-care merging; per-section adaptive body selection; delta-coded palettes; tokenizer-aware coordinate
  syntax; generic query-based network tracing and region diffing; the appended-delta/prompt-cache argument.
  None of these is claimed as new to the wider literature; they are standard compression ideas applied here.
* **Contributions that are about evidence rather than technique:** real-tokenizer measurements showing where
  proxies fail; a ground-truth comprehension eval with a first model run; the finding that reasoning tokens
  dominate cost and that the cheapest input format was the least accurate and most expensive; a fidelity audit
  of existing formats (48–100% of block states preserved).

## 12. Usage disclosure

Model work was done through Claude Code subagents on Sonnet 5.5: 23 eval runs and 4 token-meter runs, roughly
1.2M tokens of plan usage (sum of the harness's per-run counters; approximate). My up-front estimate for the pilot was
0.5M; each subagent carries ~29k tokens of harness prompt that I under-counted, I added one neutral-wording
re-run of the tools arm and four meter runs, and the first launch ran into the account's 5-hour limit. No API
key was used and nothing was published.
