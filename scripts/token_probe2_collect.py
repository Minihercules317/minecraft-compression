"""Real token counts of each encoding's DATA (no primer, no questions) for the eval worlds.

  ./run.sh scripts/token_probe2_collect.py factory=<agent id> village=<agent id> cave=<agent id>
  -> results/real_tokens_by_format.md / .json

Same instrument as token_probe_collect.py, but the subagents printed the files
with `cat` (no line numbers), one file per message, with a 1-character
calibration file first and last. real(file) = context growth for that file minus
the growth for the final calibration read (+1 for its own character).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mcspatial import evals, tokens                              # noqa: E402

PROJ = pathlib.Path.home() / ".claude" / "projects" / "-home-mini-Work-minecraft-compression"
P2 = ROOT / "eval" / "token_probe2"


def ctx(u):
    return sum(u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


def measure(world: str, aid: str) -> tuple[dict[str, int], list[int], str]:
    f = max(PROJ.glob(f"**/agent-{aid}.jsonl"), key=lambda p: p.stat().st_size)
    resp, order = {}, []
    for line in f.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") != "assistant" or r["message"].get("model") == "<synthetic>":
            continue
        m = r["message"]
        mid = m.get("id") or f"anon{len(order)}"
        if mid not in resp:
            resp[mid] = {"usage": m.get("usage", {}), "cmds": [], "model": m.get("model")}
            order.append(mid)
        resp[mid]["cmds"] += [b["input"].get("command", "") for b in m["content"]
                              if b["type"] == "tool_use" and b["name"] == "Bash"]
    growth: dict[str, list[int]] = {}
    for i, mid in enumerate(order[:-1]):
        cmds = resp[mid]["cmds"]
        m = re.fullmatch(rf"cat {re.escape(str(P2 / world))}/(\d\d)\.txt\s*", cmds[0]) if len(cmds) == 1 else None
        if m:
            growth.setdefault(m.group(1), []).append(ctx(resp[order[i + 1]]["usage"]) - ctx(resp[mid]["usage"]))
    cal = growth.get("00", [])
    c0 = cal[-1]
    return {k: v[0] - c0 + 1 for k, v in growth.items() if k != "00"}, cal, resp[order[0]]["model"]


def main(args):
    index = json.loads((P2 / "index.json").read_text())
    ws = evals.eval_worlds()
    data, cals, model = {}, {}, None
    for a in args:
        world, aid = a.split("=")
        real, cals[world], model = measure(world, aid)
        for k, v in real.items():
            enc = index[world][k]
            text = (P2 / world / f"{k}.txt").read_text()
            data.setdefault(enc, {})[world] = {"real": v, "o200k": tokens.count(text), "bytes": len(text)}
    worlds = [a.split("=")[0] for a in args]
    L = ["# Real token cost of each representation (data only)\n",
         f"Model tokenizer: `{model}`, measured via subagent usage metadata (method: scripts/token_probe2_collect.py). "
         "Each cell is the complete lossless encoding of the world (header + palette + body), without primer or "
         f"questions. Calibration growths (first, last read of a 1-character file): {cals}. The first read of a "
         "session carries a one-time harness overhead; the last read is the baseline.\n",
         "## Real tokens\n",
         "| encoder | " + " | ".join(f"{w} ({ws[w].volume:,} blocks)" for w in worlds) + " | total | tokens/block (all 3) |",
         "|---|" + "---:|" * (len(worlds) + 2)]
    vol = sum(ws[w].volume for w in worlds)
    for enc, d in sorted(data.items(), key=lambda kv: sum(x["real"] for x in kv[1].values())):
        tot = sum(d[w]["real"] for w in worlds)
        L.append(f"| {enc} | " + " | ".join(f"{d[w]['real']:,}" for w in worlds) + f" | {tot:,} | {tot / vol:.3f} |")
    L += ["\n## Real tokens / proxy (`o200k`) tokens — how wrong the proxy is, per format\n",
          "| encoder | " + " | ".join(worlds) + " | proxy total | real total |", "|---|" + "---:|" * (len(worlds) + 2)]
    for enc, d in sorted(data.items(), key=lambda kv: sum(x["real"] for x in kv[1].values())):
        L.append(f"| {enc} | " + " | ".join(f"{d[w]['real'] / d[w]['o200k']:.2f}" for w in worlds)
                 + f" | {sum(d[w]['o200k'] for w in worlds):,} | {sum(d[w]['real'] for w in worlds):,} |")
    by_real = sorted(data, key=lambda e: sum(x["real"] for x in data[e].values()))
    by_proxy = sorted(data, key=lambda e: sum(x["o200k"] for x in data[e].values()))
    L += ["\n## Does the proxy ranking survive?\n",
          "- proxy order (cheapest first): " + ", ".join(by_proxy),
          "- real order  (cheapest first): " + ", ".join(by_real)]
    (ROOT / "results" / "real_tokens_by_format.md").write_text("\n".join(L) + "\n")
    (ROOT / "results" / "real_tokens_by_format.json").write_text(json.dumps({"model": model, "calibration": cals, "data": data}, indent=1))
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1:])
