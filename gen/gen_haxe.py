#!/usr/bin/env python3
"""Generate LuaCATS @class stubs from Haxe source for the LuaProxy object graph.

Starting from a curated set of root classes (PlayState, the common Flixel types,
engine helpers), this BFS-crawls the Haxe source — following `extends` parents
and public member types — and emits, for each class:

  * an instance type  `---@class Name : Base`        (public vars + methods)
  * a class/static type `---@class Name__class`        (statics + `new`)

`game`/`instance` are typed `PlayState`; `import('pkg.Class')` is mapped to the
matching `Name__class` by plugin.lua via the generated `classlist.lua`.

Type names are the SIMPLE Haxe name (e.g. `FlxSprite`), so a field typed
`Character` lines up with `---@class Character`. Collisions across packages are
rare in the curated graph and logged.

Usage:
    python gen/gen_haxe.py [--engine PATH] [--max N]
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from common import (
    DEFAULT_ENGINE,
    GENERATED_HEADER,
    LIBRARY,
    ROOT,
    fun_type,
    haxe_type_to_lua,
    is_plain_ident,
    lua_param_annotations,
    lua_param_names,
    match_brace,
    match_paren,
    parse_params,
    split_top_level,
    strip_comments,
)

# Where `game.*` / `import()` most often land. The crawl expands outward from
# here following extends-parents and public member types.
ROOTS = [
    "states.PlayState",
    "backend.MusicBeatState",
    "objects.Character",
    "objects.Note",
    "objects.StrumNote",
    "backend.Conductor",
    "backend.ClientPrefs",
    "backend.Paths",
    "flixel.FlxG",
    "flixel.FlxSprite",
    "flixel.FlxObject",
    "flixel.FlxBasic",
    "flixel.FlxCamera",
    "flixel.FlxState",
    "flixel.text.FlxText",
    "flixel.group.FlxGroup",
    "flixel.group.FlxSpriteGroup",
    "flixel.tweens.FlxTween",
    "flixel.tweens.FlxEase",
    "flixel.util.FlxTimer",
    "flixel.util.FlxColor",
    "flixel.math.FlxPoint",
    "flixel.math.FlxMath",
    "flixel.sound.FlxSound",
    "flixel.animation.FlxAnimationController",
]

LUA_PRIMITIVES = {"string", "integer", "number", "boolean", "nil", "any"}

TYPE_DECL = re.compile(
    r"(?:^|\s)(class|interface|abstract|enum|typedef)\s+([A-Za-z_]\w*)"
)
MEMBER_RE = re.compile(
    r"(?P<mods>(?:@:[\w.]+(?:\([^)]*\))?\s+|public\s+|private\s+|static\s+|inline\s+|"
    r"final\s+|override\s+|dynamic\s+|extern\s+|overload\s+|macro\s+)*)"
    r"(?P<kind>var|function|final)\s+(?P<name>[A-Za-z_]\w*)"
)


@dataclass
class Member:
    name: str
    is_static: bool
    is_method: bool
    lua_type: str = "any"           # for vars / return type
    params: list = field(default_factory=list)


@dataclass
class ClassInfo:
    simple: str
    dotted: str
    kind: str
    base: str | None
    members: list[Member]
    has_public_new: bool
    new_params: list = field(default_factory=list)


def build_index(dirs: list[Path]) -> dict[str, Path]:
    """Map both 'Simple' and 'pkg.Simple' names -> source file."""
    index: dict[str, Path] = {}
    for d in dirs:
        if not d.is_dir():
            continue
        for hx in d.rglob("*.hx"):
            try:
                text = strip_comments(hx.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            pkg_m = re.search(r"^\s*package\s+([\w.]+)?\s*;", text, re.M)
            pkg = (pkg_m.group(1) if pkg_m and pkg_m.group(1) else "") if pkg_m else ""
            for _, name in TYPE_DECL.findall(text):
                index.setdefault(name, hx)
                dotted = f"{pkg}.{name}" if pkg else name
                index.setdefault(dotted, hx)
    return index


def find_type_block(text: str, simple: str):
    """Return (decl_start, body_text, base) for `class simple ...` or None."""
    for m in re.finditer(rf"\b(class|interface|abstract|enum|typedef)\s+{re.escape(simple)}\b", text):
        kind = m.group(1)
        # Find the body opening brace after the (possibly multi-line) header.
        brace = text.find("{", m.end())
        if brace == -1:
            continue
        header = text[m.end():brace]
        base_m = re.search(r"\bextends\s+([\w.]+)", header)
        base = base_m.group(1).split(".")[-1] if base_m else None
        close = match_brace(text, brace)
        if close == -1:
            continue
        return kind, text[brace + 1:close], base
    return None


def parse_return_type(text: str, after: int) -> tuple[str, int]:
    """Read a `:Type` after a function's param list. Returns (type, end_index)."""
    i = after
    n = len(text)
    while i < n and text[i] in " \t\r\n":
        i += 1
    if i < n and text[i] == ":":
        i += 1
        start = i
        depth = 0
        while i < n:
            c = text[i]
            if c in "<({[":
                depth += 1
            elif c in ">)}]":
                depth -= 1
            elif depth == 0 and (c in "{;=" or c == "\n"):
                break
            i += 1
        return text[start:i].strip(), i
    return "Void", i


def parse_class(simple: str, dotted: str, path: Path) -> ClassInfo | None:
    text = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
    blk = find_type_block(text, simple)
    if not blk:
        return None
    kind, body, base = blk

    members: list[Member] = []
    has_new = False
    new_params: list = []

    for m in MEMBER_RE.finditer(body):
        mods = m.group("mods") or ""
        if "public" not in mods:
            continue  # only expose the public API surface
        is_static = "static" in mods
        name = m.group("name")
        is_method = m.group("kind") == "function"

        if is_method:
            paren = body.find("(", m.end())
            if paren == -1:
                continue
            close = match_paren(body, paren)
            if close == -1:
                continue
            params = parse_params(body[paren + 1:close])
            ret, _ = parse_return_type(body, close + 1)
            if name == "new":
                has_new = True
                new_params = params
                continue
            members.append(Member(name, is_static, True,
                                  lua_type=haxe_type_to_lua(ret), params=params))
        else:
            # var/final:  name(get,set)? : Type  (= default)?
            rest = body[m.end():]
            # skip property accessors like (get, set)
            rest = re.sub(r"^\s*\([^)]*\)", "", rest)
            tm = re.match(r"\s*:\s*([^=;{]+)", rest)
            lua_t = haxe_type_to_lua(tm.group(1).strip()) if tm else "any"
            members.append(Member(name, is_static, False, lua_type=lua_t))

    # Dedupe by (name, static): Haxe property getters/setters and conditional
    # re-declarations can surface the same member twice -> duplicate-doc-field.
    seen: set[tuple[str, bool]] = set()
    deduped: list[Member] = []
    for mem in members:
        key = (mem.name, mem.is_static)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(mem)

    return ClassInfo(simple, dotted, kind, base, deduped, has_new, new_params)


def referenced_types(ci: ClassInfo) -> set[str]:
    out: set[str] = set()
    if ci.base:
        out.add(ci.base)
    for mem in ci.members:
        out.add(_base_type_name(mem.lua_type))
        for p in mem.params:
            out.add(_base_type_name(p.lua_type))
    for p in ci.new_params:
        out.add(_base_type_name(p.lua_type))
    return {t for t in out if t and t not in LUA_PRIMITIVES}


def _base_type_name(lua_type: str) -> str:
    t = lua_type.replace("[]", "")
    m = re.match(r"table<[^,]+,\s*(.+)>", t)
    if m:
        t = m.group(1)
    return t.strip()


def sanitize(name: str) -> str:
    return "_" + re.sub(r"\W", "_", name)


def emit(classes: dict[str, ClassInfo], importable: dict[str, str], engine_name: str):
    out = [GENERATED_HEADER.format(tool="gen_haxe", engine=engine_name)]
    out.append(f"-- {len(classes)} classes crawled from the LuaProxy object graph.\n\n")

    emitted_names: set[str] = set()
    referenced: set[str] = set()

    for simple in sorted(classes):
        ci = classes[simple]
        emitted_names.add(simple)
        referenced |= referenced_types(ci)
        # Pure-annotation classes: NO `local` tables and NO `function` defs.
        # Lua chunks cap at 200 locals, so a `local _X = {}` per class blows up
        # the whole file once there are ~100 classes. Declaring everything with
        # `---@class` / `---@field` (methods as `fun(...)` field types) needs zero
        # locals and scales without limit. A keyword/non-ident name uses the
        # quoted index form `---@field ['name'] <type>`.

        def field_name(name: str) -> str:
            return name if is_plain_ident(name) else f"['{name}']"

        def emit_member(mem: Member, instance: bool):
            if mem.is_method:
                ft = fun_type(mem.params, mem.lua_type, with_self=instance)
                out.append(f"---@field {field_name(mem.name)} {ft}\n")
            else:
                out.append(f"---@field {field_name(mem.name)} {mem.lua_type}\n")

        # ---- instance type ----
        base = f" : {ci.base}" if ci.base and ci.base != simple else ""
        out.append(f"---@class {simple}{base}\n")
        for mem in ci.members:
            if not mem.is_static:
                emit_member(mem, instance=True)
        out.append("\n")

        # ---- static / class-proxy type ----
        base_cls = f" : {ci.base}__class" if ci.base and ci.base != simple else ""
        out.append(f"---@class {simple}__class{base_cls}\n")
        if ci.has_public_new:
            ft = fun_type(ci.new_params, simple, with_self=False)
            out.append(f"---@field new {ft}\n")
        for mem in ci.members:
            if mem.is_static:
                emit_member(mem, instance=False)
        out.append("\n")

    # Stub out any referenced-but-unparsed type names so annotations don't dangle.
    missing = sorted(referenced - emitted_names - LUA_PRIMITIVES)
    if missing:
        out.append("-- Opaque stubs for referenced types we didn't expand.\n")
        for name in missing:
            out.append(f"---@class {name}\n")
            out.append(f"---@class {name}__class\n")
    out.append("\n")

    dest = LIBRARY / "haxe" / "classes.generated.lua"
    dest.write_text("".join(out), encoding="utf-8")
    print(f"wrote {dest} ({len(classes)} classes, {len(missing)} opaque stubs)")

    # classlist.lua: importable dotted path -> simple type name (for plugin.lua).
    cl = ["-- AUTO-GENERATED by gen_haxe. Maps import() paths to class types.\n",
          "return {\n"]
    for dotted in sorted(importable):
        cl.append(f'    ["{dotted}"] = "{importable[dotted]}",\n')
    cl.append("}\n")
    (ROOT / "classlist.lua").write_text("".join(cl), encoding="utf-8")
    print(f"wrote {ROOT / 'classlist.lua'} ({len(importable)} importable paths)")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", type=Path, default=DEFAULT_ENGINE)
    ap.add_argument("--max", type=int, default=600, help="cap on crawled classes")
    args = ap.parse_args(argv)

    engine: Path = args.engine.resolve()
    src = engine / "source"
    if not src.is_dir():
        print(f"error: no source/ under engine path: {engine}")
        return 1

    haxelib = engine / ".haxelib"
    search_dirs = [src]
    for libname in ("flixel", "flixel-addons"):
        d = haxelib / libname
        if d.is_dir():
            search_dirs += list(d.iterdir())  # version subfolders

    print("indexing Haxe sources...")
    index = build_index(search_dirs)
    print(f"  indexed {len(index)} type keys")

    classes: dict[str, ClassInfo] = {}     # simple -> ClassInfo
    importable: dict[str, str] = {}        # dotted -> simple
    collisions: list[str] = []

    queue = deque(ROOTS)
    while queue and len(classes) < args.max:
        key = queue.popleft()
        path = index.get(key)
        if path is None:
            continue
        simple = key.split(".")[-1]
        if simple in classes:
            continue
        ci = parse_class(simple, key, path)
        if ci is None:
            continue
        if simple in classes:
            collisions.append(simple)
        classes[simple] = ci

        # record importable dotted path (use the dotted key if it had a package)
        dotted = key if "." in key else simple
        if dotted in importable and importable[dotted] != simple:
            collisions.append(dotted)
        importable[dotted] = simple

        # enqueue parent + referenced types that we can resolve
        for ref in referenced_types(ci):
            if ref not in classes and ref in index:
                queue.append(ref)

    # Safety net: every ROOT must yield a usable type even if its .hx didn't
    # parse (e.g. Haxe regex literals confuse the brace matcher). Emit an empty
    # class so `import(...)`/preset globals never dangle as undefined types.
    for root in ROOTS:
        simple = root.split(".")[-1]
        if simple not in classes:
            classes[simple] = ClassInfo(simple, root, "class", None, [], False, [])
            print(f"  warn: '{root}' did not parse; emitting empty stub")
        importable.setdefault(root, simple)

    emit(classes, importable, engine.name)
    if collisions:
        print(f"  note: {len(collisions)} name collisions (last wins): "
              f"{', '.join(sorted(set(collisions))[:10])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
