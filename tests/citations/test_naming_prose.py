"""AC-252: a declared name written in markdown prose cites its entry, a whole word, in its declared case, the longest
name first (UG-12.3, ADR-23.2.3, ADR-23.2.8); the global registry's own addresses are citable, so a name and its
address give one answer for one entry (ADR-23.2.1); `tessr status` serves the global registry; and, the global registry
declaring no cite-from policy, a name and its address cite from every place (ADR-23.2.2).

Every clause runs the CLI against the names fixture of AC-252 (`support.names`, "Ledger" is `GLOBAL-2`). A citation is
read where the criterion reads it: a line `tessr brief "<name>" --json` lists under *cited by*, by name with its span.
*No citation* is read over every entry: the briefs of all nine names together list no other name citer, so a line
that cited a wrong entry, or an entry the criterion does not name, fails as surely as a missing one."""

from __future__ import annotations

import json

from support.names import ENTRIES, GLOBAL_REGISTRIES, NAMES_REGISTRIES, NUMBER, findings, names_fixture, refusal
from support.world import write_lf

A = "docs/a.md"
NAMES = "docs/names.md"
LEDGER = f"GLOBAL-{NUMBER['Ledger']}"
HAND = 14
"""The line of a row appended by hand to the fixture's declaring table."""

PARAGRAPHS: tuple[tuple[str, tuple[tuple[str, int, str], ...]], ...] = (
    ("The Ledger records it.", (("Ledger", 0, "Ledger"),)),
    ("the ledger records it", ()),
    ("LEDGER", ()),
    ("Ledgers", ()),
    ("LedgerX", ()),
    ("Ledger_x", ()),
    ("éLedger", ()),
    ("ubCode's", (("ubCode", 0, "ubCode"),)),
    ("ubCode’s", (("ubCode", 0, "ubCode"),)),
    ("ubCode-based", (("ubCode", 0, "ubCode"),)),
    ("see the Ledger.", (("Ledger", 0, "Ledger"),)),
    ("Node.js runs it", (("Node.js", 0, "Node.js"),)),
    ("a File registry holds rows", (("File registry", 0, "File registry"),)),
    ("the Knowledge base", (("Knowledge base", 0, "Knowledge base"),)),
    ("Acceptance\ncriteria are listed", (("Acceptance criteria", 0, "Acceptance\ncriteria"),)),
    ("Acceptance\n\ncriteria are listed", ()),
    ("## Acceptance\ncriteria are listed", ()),
    ("**Acceptance criteria**", (("Acceptance criteria", 0, "Acceptance criteria"),)),
    ("**Acceptance** criteria", ()),
    ("## Ledger", (("Ledger", 0, "Ledger"),)),
    ("| Ledger |\n|---|", (("Ledger", 0, "Ledger"),)),
    ("[Ledger](b.md)", (("Ledger", 0, "Ledger"),)),
    ("AC holds it", (("Acceptance criteria", 0, "AC"),)),
)
"""Each line of the criterion, alone in a paragraph, with the citations it gives: (the entry's primary name, the line
within the paragraph, the span written). The split across a heading's end is the blank line's twin: a block boundary
ends the run a line ending may continue (N6)."""


def written(paragraphs) -> tuple[str, dict[str, set[tuple[int, str]]], dict[str, int]]:
    """`docs/a.md` holding each paragraph after a title, the citations it must give by entry, and each paragraph's
    first line."""
    text, line, expected, first = "# A\n", 1, {}, {}
    for paragraph, citations in paragraphs:
        line += 2
        first[paragraph] = line
        text += "\n" + paragraph + "\n"
        for name, offset, span in citations:
            expected.setdefault(name, set()).add((line + offset, span))
        line += paragraph.count("\n")
    return text, expected, first


def name_citers(answer: dict) -> set[tuple[str, int, str]]:
    """The (path, line, span) of every citer `brief --json` lists by name."""
    return {(citer["path"], citer["line"], citer["span"]) for group in answer["cited_by"] for citer in group["citers"]
            if citer["kind"] == "name"}


def address_citers(answer: dict) -> set[tuple[str, int]]:
    return {(citer["path"], citer["line"]) for group in answer["cited_by"] for citer in group["citers"]
            if citer["kind"] == "address"}


def brief(world, repo, argument: str) -> dict:
    answer = world.tessr(repo, "brief", argument, "--json")
    assert answer.code == 0, f"brief {argument!r}: {answer.out}{answer.err}"
    return answer.json()


# -- the matcher, read through brief -------------------------------------------------------------------------------

def test_ac252_each_line_cites_exactly_the_entries_the_criterion_names_and_no_other(world):
    repo = names_fixture(world)
    text, expected, _ = written(PARAGRAPHS)
    write_lf(repo / A, text)
    world.commit_all(repo, "the criterion's lines")
    for name, _ in ENTRIES:
        assert name_citers(brief(world, repo, name)) == {(A, line, span) for line, span in expected.get(name, ())}, \
            name


def test_ac252_a_case_variant_is_no_citation_and_its_entry_lists_it(world):
    repo = names_fixture(world)
    text, _, first = written(PARAGRAPHS[:3])
    write_lf(repo / A, text)
    world.commit_all(repo, "the Ledger and its case variants")
    answer = brief(world, repo, "Ledger")
    assert name_citers(answer) == {(A, first["The Ledger records it."], "Ledger")}, answer
    variants = {(item["path"], item["line"]) for item in answer["coverage"]["case_variants"]}
    assert (A, first["the ledger records it"]) in variants, answer["coverage"]


def test_a_line_citing_the_entry_is_a_citer_and_never_also_a_case_variant(world):
    """`The Ledger, which the LEDGER table holds.` cites the entry by its name as written and holds a case variant: it
    is listed under cited by and not among the case variants (UG-4, ADR-10.2); a line holding the variant alone is
    one."""
    repo = names_fixture(world)
    write_lf(repo / A, "# Prose\n\nThe Ledger, which the LEDGER table holds.\n\nThe LEDGER table alone.\n")
    world.commit_all(repo, "a citing line holding a case variant")
    answer = brief(world, repo, "Ledger")
    assert name_citers(answer) == {(A, 3, "Ledger")}, answer["cited_by"]
    variants = {(item["path"], item["line"]) for item in answer["coverage"]["case_variants"]}
    assert (A, 3) not in variants and (A, 5) in variants, answer["coverage"]["case_variants"]


def test_ac252_the_same_briefs_twice_give_byte_identical_output(world):
    repo = names_fixture(world)
    write_lf(repo / A, written(PARAGRAPHS)[0])
    world.commit_all(repo, "the criterion's lines")
    for argv in (("Ledger", "--json"), ("Acceptance criteria", "--json"), ("Ledger",), (LEDGER, "--json")):
        first, second = world.tessr(repo, "brief", *argv), world.tessr(repo, "brief", *argv)
        assert (first.code, first.out, first.err) == (second.code, second.out, second.err), argv


# -- a name the tree declares and no ledger row binds ---------------------------------------------------------------

def test_ac252_an_unbound_declared_name_takes_its_span_and_cites_nothing(world):
    repo = names_fixture(world)
    write_lf(repo / A, "# A\n")
    world.commit_all(repo, "a tracked file, as only a tracked file holds citations")
    with open(repo / NAMES, "a", encoding="utf-8", newline="\n") as handle:
        handle.write("| Knowledge base index |  |  |\n")
    write_lf(repo / A, "# A\n\nthe Knowledge base index\n\nthe Knowledge base\n")
    assert name_citers(brief(world, repo, "Knowledge base")) == {(A, 5, "Knowledge base")}, \
        "the unbound longer name keeps its span from the shorter one (N7)"
    unbound = world.tessr(repo, "brief", "Knowledge base index", "--json")
    assert refusal(unbound)[:2] == (1, "E-ENTRY-UNREGISTERED"), unbound.out
    assert unbound.error()["location"].startswith(f"{NAMES}:{HAND}:"), unbound.out
    checked = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert (checked.code, findings(checked)) == (1, []), checked.out


# -- a name declared on another branch is plain text ----------------------------------------------------------------

def test_a_name_declared_on_a_branch_made_before_its_mint_is_no_citation_there(world):
    repo = names_fixture(world)
    world.git(repo, "branch", "older")
    minted = world.tessr(repo, "mint", "global", "Engine core", "--json")
    assert minted.code == 0, minted.out + minted.err
    world.commit_all(repo, "Engine core")
    write_lf(repo / A, "# A\n\nThe Engine core runs it.\n")
    world.commit_all(repo, "prose naming Engine core")
    assert name_citers(brief(world, repo, "Engine core")) == {(A, 3, "Engine core")}, "where the tree declares it"
    assert name_citers(brief(world, repo, "Engine")) == set(), "the longer name holds the span (N7)"
    world.git(repo, "checkout", "-q", "older")
    write_lf(repo / A, "# A\n\nThe Engine core runs it.\n")
    world.commit_all(repo, "prose naming Engine core, before its mint")
    there = world.tessr(repo, "brief", "Engine core", "--json")
    assert refusal(there)[:2] == (1, "E-BRIEF-TERM"), f"the branch's name set does not hold it (UG-4.1): {there.out}"
    assert name_citers(brief(world, repo, "Engine")) == {(A, 3, "Engine")}, \
        "the shorter name the branch declares cites, as the longer one is plain text there"


# -- the global registry's own addresses ------------------------------------------------------------------------

def test_ac252_a_name_cites_and_its_number_is_refused_citing_nothing(world):
    """AC-252 (ADR-23.2.10): `GLOBAL-<n>` is refused `E-CITE-NAME-NUMBER` and cites nothing; `tessr brief Ledger` and
    `tessr brief GLOBAL-<n>` each list `The Ledger records it.` under cited by, by name, and not the other line; and
    `tessr resolve GLOBAL-<n>` answers `bound`: a command still takes a number as its argument."""
    repo = names_fixture(world)
    write_lf(repo / A, f"# A\n\nThe Ledger records it.\n\n{LEDGER} too.\n")
    world.commit_all(repo, "the Ledger by name and by address")
    by_name, by_address = brief(world, repo, "Ledger"), brief(world, repo, LEDGER)
    for answer in (by_name, by_address):
        assert answer["node"]["address"] == LEDGER, answer["node"]
        assert name_citers(answer) == {(A, 3, "Ledger")}, answer["cited_by"]
        assert address_citers(answer) == set(), answer["cited_by"]
    assert by_name["cited_by"] == by_address["cited_by"], "one entry, one answer"
    resolved = world.tessr(repo, "resolve", LEDGER, "--json")
    assert resolved.code == 0, resolved.out
    assert (resolved.json()["state"], resolved.json()["path"], resolved.json()["lines"]) == ("bound", NAMES, [5, 5]), \
        resolved.out


def test_ac252_an_address_the_global_ledger_never_allocated_is_refused_as_a_name_number(world):
    """AC-252 (ADR-23.2.10): a number the global ledger never allocated, written in prose, is refused
    `E-CITE-NAME-NUMBER`, never `E-CITE-UNKNOWN`, its `next:` the words meant."""
    repo = names_fixture(world)
    write_lf(repo / A, "# A\n\nGLOBAL-99 records it.\n")
    world.commit_all(repo, "a global address never allocated")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, [code for code, _ in findings(checked)]) == (1, ["E-CITE-NAME-NUMBER"]), checked.out
    assert findings(checked)[0][1].startswith(f"{A}:3:"), checked.out
    assert checked.json()["errors"][0]["next"] == "write the words you mean: a name is never cited by a number", \
        checked.out
    assert checked.json()["errors"][0]["message"] == (
        "GLOBAL-99 is a number of the global registry global; a name is cited by writing it, never by its number"), \
        f"a message writes a declared name as a common word (ADR-26.2.24.11): {checked.out}"


def test_ac252_kinds_lists_the_global_registry_after_dec_with_its_id_form_alone(world):
    """`GET /v1/kinds`, the MCP door's `kinds`, lists the global registry after `dec`; `tessr status global` prints
    its row as `kinds` lists it, its id form alone (ADR-26.2.4)."""
    from support.mcp import engine_post

    repo = names_fixture(world)
    status, direct = engine_post(world, repo, "GET", "/v1/kinds", None, door=False)
    assert status == 200, direct
    rows = [(row["registry"], row["prefix"], row["title"], [form["form"] for form in row["forms"]], row.get("global"))
            for row in json.loads(direct)["registries"]]
    assert rows == [("dec", "DEC", "Decisions", ["id", "default"], None), ("global", "GLOBAL", "Names", ["id"], True)], \
        rows
    shown = world.tessr(repo, "status", "global")
    assert shown.code == 0, shown.out
    assert shown.out.splitlines()[0].startswith('global GLOBAL "Names" · durable · global ') \
        and shown.out.splitlines()[0].endswith(" · forms: id"), shown.out


def declaring_lines(repo, names) -> dict[str, int]:
    """Each of `names`' row line in the declaring file, read from the file itself."""
    rows = (repo / NAMES).read_text(encoding="utf-8").splitlines()
    return {name: next(number for number, row in enumerate(rows, start=1) if row.startswith(f"| {name} |"))
            for name in names}


MINTED = ("Counter", "Allocator")
"""The names minted after the fixture's ten entries, so the global registry holds GLOBAL-1 to GLOBAL-12."""


def test_ac252_list_serves_the_global_registry_every_entry_ascending_at_its_declaring_row(world):
    """Ascending order is numeric: GLOBAL-10 to GLOBAL-12 follow GLOBAL-9, where an order by text puts them after
    GLOBAL-1. The registry `dec` is `GLOBAL-1`, located at its `names` line (AC-259)."""
    repo = names_fixture(world)
    for name in MINTED:
        minted = world.tessr(repo, "mint", "global", name, "--json")
        assert minted.code == 0, minted.out + minted.err
    titles = [name for name, _ in sorted(ENTRIES, key=lambda entry: NUMBER[entry[0]])] + list(MINTED)
    line = declaring_lines(repo, titles)
    configuration = (repo / ".tessera/registries.toml").read_text(encoding="utf-8").splitlines()
    names_line = configuration.index('names = ["Decisions"]') + 1
    expected = [{"address": "GLOBAL-1", "title": "Decisions", "state": "bound", "path": ".tessera/registries.toml",
                 "line": names_line, "names": []}]
    expected += [{"address": f"GLOBAL-{number}", "title": name, "state": "bound", "path": NAMES, "line": line[name],
                  "names": []} for number, name in enumerate(titles, start=2)]
    assert len(expected) == 12, "the global registry holds twelve entries"
    listed = world.tessr(repo, "status", "global", "--json")
    assert (listed.code, listed.err) == (0, ""), listed.out + listed.err
    assert (listed.json()["registry"], listed.json()["entries"]) == ("global", expected), listed.out
    shown = world.tessr(repo, "status", "global")
    assert (shown.code, shown.err) == (0, ""), shown.out + shown.err
    assert shown.out.splitlines()[1:len(expected) + 1] == [
        f'{row["address"]} "{row["title"]}" · bound · {row["path"]}:{row["line"]}' for row in expected], shown.out
    assert not shown.out.splitlines()[len(expected) + 1].startswith("GLOBAL-"), shown.out


# -- the global registry declares no cite-from policy -------------------------------------------------------------

def test_ac252_a_name_cites_from_every_place_and_its_number_from_none(world):
    """AC-252: the Global registry declares no Cite-from policy, so a name cites from an Entry of `dec`, from a file no
    Entry holds and from a declaring row's meaning cell; its number, written in each of those places, is refused
    `E-CITE-NAME-NUMBER` (ADR-23.2.10)."""
    repo = names_fixture(world)
    entry = repo / "docs/dec/DEC-1.md"
    write_lf(entry, entry.read_text(encoding="utf-8") + f"\nThe Ledger records it.\n\n{LEDGER} too.\n")
    write_lf(repo / A, f"# A\n\nThe Ledger records it.\n\n{LEDGER} too.\n")
    declaring = (repo / NAMES).read_text(encoding="utf-8")
    assert "| Engine |  |  |\n" in declaring, declaring
    write_lf(repo / NAMES, declaring.replace("| Engine |  |  |\n", f"| Engine |  | The Ledger records it, {LEDGER}. |\n"))
    world.commit_all(repo, "the Ledger in an entry of dec, outside every entry, and in a meaning cell")
    engine = declaring_lines(repo, ["Engine"])["Engine"]
    dec_lines = (repo / "docs/dec/DEC-1.md").read_text(encoding="utf-8").splitlines()
    by_name, by_address = len(dec_lines) - 2, len(dec_lines)
    answer = brief(world, repo, "Ledger")
    assert name_citers(answer) == {("docs/dec/DEC-1.md", by_name, "Ledger"), (A, 3, "Ledger"),
                                   (NAMES, engine, "Ledger")}, answer["cited_by"]
    assert address_citers(answer) == set(), answer["cited_by"]
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert checked.code == 1 and sorted((code, location.rsplit(":", 1)[0]) for code, location in findings(checked)) \
        == sorted([("E-CITE-NAME-NUMBER", f"docs/dec/DEC-1.md:{by_address}"), ("E-CITE-NAME-NUMBER", f"{A}:5"),
                   ("E-CITE-NAME-NUMBER", f"{NAMES}:{engine}")]), checked.out


# -- a typed field names the global registry's key ----------------------------------------------------------------

INFORMS = """
[registries.dec.shape]

[[registries.dec.shape.fields]]
name = "Informs"
cites = {cites}
required = false
"""


def test_ac252_a_fields_cites_never_lists_the_global_registrys_key(world):
    """AC-252 (ADR-23.2.10, UG-14.1): `cites` judges addresses alone and a name is cited by writing it, so a field's
    `cites` listing the Global registry's key is refused `E-CONFIG-SCHEMA` at that key, its `next:` to remove it."""
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES + INFORMS.format(cites='["dec", "global"]') + GLOBAL_REGISTRIES,
                       remote="")
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    error = refused.error()[0] if isinstance(refused.error(), list) else refused.error()
    assert (refused.code, error["code"], error["location"], error["next"]) == (
        1, "E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.dec.shape.fields[0].cites",
        'remove "global" from cites'), refused.out


def test_ac252_a_field_citing_registries_alone_admits_the_name_written(world):
    """AC-252: with `cites = ["dec"]`, an Entry of `dec` writing `**Informs:** DEC-1, the Ledger` gives no finding."""
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES + INFORMS.format(cites='["dec"]') + GLOBAL_REGISTRIES, remote="")
    entry = repo / "docs/dec/DEC-1.md"
    lines = entry.read_text(encoding="utf-8").splitlines(keepends=True)
    write_lf(entry, lines[0] + "\n**Informs:** DEC-1, the Ledger\n" + "".join(lines[1:]))
    world.commit_all(repo, "DEC-1 informs the Ledger")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (checked.code, findings(checked)) == (0, []), checked.out


def test_ac252_a_global_shape_table_is_refused_at_its_key(world):
    """The Global registry declares no Cite-from policy: a `[global.shape]` table declaring `cited_from` is refused
    `E-CONFIG-SCHEMA` at `.tessera/registries.toml#global.shape`, exit 1."""
    repo = names_fixture(world)
    world.write_config(repo, NAMES_REGISTRIES + GLOBAL_REGISTRIES + '\n[global.shape]\ncited_from = ["dec"]\n',
                       remote="")
    refused = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    errors = refused.error() if isinstance(refused.error(), list) else [refused.error()]
    assert (refused.code, [(error["code"], error["location"]) for error in errors]) == (
        1, [("E-CONFIG-SCHEMA", ".tessera/registries.toml#global.shape")]), refused.out
