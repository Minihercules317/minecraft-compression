# Example encodings

Every file is the SAME world: the 24x8x24 `factory` eval world (4,608 blocks, 27 block states; generator `industrial(24, 8, 24, seed=4)`), so the formats can be compared side by side. Regenerate with the snippet at the bottom of the project README.

| file | bytes | lossless |
|---|---:|---|
| [factory.json_naive.txt](factory.json_naive.txt) | 3,048 | yes |
| [factory.json_sparse.txt](factory.json_sparse.txt) | 45,052 | yes |
| [factory.coords.txt](factory.coords.txt) | 6,858 | yes |
| [factory.grid.txt](factory.grid.txt) | 10,171 | yes |
| [factory.grid_packed.txt](factory.grid_packed.txt) | 5,753 | yes |
| [factory.rle_rows.txt](factory.rle_rows.txt) | 2,299 | yes |
| [factory.rle_rows_dedup.txt](factory.rle_rows_dedup.txt) | 1,715 | yes |
| [factory.rle_flat.txt](factory.rle_flat.txt) | 1,610 | yes |
| [factory.cuboids.txt](factory.cuboids.txt) | 1,740 | yes |
| [factory.cuboids_paint.txt](factory.cuboids_paint.txt) | 1,639 | yes |
| [factory.octree.txt](factory.octree.txt) | 3,417 | yes |
| [factory.hybrid.txt](factory.hybrid.txt) | 1,727 | yes |
| [factory.zlib_b64.txt](factory.zlib_b64.txt) | 1,205 | yes |
| [factory.grid_words.txt](factory.grid_words.txt) | 17,729 | yes |
| [factory.cuboids_paint_words.txt](factory.cuboids_paint_words.txt) | 1,641 | yes |
| [factory.cuboids_paint_dpal.txt](factory.cuboids_paint_dpal.txt) | 1,639 | yes |
| [factory.rle_rows_dedup_dpal.txt](factory.rle_rows_dedup_dpal.txt) | 1,715 | yes |
| [factory.hybrid_dpal.txt](factory.hybrid_dpal.txt) | 1,727 | yes |
| [factory.hybrid_boxes_rows.txt](factory.hybrid_boxes_rows.txt) | 1,842 | yes |
| [factory.hybrid_boxes_grid.txt](factory.hybrid_boxes_grid.txt) | 1,794 | yes |
| [factory.hybrid_s32.txt](factory.hybrid_s32.txt) | 1,628 | yes |
| [factory.dotgrid.txt](factory.dotgrid.txt) | 2,061 | yes |
| [factory.cuboids_p3.txt](factory.cuboids_p3.txt) | 1,993 | yes |
| [factory.pa_mcmcp_boxes.txt](factory.pa_mcmcp_boxes.txt) | 3,569 | yes |
| [factory.pa_mcmcp_slice.txt](factory.pa_mcmcp_slice.txt) | 8,751 | yes |
| [factory.pa_mcmcp_palette.txt](factory.pa_mcmcp_palette.txt) | 11,258 | yes |
| [factory.pa_mcagent_layers.txt](factory.pa_mcagent_layers.txt) | 5,711 | NO (lossy by design) |
| [factory.pa_mcagent_layers_plus_states.txt](factory.pa_mcagent_layers_plus_states.txt) | 5,792 | NO (lossy by design) |
| [factory.pa_mcpfm_layers.txt](factory.pa_mcpfm_layers.txt) | 3,734 | NO (lossy by design) |
| [factory.pa_mcpfm_layers_plus_states.txt](factory.pa_mcpfm_layers_plus_states.txt) | 3,985 | yes |
| [factory.tool_calls.txt](factory.tool_calls.txt) | 6,465 | (query results, not an encoding) |
