#!/usr/bin/env python3
"""Copy the generated definitions into the extension so they can be packaged.

The defs live at the repo root (../library, ../plugin.lua, ../classlist.lua);
a .vsix can only ship files inside the extension folder, so mirror them into
extension/defs/ before `vsce package`.
"""
import shutil
from pathlib import Path

EXT = Path(__file__).resolve().parent
REPO = EXT.parent
DEFS = EXT / "defs"


def main() -> int:
    if DEFS.exists():
        shutil.rmtree(DEFS)
    (DEFS / "library").mkdir(parents=True)

    shutil.copytree(REPO / "library", DEFS / "library", dirs_exist_ok=True)
    for f in ("plugin.lua", "classlist.lua"):
        src = REPO / f
        if src.exists():
            shutil.copy2(src, DEFS / f)
        else:
            print(f"warning: {src} not found — run the generators first")

    print(f"bundled defs into {DEFS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
