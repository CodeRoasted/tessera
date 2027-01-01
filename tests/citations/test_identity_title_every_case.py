"""A Citation means a title: the one function that says where a cited section is now, on every input up to a stated size,
beside the rule said apart from it (ADR-6.2; `support/titlecases.py`). Nothing is drawn, and no process starts. The machine
of the model is put to the same function in `test_identity_title_model_steps.py`."""

from __future__ import annotations

from functools import cache, partial
from itertools import pairwise, product

import pytest

from support import meanings
from support import titlecases as small
from support.meanings import ANOTHERS, NOBODYS, OURS


@cache
def as_version(version: small.V):
    page = meanings.core().Untold(("a.md", "b.md")) if version.page is None else tuple(map(section, version.page))
    return meanings.version(page, [meanings.answer(*line) for line in version.answers], None if version.vouched else lambda: False)


def as_code(versions: list[small.V]) -> list:
    return [as_version(version) for version in versions]


def section(one: small.S):
    return meanings.section(one.address, one.title, one.text)


@pytest.mark.parametrize("first", range(4), ids=lambda size: f"{size} sections before")
def test_every_step_of_a_page_leads_where_the_rule_says(first):
    # refs: AC-draft-5e7241-2, AC-54, AC-55, AC-56
    pages = small.pages(("", "A", "B", "C"), ("x", "y"), 3)
    coded = [(page, tuple(section(one) for one in page)) for page in pages]
    step, seen = meanings.core().step, 0
    for old, before in coded:
        if len(old) != first:
            continue
        for new, after in coded:
            for k in range(first):
                got, expected = step(before, after, k), small.next_place(old, new, k)
                assert got == expected, f"{old} to {new}, from {k}: {got}, expected {expected}"
                seen += 1
    assert seen == (0, 8 * 585, 2 * 64 * 585, 3 * 512 * 585)[first], "978,120 in all"


def test_a_section_is_at_its_address_wherever_the_page_puts_it():
    # refs: AC-draft-5e7241-2, AC-56
    """Two sections in either order, the Addresses given: the place in the page is no Address."""
    one = [small.S(*held) for held in product("AB", "xy", (1, 2))]
    pages = [(first, second) for first, second in product(one, repeat=2) if first.address != second.address]
    step, seen = meanings.core().step, 0
    for old, new in product(pages, repeat=2):
        for k in (0, 1):
            got = step(tuple(map(section, old)), tuple(map(section, new)), k)
            assert got == small.next_place(old, new, k), (old, new, k)
            seen += 1
    assert seen == 2_048


@pytest.mark.parametrize("first", [page for page in small.TINY if page], ids=lambda page: "".join(one.title for one in page))
def test_every_small_history_with_answers_ends_where_the_rule_says(first):
    # refs: AC-draft-5e7241-2, AC-57
    assert agreed(small.answered(first)) == len(first) * 83_307, "833,070 in all"


def test_every_small_history_that_leaves_the_page_ends_where_the_rule_says():
    # refs: AC-draft-5e7241-2
    assert agreed(small.leaving()) == 23_520


def test_every_small_history_whose_first_page_nothing_tells_is_asked_or_answered():
    # refs: AC-draft-5e7241-2
    assert agreed(small.untold()) == 56_644


def test_two_sections_that_share_an_address_are_asked_about_where_it_is_cited_and_where_it_ends():
    # refs: AC-draft-5e7241-2
    count = 0
    for versions, number in small.sharing():
        held = [k for k, one in enumerate(versions[0].page) if one.address == number]
        expected = small.said(versions, held[0] if len(held) == 1 else None, number) if held else ("absent",)
        assert meanings.told(as_code(versions), number) == expected, (versions, number)
        count += 1
    assert count == 21 ** 3 * 17 * 2


def test_two_versions_of_two_forms_are_compared_by_the_titles_that_both_leave():
    # refs: AC-draft-5e7241-2, AC-280
    """One of the two forms reads `D1. ` as a label; the pages of two versions, in either order."""
    headings, count = ("D1. A", "D2. A", "A", "D1. B"), 0
    pages = [held for size in (1, 2) for held in product(headings, repeat=size)]

    def bare(heading: str) -> str:
        return heading.rpartition(". ")[2]

    def version(held: tuple[str, ...], form: str, other: str, answers=()):
        own = [bare(one) if form == "labels" else one for one in held]
        page = tuple(meanings.section(k, title, "x") for k, title in enumerate(own, 1))
        return meanings.version(page, answers, form=form, titles={other: tuple(map(bare, held))})
    for old, new in product(pages, repeat=2):
        for forms in (("plain", "labels"), ("labels", "plain")):
            before, after = (tuple(small.S(bare(one), "x", k) for k, one in enumerate(held, 1)) for held in (old, new))
            for k in range(len(old)):
                there = small.next_place(before, after, k)
                got = meanings.told([version(old, *forms), version(new, *reversed(forms))], k + 1)
                assert got == (("asks", 0, k) if there is None else ("stands", there)), (old, new, forms, k)
                count += 1
                if there is None:
                    answers_by_the_titles_of_each_version(version(old, *forms), partial(version, new, *reversed(forms)), k)
    assert count == 2 * 20 * (4 + 2 * 16)


def answers_by_the_titles_of_each_version(asks, bringing, k: int) -> None:
    """A line gives the two titles as each version's own form reads them, never as the two forms leave them."""
    was, brings = asks.page[k], bringing()
    theirs = [one.title for one in brings.page]
    others = {title for one in (asks, brings) for held in one.titles.values() for title in held}
    for place, title in product(range(len(theirs)), {*theirs, *others}):
        for source in {was.title, *others}:
            line = meanings.answer(k + 1, source, place + 1, title)
            got = meanings.told([asks, bringing(answers=[line])], k + 1)
            answers = source == was.title and theirs.count(title) == 1 and theirs[place] == title
            assert got == (("stands", place) if answers else ("asks", 0, k)), (asks, brings, line)


def test_the_answer_names_the_version_where_the_section_last_changed_its_address():
    # refs: AC-draft-5e7241-2
    """`Stands.moved`, by which the message names a commit: None where the Address never changed."""
    seen = set()
    for held in product(small.TINY, repeat=4):
        for start in range(len(held[0])):
            places = [start]
            for old, new in pairwise(held):
                if (there := small.next_place(old, new, places[-1])) is None:
                    break
                places.append(there)
            if len(places) < len(held):
                continue
            moved = max((n for n in range(1, len(places)) if places[n] != places[n - 1]), default=None)
            got = meanings.core().follow(tuple(as_code([small.V(one) for one in held])), meanings.address(start + 1))
            assert (got.place, got.moved) == (places[-1], moved), (held, start)
            seen.add(moved)
    assert seen == {None, 1, 2, 3}


def agreed(every) -> int:
    count, words = 0, set()
    for count, (versions, start) in enumerate(every, 1):
        known = versions[0].page is not None
        expected = small.said(versions, start if known else None, start)
        got = meanings.told(as_code(versions), start + 1 if known else start)
        assert got == expected, f"{versions}, from {start}: {got}, expected {expected}"
        words.add(got[0])
    assert {"stands", "asks"} <= words, words
    return count


def test_an_answer_is_written_as_often_as_it_takes():
    # refs: AC-draft-5e7241-2, AC-57
    """Three versions that hold one line up to twice each: the last must hold it once more than any since the one that asks."""
    line, page = small.LINES[1], small.TINY[1]
    counts = list(product(range(3), repeat=3))
    for held in counts:
        versions = [small.V(page, (line,) * count) for count in held]
        for n in range(3):
            got = meanings.core().copies(tuple(as_code(versions)), n, meanings.answer(*line))
            assert got == small.needed(versions, n, line), (held, n)


def test_a_line_that_differs_by_its_last_field_alone_is_another_line():
    # refs: AC-draft-5e7241-2, AC-57
    """`<body>` is not read to follow, but the version that takes one line out and puts the other in brings an answer."""
    a, b = ((meanings.section(1, title, "x"),) for title in "AB")
    first, second = (meanings.answer(1, "A", 1, "B", body) for body in ("one", "two"))
    assert meanings.told([meanings.version(a, [first]), meanings.version(b, [first])], 1) == ("asks", 0, 0)
    assert meanings.told([meanings.version(a, [first]), meanings.version(b, [second])], 1) == ("stands", 0)


def test_the_parents_of_a_merge_are_asked_only_where_an_answer_of_it_is_needed():
    # refs: AC-draft-5e7241-2
    """The parents cost a second history: a merge that every step passes reads none."""
    asked = []

    def parents() -> bool:
        asked.append(1)
        return True
    line = meanings.answer(1, "A", 1, "B")
    a, b = ((meanings.section(1, title, "x"),) for title in "AB")
    assert meanings.told([meanings.version(a), meanings.version(a, [line], parents)], 1) == ("stands", 0)
    assert not asked
    assert meanings.told([meanings.version(a), meanings.version(b, [line], parents)], 1) == ("stands", 0)
    assert asked


@pytest.mark.parametrize("parents", [held for size in range(3) for held in product(product("PQ", (True, False)), repeat=size)],
                         ids=lambda held: " and ".join(
                             f"{'its' if page == 'P' else 'another'} page {'asked' if asks else 'quiet'}" for page, asks in held) or "none")
def test_a_merge_answers_where_no_parent_asks_or_one_with_its_page_does_not(parents):
    # refs: AC-draft-5e7241-2, AC-57
    pages = {name: (meanings.section(1, name, "x"),) for name in "PQ"}
    expected = not any(asks for _, asks in parents) or ("P", False) in parents
    got = meanings.core().vouched(pages["P"], [(pages[name], lambda asks=asks: asks) for name, asks in parents])
    assert got is expected


def test_every_small_folder_gives_the_page_its_absence_or_neither():
    # refs: AC-draft-5e7241-2
    """Four files at most, each this Entry's, another's or nobody's, a merge having brought in any of them or none."""
    seen = 0
    for size in range(5):
        for owners in product((OURS, ANOTHERS, NOBODYS), repeat=size):
            files = dict(zip("abcd", owners))
            for brought in product((False, True), repeat=size):
                came = {name for name, is_in in zip("abcd", brought) if is_in}
                alone = [[name for name in files if files[name] == OURS], [name for name in came if files[name] != ANOTHERS]]
                expected = (next((("found", held[0]) for held in alone if len(held) == 1), None)
                            or (("absent", None) if set(owners) <= {ANOTHERS} else ("not told", None)))
                assert meanings.page(files, came) == expected, (files, came)
                seen += 1
    assert seen == 1_555


def test_a_page_absent_or_not_told_has_no_truth_value():
    # refs: AC-draft-5e7241-2
    """So no `if` reads the one as the other."""
    for files in ({}, {"a.md": ANOTHERS}, {"a.md": NOBODYS}):
        found = meanings.core().page(files, frozenset())
        with pytest.raises(TypeError):
            bool(found)


# -- a line of an old tip, put before its section ----------------------------------------------------------------------------

ONE = (small.H(1, "A", "x"),)


@pytest.mark.parametrize("addresses", ["places", "names"])
@pytest.mark.parametrize(("fork", "bounds"), [((), (3, 0, 0)), ((), (2, 1, 1)), (ONE, (3, 0, 0)), (ONE, (2, 1, 0)), (ONE, (2, 0, 1))],
                         ids=lambda value: "-".join(map(str, value)) if value and isinstance(value[0], int) else f"{len(value)} at the fork")
def test_an_old_line_enters_where_its_section_comes_and_no_question_is_lost(fork, bounds, addresses):
    # refs: AC-640, ADR-6.2
    """The work's commits, the commits of `main` before it and the commits after it, `bounds` at most, each of one thing: the
    work's in every order, any of them dropped. A question that entering at the rewritten commit asks is lost where the line then
    stands on another section than the one it was written for."""
    names = meanings.core()
    unread = meanings.version(names.Untold())

    @cache
    def coded(page: tuple[small.H, ...]):
        return meanings.version(tuple(meanings.section(held.who if addresses == "names" else place, held.title, held.text)
                                      for place, held in enumerate(page, 1)))
    settled = twins = 0
    for one in small.entering(fork, *bounds):
        written, base, after = coded(one.written), coded(one.fork), [coded(page) for page in one.after]
        address, cited = written.page[one.k].address, one.written[one.k]
        at = names.enters(written, base, after, address)
        assert at == small.enters(one), one
        if not at:
            continue
        for n in range(at + 1):
            assert names.enters(written, base, [*after[:n], unread, *after[n + 1:]], address) == 0, (one, n)
        assert names.enters(written, unread, after, address) == 0, one
        if not one.fork:
            assert names.enters(written, None, after, address) == at, one
        if isinstance(names.follow([written, *after], address), names.Asks) and isinstance(
                found := names.follow([written, *after[at:]], address), names.Stands):
            settled += 1
            if one.after[-1][found.place].who != cited.who:
                assert any(held.who != cited.who and held[1:] == cited[1:] for held in one.after[at]), f"a question is lost: {one}"
                twins += 1
    assert settled > twins > 0, (settled, twins)


A, B, BARE, OTHER = small.S("A", "x", 1), small.S("B", "x", 1), small.S("", "x", 1), small.S("A", "y", 2)


@pytest.mark.parametrize(("written", "comes"), [((BARE,), (BARE,)), ((A, B), (A,)), ((A, B), (A, B)), ((A, A), (A, A)), ((A,), (A, OTHER))],
                         ids=["no title", "a shared address, one comes", "a shared address", "a shared address and title", "two at once"])
def test_an_old_line_that_no_one_section_answers_for_enters_at_the_rewritten_commit(written, comes):
    # refs: AC-640, ADR-6.2
    line, before, after = (meanings.version(tuple(map(section, page))) for page in (written, (), comes))
    assert meanings.core().enters(line, before, [before, after], meanings.address(1)) == 0


def test_an_old_line_whose_own_page_is_not_told_enters_at_the_rewritten_commit():
    # refs: AC-640, ADR-6.2
    before, after = meanings.version(()), meanings.version((section(A),))
    assert meanings.core().enters(meanings.version(meanings.core().Untold()), before, [before, after], meanings.address(1)) == 0


def test_an_old_line_enters_by_the_titles_that_two_forms_both_leave():
    # refs: AC-640, ADR-6.2, AC-280
    """One section at most on each page: that of the line, that of the fork, and the two after, each in one of two forms, of
    which one reads `D1. ` as a label."""
    pages, count, late = [None, *product(("D1. A", "D2. A", "A"), "xy")], 0, 0

    def titled(heading: str, form: str, other: str) -> str:
        return heading if form == other == "plain" else heading.rpartition(". ")[2]

    @cache
    def coded(held: tuple[str, str] | None, form: str):
        other = "plain" if form == "labels" else "labels"
        page = () if held is None else (meanings.section(1, titled(held[0], form, form), held[1]),)
        return meanings.version(page, form=form, titles={other: () if held is None else (titled(held[0], form, other),)})
    for written, *others in product(pages[1:], pages, pages, pages):
        for own, *forms in product(("plain", "labels"), repeat=4):
            lacks, passed, enters = (held is None or titled(held[0], form, own) != titled(written[0], own, form)
                                     for held, form in zip(others, forms))
            expected = int(lacks and passed and not enters and others[-1][1] == written[1])
            fork, *after = map(coded, others, forms)
            got = meanings.core().enters(coded(written, own), fork, after, meanings.address(1))
            assert got == expected, (written, own, others, forms)
            count, late = count + 1, late + got
    assert count == 6 * 7 ** 3 * 2 ** 4 and late
