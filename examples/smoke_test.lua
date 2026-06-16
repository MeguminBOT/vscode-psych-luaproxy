-- Dogfood / smoke test for the psych-luadefs definitions.
-- Open this in VS Code (with the sumneko Lua extension) from the repo root and
-- you should see: typed completion on game.*, import() results typed, the
-- classic callbacks known, and a couple of INTENTIONAL diagnostics flagged below.

function onCreatePost()
    -- proxy graph: game is PlayState; .boyfriend is a Character; .x is a number (revalidate)
    game.boyfriend.x = game.boyfriend.x + 50
    game.health = 2.0
    game:endSong()                       -- method via ':'

    -- import() typed through plugin.lua + classlist.lua
    local FlxSprite = import('flixel.FlxSprite')
    local spr = FlxSprite.new(0, 0)
    spr:loadGraphic(Paths.image('menuBG'))
    spr.alpha = 0.5
    game:add(spr)

    -- preset globals
    local w = FlxG.width                 -- number

    -- classic callback, typed signature
    setProperty('health', 2)
    local hp = getProperty('health')
end

function onUpdate(elapsed)
    game.camHUD.zoom = game.camHUD.zoom + elapsed   -- camHUD: FlxCamera, .zoom: number
end

-- ---- intentional errors below: these SHOULD light up red ----

function brokenStuff()
    game.boyfriend.x = "not a number"    -- want: type mismatch (string -> number)
    game:noSuchMethod()                  -- want: undefined field (if strict)
    local bad = import('flixel.FlxSprite')
    bad.new(0)                           -- new exists; wrong call form tolerated
end
