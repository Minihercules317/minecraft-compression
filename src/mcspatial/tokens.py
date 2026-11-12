"""Token counting.

IMPORTANT: none of these is the tokenizer of a current Claude model. Anthropic
does not publish it; exact counts need `POST /v1/messages/count_tokens` (see
scripts/count_tokens_anthropic.py, which is NOT run automatically). The three
local tokenizers below are *proxies*, used to (a) rank encodings and (b) check
that a ranking is not an artefact of one particular BPE vocabulary:

  cl100k         OpenAI cl100k_base (GPT-4 era)              via tiktoken
  o200k          OpenAI o200k_base  (GPT-4o era)             via tiktoken
  claude_legacy  Anthropic's published Claude-2-era tokenizer (65k BPE vocab),
                 vendored at vendor/claude-legacy-tokenizer.json. Superseded by
                 the Claude 3+ tokenizers; kept only as an Anthropic-family proxy.

Anthropic's docs say tiktoken undercounts current Claude models by roughly
15-20% on prose and more on code-like text, so treat absolute numbers as lower
bounds and relative comparisons as hypotheses to confirm with count_tokens.
"""
from __future__ import annotations

import functools
import pathlib

PROXIES = ("cl100k", "o200k", "claude_legacy")
PRIMARY = "o200k"
_VENDOR = pathlib.Path(__file__).resolve().parents[2] / "vendor" / "claude-legacy-tokenizer.json"


@functools.lru_cache(maxsize=None)
def _enc(name: str):
    if name in ("cl100k", "o200k"):
        import tiktoken
        e = tiktoken.get_encoding(name + "_base")
        return lambda s: e.encode_ordinary(s)
    if name == "claude_legacy":
        from tokenizers import Tokenizer
        t = Tokenizer.from_file(str(_VENDOR))
        return lambda s: t.encode(s, add_special_tokens=False).ids
    raise KeyError(name)


def available() -> list[str]:
    out = []
    for p in PROXIES:
        try:
            _enc(p)
            out.append(p)
        except Exception:
            pass
    return out


def count(text: str, proxy: str = PRIMARY) -> int:
    return len(_enc(proxy)(text))


def count_all(text: str) -> dict[str, int]:
    return {p: count(text, p) for p in available()}


def pieces(text: str, proxy: str = PRIMARY) -> list[str]:
    """Token strings, for inspecting how a snippet is split."""
    if proxy == "claude_legacy":
        from tokenizers import Tokenizer
        return Tokenizer.from_file(str(_VENDOR)).encode(text, add_special_tokens=False).tokens
    import tiktoken
    e = tiktoken.get_encoding(proxy + "_base")
    return [e.decode([t]) for t in e.encode_ordinary(text)]
