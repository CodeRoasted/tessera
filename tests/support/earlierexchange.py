"""Exchanges of two file names as an earlier build let them land (AC-draft-90a03e-3): what it wrote is planted by git, since no
command of this one writes it."""

from __future__ import annotations

from support.exchanged import EXCHANGE, MOVES, SECTIONED, Names, line_of, own, sectioned
from support.world import run_bounded

LEDGER = "refs/tessera/alloc/adr"
CITING = "See DEC-5.1 and DEC-6.1.\n"
SWAPPED = own(_5="other", _6="old")


def cited(world) -> Names:
    """`docs/plan.md` cites a section of each document, whose titles differ."""
    names = Names(world, texts={"old": sectioned(5), "other": sectioned(6)}, registries=SECTIONED,
                  extra={"docs/plan.md": CITING})
    assert names.errors("default") == [], "the premise: both sections are cited"
    return names


def exchange(names: Names, lines: bool, titles: bool = False) -> None:
    """The two files exchange their names on `main`, with the two lines of an earlier build or none; with `titles`, each
    takes a new title."""
    names.git("checkout", "-q", "main")
    places = {n: names.ends(n, tree="default")[f"DEC-{n}"][0] for n in (5, 6)}
    names.renamed(EXCHANGE)
    if titles:
        for name in ("old", "other"):
            names.retitle(name)
    if lines:
        to = {n: places[11 - n].removeprefix("docs/adr/").removesuffix(".md") for n in (5, 6)}
        names.write(MOVES, "".join(f"{line}\n" for line in [*names.moves(), *(line_of(n, name) for n, name in to.items())]))
    names.commit("the two files exchange their names")


def recorded(names: Names) -> None:
    """The Ledger commit that `tessr sync` of an earlier build wrote for the two lines, and the commit of `main` that takes them
    out of the Moves file."""
    rows, held = {}, {}
    for line in names.git("show", f"{LEDGER}:entries").splitlines():
        number, state, place, _ = line.split("\t")
        rows[int(number)], held[int(number)] = state, place
    entries = "".join(f"{n}\t{rows[n]}\t{held[11 - n]}\t{names.git('rev-parse', f'main:{at_place(held[11 - n])}')}\n" for n in (5, 6))
    tree = {}
    for line in names.git("ls-tree", LEDGER).splitlines():
        about, name = line.split("\t")
        tree[name] = about.split()[2]
    tree |= {"entries": _blob(names, entries), "op": _blob(names, "relink 5\nrelink 6\n")}
    listed = "".join(f"100644 blob {blob}\t{name}\n" for name, blob in sorted(tree.items()))
    made = _git(names, ["mktree"], listed)
    who = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
           for what, value in (("NAME", "Tessera"), ("EMAIL", "tessera@invalid"), ("DATE", "1970-01-01T00:00:00 +0000"))}
    commit = _git(names, ["commit-tree", made, "-p", LEDGER, "-m", "Relink 2 in adr"], "", who)
    names.git("update-ref", LEDGER, commit)
    names.untyped(5, 6)
    names.commit("what sync wrote")


def at_place(locator: str) -> str:
    return f"docs/adr/{locator}"


def later(names: Names) -> None:
    """A later commit of `main` cites both sections again, and `work` starts there."""
    names.append("docs/plan.md", "\nAnd again DEC-5.1, then DEC-6.1.\n")
    names.commit("both sections cited again")
    names.git("checkout", "-q", "-B", "work")


def _blob(names: Names, text: str) -> str:
    return _git(names, ["hash-object", "-w", "--stdin"], text)


def _git(names: Names, argv: list[str], text: str, env: dict[str, str] | None = None) -> str:
    done = run_bounded(["git", *argv], cwd=names.repo, env={**names.world.env, **(env or {})}, input=text.encode(),
                       capture_output=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.decode().strip()
