local WidgetContainer = require("ui/widget/container/widgetcontainer")
local UIManager = require("ui/uimanager")
local InfoMessage = require("ui/widget/infomessage")
local Event = require("ui/event")
local ffiUtil = require("ffi/util")
local Import = WidgetContainer:extend{ name = "sendtokindle" }
local started = false

local function notify(text)
    UIManager:show(InfoMessage:new{ text = text, timeout = 4 })
end

local function startImport()
    local pid = ffiUtil.runInSubProcess(function(child)
        local command = "sh /mnt/us/koreader/plugins/sendtokindle.koplugin/run.sh"
        os.execute(command .. " > /tmp/koreader-import-" .. tonumber(child) .. " 2>/dev/null")
    end)
    if not pid then
        notify("推送书籍导入未启动，请重新打开 KOReader。")
        return
    end
    local function check()
        if not ffiUtil.isSubProcessDone(pid) then
            UIManager:scheduleIn(2, check)
            return
        end
        local path = "/tmp/koreader-import-" .. tonumber(pid)
        local file = io.open(path, "r")
        local status = file and file:read("*a") or ""
        if file then file:close(); os.remove(path) end
        local added, failed = status:match("RESULT (%d+) (%d+)")
        if not added then
            notify("推送书籍导入未完成，请重新打开 KOReader。")
            return
        end
        if tonumber(added) > 0 then
            local repo = package.loaded["lib/bookshelf_book_repository"]
            if repo and repo.invalidateWalkCache then repo.invalidateWalkCache() end
            UIManager:broadcastEvent(Event:new("BookshelfRefreshLibrary"))
        end
        if tonumber(failed) > 0 then
            notify("已导入 " .. added .. " 本，另有 " .. failed .. " 本暂时无法转换。")
        elseif tonumber(added) > 0 then
            notify("已加入书架 " .. added .. " 本新书")
        end
    end
    UIManager:scheduleIn(2, check)
end

function Import:init()
    if started then return end
    started = true
    UIManager:scheduleIn(2, startImport)
end

return Import
