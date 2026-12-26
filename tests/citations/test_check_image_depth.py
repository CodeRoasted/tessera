"""Images inside the text of one another: the 32 innermost are judged as images. One further out is no image and no link,
what it holds is read as text, and the file is refused."""

from __future__ import annotations

import pytest

from support.linear import HOLDERS, Judged

PATH = HOLDERS["markdown"][0]
DEAD = "REC-" + "999"


@pytest.mark.parametrize("deep", [32, 33, 34, 100])
def test_the_32_inner_images_are_judged_and_none_further_out(world, deep):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    opens, images = f"![{DEAD} ", max(0, deep - 32)
    judged = Judged(world)
    judged.write(PATH, (opens * deep + "a" + "".join(f"](gone{at}.md)" for at in range(deep)) + "\n").encode("ascii"))
    found = world.tessr(judged.repo, "check", "--json")
    assert found.code == 1, found.out + found.err
    placed: dict[str, list[int]] = {}
    for error in found.json()["errors"]:
        path, line, column = error["location"].split(":")
        assert (path, line) == (PATH, "1"), error
        placed.setdefault(error["code"], []).append(int(column))
    starts = [1 + len(opens) * at for at in range(deep)]
    assert placed == {"E-CITE-UNKNOWN": [start + 2 for start in starts], "E-LINK-TARGET": starts[images:],
                      **({"E-CHECK-DEPTH": [1]} if images else {})}, placed
