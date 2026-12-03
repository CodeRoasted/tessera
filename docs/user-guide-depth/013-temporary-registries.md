# UGD-13 — How a Temporary registry ends its entries

In depth for UG-13: removal, the Citations of a removed id, and rooting.

`registries.<key>.lifetime = "temporary"` declares a Temporary registry. A Registry with the key absent, or set to
`"durable"`, is a Durable registry. Both kinds of storage may be temporary: a File registry of rows, or a directory
Registry of files.

## 1. Removal

In a Temporary registry, an Entry whose Locator is absent from the Judged tree (UGD-7.1), and existed in that tree's
first-parent history, is removed. It is never unbound: deleting a finished row, or file, is the whole act.

- On the Default branch, `tessr sync` records the removal in the Ledger as the row state `removed`, as it records
  followed moves.
- A removed number keeps its row forever, so it is never granted again. `mint` returns `counter + 1`, a numbered
  adoption of it is `E-ADOPT-NUMBER-TAKEN`, and a reset keeps it as it keeps a retired row.
- A Locator that never existed in the tree's history stays pending, as in every Registry.
- The commit that removed an Entry is derived, and is stored nowhere. The first-parent history of the Judged tree's
  commit, then of the Default branch, gives the commit that deleted the Locator.
- An Entry a relocation left behind reads unbound, even in a Temporary registry. Tessera shows it as a mistake and
  never takes it for a finished task.

A removal is final in every tree once its commit is on your Default branch, whether `sync` has recorded it or not, and
your CI needs no `sync` step. A branch that still holds the row, or brings it back, reads it as an unregistered row
whose number is taken, so merging that branch cannot bring a finished Entry back. The refusal's `next:` gives the two
ways out:

```
$ tessr check --tree staged  # exits 1
1 finding in 1 file
tessr: error[E-ENTRY-UNREGISTERED]: docs/tasks.md:5:4: the row TK-1 of registry tasks is not registered: no ledger row resolves to it; expected every row of the file an entry, found the row of TK-1, removed by commit 8c329f8a8354.
  next: if its work is done: delete this row; if it goes on, reopen it under a new number, move its text there and delete this row: tessr mint tasks "<title>"
stamp: staged 8c329f8a8354, 1 path differs (08497772ce58) · default branch 8c329f8a8354 · ledgers 088b0cae4277
```

A deletion on a branch that has not landed is a removal in that branch's trees only: restore the row there and the
Entry is back. On your Default branch, a row restored after the commit that deleted it is unregistered as above. That
holds for a revert, for a row put back by hand, and for a row that vanished for a single commit.

A Durable registry removes nothing once it is adopted. A number its folder's history removed before its first
adoption is removed too, and its citations are refused `E-CITE-REMOVED` the same way (UGD-2).

## 2. Citations of a removed id

A Citation of a removed id resolves from every place the Registry's Cite-from policy admits (UG-14.4). Under the
default that is inside every temporary entry, so closing `TK-1` needs no edit of a `TK-2` that cites it. From any
other place, the Citation is refused `E-CITE-REMOVED` (exit 1) in every tree, the working tree included. The refusal
names the commit that removed the Entry, or the tree that removes it. In a history file (UGD-8.2), a Citation of a
removed id is listed and is never a finding.

`resolve` of a removed id refuses `E-RESOLVE-REMOVED` (exit 1), naming that commit. `brief` prints its last text,
marked `removed by <commit>` (UGD-4).

## 3. Rooting

A Citation of a Temporary registry's Entry is rooted when it is located in a file that is not an Entry of a Temporary
registry: a Durable registry's Entry, a file in no Registry, source code, a test.

- "Inside a temporary entry" means inside a row of a temporary File registry, or inside a candidate file of a
  temporary directory Registry. A temporary file's preamble, outside every row, is lasting text.
- A rooted Citation is refused `E-CITE-FROM` (exit 1) in a staged tree and a commit, its message naming the citing
  Entry or file (UG-13.3). In the working tree it is allowed while you draft, as an unfinished finding its verdict
  line counts (UGD-7.2).
- A temporary entry may cite any Entry, and any other temporary entry.
- Rooting is the default Cite-from policy of a Temporary registry. One declaring `shape.cited_from` is judged by that
  list instead (UG-14.4).
- To keep a rooted Citation, make its file a history file (UGD-8.2).

`brief` of a temporary entry lists its rooted citers apart (UG-4). The text leaves them out of `== cited by (n) ==`,
and lists them under `== cited from outside its cite-from policy (n) ==`. The JSON of the full brief keeps each in
`cited_by`, in the brief's order, with `"outside_policy": true`, so a bounded brief fills and cuts as it does without
them. The short brief counts them, and a listed page lists them, under a field `outside_policy` of their own
(UG-4.2, UGD-21).
