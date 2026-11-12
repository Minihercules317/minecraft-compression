"""Experiment 1 - how do BPE tokenizers treat the building blocks of a spatial format?

Usage:  ./run.sh experiments/tokenizer_probe.py        (writes results/tokenizer_probe.md)

Everything is measured with the three PROXY tokenizers in mcspatial.tokens (not
a current Claude tokenizer). Each probe builds a long sequence (N=2000 items) so
per-item cost is measured *in context*, where BPE merges across item boundaries.
"""
from __future__ import annotations

import pathlib
import random
import string

from mcspatial import tokens
from mcspatial.generators import make

N = 2000
rnd = random.Random(0)
PX = tokens.available()
out: list[str] = []


def emit(s=""):
    out.append(s)
    print(s)


def per_item(items: list[str], sep: str) -> dict[str, float]:
    text = sep.join(items)
    return {p: tokens.count(text, p) / len(items) for p in PX}


def table(title: str, rows: list[tuple[str, dict[str, float]]], unit: str, extra: str = ""):
    emit(f"\n### {title}\n")
    if extra:
        emit(extra + "\n")
    emit(f"| variant | " + " | ".join(PX) + " |")
    emit("|---|" + "---:|" * len(PX))
    for name, d in rows:
        emit(f"| {name} | " + " | ".join(f"{d[p]:.2f}" for p in PX) + " |")
    emit(f"\n_{unit}_")


emit("# Tokenizer probe (proxy tokenizers; see src/mcspatial/tokens.py)\n")
emit(f"N = {N} items per probe, seed 0. Numbers are **tokens per item** unless stated.")

# ---------------------------------------------------------------- identifiers
lower = string.ascii_lowercase
alnum = string.ascii_letters + string.digits
words = ["stone", "dirt", "air", "water", "sand", "gravel", "grass", "coal", "iron", "gold", "oak", "glass",
         "brick", "wool", "clay", "ice", "snow", "lava", "log", "leaf", "ore", "cable", "pipe", "wall"]
mc_names = ["stone", "dirt", "grass_block", "oak_planks", "cobblestone", "iron_ore", "deepslate",
            "oak_log", "glass_pane", "stone_bricks", "coal_ore", "oak_stairs", "water", "sand", "gravel"]
cjk = [chr(c) for c in range(0x4E00, 0x4E00 + 400)]
symbols = list("#@%&*+=~^$!?<>/|")
modded_states = make("modded", "M").palette[1:]
vanilla_states = make("structures", "M").palette

schemes = {
    "1 char a-z": lambda: rnd.choice(lower),
    "1 char a-zA-Z0-9": lambda: rnd.choice(alnum),
    "2 chars a-zA-Z0-9": lambda: "".join(rnd.choices(alnum, k=2)),
    "2 chars a-z": lambda: "".join(rnd.choices(lower, k=2)),
    "3 chars a-zA-Z0-9": lambda: "".join(rnd.choices(alnum, k=3)),
    "decimal 0-9": lambda: str(rnd.randrange(10)),
    "decimal 0-99": lambda: str(rnd.randrange(100)),
    "decimal 0-999": lambda: str(rnd.randrange(1000)),
    "decimal 0-9999": lambda: str(rnd.randrange(10000)),
    "hex 00-ff": lambda: f"{rnd.randrange(256):02x}",
    "symbol (#@%&...)": lambda: rnd.choice(symbols),
    "CJK ideograph": lambda: rnd.choice(cjk),
    "short word (stone, dirt...)": lambda: rnd.choice(words),
    "registry path (iron_ore...)": lambda: rnd.choice(mc_names),
    "namespaced (minecraft:iron_ore)": lambda: "minecraft:" + rnd.choice(mc_names),
    "vanilla full state": lambda: rnd.choice(vanilla_states),
    "modded full state": lambda: rnd.choice(modded_states),
}
for sep_name, sep in [("space", " "), ("comma", ","), ("none (concatenated)", "")]:
    rows = []
    for name, fn in schemes.items():
        if sep == "" and ("decimal" in name or "word" in name or "registry" in name or "state" in name
                          or "namespaced" in name):
            continue                      # variable-width ids are ambiguous without a separator
        rows.append((name, per_item([fn() for _ in range(N)], sep)))
    table(f"Identifier cost, separator = {sep_name}", rows,
          "tokens per identifier, separator included",
          "Random identifiers from each scheme, joined by the separator. This is the per-cell cost of a grid.")

# ---------------------------------------------------------------- runs
emit("\n### Runs of one symbol: total tokens for a run of length n\n")
emit("How a run of n identical cells tokenizes, written out vs. counted. 'tokens' here is the TOTAL for the run.\n")
forms = {
    "aaaa... (n chars)": lambda n: "a" * n,
    "a a a ... (space-separated)": lambda n: " ".join("a" * n),
    "na   e.g. 64a": lambda n: f"{n}a",
    "a*n  e.g. a*64": lambda n: f"a*{n}",
    "a n  e.g. a 64": lambda n: f"a {n}",
}
for p in PX:
    emit(f"\n**{p}**\n")
    ns = [2, 3, 5, 8, 16, 37, 64, 256, 1000, 4096]
    emit("| form | " + " | ".join(f"n={n}" for n in ns) + " |")
    emit("|---|" + "---:|" * len(ns))
    for name, fn in forms.items():
        emit(f"| {name} | " + " | ".join(str(tokens.count(" " + fn(n), p)) for n in ns) + " |")

emit("\nAre unseparated rows token-aligned? Tokens for 16-cell rows of random a-z ids (cells per token):\n")
rows16 = ["".join(rnd.choices(lower[:8], k=16)) for _ in range(500)]
for label, text in [("16 ids concatenated", "\n".join(rows16)),
                    ("16 ids space-separated", "\n".join(" ".join(r) for r in rows16))]:
    emit(f"- {label}: " + ", ".join(f"{p} {16 * 500 / tokens.count(text, p):.2f} cells/token" for p in PX))
ex = rows16[0]
emit(f"\nExample split of `{ex}` ({tokens.PRIMARY}): `{' | '.join(tokens.pieces(ex))}`")
emit(f"Example split of `{' '.join(ex)}` ({tokens.PRIMARY}): `{' | '.join(tokens.pieces(' '.join(ex)))}`")

# ---------------------------------------------------------------- coordinates
ranges = {"section-local 0..15": (0, 15), "region-local 0..255": (0, 255), "0..999": (0, 999),
          "world +-3000": (-3000, 3000), "far world +-30000": (-30000, 30000)}
fmts = {
    "x y z": lambda c: "%d %d %d" % c,
    "x,y,z": lambda c: "%d,%d,%d" % c,
    "(x,y,z)": lambda c: "(%d,%d,%d)" % c,
    "(x, y, z)": lambda c: "(%d, %d, %d)" % c,
    '{"x":..,"y":..,"z":..}': lambda c: '{"x":%d,"y":%d,"z":%d}' % c,
    "x=.. y=.. z=..": lambda c: "x=%d y=%d z=%d" % c,
}
for rname, (lo, hi) in ranges.items():
    coords = [(rnd.randint(lo, hi), rnd.randint(max(lo, -64), min(hi, 319)), rnd.randint(lo, hi)) for _ in range(N)]
    rows = [(fname, per_item([f(c) for c in coords], "\n")) for fname, f in fmts.items()]
    table(f"Coordinate triple, range {rname}", rows, "tokens per (x,y,z) triple, incl. newline separator")

# ---------------------------------------------------------------- box syntax
boxes = []
for _ in range(N):
    a = [rnd.randint(0, 60) for _ in range(3)]
    boxes.append((*a, *(v + rnd.randint(0, 3) for v in a)))
box_fmts = {
    "FILL stone BOX(x1,y1,z1 → x2,y2,z2)": lambda b: "FILL stone BOX(%d,%d,%d → %d,%d,%d)" % b,
    '{"op":"fill","block":"minecraft:stone","from":[..],"to":[..]}':
        lambda b: '{"op":"fill","block":"minecraft:stone","from":[%d,%d,%d],"to":[%d,%d,%d]}' % b,
    "fill x1 y1 z1 x2 y2 z2 minecraft:stone  (vanilla /fill order)": lambda b: "fill %d %d %d %d %d %d minecraft:stone" % b,
    "a x1,y1,z1-x2,y2,z2": lambda b: "a %d,%d,%d-%d,%d,%d" % b,
    "a x1 y1 z1 x2 y2 z2": lambda b: "a %d %d %d %d %d %d" % b,
    "x1 y1 z1 x2 y2 z2  (block given once per group)": lambda b: "%d %d %d %d %d %d" % b,
    "x1-x2 y1-y2 z1-z2": lambda b: "%d-%d %d-%d %d-%d" % (b[0], b[3], b[1], b[4], b[2], b[5]),
    "x1 y1 z1 w h d (size instead of far corner)":
        lambda b: "%d %d %d %d %d %d" % (b[0], b[1], b[2], b[3] - b[0] + 1, b[4] - b[1] + 1, b[5] - b[2] + 1),
}
table("Box (cuboid) instruction syntax, coords 0..63", [(n, per_item([f(b) for b in boxes], "\n"))
                                                       for n, f in box_fmts.items()],
      "tokens per box, incl. newline")

# ---------------------------------------------------------------- palette entry cost
emit("\n### Cost of one palette entry (declaring an alias for a state)\n")
emit("| state set | " + " | ".join(PX) + " |")
emit("|---|" + "---:|" * len(PX))
for label, states in [("vanilla full states (structures-M)", vanilla_states), ("modded full states (modded-M)", modded_states)]:
    text = "\n".join(f"{i} {s}" for i, s in enumerate(states))
    emit(f"| {label}, `<n> <state>` per line | " + " | ".join(f"{tokens.count(text, p) / len(states):.1f}" for p in PX) + " |")
emit("\n_tokens per palette line_")

pathlib.Path("results").mkdir(exist_ok=True)
pathlib.Path("results/tokenizer_probe.md").write_text("\n".join(out) + "\n")
