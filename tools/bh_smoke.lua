-- BizHawk gameplay smoke: hold Right to start/run, jump, screenshot stages.
local out = "C:/Users/pmanr/Code/atari-2600-genesis-claude/out/"
local log = io.open(out .. "bh_log.txt", "w")
log:write("lua start\n"); log:flush()
local f = 0
while f < 900 do
    f = f + 1
    if f >= 120 and f < 700 then
        joypad.set({ Right = true }, 1)
    end
    if f >= 400 and f < 404 then
        joypad.set({ B = true }, 1)
    end
    if f == 100 then client.screenshot(out .. "bh_boot.png")
    elseif f == 300 then client.screenshot(out .. "bh_run.png")
    elseif f == 420 then client.screenshot(out .. "bh_jump.png")
    elseif f == 850 then client.screenshot(out .. "bh_late.png")
    end
    emu.frameadvance()
end
log:write("lua end frame " .. f .. "\n"); log:close()
client.exit()
