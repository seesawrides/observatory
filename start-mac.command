#!/bin/sh
# Double-click to start the Observatory on a Mac. It does the same as on Linux.
exec sh "$(dirname "$0")/start-linux.sh" "$@"
