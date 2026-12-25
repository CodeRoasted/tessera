"""AC-562 (ADR-33.2.3 as amended, ADR-29.2.4): a scope's URL is an https or ssh URL or an absolute local path, and
reaches git after the end of its options.

The fixture is a bare repository `kb.git`, set up by `tessr init --defaults --preset decisions` and pushed, which holds
`kb`'s Ledgers at an absolute path; and a repository in remote mode, `cite`, set up so too, whose configuration declares
the scope `kb` at that path. Every `tessr` run that a case records goes through the recording `git`
(`support.recording_git`). Each value below is written as `[scopes.kb] url` in `cite`'s working tree, then judged by
`tessr setup validate --worktree`."""

from __future__ import annotations

import json
import os
from pathlib import Path

from support.recording_git import holding, marked, recording, remote_commands
from support.scopes import configured, initialised
from support.world import write_lf

SCOPE = "kb"
"""The fixture's scope, spelled apart from the Address a test document cites in it: this repository reads its tests'
text, and declares no such scope."""
EXPECTED = "an https or ssh URL, or an absolute local path"
AT_KEY = ".tessera/registries.toml#scopes.kb.url"
TEST_OPTION = "--tessr-test-option"
BELL = "https://example.invalid/k\x07b.git"
REFUSED = ("http://example.invalid/kb.git", "git://example.invalid/kb.git", "ftp://example.invalid/kb.git", "ext::sh",
           "fd::0", "helper::example.invalid/kb", "../kb.git", "kb.git", "~/kb.git", TEST_OPTION, "-x:kb.git",
           "git@-x:kb.git", "ssh://-x/kb.git", BELL)
"""The values AC-562 refuses, the https one with U+0007 inside it last."""


def kb_fixture(world) -> tuple[Path, Path]:
    """`kb.git`, with its Ledgers, and `cite`, declaring `[scopes.kb]` at `kb.git`'s absolute path, both pushed."""
    kb_remote, cite_remote = world.bare("kb.git"), world.bare("cite.git")
    initialised(world, kb_remote, "kb-clone")
    cite = initialised(world, cite_remote, "cite")
    configured(world, cite, f'\n[scopes.kb]\nurl = "{kb_remote.as_posix()}"\n', "cite declares kb")
    return kb_remote, cite


def with_url(cite: Path, url: str) -> None:
    """`cite`'s working-tree configuration with `[scopes.kb] url` set to `url`."""
    path = cite / ".tessera/registries.toml"
    lines = path.read_text("utf-8").splitlines(keepends=True)
    at = lines.index("[scopes.kb]\n") + 1
    assert lines[at].startswith("url = "), lines[at]
    lines[at] = f"url = {json.dumps(url)}\n"
    write_lf(path, "".join(lines))


def validated(world, cite: Path, url: str):
    with_url(cite, url)
    return world.tessr(cite, "setup", "validate", "--worktree", "--json")


def errors_of(result) -> list[dict]:
    """Every error a refused `--json` run answers: its `error`, one or a list, or `check`'s `errors`."""
    try:
        answer = json.loads(result.out)
    except ValueError:
        answer = None
    assert isinstance(answer, dict) and ("error" in answer or answer.get("errors")), \
        f"expected a refusal as JSON, found exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    found = answer.get("error", answer.get("errors"))
    return found if isinstance(found, list) else [found]


def first_error(result) -> dict:
    return errors_of(result)[0]


def accepted_urls(kb_remote: Path) -> list[str]:
    path = str(kb_remote)
    urls = ["https://example.invalid/kb.git", "https://user:token@example.invalid:8443/kb.git",
            "ssh://git@example.invalid/kb.git", "git@example.invalid:kb.git", "file://" + kb_remote.as_posix(), path]
    if os.name == "nt":
        urls += [path.replace("/", "\\"), path[:2] + path[2:].replace("\\", "/")]
    return urls


def test_ac562_the_forms_a_scopes_url_may_take(world):
    """Each accepted form validates; each refused value is `E-CONFIG-SCHEMA` at `scopes.kb.url`, its `expected` the
    fixed text and its `found` the value between quotes, U+0007 as the table of UGD-20.1 writes it."""
    kb_remote, cite = kb_fixture(world)
    for url in accepted_urls(kb_remote):
        result = validated(world, cite, url)
        assert result.code == 0, (url, result.out, result.err)
    for url in REFUSED:
        result = validated(world, cite, url)
        assert result.code == 1, (url, result.out, result.err)
        errors = [error for error in errors_of(result) if error["location"] == AT_KEY]
        written = r'"https://example.invalid/k\x07b.git"' if url == BELL else f'"{url}"'
        assert [(error["code"], error["expected"], error["found"]) for error in errors] == \
            [("E-CONFIG-SCHEMA", EXPECTED, written)], (url, result.json())
        assert url not in errors[0]["next"], (url, errors[0]["next"])


def test_ac562_nothing_is_fetched_from_a_refused_url(world):
    """Committed with `http://example.invalid/kb.git` on the default branch, `system fetch` and `check` of a document
    citing `DOC-1` of the scope `kb` are refused with the configuration's `E-CONFIG-SCHEMA`, and no recorded argument list holds the
    URL."""
    _, cite = kb_fixture(world)
    url = REFUSED[0]
    with_url(cite, url)
    write_lf(cite / "docs/notes.md", f"# Notes\n\nSee {SCOPE}::DOC-1.\n")
    world.git(cite, "add", "-A")
    world.git(cite, "commit", "-q", "--no-verify", "-m", "cite: an http scope and a note")
    world.git(cite, "push", "-q", "origin", "main")
    env, log = recording(world)
    assert world.tessr(cite, "system", "engine", "stop").code == 0
    for argv in (("system", "fetch"), ("check",)):
        result = world.tessr(cite, *argv, "--json", env=env)
        assert result.code == 1, (argv, result.out, result.err)
        assert first_error(result)["code"] == "E-CONFIG-SCHEMA", (argv, result.out)
    assert world.tessr(cite, "system", "engine", "stop").code == 0
    assert holding(log, "example.invalid") == [], holding(log, "example.invalid")


def test_ac562_each_scope_fetch_marks_the_end_of_its_options(world):
    """With `kb.git`'s absolute path, `system fetch` fetches `kb`, and both of the scope's recorded `fetch` argument
    lists hold `--end-of-options` immediately before the path, `--depth=1` written as one argument."""
    kb_remote, cite = kb_fixture(world)
    env, log = recording(world)
    assert world.tessr(cite, "system", "engine", "stop").code == 0
    result = world.tessr(cite, "system", "fetch", "--json", env=env)
    assert result.code == 0, (result.out, result.err)
    assert world.tessr(cite, "system", "engine", "stop").code == 0
    path = kb_remote.as_posix()
    scoped = [command for command in remote_commands(log) if path in command]
    assert len(scoped) == 2, remote_commands(log)
    faults = [fault for fault in (marked(command, path) for command in scoped) if fault is not None]
    assert faults == [], "\n".join(faults)
    assert any("--depth=1" in command for command in scoped), scoped
    assert not any("--depth" in command for command in scoped), scoped
