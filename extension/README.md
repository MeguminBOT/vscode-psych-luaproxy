# Psych Engine (LuaProxy) — VS Code extension

Optional marketplace wrapper around the [psych-luadefs](../README.md)
definitions. Instead of running `setup.py` per mod folder, this extension bundles
the defs and auto-configures the sumneko Lua server when you open a Psych mod.

> **Status: build-later.** This folder is scaffolded but not built — it needs
> Node.js (not currently installed in this environment). The defs work today
> without it via `../setup.py`; this is purely a packaging convenience.

## Building (once Node is installed)

```sh
cd extension
npm install
python bundle.py        # mirror ../library, ../plugin.lua, ../classlist.lua -> ./defs
npm run compile
npm run package         # produces psych-luaproxy-x.y.z.vsix
```

Install the `.vsix` via *Extensions ▸ … ▸ Install from VSIX*, or publish with
`vsce publish` (set a real `publisher` in `package.json` first).

## What it does

- Depends on the **sumneko.lua** extension.
- On opening a workspace that contains `.lua` files, sets (workspace scope):
  - `Lua.workspace.library` += bundled `defs/library`
  - `Lua.runtime.plugin` = bundled `defs/plugin.lua`
  - `Lua.runtime.version` = `LuaJIT`
  - `Lua.diagnostics.globals` += `game`, `import`, …
- Adds command **“Psych LuaProxy: Enable definitions for this workspace”** to do
  the same on demand.
