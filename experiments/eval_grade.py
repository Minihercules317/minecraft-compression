"""Experiment 4b - grade a run of the reasoning eval.

Usage:  ./run.sh experiments/eval_grade.py eval/runs/<run-name>

A run directory holds raw model replies, one file per prompt, named exactly like
the prompt it answers:  <arm>__<world>.txt   (see eval/pack/prompts/).
Optionally <arm>__<world>.usage.json with real token usage from the runner.
Writes results/eval_<run-name>.md and .json.
"""
from __future__ import annotations

import json
import pathlib
import sys

from mcspatial import evals, tokens

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATS = ["retrieval", "geometric", "topological", "structural"]


def main(run_dir: str):
    run = pathlib.Path(run_dir)
    key = [json.loads(l) for l in (ROOT / "eval" / "key" / "answers.jsonl").read_text().splitlines()]
    manifest = json.loads((ROOT / "eval" / "pack" / "manifest.json").read_text())
    ptok = {(r["arm"], r["world"]): r["prompt"][tokens.PRIMARY] for r in manifest["prompts"]}
    worlds = list(dict.fromkeys(q["world"] for q in key))
    rows, meta = [], {}
    for f in sorted(run.glob("*__*.txt")):
        arm, world = f.stem.split("__")
        got = evals.parse_answers(f.read_text())
        u = f.with_suffix(".usage.json")
        meta[(arm, world)] = json.loads(u.read_text()) if u.exists() else {}
        for q in (q for q in key if q["world"] == world):
            rows.append({"arm": arm, "world": world, "id": q["id"], "category": q["category"], "type": q["type"],
                         "expected": q["answer"], "got": got.get(q["id"]), "answered": q["id"] in got,
                         "correct": evals.grade(q, got.get(q["id"]))})
    if not rows:
        sys.exit(f"no reply files (<arm>__<world>.txt) found in {run}")
    arms = [a for a in evals.ARMS if any(r["arm"] == a for r in rows)] + \
           sorted({r["arm"] for r in rows} - set(evals.ARMS))

    def acc(rs):
        return f"{sum(r['correct'] for r in rs)}/{len(rs)}" if rs else "–"

    def pct(rs):
        return f"{100 * sum(r['correct'] for r in rs) / len(rs):.0f}%" if rs else "–"

    L = [f"# Reasoning eval: run `{run.name}`\n",
         f"{len(rows)} graded answers. Cells are correct/asked. Grading is exact-match against ground truth computed "
         "from the raw voxel array (positions and sets must match exactly; no partial credit). "
         f"Prompt tokens are `{tokens.PRIMARY}` proxy counts of the prompt as sent.\n",
         "## Accuracy by representation and question category\n",
         "| arm | worlds run | " + " | ".join(CATS) + " | all | accuracy | prompt tokens (these worlds) | unanswered |",
         "|---|---:|" + "---:|" * (len(CATS) + 4)]
    for a in arms:
        rs = [r for r in rows if r["arm"] == a]
        ws = sorted({r["world"] for r in rs})
        tok = sum(ptok.get(("tools" if a.startswith("tools") else a, w), 0) for w in ws)
        L.append(f"| {a} | {len(ws)} | " + " | ".join(acc([r for r in rs if r["category"] == c]) for c in CATS)
                 + f" | {acc(rs)} | {pct(rs)} | {tok:,} | {sum(not r['answered'] for r in rs)} |")
    L += ["\n## Accuracy by representation and world\n", "| arm | " + " | ".join(worlds) + " |",
          "|---|" + "---:|" * len(worlds)]
    for a in arms:
        L.append(f"| {a} | " + " | ".join(acc([r for r in rows if r["arm"] == a and r["world"] == w]) for w in worlds) + " |")
    types = list(dict.fromkeys(q["type"] for q in key))
    L += ["\n## Accuracy by question type\n", "| arm | " + " | ".join(types) + " |", "|---|" + "---:|" * len(types)]
    for a in arms:
        L.append(f"| {a} | " + " | ".join(acc([r for r in rows if r["arm"] == a and r["type"] == t]) for t in types) + " |")
    if any(meta.values()):
        L += ["\n## Measured usage reported by the runner\n", "| arm | world | input tokens | output tokens | tool calls | model |",
              "|---|---|---:|---:|---:|---|"]
        for (a, w), u in meta.items():
            if u:
                L.append(f"| {a} | {w} | {u.get('input_tokens', '')} | {u.get('output_tokens', '')} | "
                         f"{u.get('tool_calls', '')} | {u.get('model', '')} |")
    L += ["\n## Every wrong answer\n", "| arm | question | type | expected | got |", "|---|---|---|---|---|"]
    for r in rows:
        if not r["correct"]:
            L.append(f"| {r['arm']} | {r['id']} | {r['type']} | `{json.dumps(r['expected'])}` | `{json.dumps(r['got'])}` |")
    out = ROOT / "results" / f"eval_{run.name}"
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    out.with_suffix(".json").write_text(json.dumps(rows, indent=1))
    print("\n".join(L[:14 + len(arms)]))
    print(f"\nwrote {out}.md")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
