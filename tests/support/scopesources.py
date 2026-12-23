"""The scopes fixture with several repositories for one scope to name (AC-draft-afeeb4-4): `priv` as AC-423 describes
it, its store of `pub` fetched, and beside `pub`'s remote four more URLs its table can give: `OTHER`, a repository made
as `pub` is whose `@-1` holds no section 2; `MIRROR`, a copy of `pub`'s remote with the same refs; `DOWN`, where no
repository answers; and the spellings of `pub`'s own URL that differ from it in bytes alone (`SAME_REPOSITORY`).

Every URL is one no host serves, which git rewrites, in the world's configuration, to a bare repository of the test's
own (`url.<path>.insteadOf`): a table's URL is then the same text in every copy of the fixture, no test needs a
network, and a remote goes out of reach by one line (`out_of_reach`). Built once per session and copied per test.

`pub` holds, beside what AC-423 names, `@-3`, whose section 1 its Moves file moved to 2, and the Global registry
`lexicon` with `Ledger` and the retired `Old name`, its successor `New name`: what a rewrite and a foreign name read.

Tokens are spelled with `@` for the fixture's prefix (`support.scopes.spelled`)."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from support.scopes import (CITING, ENGINE, LEXICON, NUMBERED, configured, edit_row, global_declared, initialised,
                            landed, spelled)
from support.view import ok
from support.world import TEMPLATE_LEFT_BEHIND, World, remove_tree, write_lf

CONFIG = ".tessera/registries.toml"
PUB = "https://pub.invalid/pub.git"
OTHER = "https://other.invalid/pub.git"
MIRROR = "https://mirror.invalid/pub.git"
DOWN = "https://down.invalid/pub.git"
CREDENTIALS = "https://someone:s3cret@pub.invalid/pub.git"
SAME_REPOSITORY = {"one byte more": PUB + "/", "credentials added": CREDENTIALS}
"""Two URLs of `pub`'s own repository that are not the bytes of `PUB`."""
SERVED = {PUB: "pub.git", OTHER: "other.git", MIRROR: "mirror.git", DOWN: "nowhere.git", CREDENTIALS: "pub.git"}
"""The bare repository of the fixture git reads for each URL; `nowhere.git` never exists."""
UNREAD_SCHEMA = 99
"""The schema of the commit each remote holds at `UNREAD_REF`, which no build reads."""
UNREAD_REF = "refs/recorded/unread"
TOKENS = tuple(spelled(token) for token in ("pub::@-1", "pub::@-1.2", "pub::@-9", "pub::@-2"))
"""The four Citations of `CITING`, in order."""
ALL_RESOLVE = "# Notes\n\nSee pub::@-1, pub::@-1.2 and pub::@-2.\n"
"""`CITING` without its wrong id: `pub` resolves every Citation, so no finding asks for a fetch."""
MOVED_TO = "docs/moved.md"
MCP = '\n[mcp]\nclients = ["claude-code"]\n'

Verdicts = tuple[int, list[tuple[str, str]], dict[str, str]]
AT_PUB: Verdicts = (1, [("E-CITE-UNKNOWN", TOKENS[2])],
                    dict(zip(TOKENS, ("verified", "verified", "refused", "verified"))))
"""`check`'s exit, its findings by code and token, and each Citation's verdict, judged at `pub`'s tip."""
AT_OTHER: Verdicts = (1, [("E-CITE-SECTION", TOKENS[1]), ("E-CITE-UNKNOWN", TOKENS[2])],
                      dict(zip(TOKENS, ("verified", "refused", "refused", "verified"))))
"""The same judged at `other`'s tip, whose `@-1` holds no section 2."""
UNFETCHED: Verdicts = (0, [], dict.fromkeys(TOKENS, "unverified"))


@dataclass
class Sources:
    """The fixture: `priv`'s clone, its store of `pub` fetched, and the directory of the bare remotes."""

    priv: Path
    remotes: Path

    def remote(self, url: str) -> Path:
        return self.remotes / SERVED[url]


def _unread(world: World, clone: Path) -> None:
    """`clone`'s remote given, at `UNREAD_REF`, a commit whose configuration states `UNREAD_SCHEMA`; its branch and the
    clone are left as they were."""
    path = clone / CONFIG
    text = path.read_text("utf-8")
    changed, count = re.subn(r"\Aschema = \d+\n", f"schema = {UNREAD_SCHEMA}\n", text)
    assert count == 1, text[:40]
    write_lf(path, changed)
    unhooked(world, clone, "a schema no build reads")
    world.git(clone, "push", "-q", "origin", f"HEAD:{UNREAD_REF}")
    world.git(clone, "reset", "-q", "--hard", "HEAD~1")


def _pub(world: World) -> None:
    clone = initialised(world, world.bare("pub.git"), "pub-clone")
    configured(world, clone, NUMBERED, "pub numbers its sections")
    for title in ("Engine", "Old engine", "Third"):
        ok(world.tessr(clone, "mint", "adr", title), f"mint {title}")
    landed(world, clone, {"docs/adr/@-1.md": ENGINE, "docs/adr/@-3.md": "# @-3 — Third\n\n## 2. New\n\nMoved.\n",
                          ".tessera/moves": "section\t@-3.1\tOld\t@-3.2\tNew\n"}, "pub: three decisions")
    ok(world.tessr(clone, "retire", "--now", spelled("@-2"), "--by", spelled("@-1")), "retire in pub")
    global_declared(world, clone, LEXICON, "docs/lexicon.md", "Lexicon")
    for name in ("Ledger", "Old name"):
        ok(world.tessr(clone, "mint", "lexicon", name), f"mint {name}")
    landed(world, clone, {}, "pub's names")
    ok(world.tessr(clone, "retire", "--now", "--name", "Old name", "--by", "New name"), "retire Old name")
    edit_row(clone, "docs/lexicon.md", "Old name", "New name")
    landed(world, clone, {}, "pub renames")
    _unread(world, clone)


def _other(world: World) -> None:
    clone = initialised(world, world.bare("other.git"), "other-clone")
    configured(world, clone, NUMBERED, "other numbers its sections")
    for title in ("Engine", "Old engine"):
        ok(world.tessr(clone, "mint", "adr", title), f"mint {title}")
    landed(world, clone, {"docs/adr/@-1.md": "# @-1 — Engine\n"}, "other: two decisions")
    ok(world.tessr(clone, "retire", "--now", spelled("@-2"), "--by", spelled("@-1")), "retire in other")
    _unread(world, clone)


def _served(world: World, remotes: Path) -> None:
    for url, name in SERVED.items():
        world.git(world.root, "config", "--global", "--add", f"url.{(remotes / name).as_posix()}.insteadOf", url)


def _built(world: World, name: str) -> Path:
    home = world.root / name
    home.mkdir()
    _pub(world)
    _other(world)
    priv = initialised(world, world.bare("priv.git"), "priv-clone")
    ok(world.tessr(priv, "mint", "adr", "Own"), "mint in priv")
    configured(world, priv, MCP, "priv serves an agent")
    landed(world, priv, {"docs/adr/@-1.md": "# @-1 — Own\n\nOwn words.\n"}, "priv: a decision")
    configured(world, priv, f'\n[scopes.pub]\nurl = "{PUB}"\n', "priv cites pub")
    write_lf(priv / CITING, spelled("# Notes\n\nSee pub::@-1, pub::@-1.2, pub::@-9 and pub::@-2.\n"))
    land(world, priv, "priv: notes")
    ok(world.tessr(priv, "system", "engine", "stop"), "priv's engine stopped, to move the clone")
    for remote in ("pub.git", "other.git", "priv.git"):
        (world.root / remote).rename(home / remote)
    shutil.copytree(home / "pub.git", home / "mirror.git")
    priv.rename(home / "priv")
    priv = home / "priv"
    world.clones.append(priv)
    world.git(priv, "remote", "set-url", "origin", str(home / "priv.git"))
    _served(world, home)
    assert "scope pub: fetched" in ok(world.tessr(priv, "system", "fetch"), "priv fetches pub").out
    return home


def sources_fixture(world: World) -> Sources:
    """A copy of the fixture: `priv` clean on `main`, its table naming `PUB`, its store fetched from there."""
    home = world.from_template("sources", "scope-sources", _built)
    priv = home / "priv"
    for left in TEMPLATE_LEFT_BEHIND:
        target = priv / ".git/tessera" / left
        if target.is_dir():
            remove_tree(target)
        elif target.exists():
            target.unlink()
    world.git(priv, "remote", "set-url", "origin", str(home / "priv.git"))
    world.clones.append(priv)
    _served(world, home)
    return Sources(priv, home)


# -- what a landing changes ---------------------------------------------------------------------------------------------

def unhooked(world: World, clone: Path, message: str) -> str:
    """Everything of `clone` committed with no hook, which would judge, or fetch, on its way."""
    world.git(clone, "add", "-A")
    world.git(clone, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", message)
    return world.git(clone, "rev-parse", "HEAD")


def land(world: World, clone: Path, message: str) -> str:
    """Everything of `clone` committed with no hook and pushed to the Default branch; the commit."""
    commit = unhooked(world, clone, message)
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    return commit


def table(url: str, scope: str = "pub") -> str:
    return f'\n[scopes.{scope}]\nurl = "{url}"\n'


def with_table(clone: Path, text: str, scope: str = "pub") -> None:
    """`clone`'s configuration with the table of `scope` replaced by `text`, added when there is none; empty, removed."""
    path = clone / CONFIG
    without = re.sub(rf"\n\[scopes\.{scope}\]\nurl = \"[^\"]*\"\n", "", path.read_text("utf-8"))
    write_lf(path, without + text)


def point(world: World, clone: Path, url: str, scope: str = "pub") -> str:
    """The URL of `scope` edited in place, and landed."""
    with_table(clone, table(url, scope), scope)
    return land(world, clone, f"{scope} is at {url}")


def unpoint(world: World, clone: Path, scope: str = "pub") -> str:
    """The table of `scope` removed, and landed."""
    with_table(clone, "", scope)
    return land(world, clone, f"{scope} leaves")


# -- what a remote does -------------------------------------------------------------------------------------------------

def moved_past_every_build(world: World, remote: Path) -> str:
    """The Default branch of `remote` moved to its commit at `UNREAD_SCHEMA`; that commit."""
    world.git(remote, "update-ref", "refs/heads/main", UNREAD_REF)
    return tip_of(world, remote)


def out_of_reach(remote: Path) -> None:
    remote.rename(remote.with_name("gone-" + remote.name))


def back_in_reach(remote: Path) -> None:
    remote.with_name("gone-" + remote.name).rename(remote)


def tip_of(world: World, remote: Path) -> str:
    return world.git(remote, "rev-parse", "refs/heads/main")


# -- the store and what stands beside it ---------------------------------------------------------------------------------

def stores_of(world: World, clone: Path) -> Path:
    return Path(world.git(clone, "rev-parse", "--absolute-git-dir")) / "tessera/scopes"


def store_of(world: World, clone: Path, scope: str = "pub") -> Path:
    return stores_of(world, clone) / f"{scope}.git"


def store_tip(world: World, clone: Path, scope: str = "pub") -> str | None:
    """The tip the store holds, whatever it counts for; None for no store or none."""
    store = store_of(world, clone, scope)
    if not (store / "HEAD").is_file():
        return None
    return world.git(store, "for-each-ref", "--format=%(objectname)", "refs/tessera/tip") or None


def failed_record(world: World, clone: Path) -> Path:
    return stores_of(world, clone) / "pub.git.failed"


def unread_record(world: World, clone: Path) -> Path:
    return stores_of(world, clone) / "pub.git.unread"


def forget_url(world: World, clone: Path, url: str = PUB) -> None:
    """The record of the URL the stores of `clone` were fetched from deleted, wherever the build keeps it: a file beside
    a store, or a setting of the store's own configuration. What is left is a store as a build that recorded none left
    it. A build that records nothing has nothing to delete, and its store is that one already.

    The two older records, of a fetch that failed and of a tip kept out, are left: a build that recorded no URL wrote
    them too (`forget_records_url`)."""
    stores = stores_of(world, clone)
    needle = url.encode("utf-8")
    for path in sorted(stores.iterdir()):
        if path.is_file() and path.suffix not in (".failed", ".unread") and needle in path.read_bytes():
            path.unlink()
    for store in stores.glob("*.git"):
        listed = world.git(store, "config", "--local", "--list", "-z").split("\0")
        for key, _, value in (item.partition("\n") for item in listed if item):
            if value == url:
                world.git(store, "config", "--local", "--unset-all", key)
    left = [path for path in stores.rglob("*") if path.is_file() and "objects" not in path.parts
            and path.suffix not in (".failed", ".unread") and needle in path.read_bytes()]
    assert not left, f"the URL is recorded where forget_url does not delete it: {left}"


def released_records(world: World, clone: Path) -> None:
    """The records of a failed fetch and of a tip kept out rewritten as 0.1.0.dev6 writes them, whatever else the build
    under test holds in them: the time and git's first line of error; the commit and its schema."""
    failed, unread = failed_record(world, clone), unread_record(world, clone)
    if failed.exists():
        text = failed.read_text("utf-8")
        at, error = re.search(r"^\d+\.\d+$", text, re.M), re.search(r"^fatal: .+$", text, re.M)
        assert at and error, text
        write_lf(failed, f"{at.group()}\n{error.group()}\n")
    if unread.exists():
        text = unread.read_text("utf-8")
        held = re.search(rf"\b([0-9a-f]{{40}})\s+{UNREAD_SCHEMA}\b", text)
        assert held, text
        write_lf(unread, f"{held.group(1)} {UNREAD_SCHEMA}\n")


# -- what check says ------------------------------------------------------------------------------------------------------

@dataclass
class Said:
    """One `tessr check --json`: its exit, findings and verdicts (`Verdicts`), and the scope's whole item."""

    verdicts: Verdicts
    item: dict
    answer: dict

    @property
    def tip(self) -> str | None:
        return self.item["tip"]


def said(world: World, clone: Path, *argv: str, scope: str = "pub") -> Said:
    found = world.tessr(clone, "check", *argv, "--json")
    answer = found.json()
    assert scope in answer.get("scopes", {}), f"check judged no scope {scope}, exit {found.code}:\n{found.out}{found.err}"
    item = answer["scopes"][scope]
    verdicts = (found.code, sorted((error["code"], error["found"]) for error in answer["errors"]),
                {cited["token"]: cited["verdict"] for cited in item["citations"]})
    return Said(verdicts, item, answer)


def offline(world: World, clone: Path) -> Said:
    """What `check` says and fetches nothing (`--fetched`)."""
    return said(world, clone, "--fetched")


def scope_notices(out: str) -> list[str]:
    return [line for line in out.splitlines() if "notice[scope]" in line]


NOT_FETCHED = "tessr: notice[scope]: pub: 4 citations unverified: not fetched"


def never_fetched(world: World, clone: Path, *argv: str) -> None:
    """`check --fetched <argv>` says of `pub` what it says of a scope no command ever fetched, in both its forms:
    exit 0, the four Citations unverified, no coordinate, no record told."""
    found = said(world, clone, "--fetched", *argv)
    assert found.verdicts == UNFETCHED, f"judged at the store of another URL: {found.item}"
    assert [item["token"] for item in found.answer["unverified"]] == list(TOKENS), found.answer["unverified"]
    assert {key: found.item[key] for key in ("tip", "ledgers", "failed", "retry", "unread", "problem")} == \
        dict.fromkeys(("tip", "ledgers", "failed", "retry", "unread", "problem")), found.item
    text = world.tessr(clone, "check", "--fetched", *argv)
    assert scope_notices(text.out) == [NOT_FETCHED], text.out
    assert "scope pub not fetched" in text.out.splitlines(), text.out


def counts_as(world: World, sources: Sources, url: str, found: Said) -> None:
    """`found` is judged at the tip of `url`'s repository, `pub`'s or its mirror's, or `other`'s."""
    expected = AT_OTHER if url == OTHER else AT_PUB
    assert (found.verdicts, found.tip) == (expected, tip_of(world, sources.remote(url))), found.item
