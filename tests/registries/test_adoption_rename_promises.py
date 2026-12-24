"""The rename `check` offers for a file whose name states a number the ledger already holds."""

from __future__ import annotations

from support.world import local_repo_with, write_lf


def test_the_number_of_a_retired_entry_whose_file_is_gone_is_not_offered_to_another_file(world):
    # refs: AC-174
    repo = local_repo_with(world, {"docs/dec/DEC-5.md": "# Five\n"}, name="gone")
    retired = world.tessr(repo, "retire", "--now", "DEC-5", "--reason", "obsolete", "--force")
    assert retired.code == 0, retired.err
    world.git(repo, "rm", "-q", "docs/dec/DEC-5.md")
    world.git(repo, "commit", "-q", "-m", "the retired file is deleted")
    (repo / "docs/dec").mkdir(exist_ok=True)
    write_lf(repo / "docs/dec/0005-use-kafka.md", "# Use Kafka\n")
    world.git(repo, "add", "docs/dec/0005-use-kafka.md")
    checked = world.tessr(repo, "check", "--json").json()
    offered = [item["next"] for item in checked["unfinished"] if item["location"] == "docs/dec/0005-use-kafka.md"]
    assert offered == ["to adopt it under the counter's next number, its name stating none: git mv "
                       "docs/dec/0005-use-kafka.md docs/dec/use-kafka.md && tessr adopt docs/dec/use-kafka.md --plan"], \
        checked["unfinished"]
