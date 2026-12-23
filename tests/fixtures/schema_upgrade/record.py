"""Records this directory's fixtures with a published tessr: repositories that release alone set up and judged, as git
fast-export streams, and what it printed. The suite reads what it wrote and never runs it. To record again:

    uv venv /tmp/release && VIRTUAL_ENV=/tmp/release uv pip install --prerelease allow tessr==0.1.0.dev6
    python3 tests/fixtures/schema_upgrade/record.py /tmp/release/bin/tessr

- `user-<mode>.fi`: a repository as a user of the release leaves it: set up by `tessr init`, one Entry minted, written
  and cited, every commit passed by the release's own commit hook.
- `verdicts-<mode>.fi`: the history AC-draft-3b2d9d-1's verdicts clause describes, and `verdicts.json`, the code and
  location of each finding `tessr check --tree default --json` of the release gives at its tip, in each mode.
- `pre-commit`: the commit hook the release installed.
- `release.txt`: the version of the release that recorded them."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = ".tessera/registries.toml"
REGISTRIES = """\
schema = 14

[project]
name = "upgraded"
{local}
[allocator]
remote = "{remote}"

[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{{PREFIX}}-{{n}}.md"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
USER_SPEC = "\n## 1. Errors\n\nThe errors it raises.\n\n## 2. Limits\n\nThe limits it keeps.\n"
USER_README = "# Readme\n\nSee SPEC-1.1 for the errors.\n"
SECTIONS = (("Errors", "The errors it raises."), ("Limits", "The limits it keeps."), ("Inputs", "What it takes in."),
            ("Outputs", "What it gives back."), ("Timing", "How long it waits."))
VERDICTS_README = """\
# Readme

Retitled and rewritten: SPEC-1.1.
Its body alone edited: SPEC-1.2.
Exchanged with the next: SPEC-1.3.
Exchanged with the one before: SPEC-1.4.
Removed: SPEC-1.5.
Never held a section: SPEC-1.9.
Never existed: SPEC-7.
"""


class Recorder:
    def __init__(self, tessr: str, root: Path, name: str, mode: str):
        self.tessr_path, self.mode, self.clock = tessr, mode, 1_790_000_000
        self.root = root / f"{name}-{mode}"
        self.root.mkdir()
        (self.root / "home").mkdir()
        self.repo, self.bare = self.root / "repo", self.root / "remote.git"
        self.run("git", "init", "-q", "--bare", str(self.bare), cwd=self.root)
        if mode == "remote":
            self.run("git", "clone", "-q", str(self.bare), str(self.repo), cwd=self.root)
        else:
            self.run("git", "init", "-q", str(self.repo), cwd=self.root)

    def run(self, *argv: str, cwd: Path | None = None, codes: tuple[int, ...] = (0,)) -> str:
        self.clock += 60
        env = {"HOME": str(self.root / "home"), "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8",
               "PATH": f"{Path(self.tessr_path).parent}{os.pathsep}{os.environ['PATH']}",
               "GIT_CONFIG_COUNT": "3", "GIT_CONFIG_KEY_0": "init.defaultBranch", "GIT_CONFIG_VALUE_0": "main",
               "GIT_CONFIG_KEY_1": "user.name", "GIT_CONFIG_VALUE_1": "Test",
               "GIT_CONFIG_KEY_2": "user.email", "GIT_CONFIG_VALUE_2": "test@example.invalid",
               "GIT_AUTHOR_DATE": f"{self.clock} +0000", "GIT_COMMITTER_DATE": f"{self.clock} +0000"}
        done = subprocess.run(argv, cwd=cwd or self.repo, env=env, capture_output=True, encoding="utf-8", timeout=120)
        assert done.returncode in codes, f"{argv}: exit {done.returncode}\n{done.stdout}{done.stderr}"
        return done.stdout

    def tessr(self, *argv: str, codes: tuple[int, ...] = (0,)) -> str:
        return self.run(self.tessr_path, *argv, codes=codes)

    def write(self, rel: str, text: str) -> None:
        (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / rel).write_bytes(text.encode())

    def commit(self, message: str, *options: str) -> None:
        self.run("git", "add", "-A")
        self.run("git", "commit", "-q", *options, "-m", message)
        if self.mode == "remote":
            self.run("git", "push", "-q", "-u", "origin", "main")

    def set_up(self) -> str:
        remote = self.mode == "remote"
        config = REGISTRIES.format(local="" if remote else 'default_branch = "main"\n',
                                   remote="origin" if remote else "")
        self.write("README.md", "# Readme\n")
        self.write(CONFIG, config)
        self.commit("Declare Tessera registries")
        if remote:
            self.run("git", "remote", "set-head", "origin", "--auto")
        self.tessr("init")
        self.tessr("mint", "spec", "Errors and limits")
        return config

    def title(self) -> str:
        return (self.repo / "docs/spec/SPEC-1.md").read_text("utf-8").splitlines()[0] + "\n"

    def export(self, name: str) -> None:
        source = self.bare if self.mode == "remote" else self.repo
        self.tessr("system", "engine", "stop")
        (HERE / f"{name}-{self.mode}.fi").write_bytes(self.run("git", "fast-export", "--all", cwd=source).encode())


def user(recorder: Recorder) -> None:
    recorder.set_up()
    recorder.write("docs/spec/SPEC-1.md", recorder.title() + USER_SPEC)
    recorder.write("README.md", USER_README)
    recorder.commit("SPEC-1, and the readme citing its errors")
    recorder.write("docs/spec/SPEC-1.md", recorder.title() + USER_SPEC.replace("it keeps.", "it keeps, each one."))
    recorder.commit("SPEC-1.2 says more")
    recorder.tessr("check", "--tree", "default")
    (HERE / "pre-commit").write_bytes((recorder.repo / ".git/hooks/pre-commit").read_bytes())
    recorder.export("user")


def document(title: str, sections, syntax: str) -> str:
    return title + "".join(f"\n## {number}{syntax} {name}\n\n{body}\n"
                           for number, (name, body) in enumerate(sections, start=1))


def verdicts(recorder: Recorder) -> list[list[str]]:
    config = recorder.set_up()
    title = recorder.title()
    recorder.write("docs/spec/SPEC-1.md", document(title, SECTIONS, "."))
    recorder.commit("SPEC-1 and its five sections")
    recorder.write("README.md", VERDICTS_README)
    recorder.commit("W: the readme cites seven targets", "--no-verify")
    recorder.run("git", "mv", "docs/spec", "docs/specifications")
    config = config.replace('path = "docs/spec"', 'path = "docs/specifications"')
    recorder.write(CONFIG, config)
    recorder.commit("the folder of the Registry moves", "--no-verify")
    recorder.write(CONFIG, config.replace('syntax = "{label}. "', 'syntax = "{label}) "'))
    recorder.write("docs/specifications/SPEC-1.md", document(title, SECTIONS, ")"))
    recorder.commit("the label becomes `{label}) `", "--no-verify")
    _, limits, inputs, outputs, _ = SECTIONS
    edited = (("Faults", "Another text."), (limits[0], "The limits it keeps, each one."), outputs, inputs)
    recorder.write("docs/specifications/SPEC-1.md", document(title, edited, ")"))
    recorder.commit("the edit of five sections", "--no-verify")
    payload = json.loads(recorder.tessr("check", "--tree", "default", "--json", codes=(1,)))
    for error in payload["errors"]:
        print(recorder.mode, error["code"], error["location"], error["message"])
    recorder.export("verdicts")
    return sorted([error["code"], error["location"]] for error in payload["errors"])


def main() -> None:
    tessr = str(Path(sys.argv[1]).absolute())
    with tempfile.TemporaryDirectory() as scratch:
        found = {}
        for mode in ("remote", "local"):
            user(Recorder(tessr, Path(scratch), "user", mode))
            found[mode] = verdicts(Recorder(tessr, Path(scratch), "verdicts", mode))
        (HERE / "verdicts.json").write_bytes((json.dumps(found, indent=1) + "\n").encode())
        version = subprocess.run([tessr, "--version"], capture_output=True, timeout=120)
        (HERE / "release.txt").write_bytes(version.stdout)


if __name__ == "__main__":
    main()
