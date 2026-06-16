-- LuaLS plugin for the Psych Engine (LuaProxy) definitions.
--
-- Annotations alone can't turn `import('flixel.FlxSprite')` (a string literal)
-- into a type, so this plugin rewrites each such call at parse time into an
-- inline cast the language server understands:
--
--     local FlxSprite = import('flixel.FlxSprite')
--          --> becomes, for the analyzer only:
--     local FlxSprite = import('flixel.FlxSprite')--[[@as flixel.FlxSprite__class]]
--
-- `<path>__class` is the generated "class proxy" type (static fields + `.new`).
-- The real file on disk is never modified; LuaLS works on the virtual text.
--
-- A generated `classlist.lua` (a set of known importable paths) sits beside this
-- file. We only inject casts for known classes, so unknown/misspelled imports
-- don't produce "undefined-type" noise — and a misspelling stays untyped, which
-- is itself a useful signal.

local function pluginDir()
    local src = debug.getinfo(1, 'S').source
    -- source looks like "@C:\path\to\plugin.lua"
    local path = src:gsub('^@', '')
    return path:match('^(.*[/\\])') or './'
end

local function loadKnownClasses()
    local f = pluginDir() .. 'classlist.lua'
    local chunk = loadfile(f)
    if not chunk then return nil end
    local ok, tbl = pcall(chunk)
    if ok and type(tbl) == 'table' then return tbl end
    return nil
end

local known = loadKnownClasses()

--- Called by LuaLS for every source file before it is parsed.
---@param uri  string  file URI (unused)
---@param text string  full file contents
---@return table|nil   list of { start, finish, text } diffs, or nil for none
function OnSetText(uri, text)
    if text:find('import', 1, true) == nil then return nil end

    local diffs = {}

    -- Match: import ( "path.to.Class" )  with single or double quotes.
    -- Capture the whole matched span so we can append the cast right after it.
    for _, path, e in text:gmatch("()import%s*%(%s*['\"]([%w%._]+)['\"]%s*%)()") do
        -- classlist maps the dotted import path -> the SIMPLE class type name
        -- (e.g. "flixel.FlxSprite" -> "FlxSprite"); the generated class proxy is
        -- "<simple>__class". Without a classlist, fall back to the last segment.
        local simple = known and known[path] or path:match("([%w_]+)$")
        if simple and (known == nil or known[path]) then
            diffs[#diffs + 1] = {
                start  = e,                       -- insert immediately after `)`
                finish = e - 1,                   -- empty range => pure insertion
                text   = ('--[[@as %s__class]]'):format(simple),
            }
        end
    end

    if #diffs == 0 then return nil end
    return diffs
end
