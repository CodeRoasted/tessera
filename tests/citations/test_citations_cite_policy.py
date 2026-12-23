"""AC-466 (ADR-7.2, ADR-2.2, ADR-26.2.21; RUL-182.2, RUL-183.1): under the cite policy `relaxed`, the default, a Citation
reads the number after its prefix whatever its leading zeros, in every reader; `strict` keeps `E-CITE-PADDED` and
`E-CITE-WIDTH`; `init` drafts `strict` where the tree holds another numbering of a prefix.

Placement: the verdicts of `check`, `brief`, `resolve`, `fix`, the language server, the MCP door and `mint` on one local
fixture, then `init` on a clone of a scratch remote. The fixture's Registry is the criterion's `adr` with the prefix
`DEC`, since this file is in this repository's citation scope, which declares `ADR`; `init` reads the prefix `ADR` from
the folder it recognises, so its fixture spells its tokens with the prefix built apart (`P`). Determinism: every file
and every number is fixed."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from support.lsp import Session, uri_path
from support.mcp import Mcp, declare_mcp
from support.world import FORMS_REGISTRIES, local_repo_with, padded_storage, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "policy"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "DEC-{n:03}-{title}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "

[[registries.adr.document.labels]]
on = "heading"
shape = "token"
syntax = "[{label}] "
"""
STRICT = REGISTRIES.replace('counter_start = 1\n', 'counter_start = 1\ncite_policy = "strict"\n', 1)
NOTES = "# Notes\n\nDEC-5, DEC-05, DEC-005, DEC-0005, DEC-005.2 and DEC-005.decision.\n"
"""`docs/notes.md`: the six tokens of the criterion, on line 3."""
TOKENS = [("DEC-5", 0), ("DEC-05", 7), ("DEC-005", 15), ("DEC-0005", 24), ("DEC-005.2", 34), ("DEC-005.decision", 48)]
"""Each token of `NOTES` as written, with its column on line 3."""


def files() -> dict[str, str]:
    held = {f"docs/adr/DEC-{number:03}-r{number}.md": f"# DEC-{number} — R{number}\n" for number in range(1, 12)}
    held["docs/adr/DEC-005-five.md"] = held.pop("docs/adr/DEC-005-r5.md").replace(
        "# DEC-5 — R5\n", "# DEC-5 — Five\n\n## 1 Context\n\nC.\n\n## 2 Decision\n\nD.\n\n## [decision] Record\n\nR.\n")
    held.pop("docs/adr/DEC-007-r7.md")
    held["docs/adr/DEC-012-twelve.md"] = "# DEC-12 — Twelve\n"
    return {**held, "docs/notes.md": NOTES}


def fixture(world, registries: str = REGISTRIES, name: str = "repo") -> Path:
    """AC-466's fixture: `adr` holding `DEC-5`, its section `2` and its label `decision`, `DEC-12`, and every number
    up to 12 but 7, which is retired; `docs/notes.md` writing the six tokens."""
    repo = local_repo_with(world, files(), registries, name)
    write_lf(repo / "docs/adr/DEC-007-r7.md", "# DEC-7 — R7\n")
    world.commit_all(repo, "seven")
    adopted = world.tessr(repo, "adopt", "docs/adr/DEC-007-r7.md")
    assert adopted.code == 0, adopted.out + adopted.err
    retired = world.tessr(repo, "retire", "--now", "DEC-7", "--force")
    assert retired.code == 0, retired.out + retired.err
    (repo / "docs/adr/DEC-007-r7.md").unlink()
    world.commit_all(repo, "seven retired")
    return repo


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def codes(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


def test_ac466_a_padded_id_cites_its_entry_in_check_brief_and_resolve(world):
    repo = fixture(world)
    checked = world.tessr(repo, "check")
    assert (checked.code, "E-CITE-PADDED" in checked.err, "E-CITE-WIDTH" in checked.err) == (0, False, False), \
        shown(checked)
    cited = {group["address"]: [(item["path"], item["line"]) for item in group["citers"]]
             for group in world.tessr(repo, "brief", "DEC-5", "--json").json()["cited_by"]}
    assert cited == {"DEC-5": [("docs/notes.md", 3)], "DEC-5.2": [("docs/notes.md", 3)],
                     "DEC-5.decision": [("docs/notes.md", 3)]}, cited
    for argument, address in (("DEC-005", "DEC-5"), ("DEC-0005", "DEC-5"), ("DEC-005.2", "DEC-5.2"),
                              ("DEC-05.decision", "DEC-5.decision")):
        resolved = world.tessr(repo, "resolve", argument, "--json")
        assert (resolved.code, resolved.json()["address"]) == (0, address), shown(resolved)
    briefed = world.tessr(repo, "brief", "DEC-005", "--json")
    assert (briefed.code, briefed.json()["node"]["address"]) == (0, "DEC-5"), shown(briefed)


def test_ac466_the_language_server_and_the_mcp_door_read_a_padded_id(world):
    repo = fixture(world)
    session = Session(world, repo)
    try:
        _read_padded(session, repo)
    finally:
        session.close()
    declare_mcp(world, repo)
    door = Mcp(world, repo)
    try:
        assert door.data("resolve", {"address": "DEC-005.2"})["address"] == "DEC-5.2"
        assert door.data("brief", {"address": "DEC-005"})["node"]["address"] == "DEC-5"
    finally:
        assert door.close() == 0


def _read_padded(session: Session, repo: Path) -> None:
    uri = session.open("docs/notes.md", NOTES + "\nDEC-99 was never granted.\n")
    published = session.diagnostics(uri)
    assert [(found["code"], found["range"]["start"]["line"]) for found in published] == [("E-CITE-UNKNOWN", 4)], \
        "the padded tokens publish no diagnostic, beside the one an unknown id gives"
    definition = session.request("textDocument/definition", session.at("docs/notes.md", 2, 7))
    assert uri_path(definition["uri"]).relative_to(repo).as_posix() == "docs/adr/DEC-005-five.md", definition
    references = session.request("textDocument/references", {**session.at("docs/notes.md", 2, 0),
                                                              "context": {"includeDeclaration": False}})
    spans = [(ref["range"]["start"]["character"], ref["range"]["end"]["character"]) for ref in references]
    assert spans == [(column, column + len(token)) for token, column in TOKENS], references


def test_ac466_findings_name_the_token_as_written_and_segments_read_as_written(world):
    repo = fixture(world)
    write_lf(repo / "docs/more.md", "DEC-007 then DEC-000 then DEC-5.02 then DEC-012.md then DEC-012-use-x.md.\n")
    world.commit_all(repo, "more")
    checked = world.tessr(repo, "check", "--json")
    assert codes(checked) == [("E-CITE-SECTION", "docs/more.md:1:27"), ("E-CITE-SECTION", "docs/more.md:1:41")], \
        shown(checked)
    retired = world.tessr(repo, "brief", "DEC-007", "--json")
    assert (retired.code, retired.json()["node"]["address"]) == (0, "DEC-7"), shown(retired)
    write_lf(repo / "docs/more.md", "DEC-013 is cited.\n")
    world.commit_all(repo, "unknown")
    unknown = world.tessr(repo, "check", "--json").json()["errors"]
    assert [(error["code"], error["found"]) for error in unknown] == [("E-CITE-UNKNOWN", "DEC-13")], unknown
    assert unknown[0]["message"].startswith("DEC-013 reads as DEC-13: "), unknown


def test_ac466_fix_keeps_the_digits_as_written(world):
    repo = fixture(world)
    planned = world.tessr(repo, "fix", "--plan", "--json")
    assert (planned.code, planned.json()["fix_plan"]["rewrites"]) == (0, []), shown(planned)
    write_lf(repo / "docs/adr/DEC-005-five.md", (repo / "docs/adr/DEC-005-five.md").read_text("utf-8").replace(
        "## 2 Decision\n\nD.\n", "## 3 Decided\n\nDone otherwise.\n"))
    world.commit_all(repo, "section 2 becomes 3")
    renumbered = world.tessr(repo, "fix", "renumber", "DEC-5.2=DEC-5.3")
    assert renumbered.code == 0, shown(renumbered)
    assert "DEC-005.3 and DEC-005.decision" in (repo / "docs/notes.md").read_text("utf-8")


def test_ac466_strict_keeps_today_s_verdicts(world):
    repo = fixture(world, STRICT)
    checked = world.tessr(repo, "check", "--json")
    assert codes(checked) == [("E-CITE-WIDTH", "docs/notes.md:3:8"), ("E-CITE-PADDED", "docs/notes.md:3:16"),
                              ("E-CITE-WIDTH", "docs/notes.md:3:25"), ("E-CITE-PADDED", "docs/notes.md:3:35"),
                              ("E-CITE-PADDED", "docs/notes.md:3:49")], shown(checked)
    assert checked.json()["errors"][1]["next"] == "tessr fix"
    briefed = world.tessr(repo, "brief", "DEC-005")
    assert briefed.code == 1 and briefed.err.startswith("tessr: error[E-RESOLVE-ADDRESS]: DEC-005: "), shown(briefed)


def test_ac466_an_unknown_policy_is_refused_and_global_takes_one(world):
    repo = world.repo("loose")
    world.write_config(repo, REGISTRIES.replace('counter_start = 1\n', 'counter_start = 1\ncite_policy = "loose"\n', 1),
                       remote="")
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    errors = refused.json()["error"]
    assert [(error["code"], error["location"]) for error in errors] == [
        ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.adr.cite_policy")], errors
    named = world.repo("named")
    world.write_config(named, REGISTRIES + GLOBAL.replace("[global]\n", '[global]\ncite_policy = "strict"\n'), remote="")
    accepted = world.tessr(named, "setup", "validate", "--worktree")
    assert accepted.code == 0, shown(accepted)


GLOBAL = """
[global]
files = ["docs/names.md"]
prefix = "WORD"

[global.rows]
on = "table"
column = "Name"
"""


def test_ac466_a_padded_number_of_the_global_registry_reads_as_its_number(world):
    repo = local_repo_with(world, {**files(), "docs/names.md": "| Name |\n|---|\n| Ledger |\n",
                                   "docs/words.md": "WORD-001 and WORD-1.\n"}, REGISTRIES + GLOBAL)
    checked = world.tessr(repo, "check", "--json")
    found = [(error["code"], error["location"]) for error in checked.json()["errors"]
             if error["location"].startswith("docs/words.md")]
    assert found == [("E-CITE-NAME-NUMBER", "docs/words.md:1:1"), ("E-CITE-NAME-NUMBER", "docs/words.md:1:14")], \
        shown(checked)


MINT = """\
schema = 15

[project]
name = "first"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}.md"
"""


def test_ac466_a_relaxed_padded_id_is_no_numbering_evidence(world):
    for registries, granted in ((MINT, True), (MINT.replace('counter_start = 1\n',
                                                            'counter_start = 1\ncite_policy = "strict"\n'), False)):
        clone = local_repo_with(world, {"README.md": "# Acme\n\nDecided in DEC-005.\n"}, registries,
                                f"mint-{granted}")
        minted = world.tessr(clone, "mint", "adr", "Use Postgres")
        if granted:
            assert (minted.code, minted.out) == (0, "DEC-1\tdocs/adr/DEC-1.md\n"), shown(minted)
        else:
            assert minted.code == 1 and "error[E-MINT-NUMBERING]" in minted.err, shown(minted)


P = "A" + "DR"
"""The prefix `init` drafts for `docs/adr`, built apart so that no token of this file reads as one of this
repository's own."""
STRICT_LINE = (f'drafted cite_policy = "strict" for adr: the tree holds another numbering of {P} (docs/history/adr-v1 '
               f"…), so a padded id is refused, never read as {P}'s; set cite_policy = \"relaxed\" to read every padding")


def init_clone(world, name: str, held: dict[str, str]) -> Path:
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in held.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    return world.clone(remote, name)


def test_ac466_init_drafts_strict_where_the_tree_holds_another_numbering(world):
    records = {f"docs/adr/{P}-001-a.md": f"# {P}-1 — A\n", f"docs/adr/{P}-002-b.md": f"# {P}-2 — B\n"}
    history = {"docs/history/adr-v1/0001-a.md": f"# {P} 1: A\n", "docs/history/adr-v1/0002-b.md": f"# {P} 2: B\n"}
    clone = init_clone(world, "history", {**records, **history})
    planned = world.tessr(clone, "init", "--plan")
    assert STRICT_LINE.replace("drafted", "would draft", 1) in planned.out.splitlines(), shown(planned)
    drafted = world.tessr(clone, "init", "--defaults")
    assert STRICT_LINE in drafted.out.splitlines(), shown(drafted)
    written = tomllib.loads((clone / ".tessera/registries.toml").read_text("utf-8"))
    assert written["registries"]["adr"]["cite_policy"] == "strict", written
    alone = init_clone(world, "alone", {**records, "README.md": f"# Acme\n\nSee {P}-05.\n"})
    answer = world.tessr(alone, "init", "--defaults", "--json")
    assert answer.code == 0, shown(answer)
    draft = next(step["answer"] for step in answer.json()["steps"] if step["step"] == "draft")
    assert all("cite_policy" not in proposal for proposal in draft["proposals"]), json.dumps(draft["proposals"])
    assert "cite_policy" not in tomllib.loads((alone / ".tessera/registries.toml").read_text("utf-8"))[
        "registries"]["adr"]


def test_fix_rewrites_a_padded_id_in_a_file_that_is_not_utf_8(world):
    # refs: ADR-26.2.24.2
    """`check` refuses the padded id in the latin-1 file with `next: tessr fix`, a line that runs as printed."""
    repo = local_repo_with(world, {"docs/dec/DEC-001.md": "# DEC-1 — One\n"},
                           padded_storage(FORMS_REGISTRIES, "docs/dec", 3))
    (repo / "latin.md").write_bytes(b"caf\xe9: see DEC-001.\n")
    world.git(repo, "add", "latin.md")
    refused = world.tessr(repo, "check")
    assert "error[E-CITE-PADDED]: latin.md:1:11" in refused.err and "next: tessr fix\n" in refused.err, refused.err
    fixed = world.tessr(repo, "fix")
    assert (repo / "latin.md").read_bytes() == b"caf\xe9: see DEC-1.\n", f"exit {fixed.code}: {fixed.err[-200:]}"


def test_the_plan_of_a_fix_over_a_file_that_is_not_utf_8_shows_its_change_and_writes_nothing(world):
    # refs: ADR-26.2.24.2
    repo = local_repo_with(world, {"docs/dec/DEC-001.md": "# DEC-1 — One\n"},
                           padded_storage(FORMS_REGISTRIES, "docs/dec", 3))
    (repo / "latin.md").write_bytes(b"caf\xe9: see DEC-001.\n")
    world.git(repo, "add", "latin.md")
    planned = world.tessr(repo, "fix", "--plan")
    assert "-caf\ufffd: see DEC-001.\n+caf\ufffd: see DEC-1.\n" in planned.out, planned.out + planned.err
    assert (repo / "latin.md").read_bytes() == b"caf\xe9: see DEC-001.\n"
