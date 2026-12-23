"""Records this directory's fixtures with a published tessr: repositories that release alone set up and judged, and what
it printed. The suite reads what it wrote and never runs it. To record again:

    uv venv /tmp/release && VIRTUAL_ENV=/tmp/release uv pip install --prerelease allow tessr==0.1.0.dev6
    python3 tests/fixtures/schema_upgrade/record.py /tmp/release/bin/tessr [user] [verdicts] [cleared] [scopes]

Every part is recorded, or those named. Every file recorded is text with no CR byte (`written`), which a checkout of
this repository holds for each of its files (AC-186): what is binary is recorded in base64.

- `user-<mode>.fi`: a repository as a user of the release leaves it: set up by `tessr init`, one Entry minted, written
  and cited, every commit passed by the release's own commit hook.
- `verdicts-<mode>.fi`: the history AC-draft-3b2d9d-1's verdicts clause describes, and `verdicts.json`, the code and
  location of each finding `tessr check --tree default --json` of the release gives at its tip, in each mode.
- `cleared-<mode>.fi`: a repository whose `tessr setup clear` ran its first run with the release and landed: `SPEC-1` and
  `SPEC-2` granted, `SPEC-2` retired, `[horizon] start` declared, then the commit that removes `.tessera/`, the Ledger
  still standing. `cleared.json`: what the release's second run plans, `tessr setup clear --plan --json`, in each mode,
  in a repository made from that stream, its Ledgers fetched.
- `scopes.tar.gz.b64`: in base64, the scopes fixture of `tests/support/scopes.py`, `pub` and `priv`, `priv` naming `pub` at `URL`, which
  git rewrites to the bare repository. `remotes/pub.git` and `remotes/priv.git` are bare: `main` of each is at the
  release's schema N, and `refs/recorded/next` is its commit that states the next one, T, and changes nothing else.
  `stores/held.git` is the store of `pub` in `priv`'s clone, fetched at N; `stores/held-kept-out.git` and its `.unread`,
  the same once the release fetched `pub` at T beside it; `stores/empty-kept-out.git` and its `.unread`, what a first
  fetch of `pub` at T leaves.
- `scopes.json`: the release's version, N and T, and what its `tessr check --fetched --json` gave in `priv` over each
  store.
- `pre-commit`: the commit hook the release installed.
- `release.txt`: the version of the release that recorded them."""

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

HERE = Path(__file__).resolve().parent
CONFIG = ".tessera/registries.toml"
MODES = ("remote", "local")
SCHEMA, NEXT = 14, 15
"""N, the release's schema, and T, the next one."""
REGISTRIES = """\
schema = 14

[project]
name = "upgraded"
{local}
[allocator]
remote = "{remote}"

[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{{PREFIX}}-{{n}}.md"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
USER_SPEC = "\n## 1. Errors\n\nThe errors it raises.\n\n## 2. Limits\n\nThe limits it keeps.\n"
USER_README = "# Readme\n\nSee SPEC-1.1 for the errors.\n"
SECTIONS = (("Errors", "The errors it raises."), ("Limits", "The limits it keeps."), ("Inputs", "What it takes in."),
            ("Outputs", "What it gives back."), ("Timing", "How long it waits."))
VERDICTS_README = """\
# Readme

Retitled and rewritten: SPEC-1.1.
Its body alone edited: SPEC-1.2.
Exchanged with the next: SPEC-1.3.
Exchanged with the one before: SPEC-1.4.
Removed: SPEC-1.5.
Never held a section: SPEC-1.9.
Never existed: SPEC-7.
"""


def written(name: str, data: bytes) -> None:
    """`data` recorded as this directory's file `name`; refused when it holds a CR byte."""
    assert b"\r" not in data, f"{name} holds a CR byte: record it in base64"
    (HERE / name).write_bytes(data)


class Sandbox:
    """Where the release runs: a home of its own, and a clock that moves 60 s at each git command, so that the documents'
    commits are the same ones at each recording. The Ledgers' commits are the engine's, at the real time."""

    def __init__(self, tessr: str, root: Path):
        self.tessr_path, self.root, self.clock = tessr, root, 1_790_000_000
        (root / "home").mkdir(parents=True)
        (root / "template").mkdir()

    def run(self, *argv: str, cwd: Path, codes: tuple[int, ...] = (0,)) -> str:
        self.clock += 60
        env = {"HOME": str(self.root / "home"), "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8",
               "GIT_TEMPLATE_DIR": str(self.root / "template"),
               "PATH": f"{Path(self.tessr_path).parent}{os.pathsep}{os.environ['PATH']}",
               "GIT_CONFIG_COUNT": "3", "GIT_CONFIG_KEY_0": "init.defaultBranch", "GIT_CONFIG_VALUE_0": "main",
               "GIT_CONFIG_KEY_1": "user.name", "GIT_CONFIG_VALUE_1": "Test",
               "GIT_CONFIG_KEY_2": "user.email", "GIT_CONFIG_VALUE_2": "test@example.invalid",
               "GIT_AUTHOR_DATE": f"{self.clock} +0000", "GIT_COMMITTER_DATE": f"{self.clock} +0000"}
        done = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=120)
        assert done.returncode in codes, f"{argv}: exit {done.returncode}\n{done.stdout}{done.stderr}"
        return done.stdout


class Recorder(Sandbox):
    def __init__(self, tessr: str, root: Path, name: str, mode: str):
        super().__init__(tessr, root / f"{name}-{mode}")
        self.mode = mode
        self.repo, self.bare = self.root / "repo", self.root / "remote.git"
        self.run("git", "init", "-q", "--bare", str(self.bare), cwd=self.root)
        if mode == "remote":
            self.run("git", "clone", "-q", str(self.bare), str(self.repo), cwd=self.root)
        else:
            self.run("git", "init", "-q", str(self.repo), cwd=self.root)

    def run(self, *argv: str, cwd: Path | None = None, codes: tuple[int, ...] = (0,)) -> str:
        return super().run(*argv, cwd=cwd or self.repo, codes=codes)

    def tessr(self, *argv: str, codes: tuple[int, ...] = (0,)) -> str:
        return self.run(self.tessr_path, *argv, codes=codes)

    def write(self, rel: str, text: str) -> None:
        (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / rel).write_bytes(text.encode())

    def commit(self, message: str, *options: str) -> None:
        self.run("git", "add", "-A")
        self.run("git", "commit", "-q", *options, "-m", message)
        if self.mode == "remote":
            self.run("git", "push", "-q", "-u", "origin", "main")

    def set_up(self) -> str:
        remote = self.mode == "remote"
        config = REGISTRIES.format(local="" if remote else 'default_branch = "main"\n',
                                   remote="origin" if remote else "")
        self.write("README.md", "# Readme\n")
        self.write(CONFIG, config)
        self.commit("Declare Tessera registries")
        if remote:
            self.run("git", "remote", "set-head", "origin", "--auto")
        self.tessr("init")
        self.tessr("mint", "spec", "Errors and limits")
        return config

    def title(self) -> str:
        return (self.repo / "docs/spec/SPEC-1.md").read_text("utf-8").splitlines()[0] + "\n"

    def export(self, name: str) -> None:
        source = self.bare if self.mode == "remote" else self.repo
        self.tessr("system", "engine", "stop")
        written(f"{name}-{self.mode}.fi", self.run("git", "fast-export", "--all", cwd=source).encode())


def user(recorder: Recorder) -> None:
    recorder.set_up()
    recorder.write("docs/spec/SPEC-1.md", recorder.title() + USER_SPEC)
    recorder.write("README.md", USER_README)
    recorder.commit("SPEC-1, and the readme citing its errors")
    recorder.write("docs/spec/SPEC-1.md", recorder.title() + USER_SPEC.replace("it keeps.", "it keeps, each one."))
    recorder.commit("SPEC-1.2 says more")
    recorder.tessr("check", "--tree", "default")
    written("pre-commit", (recorder.repo / ".git/hooks/pre-commit").read_bytes())
    recorder.export("user")


def document(title: str, sections, syntax: str) -> str:
    return title + "".join(f"\n## {number}{syntax} {name}\n\n{body}\n"
                           for number, (name, body) in enumerate(sections, start=1))


def verdicts(recorder: Recorder) -> list[list[str]]:
    config = recorder.set_up()
    title = recorder.title()
    recorder.write("docs/spec/SPEC-1.md", document(title, SECTIONS, "."))
    recorder.commit("SPEC-1 and its five sections")
    recorder.write("README.md", VERDICTS_README)
    recorder.commit("W: the readme cites seven targets", "--no-verify")
    recorder.run("git", "mv", "docs/spec", "docs/specifications")
    config = config.replace('path = "docs/spec"', 'path = "docs/specifications"')
    recorder.write(CONFIG, config)
    recorder.commit("the folder of the Registry moves", "--no-verify")
    recorder.write(CONFIG, config.replace('syntax = "{label}. "', 'syntax = "{label}) "'))
    recorder.write("docs/specifications/SPEC-1.md", document(title, SECTIONS, ")"))
    recorder.commit("the label becomes `{label}) `", "--no-verify")
    _, limits, inputs, outputs, _ = SECTIONS
    edited = (("Faults", "Another text."), (limits[0], "The limits it keeps, each one."), outputs, inputs)
    recorder.write("docs/specifications/SPEC-1.md", document(title, edited, ")"))
    recorder.commit("the edit of five sections", "--no-verify")
    payload = json.loads(recorder.tessr("check", "--tree", "default", "--json", codes=(1,)))
    for error in payload["errors"]:
        print(recorder.mode, error["code"], error["location"], error["message"])
    recorder.export("verdicts")
    return sorted([error["code"], error["location"]] for error in payload["errors"])


CLEAR_KEYS = ("phase", "mode", "remote", "branch", "read", "nothing", "refs", "remote_refs", "witness", "not_rebuilt")
"""What of the second run's plan is the history's and the Ledgers', and not the clone's own files."""


def cleared(recorder: Recorder) -> dict:
    """The first run of the clear, landed as its `next:` says, and the plan of the second one."""
    config = recorder.set_up()
    recorder.tessr("mint", "spec", "Old limits")
    recorder.commit("SPEC-1 and SPEC-2", "--no-verify")
    recorder.tessr("retire", "--now", "SPEC-2", "--by", "SPEC-1")
    start = recorder.run("git", "rev-parse", "HEAD").strip()
    recorder.write(CONFIG, config + f'\n[horizon]\nstart = "{start}"\n')
    recorder.commit("the horizon", "--no-verify")
    plan = json.loads(recorder.tessr("setup", "clear", "--plan", "--json"))
    recorder.tessr("setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"])
    recorder.commit("Clear Tessera", "--no-verify")
    recorder.export("cleared")
    stream = HERE / f"cleared-{recorder.mode}.fi"
    held, clone = recorder.root / "held", recorder.root / "again"
    recorder.run("git", "init", "-q", *(("--bare",) if recorder.mode == "remote" else ()), str(held), cwd=recorder.root)
    recorder.run("sh", "-c", 'git fast-import --quiet < "$0"', str(stream), cwd=held)
    if recorder.mode == "remote":
        recorder.run("git", "clone", "-q", str(held), str(clone), cwd=recorder.root)
        recorder.run("git", "fetch", "-q", "--no-tags", "origin", LEDGERS, cwd=clone)
    else:
        clone = held
        recorder.run("git", "reset", "-q", "--hard", "main", cwd=clone)
    second = json.loads(recorder.run(recorder.tessr_path, "setup", "clear", "--plan", "--json", cwd=clone))
    recorder.run(recorder.tessr_path, "system", "engine", "stop", cwd=clone)
    return {key: second[key] for key in CLEAR_KEYS}


LEDGERS = "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*"
"""What the release's fetch of the Ledgers writes in a clone of a remote."""


URL = "https://pub.invalid/pub.git"
STORE = ".git/tessera/scopes/pub.git"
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


def scopes(box: Sandbox) -> None:
    root, remotes, stores = box.root, box.root / "remotes", box.root / "stores"
    remotes.mkdir()
    stores.mkdir()

    def git(cwd: Path, *argv: str) -> str:
        return box.run("git", *argv, cwd=cwd).strip()

    def tessr(cwd: Path, *argv: str, codes: tuple[int, ...] = (0,)) -> str:
        return box.run(box.tessr_path, *argv, cwd=cwd, codes=codes)

    def landed(clone: Path, message: str) -> None:
        git(clone, "add", "-A")
        git(clone, "commit", "-q", "--no-verify", "-m", message)
        git(clone, "push", "-q", "origin", "main")

    def configured(clone: Path, extra: str, message: str) -> None:
        (clone / CONFIG).write_bytes((clone / CONFIG).read_bytes() + extra.encode())
        landed(clone, message)

    def initialised(name: str) -> Path:
        clone = root / f"{name}-clone"
        git(root, "init", "-q", "--bare", "-b", "main", f"remotes/{name}.git")
        git(root, "clone", "-q", str(remotes / f"{name}.git"), clone.name)
        git(clone, "commit", "-q", "--allow-empty", "-m", "root")
        git(clone, "push", "-q", "origin", "main")
        git(clone, "remote", "set-head", "origin", "--auto")
        tessr(clone, "init", "--defaults", "--preset", "decisions")
        landed(clone, "Declare Tessera registries")
        tessr(clone, "init")
        return clone

    git(root, "config", "--global", f"url.{(remotes / 'pub.git').as_posix()}.insteadOf", URL)
    pub = initialised("pub")
    configured(pub, NUMBERED, "pub numbers its sections")
    for title in ("Engine", "Old engine"):
        tessr(pub, "mint", "adr", title)
    (pub / "docs/adr/ADR-1.md").write_bytes(ENGINE.encode())
    landed(pub, "pub: two decisions")
    tessr(pub, "retire", "--now", "ADR-2", "--by", "ADR-1")
    priv = initialised("priv")
    tessr(priv, "mint", "adr", "Own")
    configured(priv, f'\n[scopes.pub]\nurl = "{URL}"\n', "priv cites pub")
    (priv / "docs/notes.md").write_bytes(NOTES.encode())
    landed(priv, "priv: notes")
    for clone in (pub, priv):
        text, count = re.subn(r"^schema = 14$", f"schema = {NEXT}", (clone / CONFIG).read_text("utf-8"), flags=re.M)
        assert count == 1, text
        (clone / CONFIG).write_bytes(text.encode())
        git(clone, "commit", "-q", "--no-verify", "-am", f"schema {NEXT}")
        git(clone, "push", "-q", "origin", "HEAD:refs/recorded/next")

    out = {"release": tessr(root, "--version").strip(), "schema": SCHEMA, "next": NEXT}
    held, empty = root / "held", root / "empty"
    for clone in (held, empty):
        git(root, "clone", "-q", str(remotes / "priv.git"), clone.name)

    def kept(clone: Path, name: str) -> None:
        tessr(clone, "system", "fetch")
        out[name] = json.loads(tessr(clone, "check", "--fetched", "--json", codes=(0, 1)))
        shutil.copytree(clone / STORE, stores / f"{name}.git")
        if (clone / f"{STORE}.unread").exists():
            shutil.copyfile(clone / f"{STORE}.unread", stores / f"{name}.git.unread")

    kept(held, "held")
    readable = git(remotes / "pub.git", "rev-parse", "main")
    git(remotes / "pub.git", "update-ref", "refs/heads/main", "refs/recorded/next")
    kept(held, "held-kept-out")
    kept(empty, "empty-kept-out")
    git(remotes / "pub.git", "update-ref", "refs/heads/main", readable)
    for clone in (pub, priv, held, empty):
        tessr(clone, "system", "engine", "stop")
    for bare in (*remotes.iterdir(), *(path for path in stores.iterdir() if path.is_dir())):
        git(bare, "gc", "--quiet", "--prune=now")
        git(bare, "config", "--unset-all", "core.filemode")

    def plain(item: tarfile.TarInfo) -> tarfile.TarInfo:
        item.uid = item.gid = item.mtime = 0
        item.uname = item.gname = ""
        return item

    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz", compresslevel=9) as archive:
        for part in (remotes, stores):
            archive.add(part, part.name, filter=plain)
    written("scopes.tar.gz.b64", base64.encodebytes(packed.getvalue()))
    written("scopes.json", (json.dumps(out, indent=1, ensure_ascii=False) + "\n").encode())


PARTS = ("user", "verdicts", "cleared", "scopes")


def main() -> None:
    tessr, parts = str(Path(sys.argv[1]).absolute()), sys.argv[2:] or PARTS
    assert set(parts) <= set(PARTS), f"the parts are {', '.join(PARTS)}"
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        if "user" in parts:
            for mode in MODES:
                user(Recorder(tessr, root, "user", mode))
        for name, record in (("verdicts", verdicts), ("cleared", cleared)):
            if name in parts:
                found = {mode: record(Recorder(tessr, root, name, mode)) for mode in MODES}
                written(f"{name}.json", (json.dumps(found, indent=1) + "\n").encode())
        if "scopes" in parts:
            scopes(Sandbox(tessr, root / "scopes"))
        written("release.txt", subprocess.run([tessr, "--version"], capture_output=True, timeout=120).stdout)


if __name__ == "__main__":
    main()
