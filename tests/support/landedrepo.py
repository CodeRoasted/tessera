"""A landed repository: a bare remote and a clone whose Default branch declares the Registry `dec` (prefix `DEC`, a
directory, sections labelled `<n>. `), converged, its two documents adopted, the commit hook installed. Its commits run
the hook unless `unhooked` makes them, so a test reads what a user's `git commit` answers."""

from __future__ import annotations

from pathlib import Path

from support.world import run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
MOVES = ".tessera/moves"
FIRST, SECOND = "docs/dec/DEC-001-first.md", "docs/dec/DEC-002-second.md"
DECISIONS = """\
[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
REGISTRIES = """\
schema = 15

[project]
name = "landed"
scope = "landed"

[allocator]
remote = "origin"

""" + DECISIONS


def document(*sections: tuple[str, str], title: str = "First") -> str:
    """A document titled `title`, its sections labelled from 1: each `(title, body)`."""
    return f"# {title}\n" + "".join(f"\n## {number}. {name}\n\n{body}\n"
                                    for number, (name, body) in enumerate(sections, 1))


def directory(key: str, prefix: str, path: str) -> str:
    """The declaration of one more directory Registry, its links unjudged."""
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key}"\ncounter_start = 1\ncheck_links = false\n'
            f'\n[registries.{key}.storage]\nkind = "directory"\npath = "{path}"\nfile_name = "{{PREFIX}}-{{n}}.md"\n')


def write(repo: Path, files: dict[str, str | bytes]) -> None:
    for name, content in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            (repo / name).write_bytes(content)
        else:
            write_lf(repo / name, content)


def unhooked(world, repo: Path, message: str, push: bool = False) -> str:
    """Everything in the working tree committed past the hook, and with `push`, pushed to the remote's `main`."""
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    if push:
        world.git(repo, "push", "-q", "--no-verify", "origin", "HEAD:main")
    return world.git(repo, "rev-parse", "HEAD")


def commit(world, repo: Path, message: str):
    """`git add -A && git commit`, the hook run: the completed commit, its two streams in `stdout`."""
    world.git(repo, "add", "-A")
    done = run_bounded(["git", "commit", "-m", message], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")
    done.stdout += done.stderr
    return done


def landed(world, files: dict[str, str | bytes] | None = None, registries: str = REGISTRIES,
           documents: tuple[str, str] = (FIRST, SECOND)) -> Path:
    """The clone, on `main`, which holds `files` beside the two documents (each replaceable by `files`), at the paths
    `documents`."""
    remote = world.bare()
    repo = world.repo("landed")
    write(repo, {CONFIG: registries, documents[0]: document(("One", "Text one."), ("Two", "Text two.")),
                 documents[1]: "# Second\n\nNothing cited.\n", **(files or {})})
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "The registries and their documents")
    world.git(repo, "remote", "add", "origin", str(remote))
    world.git(repo, "push", "-q", "-u", "origin", "main")
    world.record_default(repo, remote)
    for step in (("setup", "converge"), ("setup", "hooks")):
        done = world.tessr(repo, *step)
        assert done.code == 0, done.out + done.err
    return repo


def configure(repo: Path, old: str, new: str) -> None:
    """The one `old` of the configuration replaced by `new`, in the working tree."""
    text = (repo / CONFIG).read_text("utf-8")
    assert text.count(old) == 1, f"{old!r} is not once in the configuration"
    write_lf(repo / CONFIG, text.replace(old, new))


def errors(world, repo: Path, *argv: str) -> list[tuple[str, str]]:
    """The code and the location of each error `tessr check <argv> --json` answers, a refusal's own included."""
    answer = world.tessr(repo, "check", *argv, "--json").json()
    found = answer["errors"] if "errors" in answer else answer["error"]
    return [(error["code"], error["location"]) for error in (found if isinstance(found, list) else [found])]
