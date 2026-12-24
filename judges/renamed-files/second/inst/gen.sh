#!/bin/bash
# usage: gen.sh <commit|build directory> [gen.py arguments]     one part, in one lane of the lock
here=$(cd "$(dirname "$0")" && pwd); b=$("$here/build.sh" "$1") || exit 2; shift
exec /home/user/lab/slot part python "$here/gen.py" --build "$b" "$@"
