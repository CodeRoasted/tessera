"""AC-576 step 4's instrument (tools/measure/kb_equality.py): the lists it reads from an Entry's text, the Addresses it
scopes, and, run as processes over two clones of the view fixture merged into one folder, the recording of each clone
and the check of the merged folder's door against them: `0 differences` and the refusals of the Global registry both
parts declare when the door answers as the clones do, each difference named by its tool, argument and path when a
recorded answer is changed. The instrument is a measurement script, not a module of the package, so it is loaded
from its path."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support import kbimport
from support.kbrepos import SRC, Sandbox, view_fixture
from support.world import REPO, run_bounded, write_lf

SCRIPT = REPO / "tools" / "measure" / "kb_equality.py"
SEP = "::"
SCOPES = ("alpha", "beta")
"""Two clones of the view fixture, each of the scope its remote's name gives it."""


def load_script():
    spec = importlib.util.spec_from_file_location("kb_equality", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kb_equality = load_script()

ADDRESS = "-".join(("ADR", "1"))
"""An Address of the view fixture, built so this file cites nothing; `address(n)` builds the others."""


def address(prefix: str, number: str) -> str:
    return "-".join((prefix, number))


LISTS = f"""# The lists of the run

Some prose before the lists.

## Step 4, `find` over the part

Each a registry and its filters:

1. `adr`, words `ledger vault`, any of them;
2. `lexicon`, `n` `1..20`, words `ledger`, the Global registry
   both parts declare;
3. `adr`, `regex` `{address("ADR", "[0-9]")}`, `list`, `offset` `1`.

## Step 4, `hint`

Each text as written:

1. `Is {address("ADR", "1")} in force?`, an Address;
2. `Read {address("ADR", "2")} and {address("JOB", "1")}`, two Addresses;
3. `Explain {address("ADR", "99")} to me`, an Address above its Registry's counter.

## Step 5, the questions

None.
"""
LISTS_FILE = {"alpha": "tools/measure/kb_sessions_lists.md", "beta": "tools/kb_sessions_lists.md"}
"""Where each clone holds its lists: `alpha` as the public repository does, `beta` as the private one (AC-576)."""


# -- the lists and the scoping, in this process ---------------------------------------------------------------------
@pytest.mark.reads_repository
def test_the_lists_are_read_from_the_files_text_each_filter_typed_and_the_commentary_left_out():
    finds, texts = kb_equality.lists(LISTS)
    assert finds == [
        {"registry": "adr", "words": "ledger vault", "any": True},
        {"registry": "lexicon", "n": "1..20", "words": "ledger"},
        {"registry": "adr", "regex": address("ADR", "[0-9]"), "list": True, "offset": 1}], finds
    assert texts == [f"Is {address('ADR', '1')} in force?",
                     f"Read {address('ADR', '2')} and {address('JOB', '1')}",
                     f"Explain {address('ADR', '99')} to me"], texts
    assert kb_equality.find_query(f"`rulings`, `section` `Why`, `where` `Informs cites {address('ADR', '30')}`, "
                                  "`order` `address`, `max_results` `5`;") == {
        "registry": "rulings", "section": ["Why"], "where": [f"Informs cites {address('ADR', '30')}"],
        "order": "address", "max_results": 5}


@pytest.mark.reads_repository
@pytest.mark.parametrize("text, refused", [
    (LISTS.replace("`n` `1..20`", "`near` `1..20`"), "a find filter the grammar does not read: '`near` `1..20`'"),
    (LISTS.replace("1. `adr`, words", "1. adr, words"), "a find item that does not start with its Registry"),
    (LISTS.replace("## Step 4, `hint`", "## Step 5, `hint`"), "no list of `hint` under a heading naming Step 4"),
], ids=["unknown-filter", "unquoted-registry", "no-hint-list"])
def test_a_list_the_grammar_does_not_read_stops_the_instrument_naming_the_piece(text, refused):
    with pytest.raises(kb_equality.Stop) as stopped:
        kb_equality.lists(text)
    assert refused in str(stopped.value), str(stopped.value)


def committed(root: Path, files: dict[str, str]) -> str:
    """A repository at `root` whose one commit holds `files`; that commit."""
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=60)
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(root / path, text)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, timeout=60)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q",
                    "--allow-empty", "-m", "lists"], check=True, timeout=60)
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, encoding="utf-8",
                          check=True, timeout=60).stdout.strip()


@pytest.mark.reads_repository
@pytest.mark.parametrize("files, held", [({}, 0), (dict.fromkeys(LISTS_FILE.values(), LISTS), 2)],
                         ids=["none", "both"])
def test_a_commit_holding_no_lists_file_or_both_stops_the_recording(tmp_path, files, held):
    """AC-576: each part's lists are read from the one file its repository keeps them in, at the part's commit."""
    commit = committed(tmp_path, {"README.md": "# x\n", **files})
    with pytest.raises(kb_equality.Stop) as stopped:
        kb_equality.lists_file(tmp_path, commit)
    assert f"holds {held} of the lists' files" in str(stopped.value), str(stopped.value)


KINDS = [{"registry": "adr", "prefix": "ADR", "declared": {"former": ["DN"]}},
         {"registry": "lexicon", "prefix": "WORD", "global": True, "declared": {"former": []}}]


@pytest.mark.reads_repository
def test_a_hits_registry_is_scoped_in_the_clones_answer_and_no_other_registry():
    """AC-574: step 4 scopes each `find` hit's `registry` in the clone's answer before it compares, as the door scopes
    it over the merged folder; a `registry` outside a hit, such as a `list` answer's, is kept as written."""
    part = kb_equality.Part("alpha", KINDS)
    found = part.scoped({"registry": "adr", "hits": [{"registry": "adr", "address": address("ADR", "1")}]})
    assert found == {"registry": "adr", "hits": [{"registry": f"alpha{SEP}adr",
                                                  "address": f"alpha{SEP}{address('ADR', '1')}"}]}, found


@pytest.mark.reads_repository
def test_each_address_the_text_writes_in_the_parts_prefixes_is_scoped_in_any_case_and_no_other_word():
    part = kb_equality.Part("alpha", KINDS)
    text = (f"{address('ADR', '30')}.2.7 and {address('adr', '012')}, {address('DN', '4')}, {address('WORD', '1')}; "
            f"beta{SEP}{address('ADR', '3')}, {address('JOB', '2')}, E-KB-ABSENT and X{address('ADR', '1')}")
    assert part.scoped_text(text) == (
        f"alpha{SEP}{address('ADR', '30')}.2.7 and alpha{SEP}{address('adr', '012')}, alpha{SEP}{address('DN', '4')}, "
        f"alpha{SEP}{address('WORD', '1')}; beta{SEP}{address('ADR', '3')}, {address('JOB', '2')}, E-KB-ABSENT and "
        f"X{address('ADR', '1')}")


@pytest.mark.reads_repository
def test_the_fields_ac333_and_ac574_set_aside_differ_freely_and_any_other_is_named_by_its_path():
    part = kb_equality.Part("alpha", KINDS)
    clone = {"refused": False, "value": {
        "coordinate": {"tree": "commit"}, "fetched": "2026-12-17", "resolved": {"argument": ADDRESS},
        "node": {"address": ADDRESS, "title": "Public decision"},
        "coverage": {"case_variants": [1], "excluded": {"files": 2, "mentioning": 3}},
        "bounds": {"truncated": [{"field": "coverage.case_variants", "total": 519}]},
        "cited_by": [{"address": address("ADR", "2"), "citers": [{"address": f"beta{SEP}{address('ADR', '9')}"}]}]}}
    door = {"refused": False, "value": {
        "coordinate": "abc", "fetched": None, "knowledge_base": {"parts": []}, "across": {"also": []},
        "resolved": {"argument": f"alpha{SEP}{ADDRESS}"}, "node": {"address": f"alpha{SEP}{ADDRESS}",
                                                                   "title": "Public decision"},
        "coverage": {"case_variants": None, "excluded": {"files": 2, "mentioning": None}}, "bounds": {"truncated": []},
        "cited_by": [{"address": f"alpha{SEP}{address('ADR', '2')}",
                      "citers": [{"address": f"beta{SEP}{address('ADR', '9')}"}]}]}}
    assert kb_equality.difference("brief", f"alpha{SEP}{ADDRESS}", clone, door, part) == []
    door["value"]["node"]["title"] = "Another title"
    door["value"]["coverage"]["excluded"]["files"] = 5
    assert kb_equality.difference("brief", f"alpha{SEP}{ADDRESS}", clone, door, part) == [
        f"brief alpha{SEP}{ADDRESS}: 2 fields differ",
        '  coverage.excluded.files\n    clone: 2\n    door:  5',
        '  node.title\n    clone: "Public decision"\n    door:  "Another title"']


@pytest.mark.reads_repository
def test_every_address_field_of_a_find_hit_is_scoped_in_the_clones_answer_and_a_bare_one_at_the_door_differs():
    """AC-576 step 4, amended on 2026-12-19: a hit's `entry` and `superseded_by` are Address fields, scoped in the
    clone's answer as `address` is, so the door's hit equals the clone's only when it scopes them too."""
    part = kb_equality.Part("alpha", KINDS)
    section, entry, successor = f"{ADDRESS}.1", ADDRESS, address("ADR", "2")
    clone = {"refused": False, "value": {"registry": "adr", "hits": [
        {"address": section, "entry": entry, "superseded_by": successor},
        {"address": successor, "entry": successor, "superseded_by": None}]}}
    door = {"refused": False, "value": {"registry": "adr", "hits": [
        {"address": f"alpha{SEP}{section}", "entry": f"alpha{SEP}{entry}", "superseded_by": f"alpha{SEP}{successor}"},
        {"address": f"alpha{SEP}{successor}", "entry": f"alpha{SEP}{successor}", "superseded_by": None}]}}
    assert kb_equality.difference("find", f"alpha{SEP}adr", clone, door, part) == []
    door["value"]["hits"][0] |= {"entry": entry, "superseded_by": successor}
    assert kb_equality.difference("find", f"alpha{SEP}adr", clone, door, part) == [
        f"find alpha{SEP}adr: 2 fields differ",
        f'  hits[0].entry\n    clone: "alpha{SEP}{entry}"\n    door:  "{entry}"',
        f'  hits[0].superseded_by\n    clone: "alpha{SEP}{successor}"\n    door:  "{successor}"']


@pytest.mark.reads_repository
def test_a_foreign_citations_cited_node_fields_differ_freely_and_its_verdict_is_compared():
    """AC-333's third stated difference: in an item of `cites` for a foreign Citation, the one carrying its `scope`,
    the cited node's `path`, `line`, `title`, `state` and `registry`, which the import answers `null`, and the
    Truncation record naming the items a clone could not fill (ADR-12.2)."""
    part = kb_equality.Part("alpha", KINDS)
    foreign = f"lib{SEP}{address('DEC', '1')}"
    cited = {"address": foreign, "code": None, "scope": "lib", "verdict": "verified"}
    clone = {"refused": False, "value": {"cites": [
        {"address": address("ADR", "2"), "code": None, "title": "Secret plan", "registry": "adr",
         "path": "docs/adr/secret-plan.md", "line": 1, "state": "active"},
        {**cited, "title": "Shared rule", "registry": f"lib{SEP}dec", "path": "docs/dec/shared-rule.md", "line": 1,
         "state": "active"}]}}
    door = {"refused": False, "value": {"cites": [
        {**clone["value"]["cites"][0], "address": f"alpha{SEP}{address('ADR', '2')}"},
        {**cited, **dict.fromkeys(kb_equality.CITED_NODE)}]}}
    assert kb_equality.difference("brief", f"alpha{SEP}{ADDRESS}", clone, door, part) == []
    clone["value"]["bounds"] = {"truncated": [{"field": "cites.cited", "total": 1, "returned": 0}]}
    door["value"]["bounds"] = {"truncated": []}
    assert kb_equality.difference("brief", f"alpha{SEP}{ADDRESS}", clone, door, part) == [], \
        "the record of the foreign items a clone could not fill (ADR-12.2) is set aside with their fields"
    door["value"]["cites"][1]["verdict"] = "unverified"
    door["value"]["cites"][0]["title"] = None
    assert kb_equality.difference("brief", f"alpha{SEP}{ADDRESS}", clone, door, part) == [
        f"brief alpha{SEP}{ADDRESS}: 2 fields differ",
        '  cites[0].title\n    clone: "Secret plan"\n    door:  null',
        '  cites[1].verdict\n    clone: "verified"\n    door:  "unverified"']


@pytest.mark.reads_repository
def test_a_refusal_equals_the_clones_as_written_and_an_answer_never_equals_a_refusal():
    part = kb_equality.Part("alpha", KINDS)
    clone = {"refused": True, "value": f"error[E-X]: {address('ADR', '9')} is not here"}
    assert kb_equality.difference("brief", "a", clone, dict(clone), part) == []
    scoped = {"refused": True, "value": f"error[E-X]: alpha{SEP}{address('ADR', '9')} is not here"}
    assert kb_equality.difference("brief", "a", clone, scoped, part)[0] == "brief a: clone refused, door refused"
    lines = kb_equality.difference("brief", "a", clone, {"refused": False, "value": {}}, part)
    assert lines[0] == "brief a: clone refused, door answered", lines


@pytest.mark.reads_repository
def test_a_hint_span_naming_an_address_no_node_names_is_answered_not_here_by_the_door_and_set_aside():
    part = kb_equality.Part("alpha", KINDS, [ADDRESS, address("ADR", "2")])
    above = f"alpha{SEP}{address('ADR', '9')}"
    shown = {"address": f"alpha{SEP}{ADDRESS}", "class": "address", "span": f"alpha{SEP}{ADDRESS}", "why": "address"}
    near = {"address": address("ADR", "2"), "class": "near", "span": address("ADR", "9"), "why": "did you mean"}
    clone = {"refused": False, "value": {"items": [{**shown, "address": ADDRESS, "span": ADDRESS}, near]}}
    not_here = {"address": above, "class": "unresolved", "span": above,
                "why": "is not in this knowledge base: its repository never allocated it"}
    door = {"refused": False, "value": {"items": [shown, not_here]}}
    assert kb_equality.difference("hint", "t", clone, door, part, spans=True) == []
    door["value"]["items"][1] = {**near, "address": f"alpha{SEP}{address('ADR', '2')}", "span": above}
    assert kb_equality.difference("hint", "t", clone, door, part, spans=True) == [], (
        "a near item of the door's equal to the clone's is no difference")
    door["value"]["items"][1] = {**not_here, "class": "near"}
    lines = kb_equality.difference("hint", "t", clone, door, part, spans=True)
    assert lines and lines[0] == "hint t: 2 fields differ" and "items[1].address" in lines[1], lines
    assert part.absent(f"alpha{SEP}{address('adr', '009')}") and part.absent(address("DN", "9"))
    assert not part.absent(f"alpha{SEP}{address('adr', '002')}") and not part.absent(address("JOB", "9"))


# -- the instrument, run over a merged folder ------------------------------------------------------------------------
def _with_lists(box: Sandbox, clone: Path, scope: str) -> None:
    """`clone` holding the lists in the file its repository keeps them in (`LISTS_FILE`), committed, pushed and
    fetched."""
    box.write(clone / LISTS_FILE[scope], LISTS)
    box.commit_all(clone, "the lists fixed before the run")
    box.push(clone)
    box.tessr(clone, "system", "fetch")


@pytest.fixture(scope="module")
def merged(tmp_path_factory: pytest.TempPathFactory):
    """Two clones of the view fixture, each with its lists Entry, and a knowledge folder of their merged file."""
    root = tmp_path_factory.mktemp("kb-equality")
    box = Sandbox(root / "box")
    try:
        clones = {}
        parts = root / "parts"
        parts.mkdir()
        for scope in SCOPES:
            clone = view_fixture(box, scope)
            _with_lists(box, clone, scope)
            shutil.copy(kbimport.exported(box, clone, root / "out" / scope), parts / f"{scope}.kb.zip")
            clones[scope] = clone
        write_lf(parts / "trust.toml", kbimport.trust(trusted=tuple(f"{scope}.kb.zip" for scope in SCOPES)))
        folder = root / "kb"
        folder.mkdir()
        done = kbimport.cli(box, root, "kb", "merge", str(parts), "--out", str(folder / "merged.kb.zip"))
        assert done.returncode == 0, f"tessr kb merge: exit {done.returncode}\n{done.stdout}{done.stderr}"
        write_lf(folder / "trust.toml", kbimport.trust(trusted=("merged.kb.zip",)))
        yield box, clones, folder
    finally:
        box.stop()


def run(box: Sandbox, cwd: Path, *argv: str):
    env = {name: value for name, value in box.env.items() if name != "TESSR_KB_DIR"}
    return run_bounded([sys.executable, str(SCRIPT), *argv], cwd=cwd, env={**env, "PYTHONPATH": str(SRC)},
                       capture_output=True, encoding="utf-8")


@pytest.fixture(scope="module")
def recordings(merged, tmp_path_factory: pytest.TempPathFactory):
    box, clones, _ = merged
    where = tmp_path_factory.mktemp("recordings")
    out = {}
    for scope, clone in clones.items():
        out[scope] = where / f"{scope}.json"
        done = run(box, where, "record", str(clone), "--out", str(out[scope]))
        assert done.returncode == 0, f"record {scope}: exit {done.returncode}\n{done.stdout}\n{done.stderr}"
    return out


@pytest.mark.reads_repository
def test_record_holds_every_address_of_the_graph_and_each_list_answered_by_the_clone(merged, recordings):
    recording = json.loads(recordings["alpha"].read_text("utf-8"))
    assert recording["format"] == kb_equality.FORMAT and len(recording["commit"]) == 40, recording["commit"]
    assert ADDRESS in recording["addresses"] and len(recording["brief"]) == len(recording["addresses"]), (
        recording["addresses"])
    assert [asked["query"] for asked in recording["find"]] == kb_equality.lists(LISTS)[0]
    assert [asked["text"] for asked in recording["hint"]] == kb_equality.lists(LISTS)[1]
    assert not any(asked["answer"]["refused"] for asked in recording["find"] + recording["hint"]), recording["find"]
    blob = subprocess.run(["git", "rev-parse", f"{recording['commit']}:{LISTS_FILE['alpha']}"], cwd=merged[1]["alpha"],
                          capture_output=True, encoding="utf-8", check=True, timeout=60).stdout.strip()
    assert recording["lists"] == {"path": LISTS_FILE["alpha"], "blob": blob, "text": LISTS}, recording["lists"]
    beta = json.loads(recordings["beta"].read_text("utf-8"))["lists"]
    assert (beta["path"], beta["text"]) == (LISTS_FILE["beta"], LISTS), beta


@pytest.mark.reads_repository
def test_check_prints_0_differences_and_the_refusals_of_the_global_registry_both_parts_declare(merged, recordings,
                                                                                                tmp_path):
    box, _, folder = merged
    done = run(box, tmp_path, "check", str(folder), *map(str, recordings.values()), "--budget-runs", "1")
    lines = done.stdout.splitlines()
    assert done.returncode == 0 and lines[-1] == "0 differences", (
        f"exit {done.returncode}\n{done.stdout}\n{done.stderr}")
    for bare in (address("WORD", "1"), "lexicon"):
        assert f"{bare}: refused E-KB-AMBIGUOUS, naming alpha{SEP}{bare}, beta{SEP}{bare}" in done.stdout, done.stdout
    assert [line for line in lines if line.startswith("start, ")], done.stdout


@pytest.mark.reads_repository
def test_a_changed_answer_is_one_difference_named_by_its_tool_argument_and_path(merged, recordings, tmp_path):
    box, _, folder = merged
    recording = json.loads(recordings["beta"].read_text("utf-8"))
    index = recording["addresses"].index(ADDRESS)
    title = recording["brief"][index]["value"]["node"]["title"]
    recording["brief"][index]["value"]["node"]["title"] = "A title the clone never gave"
    changed = tmp_path / "beta.json"
    write_lf(changed, json.dumps(recording))
    done = run(box, tmp_path, "check", str(folder), str(recordings["alpha"]), str(changed), "--budget-runs", "0")
    assert done.returncode == 1 and done.stdout.splitlines()[-1] == "1 differences", (
        f"exit {done.returncode}\n{done.stdout}\n{done.stderr}")
    assert (f"brief beta{SEP}{ADDRESS}: 1 fields differ\n  node.title\n    clone: \"A title the clone never gave\"\n"
            f"    door:  {json.dumps(title)}") in done.stdout, done.stdout
