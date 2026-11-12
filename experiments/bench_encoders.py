"""Experiment 2 - size, token and speed benchmark of every text encoding.

Usage:  ./run.sh experiments/bench_encoders.py [--sizes S M L] [--out results/bench_encoders]

For each (world, size, encoder): bytes, proxy tokens (3 tokenizers), tokens per
block, ratio vs the naive-JSON baseline, encode/decode time, and a verified
lossless round trip. Writes <out>.json (raw) and <out>.md (tables).

Baselines (always stated):
  json_naive   every cell as {"x","y","z","block"}                  (baseline A)
  json_sparse  same, most common block omitted as `default`          (baseline B)
Token counts are PROXIES (see mcspatial/tokens.py) and include header+palette.
Primer (format explanation) tokens are reported separately, once per encoder.
"""
from __future__ import annotations

import argparse
import json
import lzma
import math
import pathlib
import time

import numpy as np

from mcspatial import tokens
from mcspatial.encoders import all_encoders, variant_encoders
from mcspatial.priorart import prior_art_encoders
from mcspatial.generators import GENERATORS, make

# naive JSON at L is ~18 MB of text per world; skip the slowest/least informative combos
SKIP = {("L", "json_naive"), ("XL", "json_naive"), ("XL", "json_sparse"), ("XL", "coords"),
        ("XL", "pa_mcmcp_palette")}


def encoders():
    return all_encoders() + variant_encoders() + prior_art_encoders()


def info_bits(w) -> dict:
    """Information yardsticks for the block volume (palette excluded)."""
    c = w.counts().astype(float)
    p = c[c > 0] / c.sum()
    idx_bits = max(1, math.ceil(math.log2(max(2, len(w.palette)))))
    return {"h0_bits": float(-(p * np.log2(p)).sum() * w.volume),          # order-0 entropy
            "lzma_bits": len(lzma.compress(w.blocks.astype("<u2").tobytes(), preset=9)) * 8,
            "mc_packed_bits": max(4, idx_bits) * w.volume}                 # vanilla section packing


def run(sizes, kinds, out):
    px = tokens.available()
    rows = []
    for size in sizes:
        for kind in kinds:
            w = make(kind, size)
            info = info_bits(w)
            for enc in encoders():
                if (size, enc.name) in SKIP:
                    continue
                t0 = time.perf_counter()
                text = enc.encode(w)
                t1 = time.perf_counter()
                back = enc.decode(text)
                t2 = time.perf_counter()
                ok = w.same_blocks(back)
                exact = 1.0 if ok else 1 - w.diff_count(back) / w.volume
                assert ok or not enc.lossless, f"{enc.name} claims lossless but failed on {w.name}"
                row = {"world": kind, "size": size, "volume": w.volume, "states": len(w.palette),
                       "encoder": enc.name, "llm_readable": enc.llm_readable, "bytes": len(text.encode()),
                       "enc_s": t1 - t0, "dec_s": t2 - t1, "lossless": ok, "exact_cells": exact, **info}
                if enc.name.startswith("hybrid"):
                    row["choice"] = dict(enc.last_choice)
                for p in px:
                    row[p] = tokens.count(text, p)
                rows.append(row)
                print(f"{w.name:14s} {enc.name:15s} bytes={row['bytes']:>9d} " +
                      " ".join(f"{p}={row[p]:>8d}" for p in px) +
                      f" enc={row['enc_s'] * 1e3:7.1f}ms dec={row['dec_s'] * 1e3:7.1f}ms {'exact' if ok else f'LOSSY {exact:.2%} cells exact'}",
                      flush=True)
    primers = {e.name: {p: tokens.count(e.primer, p) for p in px} for e in encoders()}
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out + ".json").write_text(json.dumps({"rows": rows, "primers": primers, "proxies": px}, indent=1))
    report(rows, primers, px, out + ".md")


def report(rows, primers, px, path):
    P = tokens.PRIMARY
    L: list[str] = ["# Encoder benchmark\n",
                    f"Token counts are proxy counts; headline tables use `{P}`. All sizes include header and palette. "
                    "Every row was decoded and compared cell-by-cell with the source world "
                    f"({sum(r['lossless'] for r in rows)}/{len(rows)} round trips exact; the inexact ones are "
                    "prior-art formats that are lossy by design, see the fidelity table). Encoders prefixed `pa_` are "
                    "re-implementations of existing projects' formats (src/mcspatial/priorart.py).\n"]
    encs = list(dict.fromkeys(r["encoder"] for r in rows))
    for size in dict.fromkeys(r["size"] for r in rows):
        sub = [r for r in rows if r["size"] == size]
        worlds = list(dict.fromkeys(r["world"] for r in sub))
        get = {(r["world"], r["encoder"]): r for r in sub}
        vol = sub[0]["volume"]
        L.append(f"\n## Size {size} ({vol:,} blocks)\n")
        L.append(f"### Tokens ({P})\n")
        L.append("| encoder | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---:|" * len(worlds))
        for e in encs:
            cells = [f"{get[(w, e)][P]:,}" if (w, e) in get else "–" for w in worlds]
            L.append(f"| {e} | " + " | ".join(cells) + " |")
        L.append(f"\n### Tokens per block ({P})  — lower is better\n")
        L.append("| encoder | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---:|" * len(worlds))
        for e in encs:
            cells = [f"{get[(w, e)][P] / vol:.3f}" if (w, e) in get else "–" for w in worlds]
            L.append(f"| {e} | " + " | ".join(cells) + " |")
        if any((w, "json_naive") in get for w in worlds):
            L.append(f"\n### Reduction factor vs baseline A `json_naive` ({P} tokens; ×, higher is better)\n")
            L.append("| encoder | " + " | ".join(worlds) + " |")
            L.append("|---|" + "---:|" * len(worlds))
            for e in encs:
                cells = [f"{get[(w, 'json_naive')][P] / get[(w, e)][P]:.1f}×" if (w, e) in get else "–" for w in worlds]
                L.append(f"| {e} | " + " | ".join(cells) + " |")
        L.append(f"\n### Reduction factor vs baseline B `json_sparse` ({P} tokens)\n")
        L.append("| encoder | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---:|" * len(worlds))
        for e in encs:
            cells = [f"{get[(w, 'json_sparse')][P] / get[(w, e)][P]:.1f}×"
                     if (w, e) in get and (w, "json_sparse") in get else "–" for w in worlds]
            L.append(f"| {e} | " + " | ".join(cells) + " |")
        L.append("\n### Bytes\n")
        L.append("| encoder | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---:|" * len(worlds))
        for e in encs:
            L.append(f"| {e} | " + " | ".join(f"{get[(w, e)]['bytes']:,}" if (w, e) in get else "–" for w in worlds) + " |")
        L.append("\n### Information yardsticks (block volume only, palette excluded)\n")
        L.append("| measure | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---:|" * len(worlds))
        any_e = {w: next(r for r in sub if r["world"] == w) for w in worlds}
        L.append("| distinct states | " + " | ".join(str(any_e[w]["states"]) for w in worlds) + " |")
        L.append("| order-0 entropy, bits/block | " + " | ".join(f"{any_e[w]['h0_bits'] / vol:.2f}" for w in worlds) + " |")
        L.append("| LZMA, bits/block | " + " | ".join(f"{any_e[w]['lzma_bits'] / vol:.3f}" for w in worlds) + " |")
        L.append("| Minecraft packed section, bits/block | " + " | ".join(f"{any_e[w]['mc_packed_bits'] / vol:.0f}" for w in worlds) + " |")
        best = {w: min((r for r in sub if r["world"] == w and r["llm_readable"] and r["lossless"]),
                       key=lambda r: r[P]) for w in worlds}
        L.append("| best lossless readable encoder | " + " | ".join(best[w]["encoder"] for w in worlds) + " |")
        L.append("| LZMA bits per token of that encoder | " +
                 " | ".join(f"{any_e[w]['lzma_bits'] / best[w][P]:.1f}" for w in worlds) + " |")
        lossy = [e for e in encs if any((w, e) in get and not get[(w, e)]["lossless"] for w in worlds)]
        if lossy:
            L.append("\n### Fidelity of lossy formats: % of cells whose exact block state is recovered\n")
            L.append("| encoder | " + " | ".join(worlds) + " |")
            L.append("|---|" + "---:|" * len(worlds))
            for e in lossy:
                L.append(f"| {e} | " + " | ".join(f"{get[(w, e)]['exact_cells']:.1%}" if (w, e) in get else "–"
                                                  for w in worlds) + " |")
        if ("hybrid" in encs):
            L.append("\n### Body chosen by `hybrid` per 16³ section\n")
            L.append("| world | " + " | ".join(["fill", "boxes", "rows", "flat", "packed"]) + " |")
            L.append("|---|" + "---:|" * 5)
            for w in worlds:
                ch = get[(w, "hybrid")].get("choice", {})
                L.append(f"| {w} | " + " | ".join(str(ch.get(m, 0)) for m in ["fill", "boxes", "rows", "flat", "packed"]) + " |")
        L.append("\n### Encode / decode time, ms (pure Python + numpy, single thread)\n")
        L.append("| encoder | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---:|" * len(worlds))
        for e in encs:
            L.append(f"| {e} | " + " | ".join(
                f"{get[(w, e)]['enc_s'] * 1e3:.0f} / {get[(w, e)]['dec_s'] * 1e3:.0f}" if (w, e) in get else "–"
                for w in worlds) + " |")
    L.append("\n## Do the proxies agree? Rank of each readable encoder per world (1 = fewest tokens)\n")
    for size in dict.fromkeys(r["size"] for r in rows):
        L.append(f"\n**Size {size}** — cells are ranks under " + " / ".join(px) + "\n")
        sub = [r for r in rows if r["size"] == size and r["llm_readable"]]
        worlds = list(dict.fromkeys(r["world"] for r in sub))
        L.append("| encoder | " + " | ".join(worlds) + " |")
        L.append("|---|" + "---|" * len(worlds))
        rank = {}
        for w in worlds:
            for p in px:
                order = sorted((r for r in sub if r["world"] == w), key=lambda r: r[p])
                for i, r in enumerate(order):
                    rank[(w, r["encoder"], p)] = i + 1
        for e in dict.fromkeys(r["encoder"] for r in sub):
            L.append(f"| {e} | " + " | ".join("/".join(str(rank[(w, e, p)]) for p in px) for w in worlds) + " |")
    L.append("\n## Primer (format explanation) overhead, tokens — paid once per prompt\n")
    L.append("| encoder | " + " | ".join(px) + " |")
    L.append("|---|" + "---:|" * len(px))
    for e, d in primers.items():
        L.append(f"| {e} | " + " | ".join(str(d[p]) for p in px) + " |")
    pathlib.Path(path).write_text("\n".join(L) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", nargs="+", default=["S", "M"])
    ap.add_argument("--worlds", nargs="+", default=list(GENERATORS))
    ap.add_argument("--out", default="results/bench_encoders")
    ap.add_argument("--rerender", action="store_true", help="rebuild <out>.md from <out>.json without re-running")
    a = ap.parse_args()
    if a.rerender:
        d = json.loads(pathlib.Path(a.out + ".json").read_text())
        report(d["rows"], d["primers"], d["proxies"], a.out + ".md")
    else:
        run(a.sizes, a.worlds, a.out)
