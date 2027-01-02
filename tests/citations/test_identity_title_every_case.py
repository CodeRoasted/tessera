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
    # refs: AC-680, AC-54, AC-55, AC-56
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
    # refs: AC-680, AC-56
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
    # refs: AC-680, AC-57
    assert agreed(small.answered(first)) == len(first) * 83_307, "833,070 in all"


def test_every_small_history_that_leaves_the_page_ends_where_the_rule_says():
    # refs: AC-680, AC-draft-bcc7b7-7
    """What a line gives holds the title that it gives there: who reads the target can tell it from a section put there since."""
    assert agreed(small.leaving()) == 35_280


def test_every_small_page_with_headings_of_no_address_leads_where_the_rule_says():
    # refs: AC-draft-bcc7b7-4, AC-680
    """A title is counted over every heading. A section that ends at one with no Address is asked about, and one that has its
    Address back at a later version is not."""
    assert agreed(small.unlabelled()) == 120_288


def test_every_small_history_whose_first_page_nothing_tells_is_asked_or_answered():
    # refs: AC-680
    assert agreed(small.untold()) == 56_644


def test_two_sections_that_share_an_address_are_asked_about_where_it_is_cited_and_where_it_ends():
    # refs: AC-680
    count = 0
    for versions, number in small.sharing():
        held = [k for k, one in enumerate(versions[0].page) if one.address == number]
        expected = small.said(versions, held[0] if len(held) == 1 else None, number) if held else ("absent",)
        assert meanings.told(as_code(versions), number) == expected, (versions, number)
        count += 1
    assert count == 21 ** 3 * 17 * 2


def read(heading: str, *forms: str) -> str:
    """A heading without what `forms` read as a label: `labels` a number in front, `marks` an Anchor at the end, `plain` nothing."""
    if "labels" in forms:
        heading = heading.rpartition(". ")[2]
    return heading.partition(" {")[0] if "marks" in forms else heading


def in_form(held, form: str, beside, addresses, answers=()):
    """The page whose sections are `held`, each a heading and a text, as the form `form` declares it, next to versions of the
    forms `beside`."""
    page = tuple(meanings.section(number, read(heading, form), text) for number, (heading, text) in zip(addresses, held))
    return meanings.version(page, answers, form=form, titles={
        other: tuple(read(heading, form, other) for heading, _ in held) for other in beside if other != form})


@pytest.mark.parametrize("addresses", ["of the place", "of the form"])
@pytest.mark.parametrize("forms", [("plain", "labels"), ("labels", "plain")], ids=" to ".join)
def test_two_versions_of_two_forms_are_compared_by_the_titles_that_both_leave(forms, addresses):
    # refs: AC-680, AC-280
    """One of the two forms reads `D1. ` as a label. A form changes the Addresses too: where it labels a section, its Address is
    its label, else its heading."""
    headings, count, asked = ("D1. A", "D2. A", "A", "D1. B", ""), 0, 0
    pages = [held for size in (1, 2) for held in product(product(headings, "xy"), repeat=size)]

    def numbers(held, form: str) -> list[int]:
        if addresses == "of the place":
            return list(range(1, len(held) + 1))
        return [int(heading[1]) if form == "labels" and heading[:1] == "D" else 3 + headings.index(heading) for heading, _ in held]
    told = [[(held, at) for held in pages if len(set(at := numbers(held, form))) == len(at)] for form in forms]
    for (old, was), (new, now) in product(*told):
        before, after = (tuple(small.S(read(heading, *forms), text, at) for at, (heading, text) in zip(places, held))
                         for places, held in ((was, old), (now, new)))
        versions = [in_form(old, forms[0], forms, was), in_form(new, forms[1], forms, now)]
        for k, number in enumerate(was):
            there = small.next_place(before, after, k)
            got = meanings.told(versions, number)
            assert got == (("asks", 0, k) if there is None else ("stands", there)), (old, new, forms, number)
            count, asked = count + 1, asked + (there is None)
            if there is None and addresses == "of the place" and {text for _, text in (*old, *new)} == {"x"}:
                answers_by_the_titles_of_each_version(versions[0], partial(in_form, new, forms[1], forms, now), k)
    some = {"plain": 170 * 82, "labels": 154 * 90}[forms[0]]  # a page of two sections at one Address is in the test above
    assert count == (210 * 110 if addresses == "of the place" else some) and 0 < asked < count, (count, asked)


def test_each_step_of_three_versions_is_compared_under_the_two_forms_it_joins():
    # refs: AC-680, AC-280
    """Three forms, two of which read a part of a heading each: a version has one title for each neighbour."""
    count = 0
    pages = [held for size in (1, 2) for held in product(product(("D1. A", "A {m}", "A"), "x"), repeat=size)]
    orders = [order for order in product(("plain", "labels", "marks"), repeat=3) if order[0] != order[1] != order[2]]
    for held, order in product(product(pages, repeat=3), orders):
        versions = [in_form(one, form, {*order[max(at - 1, 0):at + 2]}, range(1, len(one) + 1))
                    for at, (one, form) in enumerate(zip(held, order))]
        for k in range(len(held[0])):
            at, place = 0, k
            while place is not None and at < 2:
                pair = [tuple(small.S(read(heading, *order[at:at + 2]), text, number) for number, (heading, text) in enumerate(one, 1))
                        for one in held[at:at + 2]]
                there = small.next_place(*pair, place)
                if there is None:
                    break
                at, place = at + 1, there
            expected = ("stands", place) if at == 2 else ("asks", at, place)
            assert meanings.told(versions, k + 1) == expected, (held, order, k)
            count += 1
    assert count == 12 * 12 ** 2 * (3 + 2 * 9)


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
    # refs: AC-680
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
        got = meanings.told(as_code(versions), versions[0].page[start].address if known else start)
        assert got == expected, f"{versions}, from {start}: {got}, expected {expected}"
        words.add(got[0])
    assert {"stands", "asks"} <= words, words
    return count


def test_an_answer_is_written_as_often_as_it_takes():
    # refs: AC-680, AC-57
    """Three versions that hold one line up to twice each: the last must hold it once more than any since the one that asks."""
    line, page = small.LINES[1], small.TINY[1]
    counts = list(product(range(3), repeat=3))
    for held in counts:
        versions = [small.V(page, (line,) * count) for count in held]
        for n in range(3):
            got = meanings.core().copies(tuple(as_code(versions)), n, meanings.answer(*line))
            assert got == small.needed(versions, n, line), (held, n)


def test_a_line_that_differs_by_its_last_field_alone_is_another_line():
    # refs: AC-680, AC-57
    """`<body>` is not read to follow, but the version that takes one line out and puts the other in brings an answer."""
    a, b = ((meanings.section(1, title, "x"),) for title in "AB")
    first, second = (meanings.answer(1, "A", 1, "B", body) for body in ("one", "two"))
    assert meanings.told([meanings.version(a, [first]), meanings.version(b, [first])], 1) == ("asks", 0, 0)
    assert meanings.told([meanings.version(a, [first]), meanings.version(b, [second])], 1) == ("stands", 0)


def test_the_parents_of_a_merge_are_asked_only_where_an_answer_of_it_is_needed():
    # refs: AC-680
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
    # refs: AC-680, AC-57
    pages = {name: (meanings.section(1, name, "x"),) for name in "PQ"}
    expected = not any(asks for _, asks in parents) or ("P", False) in parents
    got = meanings.core().vouched(pages["P"], [(pages[name], lambda asks=asks: asks) for name, asks in parents])
    assert got is expected


@pytest.mark.parametrize("beneath", list(product(range(3), repeat=2)), ids=lambda held: f"{held[0]} and {held[1]} copies")
def test_a_merge_s_own_answer_is_one_that_it_holds_more_often_than_its_parents_together(beneath):
    # refs: AC-680, AC-57
    """A parent asks, so only an answer of the merge itself counts; `copies` says how many make it one."""
    first, second = beneath
    line, pages = meanings.answer(1, "A", 1, "B"), [(meanings.section(1, title, "x"),) for title in "AB"]
    for held in range(first + second + 2):
        versions = [meanings.version(pages[0], [line] * first),
                    meanings.version(pages[1], [line] * held, lambda: False, beneath=[[line] * first, [line] * second])]
        assert meanings.told(versions, 1) == (("stands", 0) if held > first + second else ("asks", 0, 0)), held
        assert meanings.core().copies(versions, 0, line) == 1 + max(held, first + second)


def test_every_small_folder_gives_the_page_its_absence_or_neither():
    # refs: AC-680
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
    # refs: AC-680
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
