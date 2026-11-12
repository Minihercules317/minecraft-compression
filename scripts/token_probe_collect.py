"""Real-tokenizer probe via subagent usage metadata (no API key needed).

  ./run.sh scripts/token_probe_collect.py <probe-agent-id>     -> results/token_probe_real.md

Method. A subagent read the files in eval/token_probe/ strictly one per message.
Each API response in its transcript reports the input tokens the model actually
processed (uncached + cache-created + cache-read). The growth of that number
from one response to the next equals the tokens added in between: the previous
assistant message (a Read call, near-constant) plus the tool result for one file.
All probe files have exactly 20 lines, and `00_calibration` is 20 lines of "x",
so   tokens(file content) ~= growth(file) - growth(calibration) + tokens of 20 "x".
(The calibration file is read first AND last: the first read of a session carries
a one-time harness overhead of ~1.8k tokens, so the last read is the baseline.)
Line-number prefixes, newlines and tool framing cancel out. Residual error is a
few tokens per file (file-name length in the tool call), i.e. <2% at 500 items.

The model is whatever the subagent ran on (recorded below). This is a real
measurement of that model's tokenizer, unlike the proxy counts.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mcspatial import tokens                                   # noqa: E402

PROJ = pathlib.Path.home() / ".claude" / "projects" / "-home-mini-Work-minecraft-compression"
PROBE = ROOT / "eval" / "token_probe"


def ctx(u: dict) -> int:
    return sum(u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


def main(aid: str):
    f = max(PROJ.glob(f"**/agent-{aid}.jsonl"), key=lambda p: p.stat().st_size)
    resp: dict[str, dict] = {}
    order: list[str] = []
    for line in f.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") != "assistant" or r["message"].get("model") == "<synthetic>":
            continue
        m = r["message"]
        mid = m.get("id") or f"anon{len(order)}"
        if mid not in resp:
            resp[mid] = {"usage": m.get("usage", {}), "reads": [], "model": m.get("model")}
            order.append(mid)
        resp[mid]["reads"] += [b["input"].get("file_path", "") for b in m["content"]
                               if b["type"] == "tool_use" and b["name"] == "Read"]
    meta = json.loads((PROBE / "probes.json").read_text())
    growth: dict[str, list[int]] = {}
    bad = []
    for i, mid in enumerate(order[:-1]):
        reads = resp[mid]["reads"]
        if len(reads) != 1:
            if reads:
                bad.append(reads)
            continue
        name = pathlib.Path(reads[0]).stem
        growth.setdefault(name, []).append(ctx(resp[order[i + 1]]["usage"]) - ctx(resp[mid]["usage"]))
    cal = growth.get("00_calibration", [])
    if not cal:
        sys.exit("no calibration read found")
    c0 = cal[-1]                 # the FIRST read of a session carries a one-time harness overhead; use the last
    px = tokens.available()
    L = ["# Real token cost of format building blocks\n",
         f"Model: `{resp[order[0]]['model']}` (measured through subagent usage metadata, see "
         "scripts/token_probe_collect.py for the method). Context growth for the calibration file (20 lines of "
         f"`x`): {cal[0]:,} tokens on the first read of the session and {cal[-1]:,} when read again at the end. The "
         f"difference ({cal[0] - cal[-1]:,} tokens) is a one-time harness overhead attached to the first tool result; "
         "all per-file numbers below use the end-of-session baseline, so they are unaffected by it. Expected "
         "residual error: a few tokens per file.\n",
         "| building block | items | real tokens | **real tokens / item** | " + " | ".join(f"{p} / item" for p in px)
         + " | real / o200k |", "|---|---:|---:|---:|" + "---:|" * (len(px) + 1)]
    out = {}
    for name, info in meta.items():
        if name == "00_calibration" or name not in growth:
            continue
        text = (PROBE / f"{name}.txt").read_text().rstrip("\n")
        real = growth[name][0] - c0 + 20
        prox = {p: tokens.count(text, p) - 19 for p in px}        # drop the 19 newlines, as the calibration does
        real_items = real - 0                                     # newlines already cancelled by calibration
        out[name] = {"real": real, **prox}
        L.append(f"| {info['description']} | {info['items']} | {real:,} | **{real_items / info['items']:.2f}** | "
                 + " | ".join(f"{prox[p] / info['items']:.2f}" for p in px) + f" | {real / prox['o200k']:.2f} |")
    if bad:
        L.append(f"\nNote: {len(bad)} message(s) contained several reads and were excluded: {bad}")
    (ROOT / "results" / "token_probe_real.md").write_text("\n".join(L) + "\n")
    (ROOT / "results" / "token_probe_real.json").write_text(json.dumps(
        {"model": resp[order[0]]["model"], "calibration": cal, "files": out}, indent=1))
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
