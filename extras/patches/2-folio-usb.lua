-- Kindle PW5: hand USB back through KOReader's regular Exit action.
-- Never export or unmount a filesystem that KOReader still uses.
local Device = require("device")
if Device.model ~= "KindlePaperWhite5" then return end
local UI = require("ui/uimanager")
local Event = require("ui/event")
local lfs = require("libs/libkoreader-lfs")

local function configured(path)
    local f = io.open(path, "r")
    if not f then return false end
    local value = f:read("*l")
    f:close()
    return value and value:lower():match("^%s*configured%s*$") ~= nil
end

local function computer()
    local dir = "/sys/class/udc"
    if lfs.attributes(dir, "mode") == "directory" then
        for name in lfs.dir(dir) do
            if name:sub(1, 1) ~= "." and configured(dir.."/"..name.."/state") then
                return true
            end
        end
    end
    return configured("/sys/class/android_usb/android0/state")
end

local cable, pending, popup, attempts
local function transfer()
    if not cable or not pending then return end
    pending = false
    UI:flushSettings()
    if lfs.attributes("patches/9-folio-resume.lua", "mode") == "file" then
        local reader = package.loaded["apps/reader/readerui"]
        local active = reader and reader.instance
        local file = active and active.document and active.document.file
        -- The normal exit hook runs only after KOReader has finished saving.
        package.loaded["folio.usb.return"] = { file = file }
    end
    UI:broadcastEvent(Event:new("Exit"))
end

local function check()
    if not cable or not pending or popup or Device.screen_saver_mode then return end
    attempts = attempts + 1
    local ok, host = pcall(computer)
    local top = UI:getTopmostVisibleWidget()
    -- Avoid exiting while a text editor, keyboard or modal dialog is open.
    if ok and host and top and not top.modal and not top.keyboard then
        transfer()
    elseif not host and attempts < 5 then
        UI:scheduleIn(0.7, check)
    else
        popup = require("ui/widget/confirmbox"):new{
            text = "已接入 USB。传文件会保存阅读进度并退出 KOReader，交由 Kindle 连接电脑。",
            ok_text = "传文件",
            cancel_text = "只充电",
            flush_events_on_show = true,
            ok_callback = function()
                popup = nil
                UI:nextTick(transfer)
            end,
            cancel_callback = function()
                popup, pending = nil, false
            end,
        }
        UI:show(popup)
    end
end

local plugged, unplugged, wake = Device.usbPlugIn, Device.usbPlugOut, Device.outofScreenSaver
function Device:usbPlugIn(...)
    plugged(self, ...)
    if cable then return end
    cable, pending, attempts = true, true, 0
    UI:scheduleIn(1, check)
end

function Device:usbPlugOut(...)
    cable, pending = false, false
    UI:unschedule(check)
    UI:unschedule(transfer)
    if popup then UI:close(popup); popup = nil end
    unplugged(self, ...)
end

function Device:outofScreenSaver(...)
    wake(self, ...)
    if pending and not popup then
        UI:unschedule(check)
        UI:scheduleIn(1, check)
    end
end
