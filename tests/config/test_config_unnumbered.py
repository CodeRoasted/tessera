"""A file with no number in a Registry's folder (ADR-8.2, ADR-26.2.24.7): which one a change adds, so that it is refused;
and the words that say where the exclusion is written, followed by a program that reads them alone. Both are pure, so
each is asked on every small case."""

from __future__ import annotations

import copy
import tomllib
from itertools import product

import pytest

from support.following import followed
from tessr.config.config import SCHEMA_VERSION, DesiredState, state_from
from tessr.foundation.wire import REGISTRIES_FILE

FILES = ("docs/adr/a.md", "docs/adr/b.md", "docs/adr/n/c.md", "docs/adr/n/d.md", "docs/adr/n/e.md")
HEAD = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "c"\ndefault_branch = "main"\n\n[allocator]\nremote = ""\n\n'
KEYS = 'prefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n'
FORMS = {
    "a table": f'{HEAD}[registries.adr]\n{KEYS}\n[registries.adr.storage]\nkind = "directory"\npath = "docs/adr"\nLIST\n'
               '[policy]\ndraft = "ids"\n',
    "dotted under the registry": f'{HEAD}[registries.adr]\n{KEYS}storage.kind = "directory"\nstorage.path = "docs/adr"\n'
                                 'storage.LIST\n[policy]\ndraft = "ids"\n',
    "dotted under registries": f'{HEAD}[registries]\nadr.prefix = "DEC"\nadr.title = "D"\nadr.counter_start = 1\n'
                               'adr.storage.kind = "directory"\nadr.storage.path = "docs/adr"\nadr.storage.LIST\n[policy]\n'
                               'draft = "ids"\n',
    "an inline table": f'{HEAD}[registries.adr]\n{KEYS}storage = {{ kind = "directory", path = "docs/adr", LIST }}\n\n'
                       '[policy]\ndraft = "ids"\n',
    "no table": f'schema = {SCHEMA_VERSION}\nregistries.adr.prefix = "DEC"\nregistries.adr.title = "D"\n'
                'registries.adr.counter_start = 1\nregistries.adr.storage.kind = "directory"\n'
                'registries.adr.storage.path = "docs/adr"\nregistries.adr.storage.LIST\n\n[project]\nname = "c"\n'
                'default_branch = "main"\n\n[allocator]\nremote = ""\n',
}
FORMS["a table with comments"] = FORMS["a table"].replace("adr.storage]", "adr.storage]  # [the records]") \
    .replace('path = "docs/adr"', '# exclude = ["shown.md"]\npath="docs/adr"  # so')
FORMS["a quoted header"] = FORMS["a table"].replace("[registries.adr.storage]", '["registries"."adr".storage]')


def written(form: str, exclude: tuple[str, ...] = (), others: str = "") -> str:
    """The configuration in `form`, its storage's `exclude` left out where it is empty."""
    text, listed = FORMS[form], 'exclude = ["' + '", "'.join(exclude) + '"]' if exclude else others
    if not listed:
        return text.replace(", LIST", "").replace("LIST\n", "\n") if ".LIST" not in text else \
            "\n".join(line for line in text.split("\n") if not line.endswith(".LIST"))
    return text.replace("LIST", listed)


def state(text: str | dict) -> DesiredState:
    return state_from({REGISTRIES_FILE: tomllib.loads(text) if isinstance(text, str) else text}, None, None)


def taken(text: str) -> set[str]:
    return {path for path in FILES if state(text).registries["adr"].is_candidate(path)}


def test_a_file_is_refused_where_the_change_adds_it_to_a_folder_that_took_it():
    # refs: AC-draft-2b4b1f-3, ADR-8.2
    from tessr.config import judging

    folder = written("a table")
    kinds = [text.replace('"docs/adr"', f'"{path}"') for path in ("docs/adr", "docs", "docs/old") for text in (
        folder, *(written("a table", some) for some in (("a.md",), ("n/**",), ("a.md", "n/**"))),
        written("a table", others='candidates = "named"'))]
    states = [state(text) for text in kinds]
    asked, wrong = 0, []
    for (after, now), (before, was) in product(zip(states, kinds), [*zip(states, kinds), (None, None)]):
        for path, stood in product((*FILES, "docs/a.md", "README.md"), (False, True)):
            asked += 1
            candidate = after.registries["adr"].is_candidate(path)
            took = before is not None and before.registries["adr"].is_candidate(path)
            expected = {"adr": not stood and took} if candidate else {}
            if judging.unnumbered(after, before, path, stood) != expected:
                wrong.append((path, stood, expected, now, was))
    assert asked == 15 * 16 * 14
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_done_by_its_words_takes_out_its_files_and_no_other(form):
    # refs: AC-draft-9b013e-1, AC-draft-2b4b1f-3
    """Every tree of five files, each absent, with no number or an Entry that the template does not name, over a folder with a
    list, without, and with `candidates` written; the line asked of each file, and of all of them. The key that the line
    names is the only one that changes."""
    from tessr.config import exclusion

    asked, wrong, said = 0, [], set()
    for (lists, others), named in product((((), ""), (("old.md",), ""), (("n/c.md",), ""), ((), 'candidates = "all"')),
                                          (False, True)):
        text = written(form, lists, others)
        held = taken(text)
        for standing in product((None, False, True), repeat=len(FILES)):
            here = {path: bool(entry) for path, entry in zip(FILES, standing) if entry is not None}
            if named:  # an Entry whose name the template gives, for the line that leaves the names to it
                here["docs/adr/DEC-9.md"] = True
            if any(entry and path in FILES and path not in held for path, entry in here.items()):
                continue
            numberless = {path for path, entry in here.items() if not entry and path in held}
            for group in {*(frozenset({path}) for path in numberless), frozenset(numberless)} - {frozenset()}:
                asked += 1
                words = exclusion.words(text, "adr", sorted(group), here)
                said.add(words.partition(" ")[0] + (" folder" if "/**" in words else " named" if "candidates" in words
                                                   else " each" if "of each" in words else " files"))
                after = followed(text, words, tuple(path.removeprefix("docs/adr/") for path in sorted(group)))
                left = {path for path in here if path in FILES and state(after).registries["adr"].is_candidate(path)}
                expected = {path for path in here if path in held} - group
                before, now = tomllib.loads(text), copy.deepcopy(after)
                for one in (before, now):
                    one["registries"]["adr"]["storage"].pop("candidates" if "candidates" in words else "exclude", None)
                if left != expected or before != now:
                    wrong.append((lists, others, here, sorted(group), words, sorted(left)))
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))
    assert {each.partition(" ")[2] for each in said} == {"folder", "files", "named", "each"}
    assert "set named" in said and "add named" not in said


ADD, TO, SET = 'add {key} = ["x.md"] {at}', 'add "x.md" to {key} {at}', 'set {key} to "named" {at}'
UNDER = "under [{}] in " + REGISTRIES_FILE
PLAIN = [each.replace("{at}", UNDER.format("registries.adr.storage")) for each in (
    ADD.replace("{key}", "exclude"), TO.replace("{key}", "exclude"), SET.replace("{key}", "candidates"))]
FULL = [f'set registries.adr.storage.exclude to ["x.md"] in {REGISTRIES_FILE}',
        f'add "x.md" to registries.adr.storage.exclude in {REGISTRIES_FILE}',
        f'set registries.adr.storage.candidates to "named" in {REGISTRIES_FILE}']


def dotted(prefix: str, at: str) -> list[str]:
    return [each.format(key=f"{prefix}.{key}", at=at) for each, key in ((ADD, "exclude"), (TO, "exclude"), (SET, "candidates"))]


WHERE = {
    "a table": PLAIN, "a table with comments": PLAIN, "a quoted header": FULL,
    "dotted under the registry": dotted("storage", UNDER.format("registries.adr")),
    "dotted under registries": dotted("adr.storage", UNDER.format("registries")),
    "an inline table": [f'add exclude = ["x.md"] inside the braces of storage {UNDER.format("registries.adr")}',
                        f'add "x.md" to the exclude of storage {UNDER.format("registries.adr")}',
                        f'set the candidates of storage to "named" {UNDER.format("registries.adr")}'],
    "no table": dotted("registries.adr.storage", f"at the top of {REGISTRIES_FILE}"),
}
"""For each form, the words with no list, with one, and where the names are left to the template."""
MIXED = {f"docs/adr/{folder}{at}.md": False for folder in ("", "n/") for at in range(4)} | {"docs/adr/DEC-9.md": True}


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_names_the_table_and_the_key_as_they_are_written(form):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    none, listed, named = WHERE[form]
    alone, many = {"docs/adr/x.md": False}, sorted(path for path, entry in MIXED.items() if not entry)
    assert exclusion.words(written(form), "adr", [*alone], alone) == none
    assert exclusion.words(written(form, ("old.md",)), "adr", [*alone], alone) == listed
    for others in ("", 'candidates = "all"'):
        words = exclusion.words(written(form, others=others), "adr", many, MIXED)
        assert words == named
        assert not any(state(followed(written(form, others=others), words)).registries["adr"].is_candidate(path) for path in many)


KEYS_WRITTEN = {
    'exclude = ["old.md"]  # not [records]': PLAIN[1], 'exclude=["old.md"]': PLAIN[1], "exclude = []": PLAIN[1],
    'exclude = [  # not records\n  "old.md",  # a note\n]': PLAIN[1], '# exclude = ["shown.md"]': PLAIN[0],
    '"exclude" = ["old.md"]': FULL[1],
}


@pytest.mark.parametrize("key", KEYS_WRITTEN)
@pytest.mark.parametrize("form", ("a table", "a table with comments", "a quoted header"))
def test_a_comment_changes_no_word_and_a_quoted_key_is_named_in_full(form, key):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    text, here = written(form, others=key), {"docs/adr/x.md": False}
    words = exclusion.words(text, "adr", [*here], here)
    said = KEYS_WRITTEN[key] if form != "a quoted header" else FULL[0] if key.startswith("#") else FULL[1]
    assert words == said
    before, after = (one["registries"]["adr"]["storage"] for one in (tomllib.loads(text), followed(text, words)))
    assert after == {**before, "exclude": ["x.md", *before.get("exclude", ())]}


def test_a_header_shown_in_a_text_is_no_place():
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    shown = 'description = """\n[registries.adr.storage]\npath = "x"\n"""\n'
    text, here = written("a table").replace("counter_start = 1\n", f"counter_start = 1\n{shown}"), {"docs/adr/x.md": False}
    words = exclusion.words(text, "adr", [*here], here)
    assert words == FULL[0]
    assert followed(text, words)["registries"]["adr"]["storage"]["exclude"] == ["x.md"]


@pytest.mark.parametrize("name", ("a.md", "img/two.md", "a[1]*.md", 'say "hi".md', "it's [x].md", "a b?.md", "back\\slash.md"))
def test_the_exclusion_of_any_name_takes_out_that_file_alone(name):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    path, others = f"docs/adr/{name}", ("docs/adr/a1x.md", "docs/adr/other.md", "docs/adr/img/three.md")
    for form, lists in product(FORMS, ((), ("old.md",))):
        text = written(form, lists)
        assert state(text).registries["adr"].is_candidate(path)
        after = followed(text, exclusion.words(text, "adr", [path], {path: False}))
        assert [each for each in (path, *others) if state(after).registries["adr"].is_candidate(each)] == list(others), (form, after)


def test_a_file_that_include_lists_is_taken_out_of_it():
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    text = written("a table", others='candidates = "named"\ninclude = ["index.md", "kept.md"]')
    words = exclusion.words(text, "adr", ["docs/adr/index.md"], {"docs/adr/index.md": False})
    assert words == f'take "index.md" out of include under [registries.adr.storage] in {REGISTRIES_FILE}'
    after = state(followed(text, words)).registries["adr"]
    assert [after.is_candidate(f"docs/adr/{name}") for name in ("index.md", "kept.md")] == [False, True]
