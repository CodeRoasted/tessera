"""What `tessr init` reads as evidence of a prefix: the citations of the corpus, never an example in a code block."""

from __future__ import annotations

from support.world import write_lf

PREFIX = "RFC"


def test_ids_in_a_code_block_propose_no_prefix(world):
    repo = world.repo("repo")
    for number in range(1, 6):
        path = repo / f"docs/decisions/{number:04}-choice-{number}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        write_lf(path, f"# Choice {number}\n\nText.\n")
    example = "\n".join(f"see {PREFIX}-{number:04}" for number in range(1, 5))
    write_lf(repo / "docs/guide.md", f"# Guide\n\nAnother project writes:\n\n```\n{example}\n```\n")
    world.commit_all(repo, "five decisions and a guide")
    planned = world.tessr(repo, "init", "--plan")
    assert planned.code == 0 and "docs/decisions" in planned.out, planned.out + planned.err
    assert PREFIX not in planned.out, planned.out
