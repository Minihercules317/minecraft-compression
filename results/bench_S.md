# Encoder benchmark

Token counts are proxy counts; headline tables use `o200k`. All sizes include header and palette. Every row was decoded and compared cell-by-cell with the source world (161/180 round trips exact; the inexact ones are prior-art formats that are lossy by design, see the fidelity table). Encoders prefixed `pa_` are re-implementations of existing projects' formats (src/mcspatial/priorart.py).


## Size S (4,096 blocks)

### Tokens (o200k)

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_naive | 76,576 | 81,487 | 77,728 | 74,952 | 78,958 | 82,217 |
| json_sparse | 42,310 | 60,919 | 29,962 | 8,160 | 75,203 | 24,713 |
| coords | 13,270 | 17,868 | 8,962 | 2,534 | 23,553 | 7,644 |
| grid | 4,538 | 4,570 | 4,730 | 4,644 | 4,585 | 6,661 |
| grid_packed | 1,384 | 1,962 | 1,547 | 1,177 | 2,620 | 4,483 |
| rle_rows | 1,261 | 2,419 | 1,563 | 1,210 | 4,570 | 4,216 |
| rle_rows_dedup | 715 | 2,309 | 969 | 526 | 4,570 | 3,740 |
| rle_flat | 679 | 2,008 | 770 | 410 | 4,251 | 3,588 |
| cuboids | 1,127 | 4,215 | 1,025 | 617 | 21,846 | 5,821 |
| cuboids_paint | 743 | 3,377 | 797 | 559 | 25,284 | 4,923 |
| octree | 2,113 | 3,324 | 2,224 | 1,193 | 5,436 | 4,596 |
| hybrid | 690 | 1,973 | 781 | 421 | 2,631 | 3,599 |
| zlib_b64 | 337 | 966 | 497 | 363 | 3,211 | 2,880 |
| grid_words | 4,800 | 5,231 | 4,758 | 4,644 | 5,837 | 6,661 |
| cuboids_paint_words | 751 | 3,391 | 801 | 559 | 25,314 | 4,923 |
| cuboids_paint_dpal | 743 | 3,377 | 750 | 559 | 25,284 | 4,004 |
| rle_rows_dedup_dpal | 715 | 2,309 | 922 | 526 | 4,570 | 2,821 |
| hybrid_dpal | 690 | 1,973 | 734 | 421 | 2,631 | 2,680 |
| hybrid_boxes_rows | 726 | 2,320 | 808 | 537 | 4,581 | 3,751 |
| hybrid_boxes_grid | 754 | 3,388 | 808 | 570 | 4,596 | 4,934 |
| hybrid_s32 | 690 | 1,973 | 781 | 421 | 2,631 | 3,599 |
| dotgrid | 863 | 2,170 | 974 | 486 | 3,100 | 3,859 |
| cuboids_p3 | 575 | 2,472 | 694 | 480 | 19,748 | 4,281 |
| pa_mcmcp_boxes | 1,735 | 7,082 | 1,743 | 1,123 | 49,269 | 10,388 |
| pa_mcmcp_slice | 2,400 | 3,054 | 2,760 | 2,132 | 4,345 | 6,868 |
| pa_mcmcp_palette | 8,484 | 8,553 | 8,758 | 8,642 | 8,626 | 11,663 |
| pa_mcagent_layers | 1,518 | 2,293 | 1,322 | 1,144 | 3,719 | 1,695 |
| pa_mcagent_layers+states | 1,535 | 2,312 | 1,461 | 1,179 | 3,719 | 1,782 |
| pa_mcpfm_layers | 2,220 | 3,937 | 2,326 | 1,987 | 5,621 | 3,556 |
| pa_mcpfm_layers+states | 2,234 | 3,961 | 2,528 | 2,031 | 5,624 | 5,884 |

### Tokens per block (o200k)  — lower is better

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_naive | 18.695 | 19.894 | 18.977 | 18.299 | 19.277 | 20.073 |
| json_sparse | 10.330 | 14.873 | 7.315 | 1.992 | 18.360 | 6.033 |
| coords | 3.240 | 4.362 | 2.188 | 0.619 | 5.750 | 1.866 |
| grid | 1.108 | 1.116 | 1.155 | 1.134 | 1.119 | 1.626 |
| grid_packed | 0.338 | 0.479 | 0.378 | 0.287 | 0.640 | 1.094 |
| rle_rows | 0.308 | 0.591 | 0.382 | 0.295 | 1.116 | 1.029 |
| rle_rows_dedup | 0.175 | 0.564 | 0.237 | 0.128 | 1.116 | 0.913 |
| rle_flat | 0.166 | 0.490 | 0.188 | 0.100 | 1.038 | 0.876 |
| cuboids | 0.275 | 1.029 | 0.250 | 0.151 | 5.333 | 1.421 |
| cuboids_paint | 0.181 | 0.824 | 0.195 | 0.136 | 6.173 | 1.202 |
| octree | 0.516 | 0.812 | 0.543 | 0.291 | 1.327 | 1.122 |
| hybrid | 0.168 | 0.482 | 0.191 | 0.103 | 0.642 | 0.879 |
| zlib_b64 | 0.082 | 0.236 | 0.121 | 0.089 | 0.784 | 0.703 |
| grid_words | 1.172 | 1.277 | 1.162 | 1.134 | 1.425 | 1.626 |
| cuboids_paint_words | 0.183 | 0.828 | 0.196 | 0.136 | 6.180 | 1.202 |
| cuboids_paint_dpal | 0.181 | 0.824 | 0.183 | 0.136 | 6.173 | 0.978 |
| rle_rows_dedup_dpal | 0.175 | 0.564 | 0.225 | 0.128 | 1.116 | 0.689 |
| hybrid_dpal | 0.168 | 0.482 | 0.179 | 0.103 | 0.642 | 0.654 |
| hybrid_boxes_rows | 0.177 | 0.566 | 0.197 | 0.131 | 1.118 | 0.916 |
| hybrid_boxes_grid | 0.184 | 0.827 | 0.197 | 0.139 | 1.122 | 1.205 |
| hybrid_s32 | 0.168 | 0.482 | 0.191 | 0.103 | 0.642 | 0.879 |
| dotgrid | 0.211 | 0.530 | 0.238 | 0.119 | 0.757 | 0.942 |
| cuboids_p3 | 0.140 | 0.604 | 0.169 | 0.117 | 4.821 | 1.045 |
| pa_mcmcp_boxes | 0.424 | 1.729 | 0.426 | 0.274 | 12.029 | 2.536 |
| pa_mcmcp_slice | 0.586 | 0.746 | 0.674 | 0.521 | 1.061 | 1.677 |
| pa_mcmcp_palette | 2.071 | 2.088 | 2.138 | 2.110 | 2.106 | 2.847 |
| pa_mcagent_layers | 0.371 | 0.560 | 0.323 | 0.279 | 0.908 | 0.414 |
| pa_mcagent_layers+states | 0.375 | 0.564 | 0.357 | 0.288 | 0.908 | 0.435 |
| pa_mcpfm_layers | 0.542 | 0.961 | 0.568 | 0.485 | 1.372 | 0.868 |
| pa_mcpfm_layers+states | 0.545 | 0.967 | 0.617 | 0.496 | 1.373 | 1.437 |

### Reduction factor vs baseline A `json_naive` (o200k tokens; ×, higher is better)

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_naive | 1.0× | 1.0× | 1.0× | 1.0× | 1.0× | 1.0× |
| json_sparse | 1.8× | 1.3× | 2.6× | 9.2× | 1.0× | 3.3× |
| coords | 5.8× | 4.6× | 8.7× | 29.6× | 3.4× | 10.8× |
| grid | 16.9× | 17.8× | 16.4× | 16.1× | 17.2× | 12.3× |
| grid_packed | 55.3× | 41.5× | 50.2× | 63.7× | 30.1× | 18.3× |
| rle_rows | 60.7× | 33.7× | 49.7× | 61.9× | 17.3× | 19.5× |
| rle_rows_dedup | 107.1× | 35.3× | 80.2× | 142.5× | 17.3× | 22.0× |
| rle_flat | 112.8× | 40.6× | 100.9× | 182.8× | 18.6× | 22.9× |
| cuboids | 67.9× | 19.3× | 75.8× | 121.5× | 3.6× | 14.1× |
| cuboids_paint | 103.1× | 24.1× | 97.5× | 134.1× | 3.1× | 16.7× |
| octree | 36.2× | 24.5× | 34.9× | 62.8× | 14.5× | 17.9× |
| hybrid | 111.0× | 41.3× | 99.5× | 178.0× | 30.0× | 22.8× |
| zlib_b64 | 227.2× | 84.4× | 156.4× | 206.5× | 24.6× | 28.5× |
| grid_words | 16.0× | 15.6× | 16.3× | 16.1× | 13.5× | 12.3× |
| cuboids_paint_words | 102.0× | 24.0× | 97.0× | 134.1× | 3.1× | 16.7× |
| cuboids_paint_dpal | 103.1× | 24.1× | 103.6× | 134.1× | 3.1× | 20.5× |
| rle_rows_dedup_dpal | 107.1× | 35.3× | 84.3× | 142.5× | 17.3× | 29.1× |
| hybrid_dpal | 111.0× | 41.3× | 105.9× | 178.0× | 30.0× | 30.7× |
| hybrid_boxes_rows | 105.5× | 35.1× | 96.2× | 139.6× | 17.2× | 21.9× |
| hybrid_boxes_grid | 101.6× | 24.1× | 96.2× | 131.5× | 17.2× | 16.7× |
| hybrid_s32 | 111.0× | 41.3× | 99.5× | 178.0× | 30.0× | 22.8× |
| dotgrid | 88.7× | 37.6× | 79.8× | 154.2× | 25.5× | 21.3× |
| cuboids_p3 | 133.2× | 33.0× | 112.0× | 156.2× | 4.0× | 19.2× |
| pa_mcmcp_boxes | 44.1× | 11.5× | 44.6× | 66.7× | 1.6× | 7.9× |
| pa_mcmcp_slice | 31.9× | 26.7× | 28.2× | 35.2× | 18.2× | 12.0× |
| pa_mcmcp_palette | 9.0× | 9.5× | 8.9× | 8.7× | 9.2× | 7.0× |
| pa_mcagent_layers | 50.4× | 35.5× | 58.8× | 65.5× | 21.2× | 48.5× |
| pa_mcagent_layers+states | 49.9× | 35.2× | 53.2× | 63.6× | 21.2× | 46.1× |
| pa_mcpfm_layers | 34.5× | 20.7× | 33.4× | 37.7× | 14.0× | 23.1× |
| pa_mcpfm_layers+states | 34.3× | 20.6× | 30.7× | 36.9× | 14.0× | 14.0× |

### Reduction factor vs baseline B `json_sparse` (o200k tokens)

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_naive | 0.6× | 0.7× | 0.4× | 0.1× | 1.0× | 0.3× |
| json_sparse | 1.0× | 1.0× | 1.0× | 1.0× | 1.0× | 1.0× |
| coords | 3.2× | 3.4× | 3.3× | 3.2× | 3.2× | 3.2× |
| grid | 9.3× | 13.3× | 6.3× | 1.8× | 16.4× | 3.7× |
| grid_packed | 30.6× | 31.0× | 19.4× | 6.9× | 28.7× | 5.5× |
| rle_rows | 33.6× | 25.2× | 19.2× | 6.7× | 16.5× | 5.9× |
| rle_rows_dedup | 59.2× | 26.4× | 30.9× | 15.5× | 16.5× | 6.6× |
| rle_flat | 62.3× | 30.3× | 38.9× | 19.9× | 17.7× | 6.9× |
| cuboids | 37.5× | 14.5× | 29.2× | 13.2× | 3.4× | 4.2× |
| cuboids_paint | 56.9× | 18.0× | 37.6× | 14.6× | 3.0× | 5.0× |
| octree | 20.0× | 18.3× | 13.5× | 6.8× | 13.8× | 5.4× |
| hybrid | 61.3× | 30.9× | 38.4× | 19.4× | 28.6× | 6.9× |
| zlib_b64 | 125.5× | 63.1× | 60.3× | 22.5× | 23.4× | 8.6× |
| grid_words | 8.8× | 11.6× | 6.3× | 1.8× | 12.9× | 3.7× |
| cuboids_paint_words | 56.3× | 18.0× | 37.4× | 14.6× | 3.0× | 5.0× |
| cuboids_paint_dpal | 56.9× | 18.0× | 39.9× | 14.6× | 3.0× | 6.2× |
| rle_rows_dedup_dpal | 59.2× | 26.4× | 32.5× | 15.5× | 16.5× | 8.8× |
| hybrid_dpal | 61.3× | 30.9× | 40.8× | 19.4× | 28.6× | 9.2× |
| hybrid_boxes_rows | 58.3× | 26.3× | 37.1× | 15.2× | 16.4× | 6.6× |
| hybrid_boxes_grid | 56.1× | 18.0× | 37.1× | 14.3× | 16.4× | 5.0× |
| hybrid_s32 | 61.3× | 30.9× | 38.4× | 19.4× | 28.6× | 6.9× |
| dotgrid | 49.0× | 28.1× | 30.8× | 16.8× | 24.3× | 6.4× |
| cuboids_p3 | 73.6× | 24.6× | 43.2× | 17.0× | 3.8× | 5.8× |
| pa_mcmcp_boxes | 24.4× | 8.6× | 17.2× | 7.3× | 1.5× | 2.4× |
| pa_mcmcp_slice | 17.6× | 19.9× | 10.9× | 3.8× | 17.3× | 3.6× |
| pa_mcmcp_palette | 5.0× | 7.1× | 3.4× | 0.9× | 8.7× | 2.1× |
| pa_mcagent_layers | 27.9× | 26.6× | 22.7× | 7.1× | 20.2× | 14.6× |
| pa_mcagent_layers+states | 27.6× | 26.3× | 20.5× | 6.9× | 20.2× | 13.9× |
| pa_mcpfm_layers | 19.1× | 15.5× | 12.9× | 4.1× | 13.4× | 6.9× |
| pa_mcpfm_layers+states | 18.9× | 15.4× | 11.9× | 4.0× | 13.4× | 4.2× |

### Bytes

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_naive | 194,231 | 206,071 | 200,338 | 188,473 | 205,049 | 211,023 |
| json_sparse | 107,604 | 154,761 | 79,957 | 20,903 | 194,745 | 66,536 |
| coords | 15,251 | 21,762 | 10,686 | 3,216 | 28,292 | 13,678 |
| grid | 8,639 | 8,751 | 9,328 | 8,881 | 8,806 | 16,209 |
| grid_packed | 4,799 | 4,911 | 5,488 | 5,041 | 4,966 | 16,241 |
| rle_rows | 1,922 | 3,606 | 2,807 | 1,951 | 8,603 | 11,060 |
| rle_rows_dedup | 1,146 | 3,440 | 1,960 | 1,042 | 8,603 | 10,399 |
| rle_flat | 1,343 | 3,418 | 1,863 | 936 | 8,522 | 10,302 |
| cuboids | 1,553 | 5,308 | 1,866 | 1,072 | 26,269 | 11,791 |
| cuboids_paint | 1,129 | 4,318 | 1,624 | 1,001 | 30,674 | 10,776 |
| octree | 4,355 | 6,825 | 4,882 | 2,545 | 11,074 | 12,645 |
| hybrid | 1,361 | 4,931 | 1,881 | 954 | 4,986 | 10,320 |
| zlib_b64 | 687 | 1,651 | 1,344 | 822 | 5,009 | 8,653 |
| grid_words | 19,004 | 19,553 | 17,799 | 16,305 | 22,452 | 22,588 |
| cuboids_paint_words | 1,181 | 4,390 | 1,652 | 1,005 | 30,836 | 10,778 |
| cuboids_paint_dpal | 1,129 | 4,318 | 1,439 | 1,001 | 30,674 | 7,278 |
| rle_rows_dedup_dpal | 1,146 | 3,440 | 1,775 | 1,042 | 8,603 | 6,901 |
| hybrid_dpal | 1,361 | 4,931 | 1,696 | 954 | 4,986 | 6,822 |
| hybrid_boxes_rows | 1,164 | 3,458 | 1,644 | 1,060 | 8,621 | 10,417 |
| hybrid_boxes_grid | 1,149 | 4,338 | 1,644 | 1,021 | 8,824 | 10,796 |
| hybrid_s32 | 1,361 | 4,931 | 1,881 | 954 | 4,986 | 10,320 |
| dotgrid | 2,150 | 5,132 | 2,659 | 1,288 | 5,574 | 11,899 |
| cuboids_p3 | 1,562 | 6,689 | 2,016 | 1,231 | 52,877 | 12,753 |
| pa_mcmcp_boxes | 2,748 | 9,991 | 3,315 | 2,171 | 67,089 | 20,523 |
| pa_mcmcp_slice | 7,190 | 7,560 | 8,851 | 7,844 | 7,943 | 21,555 |
| pa_mcmcp_palette | 11,065 | 10,052 | 10,182 | 9,595 | 12,080 | 23,694 |
| pa_mcagent_layers | 5,334 | 5,326 | 5,322 | 5,351 | 5,314 | 5,405 |
| pa_mcagent_layers+states | 5,375 | 5,392 | 5,769 | 5,445 | 5,314 | 5,469 |
| pa_mcpfm_layers | 4,196 | 6,341 | 4,476 | 4,075 | 10,762 | 6,948 |
| pa_mcpfm_layers+states | 4,237 | 6,424 | 5,169 | 4,221 | 10,770 | 14,727 |

### Information yardsticks (block volume only, palette excluded)

| measure | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| distinct states | 13 | 17 | 21 | 18 | 24 | 117 |
| order-0 entropy, bits/block | 2.21 | 2.77 | 1.86 | 0.62 | 4.58 | 2.04 |
| LZMA, bits/block | 0.570 | 1.531 | 0.500 | 0.391 | 5.547 | 1.219 |
| Minecraft packed section, bits/block | 4 | 5 | 5 | 5 | 5 | 7 |
| best lossless readable encoder | cuboids_p3 | grid_packed | cuboids_p3 | rle_flat | grid_packed | hybrid_dpal |
| LZMA bits per token of that encoder | 4.1 | 3.2 | 3.0 | 3.9 | 8.7 | 1.9 |

### Fidelity of lossy formats: % of cells whose exact block state is recovered

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| pa_mcmcp_slice | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.7% |
| pa_mcagent_layers | 83.2% | 61.1% | 70.0% | 92.3% | 50.6% | 80.9% |
| pa_mcagent_layers+states | 93.8% | 61.3% | 67.7% | 92.6% | 50.6% | 82.3% |
| pa_mcpfm_layers | 89.5% | 71.8% | 91.7% | 99.6% | 96.1% | 88.5% |

### Body chosen by `hybrid` per 16³ section

| world | fill | boxes | rows | flat | packed |
|---|---:|---:|---:|---:|---:|
| terrain | 0 | 0 | 0 | 1 | 0 |
| caves | 0 | 0 | 0 | 0 | 1 |
| structures | 0 | 0 | 0 | 1 | 0 |
| industrial | 0 | 0 | 0 | 1 | 0 |
| entropy | 0 | 0 | 0 | 0 | 1 |
| modded | 0 | 0 | 0 | 1 | 0 |

### Encode / decode time, ms (pure Python + numpy, single thread)

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---:|---:|---:|---:|---:|---:|
| json_naive | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| json_sparse | 0 / 1 | 1 / 1 | 0 / 1 | 0 / 0 | 1 / 1 | 0 / 0 |
| coords | 0 / 1 | 1 / 1 | 1 / 0 | 0 / 0 | 1 / 1 | 1 / 0 |
| grid | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| grid_packed | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| rle_rows | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 1 | 1 / 1 |
| rle_rows_dedup | 1 / 0 | 1 / 0 | 1 / 0 | 0 / 0 | 1 / 1 | 1 / 0 |
| rle_flat | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 1 | 0 / 0 |
| cuboids | 1 / 0 | 4 / 0 | 1 / 0 | 0 / 0 | 16 / 3 | 3 / 0 |
| cuboids_paint | 1 / 0 | 2 / 0 | 1 / 0 | 1 / 0 | 7 / 3 | 2 / 0 |
| octree | 1 / 1 | 2 / 1 | 1 / 1 | 1 / 0 | 2 / 2 | 1 / 1 |
| hybrid | 2 / 0 | 4 / 0 | 2 / 0 | 1 / 0 | 13 / 0 | 4 / 0 |
| zlib_b64 | 0 / 0 | 1 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 0 |
| grid_words | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| cuboids_paint_words | 1 / 0 | 2 / 0 | 1 / 0 | 1 / 0 | 7 / 3 | 2 / 0 |
| cuboids_paint_dpal | 1 / 0 | 2 / 0 | 1 / 0 | 0 / 0 | 7 / 2 | 2 / 0 |
| rle_rows_dedup_dpal | 1 / 0 | 1 / 0 | 1 / 0 | 0 / 0 | 1 / 1 | 1 / 1 |
| hybrid_dpal | 2 / 0 | 4 / 0 | 2 / 0 | 1 / 0 | 13 / 0 | 4 / 0 |
| hybrid_boxes_rows | 2 / 0 | 3 / 0 | 2 / 0 | 1 / 0 | 11 / 1 | 3 / 0 |
| hybrid_boxes_grid | 1 / 0 | 2 / 0 | 1 / 0 | 1 / 0 | 10 / 0 | 3 / 0 |
| hybrid_s32 | 2 / 0 | 4 / 0 | 2 / 0 | 1 / 0 | 12 / 0 | 3 / 0 |
| dotgrid | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| cuboids_p3 | 1 / 0 | 2 / 0 | 1 / 0 | 1 / 0 | 11 / 2 | 2 / 0 |
| pa_mcmcp_boxes | 5 / 0 | 4 / 0 | 1 / 0 | 0 / 0 | 16 / 2 | 3 / 0 |
| pa_mcmcp_slice | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 0 | 1 / 0 |
| pa_mcmcp_palette | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| pa_mcagent_layers | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| pa_mcagent_layers+states | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| pa_mcpfm_layers | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 1 | 0 / 0 |
| pa_mcpfm_layers+states | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 1 | 0 / 1 |

## Do the proxies agree? Rank of each readable encoder per world (1 = fewest tokens)


**Size S** — cells are ranks under cl100k / o200k / claude_legacy

| encoder | terrain | caves | structures | industrial | entropy | modded |
|---|---|---|---|---|---|---|
| json_naive | 29/29/29 | 29/29/29 | 29/29/29 | 29/29/29 | 29/29/29 | 29/29/29 |
| json_sparse | 28/28/28 | 28/28/28 | 28/28/28 | 27/27/28 | 28/28/28 | 28/28/28 |
| coords | 27/27/27 | 27/27/27 | 27/27/26 | 24/24/21 | 23/23/22 | 25/25/21 |
| grid | 24/24/24 | 23/23/23 | 24/24/24 | 25/25/25 | 14/14/14 | 22/22/23 |
| grid_packed | 16/16/15 | 2/1/1 | 18/17/16 | 17/17/15 | 1/1/1 | 15/15/17 |
| rle_rows | 15/15/16 | 12/12/12 | 17/18/18 | 20/20/20 | 10/10/10 | 13/13/13 |
| rle_rows_dedup | 6/6/10 | 7/8/9 | 12/12/13 | 7/7/12 | 11/11/11 | 9/9/10 |
| rle_flat | 2/2/6 | 1/5/5 | 4/4/8 | 1/1/1 | 8/8/8 | 6/6/6 |
| cuboids | 14/14/14 | 22/22/19 | 14/14/11 | 14/14/11 | 22/22/21 | 20/20/20 |
| cuboids_paint | 9/9/2 | 16/16/14 | 7/7/2 | 10/10/6 | 24/24/23 | 17/17/14 |
| octree | 20/20/20 | 15/15/20 | 20/20/20 | 18/19/19 | 16/16/16 | 16/16/19 |
| hybrid | 3/3/7 | 3/2/2 | 5/5/9 | 2/2/2 | 2/2/2 | 7/7/7 |
| grid_words | 25/25/25 | 24/24/24 | 25/25/25 | 26/26/26 | 19/19/17 | 23/23/24 |
| cuboids_paint_words | 11/11/5 | 19/19/17 | 8/8/3 | 11/11/7 | 26/26/25 | 18/18/15 |
| cuboids_paint_dpal | 10/10/3 | 17/17/15 | 3/3/1 | 12/12/8 | 25/25/24 | 12/12/5 |
| rle_rows_dedup_dpal | 7/7/11 | 8/9/10 | 11/11/12 | 8/8/13 | 12/12/12 | 4/4/4 |
| hybrid_dpal | 4/4/8 | 4/3/3 | 2/2/7 | 3/3/3 | 3/3/3 | 3/3/3 |
| hybrid_boxes_rows | 8/8/12 | 9/11/11 | 9/9/4 | 9/9/14 | 13/13/13 | 10/10/11 |
| hybrid_boxes_grid | 12/12/4 | 18/18/16 | 10/10/5 | 13/13/9 | 15/15/15 | 19/19/16 |
| hybrid_s32 | 5/5/9 | 5/4/4 | 6/6/10 | 4/4/4 | 4/4/4 | 8/8/8 |
| dotgrid | 13/13/13 | 6/6/6 | 13/13/14 | 6/6/10 | 5/5/5 | 11/11/12 |
| cuboids_p3 | 1/1/1 | 13/13/13 | 1/1/6 | 5/5/5 | 21/21/26 | 14/14/18 |
| pa_mcmcp_boxes | 19/19/19 | 25/25/25 | 19/19/19 | 15/15/16 | 27/27/27 | 26/26/26 |
| pa_mcmcp_slice | 23/23/21 | 14/14/18 | 23/23/22 | 23/23/22 | 9/9/9 | 24/24/25 |
| pa_mcmcp_palette | 26/26/26 | 26/26/26 | 26/26/27 | 28/28/27 | 20/20/18 | 27/27/27 |
| pa_mcagent_layers | 17/17/17 | 10/7/7 | 15/15/15 | 16/16/17 | 6/6/6 | 1/1/1 |
| pa_mcagent_layers+states | 18/18/18 | 11/10/8 | 16/16/17 | 19/18/18 | 7/7/7 | 2/2/2 |
| pa_mcpfm_layers | 21/21/22 | 20/20/21 | 21/21/21 | 21/21/23 | 17/17/19 | 5/5/9 |
| pa_mcpfm_layers+states | 22/22/23 | 21/21/22 | 22/22/23 | 22/22/24 | 18/18/20 | 21/21/22 |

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
