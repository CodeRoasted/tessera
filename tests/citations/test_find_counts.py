"""What `tessr find` counts and in which order it answers (ADR-36): the entries of a query of every Registry, the work
budget over nested headings, the Address order inside one document, and the tree a `next` reads."""

from __future__ import annotations

from support.finding import NOTE, NOTE_PATHS, answer, find, finding_repo
from support.world import write_lf


def test_two_registries_entries_of_one_number_are_two_entries_in_every_row(world):
    # refs: AC-499, ADR-36.2.5
    repo = finding_repo(world)
    asked = ("--every-registry", "cache", "--order", "address", "--max-results", "100")
    found = answer(world, repo, *asked)
    entries = {hit["entry"] for hit in found["hits"]}
    assert len(entries) > len({entry.rsplit("-", 1)[1] for entry in entries}), f"two entries share a number: {entries}"
    assert found["stages"][-1]["entries"] == len(entries), (found["stages"][-1], sorted(entries))
    assert found["total"]["entries"] == len(entries), (found["total"], sorted(entries))
    keys = ("adr", "glossary", "notes", "rulings")
    whole = [answer(world, repo, key, "--plan")["stages"][0]["entries"] for key in keys]
    assert found["stages"][0]["entries"] == sum(whole), (found["stages"][0], dict(zip(keys, whole)))


HEADINGS, WIDTH = 400, 60
PATTERN = "(x{200}){20}"
SIZE = 4000
"""The least expanded size of the pattern: 400 headings of 60 bytes and more read by it pass 2^26 units of work."""


def test_the_budget_counts_every_heading_a_pattern_reads_however_nested(world):
    # refs: AC-580, ADR-36.2.4
    repo = finding_repo(world)
    text = f"# {NOTE}-2 — Long\n\n## Outer\n\n" + "".join(
        f"### {number:04} {'y' * WIDTH}\n\nText.\n\n" for number in range(HEADINGS))
    assert HEADINGS * WIDTH * SIZE > 2**26
    write_lf(repo / NOTE_PATHS[2], text)
    world.commit_all(repo, "many headings")
    asked = find(world, repo, "notes", "--heading", PATTERN)
    assert asked.code == 1 and asked.error()["code"] == "E-FIND-BUDGET", f"exit {asked.code}: {asked.out[:600]}"


def test_address_order_inside_an_entry_is_the_order_of_the_documents_bytes(world):
    # refs: AC-504, ADR-36.2.7
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "A quokka opens.\n\n- the first quokka\n- the second quokka\n\nA quokka closes.\n\n"
                                   "- the third quokka\n\nA quokka ends.\n")
    world.commit_all(repo, "lists between paragraphs")
    hits = answer(world, repo, "notes", "quokka", "--order", "address")["hits"]
    lines = [hit["lines"][0] for hit in hits]
    assert len(lines) >= 5 and lines == sorted(lines), [(hit["address"], hit["lines"]) for hit in hits]


def test_the_next_of_a_capped_entry_reads_the_tree_the_query_read(world):
    # refs: AC-504, ADR-36.2.7, ADR-26.2.24.2
    repo = finding_repo(world)
    kept = "".join(f"## Part {number}\n\nThe quokka of part {number}.\n\n" for number in range(8))
    write_lf(repo / NOTE_PATHS[2], kept)
    world.commit_all(repo, "eight parts")
    write_lf(repo / NOTE_PATHS[2], "Nothing is left.\n")
    found = answer(world, repo, "notes", "quokka", "--tree", "HEAD")
    [cap] = [record for record in found["bounds"]["truncated"] if record.get("cap") == "entry"]
    line = cap["next"]
    assert line.startswith("tessr find "), cap
    followed = answer(world, repo, *line.removeprefix("tessr find ").split())
    assert followed["coordinate"] == found["coordinate"], f"next: {line}"
    assert len(followed["hits"]) == 8, f"next: {line}\n{followed['hits']}"


def test_the_next_of_a_query_no_passage_holds_reads_the_tree_the_query_read(world):
    # refs: AC-498, ADR-36.2.6, ADR-26.2.24.2
    repo = finding_repo(world)
    write_lf(repo / NOTE_PATHS[2], "The quokka.\n\nThe platypus.\n")
    world.commit_all(repo, "two animals")
    write_lf(repo / NOTE_PATHS[2], "Nothing is left.\n")
    found = answer(world, repo, "notes", "quokka", "platypus", "--tree", "HEAD")
    assert found["hits"] == [] and "tessr find " in str(found["next"]), found
    line = str(found["next"])
    line = line[line.index("tessr find "):]
    followed = answer(world, repo, *line.removeprefix("tessr find ").split("\n")[0].split())
    assert len(followed["hits"]) == 2, f"next: {line}\n{followed['hits']}"
