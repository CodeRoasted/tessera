"""`python3 tests/support/namespace.py <command>`: the command as root of a user namespace, where the account tests
(`support.accounts`) run on a desk without any right of the machine's own root.

There, root is the account that typed the command, and the users are the numbers that `/etc/subuid` lends it, so no
account is made. Every file of the machine is read-only, but for a `/tmp`, a `/var/tmp` and a `/dev/shm` that the
namespace alone sees and that end with it, and its processes are the only ones that it can signal. So a test that goes
wrong harms nothing. Linux alone, with `newuidmap`."""

from __future__ import annotations

import os
import sys

SETUP = """set -e
"$READ_ONLY_BY" -I -c "$READ_ONLY"
for folder in "$KEPT" "$PWD" "$GITS"; do case "$folder" in /tmp/*) tmp=1;; esac; done
if [ "$tmp" ]; then
    mount -t tmpfs tmpfs /mnt
    mkdir /mnt/tmp
    mount --rbind /tmp /mnt/tmp
fi
mount -t tmpfs -o mode=1777 tmpfs /tmp
mount -t tmpfs -o mode=1777 tmpfs /var/tmp
mount -t tmpfs -o mode=1777 tmpfs /dev/shm
for folder in "$KEPT" "$PWD" "$GITS"; do
    case "$folder" in /tmp/*) mkdir -p "$folder"; mount --bind "/mnt$folder" "$folder";; esac
done
[ -z "$tmp" ] || umount -l /mnt
cd "$PWD"
unset KEPT GITS READ_ONLY READ_ONLY_BY
export TMPDIR=/tmp HOME=/tmp PYTHONDONTWRITEBYTECODE=1
exec "$@"
"""
"""Each mount below `/` read-only, then the three folders. The folders of the interpreter, of the caller and of the old
gits are bound again, read-only as they were, where the new `/tmp` hides them."""


READ_ONLY = """import ctypes, os, struct
AT_FDCWD, AT_RECURSIVE, MOUNT_ATTR_RDONLY, MOUNT_SETATTR = -100, 0x8000, 1, 442
attributes = struct.pack("=QQQQ", MOUNT_ATTR_RDONLY, 0, 0, 0)
if ctypes.CDLL(None, use_errno=True).syscall(MOUNT_SETATTR, AT_FDCWD, b"/", AT_RECURSIVE, attributes, len(attributes)):
    raise OSError(ctypes.get_errno(), "mount_setattr on / and each mount below it")
"""
"""`mount -o remount,ro` changes `/` alone, and leaves a mount below it writable: another disk's, for example."""


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    os.environ |= {"KEPT": sys.prefix, "GITS": os.environ.get("TESSERA_TESTS_RELEASED_GITS", ""),
                   "READ_ONLY": READ_ONLY, "READ_ONLY_BY": sys.executable}
    unshare = ("unshare", "--user", "--map-root-user", "--map-auto", "--mount", "--pid", "--fork", "--kill-child",
               "--mount-proc")
    os.execvp(unshare[0], [*unshare, "sh", "-c", SETUP, "sh", *argv])


if __name__ == "__main__":
    main(sys.argv[1:])
