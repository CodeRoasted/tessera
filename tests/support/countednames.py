"""The remote whose names moved, and the clone that lacks their Ledger (AC-draft-636865-1).

`home` holds the bare `remote.git`, the `colleague` and `me`. The remote has a fingerprint, the directory Registry `adr`,
its Ledger, and `REC-1`, whose text writes `Keel`; `me` fetched it. The Global registry `words`, prefix `WORD`, then lands,
and `me` takes it by a plain `git pull`, which leaves its Ledger behind. Each state is built once per session and copied
per test, as `support.names` does."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from support.unfetched import (BASE, CONFIG, FETCH, NAMES, cut_off, declared, land, ok, or_start,
                               then_brief, then_status)
from support.world import TEMPLATE_LEFT_BEHIND, World, configured, removed, write_lf

GLOBAL = NAMES.replace('key = "aaa"', 'key = "words"')
LEXICON = "docs/lexicon.md"
TABLE = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"
REF = "refs/tessera/alloc/words"
EXPLAIN = "tessr explain E-ALLOC-ABSENT"
UNLANDED = f"if the declaration has landed: {FETCH}; if not, land it"
NO_FILE = {"offline": or_start(FETCH), "fork": or_start(FETCH),
           "unlanded": f"{UNLANDED}; if a fetch finds no ledger, whoever owns these numbers: tessr setup converge",
           "local": "if another clone holds the ledger, work there; if none does, whoever owns these numbers: tessr "
                    "setup converge"}
"""The `next:` of the refused graph and export, by the state of the clone."""
ADOPT = f"tessr adopt {LEXICON} --plan"
FETCH_OR_ADOPT = f"fetch the ledgers: {FETCH}; if this notice stays: {ADOPT}"
COUNTED = "tessr: notice[ledger]: words: this clone holds no ledger of words: its numbers here only count the rows"
FILES_ALONE = ("tessr: notice[ledger]: words: this clone holds no ledger of words: this answer reads the files alone, "
               "where a retired name reads as bound")
MISSING = [{"registry": "words", "landed": None, "commit": None}]
TEXT = "The Keel of REC-1 holds."
"""A prompt that names one name and one Address."""

RESOLVE = or_start(f"{FETCH} && tessr resolve WORD-2")
SHELL = {"find": (("find", "words", "Keel"), or_start(then_status("words"))),
         "find-n": (("find", "words", "--n", "2"), or_start(then_status("words"))),
         "find-every": (("find", "--every-registry", "Keel"), or_start(then_status("words"))),
         "brief-name": (("brief", "Keel"), or_start(then_brief("Keel"))),
         "brief-number": (("brief", "WORD-2"), or_start(then_brief("WORD-2"))),
         "resolve": (("resolve", "WORD-2"), RESOLVE)}
"""The reads of the command line that need a name's number, each with the `next:` of its refusal offline. `status words`,
which answers there, is `STATUS`."""
STATUS = ("status", "words")
DOOR = {"find": ("find", {"registry": "words", "words": "Keel"}, or_start(then_status("words"))),
        "list": ("list", {"registry": "words"}, or_start(then_status("words"))),
        "brief": ("brief", {"address": "Keel"}, or_start(then_brief("Keel"))),
        "cites": ("cites", {"address": "WORD-2"}, or_start(then_brief("WORD-2"))),
        "citers": ("citers", {"address": "WORD-2"}, or_start(then_brief("WORD-2"))),
        "resolve": ("resolve", {"address": "WORD-2"}, RESOLVE)}
"""The reads of the MCP door that need it, but `kinds`, which answers offline."""


def row(name: str, meaning: str = "A thing.") -> str:
    return f"| {name} | | {meaning} |\n"


def edited(repo: Path, change: Callable[[str], str], path: str = LEXICON) -> None:
    write_lf(repo / path, change((repo / path).read_text("utf-8")))


def without(name: str) -> Callable[[str], str]:
    return lambda text: "".join(line for line in text.splitlines(keepends=True) if not line.startswith(f"| {name} |"))


def declare_names(world: World, repo: Path, *names: str) -> None:
    """`[global]` with a row for each of `names`, landed from `repo`."""
    edited(repo, lambda text: text + GLOBAL, CONFIG)
    write_lf(repo / LEXICON, TABLE + "".join(map(row, names)))
    land(world, repo, "names")


def bind(world: World, repo: Path, name: str, number: int) -> None:
    minted = ok(world.tessr(repo, "mint", "words", name, "--json")).json()
    assert minted["id"] == f"WORD-{number}", minted


def move_the_names(world: World, repo: Path) -> None:
    """`Vault`, `WORD-1`, lands; `Keel`, `WORD-2`, lands with the row of `Vault` taken out and no retirement."""
    bind(world, repo, "Vault", 1)
    land(world, repo, "Vault")
    bind(world, repo, "Keel", 2)
    edited(repo, without("Vault"))
    land(world, repo, "Keel, and the row of Vault gone")


def started(world: World, home: Path) -> tuple[Path, Path]:
    """`colleague` and `me` over the remote before anybody declared a name, `me` having fetched its ledgers."""
    home.mkdir()
    remote, colleague = home / "remote.git", home / "colleague"
    world.git(home, "init", "-q", "--bare", str(remote))
    world.owned.add(remote)
    world.git(home, "clone", "-q", str(remote), str(colleague))
    (colleague / ".tessera").mkdir()
    write_lf(colleague / CONFIG, configured(BASE + declared("adr", "REC"), "origin"))
    land(world, colleague, "a registry")
    world.git(colleague, "remote", "set-head", "origin", "main")
    ok(world.tessr(colleague, "setup", "converge"))
    ok(world.tessr(colleague, "system", "identity"))
    path = ok(world.tessr(colleague, "mint", "adr", "Harbour", "--json")).json()["path"]
    write_lf(colleague / path, "# REC-1 — Harbour\n\nThe Keel holds.\n")
    land(world, colleague, "REC-1")
    me = cloned(world, home, "me")
    ok(world.tessr(me, "system", "fetch"))
    return colleague, me


def cloned(world: World, home: Path, name: str) -> Path:
    world.git(home, "clone", "-q", "--no-local", str(home / "remote.git"), str(home / name))
    return home / name


def _pulled(world: World, home: Path) -> None:
    colleague, me = started(world, home)
    declare_names(world, colleague)
    ok(world.tessr(colleague, "setup", "converge"))
    move_the_names(world, colleague)
    world.git(me, "pull", "-q")


def _merged(world: World, home: Path) -> None:
    """The declaration on the Default branch behind the second parent of a merge that `git pull` made."""
    colleague, me = started(world, home)
    mate = cloned(world, home, "mate")
    write_lf(mate / "NOTES.md", "The tide is out.\n")
    world.git(mate, "add", "-A")
    world.git(mate, "commit", "-q", "-m", "a text")
    declare_names(world, colleague)
    ok(world.tessr(colleague, "setup", "converge"))
    move_the_names(world, colleague)
    world.git(mate, "pull", "-q", "--no-rebase", "--no-edit")
    world.git(mate, "push", "-q", "origin", "main")
    world.git(me, "pull", "-q")
    held = ["[global]" in world.git(me, "show", f"origin/main^{parent}:{CONFIG}") for parent in (1, 2)]
    assert held == [False, True], "the premise: the first parent does not declare the names"


def _early(world: World, home: Path) -> None:
    """`me` pulled the declaration and its rows before anybody converged; the names moved since."""
    colleague, me = started(world, home)
    declare_names(world, colleague, "Vault", "Keel")
    world.git(me, "pull", "-q")
    ok(world.tessr(colleague, "setup", "converge"))
    edited(colleague, without("Vault"))
    land(world, colleague, "the row of Vault gone")


def _unstarted(world: World, home: Path) -> None:
    colleague, me = started(world, home)
    declare_names(world, colleague, "Vault", "Keel")
    world.git(me, "pull", "-q")


def _unlanded(world: World, home: Path) -> None:
    """`me` on the colleague's branch, which declares the names; the Default branch does not."""
    colleague, me = started(world, home)
    world.git(colleague, "checkout", "-q", "-b", "names")
    edited(colleague, lambda text: text + GLOBAL, CONFIG)
    write_lf(colleague / LEXICON, TABLE + row("Keel"))
    world.git(colleague, "add", "-A")
    world.git(colleague, "commit", "-q", "--no-verify", "-m", "names")
    world.git(colleague, "push", "-q", "origin", "names")
    world.git(me, "fetch", "-q")
    world.git(me, "checkout", "-q", "names")


def _older(world: World, home: Path) -> None:
    """`me` at the Ledger of `Vault` and `Keel`; `Reed`, `WORD-3`, and `Quill`, `WORD-4`, came since, and the row of
    `Reed` left."""
    _pulled(world, home)
    colleague, me = home / "colleague", home / "me"
    ok(world.tessr(me, "system", "fetch"))
    bind(world, colleague, "Reed", 3)
    bind(world, colleague, "Quill", 4)
    edited(colleague, without("Reed"))
    land(world, colleague, "Quill")
    world.git(me, "pull", "-q")


def _specs(world: World, home: Path) -> None:
    """After `_pulled`, a Registry `specs` that nobody converged and that holds no number."""
    _pulled(world, home)
    _specs_since(world, home)


def _specs_alone(world: World, home: Path) -> None:
    started(world, home)
    _specs_since(world, home)


def _specs_since(world: World, home: Path) -> None:
    colleague, me = home / "colleague", home / "me"
    edited(colleague, lambda text: text + declared("specs", "SPEC"), CONFIG)
    land(world, colleague, "a registry more")
    world.git(me, "pull", "-q")


def _both_standing(world: World, home: Path, last: Callable[[str], str]) -> None:
    """`Vault` and `Keel` bound, a row for each, and the names file changed by `last` in one more commit. Every bound name
    keeps its row: a name with none costs a read of the moves, with or without its Ledger at hand."""
    colleague, me = started(world, home)
    declare_names(world, colleague)
    ok(world.tessr(colleague, "setup", "converge"))
    for number, name in enumerate(("Vault", "Keel"), 1):
        bind(world, colleague, name, number)
        land(world, colleague, name)
    edited(colleague, last)
    land(world, colleague, "the names file")
    world.git(me, "pull", "-q")


def _reordered(world: World, home: Path) -> None:
    def vault_last(text: str) -> str:
        return without("Vault")(text) + next(line for line in text.splitlines(True) if line.startswith("| Vault |"))

    _both_standing(world, home, vault_last)


def _never_moved(world: World, home: Path) -> None:
    """The twin of `_reordered`: as many commits, files and rows, and no name that moved."""
    _both_standing(world, home, lambda text: text.replace("# Names\n", "# Names\n\nEach is written so.\n"))


def _local(world: World, home: Path) -> None:
    """`me`, a second clone of a repository in Local mode. `REC-1` landed with its declaration, so that the absent
    Ledger of `adr` is judged as its initialisation and `words` alone is missing."""
    home.mkdir()
    first = home / "colleague"
    first.mkdir()
    world.git(first, "init", "-q")
    world.owned.add(first)
    (first / ".tessera").mkdir()
    (first / "docs/adr").mkdir(parents=True)
    write_lf(first / CONFIG, configured(BASE + declared("adr", "REC") + GLOBAL, ""))
    write_lf(first / "docs/adr/REC-1.md", "# REC-1 — Harbour\n\nThe Keel holds.\n")
    write_lf(first / LEXICON, TABLE)
    world.commit_all(first, "two registries")
    ok(world.tessr(first, "setup", "converge"))
    bind(world, first, "Vault", 1)
    world.commit_all(first, "Vault")
    bind(world, first, "Keel", 2)
    edited(first, without("Vault"))
    world.commit_all(first, "Keel, and the row of Vault gone")
    world.git(home, "clone", "-q", "--no-local", str(first), str(home / "me"))
    ok(world.tessr(home / "me", "system", "identity"))


STATES = {"pulled": _pulled, "merged": _merged, "early": _early, "unstarted": _unstarted, "unlanded": _unlanded,
          "older": _older, "specs": _specs, "specs-alone": _specs_alone, "reordered": _reordered,
          "never-moved": _never_moved, "local": _local}
HOLDS_THE_LEDGER = frozenset({"older"})


def clone_of(world: World, state: str) -> Path:
    """`me` in `state`, a copy of its own, its remote the copied one."""
    def build(builder: World, name: str) -> Path:
        home = builder.root / name
        STATES[state](builder, home)
        for clone in (home / "colleague", home / "me"):
            ok(builder.tessr(clone, "system", "engine", "stop"))
        return home

    home = world.from_template("names", f"counted-names-{state}", build)
    for clone in (path for path in home.iterdir() if (path / ".git").is_dir()):
        for left in TEMPLATE_LEFT_BEHIND:
            stale = clone / ".git/tessera" / left
            if stale.is_dir():
                removed(stale)
            else:
                stale.unlink(missing_ok=True)
        if world.git(clone, "remote"):
            source = home / ("remote.git" if (home / "remote.git").exists() else "colleague")
            world.git(clone, "remote", "set-url", "origin", str(source))
        world.clones.append(clone)
    me = home / "me"
    assert holds_the_ledger(world, me) == (state in HOLDS_THE_LEDGER), "the premise: what the pull left behind"
    return me


def holds_the_ledger(world: World, clone: Path) -> bool:
    return bool(world.git(clone, "for-each-ref", REF, "refs/tessera/fetched/origin/words"))


def offline(world: World, state: str = "pulled") -> Path:
    me = clone_of(world, state)
    cut_off(world, me)
    return me


def without_a_ledger(world: World, in_reach: bool) -> Path:
    """A fresh clone of a remote that holds no Ledger, once a fetch answered; or one that is offline and never fetched."""
    home = clone_of(world, "pulled").parent
    for key in ("adr", "words"):
        world.git(home / "remote.git", "update-ref", "-d", f"refs/tessera/alloc/{key}")
    fresh = cloned(world, home, "fresh")
    world.clones.append(fresh)
    if in_reach:
        ok(world.tessr(fresh, "system", "fetch"))
    else:
        cut_off(world, fresh)
    return fresh


NUMBERED = "See WORD-1 there.\n\nSee WORD-9 too.\n\nThe Keel holds.\n"
"""A text that writes two numbers in place of names, the first the count of `Keel`."""


def numbered(world: World, place: str, how: str = "staged") -> Path:
    """A clone that only counts, `n.md` holding `NUMBERED`, `how` far it went: staged, committed, or landed."""
    me = clone_of(world, {"fork": "pulled", "offline": "pulled"}.get(place, place))
    write_lf(me / "n.md", NUMBERED)
    world.git(me, "add", "n.md")
    if how != "staged":
        world.git(me, "commit", "-q", "--no-verify", "-m", "numbers")
    if how == "landed" and place != "local":
        world.git(me, "push", "-q", "origin", "main")
    if place == "offline":
        cut_off(world, me)
    return without_ledger_on_the_remote(world, me) if place == "fork" else me


def without_ledger_on_the_remote(world: World, me: Path) -> Path:
    """`me`, once the remote lost the Ledger of the names, as a fork of it never held one."""
    world.git(me.parent / "remote.git", "update-ref", "-d", REF)
    return me


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\bWORD-\d+\b", text))


def notices(result) -> list[str]:
    """Each `notice[ledger]` of a command, with the line after it."""
    lines = (result.out + result.err).splitlines()
    return ["\n".join(lines[at:at + 2]) for at, line in enumerate(lines) if "notice[ledger]" in line]


def noticed(sentence: str, following: str) -> list[str]:
    return [f"{sentence}\n  next: {following}"]


def unregistered(names: str) -> str:
    return (f"tessr: notice[ledger]: words: this clone's ledger of words holds no number for {names}, which {LEXICON} "
            "declares")


INCOMPLETE = (f"tessr: notice[ledger]: words: this clone's ledger of words does not hold every name that {LEXICON} declares, "
              "and this answer may leave one out")


def left_out(following: str, *names: str) -> dict:
    """The names, 20 at most, then how many are left."""
    more = {"more": len(names) - 20} if len(names) > 20 else {}
    return {"registry": "words", "names": list(names[:20]), **more, "next": following}


def misstated(answer, counted: bool = True) -> tuple[int, list]:
    """How many objects of a JSON answer hold a name's number, and those that say otherwise than `counted`: an object
    that itself holds one lists it under `uncertain`, any other has no such key."""
    if isinstance(answer, list):
        parts = [misstated(item, counted) for item in answer]
        return sum(count for count, _ in parts), [item for _, wrong in parts for item in wrong]
    if not isinstance(answer, dict):
        return 0, []
    texts = [text for key, value in answer.items() if key != "uncertain"
             for text in (value if isinstance(value, list) else [value]) if isinstance(text, str)]
    held = sorted({text for text in texts if re.fullmatch(r"WORD-\d+", text)})
    wrong = [] if answer.get("uncertain") == (held if held and counted else None) else [answer]
    count, below = misstated([value for key, value in answer.items() if key != "uncertain"], counted)
    return count + bool(held), wrong + below


def refused(result, following: str) -> bool:
    """Whether `result` is `E-CHECK-LEDGER` at the names' Ledger, exit 2, with that `next:` and no answer."""
    return ((result.code, result.out) == (2, "") and result.err.startswith(f"tessr: error[E-CHECK-LEDGER]: {REF}: ")
            and result.err.rstrip("\n").splitlines()[-1] == f"  next: {following}")
