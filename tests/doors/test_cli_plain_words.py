"""AC-413, AC-414, AC-418 and AC-420: where the command line says, in plain words, what a newcomer met unexplained
(ADR-32.2.8, ADR-32.2.11): the configuration is read from the default branch and a change to it takes effect once it
lands; a registry the working tree declares and the default branch does not is refused saying so, its `next:` the
landing then the command again; the global registry is named by its key; the arms `check` skips, the witnesses of
`ledger reset` are written by label and word; `ledger purge` calls no registry withdrawn.

Every expected line is written out from the criteria. The `next:` lines are run whole, as a pasted line runs, by
`sh -c`, with a `tessr` on `PATH` that runs this checkout's package (`shim`)."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

from support.check import shim
from support.world import REPO, World, command_shim, path_first, run_bounded, write_lf

CONFIG = ".tessera/registries.toml"
ADR = """
[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
GLOBAL = """
[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
SHORT_HELP_END = ["that leads nowhere. It reads its configuration, .tessera/registries.toml,",
                  "from the default branch: a change to it takes effect once it lands there."]
"""AC-413's last two lines of the short help's opening paragraph."""


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def project(world: World, tmp_path: Path, remote: bool, extra: str = "", files: dict[str, str] | None = None,
            hooked: bool = True) -> Path:
    """A repository checked out on `main` declaring `adr` (and `extra`), its ledgers converged and, when `hooked`, its
    hook installed: a clone of a bare `origin` whose HEAD names `main` with `remote`, else Local mode."""
    seed = world.repo("seed" if remote else "local")
    project_table = '[project]\nname = "plain"\n' + ("" if remote else 'default_branch = "main"\n')
    allocator = '\n[allocator]\nremote = "origin"\n' if remote else '\n[allocator]\nremote = ""\n'
    for rel, text in {CONFIG: f"schema = 15\n\n{project_table}{allocator}{ADR}{extra}",
                      "docs/adr/0001-first.md": "# First\n", **(files or {})}.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "configuration")
    repo = seed
    if remote:
        bare = world.bare("plain.git")
        world.git(seed, "remote", "add", "origin", str(bare))
        world.git(seed, "push", "-q", "origin", "main")
        world.record_default(seed, bare)
        repo = world.clone(bare, "plain")
    for step in (("setup", "converge"), *((("setup", "hooks"),) if hooked else ())):
        done = world.tessr(repo, *step, env=shim(tmp_path))
        assert done.code == 0, shown(done)
    return repo


def run_next(world: World, repo: Path, tmp_path: Path, line: str) -> None:
    """`line`, a `next:`, run as printed by `sh`, by the owner of the numbers at a terminal (`support.world.ANSWERING`)."""
    ran = run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\nstdout:\n{ran.stdout}\nstderr:\n{ran.stderr}"


def test_ac413_the_short_help_says_the_configuration_is_the_default_branchs(world: World, tmp_path: Path) -> None:
    """AC-413: `tessr -h`'s opening paragraph ends with the two lines that say where the configuration is read."""
    helped = world.tessr(tmp_path, "-h")
    blocks = helped.out.split("\n\n")
    assert helped.code == 0 and blocks[1].splitlines()[-2:] == SHORT_HELP_END, shown(helped)


def test_ac413_a_changed_configuration_takes_effect_once_it_lands(world: World, tmp_path: Path) -> None:
    """AC-413: in a clone whose working tree's configuration differs from the default branch's, `tessr status`'s
    `configuration:` line ends `your working tree's .tessera/registries.toml differs, and takes effect once it lands
    on origin/main`; in Local mode it names `main`."""
    for remote, branch in ((True, "origin/main"), (False, "main")):
        repo = project(world, tmp_path / ("remote" if remote else "local"), remote)
        write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + '\n[citations]\nexclude = ["drafts/**"]\n')
        status = world.tessr(repo, "status")
        line = next(line for line in status.out.splitlines() if line.startswith("configuration: "))
        assert line.endswith(f"your working tree's .tessera/registries.toml differs, and takes effect once it lands "
                             f"on {branch}"), shown(status)
        world.stop_all()


def test_ac413_no_output_writes_read_once_on() -> None:
    """AC-413: no file of the package writes `read once on`, the wording a changed configuration's line replaced."""
    found = [f"{path.relative_to(REPO)}:{number}" for path in sorted((REPO / "src/tessr").rglob("*"))
             if path.is_file() and path.suffix in (".py", ".md", ".toml", ".json")
             for number, line in enumerate(path.read_text("utf-8").splitlines(), 1) if "read once on" in line]
    assert found == [], f"lines that write 'read once on': {found}"


def test_ac414_a_registry_declared_in_the_working_tree_alone_is_refused_saying_so_its_next_lands_then_mints(
        world: World, tmp_path: Path) -> None:
    """AC-414: the working tree declares `notes`, the default branch does not: `tessr mint notes "First"` exits 1,
    its message holding `notes is declared in your working tree and not yet on origin/main`, nothing granted; its
    `next:`, run as printed, lands the configuration and then mints, each command exiting 0, the last granting
    `NOTE-1`. In Local mode the message names `main`."""
    for remote, branch in ((True, "origin/main"), (False, "main")):
        repo = project(world, tmp_path / ("remote" if remote else "local"), remote)
        (repo / "docs/notes").mkdir(parents=True)
        write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + NOTES)
        refs = world.git(repo, "for-each-ref", "refs/tessera")
        minted = world.tessr(repo, "mint", "notes", "First", env=shim(tmp_path))
        assert minted.code == 1 and minted.err.startswith("tessr: error[E-MINT-REGISTRY]: notes: "), shown(minted)
        assert f"notes is declared in your working tree and not yet on {branch}" in minted.err, shown(minted)
        assert world.git(repo, "for-each-ref", "refs/tessera") == refs, "a refused mint moved a ledger ref"
        next_line = minted.err.splitlines()[-1].removeprefix("  next: ")
        assert next_line.endswith(' && tessr setup converge && tessr mint notes "First"'), shown(minted)
        if remote:
            run_next(world, repo, tmp_path, next_line)
            assert (repo / "docs/notes/NOTE-1-first.md").is_file() or any(
                path.name.startswith("NOTE-1") for path in (repo / "docs/notes").iterdir()), \
                sorted(path.name for path in (repo / "docs/notes").iterdir())
        world.stop_all()


def test_the_next_of_a_declared_registry_names_the_convergence_only_before_a_final_mint(world, tmp_path):
    # refs: AC-414
    """`--plan` gives the final mint's line; a draft waits for no Ledger, so its line names no convergence."""
    repo = project(world, tmp_path, True)
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + NOTES)

    def next_of(*options: str) -> str:
        minted = world.tessr(repo, "mint", "notes", "First", *options, env=shim(tmp_path))
        assert minted.code == 1 and "error[E-MINT-REGISTRY]" in minted.err, shown(minted)
        return minted.err.splitlines()[-1].removeprefix("  next: ")

    final = next_of()
    assert final.endswith(' && tessr setup converge && tessr mint notes "First"'), final
    assert next_of("--plan") == f"{final} --plan"
    lone = final.replace(" && tessr setup converge", "")
    assert next_of("--provisional") == f"{lone} --provisional"
    world.git(repo, "switch", "-q", "-c", "work")
    started = world.tessr(repo, "draft", "start", env=shim(tmp_path))
    assert started.code == 0, shown(started)
    drafting = next_of()
    assert "tessr setup converge" not in drafting and drafting.removesuffix(" --provisional").endswith('tessr mint notes "First"'), drafting


def test_the_next_of_a_declared_registry_stops_at_the_convergence_with_no_terminal(world, tmp_path):
    # refs: AC-414, AC-draft-ac9003-1
    repo = project(world, tmp_path, True)
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + NOTES)
    line = world.tessr(repo, "mint", "notes", "First").err.splitlines()[-1].removeprefix("  next: ")
    command_shim(tmp_path / "nobody", "tessr",
                 "import runpy\nrunpy.run_module('tessr', run_name='__main__', alter_sys=True)\n")
    ran = run_bounded(["sh", "-c", line], cwd=repo, capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL,
                      env={**world.env, "PATH": path_first(tmp_path / "nobody", world.env["PATH"])})
    assert ran.returncode == 1 and ran.stderr.count("error[") == 1 and "error[E-ALLOC-ABSENT]" in ran.stderr, \
        f"{line}\n{ran.stdout}{ran.stderr}"
    assert "[registries.notes]" in world.git(repo, "show", f"origin/main:{CONFIG}"), "the landing ran"
    assert "refs/tessera/alloc/notes" not in world.git(repo, "ls-remote", "origin"), "and nothing was started"
    assert not list((repo / "docs/notes").iterdir())


def test_ac418_mints_help_says_its_operand_is_a_registrys_key_or_the_global_registrys(world: World,
                                                                                      tmp_path: Path) -> None:
    """AC-418: `tessr mint -h` describes its operand `registry` as `a registry's key, or the global registry's key to
    declare a name; tessr status lists both`, whatever the line it wraps at."""
    helped = world.tessr(tmp_path, "mint", "-h")
    lines = helped.out.splitlines()
    at = next(index for index, line in enumerate(lines) if line.startswith("  registry "))
    described = " ".join([lines[at].removeprefix("  registry").strip(),
                          *(line.strip() for line in lines[at + 1:] if line.startswith(" " * 6) and line.strip())][:2])
    assert described == "a registry's key, or the global registry's key to declare a name; tessr status lists both", \
        shown(helped)


def test_ac418_every_line_that_names_the_global_registry_writes_its_key(world: World, tmp_path: Path) -> None:
    """AC-418: with the global registry `lexicon` titled `Names`, no line of `tessr status`, `tessr status lexicon` or
    of a refusal that names the global registry writes `Names` without `lexicon` on the same line."""
    repo = project(world, tmp_path, True, GLOBAL, {"docs/lexicon.md": "| Name | Aliases | Meaning |\n|---|---|---|\n"})
    outputs = [world.tessr(repo, "status"), world.tessr(repo, "status", "lexicon"),
               world.tessr(repo, "brief", "Widget")]
    assert outputs[2].code == 1 and "lexicon" in outputs[2].err, shown(outputs[2])
    for result in outputs:
        for line in (result.out + result.err).splitlines():
            assert "Names" not in line or "lexicon" in line, f"{line!r}\n{shown(result)}"
    assert any("lexicon" in line for line in outputs[0].out.splitlines()), shown(outputs[0])


def test_ac420_check_names_the_arms_it_skips_by_label_and_word(world: World, tmp_path: Path) -> None:
    """AC-420: a `tessr check` whose configuration cannot be read prints `not run: C2 entries, C3 unregistered, C4
    citations, C5 links, C6 shapes`, then its reason in parentheses."""
    repo = project(world, tmp_path, False, hooked=False)
    world.git(repo, "checkout", "-q", "-b", "broken")
    write_lf(repo / CONFIG, "schema = 15\n[project\n")
    broken = world.commit_all(repo, "a configuration syntax error")
    checked = world.tessr(repo, "check", "--tree", broken)
    assert checked.out.splitlines()[1] == ("not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes "
                                           "(the configuration cannot be read, or a ledger is absent)"), shown(checked)


def test_ac420_reset_writes_each_witness_by_label_and_words(world: World, tmp_path: Path) -> None:
    """AC-420: `tessr ledger reset <key> --plan` writes each witness as its label and its words."""
    repo = project(world, tmp_path, False)
    planned = world.tessr(repo, "ledger", "reset", "adr", "--plan")
    lines = planned.out.splitlines()
    at = lines.index("witnesses:")
    labels = [line.split(":", 1)[0].strip() for line in lines[at + 1:at + 6]]
    assert labels == ["W1 histories", "W2 high-water mark", "W3 reset refs", "W4 branch tips", "W5 --floor"], \
        shown(planned)


NO_LONGER_DECLARED = ("recovery/purge.py", "registries/converge.py", "citations/check.py", "citations/resolution.py",
                      "registries/agents.py")
"""The modules that word a registry no longer declared (ADR-32.2.8): `ledger purge`, `setup converge` and `status`'s
undeclared ledgers, the choices `check` and `resolve` offer for a former registry's token, the block `tessr setup
agents` writes. None of them withdraws an Entry, the one thing `withdrawn` names."""


def test_ac420_ledger_purge_calls_no_registry_withdrawn(world: World, tmp_path: Path) -> None:
    """AC-420: no message of `tessr ledger purge`, `setup converge`, `check`'s or `resolve`'s former-registry choices
    or the agents block writes `withdrawn`: no string of their modules nor of the purge's help does; a registry
    removed from the configuration is `no longer declared`."""
    for module in NO_LONGER_DECLARED:
        path = REPO / "src/tessr" / module
        strings = [node for node in ast.walk(ast.parse(path.read_text("utf-8")))
                   if isinstance(node, ast.Constant) and isinstance(node.value, str) and "withdraw" in node.value.lower()]
        assert strings == [], [f"{module}:{node.lineno}: {node.value[:80]!r}" for node in strings]
    helped = world.tessr(tmp_path, "ledger", "purge", "-h")
    assert "withdraw" not in helped.out.lower() and "no longer declared" in helped.out, shown(helped)
    repo = project(world, tmp_path, False)
    declared = world.tessr(repo, "ledger", "purge", "adr", "--plan")
    assert declared.code == 1 and "no longer declared" in declared.err and "withdraw" not in declared.err.lower(), \
        shown(declared)
