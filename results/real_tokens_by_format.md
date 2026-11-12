# Real token cost of each representation (data only)

Model tokenizer: `claude-sonnet-5-5`, measured via subagent usage metadata (method: scripts/token_probe2_collect.py). Each cell is the complete lossless encoding of the world (header + palette + body), without primer or questions. Calibration growths (first, last read of a 1-character file): {'factory': [1905, 87], 'village': [1904, 86], 'cave': [1905, 87]}. The first read of a session carries a one-time harness overhead; the last read is the baseline.

## Real tokens

| encoder | factory (4,608 blocks) | village (6,144 blocks) | cave (4,096 blocks) | total | tokens/block (all 3) |
|---|---:|---:|---:|---:|---:|
| cuboids_p3 | 971 | 955 | 2,389 | 4,315 | 0.291 |
| rle_flat | 1,056 | 1,172 | 2,639 | 4,867 | 0.328 |
| hybrid | 1,137 | 1,218 | 2,653 | 5,008 | 0.337 |
| cuboids_paint | 1,122 | 1,077 | 3,096 | 5,295 | 0.357 |
| rle_rows_dedup | 1,159 | 1,283 | 2,879 | 5,321 | 0.358 |
| dotgrid | 1,127 | 1,551 | 3,484 | 6,162 | 0.415 |
| cuboids | 1,204 | 1,295 | 4,304 | 6,803 | 0.458 |
| pa_mcmcp_boxes | 2,279 | 2,281 | 7,361 | 11,921 | 0.803 |
| pa_mcmcp_slice | 3,315 | 4,371 | 4,646 | 12,332 | 0.831 |
| grid_packed | 5,216 | 6,418 | 4,136 | 15,770 | 1.062 |
| grid | 5,362 | 6,967 | 4,696 | 17,025 | 1.147 |

## Real tokens / proxy (`o200k`) tokens — how wrong the proxy is, per format

| encoder | factory | village | cave | proxy total | real total |
|---|---:|---:|---:|---:|---:|
| cuboids_p3 | 1.24 | 1.25 | 1.05 | 3,831 | 4,315 |
| rle_flat | 1.42 | 1.43 | 1.45 | 3,383 | 4,867 |
| hybrid | 1.40 | 1.42 | 1.45 | 3,497 | 5,008 |
| cuboids_paint | 1.20 | 1.21 | 1.04 | 4,811 | 5,295 |
| rle_rows_dedup | 1.33 | 1.28 | 1.29 | 4,101 | 5,321 |
| dotgrid | 1.48 | 1.47 | 1.68 | 3,886 | 6,162 |
| cuboids | 1.18 | 1.17 | 1.03 | 6,319 | 6,803 |
| pa_mcmcp_boxes | 1.21 | 1.20 | 1.10 | 10,488 | 11,921 |
| pa_mcmcp_slice | 1.44 | 1.45 | 1.53 | 8,355 | 12,332 |
| grid_packed | 3.75 | 3.36 | 2.22 | 5,161 | 15,770 |
| grid | 1.04 | 1.03 | 1.02 | 16,544 | 17,025 |

## Does the proxy ranking survive?

- proxy order (cheapest first): rle_flat, hybrid, cuboids_p3, dotgrid, rle_rows_dedup, cuboids_paint, grid_packed, cuboids, pa_mcmcp_slice, pa_mcmcp_boxes, grid
- real order  (cheapest first): cuboids_p3, rle_flat, hybrid, cuboids_paint, rle_rows_dedup, dotgrid, cuboids, pa_mcmcp_boxes, pa_mcmcp_slice, grid_packed, grid
