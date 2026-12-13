"""The second floor's shared fixtures (AC-323), built with the `tessr` this interpreter installs, and the canned graphs
the unit suite reads (`tessr-kb/tests/fixtures/*.graph.json`) taken from them.

A sandbox pins git's identity and configuration and the author and committer dates of every commit, so two builds
give graphs that differ by their coordinates alone (`COORDINATES`). `python3 tessr-kb/tests/contract/repos.py`, run
by the interpreter whose `tessr` answers, writes the canned graphs; the contract suite (test_canned_graphs.py) builds
the same repositories and proves every canned graph's content equals the live answer's.

This repository reads its tests' text whole: a token of a scope it does not declare is spelled with `SEP`
(`foreign`)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
TESSR = Path(sys.executable).parent / ("tessr.exe" if os.name == "nt" else "tessr")
"""The `tessr` console script of the interpreter that runs the suite (ADR-30.2.2)."""
DATE = "2026-12-01T12:00:00+00:00"
"""Every commit's author and committer date: a commit's id is a function of it, and a Ledger row's grant day too."""
SECONDS = 600
"""The most any one git or tessr process may take before the build fails, naming it."""

CONFIG = ".tessera/registries.toml"
DECLARED = """
[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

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

[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[mcp]
clients = ["claude-code"]
"""
"""What the view fixture declares beside `init`'s draft of the decisions preset (AC-323)."""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
"""The fourth Registry AC-328's `"*"` meets, declared after the view's policy was written."""
ADR_1 = "docs/adr/ADR-001-public-decision.md"
ADR_1_MOVED = "docs/adr/ADR-001-the-public-decision.md"
ADR_2 = "docs/adr/ADR-002-secret-plan.md"
ADR_3 = "docs/adr/ADR-003-old-decision.md"
ADR_1_TEXT = """\
# ADR-1 — Public decision

## 1. Context

This decision answers ADR-2 in a sentence, and the Ledger keeps the Vault.
Read [the plan](ADR-002-secret-plan.md), then [plan][plan]; JOB-2 carries it.

[plan]: ADR-002-secret-plan.md

## 2. Inner

The inner part cites ADR-2 again.
"""
ADR_2_TEXT = "# ADR-2 — Secret plan\n\nIt builds on ADR-1.\n"
LEXICON = "# Names\n\n| Name | Aliases |\n|---|---|\n"

SEP = "::"
"""A foreign token's `::`, written apart (`foreign`)."""
LIB = "lib"
LIB_DECLARED = """
[registries.dec]
prefix = "DEC"
title = "Shared decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
"""The scoped fixture's second repository's Registry beside `init`'s (AC-323)."""


def foreign(scope: str, cited: str) -> str:
    return f"{scope}{SEP}{cited}"


@dataclass
class Sandbox:
    """A directory of bare remotes and clones, every process run with the same pinned environment; `clones` the
    working trees whose engine `stop` ends."""

    root: Path
    clones: list[Path] = field(default_factory=list)

    def __post_init__(self) -> None:
        home = self.root / "home"
        home.mkdir(parents=True)
        config = home / ".gitconfig"
        config.write_bytes(b"[user]\n\tname = Test\n\temail = test@example.invalid\n[init]\n\tdefaultBranch = main\n"
                           b"[protocol \"file\"]\n\tallow = always\n[advice]\n\tdetachedHead = false\n")
        kept = {name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATHEXT", "COMSPEC")
                if name in os.environ}
        self.env = {**kept, "PATH": os.pathsep.join([str(TESSR.parent), os.environ["PATH"]]), "HOME": str(home),
                    "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8",
                    "PYTHONUTF8": "1", "GIT_AUTHOR_DATE": DATE, "GIT_COMMITTER_DATE": DATE,
                    "TESSR_ENGINE_IDLE_SECONDS": "60"}

    def run(self, cwd: Path, argv: list[str], check: bool = True) -> subprocess.CompletedProcess:
        done = subprocess.run(argv, cwd=cwd, env=self.env, capture_output=True, encoding="utf-8", timeout=SECONDS)
        if check and done.returncode != 0:
            raise AssertionError(f"{' '.join(argv)} in {cwd}: exit {done.returncode}\nstdout:\n{done.stdout}\n"
                                 f"stderr:\n{done.stderr}")
        return done

    def git(self, cwd: Path, *args: str) -> str:
        return self.run(cwd, ["git", *args]).stdout.strip()

    def tessr(self, cwd: Path, *argv: str, check: bool = True) -> subprocess.CompletedProcess:
        if cwd not in self.clones:
            self.clones.append(cwd)
        return self.run(cwd, [str(TESSR), *argv], check)

    def graph(self, clone: Path, commit: str, cited_from: Path | None = None) -> str:
        """`tessr system graph --tree <commit> --json`'s answer with the fields ADR-30.2.1's second amendment of
        2026-12-13 adds (`amended`), canonical; `cited_from`, the clone of the repository its foreign citations cite."""
        answer = json.loads(self.tessr(clone, "system", "graph", "--tree", commit, "--json").stdout)
        return json.dumps(amended(self, clone, commit, answer, cited_from), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False) + "\n"

    def committed(self, clone: Path, commit: str) -> str:
        """A commit's committer date, in UTC, to the second, as the graph's `committed` writes it."""
        seconds = int(self.git(clone, "show", "-s", "--format=%ct", commit))
        return datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def stop(self) -> None:
        """Every engine this sandbox's commands started, stopped as `tessr system engine stop` stops it."""
        for clone in self.clones:
            if (clone / ".git").exists():
                self.run(clone, [str(TESSR), "system", "engine", "stop"], check=False)

    def write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def commit_all(self, clone: Path, message: str, *options: str) -> str:
        self.git(clone, "add", "-A")
        self.git(clone, "commit", "-q", *options, "-m", message)
        return self.git(clone, "rev-parse", "HEAD")

    def push(self, clone: Path) -> None:
        self.git(clone, "push", "-q", "origin", "main")

    def bare(self, name: str) -> Path:
        path = self.root / name
        self.git(self.root, "init", "--bare", "-q", str(path))
        return path

    def clone(self, remote: Path, name: str) -> Path:
        self.git(self.root, "clone", "-q", str(remote), str(self.root / name))
        return self.root / name

    def initialised(self, remote: Path, name: str) -> Path:
        """A clone of `remote` set up by `tessr init --defaults --preset decisions`, its draft committed and pushed,
        then `tessr init` run again, as the first run's `next:` says."""
        clone = self.clone(remote, name)
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "root")
        self.push(clone)
        self.git(clone, "remote", "set-head", "origin", "--auto")
        self.tessr(clone, "init", "--defaults", "--preset", "decisions")
        self.commit_all(clone, "Declare Tessera registries")
        self.push(clone)
        self.tessr(clone, "init")
        return clone


AMENDED = {"graph": ("committed", "verdict", "identity"), "kinds": ("ledger",), "scopes": ("identity", "committed"),
           "citations": ("cited",)}
"""The fields ADR-30.2.1's second amendment of 2026-12-13 adds to the graph (decided, not built: the engine slice serves
them). Each is computed here from the repository as the amendment states it, where the live answer does not hold it:
once the engine serves a field, its value is the one canned and compared."""


def fingerprint(repository: str) -> str:
    """The stand-in of a repository's fingerprint, `tessr system identity`'s, which no build serves yet: 40 hexadecimal
    digits drawn from the repository's name, distinct per fixture repository."""
    return hashlib.sha1(f"fingerprint of {repository}".encode()).hexdigest()


def digest(node: dict[str, Any], names: list[str]) -> str:
    """`cited`: the SHA-256 of the canonical JSON of the cited node's `names`, `state`, `superseded_by` and `text`."""
    held = {"names": names, "state": node["state"], "superseded_by": node.get("superseded_by"),
            "text": node.get("text")}
    return hashlib.sha256(json.dumps(held, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def amended(box: Sandbox, clone: Path, commit: str, answer: dict[str, Any], cited_from: Path | None) -> dict[str, Any]:
    """The live answer with `AMENDED`'s fields: `committed` the commit's date, `verdict` what `tessr check --tree
    <commit> --json` gives at once, each Registry's Ledger head, the repository's fingerprint, each scope's fingerprint
    and tip date, and each verified foreign Citation's digest of the node it cites at that tip."""
    held = {key: value for key, value in answer.items()}
    checked = box.tessr(clone, "check", "--tree", commit, "--json", check=False)
    held.setdefault("committed", box.committed(clone, commit))
    held.setdefault("verdict", {"exit": checked.returncode, "findings": len(json.loads(checked.stdout)["errors"])})
    held.setdefault("identity", fingerprint(answer["project"]))
    for kind in held["kinds"]:
        ref = f"refs/tessera/fetched/origin/{kind['registry']}"
        heads = box.run(clone, ["git", "for-each-ref", "--format=%(objectname)", ref]).stdout.split()
        kind.setdefault("ledger", heads[0] if heads else None)
    lines = "".join(f"{kind['registry']}\t{kind['ledger'] or ''}\n"
                    for kind in sorted(held["kinds"], key=lambda kind: kind["registry"].encode("utf-8")))
    assert hashlib.sha256(lines.encode("utf-8")).hexdigest()[:12] == answer["ledger_digest"], (
        "the Ledger heads read are not the ones the graph's ledger_digest names", lines, answer["ledger_digest"])
    cited_nodes: dict[str, dict[str, Any]] = {}
    for scope, coordinate in held["scopes"].items():
        fetched = coordinate["tip"] is not None
        coordinate.setdefault("identity", fingerprint(scope) if fetched else None)
        coordinate.setdefault("committed", box.committed(cited_from, coordinate["tip"]) if fetched else None)
        if fetched:
            foreign = json.loads(box.tessr(cited_from, "system", "graph", "--tree", coordinate["tip"], "--json").stdout)
            names = {item["address"]: item["names"] for item in foreign["names"]}
            cited_nodes.update({f"{scope}:{node['address']}": {**node, "names": names.get(node["address"], [])}
                                for node in foreign["nodes"]})
    for citation in held["citations"]:
        target = cited_nodes.get(f"{citation['scope']}:{citation['to']}")
        citation.setdefault("cited", digest(target, target["names"]) if citation["verdict"] == "verified" else None)
    return held


def view_fixture(box: Sandbox, name: str = "view") -> Path:
    """AC-323's view fixture: a clone whose working tree is clean at the default branch's commit, its ledgers fetched."""
    remote = box.bare(f"{name}.git")
    clone = box.clone(remote, name)
    box.write(clone / "README.md", "# Project\n")
    box.commit_all(clone, "start")
    box.push(clone)
    box.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    box.git(clone, "remote", "set-head", "origin", "--auto")
    box.tessr(clone, "init", "--defaults", "--preset", "decisions")
    config = clone / CONFIG
    drafted = config.read_text("utf-8").replace('[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\n', "")
    box.write(config, drafted.rstrip("\n") + "\n" + DECLARED)
    box.write(clone / "docs/lexicon.md", LEXICON)
    box.write(clone / "docs/tasks.md", "# Tasks\n")
    box.commit_all(clone, "Declare Tessera registries")
    box.push(clone)
    box.tessr(clone, "init")
    for registry, title in (("adr", "Public decision"), ("adr", "Secret plan"), ("adr", "Old decision"),
                            ("tasks", "First task"), ("tasks", "Second task")):
        box.tessr(clone, "mint", registry, title)
    box.tessr(clone, "mint", "lexicon", "Ledger", "--alias", "Ledgers book")
    box.tessr(clone, "mint", "lexicon", "Vault")
    box.write(clone / ADR_1, ADR_1_TEXT)
    box.write(clone / ADR_2, ADR_2_TEXT)
    tasks = (clone / "docs/tasks.md").read_text("utf-8")
    box.write(clone / "docs/tasks.md", tasks.replace("## JOB-1 — First task\n", "## JOB-1 — First task\n\nIt carries "
                                                                               "out ADR-1.\n"))
    box.commit_all(clone, "entries")
    box.push(clone)
    box.tessr(clone, "retire", "--now", "ADR-3", "--by", "ADR-2", "--reason", "superseded by the plan")
    box.git(clone, "rm", "-q", ADR_3)
    box.git(clone, "commit", "-q", "-m", "ADR-3 retired")
    box.git(clone, "mv", ADR_1, ADR_1_MOVED)
    box.git(clone, "commit", "-q", "-m", "ADR-1 renamed")
    box.push(clone)
    box.git(clone, "checkout", "-q", "-b", "side")
    box.tessr(clone, "mint", "tasks", "Third task")
    box.commit_all(clone, "JOB-3")
    box.git(clone, "checkout", "-q", "main")
    box.tessr(clone, "system", "fetch")
    assert box.git(clone, "status", "--porcelain") == "", "the view fixture's working tree is not clean"
    return clone


def variant(box: Sandbox, clone: Path, branch: str, edits: dict[str, tuple[str, str]], message: str,
            added: dict[str, str] | None = None) -> str:
    """A commit on `branch`, made from the default branch's commit, replacing in each file its old text by its new
    one and writing each `added` file, past the commit hook; the clone back on the default branch. The commit."""
    box.git(clone, "checkout", "-q", "-b", branch, "main")
    for path, (old, new) in edits.items():
        text = (clone / path).read_text("utf-8")
        assert old in text, f"{path} holds no {old!r}"
        box.write(clone / path, text.replace(old, new, 1))
    for path, text in (added or {}).items():
        (clone / path).parent.mkdir(parents=True, exist_ok=True)
        box.write(clone / path, text)
    commit = box.commit_all(clone, message, "--no-verify")
    box.git(clone, "checkout", "-q", "main")
    return commit


def lib_repository(box: Sandbox) -> Path:
    """The scoped fixture's second repository, of scope `lib`, holding `DEC-1` "Shared rule". Its bare remote."""
    remote = box.bare(f"{LIB}.git")
    lib = box.initialised(remote, "lib-clone")
    config = lib / CONFIG
    box.write(config, config.read_text("utf-8") + LIB_DECLARED)
    box.commit_all(lib, "lib declares dec")
    box.push(lib)
    box.tessr(lib, "setup", "converge")
    box.tessr(lib, "mint", "dec", "Shared rule")
    box.commit_all(lib, "lib: a shared rule")
    box.push(lib)
    return remote


def view_graphs(box: Sandbox) -> dict[str, str]:
    """The view fixture's graphs, by canned name: the default branch's commit, then each variant the criteria read."""
    clone = view_fixture(box)
    main = box.git(clone, "rev-parse", "HEAD")
    graphs = {"view": box.graph(clone, main)}
    line = "This decision answers ADR-2 in a sentence, and the Ledger keeps the Vault.\n"
    graphs["view-adr-line"] = box.graph(clone, variant(
        box, clone, "adr-line", {ADR_1_MOVED: (line, line + "One more line.\n")}, "a line in ADR-1"))
    graphs["view-job-line"] = box.graph(clone, variant(
        box, clone, "job-line", {"docs/tasks.md": ("out ADR-1.\n", "out ADR-1.\nOne more line.\n")}, "a line in JOB-1"))
    graphs["view-hidden"] = box.graph(clone, variant(box, clone, "hidden", {
        ADR_2: (ADR_2_TEXT, ADR_2_TEXT + "\n## 1. Hidden detail\n\nNot for the public.\n"),
        ADR_1_MOVED: ("The inner part cites ADR-2 again.\n",
                      "The inner part cites ADR-2 again, and ADR-2.1.\nIt is no Secret plan.\n"),
        "docs/tasks.md": ("## JOB-2 — Second task\n", "## JOB-2 — Public decision\n")}, "a hidden detail"))
    config = clone / CONFIG
    box.write(config, config.read_text("utf-8") + NOTES)
    box.commit_all(clone, "Declare notes")
    box.push(clone)
    box.tessr(clone, "setup", "converge")
    box.tessr(clone, "mint", "notes", "First note")
    graphs["view-notes"] = box.graph(clone, box.commit_all(clone, "NOTE-1"))
    return graphs


IGNORED = ('schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "docs/adr/ADR-001-the-public-decision.md"\n'
           f'address = "{foreign(LIB, "DEC-9")}"\ncount = 1\nreason = "The refused foreign Citation AC-329 reads, '
           'kept so that check passes the tree."\n')
"""AC-329's amendment of 2026-12-13: the scoped fixture's refused `DEC-9` named in the ignore list, so that `check`
passes the tree and the graph still lists the Citation as refused."""


def scoped_graphs(box: Sandbox) -> dict[str, str]:
    """AC-323's scoped fixture's graphs: before `lib` is fetched, after, and after with `lib`'s `DEC-9` taken out of
    `ADR-1` (AC-326)."""
    clone = view_fixture(box, "scoped")
    lib = lib_repository(box)
    config = clone / CONFIG
    box.write(config, config.read_text("utf-8") + f'\n[scopes.{LIB}]\nurl = "{lib.as_posix()}"\n')
    box.commit_all(clone, "the view cites lib")
    box.push(clone)
    line = "the Ledger keeps the Vault.\n"
    cites = f"the Ledger keeps the Vault.\nIt follows {foreign(LIB, 'DEC-1')}, not {foreign(LIB, 'DEC-9')}.\n"
    commit = variant(box, clone, "cites-lib", {
        ADR_1_MOVED: (line, cites),
        ADR_2: (ADR_2_TEXT, ADR_2_TEXT + f"\n## 2. Public decision\n\nIt keeps {foreign(LIB, 'DEC-1')}.\n")},
        "the view cites lib's decisions", {".tessera/ignore.toml": IGNORED})
    lib_clone = box.root / "lib-clone"
    graphs = {"scoped-unfetched": box.graph(clone, commit, lib_clone)}
    box.tessr(clone, "system", "fetch")
    graphs["scoped"] = box.graph(clone, commit, lib_clone)
    graphs["scoped-dec1"] = box.graph(clone, variant(box, clone, "dec-1", {
        ADR_1_MOVED: (line, f"the Ledger keeps the Vault.\nIt follows {foreign(LIB, 'DEC-1')}.\n"),
        ADR_2: (ADR_2_TEXT, ADR_2_TEXT + f"\n## 2. Public decision\n\nIt keeps {foreign(LIB, 'DEC-1')}.\n")},
        "the view cites lib's DEC-1 alone"), lib_clone)
    return graphs


def built(root: Path) -> dict[str, str]:
    """Every canned graph's live answer, by canned name, from repositories built under `root`."""
    graphs: dict[str, str] = {}
    for build, name in ((view_graphs, "view"), (scoped_graphs, "scoped")):
        box = Sandbox(root / name)
        try:
            graphs.update(build(box))
        finally:
            box.stop()
    return graphs


COORDINATES = ("coordinate", "configuration", "ledger_digest", "engine_version")
"""The graph's fields that name where and by what it was read, never what it holds: the commit and the configuration
commit, whose ids change with the scoped fixture's `lib` URL, an absolute path of the sandbox; the Ledger heads' digest,
whose heads record the day a number is granted, and with them each Registry's head, `kinds[].ledger`; and the build that
answered. Each scope's `tip` and `ledgers` are such coordinates too, of the other repository."""


def content(answer: str) -> dict[str, Any]:
    """A graph answer less its coordinates (`COORDINATES`, and each Registry's Ledger head): what a canned graph and the
    live answer of the repository it was made from must hold alike."""
    graph = {key: value for key, value in json.loads(answer).items() if key not in COORDINATES}
    graph["kinds"] = [{key: value for key, value in kind.items() if key != "ledger"} for kind in graph["kinds"]]
    graph["scopes"] = {scope: {key: value is None if key in ("tip", "ledgers") else value
                               for key, value in held.items()} for scope, held in graph["scopes"].items()}
    return graph


def canned(answer: str) -> bytes:
    """A graph answer's bytes as the canned file holds them: each `::` written `\\u003a\\u003a`, the same JSON
    value, so that this repository, which reads its tests' files whole, reads no foreign Citation in them, as `SEP`
    spells one in a test's source. `::` stands in a JSON string alone, where the escape means the same characters."""
    return answer.replace("::", "\\u003a\\u003a").encode("utf-8")


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="tessr-kb-canned-"))
    try:
        for name, answer in built(root).items():
            (FIXTURES / f"{name}.graph.json").write_bytes(canned(answer))
            print(f"wrote {FIXTURES / f'{name}.graph.json'}")
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
