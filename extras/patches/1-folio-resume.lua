-- Runs before reader.lua parses command-line arguments. A manual launch
-- also consumes the handoff, so a pending USB watcher cannot launch twice.
local dir = "/tmp/folio-koreader-return"
local marker = dir.."/session"
local f = io.open(marker, "r")
if not f then return end
local started = tonumber(f:read("*l"))
local book = f:read(4096)
f:close()
local lfs = require("libs/libkoreader-lfs")
os.remove(marker)
lfs.rmdir(dir)
if not started or os.time() < started or os.time() - started > 7200 then return end
if not book or not book:match("^/mnt/us/") or book:find("/../",1,true)
    or book:find("%c") or lfs.attributes(book, "mode") ~= "file" then return end
if type(arg) ~= "table" or #arg ~= 0 then return end
arg[1] = book
require("logger").info("Folio USB: reopening previous document")
