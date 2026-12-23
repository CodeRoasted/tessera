# ADR-16 — Temporary registries and rooting

## 1. Context

Some entries are meant to end: a task is done and goes away. Retiring it would keep a tombstone
forever for something nobody needs to read again; deleting it silently would leave every Citation
of it dangling, and a lasting document citing a task would break the day the task is finished. And a
list of things meant to end grows unless something bounds it: a planning file of a private repository took
240 commits in 8 days before its owner gave its rows a grammar, a cap and an age.

## 2. Decision

- **A Registry may be temporary** (RUL-95): `registries.<key>.lifetime = "temporary"`; absent, or
  `"durable"`, is durable. Either storage kind may be temporary. The key arrived with schema 6, landed
  alone.
- **Removal is deleting the Entry.** In a Temporary registry, an Entry whose locator is absent from
  the Judged tree and existed in that tree's first-parent history is **removed**, never unbound.
  On the default branch `sync` records it as the row state `removed`. A removed number keeps its row
  for good, so it is never granted again (mint, numbered adoption and reset all respect it). The removing commit is
  derived from history, not stored.
- **A removal is final once its commit is on the default branch, recorded or not.** From the moment the commit that
  deletes the locator is on the first-parent history of the default branch the Desired state is read from (ADR-1.2), the
  Entry is removed in every tree, whatever that tree holds: a row or file a branch brings back reads as an unregistered
  candidate whose number is taken, `E-ENTRY-UNREGISTERED`, its `next:` `if its work is done: delete this row; if it goes
  on, reopen it under a new number, move its text there and delete this row: tessr mint <key> "<title>"` (`this file`
  for a directory Registry), never `tessr adopt`, which refuses a taken number. In a table keyed by its text it reads
  `reopen it under another title`: a removed row's title is not reused, since the row keeps its key (ADR-2.2). `sync`
  records the removal, so a clone that lacks that history, and `mint`, read it from the Ledger, but no verdict waits for
  it, and CI needs no `sync` phase for removal to hold. A deletion on a branch that has not landed is a removal in that
  branch's trees only, and restoring the row there brings the Entry back. On the default branch a restoration is no
  undo: a revert of the close, and a merge bringing the row back, are the same event there, a row present again after a
  commit that deleted its locator, so the Entry stays removed, whatever deleted the locator, a row that vanished for one
  commit included. A repository whose history holds a row deleted and restored on the default branch sees that row
  `E-ENTRY-UNREGISTERED` from the first check of a build that reads removal from history; it follows the `next:`.
  - **Why from history, rather than a `sync` the project runs.** Two ways to run `sync` on time were weighed:
    - *The Action runs `tessr sync` on a push to the default branch.* It already fetches the Ledger refs, but it
      then writes them, so the workflow holds a token with push rights to `refs/tessera/*`, a secret the gate
      never needed. It narrows the race without closing it: a pull request whose check ran before that job
      finished is green, and two merges a few minutes apart still race it.
    - *A `post-merge` hook on the default branch.* It runs only on a machine where someone merges with git. A
      merge made in the forge's web interface, the common case, runs no hook anywhere, so the removal waits for the
      next person who happens to run `sync`.
    - Read from history, no command is needed: the verdict is a function of the default branch's commit, which
      every verb already names, and it holds for a merge made by any route. `sync` stays a way to record what
      history already says, so the Action gets no `sync` phase and no Ledger write.
  - **What breaks if this is wrong.** Final only once `sync` records it, a task's fate is a race: a branch forked
    before the close and merged before anyone runs `sync` brings the task back as bound, and the same merge is red
    or green by who ran a command first. Read from history, the cost is one first-parent walk of the default branch
    per temporary row present in a tree, kept in the Derived index by commit.
- **A Citation of a removed id resolves where the cited Registry's Cite-from policy admits it, and is refused
  elsewhere.** The policy states who may depend on an Entry that ends: a
  place it admits, every Temporary registry's Entry under the default, cites knowing the Entry will end, so its
  removal breaks nothing there, as a retirement breaks no Citation. A Citation from any other place, which
  reached the tree through an ignore entry of its `E-CITE-FROM`, a grandfathered shape or a working tree, is
  refused `E-CITE-REMOVED` in every tree, naming the commit that removed it, and a project that accepts it ignores
  it by name, one entry per finding (ADR-11), apart from the entry that accepted its rooting: one accepts a
  dependency, the other its break. Once the Entry is removed, that Citation's one verdict is `E-CITE-REMOVED`, so
  the rooting entry matches nothing and is `E-IGNORE-STALE`: delete it when you add the other. `resolve` refuses `E-RESOLVE-REMOVED`; `brief` prints the node's last text,
  marked removed (ADR-10.2).
  - **What breaks if this is wrong.** Refused everywhere, closing a task needs, in the same commit, an edit of
    every task that cites it: a chain of tasks (`after JOB-1`) turns each close into a multi-file edit, a branch
    that adds such a Citation goes red when main closes the task, and the cheap way out is to stop citing between
    tasks, or to retire them and keep the tombstones this ADR exists to avoid. Admitted everywhere, a lasting
    document whose rooting was waved through once would break in silence at the close, the failure rooting is
    refused to prevent.
- **Rooting is refused at commit.** A Citation of a temporary Entry located anywhere but inside a
  temporary Entry (a durable Entry, a file in no Registry, source code, a test, a temporary file's
  preamble) is **rooted**: `E-CITE-FROM` in a staged tree and a commit, its message naming the citing Entry
  or file and saying that only a temporary Entry may cite the target (UG-14.4), allowed in the working tree. A
  temporary Entry may cite anything. `brief` marks rooted citers
  `outside_policy`. A project that accepts a rooted Citation ignores it by name.
- **Rooting is the temporary default of the Cite-from policy** (RUL-113, RUL-115). Where a Registry may be
  cited from is part of its Entry shape (ADR-21), `shape.cited_from`; absent, a Temporary registry may be
  cited from the entries of every Temporary registry, which is rooting exactly. `E-CITE-FROM` replaced
  `E-CITE-ROOTED`, the code rooting had before the policy existed.
- **What a temporary Entry must hold, and how many may stand open, is its shape** (RUL-115): required fields, sections and line caps as for any Registry, and `shape.max_entries`, a count cap
  that only a Temporary registry may declare, since only its entries end (ADR-21).
- **An age notice, never a finding** (RUL-113). A Temporary registry may declare
  `max_age` in days. `tessr status` reads the default branch's commit C it reads the Desired state from,
  and gives one `notice[age]` per Entry of the Registry present in C's tree (bound or followed) whose
  **age**, C's committer day minus the row's grant day (both UTC calendar days, ADR-2), is **more than**
  `max_age`: the id, its title, its grant day, its age, C and its day, the limit, and `next: close it
  (remove its entry), or move what it holds to a durable registry`. An Entry minted on a branch and not
  landed, or already removed, gives none; a grant day after C's gives none. The notice is a function of C
  and the Ledger heads, so every clone at one coordinate prints the same notices, whatever its clock.

## 3. Why

- Removal by deletion matches how a task list is used ("a finished task is removed from the file")
  and needs no verb; never-twice is untouched because the number's row stays.
- Refusing rooting at commit catches a lasting statement that depends on something meant to end on
  the day it is written, when it is cheapest to fix, instead of all at once when the task is removed.
- Allowing source code and tests to cite a task would let a comment outlive its task silently until
  the removal; refusing it keeps every temporary reference temporary.
- Rooting is the volatile-to-stable rule for one pair of lifetimes; the rule is general (a decision
  record may not rest on a plan's row, whatever the plan's lifetime), so it is the default of a policy
  every Registry may declare (ADR-21) instead of hard-coded for one pair.
- A Temporary registry that nothing bounds becomes a second, unread plan; its shape makes each Entry say
  when it is done, and its count cap keeps the list readable.
- Age is information, not rot: an old task may be waiting on purpose, so it informs where a human looks
  at the state and never reds a tree (ADR-1).

## 4. Consequences

- **An accidental deletion reads as a removal**: loud when a place outside the Registry's Cite-from policy
  cites the Entry (`E-CITE-REMOVED`), silent otherwise, a task cited only by other tasks included. Before it lands
  on the default branch, restoring the row undoes it; after, its text is recoverable, `brief` prints it and git
  holds it, under a new number, never its own.
- **A relocation that left an Entry behind** still reads unbound, even in a Temporary registry: a
  mistake to see, never a task finished by accident.
- **Durable documents may not cite tasks**, so a plan's order is stated only inside the Tasks
  registry.
- **An age notice is only as fresh as the fetched default branch**: `status` reads the last fetched
  commit, never the network.

## 5. Alternatives rejected

- **An explicit `tessr remove <id>` verb.** One more step per finished task.
- **Report rooting instead of refusing it.** Durable documents would accumulate references that break
  together at removal.
- **Allow citations of temporary entries from files in no Registry.**
- **Fold the key into schema 5.** A new key is a new shape, which is what the bump rule is for.
- **The age limit as a finding.** A red for time passing on a tree nobody broke (RUL-113).
- **A Cite-from policy on the citing side only** (what an Entry may cite). The question a removal or a
  retirement asks is who depends on this Registry, which the cited side answers in one declaration.

## 6. Acceptance criteria

- AC-127 — A Temporary registry's removed entries
- AC-128 — Rooting in a Temporary registry
- AC-166 — The age notice of tessr status
