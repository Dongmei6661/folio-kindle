-- Persist only newly created highlights. The computer verifies the signed envelope.
local json = require("json")
local sha = require("ffi/sha2")
local lfs = require("libs/libkoreader-lfs")
local pair = dofile("plugins/bookdrop.koplugin/pair.lua")
local M = {dir="settings/onepage-outbox"}
function M.capture(ui,items)
    local a = items and items[1]
    if not a or not a.drawer or not a.text or a.text=="" then return end
    local note=(items.nb_notes_added or 0)>0 and a.note
    if not note and ((items.nb_highlights_added or 0)<1 or (items.nb_notes_added or 0)<0) then return end
    local doc = ui.doc_props or ui.document:getProps()
    local row = {title=doc.title or doc.display_title or ui.document.file:match("[^/]+$"),
        author=doc.authors or "", chapter=a.chapter or "", text=a.text,
        page=tostring(a.pageref or a.pageno or (type(a.page)=="number" and a.page) or ""),
        created=a.datetime or os.date("%Y-%m-%d %H:%M:%S")}
    row.id=sha.sha256(table.concat({ui.document.file,row.created,row.text,tostring(row.page)},"\n"))
    if note then row.note=note end
    local data=json.encode(row)
    local blob=sha.hmac(sha.sha256,pair.key,"daily:"..data).."\n"..data
    lfs.mkdir(M.dir)
    local dest=M.dir.."/"..(note and sha.sha256(row.id.."\n"..note) or row.id)..".json"
    local f=assert(io.open(dest..".part","wb"))
    assert(f:write(blob))
    assert(f:close())
    assert(os.rename(dest..".part",dest))
    return true
end
function M.send(request)
    if not lfs.attributes(M.dir) then return end
    local count=0
    for name in lfs.dir(M.dir) do
        if name:match("^%x+%.json$") then
            local path=M.dir.."/"..name
            local f=assert(io.open(path,"rb"))
            local data=f:read("*a")
            f:close()
            assert(request("/highlight",1024,nil,data).ok)
            assert(os.remove(path))
            count=count+1
            if count==20 then return "more" end
        end
    end
    return count>0 and "synced" or "empty"
end
return M
