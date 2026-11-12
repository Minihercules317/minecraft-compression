"""Deterministic synthetic Minecraft-like worlds.

Every generator takes (sx, sy, sz, seed) and returns a World whose palette is
compacted and frequency-ordered. Generation rules are documented in each
docstring; block ids for modded content are *illustrative* (GregTech/Create-like
names), not guaranteed to match any real registry.

Worlds:  terrain, caves, structures, industrial, entropy, modded
"""
from __future__ import annotations

import itertools

import numpy as np

from .world import AIR, Builder, World

SIZES = {"S": (16, 16, 16), "M": (32, 32, 32), "L": (64, 64, 64), "XL": (128, 64, 128)}

# --------------------------------------------------------------------------
# noise helpers (numpy only)
# --------------------------------------------------------------------------

def _smooth(rng, shape, cell: float) -> np.ndarray:
    """Value noise in [0,1]: random lattice with spacing ``cell``, smoothstep-
    interpolated separably along each axis."""
    a = rng.random([int(s / cell) + 2 for s in shape])
    for ax, s in enumerate(shape):
        pos = np.arange(s) / cell
        i0 = pos.astype(int)
        f = pos - i0
        f = f * f * (3 - 2 * f)
        shp = [1] * a.ndim
        shp[ax] = s
        f = f.reshape(shp)
        a = np.take(a, i0, axis=ax) * (1 - f) + np.take(a, i0 + 1, axis=ax) * f
    return a


def _fractal(rng, shape, cell: float, octaves: int = 3) -> np.ndarray:
    tot, wsum, w = 0.0, 0.0, 1.0
    for _ in range(octaves):
        tot = tot + w * _smooth(rng, shape, max(cell, 1.5))
        wsum += w
        w *= 0.5
        cell /= 2
    return tot / wsum


def _veins(rng, b: Builder, hosts: dict[str, str], n: int, ymax_frac: float, length=(2, 7)):
    """Random-walk ore veins. ``hosts`` maps host block -> ore block; only host
    cells are replaced. Vein seeds are uniform in x,z and in y < ymax_frac*sy."""
    for _ in range(n):
        x, y, z = (int(rng.integers(0, b.sx)), int(rng.integers(1, max(2, int(b.sy * ymax_frac)))),
                   int(rng.integers(0, b.sz)))
        for _ in range(int(rng.integers(*length))):
            if b.inside(x, y, z):
                cur = b.get(x, y, z)
                if cur in hosts:
                    b.set(x, y, z, hosts[cur])
            ax = int(rng.integers(0, 3))
            d = int(rng.choice([-1, 1]))
            x, y, z = x + d * (ax == 0), y + d * (ax == 1), z + d * (ax == 2)


# --------------------------------------------------------------------------
# terrain
# --------------------------------------------------------------------------

def terrain(sx, sy, sz, seed=1) -> World:
    """Overworld surface slice.

    * heightmap = 0.55*sy + fractal value noise (cell 24, 3 octaves) * 0.28*sy
    * y=0 bedrock; deepslate below a noisy boundary near 0.18*sy; stone up to
      h-4; 3 dirt; top block grass (or sand if at/below sea level 0.5*sy)
    * water[level=0] fills air up to sea level
    * ore veins (coal/iron/copper high, gold/redstone/diamond low), volume/400 seeds
    * oak trees (log column + leaves with correct ``distance`` states) on ~1.2% of
      grass columns; short_grass/dandelion/poppy scatter on 8% of grass columns
    """
    rng = np.random.default_rng(seed)
    b = Builder(f"terrain", sx, sy, sz)
    sea = int(sy * 0.5)
    h = (0.55 * sy + (_fractal(rng, (sz, sx), 24) - 0.5) * 2 * 0.28 * sy).astype(int)
    h = np.clip(h, 3, sy - 2)
    deep = (0.18 * sy + (_smooth(rng, (sz, sx), 6) - 0.5) * 3).astype(int)
    ys = np.arange(sy)[:, None, None]
    blk = b.w.blocks
    P = b.pid
    stone, deepslate = P("minecraft:stone"), P("minecraft:deepslate[axis=y]")
    blk[:] = P(AIR)
    solid = ys < h[None]
    blk[solid] = stone
    blk[solid & (ys < deep[None])] = deepslate
    dirt_zone = solid & (ys >= h[None] - 4)
    blk[dirt_zone] = P("minecraft:dirt")
    top = ys == h[None] - 1
    beach = (h <= sea + 1)[None]
    blk[top & ~beach] = P("minecraft:grass_block[snowy=false]")
    blk[dirt_zone & beach] = P("minecraft:sand")
    blk[(~solid) & (ys < sea)] = P("minecraft:water[level=0]")
    blk[0] = P("minecraft:bedrock")
    n = max(2, sx * sy * sz // 400)
    for ore, frac, share in [("coal_ore", 0.9, 0.3), ("iron_ore", 0.7, 0.25), ("copper_ore", 0.8, 0.15),
                             ("gold_ore", 0.35, 0.1), ("redstone_ore[lit=false]", 0.25, 0.1),
                             ("diamond_ore", 0.2, 0.1)]:
        _veins(rng, b, {"minecraft:stone": f"minecraft:{ore}",
                        "minecraft:deepslate[axis=y]": f"minecraft:deepslate_{ore}"},
               max(1, int(n * share)), frac)
    grass = "minecraft:grass_block[snowy=false]"
    trees = []
    for z in range(sz):
        for x in range(sx):
            y = int(h[z, x])
            if y >= sy or b.get(x, y - 1, z) != grass:
                continue
            r = rng.random()
            if r < 0.012 and 2 <= x < sx - 2 and 2 <= z < sz - 2 and y + 6 < sy:
                trees.append((x, y, z))
            elif r < 0.07:
                b.set(x, y, z, "minecraft:short_grass")
            elif r < 0.08:
                b.set(x, y, z, "minecraft:dandelion")
            elif r < 0.09:
                b.set(x, y, z, "minecraft:poppy")
    for (x, y, z) in trees:
        for dy in range(2, 6):
            rad = 2 if dy < 4 else 1
            for dz in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    dist = abs(dx) + abs(dz) + (dy - 3 if dy > 3 else 0)
                    if (dx or dz or dy == 5) and dist <= 4 and b.inside(x + dx, y + dy, z + dz) \
                            and b.get(x + dx, y + dy, z + dz) == AIR:
                        b.set(x + dx, y + dy, z + dz,
                              f"minecraft:oak_leaves[distance={max(1, dist)},persistent=false,waterlogged=false]")
        for dy in range(0, 5):
            b.set(x, y + dy, z, "minecraft:oak_log[axis=y]")
    return b.done(kind="terrain", sea_level=sea)


# --------------------------------------------------------------------------
# caves
# --------------------------------------------------------------------------

def caves(sx, sy, sz, seed=2) -> World:
    """Fully underground volume.

    * host rock: stone above / deepslate below a noisy boundary at 0.45*sy
    * blobs (3D value-noise thresholds, cell 7): andesite, granite, diorite in
      stone; tuff in deepslate; gravel and dirt pockets
    * caves = cells where |fractal3d(cell 12) - 0.5| < 0.04  (thin winding sheets)
      OR fractal3d(cell 10) > 0.70 (caverns)
    * cave cells below 0.12*sy become lava[level=0]; a second low band water
    * ore veins as in terrain (hosts: stone/deepslate only), volume/250 seeds
    * pointed dripstone tips under 3% of cave ceilings, moss on 4% of cave floors
    """
    rng = np.random.default_rng(seed)
    b = Builder("caves", sx, sy, sz)
    shape = (sy, sz, sx)
    blk = b.w.blocks
    P = b.pid
    ys = np.arange(sy)[:, None, None]
    stone, deep = P("minecraft:stone"), P("minecraft:deepslate[axis=y]")
    boundary = 0.45 * sy + (_smooth(rng, (sz, sx), 5) - 0.5) * 4
    blk[:] = stone
    blk[ys < boundary[None]] = deep
    for name, host, thr in [("minecraft:andesite", stone, 0.72), ("minecraft:granite", stone, 0.74),
                            ("minecraft:diorite", stone, 0.75), ("minecraft:tuff", deep, 0.70),
                            ("minecraft:gravel", None, 0.80), ("minecraft:dirt", stone, 0.80)]:
        n = _smooth(rng, shape, 7)
        m = n > thr
        if host is not None:
            m &= blk == host
        blk[m] = P(name)
    c1 = _fractal(rng, shape, 12)
    c2 = _fractal(rng, shape, 10)
    cave = (np.abs(c1 - 0.5) < 0.04) | (c2 > 0.70)
    blk[cave] = P(AIR)
    blk[cave & (ys < 0.12 * sy)] = P("minecraft:lava[level=0]")
    blk[cave & (ys >= 0.12 * sy) & (ys < 0.2 * sy) & (c2 > 0.70)] = P("minecraft:water[level=0]")
    n = max(2, sx * sy * sz // 250)
    for ore, frac, share in [("coal_ore", 1.0, 0.25), ("iron_ore", 0.9, 0.25), ("copper_ore", 1.0, 0.15),
                             ("gold_ore", 0.5, 0.1), ("redstone_ore[lit=false]", 0.4, 0.1),
                             ("lapis_ore", 0.5, 0.05), ("diamond_ore", 0.3, 0.1)]:
        _veins(rng, b, {"minecraft:stone": f"minecraft:{ore}",
                        "minecraft:deepslate[axis=y]": f"minecraft:deepslate_{ore}"},
               max(1, int(n * share)), frac)
    air = P(AIR)
    is_air = blk == air
    ceil = np.zeros_like(is_air)
    ceil[:-1] = is_air[:-1] & ~is_air[1:] & (blk[1:] != P("minecraft:lava[level=0]"))
    floor = np.zeros_like(is_air)
    floor[1:] = is_air[1:] & ~is_air[:-1]
    r = rng.random(shape)
    blk[ceil & (r < 0.03)] = P("minecraft:pointed_dripstone[thickness=tip,vertical_direction=down,waterlogged=false]")
    below = np.zeros_like(is_air)
    below[:-1] = floor[1:] & (r[1:] > 0.96)
    blk[below & (blk != air)] = P("minecraft:moss_block")
    return b.done(kind="caves")


# --------------------------------------------------------------------------
# structures
# --------------------------------------------------------------------------

def structures(sx, sy, sz, seed=3) -> World:
    """Flat build plot with player-style constructions.

    Ground: stone up to g-3, 2 dirt, grass at y=g where g = max(4, sy//4).
    * House 9x7 footprint at (2..10, g.., 2..8): oak-plank floor, stone-brick walls
      with oak-log corners, glass-pane windows, oak door (two halves), stair gable
      roof with facing states, furniture (crafting table, furnace, chest, torch).
    * Mine tunnel at y=1..3 running +x through z=11..13 (when sz>=16): rails on
      the floor, fence supports every 4 blocks, wall torches every 6, and ONE
      gravel collapse fully blocking it (recorded in meta['obstruction']).
    * If sx,sz >= 32: perimeter cobblestone wall with alternating crenellations,
      round tower (radius 3) with ladder, 15% mossy cobblestone; a second house.
    * If >= 64: a 4x3 grid of identical small huts (template repetition).
    """
    rng = np.random.default_rng(seed)
    b = Builder("structures", sx, sy, sz)
    g = max(4, sy // 4)
    b.fill(0, 0, 0, sx - 1, g - 3, sz - 1, "minecraft:stone")
    b.fill(0, g - 2, 0, sx - 1, g - 1, sz - 1, "minecraft:dirt")
    b.fill(0, g, 0, sx - 1, g, sz - 1, "minecraft:grass_block[snowy=false]")
    meta: dict = {"ground_y": g, "structures": []}

    def pane(ew: bool) -> str:
        e = "true" if ew else "false"
        n = "false" if ew else "true"
        return f"minecraft:glass_pane[east={e},north={n},south={n},waterlogged=false,west={e}]"

    def house(x0, z0, w=9, d=7, hgt=4, label="house"):
        x1, z1 = x0 + w - 1, z0 + d - 1
        y0 = g + 1
        b.fill(x0, g, z0, x1, g, z1, "minecraft:oak_planks")
        b.hollow(x0, y0 - 1, z0, x1, y0 + hgt, z1, "minecraft:stone_bricks")
        b.fill(x0 + 1, g, z0 + 1, x1 - 1, g, z1 - 1, "minecraft:oak_planks")
        b.fill(x0 + 1, y0 + hgt, z0 + 1, x1 - 1, y0 + hgt, z1 - 1, AIR)   # open to roof
        for cx, cz in [(x0, z0), (x1, z0), (x0, z1), (x1, z1)]:
            b.fill(cx, y0, cz, cx, y0 + hgt - 1, cz, "minecraft:oak_log[axis=y]")
        for x in range(x0 + 2, x1 - 1, 2):                       # windows on z faces
            b.set(x, y0 + 1, z0, pane(True))
            b.set(x, y0 + 1, z1, pane(True))
        for z in range(z0 + 2, z1 - 1, 2):                       # windows on x faces
            b.set(x1, y0 + 1, z, pane(False))
        dz = z0 + d // 2
        b.set(x0, y0, dz, "minecraft:oak_door[facing=east,half=lower,hinge=left,open=false,powered=false]")
        b.set(x0, y0 + 1, dz, "minecraft:oak_door[facing=east,half=upper,hinge=left,open=false,powered=false]")
        # gable roof: stairs rising from both z edges to a plank ridge
        ry = y0 + hgt
        for i in range((d + 1) // 2 + 1):
            za, zb = z0 - 1 + i, z1 + 1 - i
            if za > zb:
                break
            if za == zb:
                b.fill(x0 - 1, ry + i, za, x1 + 1, ry + i, za, "minecraft:oak_planks")
                break
            b.fill(x0 - 1, ry + i, za, x1 + 1, ry + i, za,
                   "minecraft:oak_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]")
            b.fill(x0 - 1, ry + i, zb, x1 + 1, ry + i, zb,
                   "minecraft:oak_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
            if i > 0:                                             # gable end walls
                b.fill(x0, ry + i - 1, za, x0, ry + i - 1, zb, "minecraft:stone_bricks")
                b.fill(x1, ry + i - 1, za, x1, ry + i - 1, zb, "minecraft:stone_bricks")
        b.set(x1 - 1, y0, z0 + 1, "minecraft:crafting_table")
        b.set(x1 - 1, y0, z0 + 2, "minecraft:furnace[facing=west,lit=false]")
        b.set(x1 - 1, y0, z1 - 1, "minecraft:chest[facing=west,type=single,waterlogged=false]")
        b.set(x0 + 1, y0 + 2, z1 - 1, "minecraft:wall_torch[facing=north]")
        meta["structures"].append({"label": label, "kind": "house",
                                   "bbox": [x0 - 1, g, z0 - 1, x1 + 1, ry + (d + 1) // 2, z1 + 1]})

    house(2, 2)

    if sz >= 16:                                                  # mine tunnel
        tz = 11
        b.fill(0, 1, tz, sx - 1, 3, tz + 2, AIR)
        b.fill(0, 1, tz + 1, sx - 1, 1, tz + 1, "minecraft:rail[shape=east_west,waterlogged=false]")
        for x in range(1, sx, 4):
            for z in (tz, tz + 2):
                b.fill(x, 1, z, x, 2, z, "minecraft:oak_fence[east=false,north=false,south=false,waterlogged=false,west=false]")
            b.fill(x, 3, tz, x, 3, tz + 2, "minecraft:oak_planks")
        for x in range(3, sx, 6):
            b.set(x, 2, tz, "minecraft:wall_torch[facing=south]")
        cx = int(sx * 0.62)
        b.fill(cx, 1, tz, cx, 3, tz + 2, "minecraft:gravel")
        meta["tunnel"] = {"y": [1, 3], "z": [tz, tz + 2], "x": [0, sx - 1]}
        meta["obstruction"] = {"block": "minecraft:gravel", "x": cx, "y": [1, 3], "z": [tz, tz + 2]}

    if sx >= 32 and sz >= 32:
        # perimeter wall
        for (xa, za, xb, zb) in [(0, 0, sx - 1, 0), (0, sz - 1, sx - 1, sz - 1),
                                 (0, 0, 0, sz - 1), (sx - 1, 0, sx - 1, sz - 1)]:
            b.fill(xa, g + 1, za, xb, g + 3, zb, "minecraft:cobblestone")
            for i, (x, z) in enumerate(itertools.product(range(xa, xb + 1), range(za, zb + 1))):
                if (x + z) % 2 == 0:
                    b.set(x, g + 4, z, "minecraft:cobblestone")
        # round tower
        tx, tzc, th = sx - 8, 7, min(12, sy - g - 4)
        for y in range(g + 1, g + 1 + th):
            for dz in range(-3, 4):
                for dx in range(-3, 4):
                    r2 = dx * dx + dz * dz
                    if 5 <= r2 <= 10:
                        b.set(tx + dx, y, tzc + dz,
                              "minecraft:mossy_cobblestone" if rng.random() < 0.15 else "minecraft:cobblestone")
                    elif r2 < 5:
                        b.set(tx + dx, y, tzc + dz, AIR)
            b.set(tx, y, tzc - 1, "minecraft:ladder[facing=south,waterlogged=false]")
        meta["structures"].append({"label": "tower", "kind": "tower",
                                   "bbox": [tx - 3, g + 1, tzc - 3, tx + 3, g + th, tzc + 3]})
        house(14, 18, w=7, d=7, hgt=3, label="house2")

    if sx >= 64 and sz >= 64:
        for i in range(4):
            for j in range(3):
                x0, z0 = 6 + i * 9, 34 + j * 9
                b.hollow(x0, g, z0, x0 + 4, g + 4, z0 + 4, "minecraft:spruce_planks")
                b.set(x0 + 2, g + 1, z0, AIR)
                b.set(x0 + 2, g + 2, z0, AIR)
                b.set(x0 + 4, g + 2, z0 + 2, "minecraft:glass")
                b.set(x0 + 2, g + 1, z0 + 3, "minecraft:barrel[facing=up,open=false]")
        meta["structures"].append({"label": "hut_grid", "kind": "template_grid", "count": 12})
    return b.done(kind="structures", **meta)


# --------------------------------------------------------------------------
# industrial (modded factory with planted defects)
# --------------------------------------------------------------------------

CABLE = "gtceu:tin_cable"
FLUID_PIPE = "gtceu:bronze_fluid_pipe"
GENERATOR = "gtceu:lv_steam_turbine[facing=east]"
CASING = "gtceu:heat_proof_casing"
COIL = "gtceu:cupronickel_coil_block"
WRONG_COIL = "gtceu:kanthal_coil_block"
MACHINE_KINDS = ["lv_macerator", "lv_electric_furnace", "lv_compressor", "lv_wiremill",
                 "lv_bender", "lv_assembler", "lv_centrifuge", "lv_electrolyzer",
                 "lv_chemical_reactor", "lv_ore_washer", "lv_lathe", "lv_extruder"]


def _ebf(b: Builder, x0, y0, z0):
    """3x4x3 Electric-Blast-Furnace-like multiblock, front face at z0 (facing north).
    Returns (cells, hatch) where cells maps (x,y,z)->expected state, hatch = energy hatch pos."""
    exp = {}
    for dx in range(3):
        for dz in range(3):
            exp[(x0 + dx, y0, z0 + dz)] = CASING
            exp[(x0 + dx, y0 + 3, z0 + dz)] = CASING
            for dy in (1, 2):
                exp[(x0 + dx, y0 + dy, z0 + dz)] = AIR if (dx == 1 and dz == 1) else COIL
    exp[(x0 + 1, y0, z0)] = "gtceu:electric_blast_furnace[facing=north]"
    exp[(x0, y0, z0)] = "gtceu:lv_input_bus[facing=north]"
    exp[(x0 + 2, y0, z0)] = "gtceu:lv_output_bus[facing=north]"
    exp[(x0 + 1, y0, z0 + 2)] = "gtceu:lv_energy_input_hatch[facing=south]"
    exp[(x0 + 1, y0 + 3, z0 + 1)] = "gtceu:muffler_hatch[facing=up]"
    for (x, y, z), s in exp.items():
        b.set(x, y, z, s)
    return exp, (x0 + 1, y0, z0 + 2)


def industrial(sx, sy, sz, seed=4) -> World:
    """Factory floor with one LV power network, a fluid line, and multiblocks.

    Layout (local coords, y=0 floor of smooth_stone):
    * generator at (1,1,2); cable trunk along +x at (2..sx-3, 1, 2)
    * every 5th x from x=4: a cable branch along +z from z=3 to z=bz_end;
      machines sit beside the branch at (bx-1 or bx+1, 1, z) every 2nd z
    * a bronze fluid pipe line at y=1 along x at z=bz_end+2 with drums at both
      ends (a decoy conduit network: it is NOT electrically conductive)
    * EBF multiblocks (3x4x3) in the back strip; a cable spur runs behind their
      energy hatches and joins the generator via a riser along x=0
    Planted defects (all recorded in meta['defects']):
      cable_gap      - one branch cable cell replaced with air -> machines past it lose power
      detached       - one machine placed one cell too far from its branch (air gap)
      decoy_contact  - one machine touching only the fluid pipe, no cable
      missing_block  - the 2nd EBF has one coil cell left as air
      wrong_block    - (>=3 EBFs) the 3rd EBF has one kanthal coil among cupronickel
    """
    rng = np.random.default_rng(seed)
    b = Builder("industrial", sx, sy, sz)
    b.fill(0, 0, 0, sx - 1, 0, sz - 1, "minecraft:smooth_stone")
    y = 1
    back = 6 if sy >= 6 and sz >= 16 else 0           # depth reserved for multiblocks
    bz_end = sz - back - 4
    b.set(1, y, 2, GENERATOR)
    b.fill(2, y, 2, sx - 3, y, 2, CABLE)
    machines, defects = [], []
    branches = list(range(4, sx - 2, 5))
    k = 0
    gap_branch = (branches[len(branches) // 2] if len(branches) >= 3 else branches[0]) if branches else None
    detach_branch = (branches[-2] if len(branches) >= 3 else branches[-1]) if len(branches) > 1 else None
    for bx in branches:
        b.fill(bx, y, 3, bx, y, bz_end, CABLE)
        slot = 0
        for z in range(4, bz_end + 1, 2):
            side = -1 if slot % 2 == 0 else 1
            facing = "east" if side == -1 else "west"
            kind = MACHINE_KINDS[k % len(MACHINE_KINDS)]
            mx = bx + side
            is_detached = (bx == detach_branch and slot == 1 and mx + side < sx - 1)
            if is_detached:
                mx += side
            state = f"gtceu:{kind}[facing={facing}]"
            b.set(mx, y, z, state)
            mid = f"M{k + 1}"
            machines.append({"id": mid, "state": state, "pos": [mx, y, z]})
            if is_detached:
                defects.append({"type": "detached", "machine": mid, "pos": [mx, y, z],
                                "note": "air gap between machine and branch cable"})
            slot += 1
            k += 1
    # cable gap: an odd z (no machine beside it) strictly between the first and last machine
    gap_zs = [z for z in range(5, bz_end) if z % 2 == 1]
    if gap_branch is not None and gap_zs:
        gz = gap_zs[len(gap_zs) // 2]
        b.set(gap_branch, y, gz, AIR)
        defects.append({"type": "cable_gap", "pos": [gap_branch, y, gz], "expected": CABLE})
    # decoy fluid line
    fz = bz_end + 2
    if fz < sz - back:
        b.fill(2, y, fz, sx - 3, y, fz, FLUID_PIPE)
        b.set(1, y, fz, "gtceu:bronze_drum")
        b.set(sx - 2, y, fz, "gtceu:bronze_drum")
        # decoy machine: touches the pipe only (branch cables stop at bz_end, 2 short)
        dx_ = branches[0] + 2 if branches else 3
        state = "gtceu:lv_fluid_solidifier[facing=north]"
        b.set(dx_, y, fz - 1, state)
        mid = f"M{k + 1}"
        k += 1
        machines.append({"id": mid, "state": state, "pos": [dx_, y, fz - 1]})
        defects.append({"type": "decoy_contact", "machine": mid, "pos": [dx_, y, fz - 1],
                        "note": "adjacent to a fluid pipe but to no cable"})
    # multiblocks in the back strip
    multiblocks = []
    if back:
        z0 = sz - 5                                # occupies z0..z0+2, spur cable at z0+3
        n_mb = max(1, min(4, (sx - 3) // 6))
        xs = [2 + i * 6 for i in range(n_mb)]
        b.fill(0, y, z0 + 3, xs[-1] + 2, y, z0 + 3, CABLE)       # spur behind the energy hatches
        b.fill(0, y, 2, 0, y, z0 + 3, CABLE)                     # west riser; (0,1,2) touches the generator
        for i, x0 in enumerate(xs):
            if not (y + 3 < sy):
                break
            exp, hatch = _ebf(b, x0, y, z0)
            mb = {"id": f"EBF{i + 1}", "bbox": [x0, y, z0, x0 + 2, y + 3, z0 + 2],
                  "controller": [x0 + 1, y, z0], "energy_hatch": list(hatch), "valid": True}
            if i == 1:
                p = (x0 + 2, y + 2, z0 + 1)
                b.set(*p, AIR)
                mb["valid"] = False
                defects.append({"type": "missing_block", "multiblock": mb["id"], "pos": list(p),
                                "expected": COIL, "found": AIR})
            if i == 2:
                p = (x0, y + 1, z0 + 2)
                b.set(*p, WRONG_COIL)
                mb["valid"] = False
                defects.append({"type": "wrong_block", "multiblock": mb["id"], "pos": list(p),
                                "expected": COIL, "found": WRONG_COIL})
            multiblocks.append(mb)
    # hall shell for larger worlds
    if sx >= 32 and sy >= 10:
        wall = "minecraft:light_gray_concrete"
        top = min(sy - 1, 8)
        for (xa, za, xb, zb) in [(0, 0, sx - 1, 0), (sx - 1, 0, sx - 1, sz - 1), (0, sz - 1, sx - 1, sz - 1)]:
            for yy in range(1, top + 1):
                for xx in range(xa, xb + 1):
                    for zz in range(za, zb + 1):
                        if b.get(xx, yy, zz) == AIR:
                            b.set(xx, yy, zz, "minecraft:glass" if yy in (3, 4) and (xx + zz) % 4 else wall)
        for xx in range(0, sx):
            for zz in range(0, sz):
                b.set(xx, top + 1 if top + 1 < sy else top, zz,
                      "minecraft:iron_bars[east=true,north=true,south=true,waterlogged=false,west=true]"
                      if (xx % 8 == 4 and zz % 8 == 4) else "minecraft:smooth_stone_slab[type=bottom,waterlogged=false]")
    return b.done(kind="industrial", machines=machines, defects=defects, multiblocks=multiblocks,
                  generator=[1, y, 2], cable=CABLE, fluid_pipe=FLUID_PIPE)


# --------------------------------------------------------------------------
# high entropy
# --------------------------------------------------------------------------

ENTROPY_BLOCKS = [f"minecraft:{n}" for n in
                  ["stone", "dirt", "cobblestone", "oak_planks", "sand", "gravel", "gold_ore", "iron_ore",
                   "coal_ore", "oak_log[axis=y]", "glass", "lapis_block", "sandstone", "white_wool",
                   "bricks", "bookshelf", "obsidian", "diamond_block", "ice", "clay", "netherrack",
                   "glowstone", "stone_bricks", "air"]]


def entropy(sx, sy, sz, seed=5, k: int = 24) -> World:
    """Every cell drawn i.i.d. uniformly from ``k`` (<=24) vanilla blocks.
    Shannon entropy = log2(k) bits/block (4.58 for k=24): incompressible beyond that."""
    rng = np.random.default_rng(seed)
    w = World("entropy", rng.integers(0, k, size=(sy, sz, sx), dtype=np.uint16), ENTROPY_BLOCKS[:k])
    w = w.compacted()
    w.meta.update(kind="entropy", k=k)
    return w


# --------------------------------------------------------------------------
# heavily modded
# --------------------------------------------------------------------------

_MODS = ["create", "mekanism", "thermal", "ae2", "immersiveengineering", "botania", "chisel",
         "quark", "biomesoplenty", "tconstruct", "enderio", "industrialforegoing", "pneumaticcraft",
         "powah", "refinedstorage", "farmersdelight", "supplementaries", "decorative_blocks",
         "twilightforest", "ars_nouveau", "bloodmagic", "draconicevolution", "extendedcrafting",
         "integrateddynamics", "mysticalagriculture", "occultism", "rftoolsbase", "xnet",
         "storagedrawers", "ironchests", "computercraft", "byg", "astralsorcery", "forestry",
         "railcraft", "galacticraft", "projectred", "bigreactors", "modularrouters", "malum"]
_MATERIALS = ["andesite", "brass", "copper", "zinc", "steel", "osmium", "tin", "lead", "silver", "nickel",
              "invar", "electrum", "bronze", "constantan", "signalum", "lumium", "enderium", "marble",
              "limestone", "basalt", "slate", "jasper", "shale", "certus", "fluix", "livingrock",
              "livingwood", "dreamwood", "manasteel", "terrasteel", "elementium", "treated_wood",
              "hempcrete", "concrete", "sky_stone", "dark_steel", "soularium", "pulsating", "vibrant", "redstone_alloy"]
_FORMS = {
    "block": [""],
    "bricks": [""],
    "tiles": [""],
    "casing": [""],
    "pillar": [f"[axis={a}]" for a in "xyz"],
    "slab": [f"[type={t},waterlogged={w}]" for t in ("bottom", "top", "double") for w in ("false", "true")],
    "stairs": [f"[facing={f},half={h},shape={s},waterlogged=false]"
               for f in ("north", "south", "east", "west") for h in ("bottom", "top")
               for s in ("straight", "inner_left", "inner_right", "outer_left", "outer_right")],
    "machine": [f"[active={a},facing={f}]" for a in ("false", "true") for f in ("north", "south", "east", "west")],
    "pipe": [f"[down={d},east={e},north={n},south={s},up={u},west={w}]"
             for d in ("false", "true") for e in ("false", "true") for n in ("false", "true")
             for s in ("false", "true") for u in ("false", "true") for w in ("false", "true")],
    "lamp": [f"[lit={l}]" for l in ("false", "true")],
}


def modded(sx, sy, sz, seed=6) -> World:
    """Kitchen-sink modpack base: a grid of 8x8 themed plots.

    Synthetic registry = 40 mods x 40 materials x 10 forms; forms carry realistic
    property schemas (stairs 40 states, pipes 64 connection states, machines 8...).
    Each plot draws one mod and 3 materials (seeded) and builds:
      floor   - 2-material checker of `tiles`/`block` (y=0), slab trim (random type)
      walls   - `bricks` ring 3 high with `pillar[axis=y]` corners, `lamp` every 3rd cell
      roof    - `stairs` ring with correct facing; random `shape` on corners
      inside  - 3-6 `machine`s with random facing/active, joined by `pipe`s whose
                six connection booleans are computed from actual neighbours
      upper   - (sy>=16) a second storey of `casing` with pillars at random axis
    Result: hundreds to thousands of distinct block states, palette-dominated.
    """
    rng = np.random.default_rng(seed)
    b = Builder("modded", sx, sy, sz)

    def st(mod, mat, form, variant=None):
        vs = _FORMS[form]
        v = vs[int(rng.integers(0, len(vs)))] if variant is None else variant
        return f"{mod}:{mat}_{form}{v}"

    for pz in range(0, sz, 8):
        for px in range(0, sx, 8):
            mod = _MODS[int(rng.integers(0, len(_MODS)))]
            mats = [_MATERIALS[int(i)] for i in rng.choice(len(_MATERIALS), 3, replace=False)]
            x1, z1 = min(px + 7, sx - 1), min(pz + 7, sz - 1)
            for z in range(pz, z1 + 1):
                for x in range(px, x1 + 1):
                    edge = x in (px, x1) or z in (pz, z1)
                    if edge:
                        b.set(x, 0, z, st(mod, mats[2], "slab", "[type=double,waterlogged=false]"))
                    else:
                        b.set(x, 0, z, st(mod, mats[(x + z) % 2], "tiles" if (x + z) % 2 else "block", ""))
            # walls + lamps + pillars
            wx0, wz0, wx1, wz1 = px + 1, pz + 1, x1 - 1, z1 - 1
            top = min(3, sy - 2)
            for yy in range(1, top + 1):
                for z in range(wz0, wz1 + 1):
                    for x in range(wx0, wx1 + 1):
                        if x in (wx0, wx1) or z in (wz0, wz1):
                            corner = x in (wx0, wx1) and z in (wz0, wz1)
                            if corner:
                                s = st(mod, mats[1], "pillar", "[axis=y]")
                            elif yy == 2 and (x + z) % 3 == 0:
                                s = st(mod, mats[0], "lamp")
                            else:
                                s = st(mod, mats[0], "bricks", "")
                            b.set(x, yy, z, s)
            b.set(wx0 + 2, 1, wz0, AIR); b.set(wx0 + 2, 2, wz0, AIR)       # doorway
            # roof ring of stairs
            ry = top + 1
            if ry < sy:
                for z in range(wz0, wz1 + 1):
                    for x in range(wx0, wx1 + 1):
                        if z == wz0:
                            f = "south"
                        elif z == wz1:
                            f = "north"
                        elif x == wx0:
                            f = "east"
                        elif x == wx1:
                            f = "west"
                        else:
                            b.set(x, ry, z, st(mod, mats[2], "slab")); continue
                        corner = x in (wx0, wx1) and z in (wz0, wz1)
                        shape = ["outer_left", "outer_right"][int(rng.integers(0, 2))] if corner else "straight"
                        b.set(x, ry, z, f"{mod}:{mats[1]}_stairs[facing={f},half=bottom,shape={shape},waterlogged=false]")
            # machines + pipes inside
            cells = [(x, z) for z in range(wz0 + 1, wz1) for x in range(wx0 + 1, wx1)]
            if len(cells) >= 6:
                pipes, mach = set(), set()
                pz_line = wz0 + 2
                for x in range(wx0 + 1, wx1):
                    pipes.add((x, 1, pz_line))
                for i in range(int(rng.integers(3, 7))):
                    x, z = cells[int(rng.integers(0, len(cells)))]
                    if (x, 1, z) in pipes:
                        continue
                    mach.add((x, 1, z))
                    b.set(x, 1, z, st(mod, mats[int(rng.integers(0, 3))], "machine"))
                    for zz in range(min(z, pz_line) + 1, max(z, pz_line)):   # stub pipe to the line
                        if (x, 1, zz) not in mach:
                            pipes.add((x, 1, zz))
                pipes -= mach
                conn = pipes | mach
                for (x, yy, z) in pipes:
                    flags = {"down": (x, yy - 1, z) in conn, "east": (x + 1, yy, z) in conn,
                             "north": (x, yy, z - 1) in conn, "south": (x, yy, z + 1) in conn,
                             "up": (x, yy + 1, z) in conn, "west": (x - 1, yy, z) in conn}
                    v = "[" + ",".join(f"{k}={'true' if flags[k] else 'false'}" for k in sorted(flags)) + "]"
                    b.set(x, yy, z, f"{mod}:{mats[0]}_pipe{v}")
            # upper storey
            if sy >= 16:
                for yy in range(ry + 1, min(ry + 4, sy - 1)):
                    for z in range(wz0, wz1 + 1):
                        for x in range(wx0, wx1 + 1):
                            if x in (wx0, wx1) or z in (wz0, wz1):
                                b.set(x, yy, z, st(mod, mats[1], "pillar") if (x + z) % 2 else st(mod, mats[2], "casing", ""))
    return b.done(kind="modded")


GENERATORS = {"terrain": terrain, "caves": caves, "structures": structures,
              "industrial": industrial, "entropy": entropy, "modded": modded}


def make(kind: str, size: str = "S", seed: int | None = None) -> World:
    sx, sy, sz = SIZES[size]
    fn = GENERATORS[kind]
    w = fn(sx, sy, sz) if seed is None else fn(sx, sy, sz, seed)
    w.name = f"{kind}-{size}"
    return w
