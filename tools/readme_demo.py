"""The demo repository behind the README's two captures: VS Code reading citations through the Tessera extension, and
Claude Code's Prompt hint. It is built from nothing at a path you name, by the `tessr` on your `PATH`,
the one the editor and Claude Code run, and prints the shot list: what to open, point at and type.

    python3 tools/readme_demo.py <path>

`<path>` is the clone, opened in VS Code; its remote, a bare repository, is `<path>.origin.git` beside it. Neither may
exist. The clone holds three decision records citing each other, one of them by a section, a glossary of two declared
names, Tessera initialised, and `tessr setup agents` run and committed; then, left uncommitted so that the commit hook
does not refuse it, a line of DEC-2 that cites a record no clone took, for the editor to mark. Its commits are Ada's,
dated 2026-01-01, as tools/readme_cast.py's are: that tool builds the same repository, less the uncommitted line, for
the README's terminal animation.

Exit 0 prints the shot list, each line it quotes from `tessr` printed by this run; exit 1 names the step that failed
and what it printed; exit 2: `<path>` or its remote exists, or no `tessr` is on the `PATH`."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

IDENTITY = {"GIT_AUTHOR_NAME": "Ada", "GIT_AUTHOR_EMAIL": "ada@example.com", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
            "GIT_COMMITTER_NAME": "Ada", "GIT_COMMITTER_EMAIL": "ada@example.com",
            "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
"""Every commit's author, committer and date, so a build's commits, and the digests `tessr` prints of them, are the
same on every run."""

CONFIGURATION = """schema = 15

[project]
name = "acme"
scope = "acme"

[allocator]
remote = "origin"

[registries.decisions]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.decisions.storage]
kind = "directory"
path = "docs/decisions"

[global]
key = "glossary"
prefix = "TERM"
title = "Glossary"
files = ["docs/glossary.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[mcp]
clients = ["claude-code"]
"""
"""The configuration: a Registry of decisions, `DEC`, a prefix Tessera's own repository does not declare, so no id of
the demo cites one of its entries; and the Global registry of declared names, the rows of
`docs/glossary.md`'s table, keyed by `Name`; written whole, as `tessr init --defaults` would draft it with
these two registries, and the MCP door's client Claude Code."""

RECORDS = {
    "DEC-1": ("Use PostgreSQL",
              "## Decision\n\nStore jobs and accounts in PostgreSQL 16.\n\n"
              "## Consequences\n\nThe nightly backup covers the job queue of DEC-3.\n"),
    "DEC-2": ("Cache reads",
              "Reads go through a read cache in front of the store DEC-1.decision chose.\n"),
    "DEC-3": ("Queue jobs in the database",
              "Each job waits in a table of the store DEC-1.decision chose, and reads its settings through DEC-2.\n"),
}
"""The decision records, by id, each with its title and the body below its title line: DEC-2 and DEC-3 cite DEC-1's
section `Decision`, DEC-1 cites DEC-3, DEC-3 cites DEC-2, and DEC-2 and DEC-3 name declared names."""

NAMES = (("Job", ("jobs",), "A unit of work the queue of DEC-3 holds until a worker takes it."),
         ("Read cache", (), "The cache DEC-2 puts in front of the store."))
"""The declared names, each with its aliases and the meaning its glossary row writes."""

BROKEN = "Entries expire as DEC-7 says.\n"
"""The line, appended to DEC-2 and left uncommitted, that cites a number no clone took: the editor's red Citation."""

PROMPT = "Why does a job wait in the store DEC-1.decision chose rather than in the read cache?"
"""The prompt the shot list has typed in Claude Code: it names an Address and two declared names."""


class Failed(Exception):
    """A step of the build exited other than expected: its message names the step and what it printed."""


def run(argv: list[str], cwd: Path, env: dict[str, str], exits: int = 0, given: bytes = b"") -> str:
    """`argv` run in `cwd`, `given` its standard input; its output and error output together, decoded. A run that
    exits other than `exits` raises `Failed`."""
    done = subprocess.run(argv, cwd=cwd, env=env, input=given, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=300)
    shown = done.stdout.decode("utf-8", "replace")
    if done.returncode != exits:
        raise Failed(f"{' '.join(argv)} in {cwd} exited {done.returncode}, not {exits}:\n{shown}")
    return shown


def write(path: Path, text: str) -> None:
    """`text` written to `path` as UTF-8 with LF line ends, its folder made first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def build(clone: Path, remote: Path, env: dict[str, str], tessr: list[str]) -> None:
    """The demo repository at `clone`, with its bare remote at `remote`, neither existing yet, built by `tessr` (the
    argv that runs it) under `env`; every commit pushed to `main`. The uncommitted line `BROKEN` is not written."""
    def git(*argv: str) -> str:
        return run(["git", *argv], clone, env)

    def tessera(*argv: str) -> str:
        return run([*tessr, *argv], clone, env)

    run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], remote.parent, env)
    clone.mkdir()
    git("init", "-q", "-b", "main")
    write(clone / "README.md", "# acme\n\nA job queue, and the decisions behind it.\n")
    git("add", ".")
    git("commit", "-q", "-m", "First commit")
    git("remote", "add", "origin", str(remote))
    git("push", "-q", "origin", "main")
    git("remote", "set-head", "origin", "--auto")
    write(clone / ".tessera/registries.toml", CONFIGURATION)
    write(clone / "docs/glossary.md", "# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n")
    git("add", ".")
    git("commit", "-q", "-m", "Declare Tessera registries")
    git("push", "-q", "origin", "main")
    tessera("init")
    tessera("setup", "converge", "--new-ledger", "decisions", "--new-ledger", "glossary")
    git("add", ".")
    git("commit", "-q", "-m", "Create the registries")
    for name, aliases, _ in NAMES:
        tessera("mint", "glossary", name, *[option for alias in aliases for option in ("--alias", alias)])
    for address, (title, _) in RECORDS.items():
        minted = tessera("mint", "decisions", title)
        if not minted.startswith(f"{address}\t"):
            raise Failed(f"tessr mint decisions {title!r} took {minted.split(chr(9))[0]!r}, not {address}")
    write(clone / "docs/glossary.md", "# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n" +
          "".join(f"| {name} | {', '.join(aliases)} | {meaning} |\n" for name, aliases, meaning in NAMES))
    for address, (title, body) in RECORDS.items():
        write(clone / f"docs/decisions/{address}.md", f"# {address} — {title}\n\n{body}")
    git("add", ".")
    git("commit", "-q", "-m", "Three decisions and a glossary")
    tessera("setup", "agents")
    git("add", ".")
    git("commit", "-q", "-m", "Instructions, skills and the plugin for coding agents")
    git("push", "-q", "origin", "main")


def shot_list(clone: Path, env: dict[str, str], tessr: list[str]) -> str:
    """The shot list for `clone`, built and with `BROKEN` written: what to open and point at in VS Code, and what to
    type in Claude Code, each line it quotes from `tessr` printed by this run."""
    version = run([*tessr, "--version"], clone, env).strip()
    finding = run([*tessr, "check"], clone, env, exits=1)
    refused = next(line for line in finding.split("\n") if line.startswith("tessr: error["))
    hook = json.loads(run([*tessr, "system", "hint", "--hook", "claude-code"], clone, env,
                          given=json.dumps({"prompt": PROMPT}).encode("utf-8")))
    note = hook["hookSpecificOutput"]["additionalContext"]
    return f"""Demo repository: {clone}  (remote {clone}.origin.git), built by {version}

VS Code capture, docs/readme/vscode-hover.gif
  Start VS Code from a terminal at the clone's root, `code {clone}`, so it inherits the PATH where `tessr` is, with
  the Tessera extension installed (UG-5.2: editors/vscode, npm ci, npm run package, code --install-extension).
  1. Open docs/decisions/DEC-3.md. DEC-1.decision and DEC-2 read underlined: citations that open.
  2. Point at DEC-2: the card shows "DEC-2 · Cache reads", its registry, path:line, state and lead paragraph.
  3. Point at DEC-1.decision, the section citation: the card of DEC-1's section "Decision".
  4. Press F12 on DEC-1.decision: the editor opens docs/decisions/DEC-1.md at "## Decision". Go back.
  5. Point at "job" in "Each job waits": the card of the declared name Job (alias "jobs"), headed by the name, with
     the meaning its glossary row writes.
  6. Open docs/decisions/DEC-2.md. Its last line, uncommitted, cites DEC-7, a number no clone took: it reads red, with a
     squiggle. Point at it: the editor's own hover shows the diagnostic, which `tessr check` prints as
       {refused}
     (the editor's server never fetches, so its wording of the ledgers may differ).
  7. Point at "read cache" in DEC-2's first line: the card of the declared name Read cache.

Claude Code capture, docs/readme/claude-hint.png
  In a terminal at the clone's root, start Claude Code with the plugin `tessr setup agents` wrote:
    cd {clone} && claude --plugin-dir .claude/plugins/tessera
  Type this prompt and send it:
    {PROMPT}
  Under the prompt, the Prompt hint's line appears, as `tessr system hint --hook claude-code` printed it in this run:
    {hook["systemMessage"]}
  and the agent receives this note:
{chr(10).join("    " + line for line in note.split(chr(10)))}
  The first prompt of a session may get nothing while the engine starts (UG-6.3): send it again if so.
  Capture the prompt with the line under it, before the agent's answer scrolls it away.
"""


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__.split("\n\n")[1].strip(), file=sys.stderr)
        return 2
    clone = Path(argv[0]).resolve()
    remote = clone.with_name(clone.name + ".origin.git")
    found = shutil.which("tessr")
    if clone.exists() or remote.exists() or found is None:
        print(f"readme_demo: {clone if clone.exists() else remote} exists" if found else
              "readme_demo: no tessr on the PATH", file=sys.stderr)
        return 2
    clone.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, **IDENTITY}
    try:
        build(clone, remote, env, [found])
        with (clone / "docs/decisions/DEC-2.md").open("ab") as record:
            record.write(BROKEN.encode("utf-8"))
        print(shot_list(clone, env, [found]), end="")
    except Failed as failed:
        print(f"readme_demo: {failed}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
