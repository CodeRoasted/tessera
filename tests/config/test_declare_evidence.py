"""AC-539 and AC-540's ranking (ADR-26.2.26.2): the prefix a numbered folder takes from the tree's own citations, read
here as a pure function of the folders, the dashed tokens and the links, without a repository. Every id below is built
from its parts, so no line of this file cites anything."""

from __future__ import annotations

from tessr.config.declare import (Folder, Linked, Written, labelled_nodes, link_tokens, read_prefixes,
                                  refused_prefix, reserved_evidence, single_reading, spaced_held)

P = "ADR"
DECISIONS = "docs/decisions"


def folder(path: str = DECISIONS, count: int = 40, named: str | None = None,
           recognised: tuple[str, str, str] | None = ("decisions", "DEC", "Decisions")) -> Folder:
    """A folder of `count` records `0001-r1.md` …, or `<named>-0001-r1.md` … when `named` states a prefix."""
    lead = f"{named}-" if named else ""
    files = tuple(f"{lead}{n:04}-r{n}.md" for n in range(1, count + 1))
    return Folder(path, count, count, named, recognised, files)


def dashed(numbers: list[int], prefix: str = P, path: str = "docs/notes.md") -> list[Written]:
    return [Written(path, line, prefix, n, f"{prefix}-{n:04}") for line, n in enumerate(numbers, 1)]


def link(n: int, text_number: int | None = None, prefix: str = P, at: str = DECISIONS, named: str | None = None,
         line: int = 1) -> Linked:
    lead = f"{named}-" if named else ""
    return Linked("docs/notes.md", line, f"{prefix} {n if text_number is None else text_number}",
                  f"{at}/{lead}{n:04}-r{n}.md")


def read(folders: list[Folder], tokens: list[Written], links: list[Linked], path: str = DECISIONS,
         default: str | None = "DEC"):
    return read_prefixes(folders, tokens, links, {path: default})[path]


EIGHTEEN = [n for n in range(1, 19)] + [1, 2, 3, 4, 5, 6]


def test_ac540_links_bind_the_prefix_and_the_line_names_links_tokens_numbers_and_the_folders_name():
    reading = read([folder()], dashed(EIGHTEEN), [link(n) for n in range(1, 35)])
    assert reading.prefix == P, reading
    assert reading.evidence is not None and reading.evidence.line == (
        f"prefix [{P}]: 34 links name a file of {DECISIONS} as {P} <n>, each its own number; 24 tokens {P}-<n> name "
        f"18 numbers the folder holds (the folder's name gives DEC)"), reading
    assert dict(reading.evidence.counts) == {"names": 0, "links": 34, "tokens": 24, "numbers": 18}, reading
    assert reading.held == (), reading


def test_ac539_one_link_and_three_tokens_propose_and_two_tokens_alone_are_held_with_the_bar():
    five = [folder(count=5)]
    assert read(five, dashed([2, 3, 4]), [link(5)]).prefix == P
    held = read(five, dashed([2, 3]), [])
    assert held.prefix is None and held.evidence is None, held
    assert [item.line for item in held.held] == [
        f"held: prefix {P} for {DECISIONS}: 2 tokens {P}-<n> name 2 numbers the folder holds, and 3 distinct numbers "
        f'propose it; prefix = "{P}" declares it'], held


def test_ac540_dashed_tokens_alone_bind_and_one_outside_the_folder_withholds_them_naming_it():
    assert read([folder()], dashed(EIGHTEEN), []).prefix == P
    outside = read([folder()], dashed(EIGHTEEN + [99]), [])
    assert outside.prefix is None, outside
    assert len(outside.held) == 1 and f"({P}-0099)" in outside.held[0].line, outside


def test_ac540_tokens_of_one_number_are_no_evidence_and_get_no_line():
    reading = read([folder()], dashed([8] * 12, prefix="UTF"), [])
    assert (reading.prefix, reading.held) == (None, ()), reading


def test_ac539_two_numbers_one_outside_the_folder_are_neither_held_nor_proposed():
    reading = read([folder(count=5)], dashed([2, 99]), [])
    assert (reading.prefix, reading.held) == (None, ()), reading


def test_ac540_a_link_written_with_another_number_withholds_the_prefix_at_every_rank():
    reading = read([folder()], dashed(EIGHTEEN), [link(n) for n in range(1, 35)] + [link(8, text_number=7)])
    assert reading.prefix is None, reading
    assert any("as ADR 7, a file of another number" in item.line for item in reading.held), reading


def test_ac540_a_prefix_links_bind_to_two_folders_is_proposed_for_neither():
    rfcs = folder("docs/rfcs", recognised=None)
    links = [link(n) for n in range(1, 35)] + [link(3, at="docs/rfcs")]
    for path, default in ((DECISIONS, "DEC"), ("docs/rfcs", None)):
        reading = read([folder(), rfcs], [], links, path, default)
        assert reading.prefix is None and any("links bind it to" in item.line for item in reading.held), reading


def test_ac540_tokens_two_folders_hold_every_number_of_bind_neither():
    rfcs = folder("docs/rfcs", recognised=None)
    reading = read([folder(), rfcs], dashed(EIGHTEEN), [])
    assert reading.prefix is None and "docs/rfcs holds too" in reading.held[0].line, reading


def test_tokens_that_name_every_record_of_two_folders_bind_neither():
    # refs: AC-540
    """The second folder holds the numbers the tokens name and no other, as two small folders cited in full do."""
    folders = [folder(count=3), folder("docs/rfcs", count=3, recognised=None)]
    for path in (DECISIONS, "docs/rfcs"):
        reading = read(folders, dashed([1, 2, 3]), [], path)
        assert reading.prefix is None and [item.value for item in reading.held] == [P], (path, reading)


def test_ac540_two_prefixes_links_bind_to_one_folder_are_both_held():
    links = [link(1), link(2, prefix="DR")]
    reading = read([folder()], [], links)
    assert reading.prefix is None, reading
    assert sorted(item.value for item in reading.held) == ["ADR", "DR"], reading


def test_ac540_two_prefixes_of_tokens_alone_are_both_held_and_neither_proposed():
    reading = read([folder()], dashed([1, 2, 3]) + dashed([4, 5, 6], prefix="RFC"), [])
    assert reading.prefix is None, reading
    assert sorted(item.value for item in reading.held) == ["ADR", "RFC"], reading
    assert all("has evidence too, so neither is proposed" in item.line for item in reading.held), reading


def test_ac540_the_names_come_first_and_the_links_of_another_prefix_are_held():
    named = folder(named=P)
    reading = read([named], [], [link(3, prefix="DR", named=P)])
    assert reading.prefix == P, reading
    assert reading.evidence is not None and reading.evidence.line.startswith(f"prefix [{P}]: 40 file names state {P}")
    assert [item.value for item in reading.held] == ["DR"], reading
    assert "the file names state ADR, which comes first" in reading.held[0].line, reading


def test_a_held_prefix_that_links_bind_says_which_folder_they_name_and_as_what():
    # refs: AC-540
    named = folder(named=P)
    reading = read([named], [], [link(3, prefix="DR", named=P)])
    assert [item.line for item in reading.held] == [
        f"held: prefix DR for {DECISIONS}: 1 link names a file of {DECISIONS} as DR <n>, each its own number; the file "
        f'names state {P}, which comes first; prefix = "DR" declares it'], reading


def test_ac540_a_later_rank_that_disagrees_is_held_and_one_that_agrees_joins_the_line():
    reading = read([folder()], dashed([1, 2, 3], prefix="RFC") + dashed(EIGHTEEN), [link(5)])
    assert reading.prefix == P, reading
    assert [item.value for item in reading.held] == ["RFC"], reading
    assert "links name the files of docs/decisions as ADR, which comes first" in reading.held[0].line, reading


def test_ac540_the_default_is_never_held_and_a_prefix_another_folder_states_is_no_evidence_here():
    assert read([folder()], dashed([1, 2]), [], default=P).held == ()
    other = folder("docs/rfcs", named="RFC", recognised=None)
    assert read([folder(), other], dashed([1, 2, 3, 4], prefix="RFC"), []).prefix is None


def test_ac540_a_folder_with_no_number_reads_nothing():
    plain = Folder("docs/notes", 2, 0, None, None, ("a.md", "b.md"))
    assert read([plain], dashed(EIGHTEEN), [], "docs/notes", None) == read([plain], [], [], "docs/notes", None)
    assert read([plain], dashed(EIGHTEEN), [], "docs/notes", None).prefix is None


def test_ac540_a_prefix_the_configuration_refuses_is_held_with_why_and_the_default_kept():
    reading = refused_prefix(read([folder()], dashed(EIGHTEEN), []), DECISIONS, "ADR already declared at docs/adr")
    assert reading.prefix is None and reading.evidence is None, reading
    assert reading.held[-1].line.endswith('; ADR already declared at docs/adr; prefix = "ADR" declares it'), reading
    unchanged = read([folder()], [], [])
    assert refused_prefix(unchanged, DECISIONS, "why") == unchanged


def test_ac540_a_link_text_reads_a_dash_a_space_or_nothing_and_exactly_one_token_of_a_prefix():
    assert link_tokens("ADR 29") == {"ADR": [29]}
    assert link_tokens("ADR-0029") == {"ADR": [29]}
    assert link_tokens("ADR29") == {"ADR": [29]}
    assert link_tokens("MADR 29x") == {}
    assert link_tokens("ADR 1 and ADR 2") == {"ADR": [1, 2]}
    reading = read([folder()], [], [Linked("docs/notes.md", 1, "ADR 1 and ADR 2", f"{DECISIONS}/0001-r1.md")])
    assert reading.prefix is None, reading


def test_ac540_the_spaced_tokens_of_the_prefix_are_held_as_citing_nothing():
    spaced = [Written("docs/n.md", n, P, n, f"{P} {n}") for n in (1, 2, 2)]
    held = spaced_held(P, spaced)
    assert held is not None and held.line == (f"held: 3 tokens write {P} <n> with a space; Tessera reads an id written "
                                              "with a dash, so they cite nothing"), held
    assert dict(held.counts) == {"tokens": 3, "numbers": 2}
    one = spaced_held(P, spaced[:1])
    assert one is not None and "1 token writes" in one.line and "so it cites nothing" in one.line
    assert spaced_held("RFC", spaced) is None and spaced_held(P, []) is None


class _Node:
    def __init__(self, kind: str):
        self.kind = kind


def test_ac542_a_file_of_the_four_names_is_included_on_both_pieces_of_evidence_and_held_on_one():
    nodes = [_Node("heading")] * 10 + [_Node("paragraph")] * 3
    citing = [Linked("docs/x.md", 1, "Index design §2.1", "docs/design/index.md", "21-a")]
    both = reserved_evidence("design-notes", "index.md", "docs/design/index.md", nodes, citing)
    assert both.line == ("include [index.md]: docs/design/index.md: 10 labelled headings, 3 labelled paragraphs, "
                         "1 link from another file"), both
    headings = reserved_evidence("design-notes", "index.md", "docs/design/index.md", nodes[:10], [])
    assert headings.line == ('held: docs/design/index.md: 10 labelled headings, 0 links from another file; include = '
                             '["index.md"] in [registries.design-notes.storage] brings it in'), headings
    linked = reserved_evidence("design-notes", "index.md", "docs/design/index.md", [], citing)
    assert linked.line.startswith("held: docs/design/index.md: 0 labelled nodes, 1 link from another file;"), linked
    assert labelled_nodes(["item", "heading", "item"]) == "1 labelled heading, 2 labelled items"


def test_ac541_a_recognised_stem_cited_by_section_is_declared_and_any_other_is_held_with_its_command():
    into = [Linked("docs/a.md", 1, "roadmap §6", "docs/roadmap.md", "6-x")] * 28
    known = ("roadmap", "RM", "Roadmap items")
    declared = single_reading("docs/roadmap.md", known, 30, into)
    assert not declared.held and declared.evidence.line == (
        "docs/roadmap.md: a document cited by section: 30 labelled headings and 28 links into them"), declared
    uncited = single_reading("docs/roadmap.md", known, 30, [])
    assert uncited.held and uncited.evidence.line.endswith("to declare it as a registry: tessr setup declare "
                                                           "docs/roadmap.md"), uncited
    unknown = single_reading("docs/plan-of-record.md", None, 30, into)
    assert unknown.held and unknown.evidence.line.endswith(
        "tessr setup declare docs/plan-of-record.md --prefix <PREFIX>"), unknown
