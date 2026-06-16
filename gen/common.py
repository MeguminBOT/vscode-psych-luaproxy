"""Shared helpers for the psych-luadefs generators.

Both generators parse Haxe source with light regex/scanning (not a full Haxe
parser) and emit LuaCATS (`---@`-annotated Lua) stub files that the sumneko Lua
language server consumes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# psych-luadefs/  (parent of gen/)
ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "library"

# Default engine checkout, overridable via --engine on the CLI.
DEFAULT_ENGINE = ROOT.parent / "FNF-PsychEngine"


# --------------------------------------------------------------- type mapping --

# Plain Haxe scalar -> Lua type.
_SCALAR = {
    "String": "string",
    "Int": "integer",
    "UInt": "integer",
    "Float": "number",
    "Bool": "boolean",
    "Void": "nil",
    "Dynamic": "any",
    "Any": "any",
}


def haxe_type_to_lua(t: str | None) -> str:
    """Best-effort map of a Haxe type expression to a LuaCATS type string."""
    if not t:
        return "any"
    t = t.strip()

    # Null<T> -> T (optionality is handled separately on the param).
    m = re.fullmatch(r"Null<(.+)>", t)
    if m:
        return haxe_type_to_lua(m.group(1))

    # Array<T> -> T[]
    m = re.fullmatch(r"Array<(.+)>", t)
    if m:
        return f"{haxe_type_to_lua(m.group(1))}[]"

    # Map<K,V> / StringMap etc. -> table<K,V>
    m = re.fullmatch(r"(?:Map|haxe\.ds\.\w*Map)<\s*([^,]+),\s*(.+)>", t)
    if m:
        return f"table<{haxe_type_to_lua(m.group(1))}, {haxe_type_to_lua(m.group(2))}>"

    if t in _SCALAR:
        return _SCALAR[t]

    # A class/enum reference: keep only the last path segment as the type name.
    # The class generator emits classes under their simple name, so this lines up
    # for engine/Flixel types and degrades to a named (possibly-undefined-but-
    # harmless once generated) class otherwise.
    simple = t.split(".")[-1]
    # Strip any remaining generic params we didn't special-case.
    simple = re.sub(r"<.*>", "", simple)
    # A bare single-uppercase-letter name (optionally with a digit) is almost
    # always a Haxe generic type parameter (T, K, V, T1, …), not a real class.
    # We can't model generics, so treat them as `any` rather than emitting a
    # phantom type that triggers false "cannot assign X to parameter T" errors.
    if re.fullmatch(r"[A-Z]\d?", simple):
        return "any"
    if re.fullmatch(r"[A-Za-z_]\w*", simple):
        return simple
    return "any"


LUA_KEYWORDS = {
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function",
    "goto", "if", "in", "local", "nil", "not", "or", "repeat", "return", "then",
    "true", "until", "while",
}


def safe_ident(name: str) -> str:
    """Avoid emitting a Lua reserved word as an identifier."""
    return name + "_" if name in LUA_KEYWORDS else name


def is_plain_ident(name: str) -> bool:
    """True if `name` can be written bare in Lua (valid ident, not a keyword)."""
    return bool(re.fullmatch(r"[A-Za-z_]\w*", name)) and name not in LUA_KEYWORDS


@dataclass
class Param:
    name: str
    lua_type: str
    optional: bool


def parse_params(param_src: str) -> list[Param]:
    """Parse a Haxe function parameter list (the text between the parens)."""
    param_src = param_src.strip()
    if not param_src:
        return []

    params: list[Param] = []
    for raw in split_top_level(param_src, ","):
        raw = raw.strip()
        if not raw:
            continue
        optional = raw.startswith("?")
        if optional:
            raw = raw[1:].strip()

        # name : Type = default   (Type and default both optional)
        m = re.match(r"(\w+)\s*(?::\s*([^=]+?))?\s*(?:=\s*(.+))?$", raw)
        if not m:
            continue
        name, htype, default = m.group(1), m.group(2), m.group(3)
        if default is not None:
            optional = True
        params.append(Param(safe_ident(name), haxe_type_to_lua(htype), optional))
    return params


def split_top_level(s: str, sep: str) -> list[str]:
    """Split `s` on `sep`, ignoring separators nested in (), [], <>, {} or quotes."""
    out, depth, buf = [], 0, []
    quote = None
    for ch in s:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "([<{":
            depth += 1
            buf.append(ch)
        elif ch in ")]>}":
            depth -= 1
            buf.append(ch)
        elif ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def strip_comments(text: str) -> str:
    """Remove // and /* */ comments while preserving string/char literals.

    Replaces comment bodies with spaces so source offsets/line counts are kept.
    """
    out = []
    i, n = 0, len(text)
    quote = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch == "~" and i + 1 < n and text[i + 1] == "/":
            # Haxe regex literal ~/.../flags — neutralize (it may contain stray
            # quotes/braces, e.g. ~/[.,'"]/g, that would derail the scanners).
            out.append("  ")
            i += 2
            while i < n and text[i] != "/":
                if text[i] == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            if i < n:  # closing '/'
                out.append(" ")
                i += 1
            while i < n and text[i].isalpha():  # flags (g, i, m, s, u)
                out.append(" ")
                i += 1
        elif ch in "\"'":
            quote = ch
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            out.append("  ")
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def match_brace(text: str, open_idx: int) -> int:
    """Index of the '}' matching the '{' at open_idx (text should be comment-free)."""
    depth = 0
    i, n = open_idx, len(text)
    quote = None
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def match_paren(text: str, open_idx: int) -> int:
    """Given the index of an opening '(', return the index of its matching ')'.

    Skips parens inside Haxe string/char literals. Returns -1 if unbalanced.
    """
    depth = 0
    i = open_idx
    quote = None
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def lua_param_annotations(params: list[Param]) -> list[str]:
    lines = []
    for p in params:
        opt = "?" if p.optional else ""
        lines.append(f"---@param {p.name}{opt} {p.lua_type}")
    return lines


def lua_param_names(params: list[Param]) -> str:
    return ", ".join(p.name for p in params)


def fun_type(params: list[Param], ret: str, with_self: bool) -> str:
    """Build a LuaCATS `fun(...)` type, used for members whose name is a keyword
    and so must be declared via `---@field ['name'] <type>` instead of a def."""
    parts = ["self"] if with_self else []
    for p in params:
        opt = "?" if p.optional else ""
        parts.append(f"{p.name}{opt}: {p.lua_type}")
    sig = f"fun({', '.join(parts)})"
    if ret and ret != "nil":
        sig += f": {ret}"
    return sig


GENERATED_HEADER = (
    "---@meta\n"
    "-- AUTO-GENERATED by psych-luadefs ({tool}). Do not edit by hand.\n"
    "-- Regenerate with: python gen/{tool}.py\n"
    "-- Engine: {engine}\n\n"
)
