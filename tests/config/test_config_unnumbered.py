"""A file with no number in a Registry's folder (ADR-8.2, ADR-26.2.24.7): which one a change adds, so that it is refused;
and the words that say where the exclusion is written, followed by a program that reads them alone. Both are pure, so
each is asked on every small case."""

from __future__ import annotations

import tomllib
from itertools import product

import pytest

from support.following import excluded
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


def written(form: str, exclude: tuple[str, ...] = (), others: str = "") -> str:
    """The configuration in `form`, its storage's `exclude` left out where it is empty."""
    text, listed = FORMS[form], 'exclude = ["' + '", "'.join(exclude) + '"]' if exclude else others
    if not listed:
        return text.replace(", LIST", "").replace("LIST\n", "\n") if ".LIST" not in text else \
            "\n".join(line for line in text.split("\n") if not line.endswith(".LIST"))
    return text.replace("LIST", listed)


def state(text: str) -> DesiredState:
    return state_from({REGISTRIES_FILE: tomllib.loads(text)}, None, None)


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
    list and without; the line asked of each file, and of all of them."""
    from tessr.config import exclusion

    asked, wrong, said = 0, [], set()
    for lists, named in product(((), ("old.md",), ("n/c.md",)), (False, True)):
        text = written(form, lists)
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
                after = excluded(text, words, tuple(path.removeprefix("docs/adr/") for path in sorted(group)))
                left = {path for path in here if path in FILES and state(after).registries["adr"].is_candidate(path)}
                expected = {path for path in here if path in held} - group
                before, now = tomllib.loads(text), tomllib.loads(after)
                for one in (before, now):
                    for name in ("exclude", "candidates"):
                        one["registries"]["adr"]["storage"].pop(name, None)
                if left != expected or before != now:
                    wrong.append((lists, here, sorted(group), words, sorted(left)))
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))
    assert said == {"add folder", "add files", "add named", "add each"}


WHERE = {
    "a table": ('add exclude = ["x.md"] under [registries.adr.storage] in {file}',
                'add "x.md" to exclude under [registries.adr.storage] in {file}'),
    "dotted under the registry": ('add storage.exclude = ["x.md"] under [registries.adr] in {file}',
                                  'add "x.md" to storage.exclude under [registries.adr] in {file}'),
    "dotted under registries": ('add adr.storage.exclude = ["x.md"] under [registries] in {file}',
                                'add "x.md" to adr.storage.exclude under [registries] in {file}'),
    "an inline table": ('add exclude = ["x.md"] inside the braces of storage under [registries.adr] in {file}',
                        'add "x.md" to the exclude of storage under [registries.adr] in {file}'),
    "no table": ('add registries.adr.storage.exclude = ["x.md"] at the top of {file}',
                 'add "x.md" to registries.adr.storage.exclude at the top of {file}'),
}


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_names_the_table_and_the_key_as_they_are_written(form):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    for lists, sentence in zip(((), ("old.md",)), WHERE[form]):
        words = exclusion.words(written(form, lists), "adr", ["docs/adr/x.md"], {"docs/adr/x.md": False})
        assert words == sentence.format(file=REGISTRIES_FILE)


@pytest.mark.parametrize("name", ("a.md", "img/two.md", "a[1]*.md", 'say "hi".md', "it's [x].md", "a b?.md", "back\\slash.md"))
def test_the_exclusion_of_any_name_takes_out_that_file_alone(name):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    path, others = f"docs/adr/{name}", ("docs/adr/a1x.md", "docs/adr/other.md", "docs/adr/img/three.md")
    for form, lists in product(FORMS, ((), ("old.md",))):
        text = written(form, lists)
        assert state(text).registries["adr"].is_candidate(path)
        after = excluded(text, exclusion.words(text, "adr", [path], {path: False}))
        assert [each for each in (path, *others) if state(after).registries["adr"].is_candidate(each)] == list(others), (form, after)


def test_a_file_that_include_lists_is_taken_out_of_it():
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    text = written("a table", others='candidates = "named"\ninclude = ["index.md", "kept.md"]')
    words = exclusion.words(text, "adr", ["docs/adr/index.md"], {"docs/adr/index.md": False})
    assert words == f'take "index.md" out of include under [registries.adr.storage] in {REGISTRIES_FILE}'
    after = state(excluded(text, words)).registries["adr"]
    assert [after.is_candidate(f"docs/adr/{name}") for name in ("index.md", "kept.md")] == [False, True]
