# Tokenizer probe (proxy tokenizers; see src/mcspatial/tokens.py)

N = 2000 items per probe, seed 0. Numbers are **tokens per item** unless stated.

### Identifier cost, separator = space

Random identifiers from each scheme, joined by the separator. This is the per-cell cost of a grid.

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| 1 char a-z | 1.00 | 1.00 | 1.00 |
| 1 char a-zA-Z0-9 | 1.17 | 1.17 | 1.00 |
| 2 chars a-zA-Z0-9 | 1.75 | 1.72 | 1.66 |
| 2 chars a-z | 1.10 | 1.07 | 1.20 |
| 3 chars a-zA-Z0-9 | 2.51 | 2.41 | 2.34 |
| decimal 0-9 | 2.00 | 2.00 | 1.00 |
| decimal 0-99 | 2.00 | 2.00 | 1.00 |
| decimal 0-999 | 2.00 | 2.00 | 1.48 |
| decimal 0-9999 | 2.90 | 2.90 | 1.93 |
| hex 00-ff | 2.06 | 2.06 | 1.45 |
| symbol (#@%&...) | 1.00 | 1.00 | 1.00 |
| CJK ideograph | 2.84 | 2.33 | 2.81 |
| short word (stone, dirt...) | 1.00 | 1.00 | 1.00 |
| registry path (iron_ore...) | 2.20 | 2.20 | 2.41 |
| namespaced (minecraft:iron_ore) | 4.22 | 4.29 | 5.73 |
| vanilla full state | 11.76 | 12.16 | 14.84 |
| modded full state | 17.27 | 17.39 | 20.12 |

_tokens per identifier, separator included_

### Identifier cost, separator = comma

Random identifiers from each scheme, joined by the separator. This is the per-cell cost of a grid.

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| 1 char a-z | 1.00 | 1.00 | 2.00 |
| 1 char a-zA-Z0-9 | 1.16 | 1.16 | 2.00 |
| 2 chars a-zA-Z0-9 | 2.12 | 2.12 | 2.51 |
| 2 chars a-z | 1.98 | 1.98 | 2.03 |
| 3 chars a-zA-Z0-9 | 2.79 | 2.76 | 3.29 |
| decimal 0-9 | 2.00 | 2.00 | 2.00 |
| decimal 0-99 | 2.00 | 2.00 | 2.00 |
| decimal 0-999 | 2.00 | 2.00 | 2.01 |
| decimal 0-9999 | 2.90 | 2.90 | 2.87 |
| hex 00-ff | 2.25 | 2.25 | 2.48 |
| symbol (#@%&...) | 1.29 | 1.25 | 1.24 |
| CJK ideograph | 2.86 | 2.63 | 2.84 |
| short word (stone, dirt...) | 2.12 | 2.08 | 2.20 |
| registry path (iron_ore...) | 3.18 | 3.18 | 3.72 |
| namespaced (minecraft:iron_ore) | 5.17 | 5.24 | 6.72 |
| vanilla full state | 12.19 | 12.59 | 15.27 |
| modded full state | 17.84 | 17.86 | 20.68 |

_tokens per identifier, separator included_

### Identifier cost, separator = none (concatenated)

Random identifiers from each scheme, joined by the separator. This is the per-cell cost of a grid.

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| 1 char a-z | 0.55 | 0.52 | 0.53 |
| 1 char a-zA-Z0-9 | 0.71 | 0.68 | 0.69 |
| 2 chars a-zA-Z0-9 | 1.43 | 1.35 | 1.38 |
| 2 chars a-z | 1.08 | 1.04 | 1.05 |
| 3 chars a-zA-Z0-9 | 2.15 | 2.04 | 2.07 |
| hex 00-ff | 1.13 | 1.13 | 1.16 |
| symbol (#@%&...) | 0.73 | 0.74 | 0.75 |
| CJK ideograph | 1.86 | 1.64 | 1.83 |

_tokens per identifier, separator included_

### Runs of one symbol: total tokens for a run of length n

How a run of n identical cells tokenizes, written out vs. counted. 'tokens' here is the TOTAL for the run.


**cl100k**

| form | n=2 | n=3 | n=5 | n=8 | n=16 | n=37 | n=64 | n=256 | n=1000 | n=4096 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| aaaa... (n chars) | 1 | 1 | 2 | 3 | 4 | 6 | 10 | 34 | 127 | 514 |
| a a a ... (space-separated) | 2 | 3 | 5 | 8 | 16 | 37 | 64 | 256 | 1000 | 4096 |
| na   e.g. 64a | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |
| a*n  e.g. a*64 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |
| a n  e.g. a 64 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |

**o200k**

| form | n=2 | n=3 | n=5 | n=8 | n=16 | n=37 | n=64 | n=256 | n=1000 | n=4096 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| aaaa... (n chars) | 1 | 1 | 2 | 3 | 4 | 6 | 10 | 34 | 127 | 514 |
| a a a ... (space-separated) | 2 | 3 | 5 | 8 | 16 | 37 | 64 | 256 | 1000 | 4096 |
| na   e.g. 64a | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |
| a*n  e.g. a*64 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |
| a n  e.g. a 64 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 4 |

**claude_legacy**

| form | n=2 | n=3 | n=5 | n=8 | n=16 | n=37 | n=64 | n=256 | n=1000 | n=4096 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| aaaa... (n chars) | 1 | 1 | 2 | 3 | 4 | 4 | 7 | 19 | 65 | 259 |
| a a a ... (space-separated) | 2 | 3 | 5 | 8 | 16 | 37 | 64 | 256 | 1000 | 4096 |
| na   e.g. 64a | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| a*n  e.g. a*64 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |
| a n  e.g. a 64 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 |

Are unseparated rows token-aligned? Tokens for 16-cell rows of random a-z ids (cells per token):

- 16 ids concatenated: cl100k 1.78 cells/token, o200k 1.81 cells/token, claude_legacy 1.74 cells/token
- 16 ids space-separated: cl100k 0.94 cells/token, o200k 0.94 cells/token, claude_legacy 0.94 cells/token

Example split of `abgbdbccffggfcac` (o200k): `ab | gb | db | cc | ff | gg | fc | ac`
Example split of `a b g b d b c c f f g g f c a c` (o200k): `a |  b |  g |  b |  d |  b |  c |  c |  f |  f |  g |  g |  f |  c |  a |  c`

### Coordinate triple, range section-local 0..15

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| x y z | 6.00 | 6.00 | 4.00 |
| x,y,z | 6.00 | 6.00 | 6.00 |
| (x,y,z) | 7.00 | 7.00 | 8.00 |
| (x, y, z) | 9.00 | 9.00 | 8.00 |
| {"x":..,"y":..,"z":..} | 13.00 | 13.00 | 14.00 |
| x=.. y=.. z=.. | 10.00 | 10.00 | 10.00 |

_tokens per (x,y,z) triple, incl. newline separator_

### Coordinate triple, range region-local 0..255

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| x y z | 6.00 | 6.00 | 4.00 |
| x,y,z | 6.00 | 6.00 | 6.00 |
| (x,y,z) | 7.00 | 7.00 | 8.00 |
| (x, y, z) | 9.00 | 9.00 | 8.00 |
| {"x":..,"y":..,"z":..} | 13.00 | 13.00 | 14.00 |
| x=.. y=.. z=.. | 10.00 | 10.00 | 10.00 |

_tokens per (x,y,z) triple, incl. newline separator_

### Coordinate triple, range 0..999

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| x y z | 6.00 | 6.00 | 4.51 |
| x,y,z | 6.00 | 6.00 | 6.03 |
| (x,y,z) | 7.00 | 7.00 | 8.03 |
| (x, y, z) | 9.00 | 9.00 | 8.51 |
| {"x":..,"y":..,"z":..} | 13.00 | 13.00 | 14.03 |
| x=.. y=.. z=.. | 10.00 | 10.00 | 10.03 |

_tokens per (x,y,z) triple, incl. newline separator_

### Coordinate triple, range world +-3000

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| x y z | 7.81 | 7.81 | 6.42 |
| x,y,z | 7.81 | 7.81 | 7.68 |
| (x,y,z) | 8.31 | 8.31 | 9.17 |
| (x, y, z) | 10.31 | 10.31 | 9.91 |
| {"x":..,"y":..,"z":..} | 14.31 | 15.47 | 16.33 |
| x=.. y=.. z=.. | 11.31 | 11.31 | 11.17 |

_tokens per (x,y,z) triple, incl. newline separator_

### Coordinate triple, range far world +-30000

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| x y z | 8.43 | 8.43 | 7.09 |
| x,y,z | 8.43 | 8.43 | 8.41 |
| (x,y,z) | 8.93 | 8.93 | 9.91 |
| (x, y, z) | 10.93 | 10.93 | 10.59 |
| {"x":..,"y":..,"z":..} | 14.93 | 16.10 | 17.08 |
| x=.. y=.. z=.. | 11.93 | 11.93 | 11.91 |

_tokens per (x,y,z) triple, incl. newline separator_

### Box (cuboid) instruction syntax, coords 0..63

| variant | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| FILL stone BOX(x1,y1,z1 → x2,y2,z2) | 18.00 | 18.00 | 18.00 |
| {"op":"fill","block":"minecraft:stone","from":[..],"to":[..]} | 27.00 | 27.00 | 29.00 |
| fill x1 y1 z1 x2 y2 z2 minecraft:stone  (vanilla /fill order) | 17.00 | 17.00 | 12.00 |
| a x1,y1,z1-x2,y2,z2 | 14.00 | 14.00 | 13.00 |
| a x1 y1 z1 x2 y2 z2 | 14.00 | 14.00 | 8.00 |
| x1 y1 z1 x2 y2 z2  (block given once per group) | 12.00 | 12.00 | 7.00 |
| x1-x2 y1-y2 z1-z2 | 12.00 | 12.00 | 10.00 |
| x1 y1 z1 w h d (size instead of far corner) | 12.00 | 12.00 | 7.00 |

_tokens per box, incl. newline_

### Cost of one palette entry (declaring an alias for a state)

| state set | cl100k | o200k | claude_legacy |
|---|---:|---:|---:|
| vanilla full states (structures-M), `<n> <state>` per line | 13.2 | 13.6 | 16.8 |
| modded full states (modded-M), `<n> <state>` per line | 18.5 | 18.6 | 22.1 |

_tokens per palette line_
