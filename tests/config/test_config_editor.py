"""The configuration's one editor: `set_storage_key` in the three
layouts of a registry's storage table, `rewrite_patterns` one element at a time, `set_registry_key` in a registry's
table or dotted keys, every other byte kept; a layout the editor does not write refused `E-CONFIG-LAYOUT` before
anything is written, a registry declared inline at `registries.<key>` whichever key changes (AC-248)."""

from __future__ import annotations

import pytest

from tessr.config.detect import rewrite_patterns, set_document_form, set_registry_key, set_shape, set_storage_key
from tessr.documents.forms import DocumentForm, LabelRule
from tessr.documents.shapes import shape_of
from tessr.foundation.errors import TesseraError

HEAD = 'schema = 15\n\n[registries.dec]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n'
ARRAY = 'exclude = [\n  "drafts/**",  # not yet entries\n  "x/**",\n]\n'


STORAGE_CASES = [
    pytest.param(HEAD + "storage = { kind = \"directory\", path = 'docs/dec' }\n", "path", "docs/decisions",
                 HEAD + 'storage = { kind = "directory", path = "docs/decisions" }\n',
                 id="inline table: a literal-string path rewritten as a basic string"),
    pytest.param(HEAD + 'storage = { kind = "directory", path = "docs/dec" }\n', "file_name", "{n:04}-{title}.md",
                 HEAD + 'storage = { kind = "directory", path = "docs/dec", file_name = "{n:04}-{title}.md" }\n',
                 id="inline table: an absent file_name added as its last item"),
    pytest.param(HEAD + "\n[registries.dec.storage]\nkind = \"directory\"\npath = 'docs/dec'  # where they live\n" + ARRAY,
                 "path", "docs/decisions",
                 HEAD + '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/decisions"  # where they live\n'
                 + ARRAY,
                 id="its own table: the path line rewritten in place, its comment kept"),
    pytest.param(HEAD + '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n' + ARRAY + "\n[other]\n",
                 "file_name", "{n:04}-{title}.md",
                 HEAD + '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n' + ARRAY
                 + 'file_name = "{n:04}-{title}.md"\n\n[other]\n',
                 id="its own table: file_name added after the multi-line array that ends it"),
    pytest.param(HEAD + "storage.kind = \"directory\"\nstorage.path = 'docs/dec'\n"
                 + ARRAY.replace("exclude", "storage.exclude"),
                 "path", "docs/decisions",
                 HEAD + 'storage.kind = "directory"\nstorage.path = "docs/decisions"\n'
                 + ARRAY.replace("exclude", "storage.exclude"),
                 id="dotted keys: the path line rewritten in place"),
    pytest.param(HEAD + 'storage.kind = "directory"\nstorage.path = "docs/dec"\n'
                 + ARRAY.replace("exclude", "storage.exclude"),
                 "file_name", "{n:04}-{title}.md",
                 HEAD + 'storage.kind = "directory"\nstorage.path = "docs/dec"\n'
                 + ARRAY.replace("exclude", "storage.exclude") + 'storage.file_name = "{n:04}-{title}.md"\n',
                 id="dotted keys: file_name added after the multi-line array that ends the storage table"),
    pytest.param('schema = 15\nregistries.dec.storage.kind = "directory"\nregistries.dec.storage.path = "docs/dec"\n'
                 'registries.dec.storage.exclude = ["""a\n[registries.x.storage]\n"""]\n',
                 "file_name", "{n}.md",
                 'schema = 15\nregistries.dec.storage.kind = "directory"\nregistries.dec.storage.path = "docs/dec"\n'
                 'registries.dec.storage.exclude = ["""a\n[registries.x.storage]\n"""]\n'
                 'registries.dec.storage.file_name = "{n}.md"\n',
                 id="a header spelled inside a multi-line string is no header"),
    pytest.param(HEAD + '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\n' + ARRAY, "exclude",
                 ["README.md"],
                 HEAD + '\n[registries.dec.storage]\nkind = "directory"\npath = "docs/dec"\nexclude = ["README.md"]\n',
                 id="a whole list replaces the old value, on one line"),
]


@pytest.mark.parametrize(("text", "name", "value", "expected"), STORAGE_CASES)
def test_set_storage_key_keeps_every_other_byte(text, name, value, expected):
    written = set_storage_key(text, "dec", name, value)
    assert written == expected, f"set {name} = {value!r}\nexpected:\n{expected}\nwritten:\n{written}"


def test_a_file_ending_in_blanks_with_no_line_end_is_edited_and_keeps_them():
    # refs: AC-248
    text = HEAD + 'storage = { kind = "directory", path = "docs/dec" }\n'
    assert set_storage_key(text + "  ", "dec", "path", "docs/x") == text.replace("docs/dec", "docs/x") + "  "


DOTTED_FLAG_CASES = [
    pytest.param('schema = 15\n\n[registries]\ndec.prefix = "DEC"\ndec.title = "Decisions"\ndec.counter_start = 1\n'
                 'dec.storage.kind = "directory"\ndec.storage.path = "docs/dec"\n\n[allocator]\nremote = ""\n',
                 'dec.storage.path = "docs/dec"\n', 'dec.check_links = false\n', id="dotted keys in [registries]"),
    pytest.param('schema = 15\nregistries.dec.prefix = "DEC"\nregistries.dec.title = "Decisions"\n'
                 'registries.dec.storage.path = "docs/dec"\n\n[allocator]\nremote = ""\n',
                 'registries.dec.storage.path = "docs/dec"\n', 'registries.dec.check_links = false\n',
                 id="dotted keys at the root"),
]


@pytest.mark.parametrize(("text", "last", "line"), DOTTED_FLAG_CASES)
def test_ac248_a_flag_on_a_registry_of_dotted_keys_is_a_dotted_key_after_its_last_one(text, last, line):
    written = set_registry_key(text, "dec", "check_links", False)
    expected = text.replace(last, last + line)
    assert written == expected, f"expected:\n{expected}\nwritten:\n{written}"


INLINE = ('schema = 15\n\n[registries]\ndec = { prefix = "DEC", title = "Decisions", counter_start = 1, '
          'storage = { kind = "directory", path = "docs/dec" } }\n\n[allocator]\nremote = ""\n')
INLINE_EDITS = [
    pytest.param(lambda: set_storage_key(INLINE, "dec", "file_name", "{n}.md"), id="file_name"),
    pytest.param(lambda: set_storage_key(INLINE, "dec", "exclude", ["a/**"]), id="exclude"),
    pytest.param(lambda: set_storage_key(INLINE, "dec", "path", "docs/decisions"), id="path, as move writes it"),
    pytest.param(lambda: set_registry_key(INLINE, "dec", "check_links", False), id="check_links"),
    pytest.param(lambda: set_document_form(INLINE, "dec", DocumentForm((LabelRule("heading", "number", "{label}. "),))),
                 id="document form"),
    pytest.param(lambda: set_shape(INLINE, "dec", shape_of({"headings": "closed"})), id="shape"),
]


@pytest.mark.parametrize("edit", INLINE_EDITS)
def test_ac248_a_registry_declared_inline_is_refused_at_its_key_whichever_key_changes(edit):
    with pytest.raises(TesseraError) as raised:
        edit()
    error = raised.value.diagnostics[0]
    assert (error.code, error.location, error.expected) == (
        "E-CONFIG-LAYOUT", ".tessera/registries.toml#registries.dec", "a [registries.<key>] table or dotted keys"), \
        f"{error.code} at {error.location}, expected {error.expected!r}"


def test_a_flag_goes_after_the_last_key_of_its_table_not_inside_a_multi_line_value():
    text = ('schema = 15\n\n[registries.dec]\nprefix = "DEC"\ntitle = """Decisions\n[registries.other]\n"""\n\n'
            '[registries.dec.document]\nkind = "markdown"\n')
    written = set_registry_key(text, "dec", "check_links", False)
    assert written == text.replace('"""\n\n', '"""\ncheck_links = false\n\n'), written


EXCLUDE_CASES = [
    pytest.param("[citations]\nexclude = ['docs/dec/notes/*', \"else/**\"]\n",
                 '[citations]\nexclude = ["docs/decisions/notes/*", "else/**"]\n',
                 id="a literal-string pattern"),
    pytest.param('[citations]\nexclude = [\n  "docs/dec/raw/**",  # "docs/dec/raw/**" is generated\n'
                 "  '''docs/dec/b/**''',\n  \"other/**\",\n]\n",
                 '[citations]\nexclude = [\n  "docs/decisions/raw/**",  # "docs/dec/raw/**" is generated\n'
                 '  "docs/decisions/b/**",\n  "other/**",\n]\n',
                 id="a multi-line list: its comment, line breaks and other patterns kept"),
    pytest.param('citations.exclude = ["docs/dec/raw/**", "docs/dec"]\n',
                 'citations.exclude = ["docs/decisions/raw/**", "docs/decisions"]\n', id="a dotted line"),
    pytest.param('citations = { exclude = [\n  "docs/dec/raw/**",\n] }\n',
                 'citations = { exclude = [\n  "docs/decisions/raw/**",\n] }\n', id="an inline table"),
]


@pytest.mark.parametrize("name", ["exclude", "history"])
@pytest.mark.parametrize(("declared", "expected"), EXCLUDE_CASES)
def test_rewrite_patterns_rewrites_each_changed_pattern_alone(declared, expected, name):
    text = "schema = 15\n" + declared.replace("exclude", name) + '\n[project]\nname = "x"\n'
    written = rewrite_patterns(text, name, "docs/dec", "docs/decisions")
    assert written == "schema = 15\n" + expected.replace("exclude", name) + '\n[project]\nname = "x"\n', written


def test_rewrite_patterns_leaves_a_list_with_nothing_under_the_old_path_untouched():
    text = 'schema = 15\n[citations]\nexclude = [ "elsewhere/**" ]  # untouched\nhistory = ["docs/dec/x.md"]\n'
    assert rewrite_patterns(text, "exclude", "docs/dec", "docs/decisions") == text
