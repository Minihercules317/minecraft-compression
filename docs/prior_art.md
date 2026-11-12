# Prior art: existing Minecraft ⇄ LLM projects

Reviewed 2026-11-09 from shallow clones (read-only; nothing was built or run). Line references are to the
commit named in each section. The descriptions we were given were roughly right for the first two projects
and overstated for the third. **None of the three measures tokens with a tokenizer, and none evaluates
whether a model can actually read its formats.** That gap is what this project works on.

Licences matter for reuse: MCMCP is LGPL-2.1, mc-agent-mcp is MIT, MCP-for-Minecraft is GPL-3.0. Nothing was
copied from any of them; `src/mcspatial/priorart.py` re-implements their *output formats* from the observed
behaviour so they can be benchmarked, and credits each one.

## 1. MCMCP — Mica-Technologies/MCMCP (commit 3a9af5c, LGPL-2.1)

Forge mod for Minecraft **1.12.2** with an embedded MCP server (client endpoint on by default, server endpoint
optional; world edits gated behind a permission flag). By far the most complete of the three (≈120 tools).

Region formats of `server_get_blocks` (`tools/ServerBuildTools.java`):

| format | what it is | notes |
|---|---|---|
| `palette` | JSON palette + flat JSON int array, `index = dx + sizeX*(dz + sizeZ*dy)` | palette order = first encounter, not frequency |
| `boxes` | **greedy cuboid merge**: `[paletteIndex,x0,y0,z0,x1,y1,z1]`, world coords, inclusive | exact partition, grow +x → +z → +y (`regions/BlockBoxes.java:40-81`); air skipped as `rest`; truncates silently-with-warning at `maxBoxes` |
| `slice` | **character map** per layer, rows `"<coord>\|<chars>"`, any of 3 axes | mnemonic chars (first letter of the block path, else a 70-char pool); `.` = air; **lossy above ~70 block types** (overflow char `~`); no decoder |
| `packed` | RLE of (value, run) as LEB128 varints → zlib → base64 | not model-readable; decoder included |
| `surface`, `summary`, `list` | heightmap + top block, counts, explicit list | |

Also: find/count with glob patterns and adjacency filters, block-entity NBT with key projection,
air-flood enclosure and walkability checks, an Immersive Engineering wire tool, and a polled change feed
(`server_changes_since`, ring buffer) plus target/verify/repair diffing. Unloaded chunks are reported as
`mcmcp:unloaded`, never as air. Block state is the 1.12.2 `mod:block:meta` id (lossless for stored state;
property names opt-in).

Evidence offered by the authors: byte counts and unmeasured statements in comments ("often 20-100x smaller").
No tokenizer, no comprehension test.

## 2. mc-agent-mcp — ArchitektSpeer/mc-agent-mcp (commit 3cf75f3, MIT)

Fabric **client-only** mod for 1.21.11 that drives the player (29 tools). Reads only client-loaded chunks —
the same boundary our intended mod has.

`get_blocks` formats (`client/blocks/BlockCodec.java`):

| format | what it is | notes |
|---|---|---|
| `rle` (default) | base64 of big-endian int32 runs `(runLength << 12) \| paletteIndex` | binary; not model-readable |
| `layers` | one string per Y level, **highest Y first**, rows joined by `\n`, one char per block | only **11 symbols**, assigned `index mod 11`; with ≥12 block types symbols collide and the legend keeps the last one |
| `json` | `{x,y,z,b}` per non-air cell | |

**Block states are dropped everywhere** (registry key only). Unloaded chunks read as air. Has a real incremental
mechanism: a mixin marks dirty chunks, a per-tick sparse diff is exposed by poll and by SSE push
(`get_block_changes`, `subscribe_blocks`), though replacements are reported as `{from:"-",to:new}`.

Evidence: byte sizes on a synthetic 48³ sine terrain (0.42 B/cell for `rle`). One code comment records a real
comprehension observation — "Models misread an unlabeled stack (bottom-up is the natural guess), so label it" —
but there is no eval.

## 3. MCP-for-Minecraft — TianYaYou/MCP-for-Minecraft (commit 9305270, GPL-3.0)

Python MCP server + NeoForge 1.21.1 client mod for a build-in-staging workflow (7 tools). One inspection tool,
`world_inspect_region`, with three "detail levels" (`architect_mcp/voxel_processor.py`):

| level | what it is | notes |
|---|---|---|
| `census_only` | block counts and percentages | |
| `sparse_non_air` | explicit list with optional states | **hard-capped at 500 entries** |
| `layer_slices` | per-layer rows, **text RLE** `A*6,.*4,B`, ascending y | states always dropped; 72 symbols then `[n]`; no row/column labels |

The advertised 3,000-token budget is not enforced: "TokenGuard" estimates `len(json)/3.8` and only attaches a
warning. The "85% compression" claim has no measurement behind it. No search, no block entities, no
connectivity, no incremental updates.

## What is established, and what is not

| technique | status before this project | what this project adds |
|---|---|---|
| palette + index array | established (all three; Minecraft itself) | token cost measured: 2.0 tok/block as a JSON int array (proxy) |
| greedy cuboid merging, exact partition | **established (MCMCP `boxes`)** | same algorithm re-implemented; a lean line syntax costs 1.75× fewer real tokens than MCMCP's JSON envelope for the same merge rule |
| character-map layers with `.` for air, row labels | **established (MCMCP `slice`)**; unlabeled variants in the other two | measured that `.` is the right choice for a tokenizer reason (dot runs merge, letter runs do not); lean `dotgrid` variant with dedup costs half of `slice` |
| text RLE per row | established (MCP-for-Minecraft) | id-first syntax, row/layer dedup, whole-volume variant; measured failure mode on irregular data |
| binary RLE / zlib / base64 | established (MCMCP, mc-agent-mcp) | measured: base64 is not token-efficient enough to matter and is unreadable |
| statistical summaries, heightmaps | established (MCMCP, MCP-for-Minecraft) | — |
| find/count/NBT query tools | **established (MCMCP especially)** | — |
| flood-fill connectivity tools | established for air/walkability (MCMCP) | generalised to any block query (`trace_network`, `connected_components`, `path_exists`), plus `diff_regions` for multiblock debugging |
| incremental change feeds | established (MCMCP poll, mc-agent-mcp push) | analysed against prompt caching: append deltas after the cached view |
| ordered-overwrite ("paint") cuboids with don't-care merging | not found in the three projects (the idea itself is old: it is how `/fill` scripts and painter's-algorithm encoders work) | implemented + measured: 22% fewer real tokens than exact partition on the eval worlds |
| per-section adaptive choice of body | not found | implemented + measured: never catastrophic, rarely the cheapest |
| delta-coded palette for modded states | not found | implemented + measured (proxy): −23% tokens on a 1,774-state world |
| tokenizer-aware coordinate syntax | not found | measured on the real tokenizer: zero-padded 3-digit groups cost 1 token per coordinate vs 2 |
| **token measurement with a real tokenizer** | **absent in all three** | done for Sonnet 5.5 via usage metadata; proxies shown to mis-rank packed grids by 3× |
| **LLM comprehension evaluation** | **absent in all three** | harness with 62 ground-truth questions + a 23-run pilot |

Fidelity of the prior-art formats on our worlds (64³, % of cells whose exact block state survives a round trip):

| format | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| MCMCP `slice` | 100% | 100% | 100% | 100% | 100% | 95.7% |
| mc-agent-mcp `layers` | 48.6% | 60.3% | 72.6% | 96.0% | 50.0% | 94.6% |
| MCP-for-Minecraft `layer_slices` | 82.0% | 71.4% | 98.5% | 98.3% | 95.8% | 97.1% |

(MCMCP `boxes` and `palette` are exact. The mc-agent-mcp number stays low even if block states were kept, because
of the 11-symbol collision.) For a modpack assistant, losing `facing=`/`axis=`/connection states is disqualifying:
those properties are exactly what "why isn't this machine working" questions depend on.

Deviations of our re-implementations from the originals are listed at the top of `src/mcspatial/priorart.py`.
The MCMCP id scheme is adapted from `mod:block:meta` to full modern block-state strings.
