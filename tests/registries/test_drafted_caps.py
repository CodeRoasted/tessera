"""AC-594: a draft is judged by its Registry's caps as the Entry its grant would make. Each clause runs on
AC-453's repository (`support.drafted.drafted_fixture`) with a Registry `notes` added: P, where NOTE-1 holds 600
bytes; B, `notes` under `enforce = "new"`, `max_bytes = 400` and `max_sections = 3`, and a heading-row Registry `tasks`
under `max_bytes = 400`; then `policy.draft = "all"` landed, and clone A on the branch `work`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.capped import TITLE_COLUMN, block, count, entry, names, names_no_baseline
from support.drafted import drafted_fixture
from support.restore import land
from support.view import ok
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

NOTES = ('\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n'
         '\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n'
         '\n[registries.tasks]\nprefix = "JOB"\ntitle = "Tasks"\ncounter_start = 1\n'
         '\n[registries.tasks.storage]\nkind = "file"\npath = "docs/tasks.md"\n'
         '\n[registries.tasks.rows]\non = "heading"\nlevel = 2\n')
CAPS = ('\n[registries.notes.shape]\nenforce = "new"\nmax_bytes = 400\nmax_sections = 3\n'
        '\n[registries.tasks.shape]\nenforce = "new"\nmax_bytes = 400\n')
SECTIONS = (block("## Context", 150), block("## Notes", 150))
"""NOTE-1's two sections, which a draft copies."""


def insert(config: Path, text: str) -> None:
    write_lf(config, config.read_text("utf-8").replace("\n[global]\n", text + "\n[global]\n", 1))


def capped(world) -> tuple[Path, Path, str]:
    """The criterion's repository: the remote, clone A on `work`, and NOTE-1's path."""
    remote, a = drafted_fixture(world)
    config = a / ".tessera/registries.toml"
    insert(config, NOTES)
    write_lf(a / "docs/tasks.md", "# Tasks\n")
    land(world, a, "notes and tasks")
    ok(world.tessr(a, "setup", "converge"), "converge")
    note = ok(world.tessr(a, "mint", "notes", "One", "--json"), "mint NOTE-1").json()["path"]
    write_lf(a / note, entry("# NOTE-1 — One", 600, *SECTIONS))
    land(world, a, "P: NOTE-1 of 600 bytes")
    insert(config, CAPS)
    land(world, a, "B: the caps, on new entries")
    write_lf(config, config.read_text("utf-8") + '\n[policy]\ndraft = "all"\n')
    land(world, a, "draft every act")
    world.git(a, "checkout", "-q", "-b", "work")
    return remote, a, note


def errors_of(result) -> list[dict]:
    payload = result.json()
    assert "errors" in payload, f"expected a check outcome, got {payload}"
    return payload["errors"]


def staged(world, a: Path, rel: str, text: str):
    write_lf(a / rel, text)
    world.git(a, "add", "-A")
    return world.tessr(a, "check", "--tree", "staged", "--json")


def drafted(world, a: Path, registry: str, title: str) -> dict:
    minted = ok(world.tessr(a, "mint", registry, title, "--json"), f"mint {registry}").json()
    assert minted["provisional"] is True, minted
    return minted


def test_ac594_a_draft_of_401_bytes_is_refused_at_400_naming_no_baseline_and_its_plan_prints_no_digest(world):
    _, a, _ = capped(world)
    draft = drafted(world, a, "notes", "Draft")
    refused = staged(world, a, draft["path"], entry(f"# {draft['id']} — Draft", 401))
    at_title = f"{draft['path']}:1:{TITLE_COLUMN}"
    assert (refused.code, [(e["code"], e["location"]) for e in errors_of(refused)]) == \
        (1, [("E-SHAPE-BYTES", at_title)]), refused.out
    error = errors_of(refused)[0]
    assert names(error, 400, 401) and names_no_baseline(error, 600), error
    plan = world.tessr(a, "draft", "stop", "--plan")
    assert plan.code == 1 and "tessr: error[E-DRAFT-FINDINGS]: " in plan.err, plan.err
    assert "digest" not in plan.out.lower(), plan.out


def test_ac594_a_draft_of_400_bytes_and_three_sections_passes_and_its_plan_prints(world):
    _, a, _ = capped(world)
    draft = drafted(world, a, "notes", "Draft")
    text = entry(f"# {draft['id']} — Draft", 400, *(block(f"## Part {k}", 60) for k in range(1, 4)))
    passed = staged(world, a, draft["path"], text)
    assert (passed.code, errors_of(passed)) == (0, []), passed.out
    plan = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()
    assert plan["sync"]["digest"], plan


def test_a_draft_holding_an_exact_copy_of_an_old_entry_passes_and_is_new_once_a_byte_changes(world):
    # refs: AC-594, AC-draft-26e73e-2
    _, a, note = capped(world)
    draft = drafted(world, a, "notes", "Draft")
    copy = (a / note).read_text("utf-8")
    at_title = f"{draft['path']}:1:{TITLE_COLUMN}"
    shaped = [e for e in errors_of(staged(world, a, draft["path"], copy)) if e["code"].startswith("E-SHAPE-")]
    assert shaped == [], shaped
    changed = copy.replace("pp", "qp", 1)
    assert count(changed) == count(copy) == 600 and changed != copy
    shaped = [e for e in errors_of(staged(world, a, draft["path"], changed)) if e["code"].startswith("E-SHAPE-")]
    assert [(e["code"], e["location"]) for e in shaped] == [("E-SHAPE-BYTES", at_title)], shaped
    assert names(shaped[0], 400, 600) and names_no_baseline(shaped[0]), shaped


def test_a_draft_holding_the_text_of_an_old_entry_under_a_title_of_its_own_is_new(world):
    # refs: AC-594
    _, a, note = capped(world)
    draft = drafted(world, a, "notes", "Draft")
    text = entry(f"# {draft['id']} — Draft", 600, *SECTIONS)
    assert text.split("\n", 1)[1].replace("p", "") == (a / note).read_text("utf-8").split("\n", 1)[1].replace("p", "")
    refused = staged(world, a, draft["path"], text)
    assert [(e["code"], e["location"]) for e in errors_of(refused)] == \
        [("E-SHAPE-BYTES", f"{draft['path']}:1:{TITLE_COLUMN}")], refused.out
    error = errors_of(refused)[0]
    assert names(error, 400, 600) and names_no_baseline(error), error


@pytest.mark.parametrize("size", [400, 401])
def test_ac594_a_drafted_heading_row_is_judged_the_same_way(world, size):
    _, a, _ = capped(world)
    draft = drafted(world, a, "tasks", "Row")
    tasks = (a / "docs/tasks.md").read_text("utf-8")
    heading = next(line for line in tasks.split("\n") if line.startswith(f"## {draft['id']}"))
    text = tasks.replace(heading, entry(heading, size).rstrip("\n"), 1)
    judged = staged(world, a, "docs/tasks.md", text)
    if size == 400:
        assert (judged.code, errors_of(judged)) == (0, []), judged.out
        return
    line = text.split("\n").index(heading) + 1
    assert (judged.code, [(e["code"], e["location"]) for e in errors_of(judged)]) == \
        (1, [("E-SHAPE-BYTES", f"docs/tasks.md:{line}:4")]), judged.out
    assert names(errors_of(judged)[0], 400, 401) and names_no_baseline(errors_of(judged)[0]), judged.out


def test_ac594_a_root_commit_staged_with_a_draft_of_600_bytes_is_its_adoption_and_no_cap_refuses_it(world):
    """The root commit, staged and not landed, declares `notes` under the caps and holds a draft of 600 bytes, named
    by a Provisional id as clone A's mint writes it: the tree stands for the adoption commit (AC-439), every Entry is
    old, the draft included, so `check --tree staged` reports no `E-SHAPE-BYTES` and no `E-SHAPE-SECTIONS` for it, and
    its findings are those of the same tree with the caps removed."""
    _, a, _ = capped(world)
    draft = drafted(world, a, "notes", "Draft")
    text = entry(f"# {draft['id']} — Draft", 600, *(block(f"## Part {k}", 100) for k in range(1, 5)))
    assert count(text) == 600
    shape = CAPS.split("\n[registries.tasks.shape]")[0]
    head = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "rooted"\n' + NOTES.split("\n[registries.tasks]")[0]
    tail = '\n[policy]\ndraft = "all"\n'
    repo = world.repo("rooted")
    world.write_config(repo, head + shape + tail, remote="")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / draft["path"], text)
    world.git(repo, "add", "-A")
    capped_tree = world.tessr(repo, "check", "--tree", "staged", "--json")
    with_caps = sorted((e["code"], e["location"]) for e in errors_of(capped_tree))
    assert not [f for f in with_caps if f[0] in ("E-SHAPE-BYTES", "E-SHAPE-SECTIONS")], capped_tree.out
    world.write_config(repo, head + shape.replace("max_bytes = 400\n", "").replace("max_sections = 3\n", "") + tail,
                       remote="")
    world.git(repo, "add", "-A")
    uncapped = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (capped_tree.code, with_caps) == (uncapped.code, sorted((e["code"], e["location"]) for e in errors_of(uncapped))), \
        f"with the caps:\n{capped_tree.out}\nwithout them:\n{uncapped.out}"
