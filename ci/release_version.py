"""The release train's gate on the default branch (ADR-32.2.6, AC-402): a commit whose `pyproject.toml` states a release
version, one with neither a `.dev` segment nor a local segment (`+…`), is refused when the tag `v<version>` already
marks another commit. A release tags `v<version>` at the commit that states it, and the next commit states the next
version with `.dev0`; a later commit that still states the release would build a binary whose `see:` lines name the
release's pages, so this gate closes that window. A release version with no tag yet passes, as does any `.dev`
version, and so does the tagged commit itself.

    python3 ci/release_version.py

It judges `HEAD` of the repository it runs in: the `[project] version` of `pyproject.toml` as `HEAD` commits it, and
the tags that repository holds. Tessera's own workflow, `.github/workflows/tessera.yml`, runs it after a full-history
checkout, which brings every tag; a shallow repository may lack the tag, so it cannot be judged, and exits 2.

What a release is comes from the package itself (`tessr.doors.manual.released`), read from the `src/` beside this
script, so the gate and the `see:` line never disagree. Exit 0: passes. Exit 1: refused, naming the tag and the
version to state. Exit 2: the repository cannot be judged."""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tessr.doors.manual import released

RELEASE = re.compile(r"^(?:[0-9]+!)?([0-9]+(?:\.[0-9]+)*)")
"""A PEP 440 version's release segment, after its epoch if any."""


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


def next_development(version: str) -> str:
    """The `.dev0` version after the release `version`: its release segment with the last number raised by one, so
    `0.2.0` gives `0.2.1.dev0`, and a pre-release or post-release `0.2.0rc1` gives `0.2.1.dev0` as well."""
    match = RELEASE.match(version)
    if not match:
        return f"a .dev0 version later than {version}"
    numbers = match[1].split(".")
    numbers[-1] = str(int(numbers[-1]) + 1)
    return ".".join(numbers) + ".dev0"


def judge() -> tuple[int, str]:
    shallow = git("rev-parse", "--is-shallow-repository")
    if shallow.returncode != 0:
        return 2, f"release version: not a git repository: {shallow.stderr.strip()}"
    if shallow.stdout.strip() == "true":
        return 2, "release version: the checkout is shallow, so it may lack the release tags; check out with fetch-depth: 0"
    head = git("rev-parse", "--verify", "HEAD^{commit}")
    if head.returncode != 0:
        return 2, f"release version: HEAD names no commit: {head.stderr.strip()}"
    commit = head.stdout.strip()
    shown = git("show", "HEAD:pyproject.toml")
    if shown.returncode != 0:
        return 2, f"release version: HEAD holds no pyproject.toml: {shown.stderr.strip()}"
    try:
        version = tomllib.loads(shown.stdout)["project"]["version"]
    except (tomllib.TOMLDecodeError, KeyError, TypeError) as error:
        return 2, f"release version: HEAD's pyproject.toml states no [project] version: {error!r}"
    if not released(version):
        return 0, f"release version: {version} is a development version; passes"
    tag = f"v{version}"
    tagged = git("rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}")
    if tagged.returncode != 0:
        return 0, f"release version: {version} is a release with no tag {tag} yet; passes"
    target = tagged.stdout.strip()
    if target == commit:
        return 0, f"release version: {version} is the release tag {tag} marks, this commit; passes"
    return 1, (f"release version: pyproject.toml states {version}, released as tag {tag} at {target[:12]}, and this "
               f"commit {commit[:12]} is another; state {next_development(version)}, or any later .dev0, in "
               f"[project] version")


def main() -> int:
    code, said = judge()
    print(said)
    return code


if __name__ == "__main__":
    sys.exit(main())
