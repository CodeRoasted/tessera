"""AC-363's clause on a remote that moved: a completion lists the numbers the clone's view holds, and brings no other."""

from __future__ import annotations

import sys

from support.world import SRC, WAIT_SECONDS, path_first, run_bounded, write_sitecustomize


def test_a_completion_lists_the_ids_of_the_view_and_fetches_none_the_remote_granted_since(world):
    # refs: AC-363
    remote = world.seeded_remote()
    clone, other = world.clone(remote, "a"), world.clone(remote, "b")
    assert world.tessr(clone, "mint", "dec", "One").code == 0
    refs = world.git(clone, "for-each-ref")
    assert world.tessr(other, "mint", "dec", "Two").code == 0
    unhurried = world.root / "unhurried"
    unhurried.mkdir()
    write_sitecustomize(unhurried, "import tessr.doors.completion\n"
                                   f"tessr.doors.completion.DEADLINE_SECONDS = {float(WAIT_SECONDS)}\n")
    done = run_bounded([sys.executable, "-m", "tessr", "system", "complete", "--", "brief", "DEC-"], cwd=clone,
                       env={**world.env, "PYTHONPATH": path_first(unhurried, str(SRC))}, capture_output=True,
                       encoding="utf-8")
    assert done.returncode == 0 and done.stdout.startswith("words "), done.stdout + done.stderr
    assert [line.split("\t")[0] for line in done.stdout.splitlines()[1:]] == ["DEC-1"], done.stdout
    assert world.git(clone, "for-each-ref") == refs, "a completion moved a ref"
