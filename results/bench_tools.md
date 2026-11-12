# Tool-based access: store performance and token cost

Token counts are `o200k` proxy counts. Timings: single thread, this machine.

## A. Local store (`SectionStore`, pure Python + numpy)

| world | blocks | sections (uniform) | dense uint16 | vanilla-style packed | get | set | 32³ region | find rare block | count all |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| terrain-L | 262,144 | 64 (14) | 512 KiB | 100 KiB | 0.23 µs | 1.91 µs | 32 µs | 0.19 ms | 0.04 ms |
| industrial-L | 262,144 | 64 (48) | 512 KiB | 40 KiB | 0.13 µs | 1.29 µs | 30 µs | 0.03 ms | 0.03 ms |
| modded-L | 262,144 | 64 (48) | 512 KiB | 56 KiB | 0.14 µs | 1.35 µs | 29 µs | 0.03 ms | 0.10 ms |
| caves-XL | 1,048,576 | 256 (0) | 2048 KiB | 532 KiB | 0.19 µs | 1.35 µs | 29 µs | 0.34 ms | 0.23 ms |

`find` skips every section whose histogram lacks the wanted state, so it costs a scan of only the sections that contain it.

### Update cost: patch vs re-encode

- one block change in the store: O(1), measured above (`set`).
- re-encode the whole 64³ view (`hybrid`): 83 ms, 4,688 o200k tokens re-sent (and any prompt cache holding the old view is invalidated from the first changed byte on).
- re-encode only the affected 16³ section (`cuboids_paint`): 0.1 ms, 46 tokens.
- append a delta line per change (`set x y z <state>`): 10 tokens per change, appended AFTER the cached view so the cache stays valid.

### Connectivity cost (BFS in pure Python)

- caves-M: label all air components in 3 ms -> 7 connected component(s) of `minecraft:air` by face adjacency (7490 blocks)
- caves-L: label all air components in 21 ms -> 64 connected component(s) of `minecraft:air` by face adjacency (61237 blocks)

## B. Token cost per question: tools (scripted plan) vs sending the region

Tool definitions (10 tools, JSON schema): **1447 o200k tokens**, paid once per conversation and cacheable.

| question type | category | n | tool calls | call tokens | result tokens | answer present in tool output |
|---|---|---:|---:|---:|---:|---|
| block_at | retrieval | 21 | 1.0 | 20 | 9 | 21/21 |
| count | retrieval | 10 | 1.0 | 18 | 66 | 10/10 |
| nearest | geometric | 6 | 1.0 | 30 | 92 | 6/6 |
| relation | geometric | 1 | 1.0 | 20 | 14 | 1/1 |
| unpowered | topological | 1 | 1.0 | 37 | 716 | 1/1 |
| cable_gap | topological | 1 | 2.0 | 59 | 260 | 1/1 |
| components | topological | 1 | 1.0 | 17 | 83 | 1/1 |
| multiblock_defect_pos | structural | 2 | 1.0 | 44 | 72 | 2/2 |
| multiblock_defect_expected | structural | 2 | 1.0 | 44 | 72 | 2/2 |
| column_top | geometric | 5 | 1.0 | 38 | 99 | 5/5 |
| bbox | geometric | 2 | 1.0 | 19 | 39 | 2/2 |
| air_path | topological | 6 | 1.0 | 38 | 62 | 6/6 |
| obstruction | topological | 1 | 1.0 | 38 | 148 | 1/1 |
| door | structural | 1 | 1.0 | 16 | 70 | 1/1 |
| region_count | geometric | 1 | 1.0 | 29 | 26 | 1/1 |
| property_count | structural | 1 | 1.0 | 17 | 89 | 1/1 |

All 62 questions: **5,686 tokens** of tool traffic + 1447 for definitions = 7,133 (mean 92 per question).

### Same 62 questions, total input tokens by approach

Dump arms: one prompt per world holding the encoded region + that world's questions (5 prompts). Tools: definitions + scripted calls and results + the 5 question prompts without data.

| approach | total input tokens | vs tools |
|---|---:|---:|
| tools (scripted plan, estimate) | 10,743 | 1.0× |
| rle_flat | 11,187 | 1.0× |
| rle_rows_dedup | 12,235 | 1.1× |
| hybrid | 13,298 | 1.2× |
| grid_packed | 14,055 | 1.3× |
| cuboids_paint | 14,059 | 1.3× |
| cuboids | 16,542 | 1.5× |
| pa_mcpfm_layers+states | 18,949 | 1.8× |
| pa_mcmcp_slice | 20,609 | 1.9× |
| pa_mcmcp_boxes | 24,413 | 2.3× |
| grid | 29,487 | 2.7× |
| json_sparse | 178,917 | 16.7× |

### How the comparison scales with region size

The eval regions are tiny (2k-6k blocks). A dump grows with the region; a tool answer mostly does not. Cost of the *region view alone* for the same factory generator at growing sizes, against the fixed cost of the scripted `unpowered` plan on that world:

| factory size | blocks | machines (unpowered) | best dump encoder | dump tokens | tools: one trace_network call, result tokens |
|---|---:|---:|---|---:|---:|
| 24x8x24 | 4,608 | 25 (5) | rle_flat | 744 | 716 |
| 48x12x48 | 27,648 | 163 (11) | cuboids_paint | 2,579 | 439 |
| 96x16x96 | 147,456 | 757 (23) | cuboids_paint | 7,223 | 661 |
| 160x16x160 | 409,600 | 2295 (39) | cuboids_paint | 18,571 | 955 |

