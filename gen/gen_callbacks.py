#!/usr/bin/env python3
"""Generate LuaCATS stubs for the classic string-based PsychLua callbacks.

Scans source/psychlua/*.hx for `Lua_helper.add_callback(lua, "name", function(...))`
registrations and emits library/callbacks.generated.lua with a typed global
function for each one.

Usage:
    python gen/gen_callbacks.py [--engine PATH]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from common import (
    DEFAULT_ENGINE,
    GENERATED_HEADER,
    LIBRARY,
    lua_param_annotations,
    lua_param_names,
    match_paren,
    parse_params,
)

# These live in proxy.lua (hand-written, richer docs) — don't re-emit them.
SKIP = {"getVar", "setVar", "removeVar", "import"}

ADD_CB = re.compile(r'Lua_helper\.add_callback\s*\(\s*lua\s*,\s*"([^"]+)"\s*,\s*function')


def find_callbacks(engine: Path):
    """Yield (name, params, source_file, line) for each add_callback registration."""
    src_dir = engine / "source" / "psychlua"
    for hx in sorted(src_dir.glob("*.hx")):
        text = hx.read_text(encoding="utf-8", errors="replace")
        for m in ADD_CB.finditer(text):
            name = m.group(1)
            # Find the '(' that opens the function's parameter list.
            paren = text.find("(", m.end())
            if paren == -1:
                continue
            close = match_paren(text, paren)
            if close == -1:
                continue
            param_src = text[paren + 1:close]
            line = text.count("\n", 0, m.start()) + 1
            yield name, parse_params(param_src), hx.name, line


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", type=Path, default=DEFAULT_ENGINE)
    args = ap.parse_args(argv)

    engine: Path = args.engine.resolve()
    if not (engine / "source" / "psychlua").is_dir():
        print(f"error: no source/psychlua under engine path: {engine}")
        return 1

    seen: dict[str, tuple] = {}
    for name, params, fname, line in find_callbacks(engine):
        if name in SKIP:
            continue
        # Last registration wins (matches engine override order well enough).
        seen[name] = (params, fname, line)

    out = [GENERATED_HEADER.format(tool="gen_callbacks", engine=engine.name)]
    out.append(f"-- {len(seen)} classic callbacks.\n\n")

    for name in sorted(seen):
        params, fname, line = seen[name]
        sig = ", ".join(
            f"{'?' if p.optional else ''}{p.name}:{p.lua_type}" for p in params
        )
        out.append(f"--- Classic PsychLua callback. Defined in {fname}:{line}.\n")
        out.append(f"--- Haxe signature: `{name}({sig})`\n")
        for ann in lua_param_annotations(params):
            out.append(ann + "\n")
        out.append("---@return any\n")
        out.append(f"function {name}({lua_param_names(params)}) end\n\n")

    dest = LIBRARY / "callbacks.generated.lua"
    dest.write_text("".join(out), encoding="utf-8")
    print(f"wrote {dest} ({len(seen)} callbacks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
