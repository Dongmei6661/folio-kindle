local http = require("socket.http")
local ltn12 = require("ltn12")
local socketutil = require("socketutil")
local sha = require("ffi/sha2")
local json = require("json")
local lfs = require("libs/libkoreader-lfs")
local shared = dofile("plugins/bookdrop.koplugin/pair.lua")
local function request(path, limit, sink, body)
    local fd = assert(io.open("/dev/urandom", "rb"))
    local nonce = sha.sha256(fd:read(24)):sub(1,32)
    fd:close()
    local mac = sha.hmac(sha.sha256,shared.key)
    mac(nonce..":")
    local parts, length = {}, 0
    socketutil:set_timeout(sink and 8 or 3, sink and 90 or 6)
    local _, code, headers = http.request{
        url = shared.url .. path, method = "POST", redirect = false,
        source = body and ltn12.source.string(body) or nil,
        headers = {["Content-Length"]=tostring(body and #body or 0), ["X-Nonce"]=nonce,
            ["X-Signature"]=sha.hmac(sha.sha256,shared.key,nonce..":"..path)},
        sink = function(chunk)
            if chunk then
                length = length + #chunk
                assert(length <= limit)
                mac(chunk)
                if sink then sink(chunk) else parts[#parts+1]=chunk end
            end
            return 1
        end,
    }
    socketutil:reset_timeout()
    assert(code==200 and headers["x-signature"]==mac())
    if not sink then return json.decode(table.concat(parts)) end
end

return function(dir)
    if not lfs.attributes(dir) then assert(lfs.mkdir(dir)) end
    local row = request("/next",4096)
    local ok,status=pcall(function() return dofile("plugins/bookdrop.koplugin/highlights.lua").send(request) end)
    if not row.digest then return ok and (status or "empty") or "pending" end
    local id = row.digest
    assert(#id==64 and id:match("^%x+$"))
    local title = row.title:gsub('[%c\\/:*?"<>|]',"_"):gsub("^%.+","")
    if #title>156 then title=title:sub(1,156):gsub("[\192-\255][\128-\191]*$","") end
    local dest = dir .. "/" .. title .. " [" .. id:sub(1,12) .. "].epub"
    local tmp = dir .. "/.onepage-" .. id .. ".part"
    if not lfs.attributes(dest) then
        local file = assert(io.open(tmp,"wb"))
        local hash = sha.sha256()
        local ok = pcall(request,"/epub/"..id,36*1024*1024,function(chunk)
            hash(chunk)
            assert(file:write(chunk))
        end)
        local closed = file:close()
        if not ok or not closed or hash()~=id then
            os.remove(tmp)
            return "error"
        end
        assert(not lfs.attributes(dest) and os.rename(tmp,dest))
    else
        local file=assert(io.open(dest,"rb"))
        local hash=sha.sha256()
        for chunk in function() return file:read(65536) end do hash(chunk) end
        file:close()
        assert(hash()==id)
    end
    assert(request("/ack/"..id,1024).ok)
    return "added"
end
