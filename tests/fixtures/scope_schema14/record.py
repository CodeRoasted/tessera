"""Records this directory from a published `tessr`: `python3 record.py <the release's tessr> <its schema> <the next>`.

Run by hand, never by the suite, with the `tessr` of a virtual environment holding `tessr==0.1.0.dev6` from the package
index. It writes `recorded.tar.gz.b64`, text because no
tracked test file may hold a CR byte, and `recorded.json` beside itself. Every repository is built by the release alone:
the scopes fixture of `tests/support/scopes.py`, `pub` and `priv` at the release's schema N, `priv` naming `pub` at
`URL`, which git rewrites to the bare repository. The archive holds:

- `remotes/pub.git` and `remotes/priv.git`, bare. `main` of each is at N, and `refs/recorded/next` is its commit that
  states the next schema T and changes nothing else;
- `stores/held.git`, the store of `pub` in `priv`'s clone, fetched by the release at N;
- `stores/held-kept-out.git` and its `.unread`, after the release fetched `pub` at T beside it;
- `stores/empty-kept-out.git` and its `.unread`, what the release writes when the first fetch of `pub` brings T.

`recorded.json` holds the release's version, and what its `tessr check --fetched --json` and text gave in `priv` over
`held.git`, `held-kept-out.git` and `empty-kept-out.git`."""

import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

URL = "https://pub.invalid/pub.git"
HERE = Path(__file__).resolve().parent
NUMBERED = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
ENGINE = "# ADR-1 — Engine\n\n## 2. Second\n\nThe second section.\n"
NOTES = "# Notes\n\nSee pub::ADR-1, pub::ADR-1.2, pub::ADR-9 and pub::ADR-2.\n"
STORE = ".git/tessera/scopes/pub.git"


def main(tessr: str, schema: int, following: int) -> None:
    root = Path(tempfile.mkdtemp(prefix="record-"))
    (root / "home").mkdir()
    (root / "template").mkdir()
    env = {"PATH": f"{Path(tessr).parent}{os.pathsep}{os.environ['PATH']}", "HOME": str(root / "home"),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_TEMPLATE_DIR": str(root / "template"), "LC_ALL": "C.UTF-8",
           "XDG_CACHE_HOME": str(root / "home/.cache")}

    def run(cwd: Path, *argv: str, exits: tuple[int, ...] = (0,)) -> str:
        done = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, encoding="utf-8",
                              timeout=60)
        if done.returncode not in exits:
            raise SystemExit(f"{argv} in {cwd}: exit {done.returncode}\n{done.stdout}\n{done.stderr}")
        return done.stdout

    def git(cwd: Path, *argv: str) -> str:
        return run(cwd, "git", *argv).strip()

    def landed(clone: Path, message: str) -> None:
        git(clone, "add", "-A")
        git(clone, "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", message)
        git(clone, "push", "-q", "origin", "main")

    def clone_of(name: str, into: str) -> Path:
        git(root, "clone", "-q", str(root / "remotes" / name), into)
        git(root / into, "remote", "set-head", "origin", "--auto")
        return root / into

    def initialised(name: str) -> Path:
        git(root, "init", "-q", "--bare", "-b", "main", f"remotes/{name}.git")
        clone = root / f"{name}-clone"
        git(root, "clone", "-q", str(root / "remotes" / f"{name}.git"), clone.name)
        git(clone, "commit", "-q", "--allow-empty", "-m", "root")
        git(clone, "push", "-q", "origin", "main")
        git(clone, "remote", "set-head", "origin", "--auto")
        run(clone, tessr, "init", "--defaults", "--preset", "decisions")
        landed(clone, "Declare Tessera registries")
        run(clone, tessr, "init")
        return clone

    def configured(clone: Path, extra: str, message: str) -> None:
        path = clone / ".tessera/registries.toml"
        path.write_bytes(path.read_bytes() + extra.encode())
        landed(clone, message)

    def moved_to_next(clone: Path) -> None:
        """The commit that states T, on `main`'s tip, pushed as `refs/recorded/next` alone."""
        path = clone / ".tessera/registries.toml"
        text = path.read_text("utf-8")
        assert text.startswith(f"schema = {schema}\n"), text[:40]
        path.write_bytes(re.sub(r"^schema = \d+", f"schema = {following}", text, count=1).encode())
        git(clone, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-am", f"schema {following}")
        git(clone, "push", "-q", "origin", "HEAD:refs/recorded/next")
        git(clone, "reset", "-q", "--hard", "HEAD~1")

    def said(clone: Path) -> dict:
        return {"check": json.loads(run(clone, tessr, "check", "--fetched", "--json", exits=(0, 1))),
                "text": run(clone, tessr, "check", "--fetched", exits=(0, 1)).splitlines()}

    for key, value in (("user.name", "Recorder"), ("user.email", "recorder@example.invalid"), ("gc.auto", "0"),
                       ("commit.gpgsign", "false"), ("init.defaultBranch", "main"),
                       (f"url.{(root / 'remotes/pub.git').as_posix()}.insteadOf", URL)):
        git(root, "config", "--global", key, value)
    (root / "remotes").mkdir()
    pub = initialised("pub")
    configured(pub, NUMBERED, "pub numbers its sections")
    for title in ("Engine", "Old engine"):
        run(pub, tessr, "mint", "adr", title)
    (pub / "docs/adr/ADR-1.md").write_bytes(ENGINE.encode())
    landed(pub, "pub: two decisions")
    run(pub, tessr, "retire", "--now", "ADR-2", "--by", "ADR-1")
    priv = initialised("priv")
    run(priv, tessr, "mint", "adr", "Own")
    configured(priv, f'\n[scopes.pub]\nurl = "{URL}"\n', "priv cites pub")
    (priv / "docs/notes.md").write_bytes(NOTES.encode())
    landed(priv, "priv: notes")
    for clone in (pub, priv):
        moved_to_next(clone)

    out = {"release": run(root, tessr, "--version").strip(), "schema": schema, "next": following}
    held, empty = clone_of("priv.git", "held"), clone_of("priv.git", "empty")
    (root / "stores").mkdir()

    def kept(clone: Path, name: str) -> None:
        out[name] = said(clone)
        shutil.copytree(clone / STORE, root / "stores" / f"{name}.git")
        record = clone / f"{STORE}.unread"
        if record.exists():
            shutil.copyfile(record, root / "stores" / f"{name}.git.unread")

    run(held, tessr, "system", "fetch")
    kept(held, "held")
    remote = root / "remotes/pub.git"
    readable = git(remote, "rev-parse", "main")
    git(remote, "update-ref", "refs/heads/main", "refs/recorded/next")
    for clone, name in ((held, "held-kept-out"), (empty, "empty-kept-out")):
        out[f"{name} fetch"] = run(clone, tessr, "system", "fetch").splitlines()
        kept(clone, name)
    git(remote, "update-ref", "refs/heads/main", readable)
    for clone in (pub, priv, held, empty):
        run(clone, tessr, "system", "engine", "stop")
    for bare in (*(root / "remotes").iterdir(), *(path for path in (root / "stores").iterdir() if path.is_dir())):
        git(bare, "gc", "--quiet", "--prune=now")
        git(bare, "config", "--unset-all", "core.filemode")

    def plain(item: tarfile.TarInfo) -> tarfile.TarInfo:
        item.uid = item.gid = item.mtime = 0
        item.uname = item.gname = ""
        return item

    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz", compresslevel=9) as archive:
        for part in ("remotes", "stores"):
            archive.add(root / part, part, filter=plain)
    (HERE / "recorded.tar.gz.b64").write_bytes(base64.encodebytes(packed.getvalue()))
    text = json.dumps(out, indent=1, ensure_ascii=False).replace(str(root), "<root>")
    (HERE / "recorded.json").write_bytes((text + "\n").encode())
    shutil.rmtree(root)


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).absolute()), int(sys.argv[2]), int(sys.argv[3]))
