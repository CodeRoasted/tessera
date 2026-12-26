"""The time `.tessera/moves` takes to read and to judge, and the length of what `check` says of it: in proportion to its
bytes, whatever kind of line fills it, those that name one Address among them (`support.linear`)."""

from __future__ import annotations

import pytest

from support.linear import ID, JUDGED_SHORT, ON_LINUX, Text, assert_linear, assert_read_linear, judged_in, numbered, repeated
from tessr.registries import moves

HASH = "0" * 64
FIELDS = {
    "section": "section\t{at}.@\tTitle @\t{at}.2\tOther\t" + HASH,
    "section-to-many": "section\t{at}.1\tTitle\t{at}.@\tOther @\t" + HASH,
    "confirm": "confirm\t{at}.@\tTitle @\tOther\t" + HASH,
    "confirm-of-one": "confirm\t{at}.1\tTitle\tOther @\t" + HASH,
    "draft": "draft\tREC-draft-0a1b2c-@",
    "draft-of-a-file": "draft\tREC-draft-0a1b2c-1\tdocs/records/a@.md",
    "adopt": "adopt\tdocs/records/a@.md",
    "adopt-of-one": "adopt\tdocs/records/a.md",
    "relink": "relink\tREC-@\tdocs/records/a@.md",
    "relink-of-one": "relink\t{at}\tdocs/records/a@.md",
    "released": "released\tREC-@\t{at}",
    "released-of-one": "released\t{at}\tREC-@",
    "retire": "retire\tREC-@\t0",
    "retire-of-one": "retire\t{at}\t@",
    "retire-name": "retire-name\tWord @\t0",
    "release-name": "release-name\tWord @\t0",
    "restore": "restore\tREC-@\t0",
    "restore-of-one": "restore\t{at}\t@",
    "restore-name": "restore-name\tWord @\t0",
    "drafting": "drafting",
    "of-no-kind": "nothing\t@",
    "comment": "# @",
}
"""A line of each kind; `@` is the number of the line, so a line without it, or with it in its target alone, names one
Address again and again."""


LONG: dict[str, Text] = {"one-long-line": repeated("a", "\n", "section\t"), "one-line-of-tabs": repeated("\t", "\n", "section"),
                         "one-title-of-escapes": repeated("%25", f"\t{ID}.2\tOther\n", f"section\t{ID}.1\t"),
                         "empty-lines": repeated("\n")}
TEXTS: dict[str, Text] = {**{name: numbered(line.format(at=ID) + "\n") for name, line in FIELDS.items()}, **LONG}
ACTS = [kind for kind in FIELDS if kind != "comment"]
"""The kinds that `check` judges after the read, one line at a time or against another."""


def _judged(data: bytes) -> None:
    """Everything the file states, as its readers ask for it."""
    held = moves.parse(data)
    held.errors()
    _ = held.sections, held.confirmations, held.grants, held.drafts, held.named_drafts, held.adopts, held.released
    _ = held.relinks(lambda entry_id: None), held.relink_conflicts(lambda entry_id: None)


@pytest.mark.parametrize("kind", TEXTS)
def test_a_moves_file_of_four_times_the_bytes_takes_about_four_times_as_long(kind):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    assert_read_linear(_judged, TEXTS[kind], mark="# ", judged=JUDGED_SHORT)


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    with judged_in(tmp_path_factory.mktemp("moves-linear")) as made:
        yield made


@ON_LINUX
@pytest.mark.parametrize("kind", ACTS)
def test_check_of_a_moves_file_of_four_times_the_bytes_takes_about_four_times_as_long(judged, kind):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    with judged.held(moves.MOVES_FILE):
        assert_linear(judged.reading(moves.MOVES_FILE, mark="# "), lambda size: TEXTS[kind](size).encode("utf-8"), judged=JUDGED_SHORT)


@ON_LINUX
@pytest.mark.parametrize("kind", ACTS)
def test_the_answer_on_a_moves_file_of_four_times_the_bytes_is_at_most_five_times_as_long(judged, kind):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    lengths = []
    with judged.held(moves.MOVES_FILE):
        for size in (4_000, 16_000):
            judged.write(moves.MOVES_FILE, TEXTS[kind](size).encode("utf-8"))
            _, code, said = judged.run("check", "--json")
            assert code in (0, 1), said[-2000:]
            lengths.append(len(said))
    assert lengths[1] <= 5 * lengths[0], f"{lengths[0]} bytes, then {lengths[1]}"
