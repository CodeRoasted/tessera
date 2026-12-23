"""The release train's checks of the version a commit states (ADR-32.2.6).

    python3 ci/release_version.py
    python3 ci/release_version.py --release v<version>

With no argument it is the default branch's gate (AC-402): a commit whose `pyproject.toml` states a release version,
one with no local segment (`+…`), a development release `0.1.0.dev1` included, passes only when the tag
`v<version>` marks that commit. Every other commit states `<B>+unreleased`, where `B` is the version of the release
tag nearest on its history, or `0.1.0.dev0` before the first release: a refusal names that version. A commit that
stated a release's number with no tag on it would build a wheel whose number PyPI holds, or will hold, for other
code, and whose `see:` lines name the pages of another commit.

With `--release v<version>` it is the release workflow's check of the tagged commit (AC-588): it passes only when
that commit states exactly `<version>`, the version has no local segment, the tag `v<version>` marks the commit, the
cloud plugin's `version` is `<version>` with its server's arguments starting `--from tessr==<version>`, and the
project's server file `.mcp.json` declares the server `tessera` run as the cloud plugin runs it, the same command and
arguments (ADR-12.2). It names the first of those that fails.

It judges `HEAD` of the repository it runs in, the files as `HEAD` commits them and the tags that repository holds.
Tessera's own workflows run it after a full-history checkout, which brings every tag; the gate refuses to judge a
shallow repository, since it may lack the nearest tag (exit 2).

What a release is comes from the package itself (`tessr.foundation.words.released`), read from the `src/` beside this
script, so the gate and the `see:` line never disagree. Exit 0: passes. Exit 1: refused, naming what to change.
Exit 2: the repository or the argument cannot be judged."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tessr.foundation.words import released

FIRST_DEVELOPMENT = "0.1.0.dev0"
"""The version every commit states before the first release, with the local segment `+unreleased` (ADR-32.2.6)."""
UNRELEASED = "+unreleased"
"""The local segment of every commit but a release commit (ADR-32.2.6)."""
CLOUD_MANIFEST = ".claude/plugins/tessera-cloud/.claude-plugin/plugin.json"
"""The cloud plugin's manifest, whose `version` and `--from tessr==<version>` a release commit moves (AC-588)."""
CLOUD_SERVER = "tessera"
"""The cloud plugin's one MCP server, the one whose arguments name what uvx installs."""
PROJECT_SERVERS = ".mcp.json"
"""The project's server file, which a hosted session starts beside the plugin (ADR-12.2): its server `CLOUD_SERVER` is
the cloud plugin's, moved by the same release commit."""
USAGE = "release version: usage: python3 ci/release_version.py [--release v<version>]"
RELEASE_TAGS = "v[0-9]*"
"""The release tags, as git's `--match` and the release workflow's trigger read them: v and a digit, so a tag such as
`vendor-x` is never taken for a release."""
RELEASE_TAG = re.compile(r"v[0-9]")


class Unjudged(Exception):
    """The repository cannot be judged: exit 2, with this message."""


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


def head_commit() -> str:
    head = git("rev-parse", "--verify", "HEAD^{commit}")
    if head.returncode != 0:
        raise Unjudged(f"release version: HEAD names no commit: {head.stderr.strip()}")
    return head.stdout.strip()


def committed(path: str) -> str:
    """`path` as HEAD commits it."""
    shown = git("show", f"HEAD:{path}")
    if shown.returncode != 0:
        raise Unjudged(f"release version: HEAD holds no {path}: {shown.stderr.strip()}")
    return shown.stdout


def stated_version() -> str:
    try:
        return tomllib.loads(committed("pyproject.toml"))["project"]["version"]
    except (tomllib.TOMLDecodeError, KeyError, TypeError) as error:
        raise Unjudged(f"release version: HEAD's pyproject.toml states no [project] version: {error!r}") from None


def tagged(tag: str) -> str | None:
    """The commit the tag `tag` marks, or None when the repository holds no such tag."""
    found = git("rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}")
    return found.stdout.strip() if found.returncode == 0 else None


def last_release() -> str:
    """The version of the release tag nearest on HEAD's history, or `FIRST_DEVELOPMENT` when it holds none."""
    nearest = git("describe", "--tags", "--match", RELEASE_TAGS, "--abbrev=0", "HEAD")
    return nearest.stdout.strip().removeprefix("v") if nearest.returncode == 0 else FIRST_DEVELOPMENT


def gate() -> tuple[int, str]:
    """The default branch's gate (AC-402)."""
    shallow = git("rev-parse", "--is-shallow-repository")
    if shallow.returncode != 0:
        raise Unjudged(f"release version: not a git repository: {shallow.stderr.strip()}")
    if shallow.stdout.strip() == "true":
        raise Unjudged("release version: the checkout is shallow, so it may lack the release tags; check out with "
                       "fetch-depth: 0")
    commit = head_commit()
    version = stated_version()
    if not released(version):
        return 0, f"release version: {version} is a local version; passes"
    tag = f"v{version}"
    target = tagged(tag)
    if target == commit:
        return 0, f"release version: {version} is the release tag {tag} marks, this commit; passes"
    if target is not None:
        return 1, (f"release version: pyproject.toml states {version}, released as tag {tag} at {target[:12]}, and "
                   f"this commit {commit[:12]} is another; state {version}{UNRELEASED} in [project] version")
    return 1, (f"release version: pyproject.toml states {version}, and no tag {tag} marks this commit {commit[:12]}; "
               f"state {last_release()}{UNRELEASED} in [project] version")


def release(tag: str) -> tuple[int, str]:
    """The release workflow's check of the commit `tag` marks, checked out as HEAD (AC-588)."""
    version = tag.removeprefix("v")
    commit = head_commit()
    stated = stated_version()
    if stated != version:
        return 1, (f"release version: refused: this commit states {stated}, and the tag {tag} names {version}; "
                   "nothing is published")
    if not released(version):
        return 1, (f"release version: refused: {version} has a local segment, which PyPI refuses; nothing is "
                   "published")
    target = tagged(tag)
    if target is None:
        return 1, f"release version: refused: no tag {tag} marks this commit {commit[:12]}; nothing is published"
    if target != commit:
        return 1, (f"release version: refused: the tag {tag} marks {target[:12]}, not this commit {commit[:12]}; "
                   "nothing is published")
    try:
        manifest = json.loads(committed(CLOUD_MANIFEST))
        pinned, server = manifest["version"], manifest["mcpServers"][CLOUD_SERVER]
        started = list(server["args"][:2])
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise Unjudged(f"release version: HEAD's {CLOUD_MANIFEST} names no version and no {CLOUD_SERVER} server "
                       f"arguments: {error!r}") from None
    expected = ["--from", f"tessr=={version}"]
    if pinned != version or started != expected:
        return 1, (f"release version: refused: the cloud plugin's {CLOUD_MANIFEST} states version {pinned} and starts "
                   f"its server with {' '.join(map(str, started))}; a release of {version} states version {version} "
                   f"and starts it with {' '.join(expected)}; nothing is published")
    try:
        project = json.loads(committed(PROJECT_SERVERS))["mcpServers"][CLOUD_SERVER]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise Unjudged(f"release version: HEAD's {PROJECT_SERVERS} declares no {CLOUD_SERVER} server: "
                       f"{error!r}") from None
    if project != server:
        return 1, (f"release version: refused: {PROJECT_SERVERS} runs its {CLOUD_SERVER} server as "
                   f"{json.dumps(project, sort_keys=True)}, and the cloud plugin as "
                   f"{json.dumps(server, sort_keys=True)}; a release states the same server in both; nothing is "
                   "published")
    return 0, (f"release version: {tag} marks this commit, which states {version}, and the cloud plugin and "
               f"{PROJECT_SERVERS} pin tessr=={version}; passes")


def main(argv: list[str]) -> int:
    try:
        if not argv:
            code, said = gate()
        elif len(argv) == 2 and argv[0] == "--release" and RELEASE_TAG.match(argv[1]):
            code, said = release(argv[1])
        else:
            code, said = 2, USAGE
    except Unjudged as unjudged:
        code, said = 2, str(unjudged)
    print(said)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
