#!/bin/sh
# Starts the Observatory without typing anything: right-click this file and choose
# "Run as a Program". It finds Python and runs run_observatory.py.
cd "$(dirname "$0")" || exit 1

status=1
for python in python3 python3.15 python3.14 python3.13 python3.12 none; do
    if [ "$python" = none ]; then
        echo "The observatory needs Python 3.12 or newer."
        echo "Install it from https://www.python.org/downloads/ and start this again."
    elif "$python" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
        "$python" run_observatory.py "$@"
        status=$?
        break
    fi
done

# The window stays open until its words have been read.
if [ -t 0 ]; then
    printf '\nPress Enter to close this window. '
    read -r _
fi
exit $status
