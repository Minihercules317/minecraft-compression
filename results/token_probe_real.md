# Real token cost of format building blocks

Model: `claude-sonnet-5-5` (measured through subagent usage metadata, see scripts/token_probe_collect.py for the method). Context growth for the calibration file (20 lines of `x`): 1,985 tokens on the first read of the session and 167 when read again at the end. The difference (1,818 tokens) is a one-time harness overhead attached to the first tool result; all per-file numbers below use the end-of-session baseline, so they are unaffected by it. Expected residual error: a few tokens per file.

| building block | items | real tokens | **real tokens / item** | cl100k / item | o200k / item | claude_legacy / item | real / o200k |
|---|---:|---:|---:|---:|---:|---:|---:|
| grid cell, space separated: `a b c` | 500 | 503 | **1.01** | 1.00 | 1.00 | 1.00 | 1.01 |
| grid cell, no separator: `abc` | 500 | 380 | **0.76** | 0.49 | 0.49 | 0.51 | 1.55 |
| run of one id written out: `aaaa` | 500 | 504 | **1.01** | 0.16 | 0.16 | 0.12 | 6.30 |
| air as `.` written out (MCMCP slice style) | 500 | 62 | **0.12** | 0.04 | 0.04 | 0.08 | 2.95 |
| 2-letter ids, space separated: `ab cd` | 500 | 964 | **1.93** | 1.13 | 1.08 | 1.21 | 1.78 |
| RLE run, id then count: `a12 b3` | 500 | 1,482 | **2.96** | 2.00 | 2.00 | 2.00 | 1.48 |
| RLE run, MCP-for-Minecraft style: `A*6,.*4` | 500 | 1,984 | **3.97** | 3.00 | 3.00 | 3.86 | 1.32 |
| coordinate, space separated: `12 5 7` | 500 | 984 | **1.97** | 1.96 | 1.96 | 1.00 | 1.00 |
| coordinate, comma separated: `12,5,7` | 500 | 983 | **1.97** | 1.96 | 1.96 | 1.96 | 1.00 |
| box axis range: `3-12 4 0-15` | 500 | 1,984 | **3.97** | 3.96 | 3.96 | 3.00 | 1.00 |
| zero-padded 3-digit coords, no separator: `012005007` | 500 | 503 | **1.01** | 1.00 | 1.00 | 1.18 | 1.01 |
| full vanilla block state | 100 | 2,002 | **20.02** | 11.59 | 12.02 | 14.63 | 1.67 |
| full modded block state | 100 | 2,767 | **27.67** | 17.09 | 17.20 | 19.87 | 1.61 |
| naive JSON cell object | 100 | 3,152 | **31.52** | 19.41 | 19.73 | 22.26 | 1.60 |
| MCMCP box: `[3,0,0,0,15,5,15],` | 100 | 1,506 | **15.06** | 14.01 | 14.01 | 14.20 | 1.07 |
| mnemonic one-word ids: `stone dirt air` | 500 | 1,161 | **2.32** | 1.16 | 1.16 | 1.16 | 2.00 |
