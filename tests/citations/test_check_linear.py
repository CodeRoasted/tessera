"""`tessr check` on a file that one construct fills: the processor time of the engine, and the length of the answer in
`--json`, both in proportion to the file. The time of each reader alone is judged in `test_citations_linear.py` and
`test_markdown_linear.py`, on every construct; here a construct stands for each kind of thing that `check` judges after
the read: citations, links, findings and directives."""

from __future__ import annotations

import pytest

from support.linear import CONSTRUCTS, HOLDERS, ID, ON_LINUX, assert_linear, judged_in, repeated
from tessr.citations.directives import IGNORE

pytestmark = ON_LINUX

ANSWER = 5
"""How many times as long the answer on four times the bytes may be."""
AFTER_THE_READ = ("link-never-closed-on-one-line", "link-on-one-line", "link-on-many-lines",
                  "definition-on-many-lines", "id-on-one-line", "id-on-many-lines",
                  "foreign-id-on-one-line", "directive-in-a-comment-on-one-line",
                  "directive-in-a-comment-on-many-lines", "directive-on-many-lines", "headings",
                  "conflicts", "id-of-many-segments")
WHOLE = {"links-that-directives-take-out": repeated(f"[a](b.md) <!-- {IGNORE} a --> ", "\n"),
         "ids-nobody-granted": repeated("REC-" + "9 ", "\n")}
"""Two texts more: what a directive lists for each link, and what `check` prints for each dead id."""


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    with judged_in(tmp_path_factory.mktemp("check-linear")) as made:
        yield made


@pytest.mark.parametrize("construct", [*AFTER_THE_READ, *WHOLE])
def test_check_of_a_markdown_file_of_four_times_the_bytes_takes_about_four_times_as_long(judged, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    _check(judged, "markdown", construct)


@pytest.mark.parametrize("construct", ["id-on-one-line", "headings", "items-at-32-levels", "id-of-many-segments"])
@pytest.mark.parametrize("holder", ["entry", "file-registry", "lexicon", "code"])
def test_check_of_a_registry_s_document_of_four_times_the_bytes_takes_about_four_times_as_long(judged, holder, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    _check(judged, holder, construct)


def _check(judged, holder: str, construct: str) -> None:
    path, head = HOLDERS[holder]
    text = {**CONSTRUCTS, **WHOLE}[construct]
    with judged.held(path):
        assert_linear(judged.reading(path, head), lambda size: text(size).encode("utf-8"), judged=40_000)


@pytest.mark.parametrize("construct", [*CONSTRUCTS, *WHOLE])
def test_the_answer_on_four_times_the_bytes_is_at_most_five_times_as_long(judged, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    path, _ = HOLDERS["markdown"]
    text = {**CONSTRUCTS, **WHOLE}[construct]
    lengths = []
    with judged.held(path):
        for size in (4_000, 16_000):
            judged.write(path, text(size).encode("utf-8"))
            _, code, said = judged.run("check", "--json")
            assert code in (0, 1), said[-2000:]
            lengths.append(len(said))
    assert lengths[1] <= ANSWER * lengths[0], f"{lengths[0]} bytes, then {lengths[1]}"


@pytest.mark.parametrize("path", ["note.md", "note.py"])
def test_the_later_directives_of_a_line_name_the_first_that_lists_it(judged, path):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    line = f"{ID} <!-- {IGNORE} a --> <!-- {IGNORE} b -->"
    first, second = (line.index(f"{IGNORE} {reason}") + 1 for reason in "ab")
    alone = f"<!-- {IGNORE} a --> <!-- {IGNORE} b -->"
    with judged.held(path):
        judged.write(path, f"One.\n\n{line}\n\n{alone}\n".encode("utf-8"))
        _, code, _ = judged.run("check")
        payload = judged.world.tessr(judged.repo, "check", "--json").json()
    found = [item for item in payload["directives"] if (item["path"], item["line"]) == (path, 3)]
    assert [item["column"] for item in found] == [first, second], payload["directives"]
    assert [[taken["written"] for taken in item["unread"]] for item in found] == [[ID], []], found
    assert "same_as" not in found[0] and found[1]["same_as"] == f"3:{first}", found
    unused = [error["location"] for error in payload["errors"] if error["code"] == "E-IGNORE-UNUSED"]
    assert (code, unused) == (1, [f"{path}:5:{alone.index(f'{IGNORE} {reason}') + 1}" for reason in "ab"]), \
        payload["errors"]
    assert len(payload["errors"]) == 2, payload["errors"]
