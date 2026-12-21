---
name: house-wording
description: Tessera's house wording rule, which says when a declared name takes its capital in this repository's prose. Use before writing or editing any markdown prose in Tessera (docs, ADRs, rulings, criteria, the user guide, README), and before running a capitalisation batch.
---

In Tessera, a capital letter is a citation. A declared name written in its case cites its lexicon entry, and the
common word in lowercase cites nothing. The complete rule set lives once, in ADR-23.2.5.1, "The house wording
rule": read it there and never from memory. It covers possessives, compounds, plurals, hyphenated forms, the
longest name, registry names, and what is never recased.

- `tessr brief ADR-23.2.5.1` prints the rule set, and `tessr brief "<name>"` prints one declared name.
- A word you are unsure of: `grep -n "^| <Name> " docs/lexicon.md`. A form that is not declared stays a word.
- A recasing batch is proved case-only, with the file lowercased identical before and after, and with
  `tessr check --tree staged` exiting 0. The owner rules on its borderline cases and a seeded sample.
