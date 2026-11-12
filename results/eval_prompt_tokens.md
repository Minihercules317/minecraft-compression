# Eval prompt sizes

Proxy tokens (`o200k`) of the full prompt = intro + primer + data + questions + answer format. `tools` prompts contain no world data; their cost is paid per tool call instead (tool definitions sent via the API would add 1447 tokens once).

| arm | factory (24x8x24) | village (24x16x16) | cave (16x16x16) | hills (16x16x16) | modbase (16x8x16) | total | exact? |
|---|---:|---:|---:|---:|---:|---:|---|
| json_sparse | 18,610 | 42,603 | 55,830 | 42,947 | 18,927 | 178,917 | yes |
| grid | 6,413 | 7,645 | 5,477 | 5,225 | 4,727 | 29,487 | yes |
| grid_packed | 2,638 | 2,786 | 2,761 | 2,082 | 3,788 | 14,055 | yes |
| rle_rows_dedup | 2,163 | 1,929 | 3,174 | 1,460 | 3,509 | 12,235 | yes |
| rle_flat | 1,994 | 1,698 | 2,721 | 1,379 | 3,395 | 11,187 | yes |
| cuboids | 2,308 | 2,026 | 5,138 | 1,868 | 5,202 | 16,542 | yes |
| cuboids_paint | 2,249 | 1,831 | 3,953 | 1,507 | 4,519 | 14,059 | yes |
| cuboids_p3 | 2,126 | 1,737 | 3,274 | 1,367 | 4,076 | 12,580 | yes |
| hybrid | 2,455 | 2,130 | 3,127 | 1,785 | 3,801 | 13,298 | yes |
| dotgrid | 2,077 | 1,997 | 3,034 | 1,627 | 3,635 | 12,370 | yes |
| pa_mcmcp_boxes | 3,092 | 2,731 | 7,560 | 2,389 | 8,641 | 24,413 | yes |
| pa_mcmcp_slice | 3,526 | 3,875 | 3,930 | 3,081 | 6,197 | 20,609 | LOSSY on modbase |
| pa_mcpfm_layers+states | 3,196 | 3,428 | 4,762 | 2,891 | 4,672 | 18,949 | yes |
| tools | 1,982 | 1,612 | 1,635 | 1,432 | 1,346 | 8,007 | yes |
