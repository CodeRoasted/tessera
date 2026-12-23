"""The prefix fixture of AC-draft-afeeb4-1, the edits its criteria name, and what a run says of a Citation, read as the
criteria write it.

`prefixed` is a clone whose landed configuration declares `dec` (prefix `DEC`, numbered sections) and `note` (prefix
`NOTE`), its Ledgers recorded. It copies a template built once per process and per configuration, its remote with it, so
a test pays for its own commands alone, and pushes to nobody else's remote."""

from __future__ import annotations

import hashlib
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from support.landed import DEC, HEAD, config, land, landed_repo, ran
from support.world import World, write_lf

NOTE = """
[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "docs/note"
"""
REGISTRIES = HEAD + DEC + NOTE
STRICT = REGISTRIES.replace('prefix = "NOTE"\n', 'prefix = "NOTE"\ncite_policy = "strict"\n').replace(
    'path = "docs/note"\n', 'path = "docs/note"\nfile_name = "{PREFIX}-{n:02}.md"\n')
"""`note` naming its files `NOTE-01.md` under the strict policy, so `NOTE-01` in prose is a padded `NOTE-1`."""
RELAXED = REGISTRIES.replace('prefix = "DEC"\n', 'prefix = "DEC"\ncite_policy = "relaxed"\n')
ONE = "docs/dec/DEC-1.md"
TWO = "docs/dec/DEC-2.md"
NOTED = "docs/note/NOTE-1.md"
PLAN = "plan.md"
MOVES = ".tessera/moves"
CONFIG = ".tessera/registries.toml"


def document(title: str, **sections: str) -> str:
    """A document of level-2 headings: each of `sections`, `_<n>="Heading"`, a body of its heading's own unless it is
    written `Heading|body`."""
    text = f"# {title}\n"
    for number, written in sections.items():
        heading, _, body = written.partition("|")
        text += f"\n## {number[1:]}. {heading}\n\n{body or f'What {heading} says, and no other section does.'}\n"
    return text


OPENING = document("First", _1="One", _2="Two")
REPLACED = document("First", _1="One", _2="Fresh")
MOVED = document("First", _1="One", _2="Fresh", _3="Two")
EDITED = document("First", _1="One", _2="Fresh", _3="Second|Words that nobody wrote before.")
"""`2. Two` made `3.`, its title and its body edited in the same step."""
TWICE = REPLACED + "\n## 2. Again\n\nA second heading that holds 2.\n"
"""Section 2 replaced, and the form refused, two headings holding `2`."""
REWRITTEN = document("First", _1="Other|Of other words.", _2="Fresh") + "\nSo much more that no move is exact.\n" * 9
FILES = {ONE: OPENING, TWO: "# Second\n\nOf no section.\n", NOTED: "# A note\n\nOf no section.\n"}
CLOSE = "; DEC is a former prefix of registry dec, whose prefix is LAW"
"""What a message ends on where the judge moves or refuses a Citation written in the former prefix (ADR-8.2)."""


def choice(address: str, stands: bool = True) -> str:
    """`E-CITE-IDENTITY`'s `next:` for `address`; whether a section stands there now, so that it can be confirmed."""
    renamed = f"; if it is the same section renamed: tessr fix confirm --plan {address}" if stands else ""
    return f"if the section moved: tessr fix renumber --plan {address}=<its new address>{renamed}"


def settle(place: str) -> str:
    """The `next:` of a finding that waits for the one at `place`."""
    return f"settle {place} first, as its own finding says, then check again: tessr check"


def prefixed(world: World, plan: str, files: dict[str, str] | None = None, registries: str = REGISTRIES,
             base: dict[str, str] | None = None) -> Path:
    """The fixture, `plan.md` holding `plan` and landed with `files`; `base`, documents its Ledgers record beside those
    of `FILES`, or in place of one."""
    held = {**FILES, **(base or {})}
    if registries == STRICT:
        held["docs/note/NOTE-01.md"] = held.pop(NOTED)
    key = "prefixes-" + hashlib.sha256(repr((registries, sorted(held.items()))).encode()).hexdigest()[:12]
    repo = world.from_template("clone", key, lambda builder, name: landed_repo(builder, registries, held))
    mine = world.root / "remote.git"
    if world.templates is not None:
        shutil.copytree(world.templates / key / "remote.git", mine, symlinks=True)
        world.git(repo, "remote", "set-url", "origin", str(mine))
    land(world, repo, {PLAN: plan, **(files or {})}, "Cite")
    return repo


def prefix(repo: Path, key: str, new: str) -> None:
    """The prefix of `key` changed to `new` in the working tree's configuration."""
    text, count = re.subn(rf'(\[registries\.{key}\]\nprefix = )"[A-Z]+"', rf'\1"{new}"',
                          config(repo).read_text("utf-8"))
    assert count == 1, f"{key} is declared {count} times"
    write_lf(config(repo), text)


def commit(world: World, repo: Path, message: str = "Past the hook") -> str:
    """Everything the clone holds, committed with no hook run; the commit."""
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    return world.git(repo, "rev-parse", "HEAD")


@dataclass(frozen=True)
class Said:
    """One finding, `rewrites` what its rewrites would write."""

    code: str
    location: str
    message: str
    expected: str
    next: str
    rewrites: tuple[str, ...]

    @property
    def verdict(self) -> tuple[str, str, tuple[str, ...]]:
        return self.code, self.location, self.rewrites


def judged(world: World, repo: Path, *options: str, listed: str = "errors") -> list[Said]:
    """What `tessr check <options>` lists under `listed`, in its order. The rewrites are those `tessr fix --plan` offers
    for the working tree; for another tree, which `fix` does not read, the one a `next:` of `tessr fix` stands for."""
    answer = world.tessr(repo, "check", "--json", *options)
    body = answer.json()
    assert "errors" in body, f"check judged nothing, exit {answer.code}:\n{answer.out}{answer.err}"
    assert answer.code == (1 if body["errors"] else 0), (answer.code, body["errors"])
    offered: dict[tuple[str, str], tuple[str, ...]] = {}
    found = body.get(listed) or []
    if "--tree" not in options or "worktree" in options:
        if any(each["code"].startswith("E-CITE-") for each in found):
            offered = {(each["location"], each["code"]): tuple(item["new"] for item in each["rewrites"])
                       for each in world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]["rewrites"]}
    else:
        offered = {(each["location"], each["code"]): (each["expected"],) for each in found
                   if each["next"].startswith("tessr fix") and " confirm" not in each["next"]}
    return [Said(each["code"], each["location"], each["message"], each["expected"], each["next"],
                 offered.get((each["location"], each["code"]), ())) for each in found]


def at(world: World, repo: Path, location: str, *options: str) -> Said:
    """The one finding `tessr check <options>` gives at `location`, or in that file."""
    found = judged(world, repo, *options)
    here = [each for each in found if each.location == location or each.location.startswith(location + ":")]
    assert len(here) == 1, f"{len(here)} findings at {location}: {found}"
    return here[0]


def verdicts(world: World, repo: Path, *options: str, path: str = PLAN) -> list[tuple[str, str, tuple[str, ...]]]:
    """The code, the location and the rewrites of each finding in `path`."""
    return [each.verdict for each in judged(world, repo, *options) if each.location.startswith(path + ":")]


def green(world: World, repo: Path, *options: str) -> None:
    found = judged(world, repo, *options)
    assert found == [], f"check is not green: {found}"


def read(repo: Path, path: str = PLAN) -> str:
    return (repo / path).read_text("utf-8")


def withdrawn(world: World, repo: Path, *, purged: bool = False) -> None:
    """`note` ended as its record asks: its Entry retired, its table and its document removed and landed; then, with
    `purged`, its Ledger purged, a floor holding its prefix."""
    ran(world.tessr(repo, "retire", "NOTE-1", "--force", "--now"))
    write_lf(config(repo), re.sub(r"\n\[registries\.note\][^[]*\[registries\.note\.storage\][^[]*", "\n",
                                  config(repo).read_text("utf-8")))
    assert "note" not in config(repo).read_text("utf-8")
    world.git(repo, "rm", "-rq", "docs/note")
    land(world, repo, message="Withdraw note")
    ran(world.tessr(repo, "setup", "converge"))
    if purged:
        digest = ran(world.tessr(repo, "ledger", "purge", "note", "--plan", "--json")).json()["digest"]
        ran(world.tessr(repo, "ledger", "purge", "note", "--confirm", "note", "--digest", digest))


def drafted(world: World, repo: Path, key: str, title: str) -> str:
    """The Provisional id of a draft of `key` minted now."""
    found = re.search(r"[A-Z]+-draft-[0-9a-f]+-[0-9]+", ran(world.tessr(repo, "mint", key, title, "--provisional")).out)
    assert found is not None
    return found.group(0)


WIDE = document("First", _1="One", _2="Two", _3="Three")
ALONE = document("Second", _1="Alone")
SHIFTED = document("Second", _1="Newer", _2="Alone")
"""`ALONE`'s section moved to `2.`, its body unchanged."""
MOVED_BESIDE = document("First", _1="One", _2="Fresh", _4="Three")
"""`WIDE` with section 2 replaced and section 3 made `4.`."""
BOTH_REPLACED = document("First", _1="One", _2="Fresh", _3="Newest", _4="Second|Words that nobody wrote before.")
"""`WIDE` with sections 2 and 3 replaced; what was `2. Two` stands at `4.`, edited."""


def waiting(world: World, plan: str, files: dict[str, str] | None = None, registries: str = REGISTRIES,
            base: dict[str, str] | None = None) -> Path:
    """AC-draft-afeeb4-5's fixture: `DEC-1` holds three sections and `DEC-2` one, `plan.md` landed."""
    return prefixed(world, plan, files, registries, {ONE: WIDE, TWO: ALONE, **(base or {})})


def accepted(code: str, address: str) -> str:
    """An ignore list whose one entry accepts one `code` of `address` in `plan.md`."""
    return (f'schema = 1\n\n[[ignore]]\ncode = "{code}"\npath = "{PLAN}"\naddress = "{address}"\ncount = 1\n'
            'reason = "A person read it."\n')
