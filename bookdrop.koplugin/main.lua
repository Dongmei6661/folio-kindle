local WidgetContainer = require("ui/widget/container/widgetcontainer")
local UIManager = require("ui/uimanager")
local Network = require("ui/network/manager")
local InfoMessage = require("ui/widget/infomessage")
local Event = require("ui/event")
local ffiUtil = require("ffi/util")
local Bookdrop = WidgetContainer:extend{ name="bookdrop" }
local started, busy, again = false, false, false

local function note(text)
    UIManager:show(InfoMessage:new{text=text,timeout=3})
end

local function run(manual)
    if busy then again=true;return end
    if not Network:isWifiOn() or not Network:isConnected() then
        if manual then note("请先连上家里的 Wi-Fi") end
        return
    end
    local pid=ffiUtil.runInSubProcess(function(child)
        local ok,status=pcall(function()
            return dofile("plugins/bookdrop.koplugin/receive.lua")("/mnt/us/Books")
        end)
        local f=io.open("/tmp/onepage-"..tonumber(child),"w")
        if f then f:write(ok and status or "error");f:close() end
    end)
    if not pid then return end
    busy=true
    local function check()
        if not ffiUtil.isSubProcessDone(pid) then
            UIManager:scheduleIn(1,check)
            return
        end
        busy=false
        local path="/tmp/onepage-"..tonumber(pid)
        local f=io.open(path,"r")
        local status=f and f:read("*a")
        if f then f:close();os.remove(path) end
        if status=="added" then
            local repo=package.loaded["lib/bookshelf_book_repository"]
            if repo and repo.invalidateWalkCache then repo.invalidateWalkCache() end
            UIManager:broadcastEvent(Event:new("BookshelfRefreshLibrary"))
            note("页间 · 新书已加入书架")
        elseif manual and (status=="synced" or status=="more") then
            note("页间 · 划线已同步到 Daily")
        elseif manual and status=="pending" then
            note("划线已暂存，等电脑端可写时重试")
        elseif manual then
            note(status=="empty" and "页间 · 暂无待同步内容" or "请检查电脑上的 Folio 页间和家庭 Wi-Fi 连接")
        end
        if again or status=="added" or status=="more" then
            again=false
            UIManager:scheduleIn(3,run)
        end
    end
    UIManager:scheduleIn(1,check)
end

local function syncSoon()
    UIManager:unschedule(run)
    UIManager:scheduleIn(3,run)
end
function Bookdrop:onNetworkConnected() syncSoon() end
function Bookdrop:onResume() syncSoon() end
function Bookdrop:onAnnotationsModified(items)
    if not items or not items[1] then return end
    local ok,saved=pcall(function()
        return dofile("plugins/bookdrop.koplugin/highlights.lua").capture(self.ui,items)
    end)
    if ok and saved then syncSoon() end
    if not ok then note("划线保留在书中，未加入同步队列") end
end
function Bookdrop:onDispatcherRegisterActions()
    require("dispatcher"):registerAction("onepage_sync",{category="none",event="OnePageSync",title="收书与同步划线",general=true})
end
function Bookdrop:onOnePageSync()
    run(true)
    return true
end
function Bookdrop:addToMainMenu(items)
    items.onepage_receive={text="页间 · 收书与同步划线", callback=function() run(true) end}
end
function Bookdrop:init()
    self:onDispatcherRegisterActions()
    self.ui.menu:registerToMainMenu(self)
    if started then return end
    started=true
    local function tick()
        UIManager:scheduleIn(75,tick)
        run(false)
    end
    UIManager:scheduleIn(5,tick)
end
return Bookdrop
