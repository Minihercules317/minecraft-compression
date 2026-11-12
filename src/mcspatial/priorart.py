"""Re-implementations of the LLM-facing region formats of three existing projects,
used as benchmark baselines. No source code was copied: each format was
re-implemented from the behaviour of the cited file (commit dates = the shallow
clones inspected on 2026-11-09). See docs/prior_art.md for the full review.

  MCMCP               Mica-Technologies/MCMCP, LGPL-2.1, Forge 1.12.2 (commit 3a9af5c)
     pa_mcmcp_boxes     server_get_blocks format=boxes   (regions/BlockBoxes.java, tools/ServerBuildTools.java)
     pa_mcmcp_slice     server_get_blocks format=slice   (regions/BlockSlices.java)
     pa_mcmcp_palette   server_get_blocks format=palette (JSON int array)
  mc-agent-mcp        ArchitektSpeer/mc-agent-mcp, MIT, Fabric 1.21.11 (commit 3cf75f3)
     pa_mcagent_layers  get_blocks format=layers         (client/blocks/BlockCodec.java)
  MCP-for-Minecraft   TianYaYou/MCP-for-Minecraft, GPL-3.0, NeoForge 1.21.1 (commit 9305270)
     pa_mcpfm_layers    world_inspect_region detail_level=layer_slices (architect_mcp/voxel_processor.py)

Fidelity notes (measured, see `exact_cells` in the benchmark):
* MCMCP ids are `mod:block:meta` (1.12.2), lossless for stored state. Adapted
  here by using the full modern block-state string as the id. `slice` is lossy
  once more than ~70 distinct non-air entries exist (overflow char `~`).
* mc-agent-mcp drops block states entirely and its `layers` legend has only 11
  symbols assigned modulo 11, so >=12 non-air block types collide.
* MCP-for-Minecraft `layer_slices` drops block states.
For the two state-dropping formats `states=True` gives an ADAPTED variant that
puts the full state string in the legend (an upper bound on what the format
could do if fixed); `states=False` is the faithful behaviour.

Deviations from the originals, all minor: palette "first encounter" order uses a
y,z,x scan (mc-agent-mcp scans chunk-by-chunk); per-call timing/stat fields are
emitted with fixed plausible values; MCP-for-Minecraft's `_token_meta` uses its
own chars/3.8 estimate.
"""
from __future__ import annotations

import json

import numpy as np

from .encoders import Encoder, greedy_partition
from .world import World

AIR = "minecraft:air"
AIRS = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}
UNKNOWN = "?:undecodable"


def _first_seen(w: World) -> tuple[list[str], np.ndarray]:
    """Palette in first-encounter order of a y,z,x scan + remapped block array."""
    flat = w.blocks.ravel()
    _, first = np.unique(flat, return_index=True)
    order = np.argsort(first)
    old_ids = np.unique(flat)[order]
    remap = np.zeros(len(w.palette), dtype=np.int64)
    remap[old_ids] = np.arange(len(old_ids))
    return [w.palette[i] for i in old_ids], remap[w.blocks]


def _strip(state: str) -> str:
    return state.split("[")[0]


def _dropped(w: World) -> World:
    """World with block-state properties removed (what a state-dropping format sees)."""
    idx: dict[str, int] = {}
    remap = np.array([idx.setdefault(_strip(s), len(idx)) for s in w.palette], dtype=np.uint16)
    return World(w.name, remap[w.blocks], list(idx), w.origin)


def _blank(d: dict, palette: list[str]) -> World:
    sx, sy, sz = d["size"]
    return World("decoded", np.zeros((sy, sz, sx), dtype=np.uint16), list(palette), tuple(d["origin"]))


# --------------------------------------------------------------------------
# MCMCP
# --------------------------------------------------------------------------

class _Mcmcp(Encoder):
    def _envelope(self, w: World, include_air: bool):
        states, blk = _first_seen(w)
        counts = np.bincount(blk.ravel(), minlength=len(states))
        ox, oy, oz = w.origin
        sx, sy, sz = w.size
        env = {"dimension": 0, "origin": {"x": ox, "y": oy, "z": oz}, "sizeX": sx, "sizeY": sy, "sizeZ": sz,
               "volume": w.volume,
               "palette": [{"index": i, "block": s, "count": int(counts[i])} for i, s in enumerate(states)
                           if include_air or s != AIR]}
        return env, states, blk, counts

    @staticmethod
    def _size(d):
        o = d["origin"]
        return {"size": [d["sizeX"], d["sizeY"], d["sizeZ"]], "origin": [o["x"], o["y"], o["z"]]}


class McmcpBoxes(_Mcmcp):
    name = "pa_mcmcp_boxes"
    primer = ("JSON. `palette` lists {index, block, count}. `boxes` is a list of [paletteIndex, x0, y0, z0, x1, y1, z1] "
              "in WORLD coordinates with both corners inclusive; boxes never overlap. Every cell not inside a box is "
              "the block named by `rest`.")

    def encode(self, w: World) -> str:
        env, states, blk, _ = self._envelope(w, include_air=False)
        skip = states.index(AIR) if AIR in states else -1
        ox, oy, oz = w.origin
        boxes = [[v, x0 + ox, y0 + oy, z0 + oz, x1 + ox, y1 + oy, z1 + oz]
                 for v, x0, y0, z0, x1, y1, z1 in greedy_partition(blk, skip)]
        if skip >= 0:
            env["rest"] = AIR
        env["boxes"] = boxes
        env["cells"] = w.volume
        env["boxCount"] = len(boxes)
        if boxes:
            env["ratio"] = round(w.volume * 10 / len(boxes)) / 10
        return json.dumps(env, separators=(",", ":"))

    def decode(self, text: str) -> World:
        d = json.loads(text)
        pal = {p["index"]: p["block"] for p in d["palette"]}
        out = _blank(self._size(d), [d.get("rest", AIR)])
        ox, oy, oz = out.origin
        for v, x0, y0, z0, x1, y1, z1 in d["boxes"]:
            out.blocks[y0 - oy:y1 - oy + 1, z0 - oz:z1 - oz + 1, x0 - ox:x1 - ox + 1] = out.pid(pal[v])
        return out


class McmcpPalette(_Mcmcp):
    name = "pa_mcmcp_palette"
    primer = ("JSON. `palette` lists {index, block, count}. `indices` is a flat array of palette indices, one per "
              "cell, with index = dx + sizeX * (dz + sizeZ * dy) relative to origin (x fastest, then z, then y).")

    def encode(self, w: World) -> str:
        env, states, blk, _ = self._envelope(w, include_air=True)
        env["indexOrder"] = "index = dx + sizeX * (dz + sizeZ * dy), relative to origin"
        env["indices"] = blk.ravel().tolist()
        return json.dumps(env, separators=(",", ":"))

    def decode(self, text: str) -> World:
        d = json.loads(text)
        states = [p["block"] for p in sorted(d["palette"], key=lambda p: p["index"])]
        out = _blank(self._size(d), states)
        out.blocks[...] = np.array(d["indices"], dtype=np.uint16).reshape(out.blocks.shape)
        return out


class McmcpSlice(_Mcmcp):
    """Character map, axis=y. Row = `<z label right-aligned>|<one char per x>`."""
    name = "pa_mcmcp_slice"
    lossless = False        # lossy only when it runs out of characters
    POOL = "#@%&*+=$ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    primer = ("JSON. `legend` maps one character to a block. `slices` holds one horizontal layer per entry, ascending "
              "y; each has `rows`, one string per z (north first), written `<z coordinate>|<cells>` where the cells "
              "after the bar are one character per x, west first, in WORLD coordinates as described by the `rows` and "
              "`columns` fields. `.` is air; `~` means some other block not in the legend.")

    def _assign(self, states, counts) -> list[str]:
        chars = [""] * len(states)
        used: set[str] = set()
        for i in sorted(range(len(states)), key=lambda i: -int(counts[i])):   # stable: most common first
            s = states[i]
            if s == AIR:
                c = "."
            else:
                c = None
                path = s[s.index(":") + 1:]
                for ch in path:
                    if ch.isalpha() and ord(ch) < 128:
                        for cand in (ch.lower(), ch.upper()):
                            if cand not in used:
                                c = cand
                                break
                        break
                if c is None:
                    c = next((p for p in self.POOL if p not in used), "~")
            chars[i] = c
            if c != "~":
                used.add(c)
        return chars

    def encode(self, w: World) -> str:
        env, states, blk, counts = self._envelope(w, include_air=False)
        chars = self._assign(states, counts)
        ox, oy, oz = w.origin
        sx, sy, sz = w.size
        legend = {c: s for c, s in zip(chars, states) if c != "~"}
        if "~" in chars:
            legend["~"] = "any other block (more distinct blocks than characters)"
        lut = np.array(chars, dtype=object)
        width = max(len(str(oz)), len(str(oz + sz - 1)))
        env.update(legend=legend, axis="y", rows=f"z {oz}..{oz + sz - 1}, north first",
                   columns=f"x {ox}..{ox + sx - 1}, west first",
                   slices=[{"y": oy + y, "rows": [str(oz + z).rjust(width) + "|" + "".join(row)
                                                  for z, row in enumerate(lut[blk[y]])]} for y in range(sy)])
        return json.dumps(env, separators=(",", ":"))

    def decode(self, text: str) -> World:
        d = json.loads(text)
        out = _blank(self._size(d), [AIR])
        legend = {c: (UNKNOWN if c == "~" else s) for c, s in d["legend"].items()}
        oy = out.origin[1]
        for sl in d["slices"]:
            for z, row in enumerate(sl["rows"]):
                cells = row.split("|", 1)[1]
                out.blocks[sl["y"] - oy, z, :] = [out.pid(legend[c]) for c in cells]
        return out


# --------------------------------------------------------------------------
# mc-agent-mcp
# --------------------------------------------------------------------------

class McAgentLayers(Encoder):
    CHARS = " #@%&*+=~^!?"       # ' ' = air; other palette index i -> CHARS[1 + i % 11]

    def __init__(self, states: bool = False):
        self.states = states
        self.name = "pa_mcagent_layers+states" if states else "pa_mcagent_layers"
        self.lossless = False
        self.primer = ("JSON. `legend` maps one character to a block (space = air). `layers[i]` is the horizontal "
                       "slice at y=layerY[i], highest first; rows are separated by newlines. In each slice row r is "
                       "z = origin z + r (north to south) and column c is x = origin x + c (west to east).")

    def encode(self, w: World) -> str:
        src = w if self.states else _dropped(w)
        states, blk = _first_seen(src)
        if AIR in states:                                   # index 0 is always air
            a = states.index(AIR)
            order = [a] + [i for i in range(len(states)) if i != a]
        else:
            order = [-1] + list(range(len(states)))
        pal = [AIR if i == -1 else states[i] for i in order]
        remap = np.zeros(len(states), dtype=np.int64)
        for new, old in enumerate(order):
            if old >= 0:
                remap[old] = new
        blk = remap[blk]
        sym = [" " if i == 0 else self.CHARS[1 + i % 11] for i in range(len(pal))]
        legend = {}
        for c, s in zip(sym, pal):
            legend[c] = s                                   # later entries overwrite: the original's collision
        ox, oy, oz = w.origin
        sx, sy, sz = w.size
        lut = np.array(sym, dtype=object)
        layers = ["\n".join("".join(row) for row in lut[blk[y]]) for y in range(sy - 1, -1, -1)]
        nonair = int((blk != 0).sum())
        obj = {"origin": [ox, oy, oz], "size": [sx, sy, sz], "air": 0,
               "stats": {"cells": w.volume, "nonAir": nonair, "ms": 1.5, "emptySectionsSkipped": 0, "unloadedChunks": 0},
               "format": "layers", "legend": legend, "layers": layers,
               "layerY": [oy + y for y in range(sy - 1, -1, -1)],
               "howToRead": (f"layers[i] is the horizontal slice at y=layerY[i], highest first. In each slice, "
                             f"row r is z={oz}+r (north to south) and column c is x={ox}+c (west to east).")}
        return json.dumps(obj, separators=(",", ":"))

    def decode(self, text: str) -> World:
        d = json.loads(text)
        out = _blank(d, [AIR])
        oy = d["origin"][1]
        for layer, y in zip(d["layers"], d["layerY"]):
            for z, row in enumerate(layer.split("\n")):
                out.blocks[y - oy, z, :] = [out.pid(d["legend"].get(c, UNKNOWN)) for c in row]
        return out


# --------------------------------------------------------------------------
# MCP-for-Minecraft
# --------------------------------------------------------------------------

class McpfmLayers(Encoder):
    POOL = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmnopqrstuvwxyz#@$&%*+=-~"

    def __init__(self, states: bool = False):
        self.states = states
        self.name = "pa_mcpfm_layers+states" if states else "pa_mcpfm_layers"
        self.lossless = states
        self.primer = ("JSON. `legend` maps a symbol to a block (`.` = air). `layers` lists horizontal slices in "
                       "ascending y; each `rle_grid` has one string per z (ascending), a comma-separated run-length "
                       "list along +x where `S*N` means N consecutive cells of symbol S and a bare `S` means one cell.")

    def encode(self, w: World) -> str:
        src = w if self.states else _dropped(w)
        cnt = src.counts()
        names = sorted(s for i, s in enumerate(src.palette) if s not in AIRS and cnt[i] > 0)
        sym = {AIR: "."}
        for i, s in enumerate(names):
            sym[s] = self.POOL[i] if i < len(self.POOL) else f"[{i}]"
        lut = np.array([sym.get(s, ".") for s in src.palette], dtype=object)
        ox, oy, oz = w.origin
        sx, sy, sz = w.size
        layers = []
        for y in range(sy):
            rows = []
            for row in lut[src.blocks[y]]:
                runs, cur, n = [], row[0], 1
                for t in row[1:]:
                    if t == cur:
                        n += 1
                    else:
                        runs.append(f"{cur}*{n}" if n > 1 else cur)
                        cur, n = t, 1
                runs.append(f"{cur}*{n}" if n > 1 else cur)
                rows.append(",".join(runs))
            layers.append({"y": oy + y, "rel_y": y,
                           "has_content": bool((lut[src.blocks[y]] != ".").any()), "rle_grid": rows})
        data = {"bounding_box": {"min": [ox, oy, oz], "max": [ox + sx - 1, oy + sy - 1, oz + sz - 1],
                                 "dimensions": [sx, sy, sz], "volume": w.volume},
                "detail_level": "layer_slices", "legend": {v: k for k, v in sym.items()}, "layers": layers}
        est = int(len(json.dumps(data, ensure_ascii=False)) / 3.8)
        data["_token_meta"] = {"estimated_tokens": est, "token_budget": 3000,
                               "status": "ok" if est <= 3000 else "over_budget"}
        return json.dumps({"status": "success", "data": data}, ensure_ascii=False)

    def decode(self, text: str) -> World:
        d = json.loads(text)["data"]
        bb = d["bounding_box"]
        out = _blank({"size": bb["dimensions"], "origin": bb["min"]}, [AIR])
        oy = bb["min"][1]
        for layer in d["layers"]:
            for z, row in enumerate(layer["rle_grid"]):
                x = 0
                for run in row.split(","):
                    k = run.rfind("*")
                    s, n = (run[:k], int(run[k + 1:])) if k > 0 else (run, 1)
                    out.blocks[layer["y"] - oy, z, x:x + n] = out.pid(d["legend"][s])
                    x += n
        return out


def prior_art_encoders() -> list[Encoder]:
    return [McmcpBoxes(), McmcpSlice(), McmcpPalette(), McAgentLayers(False), McAgentLayers(True),
            McpfmLayers(False), McpfmLayers(True)]
