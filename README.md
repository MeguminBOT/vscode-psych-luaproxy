# psych-luadefs

IntelliSense + type-checking for **LuaProxy** scripting in this Psych Engine fork.

Gives modders editor support for the modern proxy API — `game.boyfriend.x`,
`import('flixel.FlxSprite')`, the ~218 classic callbacks (`getProperty`,
`makeLuaSprite`, …), and every lifecycle hook (`onCreate`, `onUpdate`, …) — by
feeding generated type definitions to the **sumneko Lua Language Server**.

```lua
function onCreatePost()
    game.boyfriend.x = game.boyfriend.x + 50   -- game:PlayState, boyfriend:Character, x:number
    local FlxSprite = import('flixel.FlxSprite')
    local spr = FlxSprite.new(0, 0)            -- typed: spr:FlxSprite
    spr:loadGraphic(Paths.image('menuBG'))     -- method + arg completion
    game:add(spr)
end
```

You get: completion, hover docs, go-to-definition, and warnings for typos /
undefined fields / undefined globals — including the **Lua-specific** callback
signatures (e.g. `goodNoteHit(id, noteData, noteType, isSustainNote)`, which
differ from what HScript receives).

## How it works

There is **no custom language server**. The product is a set of LuaCATS
(`---@`-annotated) stub files plus a small LuaLS plugin:

| Piece | What it is |
|-------|-----------|
| `library/proxy.lua`, `library/lifecycle.lua` | Hand-written core: `game`, `import`, `getVar`/`setVar`, `FlxG`, `Paths`, and every lifecycle hook with the **Lua** arg signatures. |
| `library/callbacks.generated.lua` | The classic string callbacks, generated from `Lua_helper.add_callback(...)`. |
| `library/haxe/classes.generated.lua` | `---@class` stubs for the object graph reachable via `game.*` / `import()`, crawled from the engine + Flixel Haxe source. |
| `plugin.lua` + `classlist.lua` | Maps each `import('pkg.Class')` call to its type — annotations alone can't turn a string literal into a type, so the plugin injects an inline cast at parse time. |

## Setup (modders)

1. Install the **Lua** extension by *sumneko* in VS Code.
2. Clone this repo somewhere.
3. Point your mod folder at it:
   ```sh
   python setup.py "C:/path/to/PsychEngine/mods/My Mod"
   ```
   This writes a `.luarc.json` into that folder referencing this checkout.
4. Open the mod folder in VS Code. Done.

(Prefer manual setup? Copy `templates/.luarc.json`, replace `__PSYCH_LUADEFS__`
with the absolute path to this checkout, and drop it in your workspace root.)

## Regenerating the definitions (maintainers)

The generated files are committed, but regenerate them whenever the engine API
changes. Requires **Python 3.10+** (no Node needed):

```sh
python gen/gen_callbacks.py --engine /path/to/FNF-PsychEngine
python gen/gen_haxe.py      --engine /path/to/FNF-PsychEngine
```

`--engine` defaults to `../FNF-PsychEngine`. `gen_haxe.py` also reads Flixel from
the engine's `.haxelib/`. Add more root classes to crawl in `gen/gen_haxe.py`
(`ROOTS`).

### Validating

Use the language server headlessly (the binary ships with the VS Code Lua
extension):

```sh
lua-language-server --check ./library --checklevel=Warning   # defs must be clean
lua-language-server --check .         --checklevel=Warning   # checks examples/ too
```

`examples/smoke_test.lua` exercises the whole surface and is expected to report
exactly one problem — the intentional `game:noSuchMethod()`.

## Limitations

- **Generics are erased to `any`** (e.g. `FlxTypedGroup<Note>.members[i]` is
  `any`). The proxy API itself is dynamic, so this matches runtime reality.
- **Enum-abstracts** (`FlxColor`, `FlxAxes`) can't be `import()`ed — same as the
  engine. Colors are plain ints.
- Type names use the **simple** Haxe name; cross-package name collisions are rare
  in the crawled graph and logged at generation time (last wins).
- A class whose `.hx` fails to parse falls back to an empty (but valid) stub.

## License

MIT (definitions are derived from the engine's public API surface).
