"""Exact Claude token counts for every encoding, via POST /v1/messages/count_tokens.

NOT run as part of this research (no credentials were available and the brief
forbids unapproved API use). count_tokens does not generate anything; Anthropic
documents it as free of charge but rate-limited - confirm that for your account
before running. It still sends the (synthetic) world text to the API, so it
needs --i-approve-api-calls.

  uv pip install --python .venv/bin/python anthropic
  ./run.sh scripts/count_tokens_anthropic.py --sizes S M --i-approve-api-calls

Writes results/claude_tokens.md: real counts next to the three proxy counts and
the proxy/real ratio per encoder, which is what tells us whether the proxy
RANKINGS in results/bench_*.md survive on the real tokenizer. Counts are
model-specific: pass the model you will actually use.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mcspatial import tokens                                     # noqa: E402
from mcspatial.encoders import all_encoders, variant_encoders    # noqa: E402
from mcspatial.generators import GENERATORS, make                # noqa: E402
from mcspatial.priorart import prior_art_encoders                # noqa: E402

SKIP = {"json_naive", "json_sparse", "coords"}                   # huge and uninformative


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--sizes", nargs="+", default=["S"])
    ap.add_argument("--worlds", nargs="+", default=list(GENERATORS))
    ap.add_argument("--i-approve-api-calls", action="store_true")
    a = ap.parse_args()
    if not a.i_approve_api_calls:
        sys.exit("Refusing to call the API: pass --i-approve-api-calls.")
    import anthropic
    client = anthropic.Anthropic()

    def real(text: str) -> int:
        return client.messages.count_tokens(model=a.model, messages=[{"role": "user", "content": text}]).input_tokens

    base = real("x")                                             # per-request framing overhead to subtract
    L = [f"# Exact token counts, model `{a.model}`\n",
         "| world | encoder | claude | o200k | cl100k | claude_legacy | claude / o200k |", "|---|---|---:|---:|---:|---:|---:|"]
    for size in a.sizes:
        for kind in a.worlds:
            w = make(kind, size)
            for enc in all_encoders() + variant_encoders() + prior_art_encoders():
                if enc.name in SKIP:
                    continue
                text = enc.encode(w)
                c = real(text) - base + 1
                p = tokens.count_all(text)
                L.append(f"| {w.name} | {enc.name} | {c:,} | {p['o200k']:,} | {p['cl100k']:,} | "
                         f"{p['claude_legacy']:,} | {c / p['o200k']:.2f} |")
                print(L[-1], flush=True)
    (ROOT / "results" / "claude_tokens.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
