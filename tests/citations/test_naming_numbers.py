"""AC-432 and AC-433 (ADR-23.2.10, RUL-172): a declared name is cited by its name, never by its number. A Citation of
the Global registry's prefix, or a former one, outside markdown code is refused `E-CITE-NAME-NUMBER` in every tree,
its `next:` the name to write in its place, and `tessr fix` writes none of them; what a person reads, the hint, `brief`
and the language server, names a global entry by its name, while JSON keeps its `address`.

**The names fixture**: a clone of a bare `origin`, set up by `tessr init --defaults --preset decisions`, declaring the
Global registry `names` (prefix `NAME`, `docs/names.md`, rows `Name` and `Aliases`), whose Ledger binds `NAME-1`
"Ledger", `NAME-2` "Engine", retired with `NAME-3` "Engine room" as its successor, and `NAME-4` "Cache", retired with
none; `ADR-1` minted. Its hooks are `tessr init`'s, its commits made through them with this checkout's `tessr`
(`shim`). The tokens are built from `PREFIX` so that this file cites nothing."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from support.check import shim
from support.hint import hook_answer
from support.lsp import Session
from support.world import World, run_bounded, write_lf
from tessr.citations.brief import row_meaning
from tessr.registries.names import DeclaredName, DeclaringRow

PREFIX = "NA" + "ME"
CONFIG = ".tessera/registries.toml"
GLOBAL = f"""
[global]
key = "names"
files = ["docs/names.md"]
prefix = "{PREFIX}"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
FIRST = "ADR-1"
ADR_FILE = f"docs/adr/{FIRST}.md"
TOKENS = [f"{PREFIX}-1", f"{PREFIX}-1.x", f"{PREFIX}-2", f"{PREFIX}-4", f"{PREFIX}-9"]
BODY = (f"Prose: {', '.join(TOKENS)}; quoted `{PREFIX}-1`.\n\n```\n{PREFIX}-1\n```\n")
NEXTS = ["write the name Ledger in its place"] * 2 + ["write the name Engine room in its place"] + \
    ["write the words you mean: a name is never cited by a number"] * 2


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def git(world: World, repo: Path, tmp_path: Path, *argv: str):
    return run_bounded(["git", *argv], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def tessr(world: World, repo: Path, tmp_path: Path, *argv: str):
    done = world.tessr(repo, *argv, env=shim(tmp_path))
    assert done.code == 0, f"tessr {' '.join(argv)}: {shown(done)}"
    return done


def commit(world: World, repo: Path, tmp_path: Path, message: str) -> None:
    world.git(repo, "add", "-A")
    done = git(world, repo, tmp_path, "commit", "-q", "-m", message)
    assert done.returncode == 0, done.stdout + done.stderr
    world.git(repo, "push", "-q", "origin", "main")


def names_fixture(world: World, tmp_path: Path) -> Path:
    """The names fixture, its working tree clean."""
    remote = world.bare("names.git")
    seed = world.repo("names-seed")
    write_lf(seed / "README.md", "# Names\n")
    world.commit_all(seed, "a first commit")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    repo = world.clone(remote, "names")
    tessr(world, repo, tmp_path, "init", "--defaults", "--preset", "decisions")
    (repo / "docs").mkdir(exist_ok=True)
    write_lf(repo / "docs/names.md", "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n")
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + GLOBAL)
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "Declare Tessera registries")
    world.git(repo, "push", "-q", "origin", "main")
    tessr(world, repo, tmp_path, "init")
    for name in ("Ledger", "Engine", "Engine room", "Cache"):
        tessr(world, repo, tmp_path, "mint", "names", name)
    tessr(world, repo, tmp_path, "mint", "adr", "First")
    write_lf(repo / ADR_FILE, "# First\n\nThe first decision.\n")
    commit(world, repo, tmp_path, "Names and a decision")
    tessr(world, repo, tmp_path, "retire", "--now", f"{PREFIX}-2", "--by", f"{PREFIX}-3")
    tessr(world, repo, tmp_path, "retire", "--now", f"{PREFIX}-4", "--force")
    assert world.git(repo, "status", "--porcelain") == "", "a retirement wrote a file"
    return repo


def written(world: World, tmp_path: Path) -> Path:
    """The names fixture with `ADR-1`'s file and `src/x.py` writing the tokens, a code span and a fenced block."""
    repo = names_fixture(world, tmp_path)
    write_lf(repo / ADR_FILE, "# First\n\n" + BODY)
    (repo / "src").mkdir()
    write_lf(repo / "src/x.py", "".join(f"# {token}\n" for token in TOKENS))
    world.git(repo, "add", "src/x.py")
    return repo


def refusals(text: str) -> list[tuple[str, str, str]]:
    """Each `E-CITE-NAME-NUMBER` of a text output: its location, the token it found, and its `next:`."""
    lines = text.splitlines()
    out = []
    for at, line in enumerate(lines):
        if line.startswith("tessr: error[E-CITE-NAME-NUMBER]: "):
            location = line.removeprefix("tessr: error[E-CITE-NAME-NUMBER]: ").split(": ", 1)[0]
            found = line.rsplit("found ", 1)[1].rstrip(".")
            out.append((location, found, lines[at + 1].removeprefix("  next: ")))
    return out


def expected(path: str, line: int, columns: list[int]) -> list[tuple[str, str, str]]:
    return [(f"{path}:{line}:{column}", token, next_line) for column, token, next_line in zip(columns, TOKENS, NEXTS)]


def columns(text: str) -> list[int]:
    found, at = [], 0
    for token in TOKENS:
        at = text.index(token, at)
        found.append(at + 1)
        at += len(token)
    return found


WANTED = expected(ADR_FILE, 3, columns(BODY.splitlines()[0])) + \
    [(f"src/x.py:{line}:3", token, next_line) for line, (token, next_line) in enumerate(zip(TOKENS, NEXTS), start=1)]


# -- AC-432 ---------------------------------------------------------------------------------------------------------------

def test_ac432_every_tree_refuses_each_number_outside_markdown_code_naming_the_name(world, tmp_path):
    repo = written(world, tmp_path)
    worktree = world.tessr(repo, "check")
    assert worktree.code == 1 and sorted(refusals(worktree.err)) == sorted(WANTED), shown(worktree)
    world.git(repo, "add", "-A")
    staged = world.tessr(repo, "check", "--tree", "staged")
    assert staged.code == 1 and sorted(refusals(staged.err)) == sorted(WANTED), shown(staged)
    hooked = git(world, repo, tmp_path, "commit", "-m", "Numbers")
    assert hooked.returncode == 1 and sorted(refusals(hooked.stdout + hooked.stderr)) == sorted(WANTED), \
        hooked.stdout + hooked.stderr
    answer = world.tessr(repo, "check", "--json").json()
    assert "errors" in answer, f"check --json answered no findings: {answer}"
    at_tokens = {item[0] for item in WANTED}
    assert sorted(error["code"] for error in answer["errors"] if error["location"] in at_tokens) == \
        ["E-CITE-NAME-NUMBER"] * len(WANTED), answer["errors"]


def test_ac432_fix_plans_and_writes_none_of_them(world, tmp_path):
    repo = written(world, tmp_path)
    before = {path: (repo / path).read_bytes() for path in (ADR_FILE, "src/x.py")}
    plan = world.tessr(repo, "fix", "--plan", "--json")
    rewrites = plan.json()["fix_plan"]["rewrites"]
    assert not [item for item in rewrites if item.get("code") == "E-CITE-NAME-NUMBER" and item.get("planned")], rewrites
    world.tessr(repo, "fix")
    assert {path: (repo / path).read_bytes() for path in before} == before, "fix wrote a name's number"


def test_ac432_history_lists_them_and_a_file_read_whole_still_refuses(world, tmp_path):
    repo = names_fixture(world, tmp_path)
    text = (repo / CONFIG).read_text("utf-8")
    write_lf(repo / CONFIG, text + f'\n[citations]\nhistory = ["{ADR_FILE}"]\n')
    commit(world, repo, tmp_path, "ADR-1's file is history")
    write_lf(repo / ADR_FILE, "# First\n\n" + BODY)
    (repo / "src").mkdir()
    write_lf(repo / "src/x.py", "".join(f"# {token}\n" for token in TOKENS))
    world.git(repo, "add", "src/x.py")
    checked = world.tessr(repo, "check", "--json")
    answer = checked.json()
    assert "history" in answer, checked.out
    recorded = [item for item in answer["history"] if item.get("code") == "E-CITE-NAME-NUMBER"]
    assert len(recorded) == len(TOKENS), answer["history"]
    located = sorted(error["location"] for error in answer["errors"] if error["code"] == "E-CITE-NAME-NUMBER")
    assert located == sorted(location for location, _, _ in WANTED if location.startswith("src/x.py")), located


def test_ac432_a_former_prefix_is_refused_as_the_declared_one_never_stale(world, tmp_path):
    repo = names_fixture(world, tmp_path)
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8").replace(f'prefix = "{PREFIX}"', 'prefix = "TERM"'))
    commit(world, repo, tmp_path, "The prefix TERM")
    write_lf(repo / ADR_FILE, f"# First\n\nThen {PREFIX}-1.\n")
    checked = world.tessr(repo, "check")
    assert refusals(checked.err) == [(f"{ADR_FILE}:3:6", f"{PREFIX}-1", NEXTS[0])], shown(checked)
    assert "E-CITE-STALE" not in checked.err, shown(checked)
    planned = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    assert (planned["planned"], planned["diff"]) == (0, ""), planned
    before = (repo / ADR_FILE).read_bytes()
    synced = world.tessr(repo, "sync")
    assert synced.code == 0, shown(synced)
    assert (repo / ADR_FILE).read_bytes() == before, "sync rewrote a name's number into the declared prefix"


# -- AC-433 ---------------------------------------------------------------------------------------------------------------

def named(world: World, tmp_path: Path) -> Path:
    repo = names_fixture(world, tmp_path)
    write_lf(repo / ADR_FILE, "# First\n\nThe Ledger holds it.\n")
    return repo


def test_ac433_the_hint_names_the_name_and_its_json_keeps_the_address(world, tmp_path):
    repo = named(world, tmp_path)
    note = world.tessr(repo, "system", "hint", "how does the ledger work")
    lines = note.out.splitlines()
    assert lines[0].endswith("read one with tessr brief <address or name> before relying on it.") or \
        "read one with tessr brief <address or name>" in lines[0], note.out
    assert '- "Ledger" (name "ledger")' in lines and f"{PREFIX}-" not in note.out, note.out
    answer = world.tessr(repo, "system", "hint", "how does the ledger work", "--json").json()
    assert [item["address"] for item in answer["items"]] == [f"{PREFIX}-1"], answer
    output = hook_answer(world, repo, "how does the ledger work")
    notice = output["systemMessage"]
    context = output["hookSpecificOutput"]["additionalContext"]
    assert f"{PREFIX}-" not in notice + context and '"Ledger" (name "ledger")' in context, output


def test_ac433_brief_names_the_name_and_suggests_it(world, tmp_path):
    repo = named(world, tmp_path)
    by_name = world.tessr(repo, "brief", "Ledger")
    assert "node: Ledger · names (Names) · docs/names.md:5-5 · bound" in by_name.out.splitlines(), shown(by_name)
    cited = world.tessr(repo, "brief", "ADR-1")
    assert "Ledger · names · docs/names.md:5 · bound" in cited.out.splitlines(), shown(cited)
    for result in (by_name, cited):
        assert f"{PREFIX}-1" not in result.out + result.err, shown(result)
    assert world.tessr(repo, "brief", "Ledger", "--json").json()["node"]["address"] == f"{PREFIX}-1"
    assert "global" not in world.tessr(repo, "brief", "ADR-1", "--json").json()
    typo = world.tessr(repo, "brief", "Ledgr")
    assert "  did you mean: tessr brief Ledger" in typo.err.splitlines(), shown(typo)
    assert f"{PREFIX}-1" not in typo.err, shown(typo)


def test_ac433_the_language_server_completes_no_number_and_heads_the_card_with_the_name(world, tmp_path):
    repo = named(world, tmp_path)
    write_lf(repo / "docs/notes.md", f"# Notes\n\nSee {PREFIX}-\n")
    session = Session(world, repo)
    completion = session.request("textDocument/completion", session.at("docs/notes.md", 2, len(f"See {PREFIX}-")))
    items = completion["items"] if isinstance(completion, dict) else (completion or [])
    assert items == [], completion
    hover = session.request("textDocument/hover", session.at(ADR_FILE, 2, len("The Le")))
    assert hover["contents"]["value"].splitlines()[0] == "**Ledger**", hover
    session.close()


def test_ac293_an_ignore_entry_for_a_name_number_is_refused(world, tmp_path):
    """AC-293 (ADR-23.2.10): `E-CITE-NAME-NUMBER` holds no false positive, so `.tessera/ignore.toml` cannot list it."""
    repo = written(world, tmp_path)
    write_lf(repo / ".tessera/ignore.toml", f'schema = 1\n\n[[ignore]]\npath = "{ADR_FILE}"\n'
                                           'code = "E-CITE-NAME-NUMBER"\nreason = "kept"\n')
    checked = world.tessr(repo, "check", "--json")
    refused = [error for error in checked.json()["errors"] if error["code"] == "E-IGNORE-CODE"]
    assert checked.code == 1 and [error["location"] for error in refused] == [".tessera/ignore.toml#ignore[0].code"], \
        checked.out


def test_ac433_a_number_written_in_a_document_is_none_of_its_cites(world, tmp_path):
    """A name's number cites nothing (ADR-23.2.10): the brief of a document that writes one lists no global entry
    under cites, by that number."""
    repo = written(world, tmp_path)
    answer = world.tessr(repo, "brief", "ADR-1", "--json").json()
    assert [cited["address"] for cited in answer["cites"] if cited["address"].startswith(PREFIX)] == [], \
        answer["cites"]


def test_the_hover_on_a_declared_name_shows_its_meaning_under_its_header_line(world, tmp_path):
    """A name's card (UG-5.1) shows the meaning its row writes, under the same header line as before, as `tessr
    explain` prints a meaning: each markdown link written as its text. A row that writes no meaning adds nothing, and a
    retired name's card shows no meaning."""
    repo = named(world, tmp_path)
    names = repo / "docs/names.md"
    lines = names.read_text("utf-8").splitlines()
    (at,) = [index for index, line in enumerate(lines) if line.startswith("| Ledger |")]
    (cache,) = [index for index, line in enumerate(lines) if line.startswith("| Cache |")]
    lines[at] = ("| Ledger | | The Ledger records every number granted, as "
                 "[the guide says](../README.md#names). It is never rewritten. |")
    lines[cache] = "| Cache | | What a retired name meant, which its card no longer shows. |"
    write_lf(names, "\n".join(lines) + "\n")
    commit(world, repo, tmp_path, "The Ledger's meaning")
    write_lf(repo / ADR_FILE, "# First\n\nThe Ledger holds it, beside the Engine room.\n\nThe Cache.\n")
    session = Session(world, repo)
    card = session.request("textDocument/hover", session.at(ADR_FILE, 2, len("The Le")))["contents"]["value"]
    assert card.splitlines() == [
        "**Ledger**", "", f"`names` (Names) · docs/names.md:{at + 1} · bound", "",
        "The Ledger records every number granted, as the guide says. It is never rewritten."], card
    bare = session.request("textDocument/hover", session.at(ADR_FILE, 2, len("The Ledger holds it, beside the Engine ro")))
    shown = bare["contents"]["value"].splitlines()
    assert (shown[0], shown[1], shown[2].split(" · ")[0], len(shown)) == ("**Engine room**", "", "`names` (Names)", 3), \
        bare
    retired = session.request("textDocument/hover", session.at(ADR_FILE, 4, len("The Ca")))
    assert retired is not None and "retired" in retired["contents"]["value"] \
        and "What a retired name meant" not in retired["contents"]["value"], retired
    session.close()


def test_a_declaring_row_s_meaning_is_a_registry_s_description_or_its_table_row_s_other_cells():
    """What a name's card shows (`brief.row_meaning`), read from its row alone: a registry's entry (ADR-23.2.6) means
    its `description`, never the text of the table that declares it; a table row means its cells other than its names
    and aliases cells, joined by one space."""
    text = "| Ledger | Book | The record | of numbers. |"
    cells = ((2, 8), (11, 15))
    table = DeclaringRow("docs/names.md", 5, (DeclaredName("Ledger", True, "docs/names.md", 5, 2, 8),), cells, 3, text)
    registry = replace(table, registry="adr", meaning=(4, 4, "Every decision, one file each."))
    assert (row_meaning(table), row_meaning(registry)) == ("The record of numbers.", "Every decision, one file each.")
