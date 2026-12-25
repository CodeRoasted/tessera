# ADR-11 — An ignore list, not a bypass

## 1. Context

A strict gate meets false positives: a quotation of another project's numbering, a historical note
that names an id never allocated here. A team must be able to say "this finding is not a defect"
without a switch that silences the gate.

## 2. Decision

- **Ignored by name, in a declared, reviewed list** (RUL-83): `.tessera/ignore.toml` (RUL-85), its
  own file with its own `schema = 1`. Absent file: nothing ignored.
- **A branch never grants itself a silence; it may always drop one** (decided on 2026-10-30). The
  list is read on both sides, the Desired state's and the Judged tree's:
  - **The entries that apply** are the Desired state's, intersected with the Judged tree's: an entry
    applies only when both lists hold its finding, with the lower of the two counts. A branch can
    remove an entry or lower a count; an entry or a raised count it adds applies nowhere until it lands.
  - **One exception, the list-only change**: a Judged tree that differs from the default branch's
    commit only at `.tessera/ignore.toml` is judged with its own list. Such a tree holds no finding the
    default branch does not hold, so the silence it grants is for a finding already there, and the
    change is reviewed alone.
  - **Staleness is judged on the Judged tree's own list**: an entry it holds is stale when the tree
    holds fewer findings of its kind than its count.
  - A list with any defect ignores nothing; the Judged tree's list is validated with the configuration.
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
- **A directive is no item of the list** (*amended* on 2026-12-09, RUL-202; built on 2026-12-09). The
  directive of ADR-7.2 takes one line out of the Citation scope: what stood on it was never a Citation, and is in
  no answer. An item of this list waives one verdict of a Citation that stays in the table, with its reason, once
  it is on the default branch.
  - **They never meet on one token.** A token a directive takes out has no finding, so an item that named its
    finding is `E-IGNORE-STALE`. `E-IGNORE-UNUSED` and `E-IGNORE-REASON` are never ignorable, `E-IGNORE-CODE`.
  - **Each states a reason.** An item's `reason` is its review record, and a directive's reason is written after
    it on its line (ADR-7.2); neither is judged beyond being there.
  - **Which one.** A token that is no Citation, an identifier or a fixture, takes a code span or a directive, in
    the change that writes it, and an id of another numbering takes a scope declared as not judged (ADR-33.2.3). A
    Citation whose finding the team accepts takes an item, which lands alone.
  - **What breaks if this is wrong.** With the list alone, a fixture id in a script needs a landing on the default
    branch before its own branch passes, or the exclusion of its whole file. With the directive alone, a Citation
    that is one would have its finding silenced by taking it out of every brief.

- **An ignore entry serves only a finding already on the default branch**. A branch
  never grants itself a silence, so a finding a change introduces is fixed at its source: a code span, a
  quotation or a directive (above) for a token that is no Citation, a move out of the Registry's storage for a file
  that is no Entry. A finding that stays
  an error while the Judged tree's list holds an entry the default branch's lacks says so in its `next:`, never
  "land this entry alone", which for a new finding leads only to `E-IGNORE-STALE` (from a usage audit of
  UG-7.1).
  - **The route through the commit hook, for a line its author wants to keep as written**, is the directive, in the same
    commit: the hook and the full check both pass it. It hides nothing from the reviewer, who reads the reason on the
    changed line, and `check` counts every directive in every run. A whole file takes a pattern of `citations.history`
    or `citations.exclude`, landed alone first, which may name a file that does not exist yet.
  - **A Citation that must stay one has no such route.** An item before its finding is `E-IGNORE-STALE`, the finding
    before its item is refused, and both in one commit are refused for the finding (RUL-83, RUL-202.7). The author
    corrects the Citation. An item serves what no commit of a branch caused: a finding that a Ledger act or a newer
    build brought to the default branch.
  - **What breaks if this is wrong.** A branch that could ignore its own new finding would make the list a bypass:
    every red pull request could silence itself in the same change.
- **A printed line calls an element of the list an item** (decided and built on 2026-11-30). The User guide and
  the manual call an element of this list, and of the outcome lists of ADR-7.2, an item, so that "entry" keeps the
  one sense Entry declares. The lines `tessr` prints follow, word for word, "entry" becoming "item" and nothing else:
  `E-IGNORE-STALE`'s message, `the item ignoring <code> in <path> …`, and its `next:`, `remove the item or lower its
  count`; `E-IGNORE-DUPLICATE`'s message, expected, found and `next:`; `E-IGNORE-CODE`'s `next:`, `remove the item:
  …`; the `next:` of a finding the list holds beyond what applies, `an item applies once it is on the default
  branch, … or land the item alone if the finding is on the default branch`; and the meanings `tessr explain` prints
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
- **The intersection is what keeps a protected default branch passable.** Read from the default branch
  alone, a pull request that fixes an ignored finding is stale on an entry it cannot remove, and one
  that ignores a finding already on the default branch cannot grant itself the entry: once a green
  check is required to merge, neither merges, and the only routes left are a red commit on the
  default branch or turning the protection off. With the rule above, from any state of the default
  branch a green pull request exists: a fix that drops its entry, or a list-only change that adds,
  lowers or removes entries.
- **The list-only exception keeps the invariant.** A branch's own finding needs a change outside the
  list, and a tree with such a change only gets the intersection, which cannot grant.
- The baseline tool suppresses diagnostics by code, file glob or message text, with no reason and no
  report of an unused suppression; a by-name list with counts and staleness is stricter.

## 4. Consequences

- **An entry takes effect once it lands** on the default branch; a pull request adding one changes
  nothing else, and on that pull request (whose Judged tree is the merge, UG-11.1) it already applies.
- **Removing an entry, or lowering its count, takes effect on the branch that does it.**
- **The commit hook judges staleness as CI's full check does** (ADR-8.2), so the commit that clears an ignored
  finding drops its entry.
- **Ignored findings are never counted** by CI's severity input either.
- Two pull requests each green against the default branch can leave it stale once both merge (one
  fixes a finding, the other raises its entry's count): a merge-order defect like any other, closed
  by requiring branches to be up to date, and repaired by a list-only change.

## 5. Alternatives rejected

- **Read the list from the Judged tree alone.** Any pull request could silence its own red.
- **Read the list from the default branch alone** (this record's first form). A protected default
  branch deadlocks: neither a fix nor a new entry can merge (§3).
- **Judge staleness only for entries the Judged tree holds, entries still applying from the default
  branch.** A branch removing an entry whose finding it still holds would pass, and the default
  branch would be red after the merge.
- **Refuse an added entry unless it lands alone**, like a declaration. The intersection already makes
  it inert; a refusal would add a code and say nothing the unignored finding's `next:` does not.
- **A table in `registries.toml`.** A schema bump, and findings mixed into configuration.
- **Name a line or a line hash.** Stale on every edit above it; a hash is opaque to a reviewer.
- **Judge staleness on the full check alone.** The commit that clears an ignored finding, or adds the file its link
  missed, would pass the hook and be refused in CI.
- **The name "accepted"** (`accepted.toml`): ambiguous (RUL-85).

## 6. Acceptance criteria

- AC-122 — Ignored findings
