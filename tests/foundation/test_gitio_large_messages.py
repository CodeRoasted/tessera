"""The commits that a text of git's lists are read by their headers: the memory of the reader does not grow with the messages
that a stranger gave them (ADR-draft-32c1f8-13.2.2)."""

from __future__ import annotations

import sys
from pathlib import Path

from support.world import SRC, run_bounded, write_lf

COMMITS, SIZE = 24, 12_000_000
"""Messages of one letter: git packs all of them in a few hundred kilobytes."""
MOST_MORE = 30 * 1024 * 1024
READER = """
import sys, tracemalloc
from pathlib import Path
from tessr.foundation.gitio import Git, squash_waiting
git = Git(Path(sys.argv[1]))
tracemalloc.start()
found = squash_waiting(git)
print(len(found.tips), tracemalloc.get_traced_memory()[1])
"""
"""What the reader holds, counted by Python itself: the most memory of a process, as the system tells it, begins at that of
the process that started it."""


def peak(world, name: str, size: int) -> int:
    """The most bytes that a process holds which reads a text naming `COMMITS` commits whose messages are of `size` bytes."""
    repo: Path = world.repo(name)
    world.git(repo, "commit", "-q", "--allow-empty", "-m", "root")
    stream = b"".join(b"commit refs/heads/b%d\ncommitter T <t@example.invalid> 1750000000 +0000\ndata %d\n%s\nfrom refs/heads/main\n"
                      % (number, size, b"%05d" % number + b"a" * (size - 5)) for number in range(COMMITS))
    assert run_bounded(["git", "-c", "fastimport.unpackLimit=0", "fast-import", "--quiet"], cwd=repo, env=world.env,
                       input=stream, capture_output=True).returncode == 0
    commits = world.git(repo, "for-each-ref", "--format=%(objectname)", "refs/heads/b*").split()
    write_lf(repo / ".git/SQUASH_MSG", "Squashed commit of the following:\n" + "".join(
        f"\ncommit {commit}\n\n    work\n" for commit in commits))
    done = run_bounded([sys.executable, "-c", READER, str(repo)], cwd=repo, env={**world.env, "PYTHONPATH": str(SRC)},
                       capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-2000:]
    tips, most = done.stdout.split()
    assert int(tips) == COMMITS
    return int(most)


def test_the_memory_of_a_text_that_lists_commits_does_not_grow_with_their_messages(world):
    # refs: AC-draft-b5b3dd-1, ADR-draft-32c1f8-13.2.2
    small, large = peak(world, "small", 100), peak(world, "large", SIZE)
    print(f"{small // 1024 ** 2} MB, then {large // 1024 ** 2} MB")
    assert large - small < MOST_MORE, f"{COMMITS} messages of {SIZE} bytes hold {(large - small) // 1024 ** 2} MB more"
