# Pilot cost per representation (run `sonnet_pilot`, claude-sonnet-5-5)

Real token usage per world-run (each run answers all 13-15 questions of one world). `data+prompt` and `working context` are real-tokenizer counts net of harness overhead; cost uses $2 / $10 per MTok (input / output). Input charged: the prompt for dump arms; the whole working context once for the tools arm (no caching discount and no re-read charge per call, so a lower bound if nothing is cached and about right with prompt caching). For dump arms the working context can exceed the prompt because some runs spread their reasoning over several requests.

| arm | worlds | correct | data+prompt tokens (mean) | working context (mean) | output tokens (mean) | tool calls (mean) | est. cost per world-run | share of cost that is output |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| grid | 3 | 39/42 | 8,519 | 12,999 | 5,218 | 0.0 | $0.0692 | 75% |
| grid_packed | 3 | 40/42 | 8,115 | 12,574 | 4,702 | 0.0 | $0.0632 | 74% |
| rle_flat | 3 | 33/42 | 3,798 | 4,793 | 15,369 | 0.0 | $0.1613 | 95% |
| cuboids | 3 | 41/42 | 4,969 | 5,053 | 4,324 | 0.0 | $0.0532 | 81% |
| cuboids_paint | 3 | 40/42 | 4,556 | 10,024 | 5,714 | 0.0 | $0.0663 | 86% |
| pa_mcmcp_slice | 3 | 41/42 | 6,406 | 8,798 | 3,696 | 0.0 | $0.0498 | 74% |
| json_sparse | 1 | 15/15 | 30,005 | 30,114 | 4,553 | 0.0 | $0.1055 | 43% |
| tools_econ | 1 | 13/15 | 3,187 | 5,270 | 2,970 | 1.0 | $0.0402 | 74% |
| tools | 3 | 41/42 | 2,411 | 5,921 | 2,261 | 9.3 | $0.0345 | 66% |

## Per run

| arm | world | correct | data+prompt | working context | output | tools called |
|---|---|---:|---:|---:|---:|---|
| grid | factory | 14/15 | 8,502 | 12,785 | 4,595 |  |
| grid | village | 12/14 | 9,648 | 9,729 | 1,783 |  |
| grid | cave | 13/13 | 7,407 | 16,482 | 9,277 |  |
| grid_packed | factory | 14/15 | 8,370 | 14,364 | 6,317 |  |
| grid_packed | village | 14/14 | 9,113 | 11,016 | 2,103 |  |
| grid_packed | cave | 12/13 | 6,861 | 12,341 | 5,685 |  |
| rle_flat | factory | 15/15 | 3,819 | 3,904 | 28,312 |  |
| rle_flat | village | 14/14 | 2,747 | 2,831 | 14,800 |  |
| rle_flat | cave | 4/13 | 4,829 | 7,644 | 2,994 |  |
| cuboids | factory | 14/15 | 4,238 | 4,322 | 3,897 |  |
| cuboids | village | 14/14 | 3,143 | 3,226 | 1,647 |  |
| cuboids | cave | 13/13 | 7,527 | 7,611 | 7,427 |  |
| cuboids_paint | factory | 15/15 | 4,158 | 9,578 | 5,742 |  |
| cuboids_paint | village | 13/14 | 3,484 | 5,349 | 2,071 |  |
| cuboids_paint | cave | 12/13 | 6,027 | 15,146 | 9,330 |  |
| pa_mcmcp_slice | factory | 14/15 | 5,992 | 6,083 | 3,611 |  |
| pa_mcmcp_slice | village | 14/14 | 6,457 | 7,791 | 1,518 |  |
| pa_mcmcp_slice | cave | 13/13 | 6,768 | 12,519 | 5,958 |  |
| json_sparse | factory | 15/15 | 30,005 | 30,114 | 4,553 |  |
| tools_econ | factory | 13/15 | 3,187 | 5,270 | 2,970 | get_region×1 |
| tools | factory | 14/15 | 2,794 | 4,256 | 3,005 | get_region×1 |
| tools | village | 14/14 | 2,201 | 8,640 | 1,970 | get_block×4, count_blocks×2, get_region×3, find_blocks×3, path_exists×2 |
| tools | cave | 13/13 | 2,239 | 4,866 | 1,809 | get_block×4, count_blocks×3, find_blocks×2, path_exists×4 |
