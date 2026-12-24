"""The world of the drafted endings' criteria (ADR-34.2.9): AC-453's repository, read by AC-454 and AC-456 too.

`drafted_fixture`: a remote whose `main` declares the directory Registry `decisions`, prefix `DEC`, holding DEC-1 to
DEC-5, and the Global registry `lexicon`, prefix `LEX`, declared in `docs/lexicon.md`, binding LEX-1 "Gate" with the
alias "Door" and LEX-2 "Fence" with the alias "Wall", and `docs/prose.md` writing each name; DEC-2 retired with
`--now`, so a restore has something to return; no `policy.draft`; and clone A of it, on `main`, every act pushed and
every change landed. `second` clones it again, as another user would."""

from __future__ import annotations

from pathlib import Path

from support.restore import HEADER, LEXICON, NAMES_REGISTRIES, PROSE, land, refs_of, under
from support.view import ok
from support.world import write_lf

DECISIONS_REF = "refs/tessera/fetched/origin/decisions"
LEXICON_REF = "refs/tessera/fetched/origin/lexicon"
MOVES = ".tessera/moves"
TEXT = "# Prose\n\nThe Gate and the Door open. The Fence and the Wall stand.\n"


def rows(repo: Path, *lines: str) -> None:
    write_lf(repo / LEXICON, HEADER + "".join(f"| {line} |\n" for line in lines))


def drafted_fixture(world) -> tuple[Path, Path]:
    """AC-453's repository: the remote and clone A."""
    files = {f"docs/decisions/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\nBody.\n" for n in range(1, 6)}
    remote = world.seeded_remote(NAMES_REGISTRIES, {LEXICON: HEADER, **files})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "mint", "lexicon", "Gate", "--alias", "Door"), "mint Gate")
    ok(world.tessr(a, "mint", "lexicon", "Fence", "--alias", "Wall"), "mint Fence")
    write_lf(a / PROSE, TEXT)
    land(world, a, "two names and their prose")
    ok(world.tessr(a, "retire", "DEC-2", "--force", "--now"), "retire DEC-2 --now")
    return remote, a


def second(world, remote: Path, name: str = "b") -> Path:
    """Another clone of the remote, its ledgers fetched."""
    repo = world.clone(remote, name)
    ok(world.tessr(repo, "system", "fetch"), f"fetch in {name}")
    return repo


IDENTITY = "refs/tessera/identity"
"""The fingerprint's ref (ADR-30.2.1)."""


def fingerprint_alone(before: tuple[str, str], after: tuple[str, str]) -> None:
    """Refused unless `after` differs from `before`, each the remote's refs and the clone's under `refs/tessera/` as
    `git for-each-ref` lists them, by the fingerprint alone (ADR-34.2.11.4, amended on 2026-12-14: no drafted act):
    `refs/tessera/identity` created on the remote, and at most the clone's copy of it, which `tessr system fetch`
    writes too; no ref moved or gone."""
    def listed(text: str) -> dict[str, str]:
        return dict(line.split(" ", 1) for line in text.splitlines())

    remote_before, remote_after = listed(before[0]), listed(after[0])
    clone_before, clone_after = listed(before[1]), listed(after[1])
    assert all(remote_after.get(ref) == value for ref, value in remote_before.items()) and \
        set(remote_after) - set(remote_before) == {IDENTITY}, f"the remote's refs:\n{before[0]}\n{after[0]}"
    added = {ref: clone_after[ref] for ref in set(clone_after) - set(clone_before)}
    assert all(clone_after.get(ref) == value for ref, value in clone_before.items()) and \
        added.items() <= {("refs/tessera/fetched-identity/origin", remote_after[IDENTITY])}, \
        f"the clone's refs:\n{before[1]}\n{after[1]}"


def moves_lines(repo: Path) -> list[str]:
    """The lines of the working tree's Moves file, none when it holds no file."""
    path = repo / MOVES
    return path.read_text(encoding="utf-8").splitlines() if path.is_file() else []


def every_ref(world, remote: Path, repo: Path) -> tuple[str, str]:
    return refs_of(world, repo), refs_of(world, remote)


def state_of(world, repo: Path, address: str, *tree: str) -> dict:
    """`tessr resolve <address> --json`'s answer in `tree` (the working tree by default)."""
    return ok(world.tessr(repo, "resolve", address, *tree, "--json"), f"resolve {address}").json()


def ended_names(world, repo: Path, entry: str, *tree: str) -> list[str]:
    """The lines `tessr status lexicon` prints under `entry` in `tree`: one per name of it that is not active."""
    return under(world, repo, entry, *tree)


def findings(world, repo: Path, *tree: str) -> list[tuple[str, str]]:
    answer = world.tessr(repo, "check", *tree, "--json").json()
    return sorted((error["code"], error["location"]) for error in answer["errors"])


def cache(world, start: bool = True):
    """AC-455's repository, clone A on the branch `cache`, its line `drafting` committed when `start`."""
    remote, a = drafted_fixture(world)
    world.git(a, "checkout", "-q", "-b", "cache")
    if start:
        ok(world.tessr(a, "draft", "start"), "draft start")
        world.commit_all(a, "Draft every act")
    return remote, a


def untouched(world, remote, a) -> tuple[str, str, str, str]:
    """Every ref of the remote, every ref of the clone under `refs/tessera/`, the working tree's and the index's state."""
    tessera = "\n".join(line for line in refs_of(world, a).splitlines() if " refs/tessera/" in f" {line.split()[0]}")
    return (refs_of(world, remote), tessera, world.git(a, "status", "--porcelain=v1", "--untracked-files=all"),
            world.git(a, "ls-files", "-s"))


READ_STDIN = (("system", "lsp"), ("system", "mcp"), ("system", "post-rewrite"))
"""The commands of the table below that read their standard input, given an empty one."""

EVERY_COMMAND = {
    "tessr init": ("init",),
    "tessr setup declare": ("setup", "declare", "docs/decisions"),
    "tessr setup detect": ("setup", "detect"),
    "tessr setup validate": ("setup", "validate"),
    "tessr setup converge": ("setup", "converge"),
    "tessr setup hooks": ("setup", "hooks"),
    "tessr setup agents": ("setup", "agents"),
    "tessr setup horizon": ("setup", "horizon", "HEAD"),
    "tessr setup clear": ("setup", "clear", "--confirm", "names", "--digest", "0123456789abcdef"),
    "tessr status": ("status",),
    "tessr sync": ("sync",),
    "tessr mint": ("mint", "decisions", "Seven"),
    "tessr retire": ("retire", "DEC-4", "--force", "--now"),
    "tessr adopt": ("adopt", "docs/decisions/later.md"),
    "tessr relink": ("relink", "DEC-5", "docs/decisions/later.md", "--now"),
    "tessr check": ("check",),
    "tessr brief": ("brief", "DEC-1"),
    "tessr find": ("find", "decisions", "body"),
    "tessr resolve": ("resolve", "DEC-1"),
    "tessr explain": ("explain", "drafting"),
    "tessr fix": ("fix",),
    "tessr fix renumber": ("fix", "renumber", "DEC-1=DEC-4"),
    "tessr fix confirm": ("fix", "confirm", "DEC-1"),
    "tessr fix name": ("fix", "name"),
    "tessr draft start": ("draft", "start"),
    "tessr draft stop": ("draft", "stop", "--plan"),
    "tessr registry move": ("registry", "move", "decisions", "docs/records"),
    "tessr registry migrate": ("registry", "migrate", "decisions"),
    "tessr ledger reset": ("ledger", "reset", "decisions", "--confirm", "decisions", "--digest", "0123456789abcdef"),
    "tessr ledger purge": ("ledger", "purge", "decisions", "--confirm", "decisions", "--digest", "0123456789abcdef"),
    "tessr ledger restore": ("ledger", "restore", "DEC-2", "--now", "--confirm", "decisions", "--digest",
                             "0123456789abcdef"),
    "tessr kb export": ("kb", "export", "public", "--plan"),
    "tessr kb text": ("kb", "text", "public.kb.zip"),
    "tessr kb merge": ("kb", "merge"),
    "tessr kb verify": ("kb", "verify", "public.kb.zip"),
    "tessr kb import": ("kb", "import", "public.kb.zip"),
    "tessr system mcp": ("system", "mcp", "--client", "tests"),
    "tessr system lsp": ("system", "lsp", "-h"),
    "tessr system hint": ("system", "hint", "how does the ledger work"),
    "tessr system graph": ("system", "graph"),
    "tessr system identity": ("system", "identity"),
    "tessr system engine status": ("system", "engine", "status"),
    "tessr system engine stop": ("system", "engine", "stop"),
    "tessr system index rebuild": ("system", "index", "rebuild"),
    "tessr system fetch": ("system", "fetch"),
    "tessr system pre-commit": ("system", "pre-commit"),
    "tessr system pre-merge-commit": ("system", "pre-merge-commit"),
    "tessr system post-merge": ("system", "post-merge"),
    "tessr system post-rewrite": ("system", "post-rewrite", "rebase"),
    "tessr system completion": ("system", "completion", "bash"),
    "tessr system complete": ("system", "complete", "--", "tessr", "re"),
}
"""AC-469's table: one command line for each command `tessr help --all` lists, its `--now` where it takes one and its
apply where it has a plan, the validation aside, whose plan stands for it: `tessr draft stop` is the one command of a
drafting tree that writes what others share."""
