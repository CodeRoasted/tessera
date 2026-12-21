---
name: writing-rules
description: What each Tessera registry's entries may say, and how an entry changes — rewritten in place, with no amendment layer, no date and no build state in its prose. Use before writing or editing any entry of Tessera's registries (user guide, ADR, criteria, tasks, rulings, measurements), and before a documentation clean-up batch.
---

Four rules bind every writer of every entry:

- **Rewrite in place.** A change rewrites the entry so it reads as true now; git keeps the text it replaced.
- **No amendment layer.** Never add an "Amended on" paragraph, or any appended update that leaves the old text
  standing.
- **No date in prose.** A date goes in the entry's date field, and a measurement's coordinate is its commit; git
  holds the rest.
- **No build state in prose.** Never "decided, not built", "not yet implemented", "planned" or "landed in #n":
  the code and git say what is built.

The rest of the rule set lives once, in ADR-24.2 (ruled in RUL-151): read it there, never from memory.
`tessr brief ADR-24.2` prints it. Its core test (ADR-24.2.1): reference says what the current build does
and changes when the behaviour changes; history says what happened at a coordinate and stays true. The User
guide holds reference only, tight and task-first; a fact leaves it only once it lives in a MEAS, ADR or RUL,
and provenance (a commit, a landing date) goes to git. House wording (the `house-wording` skill) applies too.
