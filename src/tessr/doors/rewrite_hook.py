"""What `tessr system post-rewrite` asks of git alone before it asks the engine anything (ADR-26.2.18): which old tips
the rebase or the amend had, and whether anything the identity of a cited section reads differs between them and
`HEAD`."""

from __future__ import annotations

import tomllib

from ..foundation.errors import TesseraError, fail
from ..foundation.gitio import Git
from ..foundation.wire import REGISTRIES_FILE

COMMAND = "tessr system post-rewrite"
UNDERWAY = ("rebase-merge", "rebase-apply")
"""The folders git keeps while a rebase is in progress: the hook runs again when it ends."""


def no_commit() -> TesseraError:
    return fail("E-CLI-USAGE", COMMAND, "git gives this hook one line per rewritten commit, and none came: what the "
                "rebase or the amend moved is not checked", '"<old commit> <new commit>" lines on standard input',
                "nothing", "have the tool that runs this hook pass its standard input to the command")


def old_tips(git: Git, word: str, given: bytes) -> list[str]:
    """The heads of the old commits `given`, the hook's standard input, lists; none when nothing was rewritten, or when
    the amend is a step of a rebase still in progress. `E-CLI-USAGE` when it lists no commit at all."""
    pairs = [line.split()[:2] for line in given.decode("ascii", "replace").splitlines() if line.strip()]
    if not pairs:
        raise no_commit()
    old = [pair[0] for pair in pairs if pair[0] != pair[-1]]
    if not old or word == "amend" and any(git.git_path(name).is_dir() for name in UNDERWAY):
        return []
    return git.heads(old)


def judged_tips(git: Git, tips: list[str]) -> list[str]:
    """Those of `tips` for which `HEAD` can hold a moved Citation: that share its history, and between which and `HEAD`
    a commit of either side changes the configuration or a Registry's storage. None where `HEAD` holds no configuration;
    each one left where git alone cannot tell: a configuration this door cannot read, a shallow clone."""
    held = git.run("cat-file", "blob", f"HEAD:{REGISTRIES_FILE}")
    if held.returncode != 0:
        return []
    paths = _judged_paths(held.stdout)
    if git.is_shallow():
        return tips
    shared = [tip for tip in tips if git.shares_history(tip, "HEAD")]
    if paths is None:
        return shared
    return [tip for tip in shared
            if git.check("rev-list", "-1", "--full-history", "-m", f"{tip}...HEAD", "--", *paths).text.strip()]


def _judged_paths(configuration: bytes) -> list[str] | None:
    """`.tessera/` and each Registry's storage, as literal pathspecs from the root; None when the configuration does not
    say where they are."""
    try:
        registries = tomllib.loads(configuration.decode("utf-8")).get("registries", {})
        stored = [registry["storage"]["path"] for registry in registries.values()]
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, AttributeError, KeyError, TypeError):
        return None
    if not all(isinstance(path, str) and path for path in stored):
        return None
    return [f":(top,literal){path}" for path in (REGISTRIES_FILE.rsplit("/", 1)[0], *stored)]
