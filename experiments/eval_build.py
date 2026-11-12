"""Experiment 4a - build the reasoning-evaluation pack (no model calls).

Usage:  ./run.sh experiments/eval_build.py

Writes
  eval/pack/worlds/<world>.npz            the five eval worlds
  eval/pack/prompts/<arm>__<world>.txt    one self-contained prompt per representation and world
  eval/pack/questions.jsonl               questions WITHOUT answers
  eval/key/answers.jsonl                  ground truth (kept apart from the prompts)
  eval/pack/manifest.json                 proxy token cost of every prompt (primer / data / questions)
  results/eval_prompt_tokens.md           the same as a table
"""
from __future__ import annotations

import json
import pathlib

from mcspatial import evals, tokens
from mcspatial.tools import TOOL_DEFS, tool_defs_json
from mcspatial.world import save_world

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACK, KEY = ROOT / "eval" / "pack", ROOT / "eval" / "key"


def cli_usage(world: str) -> str:
    lines = [f"Run a tool with this exact shell command form (and use NO other commands, files or code):",
             f"  ./run.sh -m mcspatial.toolcli {world} <tool> '<json arguments>'",
             f"for example:  ./run.sh -m mcspatial.toolcli {world} get_block '{{\"x\":1,\"y\":1,\"z\":2}}'",
             "Tools:"]
    for t in TOOL_DEFS:
        props = t["input_schema"]["properties"]
        req = set(t["input_schema"].get("required", []))
        sig = ", ".join(k if k in req else f"[{k}]" for k in props)
        lines.append(f"- {t['name']}({sig}): {t['description']}")
    lines.append("`box` arguments are [x1,y1,z1,x2,y2,z2]; `near` is [x,y,z]. Arguments in [brackets] are optional.")
    return "\n".join(lines)


def main():
    worlds = evals.eval_worlds()
    qs = evals.all_questions(worlds)
    for d in (PACK / "worlds", PACK / "prompts", KEY):
        d.mkdir(parents=True, exist_ok=True)
    for name, w in worlds.items():
        save_world(w, PACK / "worlds" / f"{name}.npz")
    (PACK / "questions.jsonl").write_text(
        "\n".join(json.dumps({k: v for k, v in q.items() if k != "answer"}) for q in qs) + "\n")
    (KEY / "answers.jsonl").write_text("\n".join(json.dumps(q) for q in qs) + "\n")
    px = tokens.available()
    manifest = {"proxies": px, "tool_defs_tokens": tokens.count_all(tool_defs_json()), "prompts": []}
    for arm in evals.ARMS:
        for name, w in worlds.items():
            wq = [q for q in qs if q["world"] == name]
            built = evals.build_prompt(arm, w, wq, cli_usage(name) if arm == "tools" else None)
            (PACK / "prompts" / f"{arm}__{name}.txt").write_text(built["prompt"])
            lossless = True
            if arm != "tools":
                enc = evals.by_name(arm)
                lossless = w.same_blocks(enc.decode(built["data"]))
            manifest["prompts"].append({
                "arm": arm, "world": name, "questions": len(wq), "data_lossless": lossless,
                "prompt": tokens.count_all(built["prompt"]), "data": tokens.count_all(built["data"]),
                "primer": tokens.count_all(built["primer"]), "bytes": len(built["prompt"].encode())})
    (PACK / "manifest.json").write_text(json.dumps(manifest, indent=1))

    P = tokens.PRIMARY
    names = list(worlds)
    L = ["# Eval prompt sizes\n",
         f"Proxy tokens (`{P}`) of the full prompt = intro + primer + data + questions + answer format. "
         "`tools` prompts contain no world data; their cost is paid per tool call instead "
         f"(tool definitions sent via the API would add {manifest['tool_defs_tokens'][P]} tokens once).\n",
         "| arm | " + " | ".join(f"{n} ({'x'.join(map(str, worlds[n].size))})" for n in names) + " | total | exact? |",
         "|---|" + "---:|" * (len(names) + 1) + "---|"]
    for arm in evals.ARMS:
        rows = {r["world"]: r for r in manifest["prompts"] if r["arm"] == arm}
        tot = sum(rows[n]["prompt"][P] for n in names)
        bad = [n for n in names if not rows[n]["data_lossless"]]
        L.append(f"| {arm} | " + " | ".join(f"{rows[n]['prompt'][P]:,}" for n in names) + f" | {tot:,} | "
                 + ("yes" if not bad else "LOSSY on " + ",".join(bad)) + " |")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "eval_prompt_tokens.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\n{len(qs)} questions, {len(manifest['prompts'])} prompts written to {PACK}")


if __name__ == "__main__":
    main()
