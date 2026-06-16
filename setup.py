#!/usr/bin/env python3
"""Drop a configured .luarc.json into a Psych mod folder so the sumneko Lua
extension picks up the LuaProxy definitions.

Usage:
    python setup.py <path-to-mod-folder-or-workspace>

Example:
    python setup.py "C:/Users/me/Downloads/PsychEngine/mods/My Mod"

This points the workspace at THIS checkout of psych-luadefs (library/ +
plugin.lua) using an absolute path, so you can keep the defs anywhere.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "templates" / ".luarc.json"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2

    target = Path(argv[1]).expanduser().resolve()
    if not target.is_dir():
        print(f"error: not a directory: {target}")
        return 1

    raw = TEMPLATE.read_text(encoding="utf-8")
    # Forward slashes are valid in JSON and on Windows; avoids escaping.
    defs_path = HERE.as_posix()
    raw = raw.replace("__PSYCH_LUADEFS__", defs_path)

    # Validate it parses before writing.
    json.loads(raw)

    out = target / ".luarc.json"
    if out.exists():
        print(f"note: overwriting existing {out}")
    out.write_text(raw, encoding="utf-8")
    print(f"wrote {out}")
    print("Open that folder in VS Code (with the 'Lua' extension by sumneko) "
          "and you'll get completion + typechecking.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
