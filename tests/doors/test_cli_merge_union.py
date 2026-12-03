"""AC-316: `tessr setup converge` writes a `merge=union` line in the root `.gitattributes`, inside one block, for each
file of a File registry of table rows and of the Global registry, and none for a File registry of heading rows; its
`next:` names the commit of `.gitattributes` while the file is not committed as written (ADR-26.2.18)."""

from __future__ import annotations

from pathlib import Path

from support.union import (BLOCK, COMMIT_NEXT, REGISTRIES, SEEDS, git_run, landed_remote, shown,
                           union_remote)
from support.world import write_lf

ATTRIBUTES = ".gitattributes"
DID = ["wrote union merge lex docs/glossary.md", "wrote union merge risk docs/risks.md",
       "wrote union merge lexicon docs/names.md"]


def attribute(world, repo: Path, path: str) -> str:
    """The `merge` attribute git reads for `path` in `repo`'s checkout."""
    return world.git(repo, "check-attr", "merge", "--", path).rsplit(": ", 1)[1]


def test_ac316_converge_writes_the_block_names_its_commit_and_then_its_push(world):
    remote, _ = union_remote(world)
    repo = world.clone(remote, "clone")
    planned = world.tessr(repo, "setup", "converge", "--plan")
    assert (planned.code, planned.out.splitlines()[:-1]) == (0, [line.replace("wrote", "would write", 1) for line in DID]), \
        shown(planned)
    assert planned.out.splitlines()[-1].startswith("configuration: "), shown(planned)
    assert not (repo / ATTRIBUTES).exists(), "the plan wrote .gitattributes"
    done = world.tessr(repo, "setup", "converge")
    assert (done.code, done.out.splitlines()) == (0, [*DID, f"next: {COMMIT_NEXT}"]), shown(done)
    assert (repo / ATTRIBUTES).read_bytes() == BLOCK.encode("utf-8"), (repo / ATTRIBUTES).read_bytes()
    assert [attribute(world, repo, path) for path in ("docs/glossary.md", "docs/names.md", "docs/risks.md")] == \
        ["union"] * 3
    assert attribute(world, repo, "docs/tasks.md") == "unspecified", "a file of heading rows merges by union"
    again = world.tessr(repo, "setup", "converge")
    assert (again.code, again.out.splitlines()) == (0, ["converged: no action", f"next: {COMMIT_NEXT}"]), shown(again)
    assert (repo / ATTRIBUTES).read_bytes() == BLOCK.encode("utf-8"), "a second run rewrote .gitattributes"
    answer = world.tessr(repo, "setup", "converge", "--json")
    assert (answer.json()["actions"], answer.json()["next"]) == ([], COMMIT_NEXT), shown(answer)
    world.git(repo, "add", ATTRIBUTES)
    world.git(repo, "commit", "-q", "-m", "Merge registry rows by union")
    committed = world.tessr(repo, "setup", "converge")
    assert committed.out.splitlines() == ["converged: no action", "next: git push origin main"], shown(committed)
    world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "fetch", "-q", "origin")
    pushed = world.tessr(repo, "setup", "converge")
    assert pushed.out.splitlines() == ["converged: no action"], shown(pushed)
    assert world.tessr(repo, "setup", "converge", "--json").json()["next"] is None


def test_ac316_lines_outside_the_block_are_kept_and_a_removed_line_comes_back(world):
    remote, _ = union_remote(world, attributes="* text=auto eol=lf\n")
    repo = world.clone(remote, "clone")
    done = world.tessr(repo, "setup", "converge")
    assert (done.code, done.out.splitlines()) == (0, [*DID, f"next: {COMMIT_NEXT}"]), shown(done)
    assert (repo / ATTRIBUTES).read_text("utf-8") == "* text=auto eol=lf\n\n" + BLOCK
    write_lf(repo / ATTRIBUTES, "* text=auto eol=lf\n\n" + BLOCK.replace("/docs/risks.md merge=union\n", "")
             + "/docs/risks.md merge=ours\n")
    back = world.tessr(repo, "setup", "converge")
    assert (back.code, back.out.splitlines()[0]) == (0, "wrote union merge risk docs/risks.md"), shown(back)
    assert (repo / ATTRIBUTES).read_text("utf-8") == "* text=auto eol=lf\n\n" + BLOCK + "/docs/risks.md merge=ours\n"
    assert attribute(world, repo, "docs/risks.md") == "ours", "the project's own line after the block lost"
    assert back.out.splitlines()[-1] == "next: commit .gitattributes, then land it on main", shown(back)


SPECIAL = REGISTRIES.replace('path = "docs/risks.md"', 'path = "docs/my risks.md"').replace(
    'path = "docs/glossary.md"', 'path = "docs/x[1].md"')


def test_ac316_a_path_git_reads_as_a_pattern_or_quotes_is_written_so_it_matches_itself_alone(world):
    seeds = {("docs/my risks.md" if rel == "docs/risks.md" else "docs/x[1].md" if rel == "docs/glossary.md" else rel):
             text for rel, text in SEEDS.items()}
    remote, _ = union_remote(world, SPECIAL, seeds)
    repo = world.clone(remote, "clone")
    done = world.tessr(repo, "setup", "converge")
    assert done.code == 0, shown(done)
    text = (repo / ATTRIBUTES).read_text("utf-8")
    assert '"/docs/my risks.md" merge=union\n' in text and "/docs/x\\[1\\].md merge=union\n" in text, text
    assert [attribute(world, repo, path) for path in ("docs/my risks.md", "docs/x[1].md", "docs/x1.md")] == \
        ["union", "union", "unspecified"]


def test_ac316_a_mint_never_writes_the_block(world):
    remote, _ = union_remote(world)
    repo = world.clone(remote, "clone")
    minted = world.tessr(repo, "mint", "risk", "Vendor lock-in")
    assert minted.code == 0, shown(minted)
    assert not (repo / ATTRIBUTES).exists(), "a mint wrote .gitattributes"


def test_ac316_init_ends_with_the_commit_of_the_block(world):
    remote, _ = union_remote(world)
    repo = world.clone(remote, "clone")
    result = world.tessr(repo, "init", "--defaults")
    assert result.code == 0 and result.out.splitlines()[-1] == f"next: {COMMIT_NEXT}", shown(result)
    assert "next: tessr setup agents" not in result.out, shown(result)
    answer = world.tessr(repo, "init", "--json")
    assert answer.json()["next"] == COMMIT_NEXT, shown(answer)


def two_clones(world, tmp_path) -> tuple[Path, Path, dict[str, str]]:
    remote, env = landed_remote(world, tmp_path)
    first, second = world.clone(remote, "first"), world.clone(remote, "second")
    for repo in (first, second):
        world.git(repo, "config", "pull.rebase", "false")
    return first, second, env


def test_ac316_two_clones_minting_table_rows_merge_with_no_conflict(world, tmp_path):
    first, second, env = two_clones(world, tmp_path)
    for repo, word in ((first, "Alpha"), (second, "Beta")):
        for argv in (("risk", f"{word} risk"), ("lex", f"{word} term"), ("lexicon", f"{word} name")):
            minted = world.tessr(repo, "mint", *argv)
            assert minted.code == 0, shown(minted)
        world.commit_all(repo, f"{word} rows")
    world.git(first, "push", "-q", "origin", "main")
    pulled = git_run(second, env, "pull", "--no-edit", "origin", "main")
    assert pulled.returncode == 0 and "CONFLICT" not in pulled.stdout, pulled
    for rel, rows in (("docs/risks.md", ("Alpha risk", "Beta risk")), ("docs/glossary.md", ("Alpha term", "Beta term")),
                      ("docs/names.md", ("Alpha name", "Beta name"))):
        text = (second / rel).read_text("utf-8")
        assert all(f" {row} |" in text for row in rows), (rel, text)
    checked = world.tessr(second, "check")
    assert checked.code == 0, shown(checked)


def test_ac316_two_clones_minting_heading_rows_still_conflict(world, tmp_path):
    first, second, env = two_clones(world, tmp_path)
    for repo, word in ((first, "Alpha"), (second, "Beta")):
        assert world.tessr(repo, "mint", "tasks", f"{word} task").code == 0
        world.commit_all(repo, f"{word} task")
    world.git(first, "push", "-q", "origin", "main")
    pulled = git_run(second, env, "pull", "--no-edit", "origin", "main")
    assert pulled.returncode == 1 and "CONFLICT (content): Merge conflict in docs/tasks.md" in pulled.stdout, pulled
