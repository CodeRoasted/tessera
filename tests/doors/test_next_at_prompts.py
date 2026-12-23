"""ADR-26.2.24.14: the `next:` and undo lines of a clear, of a purge, of a mint and of a check, typed at the prompts of
bash, of zsh, with and without `extendedglob`, and of fish, over a remote, a Default branch, a Registry's folder and a
clone's folder that anyone may have named: each runs its own commands alone, with those names as they are.

Over names that no line can carry, the same lines name none: each is prose, with a placeholder in the name's place."""

from __future__ import annotations

import re
import shutil
import sys
from dataclasses import dataclass

import pytest

import support.world
from support.prompts import SHELLS, Prompt
from support.unwritable import CHARACTERS, line_defects, named, next_defects
from support.view import ok
from support.world import World, write_lf
from test_cli_next_operands import CONFIG, cleared, hostile, next_of

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="a pseudo-terminal, and names Windows files cannot have")


@dataclass(frozen=True)
class Hostile:
    """The names of one repository: its remote, its Default branch, the folder of a Registry, the clone's folder."""

    remote: str
    branch: str
    path: str
    folder: str


INJECTED = "x;echo${IFS}INJECTED"
NAMES = {
    "a stranger's command": Hostile(INJECTED, INJECTED, f"docs/{INJECTED}", INJECTED),
    "a word each shell reads": Hostile("=ls", "a#b", "=note", "it's $5 " + chr(92) * 2 + " " + chr(92)),
}
UNWRITABLE = Hostile(*[named("\u202e")] * 4)


@dataclass(frozen=True)
class Line:
    """One line as printed; from `after` on, the commands it holds, each its words, a placeholder read as
    `filled`."""

    where: str
    text: str
    meant: list[list[str]]
    after: str = ""

    @property
    def pasted(self) -> str:
        return self.text.split(self.after, 1)[1] if self.after else self.text


def lines_of(world: World, names: Hostile) -> list[Line]:
    """Every line judged, in one repository, as the commands print them."""
    clone = hostile(world, names.folder, names.remote, names.branch)
    remote, branch, folder = names.remote, names.branch, names.folder
    out = []

    def landed(message: str) -> None:
        world.git(clone, "add", "-A")
        world.git(clone, "commit", "-q", "--no-verify", "-m", message)
        world.git(clone, "push", "-q", remote, f"HEAD:refs/heads/{branch}")

    ok(world.tessr(clone, "mint", "adr", "Two"), "mint")
    landed("DOC-2")
    config = clone / ".tessera/registries.toml"
    declared = config.read_text("utf-8")
    note = CONFIG.split("\n\n", 2)[2].replace("adr", "note").replace("DOC", "NOTE").replace('"docs/doc"', f"'{names.path}'")
    write_lf(config, f"{declared}\n{note}")
    (clone / names.path).mkdir(parents=True)
    write_lf(clone / names.path / "NOTE-1.md", "# NOTE-1 — One\n")
    landed("notes")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    write_lf(config, declared)
    shutil.rmtree(clone / names.path)
    landed("no notes")
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    digest = ok(world.tessr(clone, "ledger", "purge", "note", "--plan", "--json"), "a purge's plan").json()["digest"]
    purged = ok(world.tessr(clone, "ledger", "purge", "note", "--confirm", "note", "--digest", digest), "a purge")
    out.append(Line("a purge", next_of(purged.out), [
        ["mkdir", "-p", names.path], ["tessr", "setup", "declare", names.path, "--key", "note", "--prefix", "NOTE"]],
        "taken, declare it again: "))

    source = world.git(clone, "remote", "get-url", remote)
    fork, forked = world.root / "fork.git", world.root / "forked"
    world.git(world.root, "clone", "-q", "--bare", source, str(fork))
    world.git(world.root, "clone", "-q", "-o", remote, str(fork), str(forked))
    world.clones.append(forked)
    way_out = [["git", "remote", "rename", remote, "fork"], ["git", "remote", "add", remote, "filled"],
               ["git", "fetch", remote], ["git", "remote", "set-head", remote, "--auto"], ["tessr", "system", "fetch"]]
    for where, argv in (("a mint", ("mint", "adr", "Three")), ("a check", ("check",))):
        refused = world.tessr(forked, *argv)
        assert refused.code and refused.err.count("error[") == 1, refused
        out.append(Line(where, next_of(refused.err), way_out))

    out.append(Line("a clear's first run", next_of(cleared(world, clone, "acme").out), [
        ["git", "commit", "-m", "Clear Tessera"], ["git", "push", remote, branch], ["tessr", "setup", "clear", "--plan"]]))
    landed("Clear Tessera")
    refused = world.tessr(clone, "setup", "clear", "--confirm", "other", "--digest", "0")
    assert "error[E-CLEAR-CONFIRM]" in refused.err, refused.err
    out.append(Line("a clear's confirmation", next_of(refused.err),
                    [["tessr", "setup", "clear", "--confirm", folder, "--digest", "filled"]], "with its digest: "))
    commit = world.git(clone, "rev-parse", "HEAD")
    held = [":".join(line.split("\t")) for line in world.git(
        clone, "ls-remote", remote, "refs/tessera/alloc/*", "refs/tessera/floor/*").splitlines()]
    second = cleared(world, clone, folder).out
    undo = next(line for line in second.splitlines() if line.startswith("if this clear was a mistake: ")).split(": ", 1)[1]
    out.append(Line("a clear's undo", undo, [["git", "push", remote, *held],
                                             ["git", "revert", "--no-edit", commit], ["git", "push", remote, branch]]))
    return out


@pytest.fixture(scope="module")
def printed(tmp_path_factory: pytest.TempPathFactory):
    """A function: `lines_of` one set of names, read once for every shell."""
    kept: dict[Hostile, list[Line]] = {}

    def of(names: Hostile) -> list[Line]:
        if names not in kept:
            world = World(tmp_path_factory.mktemp("hostile"))
            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(support.world, "check_only_errors", lambda result, argv: None)
                try:
                    kept[names] = lines_of(world, names)
                finally:
                    world.stop_all()
        return kept[names]

    return of


@pytest.fixture(params=SHELLS)
def prompt(request, tmp_path):
    opened = Prompt(request.param, tmp_path / "prompt")
    yield opened
    opened.close()


@pytest.mark.parametrize("names", NAMES)
def test_a_line_pasted_at_a_prompt_runs_its_own_commands_alone(printed, prompt, names):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14, ADR-29.2.4, ADR-34.2.6
    wrong = [f"{line.where}: {line.pasted}\n    is read as {read}" for line in printed(NAMES[names])
             if (read := prompt.typed(re.sub(r"<[^<>]+>", "filled", line.pasted))) != line.meant]
    assert not wrong, "\n  ".join(["", *wrong])


@pytest.mark.parametrize("where", ["a purge", "a mint", "a check", "a clear's first run", "a clear's confirmation",
                                   "a clear's undo"])
def test_a_line_over_a_name_no_line_can_carry_is_prose_that_names_none(printed, where):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14
    [line] = [line for line in printed(UNWRITABLE) if line.where == where]
    wrong = line_defects(line.text)
    assert not wrong, "\n  ".join([*wrong, repr(line.text)])


@pytest.mark.parametrize("typed", ["DOC", "ADR"], ids=["the prefix typed", "another case typed"])
@pytest.mark.parametrize("char", ["a line feed", "an escape character", "U+202E", "byte 0xFF"])
def test_a_suggested_mint_whose_title_no_line_can_carry_is_left_out(world, monkeypatch, typed, char):
    # refs: AC-draft-dce5e6-3, ADR-26.2.24.14
    """A `did you mean:` holds a command alone, and this one is of no Entry; the `next:` says it with a placeholder."""
    monkeypatch.setattr(support.world, "check_only_errors", lambda result, argv: None)
    repo = world.repo("repo")
    world.write_config(repo, CONFIG, "")
    (repo / "docs/doc").mkdir(parents=True)
    write_lf(repo / "docs/doc/DOC-1.md", "# DOC-1 — One\n")
    world.commit_all(repo, "one")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    offered = world.tessr(repo, "mint", typed, "Two words").err
    assert '  did you mean: tessr mint adr "Two words"' in offered.split("\n"), offered
    refused = world.tessr(repo, "mint", typed, named(CHARACTERS[char])).err
    assert "error[E-MINT-REGISTRY]" in refused, refused
    wrong = next_defects(refused) + [line for line in refused.split("\n") if "did you mean:" in line]
    assert not wrong, "\n  ".join([*wrong, repr(refused)])
