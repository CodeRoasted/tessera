# EX-44 — tessr kb text

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\nSecrets stay out of it, as DEC-2 says.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Keep secrets out of the repository\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
printf 'schema = 1\n\n[views.public]\ninclude = ["decisions"]\nexclude = ["DEC-2"]\ndangling = "allow"\n' > views.toml
git add . && git commit -q -m "Declare Tessera registries and a public view"
git push -q origin main
tessr init > /dev/null
tessr system identity > /dev/null
tessr kb export public > /dev/null
```

## 2. Print the file as one Markdown text, its README first

```console
$ tessr kb text public.kb.zip
# acme: a Tessera knowledge base

This file is a Tessera knowledge base: one view of the numbered documents of one repository, exported at one commit.
It holds five members: this page, `manifest.json` (what the file is), `nodes.jsonl` (one line per Entry or section),
`citations.jsonl` (one line per Citation) and `text.md` (the text of each Entry this file shows whole). With this page
and `text.md` you can answer from it: the index below names, for each Address, the lines of `text.md` that hold its
text.

| Project | Scope | Commit | Date | View | Withholds |
|---|---|---|---|---|---|
| acme | remote | dbcb6bb028bd392ab71debfff4e38d60efd001e6 | 2026-01-01T00:00:00Z | public | yes |

## Addresses

An Address names an Entry, `<PREFIX>-<n>`, or one of its sections, `<PREFIX>-<n>.<section>`. Written
`<scope>::<PREFIX>-<n>`, it names an Entry of another repository, which this file does not hold. The prefixes this file
declares:

| Prefix | Registry |
|---|---|
| DEC | Decisions |

## Finding an Entry

Find the Address in the index, then read the lines of `text.md` its row names: they hold its text at the commit above,
as this file's view wrote it: where the view withholds something, a link may be its words alone, an Address may be
plain words, and `[withheld]` may stand for either. In `text.md`, each Entry's text follows one line of its own,
`<!-- tessera: <Address> · <title> · <state> -->`. A section's lines lie inside its Entry's.

## Answering

Answer from the lines you read, and cite only an Address the index lists. Answer an Address the index does not list
"not in this knowledge base: its repository never allocated it, or this file's view does not show it", never that it does not exist. An Address written in `text.md` that the index does not list is answered
the same way. What the view left out, an Entry, a section or a Citation, is not in the index, and its absence says
nothing of whether the repository holds it. Your answer holds as of the commit and date above; the repository may have
changed since.

## `[withheld]` and cards

`[withheld]` stands where the view withheld something: it says that something was withheld there, never what. A card
is a row of the index with no lines: an Entry known by its Address, title and state, whose text is not in this file.

## Other repositories

A Citation of another repository's Address is listed after the index with its verdict, judged at the commit of that
repository named in its row: `verified`, the Address resolved there; `unverified`, it was not judged there, so it may
or may not resolve; `refused`, it did not resolve there. Its text is not in this file.

This knowledge base is a view: it answers only what its owner chose to show, so a list may be shorter than in its repository, and what it does not show is answered as what it does not hold.

## Index

| Address | Title | State | Lines of text.md | Cites |
|---|---|---|---|---|
| DEC-1 | Use git | bound | 2-4 | DEC-2 |
| DEC-2 | Keep secrets out of the repository | bound |  |  |
<!-- tessera: DEC-1 · Use git · bound -->
# DEC-1 — Use git

Secrets stay out of it, as DEC-2 says.
```
