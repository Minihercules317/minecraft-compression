"""Collect a reasoning-eval run that was executed through Claude Code subagents.

  ./run.sh scripts/collect_subagent_run.py eval/runs/sonnet_pilot [transcript-dir]

Input : <run>/agents.json  mapping "<arm>__<world>" -> subagent id, and the
        subagents' JSONL transcripts (default: this session's tasks directory).
Output: <run>/<arm>__<world>.txt          the subagent's final reply
        <run>/<arm>__<world>.usage.json   measured usage + protocol audit
        results/eval_<run>_audit.md       audit + real-tokenizer observations

What is audited (a run that breaks protocol is flagged, not silently graded):
* dump arms may only Read their own prompt file and hand back an answer; any
  Bash/code/other-file access is a violation;
* the tools arm may only run `./run.sh -m mcspatial.toolcli <world> <tool> '<json>'`;
* the reply's SEEN line must reproduce the tail of the data section, proving the
  whole (long-lined) prompt reached the model untruncated.

Real tokenizer data: every API response in a transcript reports how many input
tokens the model actually processed. The growth of the context between the
request before and the request after the Read call is the number of REAL model
tokens taken by the prompt file as the Read tool renders it (with `cat -n` line
numbers) plus a small constant for the tool call framing. Comparing that with
the proxy count of the same rendered text shows how far the proxies are off.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mcspatial import tokens                                   # noqa: E402

DEFAULT_T = pathlib.Path.home() / ".claude" / "projects" / "-home-mini-Work-minecraft-compression"


def transcript(tdir: pathlib.Path, aid: str) -> pathlib.Path | None:
    """Newest/largest transcript for a subagent id (a resumed agent may exist in several session folders)."""
    cands = list(tdir.glob(f"**/agent-{aid}.jsonl")) + list(tdir.glob(f"**/{aid}.output"))
    return max(cands, key=lambda f: f.stat().st_size) if cands else None
PROMPTS = ROOT / "eval" / "pack" / "prompts"
FIRST_READ_OVERHEAD = 1915        # tokens; see results/token_probe_real.md (first vs last calibration read)


def ctx(usage: dict) -> int:
    return sum(usage.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


def rendered(path: pathlib.Path) -> str:
    """The prompt file as the Read tool shows it (cat -n style line numbers)."""
    return "\n".join(f"{i}\t{ln}" for i, ln in enumerate(path.read_text().split("\n"), 1))


def collect(key: str, aid: str, tdir: pathlib.Path) -> dict:
    arm, world = key.split("__")
    key = ("tools" if arm.startswith("tools") else arm) + "__" + world        # tools_econ shares the tools prompt
    f = transcript(tdir, aid)
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    responses: dict[str, dict] = {}                # API message id -> {usage, blocks}
    order: list[str] = []
    limit_hits = 0
    for r in rows:
        if r.get("type") != "assistant":
            continue
        m = r["message"]
        if m.get("model") == "<synthetic>":
            limit_hits += 1
            continue
        mid = m.get("id") or f"anon{len(order)}"
        if mid not in responses:
            responses[mid] = {"usage": m.get("usage", {}), "blocks": [], "model": m.get("model")}
            order.append(mid)
        responses[mid]["blocks"].extend(m["content"])
    calls, final = [], None
    for mid in order:
        for b in responses[mid]["blocks"]:
            if b["type"] == "tool_use":
                if b["name"] == "SubagentHandback":
                    final = b["input"].get("message", "")
                else:
                    calls.append((b["name"], b["input"], mid))
    prompt_path = str(PROMPTS / f"{key}.txt")
    violations = []
    bash_ok = re.compile(r"^(cd /home/mini/Work/minecraft-compression && )?\./run\.sh -m mcspatial\.toolcli "
                         + re.escape(world) + r" \w+ '[^'|;&]*'\s*$")
    tool_calls = 0
    for name, inp, _ in calls:
        if name == "Read":
            if inp.get("file_path") != prompt_path:
                violations.append(f"read other file: {inp.get('file_path')}")
        elif name == "Bash" and arm.startswith("tools"):
            tool_calls += 1
            if not bash_ok.match(inp.get("command", "")):
                violations.append(f"off-protocol command: {inp.get('command', '')[:120]}")
        else:
            violations.append(f"forbidden tool {name}: {json.dumps(inp)[:120]}")
    # real tokens of the prompt as delivered: context growth across the first Read
    real_prompt = None
    read_mid = next((mid for n, i, mid in calls if n == "Read"), None)
    if read_mid is not None and order.index(read_mid) + 1 < len(order):
        nxt = responses[order[order.index(read_mid) + 1]]
        real_prompt = ctx(nxt["usage"]) - ctx(responses[read_mid]["usage"]) - responses[read_mid]["usage"].get("output_tokens", 0)
    seen_ok = None
    if not arm.startswith("tools") and final is not None:
        text = (PROMPTS / f"{key}.txt").read_text()
        data = text.split("## Data\n", 1)[1].split("\n\n## Questions", 1)[0]
        m = re.search(r"SEEN:(.*?)(?:\n\s*\n|\nANSWERS)", final, re.S)
        got = (m.group(1) if m else "").replace("\\n", "\n").replace("\\\"", "\"")
        norm = lambda s: re.sub(r"\s+", "", s)
        seen_ok = bool(got) and norm(data)[-10:] in norm(got)
    out = {"arm": arm, "world": world, "agent": aid, "model": responses[order[0]]["model"] if order else None,
           "completed": final is not None, "api_responses": len(order), "resumed_after_limit": limit_hits > 0,
           "tool_calls": tool_calls, "input_tokens": sum(ctx(responses[m]["usage"]) for m in order),
           "output_tokens": sum(responses[m]["usage"].get("output_tokens", 0) for m in order),
           "real_prompt_tokens_as_read": real_prompt,
           "proxy_prompt_tokens_as_read": tokens.count(rendered(PROMPTS / f"{key}.txt")),
           "proxy_prompt_tokens_raw": tokens.count((PROMPTS / f"{key}.txt").read_text()),
           "protocol_violations": violations, "seen_ok": seen_ok, "final": final}
    return out


def main():
    run = pathlib.Path(sys.argv[1])
    tdir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_T
    agents = json.loads((run / "agents.json").read_text())
    recs = []
    for key, aid in agents.items():
        if transcript(tdir, aid) is None:
            print(f"{key}: transcript missing")
            continue
        r = collect(key, aid, tdir)
        recs.append(r)
        if r["completed"]:
            (run / f"{key}.txt").write_text(r["final"])
            (run / f"{key}.usage.json").write_text(json.dumps({k: v for k, v in r.items() if k != "final"}, indent=1))
    done = [r for r in recs if r["completed"]]
    L = [f"# Subagent run `{run.name}`: protocol audit and real-token observations\n",
         f"{len(done)}/{len(agents)} runs completed. Model: {sorted({r['model'] for r in done})}.\n",
         "| run | completed | tool calls | protocol | prompt intact (SEEN) | resumed after usage limit | "
         "total input tokens processed | output tokens |", "|---|---|---:|---|---|---|---:|---:|"]
    for r in recs:
        L.append(f"| {r['arm']}/{r['world']} | {'yes' if r['completed'] else 'NO'} | {r['tool_calls']} | "
                 f"{'ok' if not r['protocol_violations'] else 'VIOLATION: ' + '; '.join(r['protocol_violations'])} | "
                 f"{ {True: 'yes', False: 'NO', None: 'n/a'}[r['seen_ok']] } | {'yes' if r['resumed_after_limit'] else ''} | "
                 f"{r['input_tokens']:,} | {r['output_tokens']:,} |")
    L += ["\n## Real model tokens vs proxy tokens for the same prompt text\n",
          "`real` = growth of the model's processed context across the Read of the prompt, minus the one-time "
          f"harness overhead that the first tool result of a session carries (~{FIRST_READ_OVERHEAD:,} tokens, measured "
          "by the calibration reads in results/token_probe_real.md). "
          f"`proxy` = `{tokens.PRIMARY}` count of the identical text as the Read tool renders it (with line numbers). "
          "These are whole prompts (primer + data + questions); the clean per-format, data-only numbers are in "
          "results/real_tokens_by_format.md.\n",
          "| run | real tokens | proxy tokens (as read) | real / proxy | proxy tokens (raw file) |", "|---|---:|---:|---:|---:|"]
    for r in done:
        if r["real_prompt_tokens_as_read"] and r["real_prompt_tokens_as_read"] > 0:
            real = r["real_prompt_tokens_as_read"] - FIRST_READ_OVERHEAD
            L.append(f"| {r['arm']}/{r['world']} | {real:,} | {r['proxy_prompt_tokens_as_read']:,} | "
                     f"{real / r['proxy_prompt_tokens_as_read']:.2f} | {r['proxy_prompt_tokens_raw']:,} |")
    (ROOT / "results" / f"eval_{run.name}_audit.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
