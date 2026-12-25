#!/usr/bin/env python3
"""Run a command once for every skill or plugin in the inventory.

    each.py inventory.json skill|plugin -- command [args]

The folder of each item is appended to the command. Every item is run; the
exit status is 1 if any run failed or if there was nothing to run.
"""
import json
import os
import subprocess
import sys
from pathlib import Path


def items(inventory, kind):
    if kind == "plugin":
        return [p["path"] for p in inventory["plugins"]]
    return [os.path.dirname(s) for p in inventory["plugins"] for s in p["skills"]]


def main(argv):
    if len(argv) < 4 or argv[1] not in ("skill", "plugin") or argv[2] != "--":
        print(__doc__, file=sys.stderr)
        return 2
    targets = items(json.loads(Path(argv[0]).read_text(encoding="utf-8")), argv[1])
    failed = [t for t in targets if subprocess.run(argv[3:] + [t]).returncode != 0]
    print(f"{len(targets)} {argv[1]}(s), {len(failed)} failed: {' '.join(failed)}")
    return 1 if failed or not targets else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
