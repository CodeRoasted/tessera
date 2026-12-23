#!/bin/bash
# usage: build.sh <commit>     a clone of its own at that commit, under builds/<sha> (made once); prints its directory.
# It borrows the objects of the repository (alternates; that clone is shallow, so git clone --shared refuses) and writes nothing there: no worktree, no ref.
set -e
here=$(cd "$(dirname "$0")" && pwd); repo=${JUDGE_REPO:-/home/user/tessera}
if [ -d "$1/src/tessr" ]; then cd "$1" && pwd; exit 0; fi
sha=$(git -C "$repo" rev-parse --verify "$1^{commit}")
out=$here/builds/$sha
exec 9>"$here/.build.lock"; flock 9
if [ ! -d "$out/.git" ]; then
  t=$(mktemp -d "$here/.build.XXXX")
  common=$(cd "$repo" && cd "$(git rev-parse --git-common-dir)" && pwd)
  git init -q "$t/c"
  echo "$common/objects" >"$t/c/.git/objects/info/alternates"
  [ ! -f "$common/shallow" ] || cp "$common/shallow" "$t/c/.git/shallow"
  git -C "$t/c" update-ref refs/remotes/origin/main "$(git -C "$repo" rev-parse origin/main)"
  git -C "$t/c" checkout -q --detach "$sha"
  mkdir -p "$here/builds"; mv "$t/c" "$out"; rmdir "$t"
fi
echo "$out"
