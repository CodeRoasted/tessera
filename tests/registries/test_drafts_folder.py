"""A draft of a Registry over several folders: it stands in the folder its mint named, a person may move it anywhere
below the storage path, and its number is written where it stands then. Red until the mark `**/` is built: `tessr
init` refuses the configuration, rule T5. On main a draft moved one folder down is forgotten in silence."""

from __future__ import annotations

import pytest

from support.folders import (OLD, Project, first_fixture, keps, located, ok, project, shown, text)


def drafted(made: Project, folder: str = "keps/sig-a") -> str:
    """The path of a new draft, `Pod widget`, minted in `folder`."""
    minted = ok(made.tessr("mint", "keps", "Pod widget", "--in", folder, "--provisional", "--json")).json()
    assert minted["provisional"] and minted["path"] == f"{folder}/{minted['id']}.md", minted
    assert (made.clone / minted["path"]).is_file()
    return minted["path"]


def moved(made: Project, path: str, folder: str) -> str:
    (made.clone / folder).mkdir(parents=True, exist_ok=True)
    made.git("add", path)
    target = f"{folder}/{path.rsplit('/', 1)[1]}"
    made.git("mv", path, target)
    return target


def test_a_draft_is_granted_in_the_folder_it_was_minted_in(world):
    # refs: AC-draft-7a1c9d-6
    made = first_fixture(world)
    draft = drafted(made)
    ok(made.tessr("sync"))
    assert (made.clone / "keps/sig-a/6-pod-widget/README.md").is_file(), sorted(made.files())
    assert not (made.clone / draft).exists() and made.counter() == 6


@pytest.mark.parametrize("folder", ["keps/sig-b/addons", "keps", "keps/sig-a/2-two", "keps/sig-new/wg"])
def test_a_draft_that_a_person_moves_is_named_where_it_stands_and_granted_there(world, folder):
    # refs: AC-draft-7a1c9d-6
    made = first_fixture(world)
    draft = moved(made, drafted(made), folder)
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and located(judged) == [("E-CITE-PROVISIONAL", draft)], shown(judged)
    planned = ok(made.tessr("sync", "--plan"))
    assert "nothing to sync" not in planned.out and f"KEP-6 {folder}/6-pod-widget/README.md" in planned.out, \
        shown(planned)
    ok(made.tessr("sync"))
    assert (made.clone / folder / "6-pod-widget/README.md").is_file(), sorted(made.files())
    assert not (made.clone / draft).exists()


def test_a_draft_moved_where_exclude_applies_is_refused_before_any_grant(world):
    # refs: AC-draft-7a1c9d-6
    made = first_fixture(world)
    draft = moved(made, drafted(made), "keps/20200309-x")
    planned = made.tessr("sync", "--plan")
    assert "nothing to sync" not in planned.out, shown(planned)
    refused = made.tessr("sync")
    assert refused.code == 1 and draft in refused.err and OLD in refused.err, shown(refused)
    assert made.counter() == 5, "a refused draft took a number"
    assert (made.clone / draft).is_file()


def test_without_the_mark_a_draft_is_read_directly_under_the_storage_path_alone(world):
    # refs: AC-draft-7a1c9d-6
    """A guard of what stands: green on main."""
    made = project(world, keps("{n}-{title}.md"), {"keps/1-one.md": text("One")})
    made.init()
    minted = ok(made.tessr("mint", "keps", "Pod widget", "--provisional", "--json")).json()
    planned = ok(made.tessr("sync", "--plan"))
    assert "KEP-2 keps/2-pod-widget.md" in planned.out, shown(planned)
    moved(made, minted["path"], "keps/sub")
    assert "nothing to sync" in ok(made.tessr("sync", "--plan")).out.splitlines()
