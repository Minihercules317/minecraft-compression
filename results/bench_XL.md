# Encoder benchmark

Token counts are proxy counts; headline tables use `o200k`. All sizes include header and palette. Every row was decoded and compared cell-by-cell with the source world (114/130 round trips exact; the inexact ones are prior-art formats that are lossy by design, see the fidelity table). Encoders prefixed `pa_` are re-implementations of existing projects' formats (src/mcspatial/priorart.py).


## Size XL (1,048,576 blocks)

### Tokens (o200k)

| encoder | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| grid | 1,057,309 | 1,057,257 | 1,057,395 | 1,057,420 | 1,214,060 |
| grid_packed | 236,443 | 363,071 | 177,306 | 150,680 | 630,464 |
| rle_rows | 90,205 | 424,161 | 29,677 | 37,842 | 263,964 |
| rle_rows_dedup | 81,734 | 424,161 | 4,937 | 13,470 | 237,568 |
| rle_flat | 68,107 | 411,048 | 5,788 | 15,052 | 240,736 |
| cuboids | 262,346 | 1,086,824 | 5,986 | 16,413 | 368,887 |
| cuboids_paint | 127,312 | 731,466 | 4,930 | 12,355 | 315,425 |
| octree | 192,704 | 841,057 | 32,391 | 48,849 | 336,717 |
| hybrid | 82,464 | 438,460 | 8,179 | 16,572 | 243,483 |
| zlib_b64 | 35,515 | 188,315 | 2,578 | 2,178 | 187,855 |
| grid_words | 1,074,067 | 1,215,556 | 1,062,166 | 1,057,420 | 1,214,046 |
| cuboids_paint_words | 127,322 | 731,480 | 4,940 | 12,355 | 315,425 |
| cuboids_paint_dpal | 127,279 | 731,466 | 4,883 | 12,355 | 264,717 |
| rle_rows_dedup_dpal | 81,701 | 424,161 | 4,890 | 13,470 | 186,860 |
| hybrid_dpal | 82,431 | 438,460 | 8,132 | 16,572 | 192,775 |
| hybrid_boxes_rows | 122,480 | 547,880 | 9,907 | 19,995 | 253,110 |
| hybrid_boxes_grid | 155,515 | 790,643 | 10,079 | 20,252 | 315,741 |
| hybrid_s32 | 73,935 | 399,285 | 5,429 | 13,479 | 241,102 |
| dotgrid | 142,710 | 347,649 | 5,779 | 10,444 | 253,764 |
| cuboids_p3 | 96,026 | 537,886 | 3,698 | 8,491 | 272,973 |
| pa_mcmcp_boxes | 424,377 | 1,641,077 | 11,216 | 33,989 | 678,709 |
| pa_mcmcp_slice | 225,460 | 387,233 | 123,018 | 71,812 | 295,078 |
| pa_mcagent_layers | 115,558 | 305,655 | 63,286 | 44,192 | 88,002 |
| pa_mcagent_layers+states | 117,498 | 305,670 | 63,455 | 44,242 | 90,535 |
| pa_mcpfm_layers | 129,029 | 625,966 | 43,318 | 52,698 | 242,849 |
| pa_mcpfm_layers+states | 131,366 | 625,993 | 43,535 | 52,798 | 394,002 |

### Tokens per block (o200k)  — lower is better

| encoder | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| grid | 1.008 | 1.008 | 1.008 | 1.008 | 1.158 |
| grid_packed | 0.225 | 0.346 | 0.169 | 0.144 | 0.601 |
| rle_rows | 0.086 | 0.405 | 0.028 | 0.036 | 0.252 |
| rle_rows_dedup | 0.078 | 0.405 | 0.005 | 0.013 | 0.227 |
| rle_flat | 0.065 | 0.392 | 0.006 | 0.014 | 0.230 |
| cuboids | 0.250 | 1.036 | 0.006 | 0.016 | 0.352 |
| cuboids_paint | 0.121 | 0.698 | 0.005 | 0.012 | 0.301 |
| octree | 0.184 | 0.802 | 0.031 | 0.047 | 0.321 |
| hybrid | 0.079 | 0.418 | 0.008 | 0.016 | 0.232 |
| zlib_b64 | 0.034 | 0.180 | 0.002 | 0.002 | 0.179 |
| grid_words | 1.024 | 1.159 | 1.013 | 1.008 | 1.158 |
| cuboids_paint_words | 0.121 | 0.698 | 0.005 | 0.012 | 0.301 |
| cuboids_paint_dpal | 0.121 | 0.698 | 0.005 | 0.012 | 0.252 |
| rle_rows_dedup_dpal | 0.078 | 0.405 | 0.005 | 0.013 | 0.178 |
| hybrid_dpal | 0.079 | 0.418 | 0.008 | 0.016 | 0.184 |
| hybrid_boxes_rows | 0.117 | 0.522 | 0.009 | 0.019 | 0.241 |
| hybrid_boxes_grid | 0.148 | 0.754 | 0.010 | 0.019 | 0.301 |
| hybrid_s32 | 0.071 | 0.381 | 0.005 | 0.013 | 0.230 |
| dotgrid | 0.136 | 0.332 | 0.006 | 0.010 | 0.242 |
| cuboids_p3 | 0.092 | 0.513 | 0.004 | 0.008 | 0.260 |
| pa_mcmcp_boxes | 0.405 | 1.565 | 0.011 | 0.032 | 0.647 |
| pa_mcmcp_slice | 0.215 | 0.369 | 0.117 | 0.068 | 0.281 |
| pa_mcagent_layers | 0.110 | 0.291 | 0.060 | 0.042 | 0.084 |
| pa_mcagent_layers+states | 0.112 | 0.292 | 0.061 | 0.042 | 0.086 |
| pa_mcpfm_layers | 0.123 | 0.597 | 0.041 | 0.050 | 0.232 |
| pa_mcpfm_layers+states | 0.125 | 0.597 | 0.042 | 0.050 | 0.376 |

### Reduction factor vs baseline B `json_sparse` (o200k tokens)

| encoder | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| grid | – | – | – | – | – |
| grid_packed | – | – | – | – | – |
| rle_rows | – | – | – | – | – |
| rle_rows_dedup | – | – | – | – | – |
| rle_flat | – | – | – | – | – |
| cuboids | – | – | – | – | – |
| cuboids_paint | – | – | – | – | – |
| octree | – | – | – | – | – |
| hybrid | – | – | – | – | – |
| zlib_b64 | – | – | – | – | – |
| grid_words | – | – | – | – | – |
| cuboids_paint_words | – | – | – | – | – |
| cuboids_paint_dpal | – | – | – | – | – |
| rle_rows_dedup_dpal | – | – | – | – | – |
| hybrid_dpal | – | – | – | – | – |
| hybrid_boxes_rows | – | – | – | – | – |
| hybrid_boxes_grid | – | – | – | – | – |
| hybrid_s32 | – | – | – | – | – |
| dotgrid | – | – | – | – | – |
| cuboids_p3 | – | – | – | – | – |
| pa_mcmcp_boxes | – | – | – | – | – |
| pa_mcmcp_slice | – | – | – | – | – |
| pa_mcagent_layers | – | – | – | – | – |
| pa_mcagent_layers+states | – | – | – | – | – |
| pa_mcpfm_layers | – | – | – | – | – |
| pa_mcpfm_layers+states | – | – | – | – | – |

### Bytes

| encoder | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| grid | 2,098,584 | 2,098,192 | 2,098,723 | 2,098,594 | 2,638,031 |
| grid_packed | 1,058,027 | 1,057,808 | 1,058,336 | 1,058,196 | 3,607,998 |
| rle_rows | 153,055 | 674,338 | 50,247 | 64,034 | 720,247 |
| rle_rows_dedup | 138,305 | 674,338 | 8,855 | 23,106 | 674,907 |
| rle_flat | 124,374 | 667,069 | 11,107 | 27,932 | 682,537 |
| cuboids | 399,701 | 1,660,742 | 9,392 | 23,333 | 776,785 |
| cuboids_paint | 196,371 | 1,121,183 | 7,852 | 17,643 | 704,648 |
| octree | 385,953 | 1,682,374 | 65,297 | 98,034 | 899,927 |
| hybrid | 143,707 | 881,348 | 13,248 | 28,178 | 688,006 |
| zlib_b64 | 52,442 | 271,588 | 6,218 | 5,810 | 537,872 |
| grid_words | 4,548,746 | 4,725,626 | 4,665,213 | 4,116,618 | 4,619,526 |
| cuboids_paint_words | 196,427 | 1,121,255 | 7,906 | 17,651 | 704,648 |
| cuboids_paint_dpal | 196,209 | 1,121,183 | 7,667 | 17,643 | 504,117 |
| rle_rows_dedup_dpal | 138,143 | 674,338 | 8,670 | 23,106 | 474,376 |
| hybrid_dpal | 143,545 | 881,348 | 13,063 | 28,178 | 487,475 |
| hybrid_boxes_rows | 165,168 | 768,856 | 14,929 | 25,901 | 692,864 |
| hybrid_boxes_grid | 192,271 | 957,832 | 14,934 | 25,578 | 667,683 |
| hybrid_s32 | 133,274 | 1,087,423 | 8,576 | 20,897 | 683,382 |
| dotgrid | 698,616 | 1,083,536 | 48,638 | 42,112 | 792,633 |
| cuboids_p3 | 258,766 | 1,451,871 | 9,909 | 21,517 | 798,711 |
| pa_mcmcp_boxes | 691,137 | 2,664,998 | 18,945 | 52,840 | 1,418,367 |
| pa_mcmcp_slice | 1,110,072 | 1,109,529 | 1,110,622 | 1,110,492 | 1,779,223 |
| pa_mcagent_layers | 1,065,853 | 1,065,860 | 1,065,864 | 1,065,905 | 1,065,965 |
| pa_mcagent_layers+states | 1,066,079 | 1,065,917 | 1,066,332 | 1,066,064 | 1,066,021 |
| pa_mcpfm_layers | 209,831 | 885,039 | 87,351 | 103,700 | 541,209 |
| pa_mcpfm_layers+states | 215,305 | 885,133 | 88,098 | 104,042 | 996,336 |

### Information yardsticks (block volume only, palette excluded)

| measure | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| distinct states | 28 | 25 | 27 | 31 | 6923 |
| order-0 entropy, bits/block | 2.11 | 2.78 | 1.10 | 0.32 | 0.95 |
| LZMA, bits/block | 0.273 | 1.030 | 0.010 | 0.007 | 0.241 |
| Minecraft packed section, bits/block | 5 | 5 | 5 | 5 | 13 |
| best lossless readable encoder | rle_flat | dotgrid | cuboids_p3 | cuboids_p3 | rle_rows_dedup_dpal |
| LZMA bits per token of that encoder | 4.2 | 3.1 | 2.7 | 0.9 | 1.4 |

### Fidelity of lossy formats: % of cells whose exact block state is recovered

| encoder | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| pa_mcmcp_slice | 100.0% | 100.0% | 100.0% | 100.0% | 94.9% |
| pa_mcagent_layers | 49.7% | 60.6% | 73.2% | 96.2% | 94.5% |
| pa_mcagent_layers+states | 49.7% | 60.7% | 73.2% | 97.7% | 94.5% |
| pa_mcpfm_layers | 81.6% | 70.4% | 98.4% | 98.3% | 97.1% |

### Body chosen by `hybrid` per 16³ section

| world | fill | boxes | rows | flat | packed |
|---|---:|---:|---:|---:|---:|
| terrain | 61 | 2 | 4 | 189 | 0 |
| caves | 0 | 0 | 0 | 142 | 114 |
| structures | 128 | 18 | 2 | 108 | 0 |
| industrial | 192 | 7 | 1 | 56 | 0 |
| modded | 192 | 0 | 0 | 64 | 0 |

### Encode / decode time, ms (pure Python + numpy, single thread)

| encoder | terrain | caves | structures | industrial | modded |
|---|---:|---:|---:|---:|---:|
| grid | 20 / 34 | 19 / 32 | 21 / 31 | 20 / 31 | 27 / 37 |
| grid_packed | 18 / 45 | 21 / 45 | 20 / 45 | 21 / 45 | 28 / 75 |
| rle_rows | 39 / 19 | 53 / 83 | 36 / 6 | 37 / 8 | 47 / 31 |
| rle_rows_dedup | 37 / 17 | 54 / 81 | 17 / 1 | 11 / 3 | 21 / 26 |
| rle_flat | 9 / 12 | 27 / 67 | 6 / 1 | 6 / 3 | 19 / 23 |
| cuboids | 400 / 26 | 1166 / 111 | 30 / 1 | 33 / 2 | 217 / 29 |
| cuboids_paint | 113 / 12 | 408 / 68 | 43 / 1 | 39 / 2 | 177 / 22 |
| octree | 142 / 55 | 473 / 226 | 32 / 10 | 42 / 14 | 98 / 53 |
| hybrid | 327 / 15 | 907 / 70 | 58 / 1 | 69 / 3 | 224 / 22 |
| zlib_b64 | 103 / 2 | 978 / 3 | 11 / 3 | 10 / 3 | 72 / 6 |
| grid_words | 24 / 53 | 26 / 55 | 23 / 57 | 24 / 57 | 32 / 62 |
| cuboids_paint_words | 115 / 12 | 417 / 68 | 44 / 1 | 35 / 2 | 185 / 22 |
| cuboids_paint_dpal | 112 / 12 | 408 / 68 | 46 / 1 | 35 / 2 | 179 / 27 |
| rle_rows_dedup_dpal | 35 / 17 | 55 / 80 | 17 / 1 | 10 / 3 | 25 / 31 |
| hybrid_dpal | 327 / 15 | 905 / 69 | 58 / 2 | 65 / 3 | 215 / 27 |
| hybrid_boxes_rows | 319 / 22 | 771 / 116 | 58 / 1 | 62 / 3 | 202 / 30 |
| hybrid_boxes_grid | 201 / 16 | 539 / 79 | 72 / 1 | 58 / 2 | 182 / 23 |
| hybrid_s32 | 226 / 13 | 702 / 55 | 47 / 1 | 47 / 2 | 197 / 21 |
| dotgrid | 16 / 27 | 19 / 40 | 10 / 2 | 7 / 2 | 15 / 11 |
| cuboids_p3 | 129 / 12 | 516 / 67 | 48 / 1 | 36 / 1 | 200 / 20 |
| pa_mcmcp_boxes | 396 / 16 | 1046 / 70 | 35 / 1 | 36 / 1 | 206 / 23 |
| pa_mcmcp_slice | 30 / 49 | 35 / 50 | 29 / 48 | 29 / 48 | 45 / 52 |
| pa_mcagent_layers | 30 / 58 | 30 / 59 | 30 / 59 | 29 / 58 | 37 / 59 |
| pa_mcagent_layers+states | 28 / 58 | 29 / 59 | 28 / 59 | 27 / 58 | 34 / 59 |
| pa_mcpfm_layers | 33 / 16 | 45 / 83 | 31 / 5 | 29 / 6 | 35 / 26 |
| pa_mcpfm_layers+states | 31 / 18 | 44 / 83 | 30 / 5 | 28 / 6 | 36 / 30 |

## Do the proxies agree? Rank of each readable encoder per world (1 = fewest tokens)


**Size XL** — cells are ranks under cl100k / o200k / claude_legacy

| encoder | terrain | caves | structures | industrial | modded |
|---|---|---|---|---|---|
| grid | 24/24/24 | 22/22/23 | 24/24/24 | 24/24/24 | 25/25/24 |
| grid_packed | 20/21/19 | 4/4/3 | 22/23/22 | 23/23/23 | 22/22/22 |
| rle_rows | 7/7/7 | 7/8/8 | 16/16/16 | 16/16/16 | 13/12/16 |
| rle_rows_dedup | 4/4/6 | 8/9/9 | 5/5/8 | 6/6/8 | 5/5/7 |
| rle_flat | 1/1/1 | 6/7/7 | 8/9/9 | 9/9/11 | 7/6/8 |
| cuboids | 21/22/21 | 23/23/21 | 10/10/6 | 10/10/7 | 20/20/19 |
| cuboids_paint | 11/13/9 | 17/17/14 | 4/4/2 | 3/3/1 | 16/16/13 |
| octree | 19/19/20 | 21/21/22 | 17/17/17 | 19/19/19 | 19/19/20 |
| hybrid | 6/6/4 | 11/11/11 | 12/12/12 | 11/11/12 | 9/9/10 |
| grid_words | 25/25/25 | 24/24/24 | 25/25/25 | 25/25/25 | 24/24/25 |
| cuboids_paint_words | 12/14/10 | 19/19/16 | 6/6/3 | 4/4/2 | 17/17/14 |
| cuboids_paint_dpal | 10/12/8 | 18/18/15 | 2/2/1 | 5/5/3 | 12/13/5 |
| rle_rows_dedup_dpal | 3/3/5 | 9/10/10 | 3/3/7 | 7/7/9 | 3/3/3 |
| hybrid_dpal | 5/5/3 | 12/12/12 | 11/11/11 | 12/12/13 | 4/4/4 |
| hybrid_boxes_rows | 9/11/12 | 14/14/13 | 13/13/14 | 13/13/14 | 10/10/11 |
| hybrid_boxes_grid | 18/18/13 | 20/20/17 | 14/14/13 | 14/14/10 | 18/18/15 |
| hybrid_s32 | 2/2/2 | 5/6/5 | 7/7/5 | 8/8/6 | 8/7/9 |
| dotgrid | 15/17/14 | 3/3/4 | 9/8/10 | 2/2/5 | 11/11/12 |
| cuboids_p3 | 8/8/11 | 13/13/18 | 1/1/4 | 1/1/4 | 14/14/17 |
| pa_mcmcp_boxes | 23/23/23 | 25/25/25 | 15/15/15 | 15/15/15 | 23/23/23 |
| pa_mcmcp_slice | 22/20/22 | 10/5/6 | 23/22/23 | 22/22/22 | 15/15/18 |
| pa_mcagent_layers | 16/9/15 | 1/1/1 | 20/20/20 | 17/17/17 | 1/1/1 |
| pa_mcagent_layers+states | 17/10/16 | 2/2/2 | 21/21/21 | 18/18/18 | 2/2/2 |
| pa_mcpfm_layers | 13/15/17 | 15/15/19 | 18/18/18 | 20/20/20 | 6/8/6 |
| pa_mcpfm_layers+states | 14/16/18 | 16/16/20 | 19/19/19 | 21/21/21 | 21/21/21 |

## Primer (format explanation) overhead, tokens — paid once per prompt

| encoder | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| json_naive | 38 | 38 | 43 |
| json_sparse | 50 | 50 | 55 |
| coords | 67 | 67 | 68 |
| grid | 100 | 100 | 100 |
| grid_packed | 111 | 111 | 111 |
| rle_rows | 118 | 118 | 121 |
| rle_rows_dedup | 158 | 158 | 162 |
| rle_flat | 113 | 113 | 119 |
| cuboids | 154 | 154 | 151 |
| cuboids_paint | 177 | 177 | 173 |
| octree | 115 | 115 | 122 |
| hybrid | 508 | 508 | 511 |
| zlib_b64 | 22 | 23 | 25 |
| grid_words | 100 | 100 | 100 |
| cuboids_paint_words | 177 | 177 | 173 |
| cuboids_paint_dpal | 209 | 209 | 207 |
| rle_rows_dedup_dpal | 190 | 190 | 196 |
| hybrid_dpal | 540 | 540 | 545 |
| hybrid_boxes_rows | 368 | 368 | 367 |
| hybrid_boxes_grid | 310 | 310 | 305 |
| hybrid_s32 | 508 | 508 | 511 |
| dotgrid | 177 | 177 | 179 |
| cuboids_p3 | 205 | 205 | 200 |
| pa_mcmcp_boxes | 68 | 68 | 69 |
| pa_mcmcp_slice | 95 | 95 | 96 |
| pa_mcmcp_palette | 57 | 57 | 57 |
| pa_mcagent_layers | 74 | 74 | 75 |
| pa_mcagent_layers+states | 74 | 74 | 75 |
| pa_mcpfm_layers | 71 | 71 | 76 |
| pa_mcpfm_layers+states | 71 | 71 | 76 |
