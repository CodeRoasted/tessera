"""Ten users of the published release, each with a repository of its own, who upgrade to the build under judgement.

    python3 journeys.py <commit> <journey>      one journey, in this process (what `run-journeys` starts in each lane)

Each journey is made and used with tessr 0.1.0.dev6 from the package index, then its roles install the wheel of
<commit> over it and follow every `next:` as printed (`walk.Walker`)."""
from __future__ import annotations

import os
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

from lab import CONFIG, OLD, TRIALS, Clone, Done, Role, SetupFailed, full, quiet, wheel
from walk import LAND, SCOPE_MOVE, SCOPE_UPGRADE, UPGRADE, Walker

HEAD = """schema = 14

[project]
name = "{name}"
{local}{scope}
[allocator]
remote = "{remote}"
"""


def table(key: str, prefix: str, path: str, kind: str = "directory", extra: str = "", lifetime: str = "") -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key.title()}"\ncounter_start = 1\n{lifetime}'
            f'\n[registries.{key}.storage]\nkind = "{kind}"\npath = "{path}"\n{extra}')


NUMBERED = """
[registries.{key}.document]
kind = "markdown"

[[registries.{key}.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
GLOBAL = """
[global]
key = "lexicon"
prefix = "TERM"
title = "Lexicon"
files = ["docs/glossary.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""


class World:
    def __init__(self, commit: str, name: str):
        self.name, self.new = name, wheel(commit)
        label = Path(commit).name if Path(commit).is_dir() else full(commit)[:12]
        self.root = TRIALS / "journeys" / label / name
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        self.lines = open(self.root / "transcript.txt", "w")
        self.violations: list = []
        self.clones: list[Clone] = []
        self.remote = True

    def log(self, text: str) -> None:
        self.lines.write(text + "\n")
        self.lines.flush()

    def role(self, name: str) -> Role:
        return Role(name, self.root, self.log)

    def clone(self, role: Role, name: str | None = None, source: str = "origin.git", options: str = "",
              hooks: bool = True) -> Clone:
        path = self.root / "work" / (name or role.name)
        path.parent.mkdir(exist_ok=True)
        quiet("git", "clone", "-q", *options.split(), f"file://{self.root}/{source}", str(path), env=role.env)
        found = Clone(role, path, self.log)
        self.clones.append(found)
        if hooks:
            found.must("tessr setup hooks")
        return found

    def start(self, role: Role, config: str, files: dict[str, str], remote: bool = True, name: str = "origin.git",
              scope: str = "") -> Clone:
        """A repository set up by the release as its guide says: the configuration landed, then `tessr init`."""
        self.remote = remote
        path = self.root / "work" / (role.name if name == "origin.git" else name.removesuffix(".git"))
        path.mkdir(parents=True)
        clone = Clone(role, path, self.log)
        self.clones.append(clone)
        clone.git("init", "-q")
        if remote:
            quiet("git", "init", "-q", "--bare", "-b", "main", str(self.root / name), env=role.env)
            clone.git("remote", "add", "origin", f"file://{self.root}/{name}")
        clone.write(CONFIG, HEAD.format(name=name.removesuffix(".git"), local="" if remote else 'default_branch = "main"\n',
                                        remote="origin" if remote else "",
                                        scope=f'scope = "{scope}"\n' if scope else "") + config)
        for rel, text in files.items():
            clone.write(rel, text)
        clone.must("git add -A && git commit -q -m 'Declare Tessera registries'")
        if remote:
            clone.must("git push -q -u origin main && git remote set-head origin --auto")
        clone.must("tessr init")
        return clone

    def save(self, clone: Clone, message: str, push: bool = True) -> None:
        """A commit of the release's days, through its hook, and pushed."""
        clone.must(f"git add -A && git commit -q -m '{message}'")
        if push and self.remote:
            clone.must("git push -q origin HEAD")

    def walker(self, clone: Clone, land=None, **more) -> Walker:
        def push():
            if not self.remote:
                return
            clone.must("git push -q origin HEAD")
        return Walker(clone, land or push, self.violations, **more)

    def bad(self, kind: str, text: str) -> None:
        self.violations.append((kind, text))
        self.log(f"!!! {kind}: {text}")

    def expect(self, found: bool, kind: str, text: str) -> None:
        if not found:
            self.bad(kind, text)

    # what every journey shares after the upgrade

    def waits(self, clone: Clone, registry: str, entry: str, when: str, drafting: bool = False) -> None:
        """RUL-208.4 and .5: each command that writes, or plans to, waits for the landing with one route, and leaves
        the tracked files and the Ledgers as they were; a read of the ledgers' state too (AC-draft-3b2d9d-1). A tree
        that does not draft has nothing for `tessr draft stop` to plan, and may say so."""
        before = clone.shared()
        for command in ("tessr status", f"tessr mint {registry} 'Too early'", "tessr sync", "tessr sync --plan",
                        f"tessr retire {entry} --force --plan", "tessr setup converge", "tessr draft stop --plan",
                        f"tessr ledger reset {registry} --plan"):
            done = clone.sh(command)
            lines = done.nexts
            if command.startswith("tessr draft") and not drafting and "holds no line" in done.text:
                continue
            if done.code != 1 or "E-CONFIG-SCHEMA" not in done.codes:
                self.bad("writer-not-waiting", f"RUL-208.4, {when}: `{command}` exit {done.code}, codes {done.codes}")
            elif len(lines) != 1 or not LAND.fullmatch(lines[0]):
                kind = "two-routes" if len(lines) != 1 or LAND.match(lines[0]) else "next-text"
                self.bad(kind, f"RUL-208.5, {when}: `{command}` prints {lines}")
        after = clone.shared()
        self.expect(before == after, "waiting-writes", f"RUL-208.4, {when}: a refused command changed what is shared:\n"
                                                       f"{before}\n---\n{after}")

    def fetches(self, clone: Clone, raised: bool) -> None:
        """RUL-208.1 to .3: the fetch works during the bump, read by the tree's configuration once it is raised."""
        done = clone.sh("tessr system fetch")
        if raised:
            told = f"worktree (default branch at schema {OLD}, this tool reads schema {clone.role.schema})"
            self.expect(done.code == 0, "fetch-refused", f"RUL-208.2: tessr system fetch exit {done.code}: {done.text}")
            self.expect(told in done.text or not self.remote, "fetch-line", f"RUL-208.2: no `{told}` in {done.text!r}")
        else:
            self.expect(done.code == 1 and len(done.nexts) == 1 and bool(LAND.fullmatch(done.nexts[0])),
                        "fetch-neither", f"RUL-208.3: with neither file at the tool's schema, exit {done.code}, "
                                         f"next: {done.nexts}")

    def move(self, clone: Clone, walker: Walker, registry: str, entry: str, land=None, repairs: bool = False) -> None:
        """The upgrade of the first clone: from `tessr check` to a green Default branch, one line changed."""
        clone.role.install(str(self.new))
        clone.bumping = True
        first = clone.sh("tessr check")
        want = f"set schema = {clone.role.schema}"
        self.expect(first.code == 1 and first.codes == ["E-CONFIG-SCHEMA"] and first.nexts == [want], "first-refusal",
                    f"AC-draft-3b2d9d-1: the first check gives {first.codes}, next: {first.nexts}, not one {want!r}")
        self.waits(clone, registry, entry, "before the number is raised")
        self.fetches(clone, raised=False)
        walker.green("tessr check")
        self.waits(clone, registry, entry, "with the bump in the working tree")
        self.fetches(clone, raised=True)
        changed = clone.git("diff", "--numstat")
        if not repairs:
            self.expect(changed == f"1\t1\t{CONFIG}", "bump-size", f"AC-draft-3b2d9d-1: the bump is {changed!r}")
        clone.must("git add -A")
        walker.green("tessr check --tree staged")
        walker.commit("The schema bump")
        walker.green("tessr check --tree HEAD")
        self.waits(clone, registry, entry, "with the bump committed and not landed") if self.remote else None
        (land or walker.land)()
        clone.bumping = False
        walker.green("tessr check --tree default")
        walker.green("tessr status")
        walker.green("tessr sync")
        self.settle(clone, walker)

    def settle(self, clone: Clone, walker: Walker) -> None:
        """What `tessr sync` wrote and named no commit for is a violation; a clean tree is the end."""
        left = clone.git("status", "--porcelain")
        self.expect(not left, "left-over", f"after every next: line, git status still says {left!r}")

    def goes_on(self, clone: Clone, walker: Walker, registry: str, title: str, body: str = "") -> str:
        """A day's work with the new build: a mint, its text, a commit and a landing."""
        done = walker.green(f"tessr mint {registry} '{title}'")
        if done.code:
            return ""
        entry, path = done.out.splitlines()[0].split("\t")[:2]
        if body:
            clone.write(path, clone.read(path).rstrip("\n") + "\n" + body)
        clone.must("git add -A")
        walker.green("tessr check --tree staged")
        walker.commit(f"{entry}, {title}")
        walker.land()
        walker.green("tessr check --tree default")
        return entry

    def end(self) -> int:
        for clone in self.clones:
            clone.sh("tessr system engine stop", show=False)
        shutil.rmtree(self.root / "env", ignore_errors=True)
        return len(self.violations)


def slugs(clone: Clone, world: World) -> None:
    """Decisions that cite each other's sections by their slugs, one heading renamed since."""
    clone.write("docs/decisions/0003-expire.md", "# Expire reads\n\n## Rule\n\nAs DEC-1.decision and DEC-2 say.\n")
    clone.must("tessr adopt docs/decisions/0003-expire.md")
    world.save(clone, "DEC-3")
    clone.edit("docs/decisions/0001-use-postgres.md", "## Decision", "## Storage")
    clone.sh("tessr check")
    clone.must("tessr fix")
    world.save(clone, "Decision becomes Storage, its citers with it")


def remote_directory(w: World) -> None:
    """Remote mode; a folder `tessr init --defaults` found, with files named by number; sections cited by their slugs, a
    heading renamed since; a merge in the history; no identity baseline; the hook the release installed."""
    alice = w.role("alice")
    path = w.root / "work" / "alice"
    path.mkdir(parents=True)
    c = Clone(alice, path, w.log)
    w.clones.append(c)
    quiet("git", "init", "-q", "--bare", "-b", "main", str(w.root / "origin.git"), env=alice.env)
    c.must(f"git init -q && git remote add origin file://{w.root}/origin.git")
    c.write("docs/decisions/0001-use-postgres.md", "# Use Postgres\n\n## Decision\n\nStore jobs in Postgres.\n")
    c.write("docs/decisions/0002-cache.md", "# Cache reads\n\n## Decision\n\nIn front of DEC-1.decision.\n")
    c.write("README.md", "# acme\n\nRead DEC-1 then [the cache](docs/decisions/0002-cache.md).\n")
    c.must("git add -A && git commit -q -m Documents && git push -q -u origin main && git remote set-head origin --auto")
    c.must("tessr init --defaults")
    c.must("git add .tessera && git commit -q -m 'Declare Tessera registries' && git push -q origin main && tessr init")
    slugs(c, w)
    c.must("git switch -q -c topic")
    c.edit("docs/decisions/0002-cache.md", "In front of", "In memory, in front of")
    w.save(c, "On a topic branch")
    c.must("git switch -q main")
    c.edit("README.md", "# acme", "# Acme")
    w.save(c, "On main meanwhile")
    c.must("git merge -q --no-ff -m 'Merge topic' topic && git push -q origin main && tessr check --tree default")
    walker = w.walker(c)
    w.move(c, walker, "decisions", "DEC-1")
    w.goes_on(c, walker, "decisions", "Queue jobs", "\n## Decision\n\nQueue what DEC-1.storage holds.\n")
    c.edit("docs/decisions/0001-use-postgres.md", "## Storage", "## Where jobs live")
    walker = w.walker(c, allowed={"E-CITE-STALE"})
    walker.green("tessr check")
    c.must("git add -A")
    walker.green("tessr check --tree staged")
    walker.commit("Storage becomes Where jobs live")
    walker.land()
    walker.green("tessr check --tree default")


def local_names(w: World) -> None:
    """Local mode, no remote; a glossary of declared names, one retired and its row renamed; a view of the knowledge
    base exported by the release, which the new build must still read, serve and merge."""
    alice = w.role("alice")
    c = w.start(alice, table("notes", "NOTE", "docs/notes") + GLOBAL,
                {"README.md": "# solo\n\nThe Job queue holds jobs.\n",
                 "docs/glossary.md": "| Name | Aliases | Meaning |\n|---|---|---|\n",
                 "views.toml": 'schema = 1\n\n[views.public]\ninclude = ["*"]\nhistory = true\n'}, remote=False, scope="solo")
    c.must("tessr mint lexicon 'Job queue' --alias JQ")
    c.must("tessr mint notes 'First note'")
    c.write("docs/notes/NOTE-1.md", "# NOTE-1 — First note\n\n## Why\n\nThe Job queue, or JQ, is read by NOTE-1.\n")
    c.edit("docs/glossary.md", "| Job queue | JQ |  |", "| Job queue | JQ | Where jobs wait. |")
    w.save(c, "A name and a note")
    c.must("tessr retire --name 'Job queue' --by 'Work queue'")
    c.edit("docs/glossary.md", "| Job queue |", "| Work queue |")
    c.sh("tessr check")
    c.must("tessr fix name 'Job queue' 'Work queue'")
    w.save(c, "The Job queue becomes the Work queue")
    c.must("tessr sync")
    if c.git("status", "--porcelain"):
        w.save(c, "Record what tessr sync wrote")
    c.must("tessr check --tree default")
    c.must("tessr system identity")
    c.must(f"tessr kb export public --out {w.root}/before.kb.zip")
    old_text = c.must(f"tessr kb text {w.root}/before.kb.zip").out
    walker = w.walker(c)
    w.move(c, walker, "notes", "NOTE-1")
    w.goes_on(c, walker, "notes", "Second note", "\n## Why\n\nThe Work queue of NOTE-1.why.\n")
    walker.green("tessr mint lexicon 'Dead letter'")
    c.must("git add -A")
    walker.commit("A second name")
    walker.green("tessr check --tree default")
    folder = w.root / "kb"
    folder.mkdir()
    shutil.copy(w.root / "before.kb.zip", folder / "before.kb.zip")
    (folder / "trust.toml").write_text('schema = 1\n\n[files."before.kb.zip"]\ntrusted = true\n')
    new_text = c.sh(f"tessr kb text {w.root}/before.kb.zip")
    w.expect(new_text.out == old_text, "kb-text", "the release's knowledge base file reads otherwise with the new build")
    walker.green(f"tessr kb verify {folder}/before.kb.zip --trust {folder}/trust.toml") if "--trust" in c.sh(
        "tessr kb verify --help", show=False).out else c.sh(f"tessr kb verify {folder}/before.kb.zip")
    reader = Clone(alice, folder, w.log)
    done = reader.sh(f"TESSR_KB_DIR={folder} tessr brief solo::NOTE-1")
    w.expect(done.code == 0, "kb-folder", f"the new engine does not serve the release's file: {done.text[:300]}")
    reader.sh(f"TESSR_KB_DIR={folder} tessr system engine stop", show=False)
    walker.green(f"tessr kb export public --out {w.root}/after.kb.zip")


def file_registries(w: World) -> None:
    """Remote mode; three File registries: rulings under level-2 headings, a backlog in a table, temporary tasks, one of
    them closed; citations between their rows and a folder of decisions; a task closed after the upgrade."""
    alice = w.role("alice")
    rows = '\n[registries.{key}.rows]\non = "heading"\nlevel = 2\nsyntax = "{{id}} — {{title}}"\n'
    config = (table("decisions", "DEC", "docs/decisions")
              + table("rulings", "RUL", "docs/rulings.md", "file", rows.format(key="rulings"))
              + table("backlog", "BL", "docs/backlog.md", "file",
                      '\n[registries.backlog.rows]\non = "table"\nkey = "id"\ncolumn = "Id"\ntitle_column = "What"\n')
              + table("tasks", "TK", "docs/tasks.md", "file", rows.format(key="tasks"), 'lifetime = "temporary"\n'))
    c = w.start(alice, config, {"README.md": "# rows\n", "docs/rulings.md": "# Rulings\n", "docs/tasks.md": "# Tasks\n",
                                "docs/backlog.md": "# Backlog\n\n| Id | What | Owner |\n|---|---|---|\n"})
    for what in ("rulings 'Never on Friday'", "rulings 'Two reviewers'", "backlog 'Faster start'", "backlog 'Less memory'",
                 "tasks 'Write the cache'", "tasks 'Measure it'", "decisions 'Use Postgres'"):
        c.must(f"tessr mint {what}")
    c.write("docs/decisions/DEC-1.md", "# DEC-1 — Use Postgres\n\nAs RUL-1 rules, for BL-2.\n")
    c.write("docs/tasks.md", c.read("docs/tasks.md") + "\nFor BL-1, as TK-1 and RUL-2 say.\n")
    c.write("README.md", "# rows\n\nSee RUL-2, BL-1 and DEC-1.\n")
    w.save(c, "Rows and a decision")
    text = c.read("docs/tasks.md")
    c.write("docs/tasks.md", re.sub(r"## TK-1 .*?(?=## TK-2)", "", text, flags=re.S))
    w.save(c, "Close TK-1")
    c.must("tessr sync")
    c.must("tessr check --tree default")
    walker = w.walker(c)
    w.move(c, walker, "rulings", "RUL-1")
    for registry in ("rulings", "backlog", "tasks", "decisions"):
        w.goes_on(c, walker, registry, "After the upgrade")
    c.write("docs/tasks.md", "# Tasks\n")
    c.must("git add -A")
    walker.green("tessr check --tree staged")
    walker.commit("Close the tasks")
    walker.land()
    walker.green("tessr sync")
    walker.green("tessr check --tree default")


def shapes(w: World) -> None:
    """Remote mode; one Registry under `enforce = "new"` whose old Entry was over the cap when the shape landed and grew
    since, which schema 15 refuses (AC-593): it is shortened in the bump's own commit; one under `"all"`."""
    alice = w.role("alice")
    c = w.start(alice, table("specs", "SPEC", "docs/specs") + table("notes", "NOTE", "docs/notes"), {"README.md": "# shapes\n"})
    c.must("tessr mint specs 'Old and long' && tessr mint specs 'Old and short' && tessr mint notes 'One'")
    lines = "".join(f"Line {n}.\n" for n in range(1, 21))
    c.write("docs/specs/SPEC-1.md", f"# SPEC-1 — Old and long\n\n## Text\n\n{lines}")
    c.write("docs/notes/NOTE-1.md", "# NOTE-1 — One\n\n**Status:** open\n\n## Why\n\nBecause of SPEC-1.text.\n")
    w.save(c, "Three documents")
    c.write(CONFIG, c.read(CONFIG) + '\n[registries.specs.shape]\nenforce = "new"\nmax_lines = 12\n'
            '\n[registries.notes.shape]\nenforce = "all"\nmax_lines = 30\nheadings = "closed"\n'
            '\n[[registries.notes.shape.sections]]\ntitle = "Why"\n'
            '\n[[registries.notes.shape.fields]]\nname = "Status"\nvalue = "enum"\nvalues = ["open", "closed"]\n')
    w.save(c, "Shapes")
    c.write("docs/specs/SPEC-1.md", c.read("docs/specs/SPEC-1.md") + "Line 21.\nLine 22.\n")
    w.save(c, "SPEC-1 grows, which the release allows")
    c.must("tessr check --tree default")

    def shorten(clone: Clone, found) -> None:
        at_most = int(re.search(r"(\d+) lines", found.string)[1])
        if "or raise max_lines" in found.string and walker.waiting():
            kept = clone.read(CONFIG)
            clone.edit(CONFIG, "max_lines = 12", "max_lines = 40")
            done = clone.sh("tessr check")
            w.expect(done.code == 0, "offered-route-refused", f"while a bump waits, `{found.string}` offers a second route, "
                     f"and taking it is refused {done.codes}, next: {done.nexts}")
            clone.write(CONFIG, kept)
        text = clone.read("docs/specs/SPEC-1.md").splitlines(keepends=True)
        clone.write("docs/specs/SPEC-1.md", "".join(text[:at_most]))
        clone.log(f"    (SPEC-1 is cut to {at_most} lines)")

    walker = w.walker(c, allowed={"E-SHAPE-LINES"}, answers={r"^shorten SPEC-1 .*\d+ lines": shorten})
    w.move(c, walker, "specs", "SPEC-1", repairs=True)
    size = len(c.read("docs/specs/SPEC-1.md").splitlines())
    w.expect(size == 24, "ratchet", f"ADR-21.2: SPEC-1 must pass at its 24 lines of the shape's baseline; it was cut to {size}")
    walker = w.walker(c)
    w.goes_on(c, walker, "specs", "New")
    c.write("docs/specs/SPEC-1.md", c.read("docs/specs/SPEC-1.md").replace("Line 3.\n", ""))
    c.must("git add -A")
    walker.commit("SPEC-1 one line shorter")
    walker.land()
    walker.green("tessr check --tree default")


def debt_ignore(w: World) -> None:
    """Remote mode; an old repository taken with its debt: a debt file, a history file, an excluded folder, one finding in
    the ignore list; the debt grows, then is paid, after the upgrade."""
    alice = w.role("alice")
    c = w.start(alice, table("decisions", "DEC", "docs/decisions") +
                '\n[citations]\nexclude = ["fixtures/**"]\nhistory = ["CHANGELOG.md"]\ndebt = ["journal.md"]\n',
                {"README.md": "# old\n\nStart with DEC-1.\n", "docs/decisions/DEC-1.md": "# DEC-1 — One\n",
                 "journal.md": "# Journal\n\nJanuary: DEC-8 and [a plan](docs/plan.md).\n",
                 "CHANGELOG.md": "# Changes\n\nDEC-40 was dropped.\n", "fixtures/a.md": "DEC-999\n"})
    c.must("tessr adopt docs/decisions")if "adopted" not in c.sh("tessr status decisions", show=False).text and \
        "DEC-1 " not in c.sh("tessr status decisions", show=False).text else None
    c.must("tessr check")
    c.write("docs/quote.md", "# A quotation\n\nTheir DEC-41 said so.\n")
    c.must("git add -A && git commit -q --no-verify -m 'A quotation' && git push -q origin main")
    c.write(".tessera/ignore.toml", 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "docs/quote.md"\n'
            'address = "DEC-41"\ncount = 1\nreason = "Another project\'s numbering, kept as quoted."\n')
    w.save(c, "Ignore the quotation")
    before = c.must("tessr check --tree default").text
    walker = w.walker(c)
    w.move(c, walker, "decisions", "DEC-1")
    after = c.sh("tessr check --tree default").text
    for line in ("debt: ", "ignored[E-CITE-UNKNOWN]"):
        old, new = ([x.split(", last fetched")[0] for x in t.splitlines() if x.startswith(line)] for t in (before, after))
        w.expect(old == new, "debt-changed", f"the {line!r} lines were {old} under the release and are {new}")
    c.write("journal.md", c.read("journal.md") + "February: DEC-9.\n")
    c.must("git add -A")
    walker.commit("The journal grows")
    walker.land()
    c.write("journal.md", "# Journal\n\nJanuary: DEC-1.\n")
    walker = w.walker(c, allowed={"E-DEBT-STALE"})
    walker.green("tessr check")
    c.must("git add -A")
    walker.commit("The debt is paid")
    walker.land()
    walker.green("tessr check --tree default")


def baseline_moves(w: World) -> None:
    """Remote mode; numbered sections (a Document form); an identity baseline declared; and `.tessera/moves` on the
    Default branch still holding the lines of a renumbering, a confirmation, a relink and a retirement, which `tessr
    sync` records with the new build."""
    alice = w.role("alice")
    c = w.start(alice, table("spec", "SPEC", "docs/spec") + NUMBERED.format(key="spec"), {"README.md": "# moves\n"})
    c.must("tessr mint spec 'Errors' && tessr mint spec 'Old' && tessr mint spec 'Travels'")
    text = ("\n## 1. Errors\n\nThe errors it raises.\n\n## 2. Limits\n\nThe limits it keeps.\n\n## 3. Inputs\n\nWhat it "
            "takes in.\n")
    c.write("docs/spec/SPEC-1.md", "# SPEC-1 — Errors\n" + text)
    c.write("docs/spec/SPEC-3.md", "# SPEC-3 — Travels\n\nA text long enough to be known again.\n")
    c.write("README.md", "# moves\n\nSee SPEC-1.1, SPEC-1.2, SPEC-1.3, SPEC-2 and SPEC-3.\n")
    w.save(c, "Three specifications, cited")
    tip = c.git("rev-parse", "HEAD")
    c.write(CONFIG, c.read(CONFIG) + f'\n[identity]\nbaseline = "{tip}"\n')
    w.save(c, "The identity baseline")
    c.edit("docs/spec/SPEC-1.md", "## 1. Errors\n\nThe errors it raises.", "## 1. Faults\n\nWhat can go wrong, and when.")
    c.must("tessr fix confirm SPEC-1.1")
    w.save(c, "Errors becomes Faults, confirmed")
    c.edit("docs/spec/SPEC-1.md", "## 3. Inputs\n\nWhat it takes in.", "## 4. Entries\n\nAll that it reads.")
    c.must("tessr fix renumber SPEC-1.3=SPEC-1.4")
    w.save(c, "Inputs becomes 4, renumbered")
    c.must("git mv docs/spec/SPEC-3.md docs/spec/SPEC-3-far.md")
    c.write("docs/spec/SPEC-3-far.md", "# SPEC-3 — Travels\n\nNothing of what it said before.\n\nAnd more.\n")
    c.must("tessr relink SPEC-3 docs/spec/SPEC-3-far.md")
    w.save(c, "SPEC-3 moved and edited, relinked")
    c.must("tessr retire SPEC-2 --by SPEC-1 --reason 'Merged into it'")
    c.must("git rm -q docs/spec/SPEC-2.md")
    w.save(c, "SPEC-2 is retired")
    c.must("tessr check --tree default")
    walker = w.walker(c)
    w.move(c, walker, "spec", "SPEC-1")
    moves = c.read(".tessera/moves")
    w.log(f".tessera/moves after the sync:\n{moves}")
    w.expect("retire\tSPEC-2" not in moves, "sync-record", "tessr sync left the landed retirement of SPEC-2 unrecorded")
    c.edit("docs/spec/SPEC-1.md", "## 2. Limits\n\nThe limits it keeps.", "## 2. Bounds\n\nWhere it stops.")
    walker = w.walker(c, allowed={"E-CITE-IDENTITY"}, answers={
        r"tessr fix confirm --plan (\S+)": lambda clone, found: clone.must(f"tessr fix confirm {found[1]}")})
    walker.green("tessr check")
    c.must("git add -A")
    walker.commit("Limits becomes Bounds")
    walker.land()
    walker.green("tessr check --tree default")


def drafts_prefix(w: World) -> None:
    """Remote mode; the Registry's prefix was changed once; `policy.draft = "all"`; a branch holds two drafts and a
    drafted retirement when its author upgrades, on that branch: the bump lands from a branch of its own, then the
    draft is validated."""
    alice = w.role("alice")
    c = w.start(alice, table("decisions", "DEC", "docs/decisions"), {"README.md": "# drafts\n"})
    c.must("tessr mint decisions 'One' && tessr mint decisions 'Two'")
    c.write("docs/decisions/DEC-2.md", "# DEC-2 — Two\n\nAfter DEC-1.\n")
    w.save(c, "Two decisions")
    c.edit(CONFIG, 'prefix = "DEC"', 'prefix = "ADR"')
    c.sh("tessr check")
    c.must("tessr fix")
    w.save(c, "DEC becomes ADR")
    c.must("tessr setup converge")
    c.write(CONFIG, c.read(CONFIG) + '\n[policy]\ndraft = "all"\n')
    w.save(c, "Every branch drafts")
    c.must("git switch -q -c work")
    for title in ("Three", "Four"):
        c.sh("tessr draft start") if title == "Three" else None
        c.must(f"tessr mint decisions '{title}'")
    drafts = sorted(p.stem for p in (c.path / "docs/decisions").glob("ADR-draft-*.md"))
    c.write("README.md", f"# drafts\n\nSee {drafts[0]}, {drafts[1]} and ADR-1.\n")
    c.must("tessr retire ADR-1 --by ADR-2 --reason 'Replaced'")
    c.must("git rm -q docs/decisions/DEC-1.md")
    c.must("git add -A && git commit -q -m 'Drafts' && git push -q -u origin work")
    c.role.install(str(w.new))
    w.waits(c, "decisions", "ADR-2", "on the drafting branch", drafting=True)

    def land_bump() -> None:
        """The sentence asks for the bump alone: a branch of its own from the Default branch, landed, then taken in."""
        c.must("git push -q origin HEAD:main && git switch -q work && git merge -q -m 'Take main in' origin/main")

    c.must("git switch -q main")
    main = w.walker(c, land=land_bump)
    main.bump()
    walker = w.walker(c)
    walker.green("tessr check")
    stopping = w.walker(c, land=lambda: c.must(
        "git push -q origin work && git switch -q main && git merge -q --no-ff -m 'Merge work' work && git push -q origin main"))
    stopping.green("tessr draft stop --plan")
    if c.branch() != "main":
        stopping.green("tessr draft stop")
        if c.branch() != "main":
            stopping.land()
    done = w.walker(c)
    done.green("tessr sync")
    done.green("tessr check --tree default")
    w.settle(c, done)


def protected(w: World) -> None:
    """Remote mode; the Default branch takes merge commits alone; its history is made of merges; the bump is made on a
    branch, a colleague on the release edits a cited document meanwhile, and the pull request is judged by a CI that
    clones shallow, as `actions/checkout` does, at the merge commit."""
    alice, bob, ci = w.role("alice"), w.role("bob"), w.role("ci")
    c = w.start(alice, table("spec", "SPEC", "docs/spec") + NUMBERED.format(key="spec"), {"README.md": "# protected\n"})
    c.must("tessr mint spec 'Engine'")
    c.write("docs/spec/SPEC-1.md", "# SPEC-1 — Engine\n\n## 1. Errors\n\nThe errors.\n\n## 2. Limits\n\nThe limits.\n")
    c.write("README.md", "# protected\n\nSee SPEC-1.1 and SPEC-1.2.\n")
    w.save(c, "SPEC-1")
    hook = w.root / "origin.git/hooks/update"
    hook.write_text('#!/bin/sh\n[ "$1" = refs/heads/main ] || exit 0\n[ "$(git rev-list --parents -n 1 "$3" | wc -w)" '
                    '-ge 3 ] || { echo "main takes pull requests alone" >&2; exit 1; }\n')
    hook.chmod(0o755)
    b = w.clone(bob)
    forge = Clone(ci, w.root / "forge", w.log)
    quiet("git", "clone", "-q", f"file://{w.root}/origin.git", str(forge.path), env=ci.env)

    def judged(head: str) -> None:
        """The steps of UG-11.5 at the merge commit, in a clone of one commit."""
        path = w.root / "work" / f"ci-{len(w.clones)}"
        quiet("git", "clone", "-q", "--depth", "1", "--branch", head, f"file://{w.root}/origin.git", str(path), env=ci.env)
        run = Clone(ci, path, w.log)
        w.clones.append(run)
        run.must("git fetch -q --no-tags --depth 1 origin '+refs/heads/main:refs/remotes/origin/main'")
        run.must("git remote set-head origin main")
        walker = Walker(run, lambda: None, w.violations, allowed={"E-CHECK-SHALLOW"})
        walker.green("tessr system fetch")
        walker.green("tessr check --tree HEAD --fetched")

    def pull_request(clone: Clone) -> None:
        branch = clone.branch()
        clone.must(f"git push -q -u origin {branch}")
        forge.must(f"git fetch -q origin && git switch -q -C pr-{branch} origin/main && git merge -q --no-ff --no-verify "
                   f"-m 'Merge {branch}' origin/{branch} && git push -q -f origin pr-{branch}")
        judged(f"pr-{branch}")
        forge.must(f"git push -q origin pr-{branch}:main")
        clone.must("git switch -q main && git pull -q --ff-only")

    for number in (1, 2):
        b.must(f"git switch -q main && git pull -q --ff-only && git switch -q -c bob-{number}")
        b.edit("docs/spec/SPEC-1.md", "The errors.", f"The errors, {number}.") if number == 1 else \
            b.edit("docs/spec/SPEC-1.md", "The limits.", "The limits it keeps.")
        b.must(f"git add -A && git commit -q -m 'Bob {number}'")
        pull_request(b)
    c.must("git pull -q --ff-only && git switch -q -c schema-bump")
    b.must("git switch -q -c bob-3")
    b.edit("docs/spec/SPEC-1.md", "The limits it keeps.", "The limits it keeps, each one.")
    b.must("git add -A && git commit -q -m 'Bob 3'")
    ci_release = ci.schema

    def bump_lands() -> None:
        nonlocal ci_release
        pull_request(b)
        ci.install(str(w.new))
        c.must("git fetch -q origin")
        pull_request(c)

    walker = w.walker(c, land=bump_lands)
    w.move(c, walker, "spec", "SPEC-1")
    c.must("git switch -q -c next")
    walker = w.walker(c, land=lambda: pull_request(c))
    w.goes_on(c, walker, "spec", "After", "\n## 1. Why\n\nAs SPEC-1.2 says.\n")


def two_clones(w: World) -> None:
    """Remote mode; Alice upgrades and lands the bump, Bob stays on the release with a branch of his own, then upgrades as
    UG-1.6 says; and a clone whose Default branch is newer than the new build, which must only ever ask for a newer one."""
    alice, bob = w.role("alice"), w.role("bob")
    c = w.start(alice, table("decisions", "DEC", "docs/decisions"), {"README.md": "# two\n"})
    c.must("tessr mint decisions 'One'")
    c.write("docs/decisions/DEC-1.md", "# DEC-1 — One\n\n## Why\n\nBecause.\n")
    w.save(c, "DEC-1")
    b = w.clone(bob)
    b.must("git switch -q -c bobs && tessr mint decisions 'Two'")
    b.write("docs/decisions/DEC-2.md", "# DEC-2 — Two\n\nAs DEC-1.why says.\n")
    w.save(b, "DEC-2")
    walker = w.walker(c)
    w.move(c, walker, "decisions", "DEC-1")
    b.must("git fetch -q origin")
    for command in ("tessr check", "tessr status", "tessr mint decisions 'From the past'", "tessr sync"):
        before = b.shared()
        done = b.sh(command)
        w.expect(done.code != 0 and before == b.shared(), "old-build-writes",
                 f"RUL-214, ADR-1.2: the release over a Default branch of the new schema: `{command}` exit {done.code}")
    b.role.install(str(w.new))
    walker = w.walker(b, land=lambda: b.must("git push -q origin bobs && git switch -q main && git pull -q --ff-only && "
                                             "git merge -q --no-ff -m 'Merge bobs' bobs && git push -q origin main"))
    walker.green("tessr check")
    b.must("git add -A")
    walker.commit("The branch at the new schema") if b.git("status", "--porcelain") else None
    walker.green("tessr check --tree HEAD")
    walker.land()
    walker.green("tessr check --tree default")
    walker = w.walker(b)
    w.goes_on(b, walker, "decisions", "Three")
    # the number lowered on a branch, as a colleague's old tool asks for
    b.must("git switch -q -c lowered")
    b.write(CONFIG, re.sub(r"^schema = \d+$", f"schema = {OLD}", b.read(CONFIG), flags=re.M))
    b.must("git add -A && git commit -q --no-verify -m 'The number lowered'")
    done = b.sh("tessr check --tree HEAD")
    w.expect(done.code == 1 and done.nexts[:1] == [f"set schema = {bob.schema}"], "lowered-passes",
             f"AC-draft-3b2d9d-2: a branch that lowers the number: exit {done.code}, next: {done.nexts}")
    b.must("git switch -q main")
    # a Default branch newer than the tool
    newer = bob.schema + 84
    raised = re.sub(r"^schema = \d+$", f"schema = {newer}", b.read(CONFIG), flags=re.M)
    b.must("git switch -q -c raise")
    b.write(CONFIG, raised)
    b.must("git add -A && git commit -q --no-verify -m 'A schema of the future' && git push -q origin raise:main")
    b.must("git switch -q main")
    b.must("git branch -q -D lowered")
    before = None
    for command in ("tessr system fetch", "tessr check", "tessr status", "tessr brief DEC-1", "tessr resolve DEC-1",
                    "tessr find decisions one", "tessr mint decisions 'x'", "tessr adopt docs/decisions", "tessr sync",
                    "tessr setup converge", "tessr check --tree staged", "tessr check --tree HEAD",
                    "tessr check --tree default", "tessr setup validate", "tessr system fetch"):
        done = b.sh(command)
        good = done.code == 1 and done.codes == ["E-CONFIG-SCHEMA"] and len(done.nexts) == 1 \
            and bool(found := UPGRADE.fullmatch(done.nexts[0])) and int(found[1]) == newer
        w.expect(good, "newer-default", f"AC-draft-3b2d9d-2: `{command}` exit {done.code}, {done.codes}, {done.nexts}")
        now = b.shared()
        w.expect(before in (None, now), "newer-writes", f"AC-draft-3b2d9d-2: `{command}` changed what is shared")
        before = now


def scopes(w: World) -> None:
    """Two repositories, `priv` citing `pub` through a Scope: `priv` upgrades first, over `pub` at the release's schema, in
    the clone whose store the release fetched and in a fresh one; then `pub` at an older schema no release carried, at
    one newer than the new build, and at the new one."""
    alice, paula = w.role("alice"), w.role("paula")
    pub = w.start(paula, table("adr", "ADR", "docs/adr") + NUMBERED.format(key="adr"), {"README.md": "# pub\n"},
                  name="pub.git", scope="pub")
    pub.must("tessr mint adr 'Engine' && tessr mint adr 'Old engine'")
    pub.write("docs/adr/ADR-1.md", "# ADR-1 — Engine\n\n## 2. Second\n\nThe second section.\n")
    w.save(pub, "pub: two decisions")
    pub.must("tessr system identity")
    url = f"file://{w.root}/pub.git"
    c = w.start(alice, table("notes", "NOTE", "docs/notes") + f'\n[scopes.pub]\nurl = "{url}"\n', {"README.md": "# priv\n"},
                scope="priv")
    c.must("tessr mint notes 'Uses pub'")
    c.write("docs/notes/NOTE-1.md", "# NOTE-1 — Uses pub\n\nSee pub::ADR-1, pub::ADR-1.2 and pub::ADR-2.\n")
    w.save(c, "NOTE-1 cites pub")
    c.must("tessr system fetch && tessr check --tree default")

    def verified(clone: Clone, when: str) -> None:
        payload = clone.check("--tree", "default")
        found = [x.get("verdict") for x in payload["scopes"]["pub"]["citations"]]
        w.expect(payload["exit"] == 0 and found == ["verified"] * 3 and not payload["scopes"]["pub"]["unread"],
                 "scope-verdict", f"AC-draft-6e5bb0-1, {when}: exit {payload['exit']}, {payload['scopes']['pub']}")
        text = clone.sh("tessr check --tree default").text
        w.expect("notice[scope]" not in text, "scope-notice", f"AC-draft-6e5bb0-1, {when}: a notice is printed")

    walker = w.walker(c)
    w.move(c, walker, "notes", "NOTE-1")
    verified(c, "the citing repository first, over the store the release fetched")
    d = w.clone(alice, "fresh")
    verified(d, "the citing repository first, in a fresh clone")
    fetched = d.sh("tessr system fetch")
    w.expect("scope pub: fetched" in fetched.text, "scope-fetch", f"AC-draft-6e5bb0-1: {fetched.text}")
    for command in ("tessr resolve pub::ADR-1.2", "tessr brief pub::ADR-1"):
        w.expect(d.sh(command).code == 0, "scope-read", f"AC-draft-6e5bb0-1: `{command}` is refused over a tip at {OLD}")
    w.expect("E-RESOLVE-UNKNOWN" in d.sh("tessr resolve pub::ADR-9").codes, "scope-read", "pub::ADR-9 resolves")

    def pub_at(schema: int) -> None:
        pub.write(CONFIG, re.sub(r"^schema = \d+$", f"schema = {schema}", pub.read(CONFIG), flags=re.M))
        pub.must(f"git add -A && git commit -q --no-verify -m 'pub at schema {schema}' && git push -q origin HEAD:main")

    new = alice.schema
    for schema, sentence in ((OLD - 1, SCOPE_MOVE), (new + 84, SCOPE_UPGRADE)):
        pub_at(schema)
        e = w.clone(alice, f"fresh-{schema}")
        done = e.sh("tessr check")
        lines = [x for x in done.nexts if sentence.fullmatch(x)]
        w.expect(done.code == 0 and "3 citations unverified" in done.text and len(lines) == 1, "scope-unread",
                 f"AC-draft-6e5bb0-1, pub at {schema}, a fresh clone: exit {done.code}, next: {done.nexts}")
        fetched = e.sh("tessr system fetch")
        w.expect(any(sentence.fullmatch(x) for x in fetched.nexts), "scope-unread",
                 f"AC-draft-6e5bb0-1, the line of the fetch, pub at {schema}: {fetched.text}")
        for command in ("tessr resolve pub::ADR-1", "tessr brief pub::ADR-1"):
            done = e.sh(command)
            w.expect("E-SCOPE-UNFETCHED" in done.codes and any(sentence.fullmatch(x) for x in done.nexts), "scope-unread",
                     f"AC-draft-6e5bb0-1, `{command}`, pub at {schema}: {done.codes}, {done.nexts}")
        held = c.sh("tessr system fetch")
        w.expect("scope pub: kept at " in held.text, "scope-held", f"AC-draft-6e5bb0-1, a readable tip held: {held.text}")
        done = c.sh("tessr check")
        w.expect(done.code == 0 and "judged at its last readable fetch, " in done.text, "scope-held",
                 f"AC-draft-6e5bb0-1, pub at {schema}, a readable tip held: exit {done.code}: {done.text}")
        if sentence is SCOPE_MOVE:
            def moved(clone: Clone, found) -> None:
                pub_at(int(found[2]))
                clone.must(found[3])
            walker = w.walker(e, answers={SCOPE_MOVE.pattern: moved})
            walker.green("tessr check")
            verified(e, "after pub moved as the next: asked")
    pub_at(new)
    c.must("tessr system fetch")
    verified(c, "both upgraded")


JOURNEYS = {f.__name__.replace("_", "-"): f for f in (
    remote_directory, local_names, file_registries, shapes, debt_ignore, baseline_moves, drafts_prefix, protected,
    two_clones, scopes)}


def main() -> int:
    commit, name = sys.argv[1], sys.argv[2]
    begun = time.monotonic()
    world = World(commit, name)
    verdict = "PASS"
    try:
        JOURNEYS[name](world)
    except SetupFailed as exc:
        world.bad("step-failed", str(exc))
    except Exception:
        world.bad("crash", traceback.format_exc())
    world.end()
    seen: dict = {}
    for kind, text in world.violations:
        same = re.search(r"(?<=\[')the default branch is at .*", text)
        seen.setdefault((kind, same[0] if same and kind == "two-routes" else text), []).append(text)
    if seen:
        verdict = "FAIL"
    print(f"{verdict} {name}: {len(seen)} different violations, {time.monotonic() - begun:.0f} s, {world.root}/transcript.txt")
    for (kind, _), texts in seen.items():
        print(f"  {kind} (x{len(texts)}): {texts[0][:700]}")
    return bool(seen)


if __name__ == "__main__":
    os.umask(0o022)
    sys.exit(main())
