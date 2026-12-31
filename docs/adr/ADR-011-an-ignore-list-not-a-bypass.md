# ADR-11 — An ignore list, not a bypass

## 1. Context

A strict gate meets false positives: a quotation of another project's numbering, a historical note
that names an id never allocated here. A team must be able to say "this finding is not a defect"
without a switch that silences the gate.

## 2. Decision

- **Ignored by name, in a declared, reviewed list** (RUL-83): `.tessera/ignore.toml` (RUL-85), its
  own file with its own `schema = 1`. Absent file: nothing ignored.
- **The list is the judged tree's own** (RUL-83, RUL-202.7), as its configuration is (ADR-8.2). So the commit that brings
  a finding may accept it, with its reason.
  - **It is told, by name.** An entry that the tree adds, or whose count it raises, is a part of the notice of what a
    change stops judging (ADR-8.2): its code, its Address, its path and its reason. The reviewer of a pull request reads
    it there (ADR-14.2). An entry removed, a count lowered and a reason rewritten are silent. A directive is told so too.
  - **An entry is stale** when the tree holds fewer findings of its kind than its count.
  - A list with any defect ignores nothing; it is validated with the configuration.
  - **What breaks if this is wrong.** A pull request can accept its own finding. What stops a bad one is the person who
    reads the line, so the line must be where he looks, and must name the finding and not its number.
- **An entry names one finding, never a class**: `code` (one code, from the defects C2–C4 report),
  `path` (one path exactly, no glob: the path the finding is located in), `address` (the cited
  Address, for a Citation finding; the token as written, for a zero-padded lookalike), `count` (how
  many such findings it ignores, default 1), and `reason` (required, the review record). Lines are
  never named. Configuration codes, every cannot-judge code, `E-CHECK-BUMP`, a non-portable name and
  the list's own codes are never ignorable (`E-IGNORE-CODE`); two entries for one finding are refused
  (`E-IGNORE-DUPLICATE`).
- **How it applies**: after C2–C4, each matching finding, up to the applying count in location order,
  is ignored: not an error, not counted in the exit code, listed with its reason. A finding beyond the
  count stays an error. The language server publishes no diagnostic for it.
- **Only in a file.** An entry matches a finding at its path, and a text with no path, such as a reply or a
  terminal line, has none: an Address an entry ignores in a file is `refused` in a text that cites it. An entry
  waives one finding at one place and says nothing of whether the Address opens; applying it by Address alone
  would widen a waiver scoped to one file into one over every text, a match `check` never makes.
- **A stale entry is a finding**: an entry of the Judged tree's list whose finding the tree holds fewer times
  than its count is refused `E-IGNORE-STALE`, at its line, on the full check and under `--changed` alike
  (ADR-8.2).
- **Not a bypass**: no flag, environment variable or hook option silences `check`. `--was` names one more commit to read
  (ADR-8.2), and no hook and no CI run takes its answer in place of the check without it. The commit that a refused
  squash names to keep its lines as written (ADR-6.2) answers the one question asked, which section those lines mean, as
  RUL-27 lets an author do by writing a line again. The commit is judged whole for everything else, and says what was
  kept.
- **A directive is no item of the list** (RUL-202). The
  directive of ADR-7.2 takes one line out of the Citation scope: what stood on it was never a Citation, and is in
  no answer. An item of this list waives one verdict of a Citation that stays in the table, with its reason.
  - **They never meet on one token.** A token a directive takes out has no finding, so an item that named its
    finding is `E-IGNORE-STALE`. `E-IGNORE-UNUSED` and `E-IGNORE-REASON` are never ignorable, `E-IGNORE-CODE`.
  - **Each states a reason.** An item's `reason` is its review record, and a directive's reason is written after
    it on its line (ADR-7.2); neither is judged beyond being there.
  - **Which one.** A token that is no Citation, an identifier or a fixture, takes a code span or a directive, in
    the change that writes it, and an id of another numbering takes a scope declared as not judged (ADR-33.2.3). A
    Citation whose finding the team accepts takes an item, in the same change too.
  - **What breaks if this is wrong.** With the list alone, each line of a fixture takes an item, and every one of them is
    told to a reviewer. With the directive alone, a Citation that is one would have its finding silenced by taking it out
    of every brief.

- **A printed line calls an element of the list an item**. The User guide and
  the manual call an element of this list, and of the outcome lists of ADR-7.2, an item, so that "entry" keeps the
  one sense Entry declares. The lines `tessr` prints follow, word for word, "entry" becoming "item" and nothing else:
  `E-IGNORE-STALE`'s message, `the item ignoring <code> in <path> …`, and its `next:`, `remove the item or lower its
  count`; `E-IGNORE-DUPLICATE`'s message, expected, found and `next:`; `E-IGNORE-CODE`'s `next:`, `remove the item:
  …`; and the meanings `tessr explain` prints
  for `E-IGNORE-CODE`, `E-IGNORE-DUPLICATE`, `E-IGNORE-STALE` and `E-DEBT-STALE`. This record keeps its own word.
  **What breaks if this is wrong:** the guide says item and the refusal says entry, and a reader of `remove the
  entry` looks for an Entry to remove.

## 3. Why

- A per-finding list keeps every exception visible and reviewed in the project's history, and
  reviewed on its own (a growing list of findings is not configuration).
- The count is what stops an entry from silently ignoring a second, new occurrence of the same
  finding; naming a line would make every edit above it stale the entry.
- Staleness forces dead entries out, so the list never accumulates exceptions for defects that are
  gone.
- **The list of the judged tree keeps a protected default branch passable.** Read from the default branch alone, a pull
  request that fixes an ignored finding is stale on an entry it cannot remove, and one that brings an entry cannot use it:
  once a green check is required to merge, neither merges.
- **It hides less than what a branch may do beside it.** A commit may exclude a whole file, and says so. Refused the one
  entry, an agent would take the exclusion, which hides every finding of the file.
- The baseline tool suppresses diagnostics by code, file glob or message text, with no reason and no
  report of an unused suppression; a by-name list with counts and staleness is stricter.

## 4. Consequences

- **Adding an entry, removing one or changing its count takes effect in the tree that does it.**
- **The commit hook judges staleness as CI's full check does** (ADR-8.2), so the commit that clears an ignored
  finding drops its entry.
- **Ignored findings are never counted** by CI's severity input either.
- Two pull requests each green against the default branch can leave it stale once both merge (one
  fixes a finding, the other raises its entry's count): a merge-order defect like any other, closed
  by requiring branches to be up to date, and repaired by a change of the list.

## 5. Alternatives rejected

- **Read the list from the default branch alone.** A protected default branch deadlocks (§3).
- **Apply only the entries that both lists hold**, with an exception for a commit that changes the list alone. An accepted
  Citation then takes two landings, the finding before its entry, and the first of them is red.
- **A table in `registries.toml`.** A schema bump, and findings mixed into configuration.
- **Name a line or a line hash.** Stale on every edit above it; a hash is opaque to a reviewer.
- **Judge staleness on the full check alone.** The commit that clears an ignored finding, or adds the file its link
  missed, would pass the hook and be refused in CI.
- **The name "accepted"** (`accepted.toml`): ambiguous (RUL-85).

## 6. Acceptance criteria

- AC-122 — Ignored findings
