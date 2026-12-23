"""The engine's import of a knowledge folder of several parts (ADR-38.2.1, 2.4 to 2.6), on AC-571's merge fixture
(support/kbmerge.py): the folder merged by the code `tessr kb merge` runs, each part answering as its file served
alone, its Addresses scoped, beside what the other parts add (`across`).

- AC-581: the import is the merge: the served content identity is the one `tessr kb merge` prints, and what the merge
  refuses is left out and named while the rest is merged again; inside a clone, an explicit `--kb` serves its folder;
- AC-578: a bare argument several parts declare is refused `E-KB-AMBIGUOUS` with its scoped candidates, the same bytes
  whatever a part withholds; a scope no part has, `E-KB-NO-PART`; the home scope; the hint's `ambiguous` item;
- AC-574: part-locality, `across`, the coordinates and the trees;
- AC-572, AC-573: what a brief says of each foreign Citation's verdict at the merge;
- AC-575, AC-580: a merged file whose member changed is left out whole, a part older than `not_before` alone.

Most criteria ask the service in this process (`KnowledgeService`), which the engine serves unchanged; the bounds,
which the engine applies to the service's answer, and the door's instructions are asked through the MCP door."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import time
import zipfile
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable

import pytest

from support import kbimport
from support.kbmerge import MergeFixture, merge_fixture
from support.kb import manifest_with, raw_zip, unzipped
from support.kbrepos import ADR_1_MOVED, CONFIG, LIB
from support.ranked import SOFTENING, Tree, Word
from support.rankedrepo import file_tree
from support.world import write_lf
from tessr.engine.kbservice import KnowledgeService
from tessr.foundation.errors import TesseraError, operand
from tessr.kb import kbfolder
from tessr.kb.archive import canonical, zipped

SCOPE = "scoped"
"""The view fixture's scope, which its remote's name gives it."""
TEAM, TWIN, NOWHERE = "team", "twin", "nowhere"
"""Scopes this repository does not declare, so a scoped token is written with one of them between braces."""
LOCAL = ("knowledge_base", "across")
"""The fields part-locality sets aside (ADR-38.2.5)."""


@pytest.fixture(scope="module")
def fx(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("merged")
    made = merge_fixture(root)
    try:
        yield made
    finally:
        made.box.stop()


class Served:
    """A knowledge folder of the fixture's files, imported in this process."""

    def __init__(self, fx: MergeFixture, where: Path, names: tuple[str, ...], trust: str | None = None):
        self.folder = fx.folder(where / "kb", names, trust)
        self.service = KnowledgeService(self.folder, {"XDG_CACHE_HOME": str(where / "cache"),
                                                      "HOME": str(where / "home")})
        self.service.load()

    def brief(self, argument: str, **asked: Any) -> dict[str, Any]:
        return self.service.brief(argument, asked.pop("tree", None), **asked)

    def resolve(self, argument: str, tree: Any = None) -> dict[str, Any]:
        return self.service.resolve(argument, tree)

    def cites(self, argument: str) -> dict[str, Any]:
        return self.service.cites(argument)

    def citers(self, argument: str) -> dict[str, Any]:
        return self.service.citers({"address": argument}, False)

    def list(self, key: str) -> dict[str, Any]:
        return self.service.list_entries(key, None, 0)

    def hint(self, text: str, tree: Any = None) -> dict[str, Any]:
        return self.service.hint(text, tree)

    def find(self, body: dict[str, Any]) -> dict[str, Any]:
        return self.service.find(body)

    def kinds(self) -> dict[str, Any]:
        return self.service.kinds()


def refusal(call: Callable[[], Any]) -> dict[str, Any]:
    """The one diagnostic `call` is refused with, as its wire gives it."""
    with pytest.raises(TesseraError) as raised:
        call()
    return raised.value.to_json()


def but_argument(refused: dict[str, Any], argument: str) -> str:
    """A refusal's bytes with every occurrence of its argument taken out, to compare two refusals but for it."""
    return json.dumps(refused, sort_keys=True).replace(argument, "<argument>")


ADDRESS_FIELDS = ("address", "id", "entry", "superseded_by")
"""The fields whose value, when it is a string, is an Address: a node's or an item's, and a `find` hit's `entry` and
`superseded_by` (AC-574, amended on 2026-12-19)."""


def scoped_as(value: Any, scope: str, prefixes: set[str]) -> Any:
    """`value`, a single file's answer, with every Address of that file under `ADDRESS_FIELDS` scoped, and each
    `find` hit's `registry`, as AC-574's equality reads it: written here apart from the engine's own scoping."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in ADDRESS_FIELDS and isinstance(item, str) and "::" not in item \
                    and item.split("-", 1)[0] in prefixes:
                out[key] = f"{scope}::{item}"
            elif key == "hits" and isinstance(item, list):
                out[key] = [{**scoped_as(hit, scope, prefixes), "registry": f"{scope}::{hit['registry']}"}
                            for hit in item]
            else:
                out[key] = scoped_as(item, scope, prefixes)
        return out
    if isinstance(value, list):
        return [scoped_as(item, scope, prefixes) for item in value]
    return value


def without(answer: dict[str, Any], keys: tuple[str, ...] = LOCAL) -> dict[str, Any]:
    return {key: value for key, value in answer.items() if key not in keys}


def addresses_in(value: Any) -> list[str]:
    """Every value under `address` in an answer, at any depth."""
    if isinstance(value, dict):
        return [item for key, item in value.items() if key == "address" and isinstance(item, str)] + [
            found for item in value.values() for found in addresses_in(item)]
    if isinstance(value, list):
        return [found for item in value for found in addresses_in(item)]
    return []


def prefixes_of(served: Served, scope: str) -> set[str]:
    return {row["prefix"] for row in served.kinds()["registries"] if row.get("scope", scope) == scope}


# -- AC-581: imported at start, merged ------------------------------------------------------------------------------


def test_ac581_the_import_serves_both_parts_merged_as_tessr_kb_merge_merges_them(fx, tmp_path):
    served = Served(fx, tmp_path / "two", ("app", "lib"))
    base = served.kinds()["knowledge_base"]
    out = tmp_path / "merged.kb.zip"
    done = kbimport.cli(fx.box, tmp_path, "kb", "merge", str(served.folder), "--out", str(out), "--json")
    assert done.returncode == 0, done.stderr
    record = json.loads(done.stdout)
    assert base["identity"] == record["identity"], (base, record)
    assert base["sha256"] is None, "over several files no merged file exists, so no sha256 names one"
    assert [part["scope"] for part in base["parts"]] == ["lib", SCOPE] and base["refused"] == [], base
    assert base["home"] is None and isinstance(base["merger_version"], str), base


def test_ac581_over_one_file_sha256_is_the_files_own_and_no_address_is_scoped(fx, tmp_path):
    served = Served(fx, tmp_path / "one", ("app",))
    answer = served.brief("ADR-1")
    data = (served.folder / "app.kb.zip").read_bytes()
    assert answer["knowledge_base"]["sha256"] == hashlib.sha256(data).hexdigest(), answer["knowledge_base"]
    assert all("::" not in address or address.startswith(f"{LIB}::") for address in addresses_in(answer)), answer
    scoped = served.brief(f"{SCOPE}::ADR-1")
    assert without(scoped, ("knowledge_base", "resolved")) == without(answer, ("knowledge_base", "resolved"))
    assert scoped["resolved"] == {**answer["resolved"], "argument": f"{SCOPE}::ADR-1"}, scoped["resolved"]
    assert "across" not in answer, answer


def test_ac581_a_second_file_of_libs_identity_leaves_both_out_and_app_is_served_alone(fx, tmp_path):
    served = Served(fx, tmp_path / "three", ("app", "lib", "lib-later"))
    alone = Served(fx, tmp_path / "alone", ("app",))
    base = served.brief("ADR-1")["knowledge_base"]
    assert base["refused"] == [{"file": "lib-later.kb.zip", "code": "E-KB-MERGE"},
                               {"file": "lib.kb.zip", "code": "E-KB-MERGE"}], base
    assert [part["scope"] for part in base["parts"]] == [SCOPE], base
    assert without(served.brief("ADR-1"), ("knowledge_base",)) == without(alone.brief("ADR-1"), ("knowledge_base",))


def _unfingerprinted(fx: MergeFixture) -> str:
    """`app-unfingerprinted`, `app`'s file as exported while `lib`'s repository had no fingerprint: its stamp names
    none for the scope `lib`, so its Citations of `lib` have no target. Signed again by `app-key`."""
    members = unzipped(fx.files["app"].read_bytes())
    manifest = json.loads(members["manifest.json"])
    manifest["stamp"]["scopes"][LIB]["identity"] = None
    members["manifest.json"] = canonical(manifest)
    file = fx.out / "app-unfingerprinted.kb.zip"
    file.write_bytes(zipped(members))
    kbimport.manifest_of(file).write_bytes(members["manifest.json"])
    fx.keys["app"].sign(kbimport.manifest_of(file))
    fx.files["app-unfingerprinted"] = file
    return "app-unfingerprinted"


def test_ac581_a_part_exported_before_its_cited_scope_had_a_fingerprint_leaves_out_both_files_and_team_is_served(
        fx, tmp_path):
    """The merge refuses a Citation whose scope names a part while its stamp names no fingerprint for that scope,
    `E-KB-MERGE` naming the citing file and the cited one. The import leaves out the two files that refusal names,
    merges the rest again and serves it, and every answer and `tessr status` name both files and the code."""
    citing = _unfingerprinted(fx)
    served = Served(fx, tmp_path / "three", (citing, "lib", "team"))
    alone = Served(fx, tmp_path / "alone", ("team",))
    refused = [{"file": f"{citing}.kb.zip", "code": "E-KB-MERGE"}, {"file": "lib.kb.zip", "code": "E-KB-MERGE"}]
    base = served.kinds()["knowledge_base"]
    assert base["refused"] == refused and [part["scope"] for part in base["parts"]] == [TEAM], base
    status = served.service.status()
    assert status["refused"] == refused and [part["scope"] for part in status["parts"]] == [TEAM], status
    assert without(served.brief("ADR-1"), ("knowledge_base",)) == without(alone.brief("ADR-1"), ("knowledge_base",))
    assert served.brief("ADR-1")["knowledge_base"]["refused"] == refused


def test_ac583_a_files_key_that_is_no_file_name_refuses_the_start_and_one_naming_no_file_changes_no_answer(
        fx, tmp_path):
    """AC-583, amended on 2026-12-14: `[files."lib"] trusted = true`, `lib.kb.zip`'s signature removed, refuses every
    read `E-KB-TRUST` at the key's line, its `next:` naming `lib.kb.zip`; `[files."gone.kb.zip"] trusted = true`, no
    file of the folder, changes no byte of an answer."""
    folder = fx.folder(tmp_path / "stem" / "kb", ("app", "lib"), fx.trust('[files."lib"]\ntrusted = true\n'))
    signature = kbimport.manifest_of(folder / "lib.kb.zip")
    signature.with_name(signature.name + ".sig").unlink()
    service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path / "c"), "HOME": str(tmp_path)})
    service.load()
    for ask in (service.status, service.kinds, lambda: service.brief("ADR-1", None)):
        with pytest.raises(TesseraError) as caught:
            ask()
        refusal = caught.value.diagnostics[0]
        assert (refusal.code, refusal.location) == ("E-KB-TRUST", f"{(folder / 'trust.toml').as_posix()}:2"), refusal
        assert refusal.next == ('write [files."lib.kb.zip"] in its place, then stop the folder\'s engine: tessr system '
                                f"engine stop --kb {operand(folder.as_posix())}"), refusal
    plain = Served(fx, tmp_path / "plain", ("app", "lib"))
    gone = Served(fx, tmp_path / "gone", ("app", "lib"), fx.trust('[files."gone.kb.zip"]\ntrusted = true\n'))
    for ask in (lambda served: served.kinds(), lambda served: served.brief(f"{LIB}::DEC-1"),
                lambda served: served.brief(f"{SCOPE}::ADR-1")):
        assert ask(gone) == ask(plain)


def test_ac581_the_cache_serves_the_same_bytes_and_a_second_start_reads_it(fx, tmp_path):
    first = Served(fx, tmp_path / "cached", ("app", "lib"))
    again = KnowledgeService(first.folder, {"XDG_CACHE_HOME": str(tmp_path / "cached" / "cache"),
                                            "HOME": str(tmp_path / "cached" / "home")})
    again.load()
    assert again.cache_hit and not first.service.cache_hit
    assert again.brief(f"{LIB}::DEC-1", None) == first.brief(f"{LIB}::DEC-1")


DOOR_NEXT = "start a door on the knowledge folder: tessr system mcp --kb <folder>"
"""The one action of an `import` the MCP door sends to a clone's engine (AC-581)."""


def next_lines(refusal: str) -> list[str]:
    """Every `next:` of a refusal as tessr writes it, without its label: one line each."""
    return [line.strip()[len("next: "):] for line in refusal.splitlines() if line.strip().startswith("next: ")]


def test_ac581_inside_a_clone_an_explicit_kb_serves_its_folder_and_no_engine_of_the_clone_starts(fx, tmp_path):
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    other = fx.folder(tmp_path / "other" / "kb", ("lib",))
    clone, env = fx.view, {"TESSR_KB_DIR": str(other)}
    shown = kbfolder.resolved(folder)
    fx.box.stop()
    try:
        before = kbimport.cli(fx.box, clone, "system", "engine", "status", "--json", env=env)
        assert json.loads(before.stdout)["engine"] == "not running", (before.stdout, before.stderr)
        typed = kbimport.cli(fx.box, clone, "kb", "import", str(fx.files["team"]), "--kb", str(folder), env=env)
        assert typed.returncode == 0, f"tessr kb import --kb in the clone: exit {typed.returncode}\n{typed.stderr}"
        _, (kinds, imported) = kbimport.session(fx.box, clone, [("kinds", {}), ("import", {"path": str(
            fx.files["team"])})], "--kb", str(folder), env=env)
        assert not kinds.refused, kinds.value
        base = kinds.value["knowledge_base"]
        assert sorted(part["scope"] for part in base["parts"]) == sorted([LIB, SCOPE, TEAM]), (
            f"the door started in the clone with --kb {folder} serves {base}: not the folder's engine holding the "
            "file tessr kb import --kb sent it")
        assert not imported.refused and [part["scope"] for part in imported.value["imported"]] == [TEAM], (
            imported.value)
        after = kbimport.cli(fx.box, clone, "system", "engine", "status", "--json", env=env)
        assert json.loads(after.stdout)["engine"] == "not running", f"the clone's engine started: {after.stdout}"
        done = kbimport.cli(fx.box, tmp_path, "status", "--json", env={"TESSR_KB_DIR": str(folder)})
        status = json.loads(done.stdout)
        assert status["mode"] == "knowledge-base" and status["folder"] == shown, status
        assert {LIB, SCOPE} <= {part["scope"] for part in status["parts"]}, status["parts"]
        _, (refused, resolved) = kbimport.session(fx.box, clone, [("import", {"path": str(fx.files["team"])}),
                                                                  ("resolve", {"address": "ADR-1"})], env=env)
        assert refused.refused and "error[E-KB-IN-CLONE]" in refused.value, refused.value
        assert next_lines(refused.value) == [DOOR_NEXT], (
            f"the door's refused import names other than its one action, {DOOR_NEXT!r}:\n{refused.value}")
        sent = Path(os.path.abspath(fx.files["team"]))
        typed = kbimport.cli(fx.box, clone, "kb", "import", str(sent), env=env)
        command_next = f"send the file to the knowledge folder: tessr kb import {shlex.quote(str(sent))} --kb <folder>"
        assert typed.returncode == 1 and "error[E-KB-IN-CLONE]" in typed.stderr, (typed.returncode, typed.stderr)
        assert next_lines(typed.stderr) == [command_next], (
            f"tessr kb import with no --kb names other than its one action, {command_next!r}:\n{typed.stderr}")
        assert not resolved.refused and "knowledge_base" not in resolved.value, resolved.value
    finally:
        kbimport.stop(fx.box, folder)
        kbimport.stop(fx.box, other)
        fx.box.stop()


def engine_of(fx: MergeFixture, cwd: Path, *where: str, env: dict[str, str] | None = None) -> dict[str, Any]:
    """`tessr system engine status --json` run in `cwd`, then `where`: the engine it names, running or not."""
    done = kbimport.cli(fx.box, cwd, "system", "engine", "status", "--json", *where, env=env)
    assert done.returncode == 0, f"tessr system engine status {' '.join(where)}: exit {done.returncode}\n{done.stderr}"
    return json.loads(done.stdout)


def test_ac581_a_folder_is_read_when_its_engine_starts_and_its_refusal_names_the_restart(fx, tmp_path):
    """Read at start: a trust file placed after the engine refused the folder changes nothing until the engine is
    stopped as the refusal's `next:` says, and a key removed from the trust file still admits its part until then."""
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    trust = (folder / "trust.toml").read_bytes()
    (folder / "trust.toml").unlink()
    env = {"TESSR_KB_DIR": str(folder)}
    restart = f"tessr system engine stop --kb {operand(folder.as_posix())}"
    wanted = [f"place the deployment's trust file there, then stop the folder's engine: {restart}"]
    try:
        merged = kbimport.cli(fx.box, tmp_path, "kb", "merge", str(folder), "--out", str(tmp_path / "m.kb.zip"))
        assert merged.returncode == 1 and "error[E-KB-TRUST]" in merged.stderr, (merged.returncode, merged.stderr)
        assert "engine stop" not in merged.stderr, f"tessr kb merge names the engine's restart:\n{merged.stderr}"
        first = kbimport.cli(fx.box, tmp_path, "status", env=env)
        assert first.returncode == 1 and "error[E-KB-TRUST]" in first.stderr, (first.returncode, first.stderr)
        assert next_lines(first.stderr) == wanted, first.stderr
        pid = engine_of(fx, tmp_path, env=env)["pid"]
        (folder / "trust.toml").write_bytes(trust)
        again = kbimport.cli(fx.box, tmp_path, "status", env=env)
        assert (again.returncode, next_lines(again.stderr)) == (1, wanted), (
            f"the trust file placed, the running engine read the folder again:\n{again.stdout}{again.stderr}")
        assert engine_of(fx, tmp_path, env=env)["pid"] == pid, "the engine that refused the folder was replaced"
        stopped = kbimport.cli(fx.box, tmp_path, *shlex.split(restart)[1:])
        assert stopped.returncode == 0, f"{restart}: exit {stopped.returncode}\n{stopped.stderr}"
        served = json.loads(kbimport.cli(fx.box, tmp_path, "status", "--json", env=env).stdout)
        assert sorted(part["scope"] for part in served["parts"]) == sorted([LIB, SCOPE]), served
        (folder / "trust.toml").write_bytes(f'schema = 1\n[teams.app]\nkey = "{fx.keys["app"].line}"\n'.encode())
        still = json.loads(kbimport.cli(fx.box, tmp_path, "status", "--json", env=env).stdout)
        assert sorted(part["scope"] for part in still["parts"]) == sorted([LIB, SCOPE]), (
            f"lib-key removed, the running engine left lib's part out before it was stopped: {still}")
        kbimport.cli(fx.box, tmp_path, *shlex.split(restart)[1:])
        after = json.loads(kbimport.cli(fx.box, tmp_path, "status", "--json", env=env).stdout)
        assert [part["scope"] for part in after["parts"]] == [SCOPE], after
        assert after["refused"] == [{"file": "lib.kb.zip", "code": "E-KB-SIGNATURE"}], after
    finally:
        kbimport.stop(fx.box, folder)


def test_ac581_engine_status_and_stop_name_the_folders_engine_by_kb_inside_a_clone(fx, tmp_path):
    """In a clone, `--kb <folder>` names the folder's engine, the one a door started there with `--kb` reads, and
    stopping it leaves the clone's engine running; the door's next answer comes from a new engine over the folder."""
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    clone, env = fx.view, {"TESSR_KB_DIR": str(folder)}
    try:
        kbimport.cli(fx.box, clone, "status")
        own = engine_of(fx, clone)
        assert own["worktree"] == clone.as_posix() and "pid" in own, own
        _, (kinds,) = kbimport.session(fx.box, clone, [("kinds", {})], "--kb", str(folder))
        assert not kinds.refused, kinds.value
        named = engine_of(fx, clone, "--kb", str(folder))
        assert named["pid"] == engine_of(fx, tmp_path, env=env)["pid"] and named["pid"] != own["pid"], (named, own)
        stopped = kbimport.cli(fx.box, clone, "system", "engine", "stop", "--kb", str(folder))
        assert stopped.returncode == 0 and stopped.stdout == "engine stopped\n", (stopped.stdout, stopped.stderr)
        assert engine_of(fx, clone, "--kb", str(folder))["engine"] == "not running"
        assert engine_of(fx, clone)["pid"] == own["pid"], "stopping the folder's engine stopped the clone's"
        _, (again,) = kbimport.session(fx.box, clone, [("kinds", {})], "--kb", str(folder))
        assert not again.refused and again.value == kinds.value, (again.value, kinds.value)
        assert engine_of(fx, clone, "--kb", str(folder))["pid"] != named["pid"], "no new engine served the door"
    finally:
        kbimport.stop(fx.box, folder)
        fx.box.stop()


def test_ac581_the_door_log_of_a_kb_session_in_a_clone_names_the_folder_as_its_source_never_the_clone(fx, tmp_path):
    """The door's log lives in the clone it was started in; its `start` line names what answers: the folder `--kb`
    names, then, for a door started there with no `--kb`, the clone."""
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    clone = fx.view
    log = clone / ".git/tessera/mcp.log"
    before = log.read_bytes().count(b"\n") if log.exists() else 0
    try:
        kbimport.session(fx.box, clone, [], "--kb", str(folder))
        kbimport.session(fx.box, clone, [])
    finally:
        kbimport.stop(fx.box, folder)
        fx.box.stop()
    starts = [line.split(": ", 1)[1] for line in log.read_text("utf-8").splitlines()[before:]
              if ": start tessr " in line]
    assert len(starts) == 2, starts
    assert starts[0].endswith(f", knowledge folder {kbfolder.resolved(folder)}"), starts[0]
    assert starts[1].endswith(f", clone {clone.as_posix()}"), starts[1]


# -- AC-578: collisions, told apart by scope ------------------------------------------------------------------------


def test_ac578_a_bare_address_both_parts_declare_is_refused_with_its_scoped_candidates(fx, tmp_path):
    served = Served(fx, tmp_path / "team", ("app", "team"))
    one, two = refusal(lambda: served.brief("ADR-1")), refusal(lambda: served.brief("ADR-2"))
    assert one["code"] == "E-KB-AMBIGUOUS" and one["found"] == f"{SCOPE}::ADR-1, {TEAM}::ADR-1", one
    assert "title" not in json.dumps(one).lower().replace("no title", ""), one
    assert but_argument(one, "ADR-1") == but_argument(two, "ADR-2"), (one, two)
    withheld = Served(fx, tmp_path / "team-withheld", ("app", "team-withheld"))
    assert withheld.kinds()["knowledge_base"]["refused"] == [], withheld.kinds()["knowledge_base"]
    assert refusal(lambda: withheld.brief("ADR-1")) == one


def test_ac578_a_part_that_withholds_a_whole_registry_declares_none_of_its_prefix(fx, tmp_path):
    served = Served(fx, tmp_path, ("app", "team-no-adr"))
    kinds = served.kinds()
    assert not [kind for kind in kinds["registries"] if kind["scope"] == TEAM and kind["registry"] == "adr"], kinds
    answer = served.brief("ADR-1")
    assert answer["node"]["address"] == f"{SCOPE}::ADR-1" and answer["across"]["also"] == [], answer["node"]


def test_ac578_a_bare_argument_one_part_declares_resolves_there_and_a_scoped_one_in_its_part(fx, tmp_path):
    served = Served(fx, tmp_path / "team", ("app", "team"))
    assert served.brief("JOB-1")["node"]["address"] == f"{SCOPE}::JOB-1"
    team = served.brief(f"{TEAM}::ADR-1")
    assert team["node"]["address"] == f"{TEAM}::ADR-1" and team["node"]["title"] == "Team decision", team["node"]
    assert team["resolved"]["argument"] == f"{TEAM}::ADR-1", team["resolved"]
    ledger = refusal(lambda: served.brief("Ledger"))
    assert ledger["code"] == "E-KB-AMBIGUOUS" and ledger["found"] == f"{SCOPE}::Ledger, {TEAM}::Ledger", ledger
    assert served.brief("Vault")["node"]["address"].startswith(f"{SCOPE}::"), "Vault is the view fixture's alone"
    listed = refusal(lambda: served.list("adr"))
    assert listed["code"] == "E-KB-AMBIGUOUS" and listed["found"] == f"{SCOPE}::adr, {TEAM}::adr", listed
    assert [entry["address"] for entry in served.list(f"{TEAM}::adr")["entries"]] == [f"{TEAM}::ADR-1"]


def test_ac578_the_hint_gives_one_ambiguous_item_with_both_candidates_and_stays_whole(fx, tmp_path):
    served = Served(fx, tmp_path / "team", ("app", "team"))
    answer = served.hint("see ADR-1 and JOB-1")
    first, second = answer["items"][:2]
    assert first == {"address": None, "entry": None, "title": None, "class": "ambiguous", "span": "ADR-1", "why": None,
                     "superseded_by": [], "cut": False, "anchor": [],
                     "candidates": [f"{SCOPE}::ADR-1", f"{TEAM}::ADR-1"]}, answer
    assert second["address"] == f"{SCOPE}::JOB-1" and second["class"] == "address", answer
    assert answer["partial"] is False and answer["partial_reason"] is None, answer
    named = served.hint("see Ledger")
    assert [item["candidates"] for item in named["items"] if item["class"] == "ambiguous"] == [
        [f"{SCOPE}::Ledger", f"{TEAM}::Ledger"]], named
    assert answer["coordinate"] == answer["knowledge_base"]["identity"], answer["coordinate"]


def test_ac578_inside_a_part_a_bare_citation_is_its_own_and_no_answer_about_it_names_the_other(fx, tmp_path):
    served = Served(fx, tmp_path / "team", ("app", "team"))
    brief = served.brief(f"{SCOPE}::ADR-2")
    assert f"{SCOPE}::ADR-1" in [item["address"] for item in brief["cites"]], brief["cites"]
    assert "team" not in json.dumps(without(brief, ("knowledge_base",))), brief


def test_ac578_with_home_team_a_bare_argument_team_declares_is_teams_alone(fx, tmp_path):
    served = Served(fx, tmp_path / "home", ("app", "team"), fx.trust('home = "team"'))
    team = served.brief("ADR-1")
    assert team["node"]["address"] == f"{TEAM}::ADR-1" and team["across"]["also"] == [f"{SCOPE}::ADR-1"], team["across"]
    absent = refusal(lambda: served.brief("ADR-2"))
    assert absent["code"] == "E-KB-ABSENT" and absent["location"] == "ADR-2", absent
    assert served.brief("JOB-1")["node"]["address"] == f"{SCOPE}::JOB-1"
    item = next(item for item in served.hint("see ADR-1")["items"] if item["span"] == "ADR-1")
    assert item["address"] == f"{TEAM}::ADR-1" and item["also"] == [f"{SCOPE}::ADR-1"], item


def test_adr30_2_6_an_absent_address_names_the_highest_of_the_one_part_it_may_name_scoped(fx, tmp_path):
    """ADR-30.2.6 over the merged folder: `E-KB-ABSENT`'s sentence ends with one clause for the part the argument
    names, its highest Address scoped as `kinds` gives it; a bare argument the home part takes names the home part's
    alone; and the hint's `unresolved` item gives the same sentence as its `why` and the same Address as `highest`."""
    def highest(served: Served, scope: str, key: str) -> str:
        return next(row["highest"] for row in served.kinds()["registries"]
                    if (row["scope"], row["registry"]) == (scope, key))

    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    above = "-".join(("ADR", "9"))
    clause = f"; the highest ADR it holds is {highest(merged, SCOPE, 'adr')}"
    assert clause.endswith(f" {SCOPE}::ADR-3"), clause
    refused = refusal(lambda: merged.resolve(f"{SCOPE}::{above}", None))
    assert refused["code"] == "E-KB-ABSENT" and refused["message"].count("; the highest") == 1 \
        and refused["message"].endswith(clause), refused
    [item] = [item for item in merged.hint(f"see {SCOPE}::{above}")["items"] if item["class"] == "unresolved"]
    assert item["why"].endswith(clause) and item["highest"] == f"{SCOPE}::ADR-3", item
    home = Served(fx, tmp_path / "home", ("app", "team"), fx.trust('home = "team"'))
    absent = refusal(lambda: home.brief(above))
    team = f"; the highest ADR it holds is {highest(home, TEAM, 'adr')}"
    assert absent["message"].count("; the highest") == 1 and absent["message"].endswith(team), absent


def test_ac578_a_home_whose_part_was_left_out_serves_nothing(fx, tmp_path):
    served = Served(fx, tmp_path / "home-broken", ("app", "team"), fx.trust('home = "team"'))
    signature = served.folder / "team.kb.manifest.json.sig"
    signature.write_bytes(signature.read_bytes().replace(b"A", b"B", 1))
    served.service = KnowledgeService(served.folder, {"XDG_CACHE_HOME": str(tmp_path / "hb-cache"),
                                                      "HOME": str(tmp_path / "hb-home")})
    served.service.load()
    kinds = refusal(served.kinds)
    assert kinds["code"] == "E-KB-EMPTY" and kinds["found"] == (
        "app.kb.zip (E-KB-MERGE), team.kb.zip (E-KB-SIGNATURE)"), kinds
    assert served.service.status()["refused"] == [{"file": "app.kb.zip", "code": "E-KB-MERGE"},
                                                  {"file": "team.kb.zip", "code": "E-KB-SIGNATURE"}]


def test_ac578_every_address_returned_is_scoped_and_a_scope_no_part_has_is_no_part(fx, tmp_path):
    served = Served(fx, tmp_path / "team", ("app", "team"))
    answers = [served.cites(f"{SCOPE}::ADR-1"), served.citers(f"{SCOPE}::ADR-1"), served.list(f"{SCOPE}::adr"),
               served.brief(f"{SCOPE}::ADR-1"), served.hint(f"see JOB-1 and {TEAM}::ADR-1"),
               served.resolve(f"{SCOPE}::ADR-1"), served.find({"registry": f"{SCOPE}::adr", "words": ["decision"]})]
    for answer in answers:
        found = addresses_in(without(answer, ("knowledge_base",)))
        assert found and all("::" in address for address in found), (found, answer)
    nowhere = refusal(lambda: served.brief(f"{NOWHERE}::ADR-1"))
    assert nowhere["code"] == "E-KB-NO-PART" and nowhere["message"] == (
        "no part of this knowledge base has the scope nowhere"), nowhere
    assert f"{SCOPE}, team" in nowhere["next"], nowhere


# -- AC-574: part-locality ------------------------------------------------------------------------------------------


def _calls(served: Served, scope: str | None, address: str) -> list[tuple[str, Callable[[], Any]]]:
    argument = f"{scope}::{address}" if scope else address
    return [("resolve", lambda: served.resolve(argument)), ("cites", lambda: served.cites(argument)),
            ("citers", lambda: served.citers(argument)), ("brief", lambda: served.brief(argument)),
            ("short", lambda: served.brief(argument, short=True))]


def _answered(call: Callable[[], Any]) -> dict[str, Any]:
    try:
        return call()
    except TesseraError as refused:
        return {"refused": refused.to_json()}


@pytest.mark.parametrize("third", [False, True], ids=["two-parts", "with-team"])
def test_ac574_every_answer_about_a_parts_node_is_its_file_served_alone_scoped(fx, tmp_path, third):
    names = ("app", "lib", "team") if third else ("app", "lib")
    merged = Served(fx, tmp_path / "merged", names)
    for scope, name in ((LIB, "lib"), (SCOPE, "app")):
        alone = Served(fx, tmp_path / f"alone-{name}", (name,))
        prefixes = {row["prefix"] for row in alone.kinds()["registries"]}
        addresses = [node["address"] for node in alone.service.served().parts[0].graph.part.nodes]
        assert addresses, f"{name} holds no node"
        for address in addresses:
            for (tool, single), (_, both) in zip(_calls(alone, None, address), _calls(merged, scope, address)):
                one, two = _answered(single), _answered(both)
                expected = scoped_as(without(one), scope, prefixes)
                if "resolved" in expected:
                    expected["resolved"] = {**expected["resolved"], "argument": f"{scope}::{address}"}
                assert without(two) == expected, f"{tool} {scope}::{address} differs from {name} served alone"
        for row in alone.kinds()["registries"]:
            single = scoped_as(without(alone.list(row["registry"])), scope, prefixes)
            assert without(merged.list(f"{scope}::{row['registry']}")) == single, row["registry"]


def test_ac574_find_over_libs_dec_ranks_the_same_hits_with_or_without_another_part(fx, tmp_path):
    query = {"registry": "dec", "words": ["rule"]}
    alone = Served(fx, tmp_path / "alone", ("lib",)).find(query)
    for names in (("app", "lib"), ("app", "lib", "team")):
        merged = Served(fx, tmp_path / "-".join(names), names).find({**query, "registry": f"{LIB}::dec"})
        assert merged["hits"], merged
        assert without(merged) == scoped_as(without(alone), LIB, {"DEC"}), names


def test_ac574_a_hit_of_one_scoped_registry_holds_its_registry_scoped_and_bare_in_the_file_served_alone(fx, tmp_path):
    """AC-574: over the merged folder, a hit of `find <scope>::<registry>` holds `registry` `<scope>::<registry>`, the
    argument `find` takes there; over the part's file served alone it holds the bare key."""
    query = {"registry": "dec", "words": ["rule"]}
    alone = Served(fx, tmp_path / "alone", ("lib",)).find(query)
    merged = Served(fx, tmp_path / "merged", ("app", "lib")).find({**query, "registry": f"{LIB}::dec"})
    assert alone["hits"] and merged["hits"], (alone, merged)
    assert {hit["registry"] for hit in alone["hits"]} == {"dec"}, [hit["registry"] for hit in alone["hits"]]
    assert {hit["registry"] for hit in merged["hits"]} == {f"{LIB}::dec"}, [hit["registry"] for hit in merged["hits"]]


def test_ac574_find_with_words_and_no_registry_answers_both_parts_each_hit_scoped_in_its_part_s_order(fx, tmp_path):
    """AC-574, amended on 2026-12-19: `find` with a word both parts hold and no `registry` answers hits of both parts,
    each hit's `address` and `registry` scoped, its `coordinate` the merged file's content identity; the hits of `lib`
    stand in the order the same query gives over `lib.kb.zip` served alone."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    query = {"words": ["the"], "max_results": 100}
    found = merged.find(query)
    assert found["registry"] is None and found["coordinate"] == merged.kinds()["knowledge_base"]["identity"], found
    assert {hit["registry"].split("::")[0] for hit in found["hits"]} == {LIB, SCOPE}, found["hits"]
    assert all(hit["address"].startswith(hit["registry"].split("::")[0] + "::") for hit in found["hits"])
    alone = Served(fx, tmp_path / "alone", ("lib",)).find(query)
    assert [hit["address"] for hit in found["hits"] if hit["registry"].startswith(f"{LIB}::")] == [
        f"{LIB}::{hit['address']}" for hit in alone["hits"]], (found["hits"], alone["hits"])


def test_ac574_find_with_no_registry_counts_every_part_and_lists_the_parts_in_address_order(fx, tmp_path):
    """The first row counts every part's entries, as each part's file served alone counts its own; in Address order
    the hits stand part by part in the order `kinds` lists the parts, then by Registry and number within one."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    query = {"words": ["it"], "max_results": 100, "order": "address"}
    found = merged.find(query)
    alone = [Served(fx, tmp_path / f"alone-{name}", (name,)).find(query) for name in ("app", "lib")]
    assert found["stages"][0]["entries"] == sum(answer["stages"][0]["entries"] for answer in alone), (
        found["stages"][0], [answer["stages"][0] for answer in alone])
    assert found["stages"][-1]["passages"] == sum(answer["stages"][-1]["passages"] for answer in alone)
    listed = [f"{row['scope']}::{row['registry']}" for row in merged.kinds()["registries"]]
    places = [(listed.index(hit["registry"]), int(hit["entry"].split("-")[1])) for hit in found["hits"]]
    parts = {hit["registry"].split("::")[0] for hit in found["hits"]}
    assert len(parts) == 2 and len({place for place, _ in places}) > 2 and places == sorted(places), \
        [hit["address"] for hit in found["hits"]]


def _merged_order(trees: list[tuple[str, Tree]], text: str) -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    """The hits of `text` over several parts by the reference (ADR-36.2.1, ADR-36.2.7): each part's passages weighed
    over that part alone, then one list, a tie going to the part named first. Each hit is its scoped Address with the
    words it holds and those it lacks."""
    ranked = []
    for place, (scope, tree) in enumerate(trees):
        asked = tree.asked(text)
        weights = {word.text: tree.weight(word) for word in asked.words}
        for at, hit in enumerate(asked.hits):
            worth = Fraction(sum(weights[word] for word in hit.matched) ** 2, SOFTENING + hit.passage.length)
            ranked.append(((bool(hit.missing), -worth, place, at),
                           (f"{scope}::{hit.passage.address}", hit.matched, hit.missing)))
    return [said for _, said in sorted(ranked)]


MERGED_TEXTS = ("the rule holds for every part", "decision ledger rule", "clause shared zebra", "Ledger", "rule scope task",
                "it stands beside the ledger, and it holds", '"the other rule" holds', "zebra quagga")


def _parts_of(fx: MergeFixture, merged: Served, names: dict[str, str]) -> list[tuple[str, Tree]]:
    """Each part's scope and its passages, read from its file, in the order `kinds` lists the parts."""
    listed: dict[str, list[str]] = {}
    for row in merged.kinds()["registries"]:
        listed.setdefault(row["scope"], []).append(row["registry"])
    return [(scope, file_tree(fx.files[names[scope]], keys)) for scope, keys in listed.items()]


def test_over_two_parts_each_hit_is_weighed_in_its_own_and_a_tie_goes_to_the_part_kinds_lists_first(fx, tmp_path):
    # refs: AC-draft-5a42b7-4
    merged = Served(fx, tmp_path / "merged", ("app", "lib", "team"))
    names = {SCOPE: "app", LIB: "lib", TEAM: "team"}
    trees = _parts_of(fx, merged, names)
    several = 0
    for text in MERGED_TEXTS:
        found = merged.find({"words": text, "max_results": 100, "list": True})
        said = [(hit["address"], tuple(hit["matched"]), tuple(hit.get("missing", ("no field missing",))))
                for hit in found["hits"]]
        assert said == _merged_order(trees, text), text
        several += len({address.split("::")[0] for address, _, _ in said}) > 1
        for scope, _ in trees:
            alone = Served(fx, tmp_path / f"{scope}-{MERGED_TEXTS.index(text)}", (names[scope],)).find(
                {"words": text, "max_results": 100, "list": True})
            assert [hit["address"] for hit in found["hits"] if hit["address"].startswith(f"{scope}::")] == [
                f"{scope}::{hit['address']}" for hit in alone["hits"]], (text, scope)
    assert several > 3, f"{several} queries answer hits of several parts"


def test_a_tie_between_two_parts_goes_to_the_part_kinds_lists_first(fx, tmp_path):
    # refs: AC-draft-5a42b7-4
    """The titles of the second decision of `app` and of `team` hold the prefix once each, in as many bytes, and the
    prefix weighs the same in the two parts."""
    names = {SCOPE: "app", TEAM: "team-withheld"}
    merged = Served(fx, tmp_path / "merged", tuple(names.values()))
    trees = _parts_of(fx, merged, names)
    prefix = Word("adr")
    tied = [next((tree.weight(prefix), passage.length, f"{scope}::{passage.address}") for passage in tree.passages
                 if passage.text.startswith("# ") and passage.address.endswith("-2")) for scope, tree in trees]
    assert tied[0][:2] == tied[1][:2] and tied[0][0] > 0, f"the premise: a tie between two parts: {tied}"
    hits = [hit["address"] for hit in merged.find({"words": "adr", "max_results": 100})["hits"]]
    titles = [address for address in hits if address in (tied[0][2], tied[1][2])]
    assert list(dict.fromkeys(titles)) == [tied[0][2], tied[1][2]], f"{titles}: {tied[0][2]} is of the part listed first"
    assert hits == [address for address, _, _ in _merged_order(trees, "adr")]


def partial_of(payload: dict[str, Any]) -> dict[str, Any]:
    assert "partial" in payload, f"the answer says of no partial match: {sorted(payload)}"
    return payload["partial"]


def test_partial_over_several_parts_is_about_all_of_them(fx, tmp_path):
    # refs: AC-draft-5a42b7-3, AC-draft-5a42b7-4
    """`best` is the greatest of the parts', and `held_by_none` holds the words that no part holds: a word that one part
    holds is in none of them, though the other part's own answer names it."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    alone = {name: Served(fx, tmp_path / name, (name,)) for name in ("app", "lib")}
    one = merged.find({"words": "vault clause zebra"})
    singles = {name: partial_of(served.find({"words": "vault clause zebra"})) for name, served in alone.items()}
    assert singles["app"]["held_by_none"] == ["clause", "zebra"] and singles["lib"]["held_by_none"] == ["vault", "zebra"]
    assert partial_of(one) == {"words": 3, "best": max(item["best"] for item in singles.values()),
                              "held_by_none": ["zebra"]}, partial_of(one)
    for text, app, lib in (("vault ledger clause zebra", 2, 1), ("vault shared rule zebra", 1, 2)):
        bests = [partial_of(alone[name].find({"words": text}))["best"] for name in ("app", "lib")]
        assert bests == [app, lib] and partial_of(merged.find({"words": text})) == {
            "words": 4, "best": 2, "held_by_none": ["zebra"]}, (text, bests)
    assert "partial" not in merged.find({"words": "clause shared"}), "one part holds every word"
    narrow = merged.find({"words": "vault clause", "all": True})
    assert narrow["hits"] == [] and partial_of(narrow)["best"] == 1 and "--all" not in narrow["next"], narrow
    assert narrow["next"].endswith("vault clause"), narrow["next"]


def test_the_cap_over_several_parts_names_the_registry_of_the_best_passage_held_back(fx, tmp_path):
    # refs: AC-draft-5a42b7-2, AC-draft-5a42b7-4
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    trees = dict(_parts_of(fx, merged, {SCOPE: "app", LIB: "lib"}))
    held_back = trees[LIB].asked("shared rule").held_back
    assert held_back and not held_back[0].missing and not trees[SCOPE].asked("shared rule").held_back, "the premise"
    found = merged.find({"words": "shared rule", "max_results": 100})
    record, = [item for item in found["bounds"]["truncated"] if "cap" in item]
    command = shlex.split(record["next"])
    assert record["left_out"] == len(held_back) and command[:3] == ["tessr", "find", f"{LIB}::dec"], record
    assert command[command.index("--n") + 1] == str(held_back[0].passage.entry) and "--all" in command, record


def _hit(answer: dict[str, Any], address: str) -> dict[str, Any]:
    found = [hit for hit in answer["hits"] if hit["address"] == address]
    assert len(found) == 1, f"{len(found)} hits for {address}: {json.dumps(answer['hits'], indent=1)}"
    return found[0]


def test_ac574_every_address_field_of_a_find_hit_is_scoped_over_the_merged_folder(fx, tmp_path):
    """AC-574, amended on 2026-12-19: over the merged folder, a `find` hit for a section holds its `entry` scoped, and
    its `superseded_by` too when it names an Address; over `app.kb.zip` served alone and in the clone of `app`, the
    `entry` of the same section is bare."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib-retired"))
    section = _hit(merged.find({"registry": f"{SCOPE}::adr", "words": ["context"]}), f"{SCOPE}::ADR-1.1")
    assert (section["entry"], section["superseded_by"]) == (f"{SCOPE}::ADR-1", None), section
    retired = _hit(merged.find({"registry": f"{LIB}::dec", "words": ["scope"]}), f"{LIB}::DEC-1.1-scope")
    assert (retired["entry"], retired["superseded_by"]) == (f"{LIB}::DEC-1", f"{LIB}::DEC-2"), retired
    alone = _hit(Served(fx, tmp_path / "alone", ("app",)).find({"registry": "adr", "words": ["context"]}), "ADR-1.1")
    assert alone["entry"] == "ADR-1", alone
    clone, = _clone(fx, [("find", {"registry": "adr", "words": ["context"]})])
    assert _hit(clone, "ADR-1.1")["entry"] == "ADR-1", clone


ENTRY_ID = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")


def entry_written(address: str) -> str:
    """The Entry of the node at `address`, its scope kept, read here by the Address grammar apart from the engine."""
    scope, separator, bare = address.rpartition("::")
    return f"{scope}{separator}{ENTRY_ID.match(bare).group(0)}"


def named_items(answer: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Each item an answer of `brief`, `cites` or `citers` holds that names a node by `address` (ADR-12.2), with the
    field it stands in: the brief's `node`; the items of `cites`, the groups of `cited_by` and their citers, and the
    items of `across.citers` and `across.bindings`; the tool `citers`' items."""
    out = [("node", answer["node"])] if isinstance(answer.get("node"), dict) else []
    out += [("cites", item) for item in answer.get("cites") or []]
    for group in answer.get("cited_by") or []:
        out += [("cited_by", group), *(("cited_by.citers", item) for item in group["citers"])]
    if "declaration" in answer:
        out += [("citers", item) for item in answer.get("citers") or []]
    across = answer.get("across") or {}
    out += [(f"across.{field}", item) for field in ("citers", "bindings") for item in across.get(field) or []]
    return out


def entries_held(answer: dict[str, Any], where: str) -> dict[str, list[Any]]:
    """Each named item's `entry` beside the Entry its `address` names, by field, where they differ: an item naming a
    node whose fields `null` names none, `entry` `null`; an `across.bindings` item names its `target`."""
    wrong: dict[str, list[Any]] = {}
    for field, item in named_items(answer):
        named = item["target"] if field == "across.bindings" else item["address"]
        empty = named is None or (field == "cites" and item["registry"] is None)
        expected = None if empty else entry_written(named)
        if "entry" not in item or item["entry"] != expected:
            wrong.setdefault(field, []).append({"address": item.get("address"), "entry": item.get("entry", "<none>"),
                                                "expected": expected})
    return {f"{where} {field}": items for field, items in wrong.items()}


def test_ac574_every_item_that_names_a_node_names_its_entry_scoped_over_the_merged_folder(fx, tmp_path):
    """AC-574: over the merged folder, `brief <scope>::ADR-1.2` holds in its `node` `entry` `<scope>::ADR-1`; each item
    of `cites` and `cited_by`, of the tools `cites` and `citers`, and of `across.citers` and `across.bindings` in
    the briefs of `DEC-1` in `lib` and of `<scope>::ADR-1` holds `entry`, the Entry of the node it names, scoped,
    `null` where its other fields of that node are; a `hint` item for `<scope>::ADR-1.2` holds `entry` `<scope>::ADR-1`. Over
    `app.kb.zip` served alone and in the clone of `app`, the same items hold `entry` bare."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    inner = merged.brief(f"{SCOPE}::ADR-1.2")
    assert inner["node"]["entry"] == f"{SCOPE}::ADR-1", inner["node"]
    answers = {f"brief {argument}": merged.brief(argument) for argument in (f"{SCOPE}::ADR-1.2", f"{SCOPE}::ADR-1",
                                                                            f"{LIB}::DEC-1", f"{SCOPE}::ADR-2")}
    answers |= {f"cites {SCOPE}::ADR-1": merged.cites(f"{SCOPE}::ADR-1"),
                f"citers {SCOPE}::ADR-1": merged.citers(f"{SCOPE}::ADR-1"),
                f"citers {LIB}::DEC-1": merged.citers(f"{LIB}::DEC-1")}
    fields = {field for answer in answers.values() for field, _ in named_items(answer)}
    assert fields >= {"node", "cites", "cited_by", "cited_by.citers", "citers", "across.citers", "across.bindings"}, \
        f"the fixture names no item of a field the criterion asks of: {sorted(fields)}"
    wrong = {}
    for where, answer in answers.items():
        wrong |= entries_held(answer, where)
    assert not wrong, f"items whose entry is not the Entry their address names: {json.dumps(wrong, indent=1)}"
    outside = merged.brief(f"{SCOPE}::ADR-1", listed="outside_policy")
    assert all(item["entry"] == entry_written(item["address"]) for item in outside["outside_policy"]
               if item["address"] is not None), outside["outside_policy"]
    item = next(item for item in merged.hint(f"see {SCOPE}::ADR-1.2")["items"] if item["class"] == "address")
    assert (item["address"], item["entry"]) == (f"{SCOPE}::ADR-1.2", f"{SCOPE}::ADR-1"), item
    alone = Served(fx, tmp_path / "alone", ("app",))
    clone_answers = _clone(fx, [("brief", {"address": "ADR-1.2"}), ("brief", {"address": "ADR-1"}),
                                ("cites", {"address": "ADR-1"}), ("citers", {"address": "ADR-1"}),
                                ("hint", {"text": "see ADR-1.2"})])
    for where, (served_alone, clone) in {
            "brief ADR-1.2": (alone.brief("ADR-1.2"), clone_answers[0]), "brief ADR-1": (alone.brief("ADR-1"),
                                                                                         clone_answers[1]),
            "cites ADR-1": (alone.cites("ADR-1"), clone_answers[2]),
            "citers ADR-1": (alone.citers("ADR-1"), clone_answers[3])}.items():
        wrong |= entries_held(served_alone, f"alone {where}") | entries_held(clone, f"clone {where}")
    assert not wrong, f"bare items whose entry is not their Entry: {json.dumps(wrong, indent=1)}"
    assert alone.brief("ADR-1.2")["node"]["entry"] == clone_answers[0]["node"]["entry"] == "ADR-1"
    for hinted in (alone.hint("see ADR-1.2"), clone_answers[4]):
        item = next(item for item in hinted["items"] if item["class"] == "address")
        assert (item["address"], item["entry"]) == ("ADR-1.2", "ADR-1"), item


def highest_listed(listed: dict[str, Any]) -> str | None:
    numbers = {int(entry["address"].rpartition("-")[2]): entry["address"] for entry in listed["entries"]}
    return numbers[max(numbers)] if numbers else None


def test_ac574_kinds_and_the_find_plan_give_each_registry_the_highest_address_list_gives(fx, tmp_path):
    """AC-574: `kinds` and a plan of `find` give each Registry `highest`, the highest-numbered Address that `list` of
    that Registry gives, scoped over the merged folder, and `null` for a Registry `list` gives nothing of; over
    `app.kb.zip` served alone and in the clone of `app`, the same Address bare."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    rows = merged.kinds()["registries"]
    expected = {f"{row['scope']}::{row['registry']}": highest_listed(merged.list(f"{row['scope']}::{row['registry']}"))
                for row in rows}
    assert {None} != set(expected.values()) and None in expected.values(), \
        f"the fixture lists no Registry empty or none with an Entry: {expected}"
    assert {f"{row['scope']}::{row['registry']}": row["highest"] for row in rows} == expected, rows
    plan = merged.find({"plan": True})["registries"]
    assert {row["registry"]: row["highest"] for row in plan} == expected, plan
    one = merged.find({"plan": True, "registry": f"{SCOPE}::adr"})
    assert one["kind"]["highest"] == expected[f"{SCOPE}::adr"], one["kind"]
    alone = Served(fx, tmp_path / "alone", ("app",))
    bare = {row["registry"]: highest_listed(alone.list(row["registry"])) for row in alone.kinds()["registries"]}
    assert bare == {key.partition("::")[2]: value.partition("::")[2] if value else None
                    for key, value in expected.items() if key.startswith(f"{SCOPE}::")}, (bare, expected)
    assert {row["registry"]: row["highest"] for row in alone.kinds()["registries"]} == bare
    assert {row["registry"]: row["highest"] for row in alone.find({"plan": True})["registries"]} == bare
    kinds, plan_in_clone, *listed = _clone(fx, [("kinds", {}), ("find", {"plan": True}),
                                                *(("list", {"registry": key}) for key in sorted(bare))])
    in_clone = dict(zip(sorted(bare), map(highest_listed, listed)))
    assert {row["registry"]: row["highest"] for row in kinds["registries"] if row["registry"] in bare} == in_clone, \
        kinds["registries"]
    assert {row["registry"]: row["highest"] for row in plan_in_clone["registries"]
            if row["registry"] in bare} == in_clone, plan_in_clone["registries"]


def test_ac574_libs_brief_lists_the_view_fixtures_citations_in_across_and_its_own_citers_alone(fx, tmp_path):
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    brief = merged.brief(f"{LIB}::DEC-1")
    assert {(item["scope"], item["address"], item["verdict"]) for item in brief["across"]["citers"]} == {
        (SCOPE, f"{SCOPE}::ADR-1", "verified"), (SCOPE, f"{SCOPE}::ADR-2", "verified")}, brief["across"]
    assert SCOPE not in json.dumps(brief["cited_by"]), brief["cited_by"]
    later = Served(fx, tmp_path / "later", ("app", "lib-later")).brief(f"{LIB}::DEC-1")
    assert {item["verdict"] for item in later["across"]["citers"]} == {"verified-identical"}, later["across"]
    assert all(item["cited_commit"] == fx.commits["lib"] and item["target_commit"] == fx.commits["lib-later"]
               for item in later["across"]["citers"]), later["across"]


def test_ac574_each_item_of_across_carries_the_title_a_brief_of_its_node_gives(fx, tmp_path):
    """AC-574, amended on 2026-12-19: an item of `across.citers` carries its citing Entry's title, and an item of
    `across.bindings` its target's title, `null` where `target` is `null`, each as `brief` of that node gives it."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    citers = merged.brief(f"{LIB}::DEC-1")["across"]["citers"]
    assert citers and all(item["title"] == merged.brief(item["address"])["node"]["title"] is not None
                          for item in citers), \
        citers
    bindings = merged.brief(f"{SCOPE}::ADR-1")["across"]["bindings"]
    assert bindings and all(item["title"] == merged.brief(item["target"])["node"]["title"] is not None
                            for item in bindings), bindings
    retired = Served(fx, tmp_path / "retired", ("lib-retired",))
    graph = retired.service.served().parts[0].graph
    assert graph.nodes["DEC-1"]["title"] and graph.brief_title("DEC-1") is None, \
        "a retired node's brief shows no title, so an item of across naming it holds none"
    assert retired.brief("DEC-1")["node"]["title"] is None
    later = Served(fx, tmp_path / "later", ("app", "lib-later")).brief(f"{SCOPE}::ADR-1")["across"]["bindings"]
    changed = next(item for item in later if item["address"] == f"{LIB}::DEC-2")
    assert changed["target"] is None and changed["title"] is None, changed


def test_ac574_a_citation_of_a_section_of_libs_node_is_among_that_nodes_citers_in_across(fx, tmp_path):
    """A foreign Citation of `DEC-1.1-scope` cites inside `DEC-1`: the brief of `DEC-1` lists it beside the Citations of
    `DEC-1` itself, each item naming what it cites."""
    brief = Served(fx, tmp_path / "merged", ("app-section", "lib")).brief(f"{LIB}::DEC-1")
    assert sorted((item["address"], item["cites"], item["verdict"]) for item in brief["across"]["citers"]) == [
        (f"{SCOPE}::ADR-1", f"{LIB}::DEC-1", "verified"), (f"{SCOPE}::ADR-2", f"{LIB}::DEC-1", "verified"),
        (f"{SCOPE}::ADR-2", f"{LIB}::DEC-1.1-scope", "verified")], brief["across"]


def test_ac574_a_binding_of_a_citation_of_a_section_names_the_entry_of_its_target(fx, tmp_path):
    """AC-574, "every item that names a node names its Entry": `app-section`'s `ADR-2` cites `DEC-1.1-scope`, a section
    inside `lib`'s `DEC-1`, so its item of `across.bindings` names as `target` the section and as `entry` its Entry,
    `<lib>::DEC-1`, the two apart where a citation of a whole Entry makes them one."""
    brief = Served(fx, tmp_path / "merged", ("app-section", "lib")).brief(f"{SCOPE}::ADR-2")
    bindings = brief["across"]["bindings"]
    assert [(item["target"], item["entry"]) for item in bindings
            if item["target"] == f"{LIB}::DEC-1.1-scope"] == [(f"{LIB}::DEC-1.1-scope", f"{LIB}::DEC-1")], bindings
    wrong = entries_held(brief, f"brief {SCOPE}::ADR-2")
    assert not wrong, f"items whose entry is not the Entry their address names: {json.dumps(wrong, indent=1)}"


def test_ac574_ac582_coordinates_and_trees(fx, tmp_path):
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    identity = merged.kinds()["knowledge_base"]["identity"]
    lib = merged.brief(f"{LIB}::DEC-1")
    assert lib["coordinate"] == {"tree": "commit", "commit": fx.commits["lib"]}, lib["coordinate"]
    assert merged.kinds()["coordinate"] == identity and merged.hint("DEC-1")["coordinate"] == identity
    for tree in ("default", identity, fx.commits["lib"]):
        assert merged.brief(f"{LIB}::DEC-1", tree=tree) == lib, tree
    assert refusal(lambda: merged.brief(f"{LIB}::DEC-1", tree=fx.commits["app"]))["code"] == "E-KB-TREE"
    assert refusal(lambda: merged.hint("DEC-1", fx.commits["lib"]))["code"] == "E-KB-TREE"
    assert [part["scope"] for part in lib["knowledge_base"]["parts"]] == [LIB], lib["knowledge_base"]
    kinds = merged.kinds()
    assert [part["scope"] for part in kinds["parts"]] == [LIB, SCOPE], kinds
    assert all("configuration" in part and "exported_as" in part for part in kinds["parts"]), kinds["parts"]
    assert {row["scope"] for row in kinds["registries"]} == {LIB, SCOPE}, kinds["registries"]


def test_ac567_ac574_ac582_each_part_states_its_commit_and_committed_date_and_no_other_part(fx, tmp_path):
    merged = Served(fx, tmp_path, ("app", "lib"))
    parts = merged.brief(f"{LIB}::DEC-1")["knowledge_base"]["parts"]
    shown = fx.box.git(fx.box.root / "lib-clone", "show", "-s", "--format=%cI", fx.commits["lib"])
    utc = datetime.datetime.fromisoformat(shown).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert [(part["scope"], part["commit"], part["committed"]) for part in parts] == [
        (LIB, fx.commits["lib"], utc)], parts


def test_ac567_ac574_an_engine_started_under_two_clocks_a_year_apart_answers_the_same_bytes(fx, tmp_path, monkeypatch):
    folder = tmp_path / "kb"
    folder.mkdir()
    shutil.copy(_merged_file(fx, tmp_path / "made", ("app", "lib")), folder / "merged.kb.zip")
    write_lf(folder / "trust.toml", fx.trust())

    def answers(cache: str) -> list[dict[str, Any]]:
        service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path / cache), "HOME": str(tmp_path)})
        service.load()
        return [service.brief(f"{LIB}::DEC-1", None), service.kinds(), service.hint("see DEC-1 and ADR-1", None)]

    now = answers("now")
    year = 365 * 24 * 3600
    real, real_ns = time.time, time.time_ns
    monkeypatch.setattr(time, "time", lambda: real() + year)
    monkeypatch.setattr(time, "time_ns", lambda: real_ns() + year * 10**9)
    assert answers("later") == now


# -- AC-574: a scoped argument, in the clone and over the folder ----------------------------------------------------

ABOVE, UNDECLARED = "-".join(("ADR", "9")), "-".join(("XYZ", "1"))
"""An Address above the view fixture's counter of `adr`, and one of a prefix it does not declare: each hint span
unresolved, built so this file cites neither."""
NODE_FIELDS = ("path", "line", "title", "state", "registry", "entry")
"""The cited node's fields of a foreign Citation's item of `cites`, which the file does not hold (AC-333), its Entry's
Address among them (ADR-12.2)."""


def _clone(fx: MergeFixture, calls: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Each call's answer through the MCP door of the clone of `app`, every one asked in one session."""
    _, answers = kbimport.session(fx.box, fx.app, calls)
    for (tool, arguments), answer in zip(calls, answers):
        assert not answer.refused, f"the clone of app refused {tool} {arguments}: {answer.value}"
    return [answer.value for answer in answers]


def _cited(brief: dict[str, Any], address: str) -> dict[str, Any]:
    found = [item for item in brief["cites"] if item["address"] == address]
    assert len(found) == 1, f"the cites of {brief['node']['address']} hold {len(found)} items for {address}: " \
                            f"{json.dumps(brief['cites'], indent=1)}"
    return found[0]


def test_ac333_ac574_a_foreign_citations_item_holds_its_verdict_in_the_clone_and_over_the_folder(fx, tmp_path):
    """The item of `cites` for `lib`'s `DEC-1` in the brief of `ADR-1`: `verdict` `verified` in the clone of `app` and
    over the folder, `lib`'s part served beside `app` or not; over the folder the cited node's fields are `null`, the
    rest of the item the clone's."""
    clone = _cited(_clone(fx, [("brief", {"address": "ADR-1"})])[0], f"{LIB}::DEC-1")
    assert clone["verdict"] == "verified", clone
    assert all(clone[name] is not None for name in NODE_FIELDS), f"the clone names the cited node: {clone}"
    outside = {name: value for name, value in clone.items() if name not in NODE_FIELDS}
    for names in (("app", "lib"), ("app",)):
        door = _cited(Served(fx, tmp_path / "-".join(names), names).brief(f"{SCOPE}::ADR-1"), f"{LIB}::DEC-1")
        assert {name: door[name] for name in NODE_FIELDS} == dict.fromkeys(NODE_FIELDS), (names, door)
        assert {name: value for name, value in door.items() if name not in NODE_FIELDS} == outside, (names, door, clone)


def test_ac574_in_the_clone_an_argument_written_with_its_own_scope_is_its_own_address(fx):
    """In the clone of `app`, whose scope is the view fixture's: `brief`, `resolve`, `cites` and `citers` of
    `<scope>::ADR-1` answer as for `ADR-1` but for the argument, a `where` value citing `<scope>::ADR-1` as one citing
    `ADR-1`, and the hint of `<scope>::ADR-1 and <scope>::adr-01` gives the items `ADR-1 and adr-01` gives, each span
    as written; so are two spans no node answers, their near and `unresolved` items."""

    def calls(scope: str) -> list[tuple[str, dict[str, Any]]]:
        address = f"{scope}ADR-1"
        return [("brief", {"address": address}), ("resolve", {"address": address}), ("cites", {"address": address}),
                ("citers", {"address": address}),
                ("find", {"registry": "tasks", "where": [f"Carries cites {address}"]}),
                ("hint", {"text": f"{address} and {scope}adr-01"}),
                ("hint", {"text": f"{scope}{ABOVE} and {scope}{UNDECLARED}"})]

    scoped = f"{SCOPE}::ADR-1"
    answers = _clone(fx, calls("") + calls(f"{SCOPE}::"))
    bare, written = answers[:7], answers[7:]
    brief, resolved, cites, citers, found, hinted, unresolved = written
    assert brief["node"]["address"] == "ADR-1" and brief["resolved"]["argument"] == scoped, brief["resolved"]
    assert brief == {**bare[0], "resolved": {**bare[0]["resolved"], "argument": scoped}}
    assert (resolved, cites, citers) == tuple(bare[1:4])
    assert [hit["address"] for hit in found["hits"]] == ["JOB-1"], found
    assert found == bare[4]
    assert hinted["items"] and hinted["items"][0]["address"] == "ADR-1", hinted
    assert hinted == {**bare[5], "items": [{**item, "span": f"{SCOPE}::{item['span']}"} for item in bare[5]["items"]]}
    assert {"near", "unresolved"} <= {item["class"] for item in bare[6]["items"]}, bare[6]
    assert unresolved == {**bare[6], "items": [{**item, "span": f"{SCOPE}::{item['span']}"}
                                               for item in bare[6]["items"]]}


def test_ac574_over_the_folder_a_where_value_and_a_hint_span_are_read_in_their_part(fx, tmp_path):
    """Over the merged folder: `find <scope>::tasks` with a `where` value citing `<scope>::ADR-1` answers as with
    `ADR-1`, one citing `lib`'s `DEC-1` scoped is refused `E-FIND-VALUE`, as in the clone of `app`, where so is a
    `superseded-by` value, its `next:` naming the registries the field cites and never `DEC-1` bare; the hint
    of `dec-01` scoped by `lib` gives the near item `DEC-1` scoped by `lib`, as `lib`'s file served alone gives `DEC-1`
    for `dec-01`; over the
    folder of `app` alone, a span written with its scope is read as the span alone."""
    merged = Served(fx, tmp_path / "merged", ("app", "lib"))
    registry = f"{SCOPE}::tasks"
    scoped = merged.find({"registry": registry, "where": [f"Carries cites {SCOPE}::ADR-1"]})
    assert [hit["address"] for hit in scoped["hits"]] == [f"{SCOPE}::JOB-1"], scoped
    assert scoped == merged.find({"registry": registry, "where": ["Carries cites ADR-1"]})
    other = refusal(lambda: merged.find({"registry": registry, "where": [f"Carries cites {LIB}::DEC-1"]}))
    cited = "write the value as an address of adr: ADR-<n>"
    assert (other["code"], other["next"]) == ("E-FIND-VALUE", cited), other
    successor = "write the value as the address of an entry of tasks, JOB-<n>"
    _, answers = kbimport.session(fx.box, fx.app, [("find", {"registry": "tasks", "where": [where]}) for where in (
        f"Carries cites {LIB}::DEC-1", f"superseded-by = {LIB}::DEC-1")])
    assert [answer.refused for answer in answers] == [True, True], [answer.value for answer in answers]
    for answer, expected in zip(answers, (cited, successor)):
        assert "E-FIND-VALUE" in answer.value and f"next: {expected}\n" in f"{answer.value}\n", answer.value
    alone = Served(fx, tmp_path / "alone", ("lib",)).hint("see dec-01")
    assert [(item["class"], item["address"]) for item in alone["items"]] == [("near", "DEC-1")], alone
    hinted = merged.hint(f"see {LIB}::dec-01")
    assert hinted["items"] == [{**scoped_as(item, LIB, {"DEC"}), "span": f"{LIB}::{item['span']}"}
                               for item in alone["items"]], (hinted, alone)
    assert (hinted["partial"], hinted["not_shown"]) == (False, 0), hinted
    app = Served(fx, tmp_path / "app", ("app",))
    bare = app.hint("see ADR-1 and adr-01")
    assert bare["items"] and bare["items"][0]["address"] == "ADR-1", bare
    assert app.hint(f"see {SCOPE}::ADR-1 and {SCOPE}::adr-01") == {
        **bare, "items": [{**item, "span": f"{SCOPE}::{item['span']}"} for item in bare["items"]]}


# -- AC-572, AC-573: a foreign Citation's verdict at the merge, in a brief ------------------------------------------


def test_ac572_a_brief_of_the_citing_node_holds_each_bindings_verdict_and_its_cites_keep_the_exports(fx, tmp_path):
    exact = Served(fx, tmp_path / "exact", ("app", "lib")).brief(f"{SCOPE}::ADR-1")
    assert [(item["target"], item["verdict"]) for item in exact["across"]["bindings"]] == [
        (f"{LIB}::DEC-1", "verified"), (f"{LIB}::DEC-2", "verified")], exact["across"]
    later = Served(fx, tmp_path / "later", ("app", "lib-later"))
    brief = later.brief(f"{SCOPE}::ADR-1")
    changed = next(item for item in brief["across"]["bindings"] if item["address"] == f"{LIB}::DEC-2")
    assert changed["verdict"] == "foreign-changed" and changed["target"] is None, changed
    assert (changed["cited_commit"], changed["target_commit"]) == (fx.commits["lib"], fx.commits["lib-later"])
    own = next(item for item in brief["cites"] if item["address"] == f"{LIB}::DEC-2")
    assert own["verdict"] == "verified", own
    assert SCOPE not in json.dumps(later.brief(f"{LIB}::DEC-2")["across"]["citers"])


def test_ac573_a_namesake_a_part_left_out_and_a_withheld_node_bind_nothing(fx, tmp_path):
    renamed = fx.trust('[files."twin.kb.zip"]\nscope = "twin"')
    twin = Served(fx, tmp_path / "twin", ("app", "twin"), renamed)
    assert twin.brief(f"{TWIN}::DEC-1")["across"]["citers"] == []
    out = Served(fx, tmp_path / "out", ("app", "team"))
    nopart = refusal(lambda: out.brief(f"{LIB}::DEC-1"))
    assert nopart["code"] == "E-KB-NO-PART" and f"{SCOPE}, team" in nopart["next"], nopart
    withheld = Served(fx, tmp_path / "withheld", ("app", "lib-withheld"))
    one, other = refusal(lambda: withheld.brief(f"{LIB}::DEC-1")), refusal(lambda: withheld.brief(f"{LIB}::DEC-99"))
    assert one["code"] == "E-KB-ABSENT" and but_argument(one, "DEC-1") == but_argument(other, "DEC-99"), (one, other)


# -- AC-575, AC-580: what is left out ------------------------------------------------------------------------------


def _merged_file(fx: MergeFixture, where: Path, names: tuple[str, ...]) -> Path:
    folder = fx.folder(where / "in", names)
    out = where / "merged.kb.zip"
    done = kbimport.cli(fx.box, where, "kb", "merge", str(folder), "--out", str(out))
    assert done.returncode == 0, done.stderr
    return out


def test_ac575_a_merged_file_whose_part_member_changed_is_left_out_whole_and_team_is_served(fx, tmp_path):
    merged = _merged_file(fx, tmp_path / "made", ("app", "lib"))
    with zipfile.ZipFile(merged) as archive:
        members = {info.filename: archive.read(info) for info in archive.infolist()}
    members["parts/lib/text.md"] = members["parts/lib/text.md"].replace(b"Shared rule", b"Shared rulf", 1)
    served = Served(fx, tmp_path / "served", ("team",))
    (served.folder / "merged.kb.zip").write_bytes(zipped(members))
    served.service = KnowledgeService(served.folder, {"XDG_CACHE_HOME": str(tmp_path / "c"), "HOME": str(tmp_path)})
    served.service.load()
    base = served.kinds()["knowledge_base"]
    assert [part["scope"] for part in base["parts"]] == ["team"], base
    assert base["refused"] == [{"file": "merged.kb.zip", "code": "E-KB-MEMBER"}], base


def test_ac580_a_part_of_a_merged_file_older_than_not_before_is_left_out_alone(fx, tmp_path):
    members = {}
    with zipfile.ZipFile(fx.files["lib"]) as archive:
        members = {info.filename: archive.read(info) for info in archive.infolist()}
    manifest = json.loads(members["manifest.json"])
    manifest["stamp"]["committed"] = "2026-03-01T04:30:00Z"
    members["manifest.json"] = canonical(manifest)
    old = fx.out / "lib-old.kb.zip"
    old.write_bytes(zipped(members))
    kbimport.manifest_of(old).write_bytes(members["manifest.json"])
    fx.keys["lib"].sign(kbimport.manifest_of(old))
    fx.files["lib-old"] = old
    merged = _merged_file(fx, tmp_path / "made", ("app", "lib-old"))
    folder = tmp_path / "kb"
    folder.mkdir()
    shutil.copy(merged, folder / "merged.kb.zip")
    write_lf(folder / "trust.toml", fx.trust('not_before = "2026-03-02"'))
    service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path / "c"), "HOME": str(tmp_path)})
    service.load()
    base = service.kinds()["knowledge_base"]
    assert base["refused"] == [{"file": "merged.kb.zip", "part": LIB, "code": "E-KB-STALE"}], base
    assert [part["scope"] for part in base["parts"]] == [SCOPE], base


# -- the door: bounds and instructions ------------------------------------------------------------------------------


def test_ac574_a_bound_of_one_cuts_each_across_list_on_its_own_with_its_own_record(fx, tmp_path):
    bounded = fx.trust("[mcp]\nmax_results = 1\n")
    merged = fx.folder(tmp_path / "merged" / "kb", ("app", "lib"), bounded)
    alone = fx.folder(tmp_path / "alone" / "kb", ("lib",), bounded)
    call = [("brief", {"address": f"{LIB}::DEC-1"})]
    try:
        both, = kbimport.session(fx.box, merged.parent, call, "--kb", str(merged))[1]
        single, = kbimport.session(fx.box, alone.parent, call, "--kb", str(alone))[1]
    finally:
        kbimport.stop(fx.box, merged)
        kbimport.stop(fx.box, alone)
    assert not both.refused and not single.refused, (both.value, single.value)
    across = both.value["across"]
    assert len(across["citers"]) == 1 and across["truncated"] == [
        {"field": "across.citers", "total": 2, "offset": 0, "returned": 1, "next_offset": 1}], across
    assert both.value["bounds"] == single.value["bounds"], (both.value["bounds"], single.value["bounds"])
    assert without(both.value, (*LOCAL, "bounds")) == scoped_as(without(single.value, (*LOCAL, "bounds")), LIB,
                                                                {"DEC"})


STAMP = ("coordinate", "fetched", "knowledge_base", "across", "clone")
"""The fields of an answer `max_bytes` does not count (ADR-12.2)."""
CEILING = 50_000
"""The most bytes an answer over a folder of two parts holds at the default `max_bytes` (AC-574)."""


CITED = ("path", "line", "title", "state", "registry")
"""A foreign item of `cites`'s cited-node fields: an import holds them `null`, and the measured form counts them so."""
RENAMED = "library"
"""The name a trust file gives `lib.kb.zip` in AC-574's renamed folder."""


def counted(answer: dict[str, Any]) -> int:
    """The bytes of the answer's canonical JSON less its stamp."""
    return len(canonical_bytes({key: value for key, value in answer.items() if key not in STAMP}))


def measured_form(answer: dict[str, Any]) -> dict[str, Any]:
    """The form `max_bytes` measures `lib`'s answers in (ADR-12.2), written here apart from the engine: less the stamp,
    each Address of `lib`, bare or scoped by the name it is served under, `resolved`'s argument included, written
    `lib::<Address>`, each `find` hit's `registry` written `lib::<key>`, and each foreign item of `cites` with its
    cited-node fields `null`."""
    def own(value: Any) -> Any:
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if key in (*ADDRESS_FIELDS, "argument") and isinstance(item, str):
                    name, scoped, rest = item.partition("::")
                    out[key] = (f"{LIB}::{rest}" if name in (LIB, RENAMED) else item) if scoped else \
                        f"{LIB}::{item}" if item.split("-", 1)[0] == "DEC" else item
                elif key == "hits" and isinstance(item, list):
                    out[key] = [{**own(hit), "registry": f"{LIB}::{hit['registry'].rpartition('::')[2]}"}
                                for hit in item]
                else:
                    out[key] = own(item)
            return out
        if isinstance(value, list):
            return [own(item) for item in value]
        return value
    form = own({key: value for key, value in answer.items() if key not in STAMP})
    if isinstance(form.get("cites"), list):
        form["cites"] = [{**item, **dict.fromkeys(CITED)} if "scope" in item else item for item in form["cites"]]
    return form


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def bounded_clone(fx: MergeFixture, mirrored: Path, name: str, max_bytes: int | None) -> Path:
    """A clone of a mirror of `mirrored`, its ledgers fetched, whose `[mcp]` table, committed on that mirror, serves
    `claude-code` within `max_bytes`, the default when None; the clone."""
    remote = fx.box.root / f"{name}.git"
    fx.box.git(fx.box.root, "clone", "-q", "--mirror", str(mirrored), str(remote))
    clone = fx.box.clone(remote, name)
    config = (clone / CONFIG).read_text("utf-8")
    bound = "" if max_bytes is None else f"max_bytes = {max_bytes}\n"
    table = '[mcp]\nclients = ["claude-code"]\n'
    fx.box.write(clone / CONFIG, config.replace(table, table + bound) if table in config else f"{config}\n{table}{bound}")
    fx.box.commit_all(clone, "the clone bounds its answers")
    fx.box.push(clone)
    fx.box.tessr(clone, "system", "fetch")
    return clone


NAMED = {"alone": "", "merged": f"{LIB}::", "renamed": f"{RENAMED}::", "clone": ""}
"""How each source of AC-574's equality names `lib`'s Addresses and Registry in a request."""


def every_source(fx: MergeFixture, where: Path, max_bytes: int | None, sources: tuple[str, ...] = tuple(NAMED)
                 ) -> dict[str, tuple[kbimport.Answer, kbimport.Answer]]:
    """The brief of `lib`'s `DEC-1` and a `find` of every node of `dec`, at `max_bytes` (the default when None), from
    each of `sources`: `lib.kb.zip` served alone, merged with `app.kb.zip`, merged under the name `RENAMED` the trust
    file gives it, and a clone of `lib` at the commit it was exported at."""
    table = "" if max_bytes is None else f"[mcp]\nmax_bytes = {max_bytes}\n"
    trusts = {"alone": ("lib",), "merged": ("app", "lib"), "renamed": ("app", "lib")}
    answers = {}
    for source in sources:
        calls = [("brief", {"address": f"{NAMED[source]}DEC-1"}),
                 ("find", {"registry": f"{NAMED[source]}dec", "regex": "."})]
        if source == "clone":
            clone = bounded_clone(fx, fx.lib_at_export, f"lib-bounded-{where.name}-{max_bytes}", max_bytes)
            assert fx.box.git(clone, "rev-parse", "HEAD~1") == fx.commits["lib"], "lib's mirror is not at its export"
            answers[source] = tuple(kbimport.session(fx.box, clone, calls)[1])
            continue
        renamed = f'[files."lib.kb.zip"]\nscope = "{RENAMED}"\n' if source == "renamed" else ""
        folder = fx.folder(where / f"{source}-{max_bytes}" / "kb", trusts[source], fx.trust(table + renamed))
        try:
            answers[source] = tuple(kbimport.session(fx.box, folder.parent, calls, "--kb", str(folder))[1])
        finally:
            kbimport.stop(fx.box, folder)
    assert not any(answer.refused for pair in answers.values() for answer in pair), {
        source: [answer.value for answer in pair if answer.refused] for source, pair in answers.items()}
    return answers


def compared(answer: dict[str, Any]) -> dict[str, Any]:
    """`answer`'s measured form less `configuration`, which in a clone names the clone's own commit, a hash of the
    length the file's has."""
    return {key: value for key, value in measured_form(answer).items() if key != "configuration"}


def differing(forms: dict[str, dict[str, Any]], base: str) -> dict[str, dict[str, Any]]:
    return {source: {key: (value, forms[base].get(key)) for key, value in form.items() if value != forms[base].get(key)}
            for source, form in forms.items()}


@pytest.mark.parametrize("tool", ["brief", "find"])
def test_ac574_a_clone_its_file_alone_merged_and_renamed_cut_lib_at_the_same_units(fx, tmp_path, tool):
    """AC-574's clause of 2026-12-18 (ADR-12.2): the brief of `lib`'s `DEC-1`, and a `find` of every node of `dec`, keep
    the same units in a clone of `lib`, in `lib.kb.zip` served alone, merged with `app.kb.zip`, and merged under the
    name `library` the trust file gives it: equal in the measured form, Truncation records included, at most
    `max_bytes` so measured. First at 8 192 bytes, which cuts the brief and holds the `find` whole; then at exactly the
    measured size of the file's answer at 8 192, and one byte less, where every source cuts one more unit: a byte
    counted differently by any of them (an Address scoped, renamed or bare, the argument echoed) would part it from the
    others at one of the two."""
    index = ("brief", "find").index(tool)
    first = every_source(fx, tmp_path, 8192)
    exact = len(canonical_bytes(measured_form(first["alone"][index].value)))
    assert 4096 <= exact <= 8192, exact
    measured = {}
    for max_bytes, answers in ((8192, first), (exact, every_source(fx, tmp_path, exact)),
                               (exact - 1, every_source(fx, tmp_path, exact - 1))):
        sizes = {source: len(canonical_bytes(measured_form(pair[index].value))) for source, pair in answers.items()}
        assert all(size <= max_bytes for size in sizes.values()), sizes
        forms = {source: compared(pair[index].value) for source, pair in answers.items()}
        assert all(form == forms["alone"] for form in forms.values()), (max_bytes, differing(forms, "alone"))
        measured[max_bytes] = (sizes["alone"], forms["alone"]["bounds"]["truncated"])
    assert measured[exact][0] == exact and measured[exact - 1][0] < exact - 1, measured
    assert measured[exact - 1][1] != measured[exact][1], ("one byte less cuts one more unit", measured)
    if tool == "brief":
        assert first["renamed"][0].value["resolved"]["address"] == f"{RENAMED}::DEC-1", first["renamed"][0].value
        across = first["merged"][0].value["across"]
        assert across["truncated"] == [] and len(across["citers"]) == 2, across


def test_ac574_at_the_default_bound_a_clone_its_file_alone_merged_and_renamed_answer_lib_whole_and_equal(fx, tmp_path):
    """AC-574's clause of 2026-12-18 at the default `max_bytes`: the brief of `lib`'s `DEC-1`, about 10 KB, is whole from
    each source, and equal in the measured form."""
    answers = every_source(fx, tmp_path, None)
    forms = {source: compared(pair[0].value) for source, pair in answers.items()}
    assert all(form == forms["alone"] for form in forms.values()), differing(forms, "alone")
    assert forms["alone"]["bounds"]["truncated"] == [] and forms["alone"]["node"]["text"].startswith("# DEC-1"), \
        forms["alone"]["bounds"]


def test_ac574_a_clone_of_app_keeps_null_the_foreign_fields_it_cannot_fill_within_50_000_bytes(fx, tmp_path):
    """AC-574's clause of 2026-12-18 (ADR-12.2): in a clone of `app` bounded at 49 990 bytes, the brief of `ADR-1`, cut
    in its text, leaves its foreign items of `cites` no room under 50 000 bytes beside its stamp, which is never cut:
    each keeps its cited-node fields `null`, and a Truncation record after the text's counts them, none returned; the
    first, filled as `cites` fills it, would pass 50 000 bytes."""
    clone = bounded_clone(fx, fx.box.root / "scoped.git", f"app-bounded-{tmp_path.name}", 49990)
    fx.box.write(clone / ADR_1_MOVED, (clone / ADR_1_MOVED).read_text("utf-8") + "".join(
        f"Clause {number:03d} keeps the public decision whole for every reader of it.\n" for number in range(800)))
    fx.box.commit_all(clone, "ADR-1 grows past the bound")
    fx.box.push(clone)
    brief, cites = kbimport.session(fx.box, clone, [("brief", {"address": "ADR-1"}),
                                                    ("cites", {"address": "ADR-1"})])[1]
    assert not (brief.refused or cites.refused), (brief.value, cites.value)
    answer = brief.value
    foreign = [item for item in answer["cites"] if "scope" in item]
    assert foreign and all(all(item[key] is None for key in CITED) for item in foreign), foreign
    records = answer["bounds"]["truncated"]
    assert [record["field"] for record in records] == ["node.text", "cites.cited"], records
    assert records[1] == {"field": "cites.cited", "total": len(foreign), "returned": 0}, records[1]
    assert counted({**answer, "bounds": {**answer["bounds"], "truncated": records[:1]}}) <= 49990
    filled = {item["address"]: item for item in cites.value["cites"] if "scope" in item}
    assert all(filled[item["address"]][key] is not None for item in foreign for key in ("path", "title")), filled
    first = copy.deepcopy(answer)
    index = first["cites"].index(foreign[0])
    first["cites"][index] = {**foreign[0], **{key: filled[foreign[0]["address"]][key] for key in CITED}}
    first["bounds"]["truncated"] = records[:1] + ([{**records[1], "returned": 1}] if len(foreign) > 1 else [])
    assert len(canonical_bytes(first)) > 50_000, (len(canonical_bytes(first)), "the first item fits: the fill stopped early")


def test_ac574_with_max_bytes_50_000_across_holds_every_unit_max_results_keeps(fx, tmp_path):
    """AC-574's clause of 2026-12-18 (ADR-12.2): at `max_bytes` 50 000 the stamp has no share, and `across` is cut by
    `max_results` alone: the brief of `lib`'s `DEC-1` over the merged folder lists both of `app`'s citers at
    `max_results` 2, and one, with its record, at 1."""
    answers = {}
    for max_results in (2, 1):
        folder = fx.folder(tmp_path / str(max_results) / "kb", ("app", "lib"),
                           fx.trust(f"[mcp]\nmax_bytes = 50000\nmax_results = {max_results}\n"))
        try:
            answers[max_results] = kbimport.session(fx.box, folder.parent, [
                ("brief", {"address": f"{LIB}::DEC-1"})], "--kb", str(folder))[1][0]
        finally:
            kbimport.stop(fx.box, folder)
    assert not any(answer.refused for answer in answers.values()), {key: answer.value for key, answer in answers.items()}
    whole, one = answers[2].value["across"], answers[1].value["across"]
    assert len(whole["citers"]) == 2 and whole["truncated"] == [], whole
    assert len(one["citers"]) == 1 and one["truncated"] == [
        {"field": "across.citers", "total": 2, "offset": 0, "returned": 1, "next_offset": 1}], one


def test_ac574_with_the_default_bound_every_answer_over_two_parts_is_at_most_50_000_bytes(fx, tmp_path):
    """AC-574's clause of 2026-12-18: at the default `max_bytes`, every tool over the merged folder answers at most
    50 000 bytes, stamp included; `across` cut by bytes is proved on the bound itself (tests/engine/test_bounds.py)."""
    merged = fx.folder(tmp_path / "merged" / "kb", ("app", "lib"))
    calls = [("kinds", {}), ("hint", {"text": "see DEC-1, ADR-1 and the Ledger"}),
             ("list", {"registry": f"{LIB}::dec"}), ("find", {"registry": f"{LIB}::dec", "regex": "."})]
    for address in (f"{LIB}::DEC-1", f"{LIB}::DEC-2", f"{SCOPE}::ADR-1", f"{SCOPE}::ADR-2"):
        calls += [(tool, {"address": address}) for tool in ("resolve", "cites", "citers", "brief")]
    try:
        answers = kbimport.session(fx.box, merged.parent, calls, "--kb", str(merged))[1]
    finally:
        kbimport.stop(fx.box, merged)
    sizes = {f"{tool} {arguments}": len(canonical_bytes(answer.value)) for (tool, arguments), answer
             in zip(calls, answers)}
    assert not any(answer.refused for answer in answers), [answer.value for answer in answers if answer.refused]
    assert all(size <= CEILING for size in sizes.values()), sizes


def _bytes_under(root: Path, outside: Path) -> dict[str, bytes | None]:
    """Every path under `root`, `.git` included, with its bytes (`None` for a directory), but `outside`, what it holds
    and the directories that lead to it."""
    return {entry.relative_to(root).as_posix(): None if entry.is_dir() else entry.read_bytes()
            for entry in sorted(root.rglob("*")) if outside not in (entry, *entry.parents)
            and entry not in outside.parents}


def test_ac575_a_merge_and_a_session_calling_every_tool_write_nothing_but_the_merged_file_and_the_engines_cache(
        fx, tmp_path):
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    clone, home = fx.view, Path(fx.box.env["HOME"])
    engine = kbfolder.cache_dir(folder, fx.box.env)
    calls = {"kinds": {}, "list": {"registry": f"{LIB}::dec"}, "resolve": {"address": f"{LIB}::DEC-1"},
             "cites": {"address": f"{SCOPE}::ADR-1"}, "citers": {"address": f"{LIB}::DEC-1"},
             "brief": {"address": f"{LIB}::DEC-1"}, "hint": {"text": "see DEC-1 and ADR-1"},
             "find": {"registry": f"{LIB}::dec", "words": ["rule"]}, "check": {},
             "import": {"path": str(fx.files["team"])}}
    fx.box.stop()
    before = [_bytes_under(where, engine) for where in (clone, folder, home)]
    refs = fx.box.git(clone, "for-each-ref")
    beside = sorted(entry.name for entry in clone.parent.iterdir())
    try:
        fx.box.tessr(clone, "kb", "merge", str(folder), "--out", "../merged.kb.zip")
        listed = sorted(tool["name"] for tool in kbimport.tools(fx.box, tmp_path, "--kb", str(folder)))
        answers = kbimport.session(fx.box, tmp_path, list(calls.items()), "--kb", str(folder))[1]
    finally:
        kbimport.stop(fx.box, folder)
    assert listed == sorted(set(calls) - {"check"}), \
        f"the door lists {listed}, and this test calls {sorted(calls)}: every tool listed, and check, which it is not"
    refused = {tool: answer.value for tool, answer in zip(calls, answers) if answer.refused}
    assert list(refused) == ["check"] and "E-KB-READONLY" in refused["check"], refused
    assert [_bytes_under(where, engine) for where in (clone, folder, home)] == before, "a path was written"
    assert fx.box.git(clone, "status", "--porcelain") == "" and fx.box.git(clone, "for-each-ref") == refs
    after = sorted(entry.name for entry in clone.parent.iterdir())
    assert sorted(set(after) - set(beside)) == ["merged.kb.zip"] and set(beside) <= set(after), (beside, after)


def test_ac575_over_a_folder_of_two_parts_every_writing_command_is_refused_read_only(fx, tmp_path):
    folder = fx.folder(tmp_path / "kb", ("app", "lib"))
    before = sorted((entry.name, entry.read_bytes()) for entry in folder.iterdir())
    wrong = {}
    try:
        for argv in (["mint", "adr", "x"], ["check"], ["sync"], ["draft", "start"], ["fix"], ["adopt", "docs"],
                     ["setup", "converge"]):
            done = kbimport.cli(fx.box, tmp_path, *argv, env={"TESSR_KB_DIR": str(folder)})
            if done.returncode != 1 or "error[E-KB-READONLY]" not in done.stderr or (
                    "this engine serves an imported knowledge base, which is read-only, and no repository is here"
                    not in done.stderr):
                wrong[" ".join(argv)] = (done.returncode, done.stdout, done.stderr)
    finally:
        kbimport.stop(fx.box, folder)
    assert not wrong, f"commands not refused E-KB-READONLY over two parts: {wrong}"
    assert sorted((entry.name, entry.read_bytes()) for entry in folder.iterdir()) == before, "the folder was written"


def test_ac575_an_engine_restarted_after_the_merged_file_is_replaced_answers_with_the_new_identity(fx, tmp_path):
    first = _merged_file(fx, tmp_path / "first", ("app", "lib"))
    second = _merged_file(fx, tmp_path / "second", ("app", "lib-later"))
    folder = tmp_path / "kb"
    folder.mkdir()
    write_lf(folder / "trust.toml", fx.trust())
    identities = []
    for made in (first, second):
        shutil.copy(made, folder / "merged.kb.zip")
        service = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path / "cache"), "HOME": str(tmp_path)})
        service.load()
        answers = [service.kinds(), service.brief(f"{LIB}::DEC-1", None), service.hint("DEC-1", None)]
        identities.append({answer["knowledge_base"]["identity"] for answer in answers})
    assert len(identities[0]) == len(identities[1]) == 1 and identities[0] != identities[1], identities


def test_ac583_a_file_imported_by_hand_keeps_its_rename_and_same_repository_and_binds_no_citation_of_lib(
        fx, tmp_path):
    later = "later"
    rules = (f'[files."{fx.files["lib"].name}"]\nsame_repository = true\n'
             f'[files."{fx.files["lib-later"].name}"]\nsame_repository = true\nscope = "{later}"\n')
    served = Served(fx, tmp_path, ("app", "lib"), fx.trust(rules))
    added = served.service.kb_import(str(fx.files["lib-later"]), None)
    assert [part["scope"] for part in added["imported"]] == [later], added
    kinds = served.kinds()
    assert [part["scope"] for part in kinds["knowledge_base"]["parts"]] == [later, LIB, SCOPE], kinds["knowledge_base"]
    assert kinds["knowledge_base"]["refused"] == [], kinds["knowledge_base"]
    assert served.brief(f"{later}::DEC-1")["node"]["address"] == f"{later}::DEC-1"
    citers = served.brief(f"{LIB}::DEC-1")["across"]["citers"]
    assert citers and {item["verdict"] for item in citers} == {"verified"}, citers
    assert served.brief(f"{later}::DEC-1")["across"]["citers"] == []
    bindings = served.brief(f"{SCOPE}::ADR-1")["across"]["bindings"]
    assert bindings and all(item["target"] is not None and item["target"].startswith(f"{LIB}::")
                            for item in bindings), bindings
    assert (tmp_path / "kb" / fx.files["lib-later"].name).exists() is False, "the folder was written"


def _unscoped(fx: MergeFixture, folder: Path) -> str:
    """`lib.kb.zip` written again into `folder` as `nos.kb.zip`, its manifest's `stamp.scope` null, as a repository
    that declares no scope exports it, unsigned: the trust file marks it trusted."""
    members = unzipped(fx.files["lib"].read_bytes())
    manifest = json.loads(members["manifest.json"])
    manifest["stamp"]["scope"] = None
    members["manifest.json"] = canonical(manifest)
    (folder / "nos.kb.zip").write_bytes(raw_zip(list(manifest_with(members).items())))
    return '[files."nos.kb.zip"]\ntrusted = true\n'


def test_ac581_a_part_of_no_scope_is_refused_beside_another_and_by_the_merge_and_served_alone(fx, tmp_path):
    beside = fx.folder(tmp_path / "beside" / "kb", ("app",))
    write_lf(beside / "trust.toml", fx.trust(_unscoped(fx, beside)))
    service = KnowledgeService(beside, {"XDG_CACHE_HOME": str(tmp_path / "c1"), "HOME": str(tmp_path)})
    service.load()
    base = service.kinds()["knowledge_base"]
    assert [part["scope"] for part in base["parts"]] == [SCOPE] and base["refused"] == [
        {"file": "nos.kb.zip", "code": "E-KB-MERGE"}], base
    alone = tmp_path / "alone" / "kb"
    alone.mkdir(parents=True)
    write_lf(alone / "trust.toml", fx.trust(_unscoped(fx, alone)))
    merged = fx.box.tessr(tmp_path, "kb", "merge", str(alone), "--out", str(tmp_path / "out.kb.zip"), check=False)
    assert merged.returncode == 1 and "error[E-KB-MERGE]" in merged.stderr and (
        'next: name its scope in the trust file: [files."nos.kb.zip"] scope') in merged.stderr, merged.stderr
    assert not (tmp_path / "out.kb.zip").exists()
    service = KnowledgeService(alone, {"XDG_CACHE_HOME": str(tmp_path / "c2"), "HOME": str(tmp_path)})
    service.load()
    answer = service.brief("DEC-1", None)
    data = (alone / "nos.kb.zip").read_bytes()
    assert answer["node"]["address"] == "DEC-1" and "across" not in answer, answer
    assert answer["knowledge_base"]["identity"] == hashlib.sha256(unzipped(data)["manifest.json"]).hexdigest()
    assert answer["knowledge_base"]["sha256"] == hashlib.sha256(data).hexdigest(), answer["knowledge_base"]
