"""One disk image holding a clone, started as two machines: each copy is mounted at one path, in turn, so its $GIT_DIR has
one device and one inode in both, and both draw one clone part and one `k`. Needs root and a free loop device."""
import os, subprocess, time
from dra_lib import run


def sh(w, *a):
    p = subprocess.run(a, capture_output=True, text=True); w.log.append("# " + " ".join(a) + (f" -> {p.returncode} {p.stderr.strip()}" if p.returncode else ""))
    if p.returncode: raise RuntimeError(a)


def unmount(w, disk):
    for _ in range(100):                                              # the engine leaves the disk a moment after its stop
        if not subprocess.run(["umount", str(disk)], capture_output=True).returncode: break
        time.sleep(0.1)
    else: raise RuntimeError("umount")
    sh(w, "losetup", "-d", w.loop)


def machine(w, image, disk, act):
    sh(w, "losetup", w.loop, image); sh(w, "mount", w.loop, str(disk))
    try:
        act(); s = os.stat(disk / "m/.git"); w.log.append(f"[m] .git: device {s.st_dev}, inode {s.st_ino}")
    finally: w.t("m", "system", "engine", "stop"); unmount(w, disk)


def case(w):
    disk, one, two = w.root / "disk", str(w.root / "one.img"), str(w.root / "two.img"); disk.mkdir()
    w.loop = subprocess.run(["losetup", "-f"], capture_output=True, text=True, check=True).stdout.strip()
    sh(w, "truncate", "-s", "32M", one); sh(w, "mkfs.ext4", "-q", one)
    (w.root / "m").symlink_to(disk / "m")
    def first(): w.git(w.root, "clone", "-q", str(w.remote), "disk/m"); w.t("m", "status"); w.git("m", "switch", "-qc", "z"); w.t("m", "draft", "start"); w.t("m", "mint", "dec", w.title())
    machine(w, one, disk, first); sh(w, "cp", one, two)
    def work(branch): return lambda: (w.git("m", "stash", "-qu"), w.draft("m", branch), w.validate("m"))
    machine(w, one, disk, work("f")); machine(w, two, disk, work("g"))


run(case)
