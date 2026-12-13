# tessr-kb

`tessr-kb` writes one view of a Tessera repository's knowledge base, at one commit, into a single zip file. The file is
read with no git, no engine and no tool of this package: `unzip -p <file> text.md` prints its text, and every other
member is JSON. The export prints the file's SHA-256 and its content identity, the SHA-256 of `manifest.json`, which
names every other member's length and SHA-256.

## Install

From a clone of Tessera:

```sh
pip install ./tessr-kb
```

The export runs `tessr system graph`, so it needs `tessr` on `PATH`, in a clone that ran `tessr system fetch`.

## Export a view

A view is declared in a TOML file, `views.toml` by default:

```toml
schema = 1

[views.docs]
include = ["user-guide", "examples", "lexicon"]
```

`include` names Registry keys, Entry addresses, or `"*"` for every Registry; `exclude` names Registry keys, Entry or
section addresses, and wins over `include`. A view with no `include` shows nothing. `dangling` says what happens to a
Citation whose target the view does not show: `block`, the default, refuses the export and lists each one; `remove`
keeps the cited words and drops the edge. `history = true` shows the last text of a retired or removed Entry, which is
otherwise a card with no text. `open` names the foreign scopes whose citations stay open.

```sh
tessr-kb export docs --plan    # what the view shows and every Citation that leaves it; writes nothing
tessr-kb export docs           # writes docs.kb.zip and prints its record
```

The export reads a commit, `--tree default` unless told otherwise, and refuses one that `tessr check` refuses. Two
exports of one commit with one policy file write the same bytes.

## The file

Four members, in order: `manifest.json` (the format, the stamp naming the commit and its date, the features a reader
must understand, the registries shown, each member's length and digest), `nodes.jsonl`, `citations.jsonl` and
`text.md`, the shown text of every Entry.

## Licence

The Business Source License 1.1 of the repository's `LICENSE`.
