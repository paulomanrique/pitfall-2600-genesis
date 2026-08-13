-- Short headless smoke: snapshot before the late-frame crash window.
local frame = 0
smoke_sub = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    if frame == 120 then
        local screen = manager.machine.screens:at(1)
        if screen then screen:snapshot() end
    elseif frame == 140 then
        manager.machine:exit()
    end
end)
