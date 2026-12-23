"""ADR-30.2.5's non-interference as a property, over generated repositories (support/withheld.py): what a view withholds
changes no byte of its file, or the export is refused, wherever a shown document writes it.

- The property: one generated repository holds a shown Entry for each form at each place, alone, then for forms drawn
  together by a seed the run prints; two committed trees differ by withheld things alone; under each policy, with and
  without `history`, each case's part of the two files is equal, or a file holding it is refused.
- The smallest cases the property failed on, each a whole export of a repository that holds it and nothing else of the
  kind, by `tessr kb export`'s own code.
- What the engine answers over the file, `find`, `hint`, `brief` and `list`, over the file alone and merged."""

from __future__ import annotations

import json
import random
import shutil
from dataclasses import dataclass
from typing import Any

import pytest

from support.kbimport import cli, folder, session, stop, trust
from support.kbrepos import SEP, Sandbox
from support.withheld import A, B, HOST, SMALL_ROW, Secret, built, cases, committed, policy, small_repository, tree, verdict

DRAWN = 150
"""How many cases of forms drawn together a run adds to every form alone at every place."""
POLICIES = ("block", "remove", "allow", "redact")


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory):
    """The generated repository's cases, its two trees' graphs, and the seed its drawn cases came from."""
    root = tmp_path_factory.mktemp("generated")
    box = Sandbox(root / "sandbox")
    seed = random.SystemRandom().randrange(2**32)
    all_cases = cases(seed, DRAWN)
    print(f"non-interference seed: {seed}, {len(all_cases)} cases")
    try:
        clone = built(box, all_cases)
        yield seed, all_cases, (committed(box, clone, "first", tree(A, False, all_cases)),
                                committed(box, clone, "second", tree(B, True, all_cases)))
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


@pytest.mark.parametrize("history", [False, True], ids=["no history", "history"])
@pytest.mark.parametrize("dangling", POLICIES)
def test_what_a_view_withholds_changes_no_byte_of_its_file_wherever_a_shown_entry_writes_it(generated, dangling,
                                                                                             history):
    # refs: ADR-30.2.5, AC-569
    seed, all_cases, graphs = generated
    assert [graph["verdict"]["exit"] for graph in graphs] == [0, 0], [graph["verdict"] for graph in graphs]
    found = verdict(graphs, all_cases, dangling, history)
    assert 0 < found.refused < found.judged, (f"seed {seed}", found)
    assert not found.failures, (
        f"seed {seed}, {dangling}: {len(found.failures)} of {found.judged} cases tell the two trees apart "
        f"({found.refused} refused):\n" + "\n".join(f"  {name}: {', '.join(keys)}"
                                                    for name, keys in found.failures.items()))


# -- the smallest cases -------------------------------------------------------------------------------------------

ADR_2, ADR_3, ADR_4, ROWS, LOG = (f"docs/{name}.md" for name in ("adr/ADR-002", "adr/ADR-003", "adr/ADR-004",
                                                                 "rows/row", "log"))
LINK = "[the plan](../priv/{file})"


@dataclass(frozen=True)
class Small:
    """A smallest case: the `files` of the tree, each with the Secret's `{file}`, `{path}`, `{first}` and `{rest}`, and
    `{private}`, text the view withholds, of another length in each tree; the `policies` it must hold under."""

    name: str
    files: dict[str, str]
    policies: tuple[str, ...]

    def tree(self, secret: Secret) -> dict[str, str]:
        first, _, rest = secret.name.partition(" ")
        private = "Private." if secret is A else "Private.\nMore.\nAnd more."
        return {path: text.format(file=secret.file, path=secret.path, address=secret.address, first=first, rest=rest,
                                  private=private) for path, text in self.files.items()}


SMALLEST = (
    Small("a link in the title of an entry of equal title",
          {ADR_2: f"# ADR-2 — See {LINK}\n", ADR_3: f"# ADR-3 — See {LINK}\n"}, ("remove", "redact")),
    Small("a link in the title of a retired entry's card",
          {ADR_4: f"# ADR-4 — See {LINK}\n"}, ("block", "remove", "redact")),
    Small("a link in the title of a retired entry's successor",
          {ADR_2: f"# ADR-2 — See {LINK}\n"}, ("remove", "redact")),
    Small("a link in a setext title", {ADR_2: f"ADR-2 — See {LINK}\n===\n"}, ("remove", "redact")),
    Small("a link in the header of a shown row's table",
          {ROWS: SMALL_ROW.format(header=f"See {LINK}")}, ("block", "remove", "redact")),
    Small("an autolink", {ADR_2: f"# ADR-2 — Two\n\n<{HOST}{{path}}>\n"}, POLICIES),
    Small("a url link in a table row between two backticks",
          {ADR_2: f"# ADR-2 — Two\n\n| a | b | c |\n|---|---|---|\n| ` | [x]({HOST}{{path}}) | ` |\n"}, POLICIES),
    Small("a name in a code span over two lines", {ADR_2: "# ADR-2 — Two\n\n`{first}\n{rest}`\n"}, ("redact",)),
    Small("the length of a withheld section before a shown one",
          {f"docs/adr/ADR-{1:03}.md": "# ADR-1 — One\n\n## 2. Hidden\n\n{private}\n\n## 3. Last\n"}, POLICIES),
    Small("the length of a withheld row before a shown row that holds a cut",
          {LOG: "# Log\n\n## LOG-1 — One\n\n## LOG-2 — Two\n\n{private}\n\n## LOG-3 — Three\n\nSee {address}.\n"},
          ("redact",)),
)


@pytest.fixture(scope="module")
def small(tmp_path_factory: pytest.TempPathFactory):
    """The smallest repository, and each smallest case's two trees: their commits and graphs, by the case's name."""
    root = tmp_path_factory.mktemp("small")
    box = Sandbox(root / "sandbox")
    try:
        clone = small_repository(box)
        graphs = {case.name: tuple(committed(box, clone, f"case-{at}-{secret.address}", case.tree(secret))
                                   for secret in (A, B)) for at, case in enumerate(SMALLEST)}
        yield box, clone, graphs
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


COORDINATES = ("commit", "configuration", "committed", "ledger_digest")


def outside_coordinates(run) -> dict[str, Any]:
    """The file's members less the stamp's coordinates, which AC-569 sets apart: out of the manifest, and out of
    `README.md`, which repeats the commit."""
    members = {name: data.decode("utf-8") for name, data in run.members().items()}
    manifest = json.loads(members["manifest.json"])
    members["README.md"] = members["README.md"].replace(manifest["stamp"]["commit"], "<commit>")
    manifest["stamp"] = {key: value for key, value in manifest["stamp"].items() if key not in COORDINATES}
    manifest["members"] = [item for item in manifest["members"] if item["name"] != "README.md"]
    return {**{name: text.splitlines() for name, text in members.items()}, "manifest.json": manifest}


@pytest.mark.parametrize(("case", "dangling"), [(case, dangling) for case in SMALLEST for dangling in case.policies],
                         ids=lambda value: value if isinstance(value, str) else value.name)
def test_the_smallest_case_changes_no_byte_of_the_file_or_refuses_the_export(exporter, small, case, dangling):
    # refs: ADR-30.2.5, AC-569
    graphs = small[2][case.name]
    assert [graph["verdict"]["exit"] for graph in graphs] == [0, 0], [graph["verdict"] for graph in graphs]
    runs = [exporter.run(policy(dangling), "public", answer=graph, out=f"{at}.kb.zip")
            for at, graph in enumerate(graphs)]
    if any(run.code for run in runs):
        assert all(run.code == 1 and ("error[E-KB-RESIDUE]" in run.err or "error[E-KB-DANGLING]" in run.err)
                   and not run.file.exists() for run in runs), [run.err for run in runs]
        return
    first, second = map(outside_coordinates, runs)
    told = [(name, one, other) for name in first if name != "manifest.json"
            for one, other in zip(first[name], second[name]) if one != other]
    assert first == second, "\n".join(f"{name}:\n  - {one}\n  + {other}" for name, one, other in told)


@pytest.mark.parametrize("written", [f"`<{HOST}{A.path}>`", f"<{HOST}docs/rows/row.md>", "`a` <b@example.invalid>"],
                         ids=["in a code span", "to a shown entry", "of an email address"])
def test_an_autolink_in_code_or_to_nothing_withheld_is_no_residue(exporter, small, written):
    # refs: ADR-30.2.5, AC-569
    """The gate reads a destination outside code that names a withheld file, and refuses nothing else."""
    box, clone, _ = small
    branch = f"no-residue-{len(written)}"
    graph = committed(box, clone, branch, {ADR_2: f"# ADR-2 — Two\n\nSee {written}.\n"})
    run = exporter.run(policy("remove"), "public", answer=graph)
    assert run.code == 0 and written.encode("utf-8") in run.served("ADR-2"), run.err


# -- the engine's answers over the file ---------------------------------------------------------------------------

BODY = Small("a link in a paragraph", {ADR_2: f"# ADR-2 — Two\n\nRead {LINK} of it.\n"}, ("remove", "redact"))
"""A case every policy but `allow` cuts today: the answers over its files show that the comparison can pass."""
ANSWERED = (BODY, *SMALLEST[:5], SMALLEST[8])
SHOWN = ("ADR-1", "ADR-2", "ADR-3", "ADR-4", "ROW-1")


def questions(scope: str) -> list[tuple[str, dict[str, Any]]]:
    """What an agent asks of the folder, each key and Address after `scope`, which a merged file's reader writes, or
    nothing."""
    return [*(("brief", {"address": scope + address}) for address in (*SHOWN, A.address, B.address)),
            *(("list", {"registry": scope + key}) for key in ("adr", "row")),
            *(("find", {"registry": scope + key, "words": ["plan", "initech", "lisbon"]}) for key in ("adr", "row")),
            ("hint", {"text": f"What do {', '.join(scope + address for address in (*SHOWN, A.address))} say of it?"})]


STAMPS = ("coordinate", "fetched", "knowledge_base", "ledger_digest", "configuration")
"""The keys of an answer that name the file and its commit, which differ between two commits."""


def unstamped(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: unstamped(item) for key, item in value.items() if key not in STAMPS}
    return [unstamped(item) for item in value] if isinstance(value, list) else value


OTHER = "other"


@pytest.fixture(scope="module")
def other_file(tmp_path_factory: pytest.TempPathFactory):
    """A second repository's file, whose view withholds nothing, to merge the first one with."""
    root = tmp_path_factory.mktemp("other")
    box = Sandbox(root / "sandbox")
    try:
        clone = box.initialised(box.bare(f"{OTHER}.git"), OTHER)
        box.identity(clone)
        box.tessr(clone, "mint", "adr", "Another rule")
        box.commit_all(clone, "a rule")
        box.write(root / "views.toml", 'schema = 1\n[views.all]\ninclude = ["*"]\nhistory = true\n')
        file = root / f"{OTHER}.kb.zip"
        box.tessr(clone, "kb", "export", "all", "--policy", str(root / "views.toml"), "--out", str(file))
        yield file
    finally:
        box.stop()


@pytest.mark.parametrize("merged", [False, True], ids=["alone", "merged"])
@pytest.mark.parametrize("case", ANSWERED, ids=lambda case: case.name)
def test_the_answers_over_the_file_are_the_same_whatever_the_view_withholds(small, other_file, tmp_path, case, merged):
    # refs: ADR-30.2.5, ADR-30.2.6
    box, clone, _ = small
    box.write(tmp_path / "views.toml", policy("remove"))
    answers = []
    asked = questions(f"generated{SEP}" if merged else "")
    for secret in (A, B):
        branch = f"answers-{ANSWERED.index(case)}-{merged}-{secret.address}"
        graph = committed(box, clone, branch, case.tree(secret))
        file = tmp_path / f"{secret.address}.kb.zip"
        done = box.tessr(clone, "kb", "export", "public", "--policy", str(tmp_path / "views.toml"), "--tree",
                         graph["coordinate"]["commit"], "--out", str(file), check=False)
        if done.returncode:
            assert "error[E-KB-RESIDUE]" in done.stderr, done.stderr
            return
        files = [file, other_file] if merged else [file]
        held = folder(tmp_path / secret.address / "kb", files, trust(trusted=tuple(item.name for item in files)))
        if merged:
            one = tmp_path / f"{secret.address}-merged.kb.zip"
            run = cli(box, held.parent, "kb", "merge", str(held), "--out", str(one))
            assert run.returncode == 0, run.stderr
            held = folder(tmp_path / f"{secret.address}-merged" / "kb", [one], trust(trusted=(one.name,)))
        try:
            answers.append(session(box, held.parent, asked, env={"TESSR_KB_DIR": str(held)})[1])
        finally:
            stop(box, held)
    for (tool, arguments), answer in zip(asked, answers[0]):
        assert answer.refused == ("PRIV-" in str(arguments.get("address"))), (tool, arguments, answer)
    leaks = [f"{tool} {arguments} answers {secret.file}" for secret, answered in zip((A, B), answers)
             for (tool, arguments), answer in zip(asked, answered)
             if secret.file in json.dumps(answer.value, ensure_ascii=False)]
    assert not leaks, "\n".join(leaks)
    for question, one, other in zip(asked, *answers):
        if "PRIV-" not in str(question):
            assert unstamped(one.value) == unstamped(other.value), question
