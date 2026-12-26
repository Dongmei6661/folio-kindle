#!/bin/sh
set -eu
cd /mnt/us/koreader/plugins/sendtokindle.koplugin
if [ ! -x "$PWD/dist/bin/python3" ]; then
    echo "Optional Kindle ARM runtime is not installed." >&2
    exit 1
fi
unset LD_PRELOAD LD_LIBRARY_PATH PYTHONPATH
export PYTHONHOME="$PWD/dist" PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD"
exec "$PWD/dist/lib/runtime/ld-linux-armhf.so.3" \
    --library-path "$PWD/dist/lib/runtime:$PWD/dist/lib/external" \
    "$PWD/dist/bin/python3" -s "$PWD/import_books.py"
