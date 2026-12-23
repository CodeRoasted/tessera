"""The ranked `find` over an imported Knowledge base (ADR-36.2.10): a file that shows everything answers as the clone, and
one that withholds ranks, counts and names by what it serves alone, each judged by the reference over the file's own
members (`support.rankedrepo.file_tree`)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.finding import ADR, ADR_PATHS, KEYS, NOTE_PATHS, finding_repo
from support.kb import unzipped
from support.mcp import declare_mcp
from support.ranked import Tree
from support.rankedrepo import SENTENCE, disagreement, file_tree, fixture_tree, generated, queries
from support.world import World, write_lf

SEED = 21
WITHHELD, WITHHELD_SECTION = f"{ADR}-2", f"{ADR}-5.1"
PART = (f'schema = 1\n[views.part]\ninclude = ["*"]\nexclude = ["{WITHHELD}", "{WITHHELD_SECTION}"]\n'
        'dangling = "remove"\nhistory = true\n')
SECRET, NOBODY = "quillwort", "quagswort"
"""A word that stands in withheld text alone, and one that nobody wrote: neither sorts beside another word."""
HIDDEN = f"so {SECRET} sign and the ledger " + "of alpha beta gamma delta " * 3
ANSWERED = {"list": True, "max_results": 100}


@dataclass
class Served:
    world: World
    repo: Path
    commit: str
    clone: Tree
    folders: dict[str, Path] = field(default_factory=dict)
    trees: dict[str, Tree] = field(default_factory=dict)
    files: dict[str, Path] = field(default_factory=dict)

    def add(self, name: str, view: str, policy: str) -> None:
        out = self.world.root / "out" / name
        out.mkdir(parents=True)
        write_lf(out / "views.toml", policy)
        file = out / f"{view}.kb.zip"
        done = self.world.tessr(self.repo, "kb", "export", view, "--policy", str(out / "views.toml"), "--tree",
                                self.commit, "--out", str(file))
        assert done.code == 0, f"tessr kb export {view}: exit {done.code}\n{done.out}{done.err}"
        self.files[name] = file
        self.folders[name] = kbimport.folder(
            self.world.root / "elsewhere" / name / "kb", [file],
            kbimport.trust(trusted=(file.name,), extra="[mcp]\nmax_calls_per_minute = 6000"))
        self.trees[name] = file_tree(file, list(KEYS))

    def ask(self, name: str | None, asked: list[dict[str, Any]], refused: int = 0) -> list[Any]:
        """The answers of the MCP door to `find`: over the folder `name`, or in the clone at the commit exported; all but
        the last `refused` are answered."""
        if name is None:
            answers = kbimport.session(self.world, self.repo, [("find", {**one, "tree": self.commit}) for one in asked])
        else:
            kb = self.folders[name]
            answers = kbimport.session(self.world, kb.parent, [("find", one) for one in asked], "--kb", str(kb))
        told = [(one, answer.value) for one, answer in zip(asked, answers[1]) if answer.refused]
        assert len(told) == refused, f"{len(told)} of {len(asked)} queries are refused, not {refused}, first {told[:1]}"
        return [answer.value for answer in answers[1]]


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("ranked-import")
    world, made = World(root), None
    try:
        repo = finding_repo(world)
        texts = generated(SEED)
        for path in (ADR_PATHS[2], f"docs/adr/{ADR}-5.md"):
            texts[path] = texts[path].replace("## 1. Context\n\n", "## 1. Context\n\n" + f"{HIDDEN}\n\n" * 40, 1)
        for path, text in texts.items():
            write_lf(repo / path, text)
        for path in (ADR_PATHS[1], NOTE_PATHS[1]):  # two documents with CR LF line ends
            (repo / path).write_bytes(texts[path].replace("\n", "\r\n").encode("utf-8"))
        declare_mcp(world, repo, max_calls_per_minute=6000)
        identity = world.tessr(repo, "system", "identity")
        assert identity.code == 0, identity.out + identity.err
        made = Served(world, repo, world.git(repo, "rev-parse", "HEAD"), fixture_tree(texts))
        made.add("all", "all", kbimport.EVERYTHING)
        made.add("part", "part", PART)
        yield made
    finally:
        if made is not None:
            for folder in made.folders.values():
                kbimport.stop(world, folder)
        world.stop_all()


def compared(answer: dict[str, Any]) -> str:
    return json.dumps({key: value for key, value in answer.items() if key not in kbimport.OUTSIDE}, sort_keys=True,
                      ensure_ascii=False)


def test_an_import_that_shows_everything_answers_the_clone_s_answers_in_its_order(served):
    # refs: AC-draft-5a42b7-4
    asked = [{"words": text, **options} for at, text in enumerate([SENTENCE, *queries("import", served.clone, 40)])
             for options in [({}, {"registry": "adr"}, {"all": True}, {"order": "address"})[at % 4]]]
    clone, imported = served.ask(None, asked), served.ask("all", asked)
    for query, one, two in zip(asked, clone, imported):
        assert compared(one) == compared(two), query
    assert sum("partial" in answer for answer in clone) > 5, "the premise: some answers are partial"


def test_the_order_over_an_import_is_the_reference_s_over_the_text_it_serves(served):
    # refs: AC-draft-5a42b7-2, AC-draft-5a42b7-4
    """Two documents have CR LF line ends: a length counts the text as it is served, one byte a line end."""
    assert [passage.text for passage in served.trees["all"].passages] == [
        passage.text for passage in served.clone.passages], "the file serves the clone's passages"
    texts = queries("crlf", served.clone, 40)
    for text, answer in zip(texts, served.ask("all", [{"words": text, **ANSWERED} for text in texts])):
        said = disagreement(answer, answer["hits"], served.clone.asked(text))
        assert said is None, f"{text!r}: {said}"


def by_text(answer: dict[str, Any]) -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    return [(hit["address"], tuple(hit["matched"]), tuple(hit.get("missing", ("no field missing",))))
            for hit in answer["hits"]]


def test_a_view_that_withholds_ranks_and_counts_by_the_text_it_serves(served):
    # refs: AC-draft-5a42b7-4
    """N, each word's count and each length are the file's: the reference over the file's own members gives the answer,
    and over the clone's passages less those withheld it would give another order."""
    tree = served.trees["part"]
    shown = {(passage.address, passage.text) for passage in tree.passages}
    assert SECRET not in "".join(passage.text for passage in tree.passages) and len(tree.passages) > 40
    texts = [f"{text} sign" for text in queries("withheld", tree, 40, most=6)]
    swayed = 0
    for text, answer in zip(texts, served.ask("part", [{"words": text, **ANSWERED} for text in texts])):
        expected = tree.asked(text)
        assert by_text(answer) == [(hit.passage.address, hit.matched, hit.missing) for hit in expected.hits], text
        row = answer["stages"][-1]
        assert (row["any_word"], row["every_word"], row["per_word"], answer.get("partial")) == (
            expected.any_word, expected.every_word, expected.per_word, expected.partial), text
        whole = served.clone.asked(text, kept=lambda passage: (passage.address, passage.text) in shown)
        swayed += [hit.passage.text for hit in whole.hits] != [hit.passage.text for hit in expected.hits]
    assert swayed > 5, f"weights counted over withheld text give another order for {swayed} queries of {len(texts)}"


def test_a_word_that_stands_in_withheld_text_alone_answers_as_one_nobody_wrote(served):
    # refs: AC-draft-5a42b7-4
    """In every shape a query takes, the two answers are the same bytes once the two words are swapped; in the clone
    they differ, so the text withheld was there to leak."""
    assert SECRET.encode() not in unzipped(served.files["part"].read_bytes())["text.md"]
    shapes = [{"words": "{}"}, {"words": "{} sign"}, {"words": "sign {} the ledger"}, {"words": "{} sign", "all": True},
              {"words": '"so {}" sign'}, {"registry": "adr", "words": "alpha {}", "n": "1..5"},
              {"registry": "adr", "words": "{} beta", "plan": True}, {"words": "{} gamma", "order": "address"},
              {"registry": "adr", "words": "delta {}", "section": ["Context"], "max_results": 100}]

    def said(name: str | None, word: str) -> list[str]:
        asked = [{**shape, "words": shape["words"].format(word)} for shape in shapes]
        return [compared(answer).replace(word, "<word>") for answer in served.ask(name, asked)]

    hidden, nobody = said("part", SECRET), said("part", NOBODY)
    for shape, one, two in zip(shapes, hidden, nobody):
        assert one == two, shape
    assert [json.loads(answer)["partial"]["held_by_none"] for answer in hidden[:4]] == [["<word>"]] * 4
    assert json.loads(hidden[1])["hits"], "the other word is answered"
    assert all(one != two for one, two in zip(said(None, SECRET), said(None, NOBODY)))


def test_a_query_with_no_word_over_an_import_is_as_in_the_clone(served):
    # refs: AC-draft-5a42b7-4
    """An empty string and an empty array ask no word over a file too; a text with no word is refused there as well."""
    asked = [{"registry": "adr", "words": ""}, {"registry": "adr", "words": []}, {"registry": "adr", "words": [""]},
             {"words": "?"}]
    clone, imported = served.ask(None, asked, refused=2), served.ask("all", asked, refused=2)
    for query, one, two in zip(asked[:2], clone, imported):
        assert compared(one) == compared(two) and one["hits"], query
    for query, one, two in zip(asked[2:], clone[2:], imported[2:]):
        assert isinstance(one, str) and one == two and "error[E-FIND-QUERY]" in one, (query, one, two)


def test_the_command_over_an_import_prints_the_marks_the_clone_prints(served):
    # refs: AC-draft-5a42b7-3, AC-draft-5a42b7-4
    """The text output, its stamp aside, for a partial match, a phrase and `--all`."""
    kb = served.folders["all"]
    for argv in (("adr", "sign", "zebra"), ("adr", '"so quagga" ledger'), ("adr", "--all", "sign", "zebra")):
        clone = kbimport.cli(served.world, served.repo, "find", *argv, "--tree", served.commit)
        imported = kbimport.cli(served.world, kb.parent, "find", *argv, env={"TESSR_KB_DIR": str(kb)})
        assert clone.returncode == imported.returncode == 0, clone.stderr + imported.stderr
        one, two = ([line for line in done.stdout.splitlines() if not line.startswith("stamp: ")]
                    for done in (clone, imported))
        assert one == two and any(line.startswith("none of the passages searched") for line in two), (argv, two[:6])
