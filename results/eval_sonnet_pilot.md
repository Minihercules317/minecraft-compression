# Reasoning eval: run `sonnet_pilot`

324 graded answers. Cells are correct/asked. Grading is exact-match against ground truth computed from the raw voxel array (positions and sets must match exactly; no partial credit). Prompt tokens are `o200k` proxy counts of the prompt as sent.

## Accuracy by representation and question category

| arm | worlds run | retrieval | geometric | topological | structural | all | accuracy | prompt tokens (these worlds) | unanswered |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| json_sparse | 1 | 6/6 | 2/2 | 3/3 | 4/4 | 15/15 | 100% | 18,610 | 0 |
| grid | 3 | 16/18 | 9/9 | 9/10 | 5/5 | 39/42 | 93% | 19,535 | 0 |
| grid_packed | 3 | 18/18 | 8/9 | 9/10 | 5/5 | 40/42 | 95% | 8,185 | 0 |
| rle_flat | 3 | 14/18 | 6/9 | 8/10 | 5/5 | 33/42 | 79% | 6,413 | 0 |
| cuboids | 3 | 18/18 | 9/9 | 9/10 | 5/5 | 41/42 | 98% | 9,472 | 0 |
| cuboids_paint | 3 | 17/18 | 8/9 | 10/10 | 5/5 | 40/42 | 95% | 8,033 | 0 |
| pa_mcmcp_slice | 3 | 18/18 | 9/9 | 9/10 | 5/5 | 41/42 | 98% | 11,331 | 0 |
| tools | 3 | 18/18 | 9/9 | 9/10 | 5/5 | 41/42 | 98% | 5,229 | 0 |
| tools_econ | 1 | 5/6 | 2/2 | 2/3 | 4/4 | 13/15 | 87% | 1,982 | 0 |

## Accuracy by representation and world

| arm | factory | village | cave | hills | modbase |
|---|---:|---:|---:|---:|---:|
| json_sparse | 15/15 | – | – | – | – |
| grid | 14/15 | 12/14 | 13/13 | – | – |
| grid_packed | 14/15 | 14/14 | 12/13 | – | – |
| rle_flat | 15/15 | 14/14 | 4/13 | – | – |
| cuboids | 14/15 | 14/14 | 13/13 | – | – |
| cuboids_paint | 15/15 | 13/14 | 12/13 | – | – |
| pa_mcmcp_slice | 14/15 | 14/14 | 13/13 | – | – |
| tools | 14/15 | 14/14 | 13/13 | – | – |
| tools_econ | 13/15 | – | – | – | – |

## Accuracy by question type

| arm | block_at | count | nearest | relation | unpowered | cable_gap | components | multiblock_defect_pos | multiblock_defect_expected | column_top | bbox | air_path | obstruction | door | region_count | property_count |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| json_sparse | 4/4 | 2/2 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 2/2 | 2/2 | – | – | – | – | – | – | – |
| grid | 11/12 | 5/6 | 4/4 | 1/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2/2 | 2/2 | 1/1 | 6/6 | 1/1 | 1/1 | 1/1 | – |
| grid_packed | 12/12 | 6/6 | 4/4 | 1/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2/2 | 2/2 | 1/1 | 6/6 | 1/1 | 1/1 | 0/1 | – |
| rle_flat | 8/12 | 6/6 | 2/4 | 1/1 | 1/1 | 1/1 | 1/1 | 2/2 | 2/2 | 2/2 | 1/1 | 4/6 | 1/1 | 1/1 | 0/1 | – |
| cuboids | 12/12 | 6/6 | 4/4 | 1/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2/2 | 2/2 | 1/1 | 6/6 | 1/1 | 1/1 | 1/1 | – |
| cuboids_paint | 12/12 | 5/6 | 4/4 | 1/1 | 1/1 | 1/1 | 1/1 | 2/2 | 2/2 | 2/2 | 1/1 | 6/6 | 1/1 | 1/1 | 0/1 | – |
| pa_mcmcp_slice | 12/12 | 6/6 | 4/4 | 1/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2/2 | 2/2 | 1/1 | 6/6 | 1/1 | 1/1 | 1/1 | – |
| tools | 12/12 | 6/6 | 4/4 | 1/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2/2 | 2/2 | 1/1 | 6/6 | 1/1 | 1/1 | 1/1 | – |
| tools_econ | 3/4 | 2/2 | 1/1 | 1/1 | 1/1 | 1/1 | 0/1 | 2/2 | 2/2 | – | – | – | – | – | – | – |

## Measured usage reported by the runner

| arm | world | input tokens | output tokens | tool calls | model |
|---|---|---:|---:|---:|---|
| cuboids | cave | 67602 | 7427 | 0 | claude-sonnet-5-5 |
| cuboids | factory | 64313 | 3897 | 0 | claude-sonnet-5-5 |
| cuboids | village | 63215 | 1647 | 0 | claude-sonnet-5-5 |
| cuboids_paint | cave | 112213 | 9330 | 0 | claude-sonnet-5-5 |
| cuboids_paint | factory | 104776 | 5742 | 0 | claude-sonnet-5-5 |
| cuboids_paint | village | 99869 | 2071 | 0 | claude-sonnet-5-5 |
| grid | cave | 114909 | 9277 | 0 | claude-sonnet-5-5 |
| grid | factory | 112307 | 4595 | 0 | claude-sonnet-5-5 |
| grid | village | 69714 | 1783 | 0 | claude-sonnet-5-5 |
| grid_packed | cave | 110234 | 5685 | 0 | claude-sonnet-5-5 |
| grid_packed | factory | 113766 | 6317 | 0 | claude-sonnet-5-5 |
| grid_packed | village | 111157 | 2103 | 0 | claude-sonnet-5-5 |
| json_sparse | factory | 90167 | 4553 | 0 | claude-sonnet-5-5 |
| pa_mcmcp_slice | cave | 110343 | 5958 | 0 | claude-sonnet-5-5 |
| pa_mcmcp_slice | factory | 66088 | 3611 | 0 | claude-sonnet-5-5 |
| pa_mcmcp_slice | village | 105300 | 1518 | 0 | claude-sonnet-5-5 |
| rle_flat | cave | 103505 | 2994 | 0 | claude-sonnet-5-5 |
| rle_flat | factory | 63897 | 28312 | 0 | claude-sonnet-5-5 |
| rle_flat | village | 62822 | 14800 | 0 | claude-sonnet-5-5 |
| tools | cave | 95659 | 1809 | 13 | claude-sonnet-5-5 |
| tools | factory | 95604 | 3005 | 1 | claude-sonnet-5-5 |
| tools | village | 99388 | 1970 | 14 | claude-sonnet-5-5 |
| tools_econ | factory | 99621 | 2970 | 1 | claude-sonnet-5-5 |

## Every wrong answer

| arm | question | type | expected | got |
|---|---|---|---|---|
| cuboids | factory-11 | components | `3` | `2` |
| cuboids_paint | cave-13 | region_count | `69` | `70` |
| cuboids_paint | village-06 | count | `22` | `24` |
| grid | factory-11 | components | `3` | `2` |
| grid | village-04 | block_at | `"minecraft:grass_block[snowy=false]"` | `"minecraft:stone_bricks"` |
| grid | village-06 | count | `22` | `24` |
| grid_packed | cave-13 | region_count | `69` | `70` |
| grid_packed | factory-11 | components | `3` | `2` |
| pa_mcmcp_slice | factory-11 | components | `3` | `2` |
| rle_flat | cave-01 | block_at | `"minecraft:pointed_dripstone[thickness=tip,vertical_direction=down,waterlogged=false]"` | `"minecraft:stone"` |
| rle_flat | cave-02 | block_at | `"minecraft:deepslate_diamond_ore"` | `"minecraft:air"` |
| rle_flat | cave-03 | block_at | `"minecraft:moss_block"` | `"minecraft:deepslate[axis=y]"` |
| rle_flat | cave-04 | block_at | `"minecraft:air"` | `"minecraft:stone"` |
| rle_flat | cave-07 | nearest | `[7, 3, 13]` | `[4, 2, 2]` |
| rle_flat | cave-08 | nearest | `[4, 9, 11]` | `[4, 6, 7]` |
| rle_flat | cave-10 | air_path | `false` | `true` |
| rle_flat | cave-12 | air_path | `false` | `true` |
| rle_flat | cave-13 | region_count | `69` | `40` |
| tools | factory-11 | components | `3` | `2` |
| tools_econ | factory-01 | block_at | `"gtceu:muffler_hatch[facing=up]"` | `"gtceu:heat_proof_casing"` |
| tools_econ | factory-11 | components | `3` | `2` |
