"""A file with no number in a Registry's folder (ADR-8.2, ADR-26.2.24.7): which one a change adds, so that it is refused;
and the words that say where the exclusion is written, followed by a program that reads them alone. Both are pure, so
each is asked on every small case."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Collection, Iterable, Iterator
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


def written(form: str, *keys: str, path: str = "docs/adr") -> str:
    """The configuration in `form` of a storage at `path`, with each of `keys`, a key of it and its value, or a comment."""
    base = FORMS[form].replace('"docs/adr"', f'"{path}"')
    if form == "an inline table":
        return base.replace(", LIST", "".join(f", {key}" for key in keys))
    line = next(line for line in base.split("\n") if line.endswith("LIST"))
    return base.replace(line, "\n".join(line.replace("LIST", key) for key in keys))


def listing(name: str, *items: str) -> str:
    return f"{name} = [{', '.join(json.dumps(item, ensure_ascii=False) for item in items)}]"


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


def under(path: str, name: str) -> str:
    """The file at `name` below the storage at `path`, "." for the root of the repository."""
    return name if path == "." else f"{path}/{name}"


def reading(document: dict, names: Iterable[str]) -> tuple[bool, set[str]]:
    """Whether the storage of `document` validates, and which of `names`, files of it, are candidates."""
    storage = document["registries"]["adr"]["storage"]
    valid, read = _reading("".join(f"registries.adr.storage.{key} = {json.dumps(value, ensure_ascii=False)}\n"
                                   for key, value in sorted(storage.items())))
    return valid, {name for name in names if read.registries["adr"].is_candidate(under(storage["path"], name))}


def rest(document: dict) -> dict:
    """`document` without the two keys that an exclusion writes."""
    registry = document["registries"]["adr"]
    storage = {key: value for key, value in registry["storage"].items() if key not in ("include", "exclude")}
    return {**document, "registries": {"adr": {**registry, "storage": storage}}}


def fault(text: str, words: str, asked: Collection[str], others: Collection[str]) -> str | None:
    """What is wrong once `words` are done on `text` for the files `asked`, beside the documents `others`."""
    before = tomllib.loads(text)
    try:
        after = followed(text, words)
    except (AssertionError, tomllib.TOMLDecodeError) as unread:
        return f"the words cannot be followed: {unread}"
    told = {*others, OLD, *before["registries"]["adr"]["storage"].get("include", ())} - {*asked}
    valid, now = reading(after, {*told, *asked})
    if not valid:
        return "the result does not validate"
    if rest(before) != rest(after):
        return "another key changed"
    if left := now & {*asked}:
        return f"still a candidate: {sorted(left)}"
    changed = reading(before, told)[1] ^ now
    return f"another file changed: {sorted(changed)}" if changed else None


SMALL = ("n/c[x].md", "n/cx.md", "n/q?\\z.md")
"""Three files of one folder: the fewest that show each broken rule of `test_a_broken_exclusion_is_seen`. A folder has two
files asked about beside a third document, and the first name, a pattern as it stands, matches the second and not itself."""
STRANGE = "C# and add x; if none is.md"
"""A file of the storage itself, whose name no `next:` may show, and which reads as words of the line."""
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

    document = tomllib.loads(text)
    path, (valid, held) = document["registries"]["adr"]["storage"]["path"], reading(document, standing)
    assert valid, text
    asked = [name for name in sorted(standing) if standing[name] == ASKED]
    if not asked or any(one != ENTRY and name not in held for name, one in standing.items()):
        return None
    here = {under(path, name): one == ENTRY for name, one in standing.items()}
    words = exclusion.words(text, "adr", [under(path, name) for name in asked], here)
    return words, fault(text, words, asked, standing)


def shape(words: str) -> str:
    """`words` with each folder and each run of names replaced by what it is."""
    each = re.sub(r'"(?:[^"\\]|\\.)*"', lambda one: '"/**"' if one[0].endswith('/**"') else '"…"', words)
    return re.sub(r'"…"(?:, "…")+', '"…"', each)


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_done_by_its_words_takes_out_its_files_and_no_other(form):
    # refs: AC-draft-9b013e-1, AC-draft-2b4b1f-3
    """Every tree of `SMALL`, each file listed in `include` or not, with the list `exclude` there or not, and with the storage
    at the root of the repository, where `candidates` is `"named"` alone."""
    asked, wrong, old, named = 0, [], listing("exclude", OLD), 'candidates = "named"'
    for path, keys in (("docs/adr", ()), ("docs/adr", (old,)), ("docs/adr", (named,)), (".", (named,)), (".", (named, old))):
        said = set()
        for listed, standing in trees():
            text = written(form, *([listing("include", *listed)] if listed else []), *keys, path=path)
            if (done := played(text, standing)) is None:
                continue
            asked += 1
            said.add(shape(done[0]))
            if done[1]:
                wrong.append((done[1], done[0], path, keys, listed, standing))
        cases = ["listed, and a list", "a list"] if old in keys else ["listed", "no list"]
        each = [WHERE[form][case].replace('"x.md"', '"…"') for case in cases[:1 if named in keys else 2]]
        assert wrong or said == {*each, *('"/**"'.join(one.rsplit('"…"', 1)) for one in each)}, (path, keys)
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))


STORAGE = {"include": (None, "include", '"include"'), "exclude": (None, "exclude", '"exclude"', "empty"),
           "candidates": (None, *(f"{key} = {value}" for key in ("candidates", '"candidates"')
                                  for value in ('"all"', '"numbered"', '"named"')))}
"""Each state of the three keys: absent, plain or quoted, and `candidates` at each of its values."""


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_holds_in_every_state_of_the_three_keys(form):
    # refs: AC-draft-9b013e-1
    """A file asked about that `include` lists, one that it does not, and both, beside an Entry and a file with no number
    that nobody asks about, which `include` lists too, so that every value of `candidates` keeps it a document. With the
    storage at the root, `candidates` is `"named"` alone."""
    first, second, other, entry = "n/c[x].md", STRANGE, "n/cx.md", "n/q?\\z.md"
    asked, wrong = 0, []
    for include, exclude, candidates, path in product(*STORAGE.values(), ("docs/adr", ".")):
        if path == "." and "named" not in (candidates or ""):
            continue
        keys = [*([listing(include, first, other)] if include else []),
                *([] if exclude is None else ["exclude = []"] if exclude == "empty" else [listing(exclude, OLD)]),
                *([candidates] if candidates else [])]
        text = written(form, *keys, path=path)
        for group in ((first,), (second,), (first, second)):
            if (done := played(text, {**dict.fromkeys(group, ASKED), other: OTHER, entry: ENTRY})) is None:
                continue
            asked += 1
            named = {"exclude", *(["include"] if include and first in group else [])}
            in_full = form == "a quoted header" or any(f'"{key}"' in (include, exclude) for key in named)
            said = " registries.adr.storage.exclude" in done[0] and " at the top of " not in done[0]
            if done[1] or in_full != said:
                wrong.append((done[1] or f"named in full: {said}", done[0], path, keys))
    # Without `include`, or for a file that it does not list, "all" or no value takes the files: 3 of 7. At the root, 2 of 7
    # stand, which take a listed file alone.
    assert asked == len(STORAGE["exclude"]) * (3 * 3 + 2 * (7 + 3 + 3) + 2 * 2)
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:3]))


BROKEN = {
    "out of include alone": (["a.md"], [], ["a.md"], 'take "a.md" out of include', "still a candidate"),
    "into exclude alone": (["a.md"], [], ["a.md"], 'add exclude = ["a.md"]', "does not validate"),
    "a folder over what include lists": (["n/c.md"], [], ["n/a.md", "n/b.md"], 'add exclude = ["n/**"]', "does not validate"),
    "a folder over another document": ([], ["n/cx.md"], ["n/a.md", "n/b.md"], 'add exclude = ["n/**"]', "another file changed"),
    "a pattern character as it is": ([], [], ["n/c[x].md"], 'add exclude = ["n/c[x].md"]', "still a candidate"),
    "a pattern character that takes another file": ([], ["n/cx.md"], ["n/c?.md"], 'add exclude = ["n/c?.md"]', "another file changed"),
    "a path from the root of the repository": ([], [], ["n/cx.md"], 'add exclude = ["docs/adr/n/cx.md"]', "still a candidate"),
}


@pytest.mark.parametrize("rule", BROKEN)
def test_a_broken_exclusion_is_seen(rule):
    # refs: AC-draft-9b013e-1
    """The judge of the words above, on the words that each broken rule would print."""
    listed, others, asked, act, seen = BROKEN[rule]
    text = written("a table", *([listing("include", *listed)] if listed else []))
    assert seen in (fault(text, f"{act} {HERE}", asked, others) or "nothing is wrong")


def in_place(key: str, at: str) -> dict[str, str]:
    """The words where the table names its keys as `key` does, at the place `at`."""
    include, exclude = (key.format(name) for name in ("include", "exclude"))
    return {"no list": f'add {exclude} = ["x.md"] {at}', "a list": f'add "x.md" to {exclude} {at}',
            "listed": f'take "x.md" out of {include} and add {exclude} = ["x.md"] {at}',
            "listed, and a list": f'take "x.md" out of {include} and add "x.md" to {exclude} {at}'}


IN_FILE = f"in {REGISTRIES_FILE}"
STORED = "registries.adr.storage"
PLAIN = in_place("{}", HERE)
FULL = {"no list": f'set {STORED}.exclude to ["x.md"] {IN_FILE}', "a list": f'add "x.md" to {STORED}.exclude {IN_FILE}',
        "listed": f'take "x.md" out of {STORED}.include and set {STORED}.exclude to ["x.md"] {IN_FILE}',
        "listed, and a list": f'take "x.md" out of {STORED}.include and add "x.md" to {STORED}.exclude {IN_FILE}'}
BRACES = f"inside the braces of storage under [registries.adr] {IN_FILE}"
OF_STORAGE = in_place("the {} of storage", f"under [registries.adr] {IN_FILE}")
WHERE = {
    "a table": PLAIN, "a table with comments": PLAIN, "a quoted header": FULL,
    "dotted under the registry": in_place("storage.{}", f"under [registries.adr] {IN_FILE}"),
    "dotted under registries": in_place("adr.storage.{}", f"under [registries] {IN_FILE}"),
    "an inline table": {
        **OF_STORAGE, "no list": f'add exclude = ["x.md"] {BRACES}',
        "listed": f'take "x.md" out of the include of storage and add exclude = ["x.md"] {BRACES}'},
    "no table": in_place("registries.adr.storage.{}", f"at the top of {REGISTRIES_FILE}"),
}
"""For each form, the words of each state of the lists, `include` written plainly."""
MANY = sorted(f"{folder}{at}.md" for folder in ("", "n/") for at in range(20))


@pytest.mark.parametrize("form", FORMS)
def test_the_exclusion_names_the_table_and_the_key_as_they_are_written(form):
    # refs: AC-draft-9b013e-1
    from tessr.config import exclusion

    def words(names: list[str], *keys: str) -> str:
        paths = sorted(UNDER + name for name in names)
        return exclusion.words(written(form, *keys), "adr", paths, dict.fromkeys(paths, False) | {"docs/adr/DEC-9.md": True})

    one, listed, old = ["x.md"], listing("include", "x.md", "kept.md"), listing("exclude", OLD)
    assert {"no list": words(one), "a list": words(one, old), "listed": words(one, listed),
            "listed, and a list": words(one, listed, old)} == WHERE[form]
    each = ", ".join(f'"{name}"' for name in MANY)
    for keys, case in (((), "no list"), ((old, 'candidates = "all"'), "a list"), ((listing("include", *MANY),), "listed")):
        assert words(MANY, *keys) == WHERE[form][case].replace('"x.md"', each)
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


NAMES = {
    "a.md": ("a.md", "a.md"), "img/two.md": ("img/two.md", "img/two.md"), "it's [x].md": ("it's [x].md", r"it's \\[x].md"),
    "a[1]*.md": ("a[1]*.md", r"a\\[1]\\*.md"), "a b?.md": ("a b?.md", r"a b\\?.md"),
    "back\\slash.md": (r"back\\slash.md", r"back\\\\slash.md"), "C#.md": (r"C\u0023.md", r"C\u0023.md"),
    'say "hi".md': (r"say \u0022hi\u0022.md", r"say \u0022hi\u0022.md"), "Été, (2) 決定.md": ("Été, (2) 決定.md", "Été, (2) 決定.md"),
    STRANGE: None, "it''s && b: c.md": None, "a\u200bb.md": None, "🙂.md": None, "a\\*[b]?#.md": None,
}
"""Each name as `include` and as `exclude` show it, in their quotes; None where the contract leaves a choice, of the case of
a digit or of which of two characters is escaped."""
PLAIN_NAME = re.compile(r"(?!.*(?:''|&&|:(?: |$)))[\w ,.?'/()&:*\[\]-]*")
"""What an item may show (ADR-26.2.24.14), and the marks of a pattern."""


@pytest.mark.parametrize("name", NAMES)
def test_the_exclusion_of_any_name_takes_out_that_file_alone(name):
    # refs: AC-draft-9b013e-1, ADR-26.2.24.14
    from tessr.config import exclusion

    others = ("a1x.md", "other.md", "img/three.md")
    named = 'candidates = "named"'
    for form, path, old, listed in product(FORMS, ("docs/adr", "."), ("", listing("exclude", OLD)), (False, True)):
        if path == "." and not listed:
            continue
        beside = listing("include", name, *others) if path == "." else listing("include", name) if listed else ""
        text = written(form, *filter(None, (old, beside, named if path == "." else "")), path=path)
        files = [under(path, each) for each in (name, *others)]
        assert all(state(text).registries["adr"].is_candidate(each) for each in files), text
        words = exclusion.words(text, "adr", files[:1], {files[0]: False})
        after = state(followed(text, words)).registries["adr"]
        assert [each for each in files if after.is_candidate(each)] == files[1:], (form, path, words)
        items = re.findall(r'"((?:[^"\\]|\\.)*)"', words)
        assert len(items) == (2 if listed else 1), words
        assert NAMES[name] is None or items == [*NAMES[name]][0 if listed else 1:], words
        assert all(PLAIN_NAME.fullmatch(re.sub(r"\\u[0-9A-Fa-f]{4}|\\U[0-9A-Fa-f]{8}|\\\\", "a", item)) for item in items), words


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
