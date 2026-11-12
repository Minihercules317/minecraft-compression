# Subagent run `sonnet_pilot`: protocol audit and real-token observations

23/23 runs completed. Model: ['claude-sonnet-5-5'].

| run | completed | tool calls | protocol | prompt intact (SEEN) | resumed after usage limit | total input tokens processed | output tokens |
|---|---|---:|---|---|---|---:|---:|
| grid/factory | yes | 0 | ok | yes | yes | 112,307 | 4,595 |
| grid/village | yes | 0 | ok | yes | yes | 69,714 | 1,783 |
| grid/cave | yes | 0 | ok | yes | yes | 114,909 | 9,277 |
| grid_packed/factory | yes | 0 | ok | yes | yes | 113,766 | 6,317 |
| grid_packed/village | yes | 0 | ok | yes | yes | 111,157 | 2,103 |
| grid_packed/cave | yes | 0 | ok | yes | yes | 110,234 | 5,685 |
| rle_flat/factory | yes | 0 | ok | yes | yes | 63,897 | 28,312 |
| rle_flat/village | yes | 0 | ok | yes |  | 62,822 | 14,800 |
| rle_flat/cave | yes | 0 | ok | yes |  | 103,505 | 2,994 |
| cuboids/factory | yes | 0 | ok | yes | yes | 64,313 | 3,897 |
| cuboids/village | yes | 0 | ok | yes |  | 63,215 | 1,647 |
| cuboids/cave | yes | 0 | ok | yes | yes | 67,602 | 7,427 |
| cuboids_paint/factory | yes | 0 | ok | yes | yes | 104,776 | 5,742 |
| cuboids_paint/village | yes | 0 | ok | yes | yes | 99,869 | 2,071 |
| cuboids_paint/cave | yes | 0 | ok | yes | yes | 112,213 | 9,330 |
| pa_mcmcp_slice/factory | yes | 0 | ok | yes | yes | 66,088 | 3,611 |
| pa_mcmcp_slice/village | yes | 0 | ok | yes | yes | 105,300 | 1,518 |
| pa_mcmcp_slice/cave | yes | 0 | ok | yes | yes | 110,343 | 5,958 |
| json_sparse/factory | yes | 0 | ok | yes |  | 90,167 | 4,553 |
| tools_econ/factory | yes | 1 | ok | n/a | yes | 99,621 | 2,970 |
| tools/factory | yes | 1 | ok | n/a |  | 95,604 | 3,005 |
| tools/village | yes | 14 | ok | n/a |  | 99,388 | 1,970 |
| tools/cave | yes | 13 | ok | n/a |  | 95,659 | 1,809 |

## Real model tokens vs proxy tokens for the same prompt text

`real` = growth of the model's processed context across the Read of the prompt, minus the one-time harness overhead that the first tool result of a session carries (~1,915 tokens, measured by the calibration reads in results/token_probe_real.md). `proxy` = `o200k` count of the identical text as the Read tool renders it (with line numbers). These are whole prompts (primer + data + questions); the clean per-format, data-only numbers are in results/real_tokens_by_format.md.

| run | real tokens | proxy tokens (as read) | real / proxy | proxy tokens (raw file) |
|---|---:|---:|---:|---:|
| grid/factory | 8,502 | 6,716 | 1.27 | 6,413 |
| grid/village | 9,648 | 7,997 | 1.21 | 7,645 |
| grid/cave | 7,407 | 5,825 | 1.27 | 5,477 |
| grid_packed/factory | 8,370 | 3,112 | 2.69 | 2,638 |
| grid_packed/village | 9,113 | 3,385 | 2.69 | 2,786 |
| grid_packed/cave | 6,861 | 3,296 | 2.08 | 2,761 |
| rle_flat/factory | 3,819 | 2,097 | 1.82 | 1,994 |
| rle_flat/village | 2,747 | 1,778 | 1.54 | 1,698 |
| rle_flat/cave | 4,829 | 2,797 | 1.73 | 2,721 |
| cuboids/factory | 4,238 | 2,617 | 1.62 | 2,308 |
| cuboids/village | 3,143 | 2,319 | 1.36 | 2,026 |
| cuboids/cave | 7,527 | 6,190 | 1.22 | 5,138 |
| cuboids_paint/factory | 4,158 | 2,526 | 1.65 | 2,249 |
| cuboids_paint/village | 3,484 | 2,064 | 1.69 | 1,831 |
| cuboids_paint/cave | 6,027 | 4,679 | 1.29 | 3,953 |
| pa_mcmcp_slice/factory | 5,992 | 3,596 | 1.67 | 3,526 |
| pa_mcmcp_slice/village | 6,457 | 3,929 | 1.64 | 3,875 |
| pa_mcmcp_slice/cave | 6,768 | 3,983 | 1.70 | 3,930 |
| json_sparse/factory | 30,005 | 18,679 | 1.61 | 18,610 |
| tools_econ/factory | 3,187 | 2,070 | 1.54 | 1,982 |
| tools/factory | 2,794 | 2,070 | 1.35 | 1,982 |
| tools/village | 2,201 | 1,684 | 1.31 | 1,612 |
| tools/cave | 2,239 | 1,706 | 1.31 | 1,635 |
