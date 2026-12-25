"""A declared name between underscores that markdown shows as emphasis cites its Entry, as between asterisks, and
between any others it does not (ADR-23.2.3, N2): on the names fixture (`support.names`), each text beside its twin in
asterisks, read by `tessr brief`, by `tessr check`, by the count of a mint's plan and by `tessr fix name`."""

from __future__ import annotations

import random
from pathlib import Path

from support.names import ENTRIES, edit_row, findings, name_citers, names_fixture
from support.underscores import MARK, SCORE, STAR, places, scored, starred, write_both
from support.view import ok
from support.world import write_lf

Cited = dict[str, list[tuple[int, str]]]
A = "docs/a.md"


def citers(world, repo: Path) -> dict[tuple[str, str], Cited]:
    """By spelling and name of text, the lines each Entry is cited on by name, each with the span written."""
    out: dict[tuple[str, str], Cited] = {}
    for name, _ in ENTRIES:
        for path, line, span in name_citers(world, repo, name, "HEAD"):
            folder, file = path.split("/")[1:]
            out.setdefault((folder, file.removesuffix(".md")), {}).setdefault(name, []).append((line, span))
    return out


def read(world, texts: dict[str, str]) -> tuple[dict[str, Cited], dict[str, Cited]]:
    """The citations by name of each text of `texts`, with asterisks and with underscores."""
    repo = names_fixture(world)
    write_both(repo, texts)
    world.commit_all(repo, "each text in its two spellings")
    found = citers(world, repo)
    return tuple({name: item for (folder, name), item in found.items() if folder == spelling}
                 for spelling in (STAR, SCORE))


def cite_alike(world, texts: dict[str, str], expected: dict[str, Cited]) -> None:
    star, score = read(world, texts)
    assert star == expected
    assert score == expected


SHAPES = {
    "one": "~Ledger~", "two": "~~Ledger~~", "three": "~~~Ledger~~~", "closing": "~the Ledger~",
    "opening": "~Ledger holds it~", "in-asterisks": "*~Ledger~*", "possessive": "~Ledger~'s head",
    "bold-closing": "~~see the Ledger~~", "stop": "~Ledger~.", "stop-inside": "~the Ledger.~", "dash": "~Ledger~-based",
    "in-brackets": "(~Ledger~)", "a-mark-left": "~~Ledger~", "after-accents": "é ~Ledger~",
}


def test_every_shape_of_emphasis_cites_the_name_as_asterisks_do(world):
    # refs: ADR-23.2.3, UGD-12.6, AC-draft-32c1f8-10
    cite_alike(world, {name: f"# A\n\n{text}\n" for name, text in SHAPES.items()},
               {name: {"Ledger": [(3, "Ledger")]} for name in SHAPES})


PLACES = {
    "heading": ("## On ~Ledger~", 3), "underlined-heading": ("The ~Ledger~\n---", 3),
    "header-cell": ("| ~Ledger~ | b |\n|---|---|\n| c | d |", 3),
    "body-cell": ("| a | b |\n|---|---|\n| c | ~the Ledger~ |", 5),
    "list-item": ("- a\n- ~Ledger~", 4), "link-text": ("[~Ledger~](https://example.invalid/)", 3),
    "round-a-link": ("~[Ledger](https://example.invalid/)~", 3),
    "ends-on-the-next-line": ("~Ledger\nholds it~", 3), "began-on-the-line-before": ("~see the\nLedger~", 4),
}


def test_every_place_of_the_name_scope_cites_as_with_asterisks(world):
    # refs: ADR-23.2.3, UGD-12.6, AC-draft-32c1f8-10
    cite_alike(world, {name: f"# A\n\n{text}\n" for name, (text, _) in PLACES.items()},
               {name: {"Ledger": [(line, "Ledger")]} for name, (_, line) in PLACES.items()})


def test_the_citation_is_the_name_and_none_of_its_marks(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    """Where the name starts, which `brief` does not say, a refusal does: the name retired, each is refused at its
    `L`, and the code is the one it has between asterisks."""
    repo = names_fixture(world)
    texts = {name: f"# A\n\n{text}\n" for name, text in SHAPES.items()}
    write_both(repo, texts)
    world.commit_all(repo, "before the name ends")
    world.git(repo, "checkout", "-q", "-b", "rename")
    ok(world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Allocation ledger"), "retire the name")
    edit_row(repo, "Ledger", "Allocation ledger")
    world.git(repo, "add", "-A")
    assert sorted(findings(world.tessr(repo, "check", "--tree", "staged", "--json"))) == sorted(
        ("E-CITE-NAME-RETIRED", f"docs/{folder}/{name}.md:{line}:{column}") for folder in (STAR, SCORE)
        for name, text in texts.items() for line, column in places(text, "Ledger"))


WHOLE = {
    "longer-name": ("~File registry~", {"File registry": [(3, "File registry")]}),
    "over-a-line": ("~Knowledge\nbase~", {"Knowledge base": [(3, "Knowledge\nbase")]}),
    "alias": ("~AC~ holds", {"Acceptance criteria": [(3, "AC")]}),
    "two-names": ("~Ledger~ and ~Engine~", {"Ledger": [(3, "Ledger")], "Engine": [(3, "Engine")]}),
    "a-number-past-the-mark": ("~Engine~-2", {"Engine": [(3, "Engine")]}),
    "a-path-before-the-mark": ("tools/~Ledger~", {"Ledger": [(3, "Ledger")]}),
    "a-dot-inside": ("~Node.js~", {"Node.js": [(3, "Node.js")]}),
}


def test_a_mark_bounds_a_name_and_the_longest_between_two_is_read(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    cite_alike(world, {name: f"# A\n\n{text}\n" for name, (text, _) in WHOLE.items()},
               {name: cited for name, (_, cited) in WHOLE.items()})


NOTHING = {
    "a-mark-inside-the-name": "_File_ registry", "a-mark-between-lines": "_Knowledge_\nbase",
    "inside-a-word": "my_Ledger_file", "word-after": "_Ledger_file", "word-before": "my_Ledger_",
    "never-closed": "_Ledger", "never-opened": "Ledger_", "escaped": "\\_Ledger\\_",
    "closed-in-the-next-paragraph": "_Ledger\n\nend_", "word-after-inside": "_Ledger_file is old_",
    "other-case": "_ledger_", "plural": "_Ledgers_", "file": "_Ledger.md_",
    "number-inside": "_Engine-2_", "path-inside": "_tools/Ledger_", "span": "`_Ledger_`", "fence": "```\n_Ledger_\n```", "indented-code": "    _Ledger_",
    "html-block": "<div>\n_Ledger_\n</div>", "quote": "> _Ledger_",
    "destination": "[a](https://example.invalid/_Ledger_)",
    "definition": "[a][r]\n\n[r]: https://example.invalid/_Ledger_",
}


def test_where_no_name_stands_alone_or_none_is_read_nothing_is_cited(world):
    # refs: ADR-23.2.3, UGD-12.6, AC-draft-32c1f8-10
    _, score = read(world, {name: f"# A\n\n{text}\n" for name, text in NOTHING.items()})
    # `_File_ registry` holds no name of the longer Entry, and no capital for the shorter.
    assert score == {}


def test_a_case_variant_in_underscores_is_listed_as_one(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    repo = names_fixture(world)
    texts = {"variants": "# A\n\n~ledger~\n\n~~the LEDGER~~\n\n~see\nledger~\n", "none": "# A\n\nmy~ledger~file\n"}
    write_both(repo, texts)
    world.commit_all(repo, "case variants")
    listed = ok(world.tessr(repo, "brief", "Ledger", "--json"), "brief").json()["coverage"]["case_variants"]
    found = {(item["path"], item["line"]) for item in listed if "/s" in item["path"]}
    assert {line for path, line in found if path == "docs/star/variants.md"} == {3, 5, 8}
    assert {line for path, line in found if path == "docs/score/variants.md"} == {3, 5, 8}
    assert not [line for path, line in found if path == "docs/score/none.md"]


def test_a_name_that_holds_such_underscores_is_cited_whole(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    repo = names_fixture(world)
    ok(world.tessr(repo, "mint", "global", "__init__"), "mint __init__")
    # A cell is read as markdown shows it: the row states the underscores escaped.
    edit_row(repo, "__init__", "\\_\\_init\\_\\_")
    text = "# A\n\n__init__ runs first.\n\nThen __init__.\n\nmy__init__ and __init__py do not.\n\n`__init__`\n"
    write_lf(repo / A, text)
    world.commit_all(repo, "a name of underscores")
    assert name_citers(world, repo, "__init__", "HEAD") == [(A, 3, "__init__"), (A, 5, "__init__")]


COUNTED = ("# A\n\nThe ~Gate~ opens.\n\n~~The Gate~~ closes.\n\n~see the\nGate~ now.\n\n"
           "Not my~Gate~file, ~Gate~file nor `~Gate~`.\n")


def test_the_plan_of_a_mint_counts_the_names_in_underscores(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    repo = names_fixture(world)
    for spell in (starred, scored):
        text = spell(COUNTED).replace("Not my*Gate*file, *Gate*file", "Not my_Gate_file, _Gate_file")
        write_lf(repo / A, text)
        world.git(repo, "add", A)
        [gate] = ok(world.tessr(repo, "mint", "global", "Gate", "--plan", "--json"), "plan").json()["names"]
        assert (spell, gate["citations"], gate["files"]) == (spell, 3, 1)
        plan = ok(world.tessr(repo, "mint", "global", "Gate", "--plan"), "plan").out
        assert '"Gate" would make 3 citations in 1 file' in plan.splitlines()
        assert sorted(line.strip().split(": ")[0] for line in plan.splitlines() if line.strip().startswith(A)) == [
            f"{A}:3:6", f"{A}:5:7", f"{A}:8:1"]


REWRITTEN = {
    "one": "~Ledger~", "closing": "~the Ledger~", "bold": "~~Ledger~~ and ~~~Ledger~~~", "cell": "| ~Ledger~ |\n|---|",
    "heading": "## ~Ledger~", "link": "[~Ledger~](https://example.invalid/)", "over": "~see the\nLedger~",
    "possessive": "~Ledger~'s head",
}
KEPT = "# K\n\nmy_Ledger_file, _Ledger_file, \\_Ledger\\_ and `_Ledger_`\n"


def test_fix_name_rewrites_the_name_and_leaves_the_marks(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    repo = names_fixture(world)
    texts = {name: f"# A\n\n{text}\n" for name, text in REWRITTEN.items()}
    write_both(repo, texts)
    write_lf(repo / "docs/kept.md", KEPT)
    world.commit_all(repo, "before the rename")
    ok(world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Register"), "retire the name")
    edit_row(repo, "Ledger", "Register")
    ok(world.tessr(repo, "fix", "name", "Ledger", "Register"), "fix name")
    for folder, spell in ((STAR, starred), (SCORE, scored)):
        assert {name: (repo / f"docs/{folder}/{name}.md").read_text("utf-8") for name in texts} == {
            name: spell(text).replace("Ledger", "Register") for name, text in texts.items()}
    assert (repo / "docs/kept.md").read_text("utf-8") == KEPT
    world.git(repo, "add", "-A")
    assert findings(world.tessr(repo, "check", "--tree", "staged", "--json")) == []


NAMES = ("Ledger", "File registry", "Registry", "Knowledge base", "AC", "Node.js")
WORDS = ("old", "a_b", "é", "(so)", "ledger", "my_Ledger_file", "Ledger_x", "File")


def built(rng: random.Random) -> str:
    out = []
    for _ in range(rng.randint(2, 5)):
        run = " ".join(rng.choice(NAMES + WORDS) for _ in range(rng.randint(0, 2)))
        mark = MARK * rng.randint(0, 3)
        out.append(" ".join(part for part in (mark + rng.choice(NAMES), run, rng.choice(NAMES) + mark) if part))
    return rng.choice((" ", "\n")).join(out)


def test_over_seeded_texts_the_two_spellings_of_one_emphasis_cite_the_same_names(world):
    # refs: ADR-23.2.3, AC-draft-32c1f8-10
    rng = random.Random(5)
    texts = {f"t{number}": f"# A\n\n{built(rng)}\n" for number in range(200)}
    star, score = read(world, texts)
    assert len(star) == len(texts)
    differing = {name: (scored(text), star.get(name), score.get(name)) for name, text in texts.items()
                 if star.get(name) != score.get(name)}
    assert not differing, f"{len(differing)} differ, the first: {next(iter(differing.values()))}"
