-- Only the transfer action sets this token. Normal exit, reboot and charging
-- leave the stock launcher and bookshelf preference alone.
local handoff = package.loaded["folio.usb.return"]
if not handoff or require("device").model ~= "KindlePaperWhite5" then return end
local dir = "/tmp/folio-koreader-return"
if os.execute("umask 077; mkdir /tmp/folio-koreader-return") ~= 0 then return end
local f = io.open(dir.."/session","w")
if not f then require("libs/libkoreader-lfs").rmdir(dir); return end
local stamp = tostring(os.time())
f:write(stamp, "\n", handoff.file or "")
f:close()

-- No shell code or arguments come from book metadata. The waiter is held
-- in memory, with cwd and standard descriptors off the exported filesystem.
-- All storage and cable checks are read-only.
local wait = [=[
(
    cd / || exit
    ticket=/tmp/folio-koreader-return/session
    app=/mnt/us/koreader
    kpm=/var/local/kmc/bin/kpm
    [ -x "$kpm" ] || exit
    current() {
        [ -f "$ticket" ] && IFS= read -r session < "$ticket" && [ "$session" = "$started" ]
    }
    drive() { lipc-get-prop com.lab126.volumd driveModeState 2>/dev/null; }
    ready() {
        case "$(drive)" in 0|"") ;; *) return 1 ;; esac
        [ -f "$app/reader.lua" ] && [ -f "$app/koreader.sh" ] && [ ! -f /var/tmp/koreader.sh ]
    }
    # Require a real export first. A charger must never trigger a launch.
    count=0
    seen=
    unplugged=
    power=/sys/class/power_supply/bd71827_ac/online
    powered=
    while current; do
        if [ "$(drive)" = 1 ] || [ ! -f "$app/reader.lua" ]; then break; fi
        count=$((count+1))
        [ "$count" -lt 45 ] || exit
        sleep 1
    done
    count=0
    while current; do
        [ "$count" -lt 3600 ] && [ "$(date +%s)" -lt "$((started+7200))" ] || exit
        count=$((count+1))
        if [ -r "$power" ]; then
            IFS= read -r online < "$power"
            if [ "$online" = 1 ]; then powered=yes; unplugged=
            elif [ "$online" = 0 ] && [ "$powered" = yes ]; then unplugged=yes; fi
        fi
        for state in /sys/class/udc/*/state /sys/class/android_usb/android0/state; do
            [ -r "$state" ] || continue
            IFS= read -r value < "$state"
            case "$value" in
                configured|CONFIGURED) seen="$state"; unplugged= ;;
                'not attached'|DISCONNECTED) [ "$state" = "$seen" ] && unplugged=yes ;;
            esac
        done
        if [ "$unplugged" = yes ] && [ "$online" != 1 ] && ready; then
            sleep 2
            current && ready || exit
            # Honor switches changed by the desktop during this transfer.
            [ -f "$app/patches/1-folio-resume.lua" ] && [ -f "$app/patches/9-folio-resume.lua" ] &&
                [ -f "$app/patches/2-folio-usb.lua" ] || exit
            if pidof reader.lua >/dev/null 2>&1; then exit; fi
            exec "$kpm" launch koreader --asap
        fi
        if [ "$unplugged" != yes ] && command -v lipc-wait-event >/dev/null; then
            before=$(date +%s)
            event=$(lipc-wait-event -s 3 com.lab126.hal usbPlugOut 2>/dev/null)
            case "$event" in
                *usbPlugOut*) unplugged=yes ;;
                *) [ "$(date +%s)" != "$before" ] || sleep 2 ;;
            esac
        else
            sleep 2
        fi
    done
) </dev/null >/dev/null 2>&1 &
]=]
os.execute("started="..stamp.."\n"..wait)
