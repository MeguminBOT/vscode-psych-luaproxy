---@meta
-- Lifecycle callbacks the engine calls on your script.
--
-- You DEFINE these in your .lua file; declaring them here gives you signature
-- help, hover docs, and silences the "lowercase-global" diagnostic. Signatures
-- below are the ones the engine passes to **Lua** specifically (HScript often
-- receives different args, e.g. a Note object instead of unpacked fields).
--
-- Source of truth: source/states/PlayState.hx (callOnLuas / callOnScripts).

--- Runs once when the script loads, before the song's sprites are created.
--- Most `game.*` objects are not ready yet — use `onCreatePost` for those.
function onCreate() end

--- Runs once after the song's sprites/characters are set up. Safe to touch
--- `game.boyfriend`, `game.dad`, cameras, etc. here.
function onCreatePost() end

--- Runs every frame, before the engine's own update.
---@param elapsed number Seconds since the previous frame.
function onUpdate(elapsed) end

--- Runs every frame, after the engine's own update.
---@param elapsed number Seconds since the previous frame.
function onUpdatePost(elapsed) end

--- Runs when the script/state is being destroyed.
function onDestroy() end

-- ---------------------------------------------------------------- conductor --

--- Fires on every step (16th note).
function onStepHit() end

--- Fires on every beat (quarter note).
function onBeatHit() end

--- Fires at the start of each chart section.
function onSectionHit() end

-- ---------------------------------------------------------------- countdown --

--- Fires before the countdown starts. Return `Function_Stop` to skip the
--- default countdown.
function onStartCountdown() end

--- Fires once the countdown has begun.
function onCountdownStarted() end

--- Fires on each countdown tick (3, 2, 1, Go).
---@param swagCounter integer 0-based tick index (0 = "3" … 3 = "Go", 4 = blank).
function onCountdownTick(swagCounter) end

--- Fires when the song audio actually starts playing.
function onSongStart() end

--- Fires when the song ends.
function onEndSong() end

-- -------------------------------------------------------------------- notes --

--- Fires when a note is spawned into the world.
---@param id integer Always 0 for spawn (the note's group index isn't known yet).
---@param noteData integer Lane/direction (0=left, 1=down, 2=up, 3=right, …).
---@param noteType string The note's type name ("" for default).
---@param isSustainNote boolean Whether this is a hold-piece rather than a head.
---@param strumTime number When the note must be hit, in ms.
function onSpawnNote(id, noteData, noteType, isSustainNote, strumTime) end

--- Fires when the player correctly hits a note.
---@param id integer Index of the note in `game.notes.members`.
---@param noteData integer Lane/direction.
---@param noteType string Note type name.
---@param isSustainNote boolean Whether it was a hold-piece.
function goodNoteHit(id, noteData, noteType, isSustainNote) end

--- Fires when the opponent hits a note.
---@param id integer Index of the note in `game.notes.members`.
---@param noteData integer Lane/direction.
---@param noteType string Note type name.
---@param isSustainNote boolean Whether it was a hold-piece.
function opponentNoteHit(id, noteData, noteType, isSustainNote) end

--- Fires when a note is missed (a real note scrolled past / was hit late).
---@param id integer Index of the note in `game.notes.members`.
---@param noteData integer Lane/direction.
---@param noteType string Note type name.
---@param isSustainNote boolean Whether it was a hold-piece.
function noteMiss(id, noteData, noteType, isSustainNote) end

--- Fires when the player presses a key with no note to hit (ghost-tap miss).
---@param direction integer Lane/direction of the key pressed.
function noteMissPress(direction) end

--- Fires when the player taps a strum with ghost-tapping enabled (no miss).
---@param key integer Lane/direction pressed.
function onGhostTap(key) end

--- Fires when a gameplay key is pressed.
---@param key integer Lane/direction.
function onKeyPress(key) end

--- Pre-variant of `onKeyPress`, fired earlier in input handling.
---@param key integer Lane/direction.
function onKeyPressPre(key) end

--- Fires when a gameplay key is released.
---@param key integer Lane/direction.
function onKeyRelease(key) end

--- Pre-variant of `onKeyRelease`.
---@param key integer Lane/direction.
function onKeyReleasePre(key) end

-- ------------------------------------------------------------------- score ---

--- Fires before the score text is recalculated.
---@param miss boolean Whether this update was triggered by a miss.
function preUpdateScore(miss) end

--- Fires after the score text is recalculated.
---@param miss boolean Whether this update was triggered by a miss.
function onUpdateScore(miss) end

-- ------------------------------------------------------------------ events ---

--- Fires when a chart event triggers.
---@param eventName string Event name.
---@param value1 string First event value.
---@param value2 string Second event value.
---@param strumTime number When the event fired, in ms.
function onEvent(eventName, value1, value2, strumTime) end

--- Fires when an event is pushed into the chart at load.
---@param eventName string
---@param value1 string
---@param value2 string
---@param strumTime number
function onEventPushed(eventName, value1, value2, strumTime) end

--- Lets a script trigger an event a little early. Return `Function_Stop` etc.
---@param eventName string
function eventEarlyTrigger(eventName) end

-- ------------------------------------------------------------------ camera ---

--- Fires when the camera is told to focus a character.
---@param focus string "boyfriend", "dad", or "gf".
function onMoveCamera(focus) end

-- -------------------------------------------------------------- pause/over ---

--- Fires when the game is paused.
function onPause() end

--- Fires when the game resumes from pause.
function onResume() end

--- Fires when the player tops out and the game-over screen begins.
function onGameOver() end
