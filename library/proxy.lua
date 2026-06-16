---@meta
-- Core LuaProxy globals: the live-object bridge into the running game.
--
-- The proxy presets only a FEW globals on the Lua side: `game`/`instance`,
-- `import`, `getVar`/`setVar`/`removeVar`, plus `FlxG` and `Paths`. Everything
-- else you `import(...)` yourself.
--
-- Source of truth: source/psychlua/LuaProxy.hx, source/psychlua/FunkinLua.hx.
-- (Types like PlayState/FlxG__class are provided by library/haxe/classes.generated.lua.)

--- The active PlayState. Read/assign fields with `.`, call methods with `:`.
--- ```lua
--- game.health = 2
--- game.boyfriend.x = game.boyfriend.x + 50
--- game:endSong()
--- ```
---@type PlayState
game = nil

--- Alias for `game` — the active PlayState/state.
---@type PlayState
instance = nil

--- Preset global: Flixel's main class (static state — `FlxG.width`, `FlxG.sound`,
--- `FlxG.timeScale`, …). No `import` needed; it's always available.
---@type FlxG__class
FlxG = nil

--- Preset global: Psych's static asset helper (`Paths.image(...)`,
--- `Paths.getSparrowAtlas(...)`, `Paths.sound(...)`, …). No `import` needed.
---@type Paths__class
Paths = nil

--- Resolve a Haxe/Flixel class by its full package path. Returns a **class
--- proxy**: read static fields directly, construct with `.new(...)`.
--- ```lua
--- local FlxSprite = import('flixel.FlxSprite')
--- local spr = FlxSprite.new(0, 0)
--- ```
--- Returns `nil` if the class is blocked by Mod Security or misspelled. Cannot
--- resolve enum-abstracts (FlxColor, FlxAxes) or typedefs — those come back nil.
---
--- The editor maps the returned type from the string literal you pass. If you
--- build the path dynamically, annotate the result yourself with `---@type`.
---@param path string Full dotted class path, e.g. `"flixel.FlxSprite"`.
---@return any classProxy
function import(path) end

--- Read a shared variable previously stored with `setVar`. Returns a **native
--- Lua value** (tables come back as real tables, not proxies).
---@param name string
---@return any
function getVar(name) end

--- Store a value in the cross-script shared variable store.
---@param name string
---@param value any
function setVar(name, value) end

--- Remove a shared variable.
---@param name string
function removeVar(name) end

-- ----------------------------------------------------- flow-control returns --
-- Return these from a callback to control how the engine continues. They are
-- string sentinels under the hood.

---@type string Stop the engine's default handling for this callback (Lua).
Function_Stop = nil
---@type string Continue normally (the default; rarely needed explicitly).
Function_Continue = nil
---@type string Stop remaining Lua scripts from receiving this callback.
Function_StopLua = nil
---@type string Stop HScript scripts from receiving this callback.
Function_StopHScript = nil
---@type string Stop all scripts (Lua + HScript) and the engine default.
Function_StopAll = nil
