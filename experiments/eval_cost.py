"""Experiment 4c - what each representation actually cost in the subagent pilot.

Usage:  ./run.sh experiments/eval_cost.py eval/runs/sonnet_pilot      -> results/eval_<run>_cost.md

Combines the grader's output with REAL token usage from the subagent transcripts:
  data+prompt tokens  context growth across the Read of the prompt, minus the one-time harness overhead
                      measured by the token probe (first-read growth of the calibration file)
  working context     everything the model held at its last request beyond the harness baseline
                      (= prompt + all tool calls and results, for the tools arm)
  output tokens       thinking + answer; billed at 5x the input price on Sonnet 5.5 ($2 / $10 per MTok)
Harness overhead (the ~29k-token Claude Code system prompt every subagent carries) is excluded: a mod would not pay it.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect_subagent_run as C                                # noqa: E402

IN, OUT = 2.0, 10.0                                             # $ per million tokens, Claude Sonnet 5.5


def main(run_dir):
    run = pathlib.Path(run_dir)
    agents = json.loads((run / "agents.json").read_text())
    graded = json.loads((ROOT / "results" / f"eval_{run.name}.json").read_text())
    probe = json.loads((ROOT / "results" / "token_probe_real.json").read_text())
    k_first = probe["calibration"][0] - 70                      # first-read overhead minus the ~70-token calibration text
    rows = []
    for key, aid in agents.items():
        arm, world = key.split("__")
        f = C.transcript(C.DEFAULT_T, aid)
        resp, order, cmds = {}, [], []
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("type") != "assistant" or r["message"].get("model") == "<synthetic>":
                continue
            m = r["message"]
            mid = m.get("id") or f"anon{len(order)}"
            if mid not in resp:
                resp[mid] = m.get("usage", {})
                order.append(mid)
            for b in m["content"]:
                if b["type"] == "tool_use" and b["name"] == "Bash":
                    cmds.append(b["input"]["command"].split("toolcli ")[-1].split(" ")[1])
        u = json.loads((run / f"{key}.usage.json").read_text())
        g = [x for x in graded if x["arm"] == arm and x["world"] == world]
        working = C.ctx(resp[order[-1]]) - C.ctx(resp[order[0]]) - k_first
        rows.append({"arm": arm, "world": world, "correct": sum(x["correct"] for x in g), "n": len(g),
                     "prompt_real": u["real_prompt_tokens_as_read"] - k_first, "working_ctx": working,
                     "output": u["output_tokens"], "tool_calls": u["tool_calls"], "tools_used": cmds})
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    L = [f"# Pilot cost per representation (run `{run.name}`, claude-sonnet-5-5)\n",
         "Real token usage per world-run (each run answers all 13-15 questions of one world). `data+prompt` and "
         "`working context` are real-tokenizer counts net of harness overhead; cost uses $2 / $10 per MTok "
         "(input / output). Input charged: the prompt for dump arms; the whole working context once for the tools arm "
         "(no caching discount and no re-read charge per call, so a lower bound if nothing is cached and about right "
         "with prompt caching). For dump arms the working context can exceed the prompt because some runs spread "
         "their reasoning over several requests.\n",
         "| arm | worlds | correct | data+prompt tokens (mean) | working context (mean) | output tokens (mean) | "
         "tool calls (mean) | est. cost per world-run | share of cost that is output |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in arms:
        rs = [r for r in rows if r["arm"] == a]
        n = len(rs)
        p, w, o = (sum(r[k] for r in rs) / n for k in ("prompt_real", "working_ctx", "output"))
        base = w if a.startswith('tools') else p        # dump arms: the prompt; tools: prompt + all tool traffic
        cost = (base * IN + o * OUT) / 1e6
        L.append(f"| {a} | {n} | {sum(r['correct'] for r in rs)}/{sum(r['n'] for r in rs)} | {p:,.0f} | {w:,.0f} | "
                 f"{o:,.0f} | {sum(r['tool_calls'] for r in rs) / n:.1f} | ${cost:.4f} | {o * OUT / (base * IN + o * OUT):.0%} |")
    L += ["\n## Per run\n", "| arm | world | correct | data+prompt | working context | output | tools called |",
          "|---|---|---:|---:|---:|---:|---|"]
    for r in rows:
        tu = ", ".join(f"{t}×{r['tools_used'].count(t)}" for t in dict.fromkeys(r["tools_used"]))
        L.append(f"| {r['arm']} | {r['world']} | {r['correct']}/{r['n']} | {r['prompt_real']:,} | {r['working_ctx']:,} | "
                 f"{r['output']:,} | {tu} |")
    (ROOT / "results" / f"eval_{run.name}_cost.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
