# `ruff`: astral-sh/ruff, a lint-rule catalogue whose rules live in Rust

**Verdict: none.** The 987 numbered things are rows of a Rust `match`, not documents, so no honest configuration declares
any of them, and `tessr` reads none of the codes. New rules no longer take a number at all: what this project needs
checked are links by rule name to pages that only its build writes.

Tried at `00c6fdad`, build `3a7544fe983f`. Run, unless marked *(inferred)*.

## What `init` said

```
192 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; ...
```

26.4 s on a loaded machine. Enter everywhere writes nothing, which is the right end here. The sentence is nearly true:
one folder does hold numbered files (12 regression tests named after an issue, below). It never says "this tool is not
for you"; its `next:` sends the reader to declare a folder.

## Why no honest configuration exists

| Question | Does the guide answer? | Settled |
|---|---|---|
| Can `codes.rs` be a registry? | UG-2.1: "a folder or one markdown document" | No: `E-DECLARE-PATH ... the path is a file, not a folder or a markdown document` |
| Can I declare no registry and only check links? | No | No: `missing required key registries` |
| Can `mdtest/regression/1377_iteration_count_mismatch.md` be one? | UG-17.2: a mint gives the next number | It validates (`{n}_{title}.md`, 12 adopted), but 1377 is a GitHub issue; a mint offers `TYI-14335 ... 14335_overload-cycle.md`. Not honest: dropped |
| What of links to generated pages? | UGD-7.1.3.2, clearly | `links.untracked`, the six lines of `docs/.gitignore` |

Used for the rest: an empty registry at `docs/adr` (what `init` offers) plus `links.untracked`. It leaves out everything
numbered. *(Inferred)* a `docs/adr` folder would also be published by the project's site.

`CONTRIBUTING.md` on new rules: "you can leave the linter and code blank, registering it only to a category". 7 rules
already have no code. The number is going away, by decision of the project.

## Findings: 111, of which `links.untracked` leaves 92 unjudged

| Group | Count | Class | Proof |
|---|---|---|---|
| Links to `settings.md`, `rules.md`, `rules/<name>.md` and others the build writes | 91 | false | the page is in the generator's list; all 24 rule names are registered in `codes.rs`; all but one settings anchor exist in `ruff.schema.json`, and that one is a section heading |
| `docs/formatter.md:606`, `settings.md/#format_quote-style` | 1 | undecided | a stray slash since 2025-01-09. I believe the site normalises it *(inferred)* |
| `editors/settings.md#format_preview`, `#lint_preview` | 5 | false | the heading states the id, `{: #format_preview }`, and `mkdocs.template.yml` enables `attr_list` |
| `formatter.md#style-guide` | 2 | false | a defect, below |
| `report-template.md`, `[...](<project-url>)` | 7 | false | placeholders of a template |
| vendored typeshed `README.md` | 4 | noise | true, in a file nobody edits here |
| `changelogs/0.3.x.md:190`, `` [`name`](link) `` | 1 | noise | a quoted syntax |

None is worth a repair. 105 false, 5 noise, 1 undecided. The message for the 92 is good: it says the tree's `.gitignore`
excludes the target, and names `links.untracked`.

**Defect.** `## Style Guide <span id="black-compatibility"></span>` gets the anchor `style-guide-`. Checked on a
five-line file: `#style-guide` is refused and `#style-guide-` accepted. The project's site gives `style-guide`; GitHub
does too *(inferred)*.

## Citations: 0 of 37,349 places read

| Form | Occurrences | Read |
|---|---|---|
| `` `E501` `` in a code span, the documented form | 4,178 | 0 |
| `# noqa: E501` | 840 | 0 |
| the code elsewhere (snapshots, Rust, tests) | 28,330 | 0 |
| `rules/line-too-long.md`, by name | 102 | 0 |
| `docs.astral.sh/ruff/rules/<name>` | 513 | 0 |
| `#1234`, an issue or pull request | 3,791 | 0 |

The third row is an upper bound: a short code such as `C400` can be other text. A code has one of 60 prefixes and belongs, for
most, to another tool. The form people write is a code span, which `tessr` never reads by rule, so `id_separator = ""`
(decided, not built) would not help here. No declared id exists for any of them to resolve to.

## Replay

The first 150 of 861 commits (to 2026-11-29): 150 pass, 0 refused, median hook 1.2 s. The other 711 were not replayed.
Comparing the findings at both ends shows two more at the tip: the sync of vendored typeshed (`5a5fce6ac8`, 2026-12-04)
brought a `README.md` with two links to files that are not vendored. The hook would have stopped that sync *(inferred)*.

Not seen, and not seeable: whether a link by rule name is dead. I checked all 20 commits of the window that touch the
docs or `codes.rs`, among them renames of 60, 19 and 17 rules: no link in `docs/` broke, and one old name stands in a
`CHANGELOG.md` URL all along.

By hand: a new rule is a Rust file plus a line of `codes.rs`; no command of `tessr` makes either. Renaming or deleting
one is invisible to it.

## Needs

| Need | Count |
|---|---|
| `no-fit` | the whole project; only `E-INIT-EMPTY` hints at it |
| `other-format` | 987 codes in Rust |
| `named` | 994 rules keyed by a name, 7 with nothing else |
| `outside-number` | 12 regression tests named after an issue; most codes come from another linter |
| `false-alarm` | 105 |

## What would make its maintainers refuse

It checks nothing they have. Their site build already warns on dead links and anchors (`validation:` in
`mkdocs.template.yml`), with the generated pages present.

## Not covered

711 commits of the window; the site build itself (none of the project's code was run); the `ty` rules, also named.
