"""A repository on its way to the next configuration schema (AC-draft-3b2d9d-1, AC-draft-3b2d9d-2, ADR-6.2, ADR-8.2):
the criterion's repository built at any schema, in Remote mode and in Local mode, its bump, its landing, and the
repositories a published release set up and judged, replayed from `tests/fixtures/schema_upgrade/` with no network.

`Repository.commit` is git alone, no hook run: it stands for a commit another build made, or one no check judged.
`Repository.hooked` commits through the commit hook, which runs the build under test, as every `tessr` here does."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from support.bump import REGISTRIES as CONFIG, SCHEMA_LINE
from support.world import FIXTURES, run_bounded, write_lf
from tessr.config.config import SCHEMA_VERSION

RECORDED = FIXTURES / "schema_upgrade"
MODES = ("remote", "local")
RELEASED = (14,)
"""The schemas a release has carried that are older than the tool's: what a repository in use may stand at.
`test_the_schemas_these_tests_upgrade_from_are_those_the_release_tags_carried` holds it to the release tags."""
UNRELEASED = 13
"""A schema no release has carried, older than the tool's."""
TOOL, NEWER = SCHEMA_VERSION, SCHEMA_VERSION + 1
"""T or M, the schema this tool reads, and K, one it does not read yet."""
SET_TOOL = f"set schema = {TOOL}"
"""The `next:` of a file older than the tool."""
UPGRADE_TO = f"upgrade tessr to a build that reads schema {NEWER}"
"""How every `next:` of a schema newer than the tool begins."""
WAITS = ("the default branch is at schema {default} and this tool reads schema {tool}: land the schema bump alone, "
         "judged by its own configuration: tessr check --tree staged")
"""The `next:` of a command that waits for the landing (RUL-208.5), whole: one route, and no build of schema N."""
SCHEMA_AT, BASELINE_AT = f"{CONFIG}#schema", f"{CONFIG}#identity.baseline"
SPEC, README = "docs/spec/SPEC-1.md", "README.md"
CITING = "# Readme\n\nSee SPEC-1.1 for the errors.\n"
CITED_AT = "README.md:3:5"
REGISTRIES = """\
schema = {schema}

[project]
name = "upgraded"
{default_branch}
[allocator]
remote = "{remote}"

[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
required = true
"""
SPEC_DOC = "# SPEC-1 — Spec\n\n## 1. Errors\n\nThe errors it raises.\n\n## 2. Limits\n\nThe limits it keeps.\n"
LIMITS_EDITED = SPEC_DOC.replace("The limits it keeps.", "The limits it keeps, each one.")
"""The body of `## 2. Limits` edited: a judged path changes, and no cited section does."""


def rewritten(spec: str = SPEC_DOC) -> str:
    """`spec` with `## 1. Errors` retitled and its body rewritten."""
    out = spec.replace("## 1. Errors\n\nThe errors it raises.", "## 1. Faults\n\nAnother text.")
    assert out != spec
    return out


def configuration(mode: str, schema: int, baseline: str | None = None, extra: str = "") -> str:
    local = mode == "local"
    return REGISTRIES.format(schema=schema, default_branch='default_branch = "main"\n' if local else "",
                             remote="" if local else "origin") + extra + identity(baseline)


def identity(baseline: str | None) -> str:
    return f'\n[identity]\nbaseline = "{baseline}"\n' if baseline else ""


def at_schema(text: str, schema: int) -> str:
    """The configuration `text` with its `schema` line alone changed."""
    out, count = SCHEMA_LINE.subn(f"schema = {schema}", text, count=1)
    assert count == 1, text
    return out


def rewrite_schema(clone: Path, schema: int) -> None:
    """The `schema` line of `clone`'s own configuration changed, and nothing else: what `set schema = <n>` asks for."""
    write_lf(clone / CONFIG, at_schema((clone / CONFIG).read_text("utf-8"), schema))


def committed(world, clone: Path, message: str) -> str:
    """Everything of `clone` committed by git alone, no hook run: a commit of another build, or one no check judged."""
    world.git(clone, "add", "-A")
    world.git(clone, "commit", "-q", "--no-verify", "-m", message)
    return world.git(clone, "rev-parse", "HEAD")


@dataclass
class Repository:
    world: object
    path: Path
    mode: str
    bare: Path | None

    @property
    def default(self) -> str:
        """The Default branch as a diagnostic names it."""
        return "origin/main" if self.mode == "remote" else "main"

    def git(self, *argv: str) -> str:
        return self.world.git(self.path, *argv).strip()

    def tessr(self, *argv: str):
        return self.world.tessr(self.path, *argv)

    def read(self, rel: str) -> str:
        return (self.path / rel).read_text("utf-8")

    def write(self, files: dict[str, str]) -> None:
        for rel, text in files.items():
            (self.path / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(self.path / rel, text)

    def commit(self, files: dict[str, str], message: str) -> str:
        """`files` committed by git alone, no hook run, and pushed when the checkout is on the Default branch."""
        self.write(files)
        made = committed(self.world, self.path, message)
        if self.git("branch", "--show-current") == "main":
            self.push()
        return made

    def push(self) -> None:
        if self.mode == "remote":
            self.git("push", "-q", "origin", "main")

    def stage(self, files: dict[str, str]) -> None:
        self.write(files)
        self.git("add", "-A")

    def stage_bump(self, beside: dict[str, str] | None = None) -> None:
        """The configuration's `schema` line raised to the tool's, and `beside`, staged."""
        self.stage({CONFIG: at_schema(self.read(CONFIG), TOOL), **(beside or {})})

    def hooked(self, message: str = "the schema bump") -> subprocess.CompletedProcess:
        """What is staged, committed through the commit hook."""
        return run_bounded(["git", "commit", "-q", "-m", message], cwd=self.path, env=self.world.env,
                           capture_output=True, encoding="utf-8")

    def passes_hook(self, message: str = "the schema bump") -> str:
        done = self.hooked(message)
        assert done.returncode == 0, f"the hook refused {message!r}: {done.stdout}{done.stderr}"
        return self.git("rev-parse", "HEAD")

    def land(self, branch: str) -> str:
        """`branch` merged into the Default branch by a merge commit no check judged, and pushed."""
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "--no-verify", "-m", f"{branch} landed", branch)
        self.push()
        return self.git("rev-parse", "HEAD")

    def check(self, *argv: str) -> dict:
        result = self.tessr("check", *argv, "--json")
        payload = result.json()
        assert "errors" in payload and result.code == payload["exit"], result.out + result.err
        return payload

    def ledgers(self) -> dict[str, str]:
        """Every ref under `refs/tessera/`, in the clone and on its remote."""
        out = {f"clone {ref}": commit for ref, commit in self.world.remote_refs(self.path).items()}
        if self.bare is not None:
            out |= {f"remote {ref}": commit for ref, commit in self.world.remote_refs(self.bare).items()}
        return out


def located(payload: dict) -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in payload["errors"])


def clean(payload: dict, step: str) -> None:
    assert (payload["exit"], located(payload)) == (0, []), f"{step}: " + "; ".join(
        f"{e['code']} at {e['location']}: {e['message']}, next: {e['next']}" for e in payload["errors"])


def printed(done: subprocess.CompletedProcess) -> list[tuple[str, str, str]]:
    """The findings the commit hook printed: each one's code, location and `next:`."""
    return re.findall(r"^tessr: error\[(E-[A-Z-]+)\]: (\S+?): .*\n  next: (.*)$", done.stderr, re.M)


def repository(world, mode: str, schema: int, *, name: str = "repo", baseline: bool = False, extra: str = "",
               spec: str = SPEC_DOC) -> Repository:
    """The criterion's repository (`_built`), built once per session for these arguments and copied for each test."""
    stated = f"{mode}\n{schema}\n{name}\n{baseline}\n{extra}\n{spec}"
    path = world.from_template(name, f"upgrade-{hashlib.sha256(stated.encode()).hexdigest()[:16]}",
                               lambda builder, named: _built(builder, named, mode, schema, baseline, extra, spec))
    bare = None
    if mode == "remote":
        bare = (path / CARRIED).rename(world.root / f"{name}.git")
        world.git(path, "remote", "set-url", "origin", str(bare))
    world.owned.add(bare or path)
    return Repository(world, path, mode, bare)


CARRIED = ".git/remote.git"
"""Where a template carries its bare remote, so that one copy takes both."""


def _built(world, name: str, mode: str, schema: int, baseline: bool, extra: str, spec: str) -> Path:
    """`main` checked out and the commit hook installed: SPEC-1 granted, no commit of its history at another schema than
    `schema`; W, which writes the Citation in `README.md`; then a commit declaring the identity baseline at W when
    `baseline`, or one changing a file no judged path holds, so that W is older than the tip. The Ledger is granted
    while the one commit is at the tool's schema, then that commit is made again. Its remote is moved to `CARRIED`."""
    path, bare = world.root / name, None
    if mode == "remote":
        bare = world.bare(f"{name}.git")
        world.git(world.root, "clone", "-q", str(bare), str(path))
        world.clones.append(path)
        world.git(path, "switch", "-q", "-c", "main")
    else:
        world.repo(name)
    repo = Repository(world, path, mode, bare)
    repo.stage({CONFIG: configuration(mode, TOOL, extra=extra), SPEC: spec, README: "# Readme\n"})
    repo.git("commit", "-q", "-m", "the configuration, and SPEC-1")
    if bare is not None:
        repo.git("push", "-q", "-u", "origin", "main")
        world.record_default(path, bare)
    else:
        converged = repo.tessr("setup", "converge")
        assert converged.code == 0, converged.out + converged.err
    for argv in (("adopt", "docs/spec"), ("setup", "hooks")):
        done = repo.tessr(*argv)
        assert done.code == 0, f"{argv}: {done.out}{done.err}"
    if schema != TOOL:
        repo.stage({CONFIG: configuration(mode, schema, extra=extra)})
        repo.git("commit", "-q", "--no-verify", "--amend", "-m", f"the configuration at schema {schema}, and SPEC-1")
        if bare is not None:
            repo.git("push", "-q", "--force", "origin", "main")
    written = repo.commit({README: CITING}, "W: README.md cites SPEC-1.1")
    after = {CONFIG: configuration(mode, schema, written, extra)} if baseline else {"src/x.py": "x = 1\n"}
    repo.commit(after, "the identity baseline at W" if baseline else "a file no judged path holds")
    if bare is not None:
        bare.rename(path / CARRIED)
    return path


def recorded(world, fixture: str, mode: str, stream: bytes | None = None) -> Repository:
    """The repository `<fixture>-<mode>.fi` records, as the release left it, its hook included; `stream` in its place
    when given."""
    data = stream if stream is not None else (RECORDED / f"{fixture}-{mode}.fi").read_bytes()
    path = world.root / f"{fixture}-{mode}"
    bare = None
    if mode == "remote":
        bare = world.bare(f"{fixture}.git")
        _import(world, bare, data)
        world.git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
        world.clone(bare, path.name)
    else:
        world.repo(path.name)
        _import(world, path, data)
        world.git(path, "reset", "-q", "--hard", "main")
    hook = path / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_bytes((RECORDED / "pre-commit").read_bytes())
    hook.chmod(0o755)
    return Repository(world, path, mode, bare)


def _import(world, cwd: Path, data: bytes) -> None:
    done = run_bounded(["git", "fast-import", "--quiet"], cwd=cwd, env=world.env, input=data, capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")


def release_findings(mode: str) -> list[tuple[str, str]]:
    """The findings the release gave at the tip of `verdicts-<mode>.fi`, by code and location."""
    return sorted((code, location) for code, location in json.loads((RECORDED / "verdicts.json").read_bytes())[mode])


def misread(stream: bytes, before: str, after: str) -> bytes:
    """`stream` with `before` read as `after` in every configuration blob it holds: what a reader of the released
    schema that changes that key would make of the same history."""
    out, at, changed = b"", 0, 0
    while found := re.compile(rb"data (\d+)\n").search(stream, at):
        end = found.end() + int(found[1])
        body = stream[found.end():end]
        if body.startswith(b"schema = ") and before.encode() in body:
            body, changed = body.replace(before.encode(), after.encode()), changed + 1
        out += stream[at:found.start()] + b"data %d\n" % len(body) + body
        at = end
    assert changed, f"no configuration of the stream holds {before!r}"
    return out + stream[at:]


NOTE_FOLDER = '\n[registries.note]\nprefix = "NOTE"\ntitle = "Notes"\ncounter_start = 1\n\n' \
              '[registries.note.storage]\nkind = "directory"\npath = "docs/note"\n'
"""A Registry `note` over the folder `docs/note`, which no Ledger holds until a convergence."""


def given_twice(repo: Repository, number: int = 1) -> str:
    """`NOTE-<number>` stated by one document, deleted, then by another, `Palette`, each in a commit of its own; the
    commit that deleted the first."""
    path = f"docs/note/NOTE-{number}.md"
    repo.commit({path: f"# NOTE-{number} — Retries\n\nThe first document {number} speaks of retries and of clients.\n"},
                f"the first document {number}")
    (repo.path / path).unlink()
    ended = repo.commit({}, f"the first document {number} deleted")
    repo.commit({path: f"# NOTE-{number} — Palette\n\nAnother one, {number}, on colours: orange, blue, every shade.\n"},
                f"the second document {number}")
    return ended


SET_KEY = re.compile(r"set (schema) = (\d+)")
DECLARE = re.compile(r"declare \[identity\] baseline = (\S+) and land it alone, then stage the bump on it")


class Stuck(AssertionError):
    """The `next:` lines, each followed as printed, do not lead to a check that passes."""


def follow_nexts(repo: Repository, limit: int = 6) -> list[str]:
    """`tessr check` run, and the `next:` of its first finding followed as printed with this build alone, until it
    passes; then the commit through the hook. Every step taken. `Stuck`, with the steps, when a line has been given
    twice, or when no step is known for it. The steps of the build before the reader are known too, the quotes its line
    left out included, so that its failure is the circle a user is sent round."""
    trail: list[str] = []

    def stuck(why: str) -> Stuck:
        return Stuck(why + "\n" + "\n".join(trail))

    def refusal() -> tuple[str, str] | None:
        errors = repo.check()["errors"]
        if errors:
            trail.append(f"$ tessr check  -> {errors[0]['code']}, next: {errors[0]['next']}")
            return errors[0]["code"], errors[0]["next"]
        trail.append("$ tessr check  -> 0 findings")
        repo.git("add", "-A")
        done = repo.hooked("the change the next: lines asked for")
        if done.returncode == 0:
            trail.append("$ git commit  -> passed by the hook")
            return None
        found = printed(done)
        assert found, done.stdout + done.stderr
        trail.append(f"$ git commit  -> {found[0][0]}, next: {found[0][2]}")
        return found[0][0], found[0][2]

    seen = set()
    for _ in range(limit):
        found = refusal()
        if found is None:
            return trail
        if found in seen:
            raise stuck(f"the user goes in circles: {found[0]} asks again for {found[1]!r}")
        seen.add(found)
        action = found[1]
        if setting := SET_KEY.fullmatch(action):
            rewrite_schema(repo.path, int(setting[2]))
            trail.append(f"  schema = {setting[2]} written")
        elif declaring := DECLARE.fullmatch(action):
            repo.git("reset", "-q", "--hard", "HEAD")
            repo.write({CONFIG: repo.read(CONFIG) + f"\n[identity]\nbaseline = {declaring[1]}\n"})
            trail.append(f"  [identity] baseline = {declaring[1][:14]}... written alone, as printed")
        elif found[0] == "E-CONFIG-SYNTAX" and trail[-2].endswith("as printed"):
            repo.write({CONFIG: re.sub(r"^baseline = ([0-9a-f]+)$", r'baseline = "\1"', repo.read(CONFIG), flags=re.M)})
            trail.append("  the value quoted, which the line did not say")
        else:
            raise stuck(f"no step for {action!r}")
    raise stuck(f"no end after {limit} steps")
