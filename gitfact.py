"""What git keeps of a folder that a reparse point stands for. Throwaway."""
import os, subprocess, sys, tempfile
from pathlib import Path
import _winapi

root = Path(tempfile.mkdtemp(prefix="gitfact"))
def git(at, *a, ok=True):
    r = subprocess.run(["git", "-C", str(at), "-c", "user.name=p", "-c", "user.email=p@example.invalid", *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout + (f"[exit {r.returncode}] {r.stderr}" if r.returncode else "")).strip()
def kind(p):
    if not os.path.lexists(p): return "absent"
    s = os.lstat(p); tag = getattr(s, "st_reparse_tag", 0)
    return f"tag={tag:#x} islink={os.path.islink(p)} isjunction={os.path.isjunction(p)} isdir={os.path.isdir(p)}"
print(git(root, "--version"))
for setting in ("true", "false"):
    for where in ("inside", "outside"):
        r = root / f"r-{setting}-{where}"; r.mkdir()
        git(r, "init", "-q", "-b", "main"); git(r, "config", "core.symlinks", setting)
        away = (r / "real") if where == "inside" else (root / f"away-{setting}"); away.mkdir()
        (away / "f.txt").write_text("f\n"); (r / "top.txt").write_text("t\n")
        _winapi.CreateJunction(str(away), str(r / "j"))
        _winapi.CreateJunction(str(root / f"empty-{setting}-{where}"), str(r / "e")) if (root / f"empty-{setting}-{where}").mkdir() is None else None
        print(f"== symlinks={setting} target {where}; source: {kind(r / 'j')}")
        print("add:", git(r, "add", "-A"), "| commit:", git(r, "commit", "-q", "-m", "one"))
        print("tree:", git(r, "ls-tree", "-r", "HEAD").replace("\n", " ; "))
        for cs in ("true", "false"):
            c = root / f"c-{setting}-{where}-{cs}"
            print(f"clone symlinks={cs}:", git(root, "clone", "-q", "-c", f"core.symlinks={cs}", str(r), str(c)), "j", kind(c / "j"), "e", kind(c / "e"))
# a tree entry of the link mode, by hand, and by a real symbolic link: what does a checkout make of it?
r = root / "modes"; r.mkdir(); git(r, "init", "-q", "-b", "main")
away = root / "away-modes"; away.mkdir()
blobs = {"abs": str(away).replace("\\", "/"), "absback": str(away), "nt": "\\??\\" + str(away), "ext": "\\\\?\\" + str(away), "rel": "../away-modes"}
for name, target in blobs.items():
    (root / "blob").write_bytes(target.encode())
    oid = git(r, "hash-object", "-w", str(root / "blob"))
    print(name, git(r, "update-index", "--add", "--cacheinfo", f"120000,{oid},{name}"))
(r / ".gitattributes").write_text("* symlink=dir\n"); git(r, "add", ".gitattributes")
print(git(r, "commit", "-q", "-m", "links"), git(r, "ls-tree", "HEAD").replace("\n", " ; "))
for cs in ("true", "false", None):
    c = root / f"modes-{cs}"
    print(f"clone symlinks={cs}:", git(root, "clone", "-q", *(["-c", f"core.symlinks={cs}"] if cs else []), str(r), str(c)), git(c, "config", "core.symlinks"))
    for name in blobs: print("  ", name, kind(c / name))
print("default core.symlinks:", git(root, "config", "--get-all", "core.symlinks"))
