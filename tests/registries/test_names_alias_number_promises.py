"""AC-255: an alias added to a bound row is adopted under that row's number, whichever number was granted last."""

from __future__ import annotations

from support.names import NUMBER, counter, name_bindings, names_fixture
from support.world import write_lf


def test_an_alias_added_to_an_older_row_binds_to_that_rows_number_not_to_the_newest(world):
    # refs: AC-255
    repo = names_fixture(world)
    names = repo / "docs/names.md"
    text = names.read_text("utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| Registry |"))
    aliases, _, rest = row.removeprefix("| Registry |").partition("|")
    assert aliases.strip() == "" and NUMBER["Registry"] < counter(world, repo), row
    write_lf(names, text.replace(row, f"| Registry | Register |{rest}"))
    before = counter(world, repo)
    adopted = world.tessr(repo, "adopt", "docs/names.md#Registry", "--json")
    assert adopted.code == 0, adopted.out
    assert (name_bindings(world, repo)["Register"], counter(world, repo)) == ((NUMBER["Registry"], "active"), before)
