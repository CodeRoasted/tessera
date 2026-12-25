"""AC-539 to AC-542 (ADR-26.2.26): `tessr init` and `tessr setup declare` depart from today's defaults only on evidence
counted in the tree, print it, and hold in a `held:` line what falls below the bar; `storage.include` makes a listed
path a candidate, a single file cited by section is drafted as a Registry, and a file of the four names comes in on
both pieces of evidence. Every id a fixture writes is built from its parts, so no line of this file cites anything."""

from __future__ import annotations

import json
import tomllib
from collections import Counter
from pathlib import Path

from support.appending import APPEND
from support.underscores import scored, starred
from support.world import SRC, World, local_repo_with, path_first, write_lf, write_sitecustomize

P = "ADR"
CONFIG = ".tessera/registries.toml"


def clone_of(world: World, files: dict[str, str], name: str = "corpus") -> Path:
    """A clone of a remote whose `main` holds `files` and no `.tessera/`."""
    remote = world.bare(f"{name}.git")
    seed = world.repo(f"{name}-seed")
    for rel, text in files.items():
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seed / rel, text)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    world.record_default(seed, remote)
    clone = world.clone(remote, name)
    world.clones.append(clone)
    return clone


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def records(count: int, folder: str = "docs/decisions", lead: str = "") -> dict[str, str]:
    return {f"{folder}/{lead}{n:04}-r{n}.md": f"# {n}. Record {n}\n\nText.\n" for n in range(1, count + 1)}


def ac539_files(tokens: list[int], link: bool) -> dict[str, str]:
    """AC-539's fixture: five records, and `docs/notes.md` writing `tokens` as dashed ids, and the link to record 5."""
    words = " ".join(f"{P}-{n:04}" for n in tokens)
    linked = f" and [{P} 5](decisions/0005-r5.md)" if link else ""
    return {**records(5), "docs/notes.md": f"# Notes\n\nSee {words}{linked}.\n"}


def plan(world: World, repo: Path, *argv: str):
    planned = world.tessr(repo, "init", "--plan", *argv)
    assert planned.code == 0, shown(planned)
    return planned


def drafted(world: World, repo: Path) -> dict:
    answer = json.loads(plan(world, repo, "--json").out)
    return answer["steps"][0]["answer"]


def proposal(answer: dict, key: str) -> dict:
    return next(item for item in answer["proposals"] if item.get("registry") == key and item["declared"])


def test_ac539_evidence_sets_the_prefix_prints_its_counts_and_holds_the_same_bytes_run_again(world):
    repo = clone_of(world, ac539_files([2, 3, 4], True))
    first = plan(world, repo)
    lines = first.out.splitlines()
    assert (f"    prefix [{P}]: 1 link names a file of docs/decisions as {P} <n>, each its own number; 3 tokens {P}-<n> "
            "name 3 numbers the folder holds (the folder's name gives DEC)") in lines, shown(first)
    assert f'prefix = "{P}"' in lines, shown(first)
    assert plan(world, repo).out == first.out
    second = clone_of(world, ac539_files([2, 3, 4], True), "corpus-two")
    assert plan(world, second).out.replace("corpus-two", "corpus") == first.out
    answer = drafted(world, repo)
    assert json.loads(plan(world, repo, "--json").out)["steps"][0]["answer"] == answer
    assert proposal(answer, "decisions")["evidence"] == [{
        "key": "prefix", "value": P, "counts": {"names": 0, "links": 1, "tokens": 3, "numbers": 3},
        "line": f"prefix [{P}]: 1 link names a file of docs/decisions as {P} <n>, each its own number; 3 tokens "
                f"{P}-<n> name 3 numbers the folder holds (the folder's name gives DEC)"}], answer


def test_ac539_evidence_below_the_bar_is_held_never_dropped(world):
    repo = clone_of(world, ac539_files([2, 3], False))
    planned = plan(world, repo)
    lines = planned.out.splitlines()
    assert "    prefix [DEC]" in lines and 'prefix = "DEC"' in lines, shown(planned)
    assert (f"held: prefix {P} for docs/decisions: 2 tokens {P}-<n> name 2 numbers the folder holds, and 3 distinct "
            f'numbers propose it; prefix = "{P}" declares it') in lines, shown(planned)
    assert proposal(drafted(world, repo), "decisions")["evidence"] == []


def test_an_id_in_emphasis_is_evidence_in_either_spelling_and_one_inside_a_word_is_none(world):
    # refs: ADR-7.2, ADR-26.2.26, UGD-8.2.8.1, AC-draft-32c1f8-8
    prose = f"# Notes\n\n~{P}-0002~, ~~see {P}-0003~~ and ~{P}-0004\nholds~, not my_{P}-0005_file.\n"
    planned = {}
    for spell in (starred, scored):
        repo = clone_of(world, {**records(5), "docs/notes.md": spell(prose)}, spell.__name__)
        planned[spell] = plan(world, repo).out.replace(spell.__name__, "corpus")
    assert f"3 tokens {P}-<n> name 3 numbers the folder holds" in planned[starred], planned[starred]
    assert planned[scored] == planned[starred]


def ac540_files(link_wrong: bool = False) -> dict[str, str]:
    """AC-540's fixture, smaller: 40 records, 24 dashed tokens naming 18 numbers, 28 tokens with a space, and 34 links
    each naming its own file's number; `link_wrong` adds one link whose text names another number."""
    numbers = list(range(1, 19)) + list(range(1, 7))
    dashed = " ".join(f"{P}-{n:04}" for n in numbers)
    spaced = " ".join(f"{P} {n}" for n in range(1, 29))
    links = " ".join(f"[{P} {n}](decisions/{n:04}-r{n}.md)" for n in range(1, 35))
    wrong = f" [{P} 7](decisions/0008-r8.md)" if link_wrong else ""
    return {**records(40), "docs/notes.md": f"# Notes\n\n{dashed}\n\n{spaced}\n\n{links}{wrong}\n"}


def test_ac540_links_bind_the_prefix_the_spaced_tokens_are_held_and_the_dashed_tokens_resolve_once_adopted(world):
    repo = clone_of(world, ac540_files())
    planned = plan(world, repo)
    lines = planned.out.splitlines()
    assert (f"    prefix [{P}]: 34 links name a file of docs/decisions as {P} <n>, each its own number; 24 tokens "
            f"{P}-<n> name 18 numbers the folder holds (the folder's name gives DEC)") in lines, shown(planned)
    assert (f"held: 28 tokens write {P} <n> with a space; Tessera reads an id written with a dash, so they cite "
            "nothing") in lines, shown(planned)
    written = world.tessr(repo, "init", "--defaults")
    assert written.code == 0, shown(written)
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-qm", "Declare")
    world.git(repo, "push", "-q", "origin", "main")
    landed = world.tessr(repo, "init")
    assert landed.code == 0, shown(landed)
    brief = world.tessr(repo, "brief", f"{P}-6", "--json", "--list", "cited-by")
    assert brief.code == 0, shown(brief)
    citers = {(item["path"], item["line"], item["kind"]) for item in json.loads(brief.out)["cited_by"]}
    assert ("docs/notes.md", 3, "address") in citers, brief.out


def test_ac540_a_link_written_with_another_number_proposes_the_folders_prefix_and_holds_the_evidence(world):
    repo = clone_of(world, ac540_files(link_wrong=True))
    planned = plan(world, repo)
    lines = planned.out.splitlines()
    assert "    prefix [DEC]" in lines, shown(planned)
    assert any(line.startswith(f"held: prefix {P} for docs/decisions: docs/notes.md:7 links docs/decisions/0008-r8.md "
                               f"as {P} 7, a file of another number") for line in lines), shown(planned)


def test_ac540_the_names_come_first_and_a_link_of_another_prefix_is_held(world):
    files = {**records(6, lead=f"{P}-"), "docs/notes.md": f"# Notes\n\n[DR 3](decisions/{P}-0003-r3.md)\n"}
    repo = clone_of(world, files)
    planned = plan(world, repo)
    lines = planned.out.splitlines()
    assert any(line.startswith(f"    prefix [{P}]: 6 file names state {P}") for line in lines), shown(planned)
    assert any(line.startswith("held: prefix DR for docs/decisions: 1 link names a file") for line in lines), \
        shown(planned)


def roadmap(sections: int = 4) -> str:
    return "# Roadmap\n\n" + "".join(f"## {n}. Step {n}\n\nText {n}.\n\n" for n in range(1, sections + 1))


def test_ac541_a_roadmap_cited_by_section_is_drafted_as_a_registry_and_its_links_resolve_once_adopted(world):
    files = {"docs/roadmap.md": roadmap(), "docs/guide/a.md": "# A\n\nSee [roadmap §3](../roadmap.md#3-step-3).\n"}
    repo = clone_of(world, files)
    planned = plan(world, repo)
    lines = planned.out.splitlines()
    assert "  docs/roadmap.md: a document cited by section. Declare it as a registry? [Y/n]" in lines, shown(planned)
    assert "docs/roadmap.md: a document cited by section: 4 labelled headings and 1 link into them" in lines, \
        shown(planned)
    written = world.tessr(repo, "init", "--defaults")
    assert written.code == 0, shown(written)
    storage = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["roadmap"]
    assert storage["prefix"] == "RM" and storage["storage"]["candidates"] == "named", storage
    assert storage["storage"]["include"] == ["roadmap.md"] and storage["storage"]["path"] == "docs", storage
    assert storage["document"]["labels"][0]["syntax"] == "{label}. ", storage
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-qm", "Declare")
    world.git(repo, "push", "-q", "origin", "main")
    landed = world.tessr(repo, "init")
    assert "not adopted: docs/roadmap.md, which roadmap's include lists, states no number; its adoption gives it the " \
        "next one" in landed.out.splitlines(), shown(landed)
    adopted = world.tessr(repo, "adopt", "docs/roadmap.md")
    assert adopted.code == 0, shown(adopted)
    checked = world.tessr(repo, "check")
    assert checked.code == 0, shown(checked)
    brief = world.tessr(repo, "brief", "RM-1.3", "--json", "--list", "cited-by")
    assert [(item["path"], item["line"]) for item in json.loads(brief.out)["cited_by"]] == [("docs/guide/a.md", 3)], \
        brief.out


def test_ac541_without_a_link_or_with_an_unknown_stem_the_draft_declares_nothing_and_names_the_command(world):
    uncited = clone_of(world, {"docs/roadmap.md": roadmap(), "docs/x.md": "# X\n"})
    planned = plan(world, uncited)
    assert ("held: docs/roadmap.md: 4 labelled headings and 0 links into them; to declare it as a registry: tessr "
            "setup declare docs/roadmap.md") in planned.out.splitlines(), shown(planned)
    unknown = clone_of(world, {"docs/plan-of-record.md": roadmap(),
                               "docs/x.md": "# X\n\n[plan §2](plan-of-record.md#2-step-2)\n"}, "unknown")
    planned = plan(world, unknown)
    assert ("held: docs/plan-of-record.md: 4 labelled headings and 1 link into them; to declare it as a registry: "
            "tessr setup declare docs/plan-of-record.md --prefix <PREFIX>") in planned.out.splitlines(), shown(planned)
    assert "registries.roadmap" not in planned.out, shown(planned)


def test_ac541_setup_declare_of_one_file_writes_the_drafts_declaration(world):
    repo = clone_of(world, {"docs/roadmap.md": roadmap(), "docs/x.md": "# X\n"})
    declared = world.tessr(repo, "setup", "declare", "docs/roadmap.md")
    assert declared.code == 0, shown(declared)
    table = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]["roadmap"]
    assert table["storage"] == {"kind": "directory", "path": "docs", "candidates": "named",
                                "include": ["roadmap.md"], "file_name": "{PREFIX}-{n}.md"}, table
    assert [(rule["on"], rule["syntax"]) for rule in table["document"]["labels"]] == [("heading", "{label}. ")], table


def include_config(include: str, exclude: str = "") -> str:
    return ('schema = 15\n\n[project]\nname = "corpus"\n\n[allocator]\nremote = "origin"\n\n[registries.roadmap]\n'
            'prefix = "RM"\ntitle = "Roadmap"\ncounter_start = 1\n\n[registries.roadmap.storage]\nkind = "directory"\n'
            f'path = "docs"\ncandidates = "named"\n{include}{exclude}')


def test_ac541_the_key_makes_the_listed_path_a_candidate_and_a_path_exclude_covers_is_refused(world):
    repo = clone_of(world, {"docs/roadmap.md": roadmap(), "docs/x.md": "# X\n"})
    (repo / ".tessera").mkdir()
    write_lf(repo / CONFIG, include_config('include = ["roadmap.md", "gone.md"]\n'))
    valid = world.tessr(repo, "setup", "validate", "--worktree")
    assert valid.code == 0, shown(valid)
    world.git(repo, "add", ".tessera")
    world.git(repo, "commit", "-qm", "Declare")
    world.git(repo, "push", "-q", "origin", "main")
    world.tessr(repo, "init")
    adopted = world.tessr(repo, "adopt", "docs/roadmap.md")
    assert adopted.code == 0, shown(adopted)
    checked = world.tessr(repo, "check")
    assert checked.code == 0 and "E-ENTRY-UNREGISTERED" not in checked.err, shown(checked)
    write_lf(repo / CONFIG, include_config('include = ["roadmap.md"]\n', 'exclude = ["road*.md"]\n'))
    refused = world.tessr(repo, "setup", "validate", "--worktree")
    assert refused.code != 0 and "E-CONFIG-SEMANTIC" in refused.err, shown(refused)
    assert "registries.roadmap.storage.include[0]" in refused.err, shown(refused)


def design(index_links: bool, index_sections: bool) -> dict[str, str]:
    """Three design documents of numbered sections and an `index.md`: with `index_sections` of numbered sections and a
    link to its own section 1, which is no evidence, else of one unlabelled section; `docs/guide.md` links its
    section 2 with `index_links`."""
    files = {f"docs/design/s{n}.md": f"# S{n}\n\n## 1 One\n\nText.\n\n## 2 Two\n\nText.\n" for n in range(1, 4)}
    files["docs/design/index.md"] = ("# Index\n\nSee [part 1](#1-part-1).\n\n"
                                     + "".join(f"## {n} Part {n}\n\nText.\n\n" for n in range(1, 4))
                                     if index_sections else "# Index\n\n## 2 Part\n\nText.\n\n## Overview\n\n- [S1](s1.md)\n")
    files["docs/guide.md"] = "# Guide\n\n" + ("See [index §2](design/index.md#2-part-2).\n" if index_links else "No link.\n")
    return files


def test_ac542_an_index_with_labelled_sections_and_a_citing_link_is_included_and_one_with_one_piece_is_held(world):
    repo = clone_of(world, design(True, True))
    planned = plan(world, repo)
    lines = planned.out.splitlines()
    assert "include [index.md]: docs/design/index.md: 3 labelled headings, 1 link from another file" in lines, \
        shown(planned)
    assert 'include = ["index.md"]' in lines and 'exclude = ["index.md"]' not in lines, shown(planned)
    headings = plan(world, clone_of(world, design(False, True), "headings"))
    assert ('held: docs/design/index.md: 3 labelled headings, 0 links from another file; include = ["index.md"] in '
            "[registries.design-notes.storage] brings it in") in headings.out.splitlines(), shown(headings)
    assert 'exclude = ["index.md"]' in headings.out.splitlines(), shown(headings)
    linked = plan(world, clone_of(world, design(True, False), "linked"))
    assert any(line.startswith("held: docs/design/index.md: 0 labelled nodes, 1 link from another file;")
               for line in linked.out.splitlines()), shown(linked)


def test_ac542_a_readme_the_template_numbers_is_a_record_and_no_file_of_the_four_names(world):
    files = {f"docs/rfcs/{n:04}-r{n}/README.md": f"# R{n}\n\n## 1 One\n\nText.\n\n## 2 Two\n\nText.\n"
             for n in range(1, 4)}
    files["docs/guide.md"] = "# Guide\n\nSee [r2 §2](rfcs/0002-r2/README.md#2-two).\n"
    registries = ('schema = 15\n\n[project]\nname = "readmes"\n\n[registries.rfc]\nprefix = "RFC"\ntitle = "RFCs"\n'
                  'counter_start = 1\n\n[registries.rfc.storage]\nkind = "directory"\npath = "docs/rfcs"\n'
                  'file_name = "{n:04}-{title}/README.md"\n')
    repo = local_repo_with(world, files, registries=registries, name="readmes")
    detected = world.tessr(repo, "setup", "detect", "rfc", "--plan")
    assert detected.code == 0, shown(detected)
    assert "include" not in detected.out and "held:" not in detected.out, shown(detected)


def test_ac542_setup_detect_proposes_the_include_with_its_evidence_line(world):
    registries = ('schema = 15\n\n[project]\nname = "design"\n\n[registries.design-notes]\nprefix = "DN"\n'
                  'title = "Design notes"\ncounter_start = 1\n\n[registries.design-notes.storage]\nkind = "directory"\n'
                  'path = "docs/design"\n')
    repo = local_repo_with(world, design(True, True), registries=registries, name="design")
    detected = world.tessr(repo, "setup", "detect", "design-notes", "--plan")
    assert detected.code == 0, shown(detected)
    lines = detected.out.splitlines()
    assert '+include = ["index.md"]' in lines, shown(detected)
    assert "  include [index.md]: docs/design/index.md: 3 labelled headings, 1 link from another file" in lines, \
        shown(detected)



PARSE_SHIM = APPEND + '''import os

from tessr.documents import markdown

_log = os.environ["TESSR_TEST_PARSE_LOG"]
_parse = markdown._BlockParser.parse


def _logged(self):
    """Each markdown parse, one line holding the document's first line. The block parser's method, looked up on each
    parse, so a module that bound `markdown.parse` before this ran is counted too."""
    _append(_log, (self.source[0].text if self.source else "") + "\\n")
    return _parse(self)


markdown._BlockParser.parse = _logged
'''
"""Logs every markdown parse a `tessr` process makes, the engine's among them, to `TESSR_TEST_PARSE_LOG`."""


def test_ac539_a_repeated_plan_parses_no_file_its_evidence_read_and_prints_the_same_bytes(world, tmp_path):
    """A draft records what it read of each file in the derived index (`evidence`), so `init --plan` run again on the
    same bytes, by the engine that ran the first or by a fresh one reading the index, parses none of the files it read
    only for their evidence: the citation table reads its own record of each. Before the record, every repeated plan
    parsed every markdown file of the tree again (ethereum/EIPs at 05c188b0: 5.69 s warm before, 6.87 s after). The
    folder the plan declares is still read for its proposed form, so this fixture's other files carry a heading of
    their own, `# Journal`, and none of them may be parsed again: among them two files of the same bytes in two
    folders, whose links resolve apart, and a folder judged as it stands, whose root titles the plan reads."""
    journal = {f"docs/journal/{name}.md": f"# Journal of {name}\n\nSee {P}-0002.\n" for name in ("alpha", "beta", "gamma")}
    journal.update({path: f"# Journal copy\n\nSee [{P} 5](../decisions/0005-r5.md).\n"
                    for path in ("docs/copy.md", "docs/journal/copy.md")})
    journal.update({f"EIPS/eip-{n}.md": f"# Journal proposal {n}\n\nText.\n" for n in range(1, 4)})
    repo = clone_of(world, {**ac539_files([2, 3, 4], True), **journal})
    shim, log = tmp_path / "parse-shim", tmp_path / "parses.log"
    write_sitecustomize(shim, PARSE_SHIM)
    env = {"PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_PARSE_LOG": str(log)}
    world.tessr(repo, "system", "engine", "stop")

    def planned() -> tuple[str, list[str]]:
        log.unlink(missing_ok=True)
        result = world.tessr(repo, "init", "--plan", env=env)
        assert result.code == 0, shown(result)
        return result.out, log.read_text("utf-8").splitlines() if log.exists() else []

    def again(parsed: list[str]) -> list[str]:
        return [line for line in parsed if line.startswith("# Journal") or line == "# Notes"]

    first, cold = planned()
    assert len(again(cold)) == 9, f"the first plan parses each of the nine evidence files once: {cold}"
    assert "2 links name a file of docs/decisions" in first, f"a link is read from its own file's folder:\n{first}"
    assert "EIPS: 3 numbered documents" in first, f"the EIPS folder is judged as it stands:\n{first}"
    repeated, warm = planned()
    assert repeated == first, f"the repeated plan printed other bytes:\n{first}\n---\n{repeated}"
    assert again(warm) == [], f"the repeated plan, same engine, parsed again {again(warm)}; every parse: {warm}"
    world.tessr(repo, "system", "engine", "stop")
    fresh, restarted = planned()
    assert fresh == first, f"a fresh engine's plan printed other bytes:\n{first}\n---\n{fresh}"
    assert again(restarted) == [], (f"a fresh engine's repeated plan parsed again {again(restarted)}; every parse: "
                                    f"{restarted}")
    changed = ac539_files([2, 3], False)["docs/notes.md"]
    write_lf(repo / "docs/notes.md", changed)
    world.git(repo, "commit", "-qam", "notes changed")
    edited, reparsed = planned()
    carried = Counter(text.split("\n", 1)[0] for path, text in journal.items()) + Counter(["# Notes"])
    assert "# Notes" in again(reparsed) and Counter(again(reparsed)) <= carried, (
        f"the changed file is parsed again, and no evidence file twice: {reparsed}")
    other = clone_of(world, {**ac539_files([2, 3], False), **journal}, "corpus-two")
    assert edited == plan(world, other).out.replace("corpus-two", "corpus"), (
        f"the plan of the changed bytes is not a fresh clone's:\n{edited}")
