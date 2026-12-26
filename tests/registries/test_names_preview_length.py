"""The previews of an act on names, in `--json`: the text of a line stands once for each file, under the first of its
citations in column order, and each other names that one in `same_as`. So the answer is as long as the file that cites,
not as its square. The terminal prints each line whole."""

from __future__ import annotations

import pytest

from support.names import NAMES, names_fixture
from support.world import write_lf

A = "docs/a.md"
ANSWER = 5
"""How many times as long the answer on four times the bytes may be."""
SIZES = (2_000, 8_000)


def cited(world, repo, text: str) -> None:
    write_lf(repo / A, text)
    world.git(repo, "add", "-A")


def declared(repo, names: list[str]) -> None:
    text = (repo / NAMES).read_text(encoding="utf-8")
    write_lf(repo / NAMES, text + "".join(f"| {name} |  |  |\n" for name in names))


def previewed(world, repo, *argv: str) -> dict[int, tuple[str | None, str | None]]:
    """What the previews of `argv` say of line 3 of `A`, by column: `text`, and `same_as` where the item has it. An
    adoption gives them by the row that declares the names."""
    done = world.tessr(repo, *argv, "--json")
    assert done.code == 0, done.out + done.err
    names = [name for held in done.json()["names"] for name in held.get("names", [held])]
    items = [item for name in names for item in name["lines"] if (item["path"], item["line"]) == (A, 3)]
    assert len({item["column"] for item in items}) == len(items), items
    return {item["column"]: (item["text"], item.get("same_as")) for item in items}


def once(line: str, *columns: int) -> dict[int, tuple[str | None, str | None]]:
    """`line` under the first of `columns`, which each other names."""
    return {column: (line, None) if column == columns[0] else (None, f"3:{columns[0]}") for column in columns}


@pytest.mark.parametrize("line, columns", [("Gate, Gate", (1, 7)), ("It passes the Gate. Gate opens.", (15, 21))],
                         ids=["in-the-order-listed", "listed-after-another"])
def test_the_first_citation_of_a_line_has_its_text_and_each_later_one_names_it(world, line, columns):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    """Planned, then done. The terminal lists a sentence's start first, with the whole line at each."""
    repo = names_fixture(world)
    cited(world, repo, f"# A\n\n{line}\n")
    argv = ("mint", "global", "Gate")
    printed = world.tessr(repo, *argv, "--plan")
    assert printed.code == 0, printed.out + printed.err
    assert sorted(said.strip() for said in printed.out.splitlines() if said.strip().startswith(A)) == \
        sorted(f"{A}:3:{column}: {line}" for column in columns), printed.out
    assert previewed(world, repo, *argv, "--plan") == once(line, *columns)
    assert previewed(world, repo, *argv) == once(line, *columns)


def test_the_names_that_one_adoption_binds_share_the_text_of_a_line(world):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    repo = names_fixture(world)
    declared(repo, ["Gate", "Harbour"])
    line = "The Harbour, the Gate, the Harbour."
    cited(world, repo, f"# A\n\n{line}\n")
    assert previewed(world, repo, "adopt", NAMES, "--plan") == once(line, 5, 18, 28)
    assert previewed(world, repo, "adopt", NAMES) == once(line, 5, 18, 28)


@pytest.mark.parametrize("line, columns, argv", [("Harbour, Engine", (1, 10), ("Engine", "--by", "Harbour")),
                                                 ("AC, AC", (1, 5), ("AC", "--release"))], ids=["retired", "released"])
def test_the_retirement_of_a_name_gives_the_text_of_a_line_once(world, line, columns, argv):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    """The name that replaces a retired one is previewed after it, and shares its lines."""
    repo = names_fixture(world)
    if "--release" in argv:  # a release is of a name that no row declares any more
        rows = (repo / NAMES).read_text(encoding="utf-8")
        write_lf(repo / NAMES, rows.replace("| AC |", "|  |"))
    cited(world, repo, f"# A\n\n{line}\n")
    assert previewed(world, repo, "retire", "--name", *argv, "--plan") == once(line, *columns)
    assert previewed(world, repo, "retire", "--name", *argv, "--now") == once(line, *columns)


def test_the_plan_of_a_release_gives_the_text_of_a_line_once_beside_what_each_citation_becomes(world):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    repo = names_fixture(world)
    rows = (repo / NAMES).read_text(encoding="utf-8")
    write_lf(repo / NAMES, rows.replace("| AC |", "|  |"))
    cited(world, repo, "# A\n\nAC, AC, AC\n")
    plan = world.tessr(repo, "retire", "--name", "AC", "--release", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    later = plan.json()["release"]["lines"][1:]
    assert [(item["column"], item["text"], item.get("same_as")) for item in later] == \
        [(5, None, "3:1"), (9, None, "3:1")], plan.out


def names_of(size: int) -> list[str]:
    """Names of four letters that no text here holds otherwise, as many as fill `size` bytes of rows."""
    letters = "bcdfghjklm"
    return ["Q" + "".join(letters[number // 10 ** place % 10] for place in range(3)) for number in range(size // 14)]


@pytest.mark.parametrize("names", ["one", "many"])
def test_the_previews_on_four_times_the_bytes_are_at_most_five_times_as_long(world, names):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    repo, lengths = names_fixture(world), []
    rows = (repo / NAMES).read_text(encoding="utf-8")
    for size in SIZES:
        write_lf(repo / NAMES, rows)
        if names == "many":
            declared(repo, names_of(size))
            cited(world, repo, "# A\n\n" + ", ".join(names_of(size)) + "\n")
            argv = ("adopt", NAMES)
        else:
            cited(world, repo, "# A\n\n" + "Gate, " * (size // 6) + "\n")
            argv = ("mint", "global", "Gate")
        done = world.tessr(repo, *argv, "--plan", "--json")
        assert done.code == 0 and done.out.count(f'"{A}"') >= size // 14, done.out[-2000:] + done.err
        lengths.append(len(done.out))
    assert lengths[1] <= ANSWER * lengths[0], f"{lengths[0]} bytes, then {lengths[1]}"
