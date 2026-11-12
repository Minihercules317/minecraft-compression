"""Run the reasoning eval against the Claude API.  *** MAKES BILLED API CALLS. ***

NOT run as part of this research; it exists so the eval can be executed once
the project owner approves the spend. It refuses to start without
--i-approve-paid-api-calls.

  uv pip install --python .venv/bin/python anthropic
  ./run.sh scripts/run_eval_anthropic.py --estimate                    # no API call: prints proxy token totals
  ./run.sh scripts/run_eval_anthropic.py --run-name opus55 --i-approve-paid-api-calls
  ./run.sh experiments/eval_grade.py eval/runs/opus55

Credentials: resolved by the SDK (ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN or an
`ant auth login` profile).

Design notes
* One request per (arm, world); the prompt is exactly eval/pack/prompts/<arm>__<world>.txt.
* Dump arms get no tools. The `tools` arm gets the 10 tool definitions and a
  manual tool loop (manual rather than the SDK tool runner because we record
  per-call token usage and cap the number of rounds).
* Server-side refusal fallbacks are deliberately NOT enabled: a silent fallback
  to another model would mix models inside one eval. A refusal is recorded as such.
* Real `usage.input_tokens` from the responses are saved next to each reply, so
  a run also yields exact Claude token counts for every representation.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mcspatial import evals                                     # noqa: E402
from mcspatial.store import SectionStore                        # noqa: E402
from mcspatial.tools import TOOL_DEFS, Toolbox                  # noqa: E402
from mcspatial.world import load_world                          # noqa: E402

PACK = ROOT / "eval" / "pack"
MAX_TOOL_ROUNDS = 40


def text_of(resp) -> str:
    return "\n".join(b.text for b in resp.content if b.type == "text")


def run_dump(client, model, effort, prompt):
    resp = client.messages.create(
        model=model, max_tokens=16000, thinking={"type": "adaptive"}, output_config={"effort": effort},
        messages=[{"role": "user", "content": prompt}])
    usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
             "stop_reason": resp.stop_reason, "tool_calls": 0, "model": model}
    return text_of(resp), usage


def run_tools(client, model, effort, world_name, qs):
    w = load_world(PACK / "worlds" / f"{world_name}.npz")
    tb = Toolbox(SectionStore.from_world(w))
    prompt = evals.build_prompt("tools", w, qs)["prompt"]
    messages = [{"role": "user", "content": prompt}]
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "tool_calls": 0, "model": model}
    resp = None
    for _ in range(MAX_TOOL_ROUNDS):
        resp = client.messages.create(
            model=model, max_tokens=16000, thinking={"type": "adaptive"}, output_config={"effort": effort},
            cache_control={"type": "ephemeral"}, tools=TOOL_DEFS, messages=messages)
        usage["input_tokens"] += resp.usage.input_tokens
        usage["output_tokens"] += resp.usage.output_tokens
        usage["cache_read_input_tokens"] += getattr(resp.usage, "cache_read_input_tokens", 0) or 0
        usage["stop_reason"] = resp.stop_reason
        if resp.stop_reason != "tool_use":
            break
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                usage["tool_calls"] += 1
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": tb.call(b.name, dict(b.input))})
        messages.append({"role": "user", "content": results})
    return text_of(resp), usage


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--arms", nargs="+", default=evals.ARMS)
    ap.add_argument("--worlds", nargs="+", default=["factory", "village", "cave", "hills", "modbase"])
    ap.add_argument("--run-name", default="api")
    ap.add_argument("--estimate", action="store_true", help="print proxy token totals and exit (no API call)")
    ap.add_argument("--i-approve-paid-api-calls", action="store_true")
    a = ap.parse_args()

    manifest = json.loads((PACK / "manifest.json").read_text())
    sel = [r for r in manifest["prompts"] if r["arm"] in a.arms and r["world"] in a.worlds]
    tot = sum(r["prompt"]["o200k"] for r in sel)
    print(f"{len(sel)} requests, ~{tot:,} input tokens by the o200k PROXY (real Claude counts are typically higher; "
          f"the tools arm adds tool traffic; output and thinking tokens are extra).")
    if a.estimate:
        return
    if not a.i_approve_paid_api_calls:
        sys.exit("Refusing to call the API: pass --i-approve-paid-api-calls once the spend is approved.")

    import anthropic
    client = anthropic.Anthropic()
    key = [json.loads(l) for l in (ROOT / "eval" / "key" / "answers.jsonl").read_text().splitlines()]
    out = ROOT / "eval" / "runs" / a.run_name
    out.mkdir(parents=True, exist_ok=True)
    for r in sel:
        arm, world = r["arm"], r["world"]
        dst = out / f"{arm}__{world}.txt"
        if dst.exists():
            continue
        try:
            if arm == "tools":
                text, usage = run_tools(client, a.model, a.effort, world, [q for q in key if q["world"] == world])
            else:
                text, usage = run_dump(client, a.model, a.effort, (PACK / "prompts" / f"{arm}__{world}.txt").read_text())
        except anthropic.RateLimitError as e:
            sys.exit(f"rate limited ({e.response.headers.get('retry-after', '?')}s); re-run to resume")
        except anthropic.APIStatusError as e:
            print(f"{arm}/{world}: API error {e.status_code}: {e.message}")
            continue
        except anthropic.APIConnectionError as e:
            sys.exit(f"network error: {e}")
        if usage.get("stop_reason") == "refusal":
            print(f"{arm}/{world}: refused by safety classifier; recorded, not retried")
        dst.write_text(text)
        dst.with_suffix(".usage.json").write_text(json.dumps(usage))
        print(f"{arm}/{world}: in={usage['input_tokens']} out={usage['output_tokens']} tools={usage['tool_calls']}")
    print(f"done -> {out}; grade with: ./run.sh experiments/eval_grade.py {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
