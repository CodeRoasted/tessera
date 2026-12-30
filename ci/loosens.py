"""Trial, never to land: what a pull request stops judging, said on its page by one workflow command. It reads the merge
commit that the checkout produced and its first parent, the Default branch, and no token."""

from __future__ import annotations

import os
import subprocess
import tomllib

from annotate import escaped
from tessr.config import judging
from tessr.config.config import state_from
from tessr.foundation.wire import REGISTRIES_FILE

LIMIT = 4096


def git(*words: str) -> bytes:
    return subprocess.run(["git", *words], check=True, capture_output=True).stdout


def text_of(parts: list[str]) -> str:
    """The number of the parts, then each whole part that fits, then how many are left."""
    head = f"{len(parts)} change{'' if len(parts) == 1 else 's'}: "
    for shown in range(len(parts), -1, -1):
        left = len(parts) - shown
        text = head + "; ".join([*parts[:shown], *([f"and {left} more, which tessr check prints"] if left else [])])
        if len(text) <= LIMIT:
            return text
    return head


def main() -> None:
    if len(git("rev-list", "--parents", "-n", "1", "HEAD").split()) < 3:
        return
    was, now = (tomllib.loads(git("show", f"{at}:{REGISTRIES_FILE}").decode()) for at in ("HEAD^1", "HEAD"))
    before, after = (state_from({REGISTRIES_FILE: made}, None, None) for made in (was, now))
    files = git("ls-tree", "-r", "-z", "--name-only", "HEAD").decode("utf-8", "surrogateescape").split("\0")[:-1]
    held = set(git("ls-tree", "-r", "-z", "--name-only", "HEAD^1").decode("utf-8", "surrogateescape").split("\0"))
    told = [str(less) for less in judging.judged_less(was, now, before, after, files, held.__contains__, lambda *_: 1)]
    if not told:
        return
    keys = list(dict.fromkeys(part.split(" ", 1)[0] for part in told))
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as out:
            out.write(f"stops-judging={len(told)} thing{'' if len(told) == 1 else 's'}: {', '.join(keys)[:60]}\n")
    item = told[0].split(" += ", 1)[-1].rsplit(" (", 1)[0]
    lines = git("show", f"HEAD:{REGISTRIES_FILE}").decode().splitlines()
    line = next((n for n, text in enumerate(lines, 1) if item in text), 1)
    print(f"::warning file={escaped(REGISTRIES_FILE, True)},line={line},title=this pull request stops judging::"
          f"{escaped(text_of(told), False)}")


if __name__ == "__main__":
    main()
