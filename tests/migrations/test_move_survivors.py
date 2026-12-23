"""What `tessr registry move --template` leaves where it is: the files beside an Entry whose new name has no directory,
and a link to a directory that keeps a file."""

from __future__ import annotations

from support.move import GUIDE_REGISTRIES, guide_repo, write
from support.world import local_repo_with


def test_ac131_a_template_without_a_directory_part_leaves_the_files_beside_each_entry(world):
    # refs: AC-131
    registries = GUIDE_REGISTRIES.replace('file_name = "user-guide-{n:03}-{title}.md"',
                                          'file_name = "{n}-{title}/README.md"')
    files = {"docs/registries/1-overview/README.md": "# GD-1 — Overview\n\nIntro.\n",
             "docs/registries/1-overview/fig.png": "an image\n"}
    repo = local_repo_with(world, files, registries, "flattened")
    assert world.tessr(repo, "adopt", "docs/registries").code == 0
    applied = world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md", "--json")
    assert applied.code == 0, applied.err
    assert applied.json()["moves"] == [
        {"from": "docs/registries/1-overview/README.md", "to": "docs/registries/001-overview.md"}], applied.out
    assert (repo / "docs/registries/1-overview/fig.png").is_file(), "the image is no Entry file: it stays"


def test_ac131_a_link_to_a_directory_that_keeps_a_file_is_not_rewritten(world):
    # refs: AC-131
    repo = guide_repo(world, "folder-link")
    write(repo, {"INDEX.md": "# Index\n\nThe [guide](docs/registries/) folder.\n"})
    world.commit_all(repo, "a link to the folder")
    plan = world.tessr(repo, "registry", "move", "guide", "--template", "{n:03}-{title}.md", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    assert [link["path"] for link in plan.json()["links"]] == ["README.md"], plan.out
