"""AC-draft-7099c5-1: what `tessr check` answers takes nothing from a user's git settings nor from git's pathspec modes,
however they reach it (ADR-6.2). One repository, built once and copied: signed commits by an author named `José`, a File
registry's file renamed, a merge that takes back a citing line its first parent rewrote, and Citations that are
`E-CITE-IDENTITY` for a commit of that author."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import pytest

from support.doorengine import RecordingServer
from support.landed import DEC, FILES, HEAD, ONE, findings, land, ran
from support.world import OLD_GIT, WAIT_SECONDS, World, command_shim, index_root, path_first, removed, run_bounded, write_lf

TASKS = """
[registries.tasks]
prefix = "JOB"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
GPG = """import sys
if any(argument == "--verify" for argument in sys.argv):
    print("[GNUPG:] GOODSIG 1234567890ABCDEF Test <test@example.invalid>")
    sys.stderr.write("gpg: Good signature from Test\\n")
else:
    sys.stdin.buffer.read()
    sys.stdout.write("-----BEGIN PGP SIGNATURE-----\\n\\nabc\\n-----END PGP SIGNATURE-----\\n")
    sys.stderr.write("\\n[GNUPG:] SIG_CREATED D 1 8 00 1 X\\n")
"""
"""A `gpg.program` that signs anything and finds every signature good."""
KEPT, NOTES = "kept.md", "notes.md"
CITED = {KEPT: "Keeps DEC-1.2.\n", NOTES: "Notes DEC-1.2.\n"}
BEFORE, AFTER = "before", "after"
"""Two branches: `after` merges into `before` the line of `notes.md` that `before` had rewritten, taken back."""
SIGNATURE = "log.showSignature=true"
SETTINGS = [SIGNATURE, "log.diffMerges=off", "log.diffMerges=first-parent", "log.diffMerges=combined",
            "i18n.logOutputEncoding=ISO-8859-1", "i18n.logOutputEncoding=UTF-16", "i18n.commitEncoding=ISO-8859-1"]
MODES = ["GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"]


def parameters(setting: str) -> dict[str, str]:
    """`setting` as `git -c` hands it to a hook."""
    name, _, value = setting.partition("=")
    return {"GIT_CONFIG_PARAMETERS": f"'{name}'='{value}'"}


def counted(*settings: str) -> dict[str, str]:
    """`settings` as `GIT_CONFIG_COUNT`'s pairs."""
    pairs = {"GIT_CONFIG_COUNT": str(len(settings))}
    for at, setting in enumerate(settings):
        pairs[f"GIT_CONFIG_KEY_{at}"], _, pairs[f"GIT_CONFIG_VALUE_{at}"] = setting.partition("=")
    return pairs


def refused_commit(repo: Path, env: dict[str, str], *options: str) -> tuple[int, str, str]:
    """A commit, run by `git <options> commit`, whose file cites a section that was replaced; the tree as it was after."""
    write_lf(repo / KEPT, CITED[KEPT] + "\nMore.\n")
    said = committed(repo, env, *options)
    run_bounded(["git", "reset", "-q", "--hard"], cwd=repo, env=env, check=True)
    return said


def committed(repo: Path, env: dict[str, str], *options: str) -> tuple[int, str, str]:
    """`git <options> commit` of everything the tree holds: its exit code and what it and its hook printed."""
    run_bounded(["git", "add", "-A"], cwd=repo, env=env, check=True)
    done = run_bounded(["git", *options, "commit", "-m", "work"], cwd=repo, env=env, capture_output=True)
    return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")


def reference(repo: Path) -> dict:
    """What `check --json` answers at `BEFORE` and at `AFTER`, and the hook to a refused commit, with no setting."""
    return json.loads((repo / ".git/reference.json").read_text("utf-8"))


def built(world: World, name: str) -> Path:
    gpg = command_shim(world.root / "gpg", "gpg-of-the-test", GPG)
    remote = world.seeded_remote(HEAD + DEC + TASKS, {
        **FILES, **CITED, "docs/old.md": "# Tasks\n\nEach has a row of its own below.\n"})
    repo = world.clone(remote, name)
    for key, value in (("user.name", "José"), ("user.signingkey", "X"), ("commit.gpgsign", "true"),
                       ("gpg.program", str(gpg.with_suffix(".exe") if os.name == "nt" else gpg))):
        world.git(repo, "config", key, value)
    world.git(repo, "mv", "docs/old.md", "docs/tasks.md")
    land(world, repo, message="rename")
    ran(world.tessr(repo, "setup", "converge"))
    ran(world.tessr(repo, "mint", "tasks", "Seed the tasks"))
    land(world, repo, {ONE: FILES[ONE].replace("## 2. Second", "## 2. Fresh").replace("Text two", "Other text")})
    world.git(repo, "switch", "-q", "-c", BEFORE)
    write_lf(repo / NOTES, "Notes DEC-1.2, read again.\n")
    world.commit_all(repo, "read again")
    world.git(repo, "switch", "-q", "main")
    write_lf(repo / "other.txt", "other\n")
    world.commit_all(repo, "other")
    world.git(repo, "switch", "-q", "-c", AFTER, BEFORE)
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    land(world, repo, {NOTES: CITED[NOTES]}, "a merge that takes the line back")
    assert "Good signature" in world.git(repo, "log", "-1", "--show-signature"), "the merge is not signed"
    ran(world.tessr(repo, "setup", "hooks"))
    answers = {}
    for at in (BEFORE, AFTER):
        world.git(repo, "switch", "-q", at)
        answers[at] = world.tessr(repo, "check", "--json").out
    answers["hook"] = refused_commit(repo, world.env)
    write_lf(repo / ".git/reference.json", json.dumps(answers))
    return repo


@pytest.fixture
def repo(world) -> Path:
    """The repository, at `AFTER`, with an empty Derived index and no engine."""
    path = world.from_template("clone", "signed-history", built)
    removed(index_root(path))
    return path


def test_the_reference_names_the_author_of_the_commit_that_replaced_a_section(repo):
    # refs: AC-draft-7099c5-1
    """What the other tests compare with: the lines each commit holds, refused with the author's name whole."""
    answers = {at: json.loads(reference(repo)[at]) for at in (BEFORE, AFTER)}
    assert {at: [(error["code"], error["location"]) for error in answer["errors"]]
            for at, answer in answers.items()} == {
        BEFORE: [("E-CITE-IDENTITY", f"{KEPT}:1:7")],
        AFTER: [("E-CITE-IDENTITY", f"{KEPT}:1:7"), ("E-CITE-IDENTITY", f"{NOTES}:1:7")]}
    assert all("(José)" in error["message"] for error in answers[AFTER]["errors"]), answers[AFTER]
    code, out, err = reference(repo)["hook"]
    assert code == 1 and f"error[E-CITE-IDENTITY]: {KEPT}:1:7" in out + err, (code, out, err)


def judged_alike(world: World, repo: Path, env: dict[str, str]) -> None:
    """`check --json`, run with `env` from an empty Derived index, answers as the reference at `BEFORE`; then at `AFTER`,
    from the index `BEFORE` filled; then, without `env`, on the engine that `env` started."""
    expected = reference(repo)
    world.git(repo, "switch", "-q", BEFORE)
    cold = world.tessr(repo, "check", "--json", env=env)
    assert cold.out == expected[BEFORE], f"from an empty index, exit {cold.code}:\n{cold.out}{cold.err}"
    world.git(repo, "switch", "-q", AFTER)
    warm = world.tessr(repo, "check", "--json", env=env)
    assert warm.out == expected[AFTER], f"from an earlier commit's index, exit {warm.code}:\n{warm.out}{warm.err}"
    left = world.tessr(repo, "check", "--json")
    assert left.out == expected[AFTER], f"without the setting, on the same engine:\n{left.out}{left.err}"
    assert cold.code == warm.code == left.code == 1


@pytest.mark.parametrize("setting", SETTINGS)
def test_a_setting_given_by_git_c_changes_no_answer(world, repo, setting):
    # refs: AC-draft-7099c5-1, ADR-6.2
    judged_alike(world, repo, parameters(setting))


@pytest.mark.parametrize("way", ["the clone's configuration", "the user's configuration", "GIT_CONFIG_COUNT"])
def test_signatures_shown_change_no_answer_however_the_setting_is_given(world, repo, way):
    # refs: AC-draft-7099c5-1, ADR-6.2
    env = {}
    if way == "GIT_CONFIG_COUNT":
        env = counted("user.email=other@example.invalid", SIGNATURE)
    else:
        world.git(repo, "config", "--local" if way.startswith("the clone") else "--global", *SIGNATURE.split("="))
    judged_alike(world, repo, env)


@pytest.mark.parametrize("mode", MODES)
def test_a_pathspec_mode_changes_no_answer(world, repo, mode):
    # refs: AC-draft-7099c5-1, ADR-6.2
    judged_alike(world, repo, {mode: "1"})


def test_an_engine_started_without_a_setting_answers_alike_under_each(world, repo):
    # refs: AC-draft-7099c5-1, ADR-6.2
    assert world.tessr(repo, "check", "--json").out == reference(repo)[AFTER]
    endpoint = repo / ".git/tessera/engine.json"
    started = endpoint.read_bytes()
    given = {**{setting: parameters(setting) for setting in SETTINGS}, **{mode: {mode: "1"} for mode in MODES}}
    answers = {name: world.tessr(repo, "check", "--json", env=env).out for name, env in given.items()}
    assert answers == dict.fromkeys(given, reference(repo)[AFTER])
    assert endpoint.read_bytes() == started, "each check was to be answered by the engine the first one started"


@pytest.mark.parametrize("options", [
    ("-c", SIGNATURE), ("-c", "log.diffMerges=off"), ("-c", "i18n.logOutputEncoding=ISO-8859-1"),
    ("-c", "i18n.commitEncoding=ISO-8859-1"), ("--literal-pathspecs",), ("--glob-pathspecs",), ("--noglob-pathspecs",),
    ("--icase-pathspecs",)], ids=" ".join)
def test_the_hook_judges_a_commit_alike_however_it_was_typed(world, repo, options):
    # refs: AC-draft-7099c5-1, ADR-6.2
    """The hook of the first commit starts the engine, which the last check then finds as any other command would."""
    refused = refused_commit(repo, world.env, *options)
    assert list(refused) == reference(repo)["hook"], "a commit refused by `git commit`:\n" + refused[1] + refused[2]
    write_lf(repo / "fine.md", "See DEC-1.1.\n")
    code, out, err = committed(repo, world.env, *options)
    assert code == 0, f"a commit that `git commit` passes, exit {code}:\n{out}{err}"
    assert world.git(repo, "status", "--porcelain") == ""
    assert findings(world.tessr(repo, "check", "--json")) == [
        (error["code"], error["location"]) for error in json.loads(reference(repo)[AFTER])["errors"]]


class Unauthorized(BaseHTTPRequestHandler):
    """A remote that asks every request for a credential."""

    def do_GET(self) -> None:
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="tessera"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args) -> None:
        pass


@pytest.mark.parametrize("way", ["git -c", "GIT_CONFIG_COUNT"])
def test_a_credential_helper_given_for_one_command_is_the_one_the_fetch_asks(world, repo, way):
    # refs: AC-draft-7099c5-1, ADR-6.2
    asked = world.root / "asked"
    write_lf(world.root / "helper.py", f"import pathlib, sys\npathlib.Path({str(asked)!r}).write_bytes(b'asked')\nsys.exit(1)\n")
    helper = f'credential.helper=!"{Path(sys.executable).as_posix()}" "{(world.root / "helper.py").as_posix()}"'
    server = RecordingServer(("127.0.0.1", 0), Unauthorized)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    try:
        world.git(repo, "config", "remote.origin.url", f"http://127.0.0.1:{server.server_address[1]}/repo.git")
        options, env = (("-c", helper), {}) if way == "git -c" else ((), counted("user.email=a@b.invalid", helper))
        done = run_bounded(["git", *options, "-c", "alias.refetch=!tessr system fetch", "refetch"], cwd=repo,
                           env={**world.env, **env}, capture_output=True, encoding="utf-8")
    finally:
        server.shutdown()
        serving.join(WAIT_SECONDS)
        server.server_close()
    assert done.returncode != 0, f"a fetch with no credential passed:\n{done.stdout}"
    assert asked.exists(), f"git never asked the user's helper:\n{done.stdout}{done.stderr}"


def test_no_git_process_gains_an_argument_for_a_setting_or_a_mode(world, repo):
    # refs: AC-draft-7099c5-1, ADR-6.2
    calls = world.root / "calls.log"
    real = shutil.which("git", path=world.env["PATH"])
    version = subprocess.run([real, "--version"], capture_output=True, encoding="utf-8", check=True).stdout.split()[2]
    command_shim(world.root / "recording", "git", OLD_GIT.format(calls=str(calls), version=version, real=real))
    checked = world.tessr(repo, "check", "--json", env={"PATH": path_first(world.root / "recording", world.env["PATH"])})
    assert checked.out == reference(repo)[AFTER], checked.out + checked.err
    lines = calls.read_text("utf-8").splitlines()
    assert any(" log " in f" {line} " for line in lines), lines
    added = [line for line in lines for word in ("signature", "encoding", "pathspecs", "log.", "i18n.")
             if word in line.lower()]
    assert added == []
