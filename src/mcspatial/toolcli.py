"""Command-line front end for the query tools, so any agent harness can call them.

  ./run.sh -m mcspatial.toolcli <world> <tool> '<json args>'
  ./run.sh -m mcspatial.toolcli <world> --list

<world> is a name in eval/pack/worlds/ (e.g. factory) or a path to a .npz world.
"""
from __future__ import annotations

import json
import pathlib
import sys

from .store import SectionStore
from .tools import TOOL_DEFS, Toolbox
from .world import load_world

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = pathlib.Path(argv[0])
    if not path.exists():
        path = ROOT / "eval" / "pack" / "worlds" / f"{argv[0]}.npz"
    if argv[1] == "--list":
        for t in TOOL_DEFS:
            print(f"{t['name']}({', '.join(t['input_schema']['properties'])}): {t['description']}")
        return 0
    if argv[1] not in {t["name"] for t in TOOL_DEFS}:
        print(f"error: unknown tool {argv[1]!r}; use --list")
        return 2
    args = json.loads(argv[2]) if len(argv) > 2 else {}
    print(Toolbox(SectionStore.from_world(load_world(path))).call(argv[1], args))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
