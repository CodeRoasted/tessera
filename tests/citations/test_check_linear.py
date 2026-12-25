"""`tessr check` on a file that one construct fills: the processor time of the engine, and the length of the answer in
`--json`, both in proportion to the file. The time of each reader alone is judged in `test_citations_linear.py` and
`test_markdown_linear.py`, on every construct; here a construct stands for each kind of thing that `check` judges after
the read: citations, links, findings and directives."""

from __future__ import annotations

import json

import pytest

from support.linear import CAP_SECONDS, CONSTRUCTS, HOLDERS, ID, JUDGED_SHORT, ON_LINUX, assert_linear, judged_in, repeated
from tessr.citations.directives import IGNORE

pytestmark = ON_LINUX

ANSWER, FIXED = 5, 1_500
"""How many times as long the answer on four times the bytes may be, and the bytes of an answer that finds nothing: a
command on one file says them too."""
AFTER_THE_READ = ("link-never-closed-on-one-line", "link-on-one-line", "link-on-many-lines",
                  "definition-on-many-lines", "id-on-one-line", "id-on-many-lines",
                  "foreign-id-on-one-line", "directive-in-a-comment-on-one-line",
                  "directive-in-a-comment-on-many-lines", "directive-on-many-lines", "headings",
                  "conflicts", "id-of-many-segments")
_TAKEN_OUT = f" <!-- {IGNORE} a -->\n"
WHOLE = {"images-inside-one-another-that-a-directive-takes-out":
         lambda size: CONSTRUCTS["images-inside-one-another"](size).rstrip() + _TAKEN_OUT,
         "images-32-deep-that-a-directive-takes-out":
         lambda size: CONSTRUCTS["images-32-deep"](size).rstrip() + _TAKEN_OUT,
         "links-that-directives-take-out": repeated(f"[a](b.md) <!-- {IGNORE} a --> ", "\n"),
         "ids-nobody-granted": repeated("REC-" + "9 ", "\n")}
"""Texts more: what a directive lists for each image and each link, and what `check` prints for each dead id."""


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    with judged_in(tmp_path_factory.mktemp("check-linear")) as made:
        yield made


@pytest.mark.parametrize("construct", [*AFTER_THE_READ, *WHOLE])
def test_check_of_a_markdown_file_of_four_times_the_bytes_takes_about_four_times_as_long(judged, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    _check(judged, "markdown", construct)


@pytest.mark.parametrize("construct", ["id-on-one-line", "headings", "id-of-many-segments"])
@pytest.mark.parametrize("holder", ["entry", "file-registry", "lexicon", "code"])
def test_check_of_a_registry_s_document_of_four_times_the_bytes_takes_about_four_times_as_long(judged, holder, construct):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    _check(judged, holder, construct)


def _check(judged, holder: str, construct: str) -> None:
    path, head = HOLDERS[holder]
    text = {**CONSTRUCTS, **WHOLE}[construct]
    with judged.held(path):
        assert_linear(judged.reading(path, head), lambda size: text(size).encode("utf-8"), judged=JUDGED_SHORT)


def _lengths(judged, size: int) -> dict[str, int]:
    """The length of what `check --json` says of a file of `size` bytes, for each construct, and of the whole answer. The
    files are read by one command, each item of the answer naming its own."""
    texts = {f"notes/{name}.md": text for name, text in {**CONSTRUCTS, **WHOLE}.items()}
    for path, text in texts.items():
        judged.write(path, text(size).encode("utf-8"))
    judged.world.git(judged.repo, "add", "-A")
    _, code, said = judged.run("check", "--json", cap=20 * CAP_SECONDS)
    assert code in (0, 1), said[-2000:]
    lengths = dict.fromkeys(texts, 0)
    answer = json.loads(said)
    for item in [*answer["errors"], *answer["directives"]]:
        path = item.get("path") or item["location"].split(":")[0]
        lengths[path] += len(json.dumps(item))
    return {**lengths, "the whole answer": len(said)}


def test_the_answer_on_four_times_the_bytes_is_at_most_five_times_as_long(judged):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    try:
        short, long = (_lengths(judged, size) for size in (2_000, 8_000))
    finally:
        judged.world.git(judged.repo, "reset", "-q", "--hard")
    assert sum(length > 0 for length in short.values()) > 15, short
    grown = {name: (length, long[name]) for name, length in short.items() if long[name] > ANSWER * length + FIXED}
    assert grown == {}, "bytes of the answer, by file"


@pytest.mark.parametrize("path", [HOLDERS["markdown"][0], HOLDERS["code"][0]], ids=["markdown", "code"])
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
