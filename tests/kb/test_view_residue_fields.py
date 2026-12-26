"""ADR-30.2.5's residue gate over the strings of a file that no text of an Entry holds: each is read, a hit in it names
its field and its group, and `next:` says what to do about it. The view fixture's canned graph, one string of it
changed at a time; the policy file's own strings, by the policy."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest

from support.kb import graph, public, rewritten
from support.paste import grammar_defects, printed_nexts
from support.planned import planned

POLICIES = ("block", "remove", "allow", "redact")
PATH, NAME = "ADR-002-secret-plan", "Vault"
"""A withheld path, which every policy refuses, and a withheld name, which `redact` does, and `block` where no Citation
is listed."""


def kind_of(answer: dict[str, Any], key: str = "adr") -> dict[str, Any]:
    return next(kind for kind in answer["kinds"] if kind["registry"] == key)


def node_of(answer: dict[str, Any], address: str) -> dict[str, Any]:
    return next(node for node in answer["nodes"] if node["address"] == address)


def shaped(answer: dict[str, Any], said: str, section: str = "Context", field: str = "Note", value: str = "open") -> None:
    kind_of(answer)["declared"].update(
        sections=[{"label": None, "title": section.format(said=said), "required": False}],
        fields=[{"cites": [], "name": field.format(said=said), "required": False, "value": "enum",
                 "values": [value.format(said=said), "shut"]}])


@dataclass(frozen=True)
class Field:
    """A string of the graph, `written` with `said` in it; where a hit in it stands: its `root`, the start of its `field`
    and its `group`; the words its `next:` starts with; and whether it is a shown name, inside which a withheld name is no
    hit."""

    name: str
    written: Callable[[dict[str, Any], str], None]
    root: str | None
    field: str
    group: str
    way: str
    names: bool = False


REWRITE = "rewrite registries.adr in .tessera/registries.toml and land it on the default branch, then run: "
"""The way out of a string of a Registry's own table; that of a table under it is the table's."""
FIELDS = (
    Field("a Registry's title", lambda answer, said: kind_of(answer).update(title=f"Of {said} here"), None,
          "registries.adr.title", "configuration", REWRITE),
    Field("the Global registry's title", lambda answer, said: kind_of(answer, "lexicon").update(title=f"Of {said} here"),
          None, "global.title", "configuration",
          "rewrite global in .tessera/registries.toml and land it on the default branch, then run: "),
    Field("a Registry's path", lambda answer, said: kind_of(answer).update(path=f"docs/{said}/adr"), None,
          "registries.adr", "configuration", "move the files of adr to another folder and land the move on the default "
          "branch, then run: "),
    Field("a Registry's file name", lambda answer, said: kind_of(answer)["declared"].update(
        file_name=f"{said}-{{n}}.md"), None, "registries.adr", "configuration",
        "move the files of adr to another folder and land the move on the default branch, then run: "),
    Field("a section a Registry declares", lambda answer, said: shaped(answer, said, section="Of {said} here"), None,
          "registries.adr", "configuration", "rewrite registries.adr"),
    Field("a field a Registry declares", lambda answer, said: shaped(answer, said, field="Of {said} here"), None,
          "registries.adr", "configuration", "rewrite registries.adr"),
    Field("a value a Registry declares", lambda answer, said: shaped(answer, said, value="of {said} here"), None,
          "registries.adr", "configuration", "rewrite registries.adr"),
    Field("the project's name", lambda answer, said: answer.update(project=f"Of {said} here"), None, "project",
          "configuration", "rewrite project"),
    Field("a shown file's path", lambda answer, said: node_of(answer, "ADR-1").update(path=f"docs/adr/draft-{said}-note.md"),
          "ADR-1", "path", "name", 'add "ADR-1" to exclude under [views.public] in views.toml, then run: '),
    Field("a row's key", lambda answer, said: node_of(answer, "WORD-1")["resolve"].update(row=f"Of {said} here"), "WORD-1",
          "", "name", 'add "Ledger" to exclude under [views.public] in views.toml, then run: '),
    Field("a declared name", lambda answer, said: next(
        item for item in answer["names"] if item["address"] == "WORD-1")["names"].append(f"Of {said} here"), "WORD-1",
        "", "name", 'add "Ledger" to exclude under [views.public] in views.toml, then run: ', names=True),
    Field("a refused resolve", lambda answer, said: node_of(answer, "ADR-1").update(resolve={"error": {
        "code": "E-RESOLVE-UNKNOWN", "message": f"see {said} there", "location": "ADR-1", "expected": "", "found": "",
        "next": ""}}), "ADR-1", "", "name", 'add "ADR-1" to exclude under [views.public] in views.toml, then run: '),
)


def judged(exporter, dangling: str, answer: dict[str, Any], policy: str) -> tuple[list, list[str]]:
    """The places the plan lists, and the `next:` of the refusal, or none when the export writes its file."""
    places = planned(exporter, policy, answer).places
    run = exporter.run(policy, "public", answer=answer)
    assert (run.code, run.file.exists()) == ((1, False) if places or dangling == "block" else (0, True)), run.err
    assert ("error[E-KB-RESIDUE]" in run.err) == (bool(places) and dangling != "block"), run.err
    return places, printed_nexts(run.err)


@pytest.mark.parametrize("dangling", POLICIES)
@pytest.mark.parametrize("field", FIELDS, ids=lambda field: field.name)
def test_a_withheld_thing_in_a_string_of_the_file_is_refused_naming_its_field(exporter, field, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """`block` refuses the fixture's own citations first, so its places are read from the plan alone."""
    for said, refused in ((PATH, True), (NAME, dangling in ("block", "redact") and not field.names)):
        answer = graph("view")
        field.written(answer, said)
        places, ways = judged(exporter, dangling, answer, public(dangling))
        if not refused:
            assert not places, (said, places)
            continue
        assert places and {(place.root, place.group, place.path, place.line) for place in places} == {
            (field.root, field.group, node_of(answer, "ADR-1")["path"] if field.field == "path" else None, None)}, (said, places)
        assert all(place.field and place.field.startswith(field.field) for place in places), (said, places)
        assert {place.literal for place in places} == {said}, places
        if dangling != "block":
            [way] = ways
            assert way.startswith(field.way) and way.endswith("tessr kb export public --plan"), way
            assert not grammar_defects(way, None), way


def test_a_withheld_title_in_a_shown_file_s_path_is_refused_naming_the_entry(exporter):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """The title's slug, which `redact` looks for."""
    answer = graph("view")
    node_of(answer, "ADR-1").update(path="docs/adr/of-secret-plan.md")
    places, ways = judged(exporter, "redact", answer, public("redact"))
    assert [(place.root, place.field, place.path, place.group, place.literal) for place in places] == [
        ("ADR-1", "path", "docs/adr/of-secret-plan.md", "name", "Secret plan")], places
    lexicon = "docs/secret-plan/lexicon.md"
    answer = graph("view")
    node_of(answer, "WORD-1").update(path=lexicon)
    kind_of(answer, "lexicon").update(path=lexicon)
    globally = planned(exporter, public("redact"), answer).places
    assert [(place.root, place.group) for place in globally] == [("WORD-1", "name"), (None, "configuration")], globally
    assert globally[1].field.startswith("global"), globally
    assert ways == ['add "ADR-1" to exclude under [views.public] in views.toml, then run: tessr kb export public --plan']


@pytest.mark.parametrize("dangling", POLICIES)
def test_every_shown_path_that_holds_a_withheld_name_is_listed_whole_in_one_run(exporter, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """In the refusal as in the plan; `block` refuses the fixture's own citations first."""
    answer = graph("view")
    for address, path in (("ADR-2", "docs/priv/011-ci.md"), ("WORD-2", "docs/priv/012-start.md")):
        node_of(answer, address).update(path=path, recorded=path)
    held = (("ADR-1", "docs/adr/011-ci-action.md", "011-ci"), ("WORD-1", "docs/adr/012-start-here.md", "012-start"))
    for address, path, _ in held:
        node_of(answer, address).update(path=path)
    places = planned(exporter, public(dangling), answer).places
    assert [(place.root, place.path, place.line, place.field, place.literal, place.group) for place in places] == [
        (address, path, None, "path", literal, "name") for address, path, literal in held], places
    printed = [exporter.run(public(dangling), "public", "--plan", answer=answer).out]
    printed += [] if dangling == "block" else [exporter.run(public(dangling), "public", answer=answer).err]
    for text in printed:
        lines = text.splitlines()
        at = next(at for at, line in enumerate(lines) if "rename it, or exclude the Entry" in line)
        assert lines[at + 1:at + 3] == [f"  {address}  {path}  holds {literal}" for address, path, literal in held], text


@pytest.mark.parametrize("dangling", ["remove", "allow", "redact"])
def test_a_shown_file_whose_name_holds_a_withheld_one_exports_once_excluded_or_renamed(exporter, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    answer = graph("view")
    node_of(answer, "ADR-1").update(path=f"docs/adr/draft-{PATH}.md")
    assert planned(exporter, public(dangling), answer).places
    out = public(dangling).replace('exclude = [', 'exclude = ["ADR-1", ')
    for policy, held in ((out, answer), (public(dangling), graph("view"))):
        assert judged(exporter, dangling, held, policy) == ([], [])


@pytest.mark.parametrize("dangling", POLICIES)
def test_a_withheld_file_named_as_the_shown_file_of_a_folder_is_no_hit_in_that_file_s_path(exporter, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """`release-notes.md` tells, and is a whole component of `docs/release-notes.md`: its name is refused by itself."""
    answer = graph("view")
    node_of(answer, "ADR-1").update(path="docs/release-notes.md")
    node_of(answer, "ADR-2").update(path="release-notes.md", recorded="release-notes.md")
    assert not planned(exporter, public(dangling), answer).places
    for said, refused in (("docs/release-notes.md", []), ("release-notes.md", ["release-notes.md"])):
        written = rewritten(answer, {}, {"ADR-1": f"\nSee `{said}` there.\n"})
        assert [place.literal for place in planned(exporter, public(dangling), written).places] == refused, said


@pytest.mark.parametrize("dangling", POLICIES)
def test_a_withheld_thing_in_the_policy_file_is_refused_and_its_way_out_is_the_policy_file(exporter, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    repository = public(dangling, repository=f'"https://example.invalid/{PATH}/"')
    places, ways = judged(exporter, dangling, graph("view"), repository)
    assert [(place.root, place.field, place.group, place.literal) for place in places] == [
        (None, "views.public.repository", "configuration", PATH)], places
    assert dangling == "block" or ways == [
        "rewrite [views.public] in views.toml, then run: tessr kb export public --plan"], ways
    named = public(dangling).replace("[views.public]", f"[views.{PATH}]")
    run = exporter.run(named, PATH, "--plan", "--json")
    assert [(place["field"], place["group"], place["literal"]) for place in run.json()["residue"]] == [
        (f"views.{PATH}", "configuration", PATH)], run.out
    if dangling != "block":
        [way] = printed_nexts(exporter.run(named, PATH).err)
        assert way == f"rename [views.{PATH}] in views.toml, then plan the view by its new name", way


ITSELF = {
    "the project's name": lambda answer: answer.update(project=NAME),
    "a shown Registry's title": lambda answer: kind_of(answer).update(title=NAME),
    "a shown Registry's prefix": lambda answer: kind_of(answer, "lexicon").update(prefix=NAME),
    "a shown Registry's former prefix": lambda answer: kind_of(answer)["declared"].update(former=[NAME]),
    "a section a shown Registry declares": lambda answer: shaped(answer, NAME, section="{said}"),
    "a field a shown Registry declares": lambda answer: shaped(answer, NAME, field="{said}"),
    "a value a shown Registry declares": lambda answer: shaped(answer, NAME, value="{said}"),
}


@pytest.mark.parametrize("said", sorted(ITSELF))
def test_a_withheld_name_that_the_file_says_of_itself_is_not_looked_for(exporter, said):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """The same name in the same text is refused where the file says it nowhere of itself."""
    answer = rewritten(graph("view"), {}, {"ADR-1": f"\nThe `{NAME}` holds.\n"})
    assert [place.literal for place in planned(exporter, public("redact"), answer).places] == [NAME]
    ITSELF[said](answer)
    places, _ = judged(exporter, "redact", answer, public("redact"))
    assert not places, places


def test_a_withheld_name_that_is_a_scope_the_view_opens_is_not_looked_for(exporter):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    answer = rewritten(graph("scoped-dec1"), {NAME: "lib"}, {"ADR-1": "\nThe `lib` holds.\n"})
    closed, opened = (planned(exporter, public("redact", **more).replace(NAME, "lib"), answer).places
                      for more in ({}, {"open": '["lib"]'}))
    assert {place.literal for place in closed} == {"lib"} and not opened, (closed, opened)


def test_a_withheld_title_in_the_name_of_a_scope_the_view_opens_is_refused_naming_the_view(exporter):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    answer = rewritten(graph("scoped-dec1"), {"lib": "of-secret-plan"})
    closed, opened = ([(place.group, place.literal) for place in planned(exporter, public("redact", **more), answer).places
                       if (place.field or "").startswith("views.public")]
                      for more in ({}, {"open": '["of-secret-plan"]'}))
    assert not closed and opened == [("configuration", "Secret plan")], (closed, opened)


def test_a_title_that_holds_a_withheld_name_is_a_hit_of_it(exporter):
    # refs: ADR-30.2.5
    answer = graph("view")
    kind_of(answer).update(title=f"{NAME} decisions")
    places, _ = judged(exporter, "redact", answer, public("redact"))
    assert [(place.field, place.literal) for place in places] == [("registries.adr.title", NAME)], places


@pytest.mark.parametrize("dangling", POLICIES)
def test_the_configuration_file_is_no_withheld_path(exporter, dangling):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """A name the configuration declares, withheld, is an Entry whose file is the configuration's."""
    answer = rewritten(graph("view"), {}, {"ADR-1": "\nSee `.tessera/registries.toml` and `registries.toml`.\n"})
    node_of(answer, "WORD-2").update(path=".tessera/registries.toml", recorded=".tessera/registries.toml")
    assert not planned(exporter, public(dangling), answer).places


@pytest.mark.parametrize("dangling", ["block", "redact"])
def test_an_ended_name_of_a_shown_entry_is_read_where_the_file_holds_it(exporter, dangling):
    # refs: AC-draft-dce5e6-1, AC-569
    answer = graph("view")
    next(item for item in answer["names"] if item["address"] == "WORD-1")["ended"] = [
        {"name": f"The {NAME}", "restored_from": None, "state": "retired", "successor": None}]
    assert not planned(exporter, public(dangling), answer).places
    [place] = planned(exporter, public(dangling, history="true"), answer).places
    assert (place.root, place.group, place.literal, place.line) == ("WORD-1", "history", NAME, None), place


def test_block_lists_a_link_to_a_withheld_file_as_a_citation_and_in_no_place(exporter):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    """The fixture's `ADR-1` links `ADR-2`'s file twice, once by a definition, and cites its Address."""
    plan = planned(exporter, public("block"), graph("view"))
    assert "ADR-1" in plan.leaving and not plan.places, plan


@pytest.mark.parametrize("dangling", POLICIES)
def test_a_view_that_withholds_nothing_refuses_nothing(exporter, dangling):
    # refs: AC-draft-dce5e6-1
    answer = rewritten(graph("view"), {}, {"ADR-1": f"\nSee `{PATH}.md`, `ADR-2` and `{NAME}`.\n"})
    whole = f'schema = 1\n\n[views.public]\ninclude = ["*"]\nhistory = true\ndangling = "{dangling}"\n'
    plan = planned(exporter, whole, answer)
    assert not plan.places and not plan.unrefused, plan
    run = exporter.run(whole, "public", answer=answer)
    assert run.code == 0, run.err
