-- Headless smoke: one snapshot late in the run, then exit.
local frame = 0
smoke_sub = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    if frame == 600 then
        local screen = manager.machine.screens:at(1)
        if screen then screen:snapshot() end
    elseif frame == 620 then
        manager.machine:exit()
    end
end)
