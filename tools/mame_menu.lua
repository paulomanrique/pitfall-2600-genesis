-- Deterministic title-menu verification for the combined Mega Drive ROM.
--
-- The script drives both MAME's controller fields and SGDK's joyState cache,
-- then reads gameEdition from emulated RAM after the title has closed.  Run
-- from the repository root so out/symbol.txt is available.

local symbol_path = os.getenv("PITFALL_SYMBOL_FILE") or "out/symbol.txt"
local result_path = os.getenv("PITFALL_RESULT_FILE") or "out/mame-menu-result.txt"
local edition_name = os.getenv("PITFALL_EDITION") or "original"
local edition_ids = { original = 0, enhanced = 1, remaster = 2 }
local expected = edition_ids[edition_name]
local joy_state_address = nil
local edition_address = nil

local function finish(result)
    local result_file = io.open(result_path, "w")
    if result_file then
        result_file:write(result, "\n")
        result_file:close()
    end
    manager.machine:exit()
end

if expected == nil then
    finish("FAIL unknown edition: " .. edition_name)
    return
end

local symbol_file = io.open(symbol_path, "r")
if symbol_file then
    for line in symbol_file:lines() do
        local address, name = line:match("^([0-9a-fA-F]+)%s+%a%s+([^%s]+)")
        if address and name == "joyState" then
            joy_state_address = tonumber(address, 16) & 0xFFFFFF
        elseif address and name == "gameEdition" then
            edition_address = tonumber(address, 16) & 0xFFFFFF
        end
    end
    symbol_file:close()
end

if not joy_state_address or not edition_address then
    finish("FAIL required symbols not found in " .. symbol_path)
    return
end

local main_space = manager.machine.devices[":maincpu"].spaces["program"]
local fields = {}
for _, port in pairs(manager.machine.ioport.ports) do
    for field_name, field in pairs(port.fields) do
        local short_name = field_name:match("^P1%s+(.+)$")
        if short_name then fields[short_name] = field end
    end
end

local aliases = {
    Down = { "Down" },
    A = { "A", "Button 1" },
}
local bits = { Down = 0x0002, A = 0x0040 }

local function set_field(name, pressed)
    for _, candidate in ipairs(aliases[name]) do
        local field = fields[candidate]
        if field then field:set_value(pressed and 1 or 0) end
    end
end

local function scripted_mask(frame)
    local mask = 0
    if expected >= 1 and frame >= 50 and frame < 54 then
        mask = mask | bits.Down
    end
    if expected >= 2 and frame >= 64 and frame < 68 then
        mask = mask | bits.Down
    end
    if frame >= 84 and frame < 88 then
        mask = mask | bits.A
    end
    return mask
end

local frame = 0
pitfall_menu_subscription = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    local mask = scripted_mask(frame)

    set_field("Down", (mask & bits.Down) ~= 0)
    set_field("A", (mask & bits.A) ~= 0)
    main_space:write_u16(joy_state_address, mask)

    if frame == 120 then
        local actual = main_space:read_u8(edition_address)
        if actual ~= expected then
            finish(string.format(
                "FAIL %s selected edition %d, expected %d",
                edition_name, actual, expected))
            return
        end
        finish(string.format("PASS %s edition=%d", edition_name, actual))
    end
end)
