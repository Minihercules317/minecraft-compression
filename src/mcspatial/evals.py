"""Spatial-reasoning evaluation pack: worlds, questions with programmatic ground
truth, prompt builders for each representation ("arm"), and a grader.

Design
* Five small worlds (2k-6k cells) so every lossless arm fits in one prompt.
* Ground truth is computed from the raw voxel array (numpy + BFS), never from an
  encoding. Where a question could be ambiguous the generator checks uniqueness
  and raises instead of emitting a soft question.
* Each question has a category: retrieval | geometric | topological | structural.
* Every rule a question relies on (what "powered" means, what counts as a
  machine, which distance metric) is stated in the question text, so the answer
  is objectively checkable and does not depend on real mod behaviour.
* One prompt per (arm, world) carries all of that world's questions: this mirrors
  the real usage pattern (one cached world view, many questions).
"""
from __future__ import annotations

import json
import re

import numpy as np

from . import generators as G
from .encoders import by_name
from .tools import TOOL_DEFS, components, flood
from .world import AIR, World

ARMS = ["json_sparse", "grid", "grid_packed", "rle_rows_dedup", "rle_flat", "cuboids", "cuboids_paint",
        "cuboids_p3", "hybrid", "dotgrid", "pa_mcmcp_boxes", "pa_mcmcp_slice", "pa_mcpfm_layers+states", "tools"]

NB6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def eval_worlds() -> dict[str, World]:
    out = {"factory": G.industrial(24, 8, 24, seed=4), "village": G.structures(24, 16, 16, seed=3),
           "cave": G.caves(16, 16, 16, seed=11), "hills": G.terrain(16, 16, 16, seed=1),
           "modbase": G.modded(16, 8, 16, seed=6)}
    for k, w in out.items():
        w.name = k
    return out


# --------------------------------------------------------------------------
# ground-truth helpers (operate on the raw array)
# --------------------------------------------------------------------------

def _ids(w: World, pred) -> np.ndarray:
    return np.array([i for i, s in enumerate(w.palette) if pred(s)], dtype=np.uint16)


def _mask(w: World, pred) -> np.ndarray:
    return np.isin(w.blocks, _ids(w, pred))


def _name(s: str) -> str:
    return s.split("[")[0]


def _positions(mask) -> list[tuple[int, int, int]]:
    return [(int(x), int(y), int(z)) for y, z, x in np.argwhere(mask)]


def _q(qs, world, category, qtype, text, answer, atype):
    qs.append({"id": f"{world}-{len(qs) + 1:02d}", "world": world, "category": category, "type": qtype,
               "question": text, "answer": answer, "answer_type": atype})


def _block_at(qs, w, rng, n_rare=3, n_any=1):
    cnt = w.counts()
    flat = w.blocks.ravel()
    p = 1.0 / cnt[flat]
    p /= p.sum()
    picks = list(rng.choice(flat.size, size=n_rare, replace=False, p=p)) + list(rng.choice(flat.size, size=n_any))
    for i in picks:
        y, z, x = np.unravel_index(int(i), w.blocks.shape)
        _q(qs, w.name, "retrieval", "block_at", f"What is the exact block state at x={x}, y={y}, z={z}?",
           w.get(int(x), int(y), int(z)), "state")


def _count(qs, w, block_id: str):
    n = int(_mask(w, lambda s: _name(s) == block_id).sum())
    _q(qs, w.name, "retrieval", "count",
       f"How many blocks with id `{block_id}` (any properties) are in the region?", n, "int")


def _nearest(qs, w, block_id: str, rng, tries=200):
    pos = np.array(_positions(_mask(w, lambda s: _name(s) == block_id)))
    sx, sy, sz = w.size
    for _ in range(tries):
        p = np.array([rng.integers(0, sx), rng.integers(0, sy), rng.integers(0, sz)])
        d = np.abs(pos - p).sum(1)
        order = np.sort(d)
        if d.min() >= 3 and (len(order) == 1 or order[1] > order[0]):
            best = pos[int(np.argmin(d))]
            _q(qs, w.name, "geometric", "nearest",
               f"Which `{block_id}` block is nearest to the position x={p[0]}, y={p[1]}, z={p[2]} by Manhattan "
               f"distance (|dx|+|dy|+|dz|)? Give its position.", [int(v) for v in best], "pos")
            return
    raise RuntimeError(f"no unambiguous nearest question for {block_id} in {w.name}")


def _bbox(qs, w, block_id: str):
    pos = np.array(_positions(_mask(w, lambda s: _name(s) == block_id)))
    lo, hi = pos.min(0), pos.max(0)
    _q(qs, w.name, "geometric", "bbox",
       f"Give the bounding box of all `{block_id}` blocks (any properties) as [xmin,ymin,zmin,xmax,ymax,zmax].",
       [int(v) for v in (*lo, *hi)], "box")


def _column_top(qs, w, x, z):
    col = w.blocks[:, z, x]
    solid = np.flatnonzero(~np.isin(col, _ids(w, lambda s: s == AIR)))
    _q(qs, w.name, "geometric", "column_top",
       f"In the vertical column x={x}, z={z}, what is the y of the highest block that is not `minecraft:air`?",
       int(solid.max()), "int")


def _air_path(qs, w, a, b):
    air = _mask(w, lambda s: s == AIR)
    assert air[a[1], a[2], a[0]] and air[b[1], b[2], b[0]], "endpoints must be air"
    d = flood(air, [a])
    _q(qs, w.name, "topological", "air_path",
       f"Can you get from x={a[0]}, y={a[1]}, z={a[2]} to x={b[0]}, y={b[1]}, z={b[2]} moving only through "
       f"`minecraft:air` blocks, one step at a time between blocks that share a face (no diagonals)? Both "
       f"endpoints are air.", bool(d[b[1], b[2], b[0]] >= 0), "bool")


# --------------------------------------------------------------------------
# per-world question sets
# --------------------------------------------------------------------------

MACHINE_RULE = ("A \"machine\" is any block whose id starts with `gtceu:lv_`, except `gtceu:lv_steam_turbine`, "
                "`gtceu:lv_input_bus`, `gtceu:lv_output_bus` and `gtceu:lv_energy_input_hatch`.")
POWER_RULE = ("A machine is \"powered\" if it shares a face with a `gtceu:tin_cable` block that is linked to the steam "
              "turbine through a chain of face-adjacent `gtceu:tin_cable` blocks whose first cable shares a face with "
              "the turbine. Only tin_cable conducts; fluid pipes do not.")


def is_machine(s: str) -> bool:
    n = _name(s)
    return n.startswith("gtceu:lv_") and n not in ("gtceu:lv_steam_turbine", "gtceu:lv_input_bus",
                                                   "gtceu:lv_output_bus", "gtceu:lv_energy_input_hatch")


def powered_cables(w: World, extra=None) -> np.ndarray:
    cable = _mask(w, lambda s: s == G.CABLE)
    if extra is not None:
        cable = cable.copy()
        cable[extra[1], extra[2], extra[0]] = True
    gen = _positions(_mask(w, lambda s: _name(s) == "gtceu:lv_steam_turbine"))
    return (flood(cable, gen) >= 0) & cable


def unpowered_machines(w: World, extra=None) -> list[tuple[int, int, int]]:
    live = powered_cables(w, extra)
    sx, sy, sz = w.size
    out = []
    for (x, y, z) in _positions(_mask(w, is_machine)):
        if not any(0 <= x + dx < sx and 0 <= y + dy < sy and 0 <= z + dz < sz and live[y + dy, z + dz, x + dx]
                   for dx, dy, dz in NB6):
            out.append((x, y, z))
    return sorted(out)


def factory_questions(w: World) -> list[dict]:
    qs: list[dict] = []
    rng = np.random.default_rng(101)
    m = w.meta
    assert sorted(tuple(mm["pos"]) for mm in m["machines"]) == sorted(_positions(_mask(w, is_machine)))
    _block_at(qs, w, rng)
    _count(qs, w, "gtceu:tin_cable")
    _count(qs, w, "gtceu:cupronickel_coil_block")
    _nearest(qs, w, "gtceu:heat_proof_casing", rng)
    mx, my, mz = m["machines"][7]["pos"]
    _q(qs, w.name, "geometric", "relation",
       f"Which block state is directly west (x-1) of the position x={mx + 1}, y={my}, z={mz}?",
       w.get(mx, my, mz), "state")
    gen = m["generator"]
    un = unpowered_machines(w)
    _q(qs, w.name, "topological", "unpowered",
       f"The steam turbine is at x={gen[0]}, y={gen[1]}, z={gen[2]}. {MACHINE_RULE} {POWER_RULE} "
       f"List the positions of ALL machines that are NOT powered.", [list(p) for p in un], "posset")
    # the unique single-cable repair
    air = _positions(_mask(w, lambda s: s == AIR) & (np.arange(w.size[1])[:, None, None] == 1))
    fixes = [(p, len(un) - len(unpowered_machines(w, p))) for p in air]
    best = max(f[1] for f in fixes)
    winners = [p for p, gain in fixes if gain == best]
    assert len(winners) == 1 and best >= 2, (winners, best)
    _q(qs, w.name, "topological", "cable_gap",
       f"{POWER_RULE} Exactly one air block, if replaced by a single `gtceu:tin_cable`, would make {best} "
       f"currently unpowered machines powered at once. Give that position.", list(winners[0]), "pos")
    _, n = components(_mask(w, lambda s: s == G.CABLE))
    _q(qs, w.name, "topological", "components",
       "Consider only `gtceu:tin_cable` blocks; two cables belong to the same group if they are linked by a chain "
       "of face-adjacent cables. How many separate groups are there?", n, "int")
    mbs = m["multiblocks"]
    corners = ", ".join(f"({b['bbox'][0]},{b['bbox'][1]},{b['bbox'][2]})" for b in mbs)
    intro = (f"There are {len(mbs)} Electric Blast Furnace multiblocks, each a 3x4x3 box (x,y,z sizes) with minimum "
             f"corners {corners}. The first one is built correctly and all of them are meant to be identical. ")
    for d in m["defects"]:
        if d["type"] in ("missing_block", "wrong_block"):
            k = int(d["multiblock"][3:])
            _q(qs, w.name, "structural", "multiblock_defect_pos",
               intro + f"Furnace number {k} has exactly one cell that differs from the correct pattern. Give its position.",
               d["pos"], "pos")
            _q(qs, w.name, "structural", "multiblock_defect_expected",
               intro + f"Furnace number {k} has exactly one wrong cell. Which block state SHOULD be at that cell?",
               d["expected"], "state")
    return qs


def village_questions(w: World) -> list[dict]:
    qs: list[dict] = []
    rng = np.random.default_rng(102)
    _block_at(qs, w, rng)
    _count(qs, w, "minecraft:glass_pane")
    _count(qs, w, "minecraft:oak_fence")
    _column_top(qs, w, 6, 5)
    _column_top(qs, w, 18, 4)
    _bbox(qs, w, "minecraft:stone_bricks")
    _nearest(qs, w, "minecraft:wall_torch", rng)
    ob = w.meta["obstruction"]
    t = w.meta["tunnel"]
    zc = t["z"][0] + 1
    _air_path(qs, w, (0, 2, zc), (w.size[0] - 1, 2, zc))
    _air_path(qs, w, (0, 2, zc), (ob["x"] - 2, 2, zc))
    _q(qs, w.name, "topological", "obstruction",
       f"A mine tunnel 3 wide and 3 high runs along the x axis through y={t['y'][0]}..{t['y'][1]}, "
       f"z={t['z'][0]}..{t['z'][1]}, from x=0 to x={w.size[0] - 1}. At exactly one x its whole 3x3 cross-section is "
       f"filled by a collapse. Which x?", ob["x"], "int")
    door = _positions(_mask(w, lambda s: s.startswith("minecraft:oak_door") and "half=lower" in s))[0]
    _q(qs, w.name, "structural", "door",
       "The house has one door (two `minecraft:oak_door` halves). Give the position of its LOWER half.",
       list(door), "pos")
    return qs


def cave_questions(w: World) -> list[dict]:
    qs: list[dict] = []
    rng = np.random.default_rng(103)
    _block_at(qs, w, rng)
    cnt = {_name(s): 0 for s in w.palette}
    for s, c in zip(w.palette, w.counts()):
        cnt[_name(s)] += int(c)
    ores = sorted((b for b in cnt if b.endswith("_ore") and cnt[b] >= 3), key=lambda b: -cnt[b])
    _count(qs, w, ores[0])
    _count(qs, w, "minecraft:gravel" if cnt.get("minecraft:gravel") else ores[-1])
    _nearest(qs, w, ores[0], rng)
    _nearest(qs, w, ores[1], rng)
    air = _mask(w, lambda s: s == AIR)
    lab, n = components(air)
    sizes = np.bincount(lab.ravel(), minlength=n + 1)
    big = [k for k in np.argsort(-sizes) if k != 0 and sizes[k] >= 4]
    assert len(big) >= 2, f"cave world needs >=2 air pockets, got sizes {sorted(sizes[1:], reverse=True)[:5]}"

    def far_pair(ka, kb):
        A, B = np.argwhere(lab == ka), np.argwhere(lab == kb)
        best = None
        for _ in range(400):
            a, b = A[rng.integers(len(A))], B[rng.integers(len(B))]
            d = int(np.abs(a - b).sum())
            if best is None or d > best[0]:
                best = (d, a, b)
        _, a, b = best
        return (int(a[2]), int(a[0]), int(a[1])), (int(b[2]), int(b[0]), int(b[1]))

    _air_path(qs, w, *far_pair(big[0], big[0]))
    _air_path(qs, w, *far_pair(big[0], big[1]))
    _air_path(qs, w, *far_pair(big[1], big[1]))
    _air_path(qs, w, *far_pair(big[1], big[0]))
    x1, y1, z1, x2, y2, z2 = 4, 4, 4, 9, 8, 9
    _q(qs, w.name, "geometric", "region_count",
       f"How many `minecraft:air` blocks are inside the box x={x1}..{x2}, y={y1}..{y2}, z={z1}..{z2} (inclusive)?",
       int(air[y1:y2 + 1, z1:z2 + 1, x1:x2 + 1].sum()), "int")
    return qs


def hills_questions(w: World) -> list[dict]:
    qs: list[dict] = []
    rng = np.random.default_rng(104)
    _block_at(qs, w, rng)
    _count(qs, w, "minecraft:dirt")
    cnt = {_name(s): int(c) for s, c in zip(w.palette, w.counts())}
    ores = sorted((b for b in cnt if b.endswith("_ore") and cnt[b] >= 2), key=lambda b: -cnt[b])
    _count(qs, w, ores[0])
    for x, z in ((3, 12), (10, 5), (14, 14)):
        _column_top(qs, w, x, z)
    _nearest(qs, w, ores[0], rng)
    _bbox(qs, w, "minecraft:water" if cnt.get("minecraft:water") else "minecraft:sand")
    return qs


def modbase_questions(w: World) -> list[dict]:
    qs: list[dict] = []
    rng = np.random.default_rng(105)
    _block_at(qs, w, rng, n_rare=4, n_any=1)
    cnt: dict[str, int] = {}
    for s, c in zip(w.palette, w.counts()):
        cnt[_name(s)] = cnt.get(_name(s), 0) + int(c)
    stairs = sorted((b for b in cnt if b.endswith("_stairs")), key=lambda b: -cnt[b])
    pipes = sorted((b for b in cnt if b.endswith("_pipe")), key=lambda b: -cnt[b])
    _count(qs, w, stairs[0])
    _count(qs, w, pipes[0])
    active = int(_mask(w, lambda s: _name(s).endswith("_machine") and "active=true" in s).sum())
    _q(qs, w.name, "structural", "property_count",
       "How many blocks whose id ends with `_machine` have the property `active=true`?", active, "int")
    _nearest(qs, w, pipes[0], rng)
    return qs


BUILDERS = {"factory": factory_questions, "village": village_questions, "cave": cave_questions,
            "hills": hills_questions, "modbase": modbase_questions}


def all_questions(worlds: dict[str, World] | None = None) -> list[dict]:
    worlds = worlds or eval_worlds()
    return [q for name, w in worlds.items() for q in BUILDERS[name](w)]


# --------------------------------------------------------------------------
# prompts
# --------------------------------------------------------------------------

ANSWER_FORMAT = """Answer every question. Finish your reply with a block of exactly this form, one line per question id:

ANSWERS
<id>: <value>

where <value> is JSON: a block state as a string ("minecraft:stone" or "minecraft:oak_stairs[facing=north,...]", full
state exactly as it appears in the data), an integer, true/false, a position as [x,y,z], a list of positions as
[[x,y,z],...] (empty list [] if none), or a box as [xmin,ymin,zmin,xmax,ymax,zmax]. All positions are world
coordinates. If you cannot determine an answer, still give your best single guess."""

INTRO = ("Below is a complete, exact description of a small Minecraft region of size {sx}x{sy}x{sz} (x east, y up, "
         "z south) whose minimum corner is world position (0,0,0), so x ranges 0..{mx}, y 0..{my}, z 0..{mz}.")


def question_block(qs: list[dict]) -> str:
    return "\n".join(f"{q['id']}: {q['question']}" for q in qs)


def build_prompt(arm: str, w: World, qs: list[dict], tool_usage: str | None = None) -> dict:
    """Returns {'prompt', 'primer', 'data'}; for arm == 'tools' data is empty and
    `tool_usage` explains how to call the tools in the harness at hand."""
    sx, sy, sz = w.size
    intro = INTRO.format(sx=sx, sy=sy, sz=sz, mx=sx - 1, my=sy - 1, mz=sz - 1)
    if arm == "tools":
        primer = ("You do NOT get the region's contents directly. Use the query tools to inspect it; they run exact "
                  "computations on the real data. " + (tool_usage or ""))
        data = ""
        body = (intro.replace("Below is a complete, exact description of", "You are answering questions about")
                + "\n\n" + primer)
    else:
        enc = by_name(arm)
        primer, data = enc.primer, enc.encode(w)
        body = (intro + " Work only from this data; do not write or run code, and do not use any tools.\n\n"
                "## How to read the data\n" + primer + "\n\n## Data\n" + data)
    prompt = body + "\n\n## Questions\n" + question_block(qs) + "\n\n## Answer format\n" + ANSWER_FORMAT + "\n"
    return {"prompt": prompt, "primer": primer, "data": data}


# --------------------------------------------------------------------------
# grading
# --------------------------------------------------------------------------

_LINE = re.compile(r"^\W*([a-z]+-\d\d)\W*[:=]\s*(.+?)\s*$")


def parse_answers(text: str) -> dict[str, object]:
    """Last occurrence of each `<id>: <json>` line wins."""
    out: dict[str, object] = {}
    for ln in text.splitlines():
        m = _LINE.match(ln.strip().strip("`*"))
        if not m:
            continue
        raw = m.group(2).strip().strip("`")
        try:
            out[m.group(1)] = json.loads(raw)
        except json.JSONDecodeError:
            out[m.group(1)] = raw.strip("\"'")
    return out


def grade(q: dict, got) -> bool:
    exp, t = q["answer"], q["answer_type"]
    try:
        if got is None:
            return False
        if t == "state":
            return isinstance(got, str) and got.strip().strip("`\"'") == exp
        if t == "int":
            return not isinstance(got, bool) and int(got) == exp
        if t == "bool":
            if isinstance(got, str):
                got = {"true": True, "yes": True, "false": False, "no": False}[got.lower()]
            return bool(got) is exp
        if t in ("pos", "box"):
            return [int(v) for v in got] == list(exp)
        if t == "posset":
            return sorted(tuple(int(v) for v in p) for p in got) == sorted(tuple(p) for p in exp)
    except (TypeError, ValueError, KeyError):
        return False
    raise KeyError(t)


def tool_defs() -> list[dict]:
    return TOOL_DEFS
