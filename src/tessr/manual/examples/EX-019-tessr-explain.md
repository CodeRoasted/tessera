# EX-19 — tessr explain

## 1. Setup

```sh
# nothing to set up: tessr explain reads no repository
```

## 2. Explain a word of tessr's output

```console
$ tessr explain stamp
Coordinate stamp (also: Stamp)
A Coordinate stamp is the `stamp:` line of an answer, which says what the
answer describes: its coordinate, the Default branch's commit, and the digest
of each Ledger head it read. `resolve`'s names no tree: only the configuration
and the ledger heads. Guide: which tree a brief describes.
used by: tessr check, tessr brief, tessr find, tessr status, tessr explain,
  tessr resolve, tessr system graph, tessr system pre-commit, tessr system
  pre-merge-commit, tessr system post-merge
see also: Default branch, Ledger head
see: docs/user-guide/004-brief.md#3-briefing-what-you-are-about-to-commit in Tessera's source repository
```

## 3. Explain an error code

```console
$ tessr explain E-CITE-UNKNOWN
E-CITE-UNKNOWN, exit 1
A Citation names an id the Ledger view of its Registry does not hold. Above the
view, the number may have been granted in another clone since the last fetch,
so fetch before anything else, and never mint to make it resolve: a mint grants
the next number, never the one cited. An id written as an example goes in a
code span, a line of fixtures takes tessr:ignore <reason>, and a file of
fixtures goes in citations.exclude.
see: docs/user-guide-depth/020-errors-by-code.md#37-citations-and-links in Tessera's source repository
```

## 4. Explain a word shared by several names

"form" alone is no name. The refusal lists the names to ask for, five commands at most: first each name that holds
the word, then each name whose meaning writes it, as "Entry shape" does.

```console
$ tessr explain form  # exits 1
```

```stderr
tessr: error[E-EXPLAIN-UNKNOWN]: tessr explain: tessr explains no word or code "form"; expected a word of tessr's output or an error code, found "form".
  did you mean: tessr explain "Default form"
  did you mean: tessr explain "Document form"
  did you mean: tessr explain "Registry form"
  did you mean: tessr explain "Row form"
  did you mean: tessr explain "Entry shape"
  next: list every word and code tessr explains: tessr explain
```

## 5. Read what to do in a case

`tessr explain cases` lists every question the cases answer; an Address of one prints its answer, its command line
and where to read more: a command's help, another case, or a page.

```console
$ tessr explain UC-3.2
UC-3.2 The finding says an id "is above this clone's view"
Your clone may be behind: someone may have taken that number since you last
fetched. Run the whole `next:` line before you mint anything: it fetches, then
checks again stating the fetch. A fetch alone, then the same check or commit,
says it again when nobody took that number: the commit hook's check never
fetches, and only `--fetched` tells it the fetch was made.
  tessr system fetch && tessr check --tree staged --fetched
see: docs/user-guide/001-start-here.md in Tessera's source repository
see: docs/user-guide/001-start-here.md#2-the-first-minutes in Tessera's source repository
see: docs/user-guide/017-the-ledger.md#1-where-numbers-live in Tessera's source repository
see: tessr system fetch -h
```
