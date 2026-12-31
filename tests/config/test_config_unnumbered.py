"""A file with no number in a Registry's folder (ADR-8.2, ADR-26.2.24.7): which one a change adds, so that it is refused;
and the words that say where the exclusion is written, followed by a program that reads them alone. Both are pure, so
each is asked on every small case."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Collection, Iterator
from functools import cache
from itertools import product
from types import SimpleNamespace

import pytest

from support.following import followed
from tessr.config.config import SCHEMA_VERSION, DesiredState, FormatContext, state_from, validate_documents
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


def written(form: str, *keys: str) -> str:
    """The configuration in `form`, with each of `keys`, a key of its storage and its value, or a comment."""
    if form == "an inline table":
        return FORMS[form].replace(", LIST", "".join(f", {key}" for key in keys))
    line = next(line for line in FORMS[form].split("\n") if line.endswith("LIST"))
    return FORMS[form].replace(line, "\n".join(line.replace("LIST", key) for key in keys))


def listing(name: str, *items: str) -> str:
    return f"{name} = [{', '.join(json.dumps(item) for item in items)}]"


def state(text: str | dict) -> DesiredState:
    return state_from({REGISTRIES_FILE: tomllib.loads(text) if isinstance(text, str) else text}, None, None)


def test_a_file_is_refused_where_the_change_adds_it_to_a_folder_that_took_it():
    # refs: AC-draft-2b4b1f-3, ADR-8.2
    from tessr.config import judging

    folder = written("a table")
    kinds = [text.replace('"docs/adr"', f'"{path}"') for path in ("docs/adr", "docs", "docs/old") for text in (
        folder, *(written("a table", listing("exclude", *some)) for some in (("a.md",), ("n/**",), ("a.md", "n/**"))),
        written("a table", 'candidates = "named"'))]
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


HERE = f"under [registries.adr.storage] in {REGISTRIES_FILE}"
UNDER = "docs/adr/"
OLD = "old.md"
"""A file that the list `exclude`, where it is written, already holds."""


@cache
def _reading(storage: str) -> tuple[bool, DesiredState]:
    text = f'schema = {SCHEMA_VERSION}\nproject.name = "c"\nproject.default_branch = "main"\nallocator.remote = ""\n' \
           'registries.adr.prefix = "DEC"\n' \
           f'registries.adr.title = "D"\nregistries.adr.counter_start = 1\n{storage}'
    _, defects = validate_documents({REGISTRIES_FILE: text.encode()}, FormatContext(SimpleNamespace(), (), {"main": True}))
    return not defects, state(text)


def reading(document: dict) -> tuple[bool, set[str]]:
    """Whether the storage of `document` validates, and which files of `SMALL`, and `OLD`, are candidates under it."""
    valid, read = _reading("".join(f"registries.adr.storage.{key} = {json.dumps(value)}\n"
                                   for key, value in sorted(document["registries"]["adr"]["storage"].items())))
    return valid, {name for name in (*SMALL, OLD) if read.registries["adr"].is_candidate(UNDER + name)}


def rest(document: dict) -> dict:
    """`document` without the two keys that an exclusion writes."""
    registry = document["registries"]["adr"]
    storage = {key: value for key, value in registry["storage"].items() if key not in ("include", "exclude")}
    return {**document, "registries": {"adr": {**registry, "storage": storage}}}


def fault(text: str, words: str, asked: Collection[str], others: Collection[str]) -> str | None:
    """What is wrong once `words` are done on `text` for the files `asked`, beside the documents `others`."""
    before = tomllib.loads(text)
    try:
        after = followed(text, words, tuple(asked))
    except (AssertionError, tomllib.TOMLDecodeError) as unread:
        return f"the words cannot be followed: {unread}"
    valid, now = reading(after)
    if not valid:
        return "the result does not validate"
    if rest(before) != rest(after):
        return "another key changed"
    if left := now & {*asked}:
        return f"still a candidate: {sorted(left)}"
    was = reading(before)[1]
    told = {*others, OLD, *before["registries"]["adr"]["storage"].get("include", ())} - {*asked}
    return f"another file changed: {sorted((was ^ now) & told)}" if (was ^ now) & told else None


SMALL = ("a and add b.md", "n/a.md", "n/b.md", "n/c.md")
"""One file of the folder and three of a folder in it: the fewest that show each broken rule of
`test_a_broken_exclusion_is_seen`. More than three files asked about are four, not all in one folder; and a folder has two
asked about beside a third document."""
ENTRY, OTHER, ASKED = "an Entry", "with no number", "asked about"


def trees() -> Iterator[tuple[tuple[str, ...], dict[str, str]]]:
    """The files that `include` lists, and what stands: each file absent, an Entry, with no number, or asked about."""
    for each in product(product((None, ENTRY, OTHER, ASKED), (False, True)), repeat=len(SMALL)):
        yield (tuple(name for name, (_, listed) in zip(SMALL, each) if listed),
               {name: one for name, (one, _) in zip(SMALL, each) if one is not None})


def played(text: str, standing: dict[str, str]) -> tuple[str, str | None] | None:
    """The words for the files of `standing` that are asked about, and what is wrong once they are done; None where nothing
    can be asked, a file with no number being a document of the Registry only where it is a candidate."""
    from tessr.config import exclusion

    valid, held = reading(tomllib.loads(text))
    assert valid, text
    asked = [name for name in sorted(standing) if standing[name] == ASKED]
    if not asked or any(one != ENTRY and name not in held for name, one in standing.items()):
        return None
    here = {UNDER + name: one == ENTRY for name, one in standing.items()}
    words = exclusion.words(text, "adr", [UNDER + name for name in asked], here)
    return words, fault(text, words, asked, standing)


def shape(words: str) -> str:
    """`words` with each folder and each run of names replaced by what it is."""
    each = re.sub(r'"(?:[^"\\]|\\.)*"', lambda one: '"/**"' if one[0].endswith('/**"') else '"…"', words)
    return re.sub(r'"…"(?:, "…")+', '"…"', each)


@pytest.mark.parametrize("keys", ((), (listing("exclude", OLD),), ('candidates = "named"',)))
def test_the_exclusion_done_by_its_words_takes_out_its_files_and_no_other(keys):
    # refs: AC-draft-9b013e-1, AC-draft-2b4b1f-3
    """Every tree of `SMALL`, each file listed in `include` or not."""
    asked, wrong, said = 0, [], set()
    for listed, standing in trees():
        text = written("a table", *([listing("include", *listed)] if listed else []), *keys)
        if (done := played(text, standing)) is None:
            continue
        asked += 1
        said.add(shape(done[0]))
        if done[1]:
            wrong.append((done[1], done[0], listed, standing))
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))
    added = 'add {} to exclude' if keys and keys[0].startswith("exclude") else 'add exclude = [{}]'
    taken = ("", 'take "…" out of include and ', "take those that include lists out of it and ")
    several = [take + added.format(items) for take in taken for items in ('"…"', '"/**"', "the path of each")]
    never = {6, 7} | ({0, 1, 2, 5} if 'candidates = "named"' in keys else set())  # four listed; none that include does not list
    assert said == {f"{each} {HERE}" for at, each in enumerate(several) if at not in never}


STORAGE = {"include": (None, "include", '"include"'), "exclude": (None, "exclude", '"exclude"', "empty"),
           "candidates": (None, *(f"{key} = {value}" for key in ("candidates", '"candidates"')
                                  for value in ('"all"', '"numbered"', '"named"')))}
"""Each state of the three keys: absent, plain or quoted, and `candidates` at each of its values."""


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_holds_in_every_state_of_the_three_keys(form):
    # refs: AC-draft-9b013e-1
    """A file asked about that `include` lists, one that it does not, and both, beside an Entry and a file with no number
    that nobody asks about, which `include` lists too, so that every value of `candidates` keeps it a document."""
    first, second, other, entry = "n/a.md", "a and add b.md", "n/b.md", "n/c.md"
    asked, wrong = 0, []
    for include, exclude, candidates in product(*STORAGE.values()):
        keys = [*([listing(include, first, other)] if include else []),
                *([] if exclude is None else ["exclude = []"] if exclude == "empty" else [listing(exclude, OLD)]),
                *([candidates] if candidates else [])]
        text = written(form, *keys)
        for group in ((first,), (second,), (first, second)):
            if (done := played(text, {**dict.fromkeys(group, ASKED), other: OTHER, entry: ENTRY})) is None:
                continue
            asked += 1
            named = {"exclude", *(["include"] if include and first in group else [])}
            in_full = form == "a quoted header" or any(f'"{key}"' in (include, exclude) for key in named)
            said = " registries.adr.storage.exclude" in done[0] and " at the top of " not in done[0]
            if done[1] or in_full != said:
                wrong.append((done[1] or f"named in full: {said}", done[0], keys))
    assert asked == len(STORAGE["exclude"]) * (3 * 3 + 2 * (7 + 3 + 3))  # "all", or no value, takes a file that is not listed
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))


BROKEN = {
    "out of include alone": (["n/a.md"], [], [], f'take "n/a.md" out of include {HERE}', "still a candidate"),
    "into exclude alone": (["n/a.md"], [], ['candidates = "named"'], f'add exclude = ["n/a.md"] {HERE}', "does not validate"),
    "candidates for more than three": (["n/a.md"], [], [], f'set candidates to "named" {HERE}', "another key changed"),
    "a folder over what include lists": (["n/c.md"], [], [], f'add exclude = ["n/**"] {HERE}', "does not validate"),
    "a folder over another document": ([], ["n/c.md"], [], f'add exclude = ["n/**"] {HERE}', "another file changed"),
}


@pytest.mark.parametrize("rule", BROKEN)
def test_a_broken_exclusion_is_seen(rule):
    # refs: AC-draft-9b013e-1
    """The judge of the words above, on the words that each broken rule would print."""
    listed, others, keys, words, seen = BROKEN[rule]
    asked = SMALL if rule.startswith("candidates") else ["n/a.md", "n/b.md"] if "folder" in rule else ["n/a.md"]
    text = written("a table", *([listing("include", *listed)] if listed else []), *keys)
    assert seen in (fault(text, words, asked, others) or "nothing is wrong")


def in_place(key: str, at: str) -> dict[str, str]:
    """The words where the table names its keys as `key` does, at the place `at`."""
    include, exclude = (key.format(name) for name in ("include", "exclude"))
    return {"no list": f'add {exclude} = ["x.md"] {at}', "a list": f'add "x.md" to {exclude} {at}',
            "many": f"add {exclude} = [the path of each] {at}",
            "listed": f'take "x.md" out of {include} and add {exclude} = ["x.md"] {at}',
            "listed, and a list": f'take "x.md" out of {include} and add "x.md" to {exclude} {at}',
            "many listed": f"take those that {include} lists out of it and add {exclude} = [the path of each] {at}"}


IN_FILE = f"in {REGISTRIES_FILE}"
STORED = "registries.adr.storage"
PLAIN = in_place("{}", HERE)
FULL = {"no list": f'set {STORED}.exclude to ["x.md"] {IN_FILE}', "a list": f'add "x.md" to {STORED}.exclude {IN_FILE}',
        "many": f"set {STORED}.exclude to [the path of each] {IN_FILE}",
        "listed": f'take "x.md" out of {STORED}.include and set {STORED}.exclude to ["x.md"] {IN_FILE}',
        "listed, and a list": f'take "x.md" out of {STORED}.include and add "x.md" to {STORED}.exclude {IN_FILE}',
        "many listed": f"take those that {STORED}.include lists out of it and "
                       f"set {STORED}.exclude to [the path of each] {IN_FILE}"}
BRACES = f"inside the braces of storage under [registries.adr] {IN_FILE}"
OF_STORAGE = in_place("the {} of storage", f"under [registries.adr] {IN_FILE}")
WHERE = {
    "a table": PLAIN, "a table with comments": PLAIN, "a quoted header": FULL,
    "dotted under the registry": in_place("storage.{}", f"under [registries.adr] {IN_FILE}"),
    "dotted under registries": in_place("adr.storage.{}", f"under [registries] {IN_FILE}"),
    "an inline table": {
        **OF_STORAGE, "no list": f'add exclude = ["x.md"] {BRACES}', "many": f"add exclude = [the path of each] {BRACES}",
        "listed": f'take "x.md" out of the include of storage and add exclude = ["x.md"] {BRACES}',
        "many listed": f"take those that the include of storage lists out of it and add exclude = [the path of each] {BRACES}"},
    "no table": in_place("registries.adr.storage.{}", f"at the top of {REGISTRIES_FILE}"),
}
"""For each form, the words of each state of the lists, `include` written plainly."""
MANY = [f"{folder}{at}.md" for folder in ("", "n/") for at in range(4)]


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_names_the_table_and_the_key_as_they_are_written(form):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    def words(names: list[str], *keys: str) -> str:
        paths = sorted(UNDER + name for name in names)
        return exclusion.words(written(form, *keys), "adr", paths, dict.fromkeys(paths, False) | {"docs/adr/DEC-9.md": True})

    one, listed, old = ["x.md"], listing("include", "x.md", "kept.md"), listing("exclude", OLD)
    assert {"no list": words(one), "a list": words(one, old), "many": words(MANY), "listed": words(one, listed),
            "listed, and a list": words(one, listed, old), "many listed": words(MANY, listing("include", *MANY))} == WHERE[form]
    assert words(MANY, 'candidates = "all"') == WHERE[form]["many"]
    quoted = listed.replace("include", '"include"')
    assert (words(one, quoted), words(one, quoted, old)) == (FULL["listed"], FULL["listed, and a list"])
    assert words(["y.md"], quoted) == WHERE[form]["no list"].replace("x.md", "y.md")


KEYS_WRITTEN = {
    'exclude = ["old.md"]  # not [records]': "a list", 'exclude=["old.md"]': "a list", "exclude = []": "a list",
    'exclude = [  # not records\n  "old.md",  # a note\n]': "a list", '# exclude = ["shown.md"]': "no list",
    '"exclude" = ["old.md"]': "a list, quoted",
    'include = ["x.md", "kept.md"]  # not [records]': "listed", 'include=["kept.md","x.md"]': "listed",
    'include = [  # some\n  "x.md",  # "x.md", a note]\n  "kept.md",\n]': "listed",
    '"include" = ["x.md", "kept.md"]': "listed, quoted",
    '"include" = ["x.md"]\nexclude = ["old.md"]': "listed, and a list, quoted",
    'include = ["x.md"]\n"exclude" = ["old.md"]': "listed, and a list, quoted",
}


@pytest.mark.parametrize("key", KEYS_WRITTEN)
@pytest.mark.parametrize("form", ("a table", "a table with comments", "a quoted header"))
def test_a_comment_changes_no_word_and_a_quoted_key_is_named_in_full(form, key):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    text, here = written(form, key), {"docs/adr/x.md": False}
    words = exclusion.words(text, "adr", [*here], here)
    case = KEYS_WRITTEN[key]
    assert words == (FULL if form == "a quoted header" or case.endswith(", quoted") else PLAIN)[case.removesuffix(", quoted")]
    before, after = (one["registries"]["adr"]["storage"] for one in (tomllib.loads(text), followed(text, words)))
    left = {"include": [name for name in before["include"] if name != "x.md"]} if "include" in before else {}
    assert after == {**before, **left, "exclude": ["x.md", *before.get("exclude", ())]}


def test_a_header_shown_in_a_text_is_no_place():
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    shown = 'description = """\n[registries.adr.storage]\npath = "x"\n"""\n'
    text, here = written("a table").replace("counter_start = 1\n", f"counter_start = 1\n{shown}"), {"docs/adr/x.md": False}
    words = exclusion.words(text, "adr", [*here], here)
    assert words == FULL["no list"]
    assert followed(text, words)["registries"]["adr"]["storage"]["exclude"] == ["x.md"]


@pytest.mark.parametrize("name", ("a.md", "img/two.md", "a[1]*.md", 'say "hi".md', "it's [x].md", "a b?.md", "back\\slash.md"))
def test_the_exclusion_of_any_name_takes_out_that_file_alone(name):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    path, others = f"docs/adr/{name}", ("docs/adr/a1x.md", "docs/adr/other.md", "docs/adr/img/three.md")
    for form, *keys in product(FORMS, ("", listing("exclude", OLD)), ("", listing("include", name))):
        text = written(form, *filter(None, keys))
        assert state(text).registries["adr"].is_candidate(path)
        after = followed(text, exclusion.words(text, "adr", [path], {path: False}))
        assert [each for each in (path, *others) if state(after).registries["adr"].is_candidate(each)] == list(others), (form, after)


@pytest.mark.parametrize("name", ("index.md", "README.md"))
@pytest.mark.parametrize("candidates", ('candidates = "named"', 'candidates = "all"', ""))
def test_a_file_that_include_lists_is_taken_out_of_it(candidates, name):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    text = written("a table", *filter(None, [candidates]), listing("include", name, "kept.md"))
    words = exclusion.words(text, "adr", [UNDER + name], {UNDER + name: False})
    assert words == f'take "{name}" out of include and add exclude = ["{name}"] {HERE}'
    after = state(followed(text, words)).registries["adr"]
    assert [after.is_candidate(UNDER + each) for each in (name, "kept.md")] == [False, True]
