# Report: a TLA+ model of how numbers are granted

The model is `models/number-grants/NumberGrants.tla`, with 32 configurations beside it. It follows the form of
`models/kept-answer`. It reads the records as they stand on the branch `contract/ledger-trust-2` (`ae6a6f1`): ADR-2,
ADR-5, ADR-13, ADR-26.2, ADR-34, RUL-19 and RUL-201. No product code was written.

## 1. The answer

- **With a remote that only moves forward, the promise holds in every order tried.** No number goes to two holders, and
  every mint that reports success is in the Ledger and stays there. This includes lost and late pushes, crashes,
  several requests in one commit, drafts validated by two clones, and resets.
- **Once somebody rewinds or deletes the Ledger, a number can go to two documents.** The model gives five such traces
  (section 4). ADR-2.4 already states two of them as limits. **Three are stated in no record**, and the first one is a
  command that `tessr` itself prints:
  1. **A clone that is behind puts back an old Ledger**, by following the `next:` of `E-ALLOC-REGRESSION`. Its next
     mint gives a number that another clone was already given. I reproduced it with the real `tessr`.
  2. **A lost number lands between the fetch and the push of another mint.** The mint reports that number although its
     own read-back shows it on the Default branch. Comparing every read-back, as a mint that pushes first already does,
     closes it in the model.
  3. **A push that starts a Ledger arrives late**, after the Ledger was started by another clone, used and deleted.
- **What still holds after a rewind or a deletion:** a clone never grants a number it saw granted to another holder,
  and a mint that reports success was in the Ledger.

## 2. Verified: the tools

| Release | sha256 of `tla2tools.jar` | Checked against |
|---|---|---|
| 1.7.4 | `936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88` | the same digest is pinned in nixpkgs (`nixos-unstable`, `tlaplus` 1.7.4), and the jar's manifest names `5a47802b5c39`, the commit of tag `v1.7.4` |
| 1.8.0 | `b6cd3c359d6b9f5ee8af6699fb8e0e87606cbbff644954fbe79fd8f4b68da6f7` | **no published digest was read**. The jar's manifest names `7c00e6c4f31e`, the commit of tag `v1.8.0` on 2026-12-23 |

GitHub's release page and API answered 403 to this session, so the digests that GitHub lists were not compared. Release
1.8.0 is a rolling build: a later download will have another digest.

## 3. Verified: what passes, and within which bounds

The command, in `models/number-grants`, with each jar:

```
java -XX:+UseParallelGC -jar tla2tools.jar -workers 1 -config <file>.cfg NumberGrants.tla
```

Each run ended `Model checking completed. No error has been found.`, with the same count of distinct states in both
releases. "Commits" counts the Ledger commits built in one history, the first one included, lost ones too.

| File | Bounds | Distinct states | Seconds, 1.8.0 | Seconds, 1.7.4 |
|---|---|---|---|---|
| `pass-mint` | 2 clones, 2 mints each, 5 commits, lost and late pushes, 1 crash | 696,298 | 75 | 72 |
| `pass-three` | 3 clones, 1 mint each, 5 commits, lost and late pushes, 1 crash | 557,951 | 99 | 54 |
| `pass-start` | 2 clones that start the Ledger, 1 mint each, 5 commits, lost and late pushes, 1 crash | 39,213 | 6 | 7 |
| `pass-drafts` | 2 clones, 1 mint each, 2 drafts that both clones validate, 5 commits, lost and late pushes, 1 crash | 1,732,108 | 152 | 153 |
| `pass-reset` | 2 clones, 2 mints each, 4 commits, 2 resets, lost and late pushes | 310,258 | 25 | 12 |
| `pass-reset-longer` | 2 clones, 2 mints each, 5 commits, 1 reset, lost and late pushes | 1,779,862 | 114 | 102 |
| `pass-rewind` | 2 clones, 2 mints each, 5 commits, 1 rewind, 1 crash, 1 reset, documents landing | 2,846,760 | 208 | 188 |
| `pass-delete` | 3 clones, 1 mint each, 5 commits, 1 deletion, the Ledger put back, 1 reset | 2,260,460 | 225 | 177 |
| `pass-landed-repair` | 2 clones, 2 mints each, 5 commits, 1 rewind, documents landing, every read-back compared (section 4.2) | 597,535 | 51 | 45 |

Three or four runs shared four cores, so the seconds are high. The longest took 225 s.

The promises, as the module names them:

| Promise | What it says | Passes in |
|---|---|---|
| `Once` | a number is granted to one holder, reported or not | mint, three, start, drafts, both resets |
| `Told` | the same, for the grants that were reported | those, and delete |
| `Reported` | a mint that reports success was in the remote's Ledger | all |
| `Kept` | it still is | mint, three, start, drafts, both resets |
| `DraftOnce` | a draft gets one number, whichever clone validates it | mint, three, start, drafts, both resets, delete; only drafts holds any draft |
| `TrueLoss` | a mint that is told it lost was not in the Ledger at that moment | mint, three, start, drafts, both resets, delete |
| `Exact` | the ref moves by a push only from the commit that push was built on | all |
| `Seen` | a clone never grants a number it saw granted to another holder | all |
| `Landed` | a mint never grants a number that the Default branch it read shows on another document | all; only rewind and landed-repair let documents land |

`pass-delete` holds only under two assumptions that no record states: the clone that puts the Ledger back holds its
newest head, and the push that starts a Ledger does not arrive late. Sections 4.1 and 4.3 show what happens without
them. `Once` is not checked there: a grant that landed just before the deletion, and was never reported, is lost, and
its number is granted again. Nobody was told the first one.

### One rule dropped at a time

Each file drops one rule and ends in the violation named, in both releases. The control is the same file with
`Broken = "none"`: each one passes, in both releases, so the dropped rule alone breaks the promise.

| File | The rule dropped | Where it is stated | Promise broken |
|---|---|---|---|
| `broken-force` | a push lands only on the head it names | ADR-2.2 | `Once` |
| `broken-plain-push` | the push names its commit exactly, not only a fast-forward | ADR-2.2 | `Exact` |
| `broken-no-read-back` | the read-back decides, never the push | ADR-2.2 | `Reported` |
| `broken-identity-only` | a descendant of the commit is a win too | ADR-2.2 | `TrueLoss` |
| `broken-no-nonce` | each grant is a new object | ADR-2.2 | `Once` |
| `broken-late-request` | a commit serves only the requests that waited when it was built | RUL-19 | `Reported` |
| `broken-mark-not-checked` | a head that does not descend from the mark is refused | ADR-2.2 | `Seen` |
| `broken-mark-lost` | the mark survives a crash | no record says when it is written | `Seen` |
| `broken-first-behind-mark` | no first push on a view behind the mark | ADR-2.2 | `Seen` |
| `broken-landed-not-read` | no number below one that landed above the counter | ADR-2.2 | `Landed` |
| `broken-map-not-read` | a draft in the `map` keeps its number | ADR-2.2 | `DraftOnce` |
| `broken-draft-ids-meet` | two drafts have two Provisional ids (an assumption) | ADR-2.4 | `Once` |
| `broken-reset-frees` | a reset counts from the greatest number ever recorded | ADR-13.2 | `Once` |
| `broken-reset-by-force` | a reset loses to a mint that landed first | ADR-13.3 | `Once` |
| `broken-reset-forgets` | a reset joins the clone's last-seen head | ADR-13.2 | `Seen` |
| `broken-no-word` | no Ledger starts without a person's word | ADR-2.2 | `Told` |

A plain push in place of the exact one broke `Exact` alone. With one rewind, two mints per clone and documents landing,
`Seen`, `Reported` and `Landed` still held (1.8.0, 98,048 distinct states). The reasons ADR-2.2 gives for the exact push
are a purge, a clear and a fork, which the model leaves out, so the model does not show that a number depends on it.

## 4. Verified: the traces where a promise fails with every rule kept

`a` and `b` are clones. The Ledger starts empty at commit 1, but for 4.3. TLC prints the report of `a` just after the
rewind or the deletion. I write it before, where it reads better: neither step changes what the other does.

### 4.1. A clone that is behind puts the Ledger back (`trace-stale-put-back.cfg`): stated in no record

The Ledger is deleted. The first person to meet the refusal is in a clone that had not fetched for a while. They run the
push that the refusal names, and the Ledger comes back without its last grants. That clone then gives them again.

1. `a` and `b` fetch commit 1. Both marks are at 1.
2. `a` pushes commit 2, which grants number 1, reads it back and reports it. The mark of `a` is at 2.
3. The ref is deleted on the remote.
4. `b` meets `E-ALLOC-REGRESSION` and runs its `next:`, a push of its own last-seen head. The ref is at commit 1.
5. `b` mints on commit 1, lands commit 3, and reports number 1 for another document.

**Reproduced with the real `tessr`** (this repository's source at `eac7a81`, a throwaway repository, a local bare
remote). The lines are cut to what matters:

```
a$ tessr mint adr "From a"
ADR-1   docs/adr/ADR-1.md
$ git -C r.git update-ref -d refs/tessera/alloc/adr
b$ tessr mint adr "From b"
error[E-ALLOC-REGRESSION] … expected 766ed496… or a descendant, found no ref.
  next: restore it with: git push origin 766ed496…:refs/tessera/alloc/adr
b$ git push origin 766ed496…:refs/tessera/alloc/adr
 * [new reference]
b$ tessr mint adr "From b"
ADR-1   docs/adr/ADR-1.md
```

A reset planned in the clone that is behind repeats the number in the same way: I ran the same file with the put-back
removed from a copy of the module and one reset allowed, and 1.8.0 found it. In practice a reset's plan prints that same
push when the remote holds no Ledger, so it is one hazard, not two.

ADR-2.2 says that this `next:` "never names a push that can drop a grant". That is true of the ref the push meets, which
is absent. It is not true of the grants made since that clone's last fetch. ADR-2.4 says that a rewound Ledger can
repeat a number, and does not say that the repair can be what rewinds it. UG-17.5 tells the reader to do what `next:`
says. On `contract/ledger-trust-2` the push is still named, after a condition about forks.

### 4.2. A lost number lands between a fetch and a push (`trace-landed-between.cfg`): stated in no record

1. `a` grants number 1 in commit 2 and reports it.
2. The remote's Ledger is restored to commit 1.
3. `b`, which never saw commit 2, fetches. The Default branch shows no number yet, so nothing is refused.
4. The document of `a` lands on the Default branch as number 1.
5. `b` pushes commit 3, granting number 1. Its read-back brings the Default branch, which now shows number 1 on
   another document. `b` reports success.

ADR-2.2 compares the read-back only for "a mint that pushes first". `pass-landed-repair.cfg` applies the same
comparison to every mint, and the promise then holds in the same bounds.

### 4.3. The push that starts a Ledger arrives late (`trace-late-start.cfg`): stated in no record

1. No Ledger exists. In `a` and in `b`, the owner answers `y`, truthfully. Both push the same first commit.
2. The push of `a` lands. `a` grants number 1 and reports it. The push of `b` is still on its way.
3. The ref is deleted.
4. The push of `b` arrives. It expects no ref and finds none, so it lands.
5. `b` grants number 1 again and reports it.

This needs a deletion within the seconds that a push takes. It is unlikely, and I list it because the answer given at
the question is the only guard.

### 4.4. The Ledger is restored from an older copy (`trace-rewind.cfg`, `trace-kept.cfg`): stated in ADR-2.4

1. `a` grants number 1 in commit 2 and reports it.
2. The remote is restored to commit 1. The reported grant is no longer in the Ledger, which `trace-kept.cfg` shows.
3. `b`, which never saw commit 2, fetches commit 1, grants number 1 and reports it.

### 4.5. The older copy takes the Default branch back too (`trace-whole-copy.cfg`): stated in ADR-2.4 in general terms

As 4.4, but the document of `a` had landed, and the restored copy predates that too. The landed-number guard reads the
Default branch and finds nothing. ADR-2.4 covers a lost number that "left nothing on the Default branch"; it does not
say that restoring a whole backup causes this for documents that had landed.

`trace-reach.cfg` is no fault: it shows that two clones do both get numbers, so the passing runs are not empty. TLC's
coverage of three configurations, with 1.8.0, shows every step of the module taken at least once, except `Assume`, which
exists only for `broken-no-read-back`.

## 5. The assumptions that no record states

Every assumption stands in the head of the module beside its record. I found no record for these:

1. **Who puts a lost Ledger back holds its newest head.** Section 4.1 is what happens otherwise.
2. **The word that starts a Ledger is still true when its push arrives.** Section 4.3.
3. **The remote may take a push after the read-back that looked for it.** ADR-2.2 says that the exit status never
   decides, not that a push judged lost can land later. The model allows it, and no promise breaks on a remote that only
   moves forward: the late commit is refused, or its number is a gap.
4. **The High-water mark is on the disk before the mint answers.** ADR-2.2 says that a clone keeps it, and AC-194 that
   such files are written with `fsync`. Neither gives the order.
5. **The commit of a reset carries the `map` of every history it joins.** ADR-2.2 says that every later commit carries
   the file. Neither ADR-13.2 nor UGD-18.4, which lists what a reset writes, names it.

One simplification is weaker than the design: the model reads the Ledger and the Default branch at one moment, while
ADR-2.2 allows one ref to be read a moment before the other.

## 6. Inferred, not verified

- On `contract/ledger-trust-2`, 4.1 should be refused once the document of `a` has landed, by the landed-number guard.
  Before it lands, nothing refuses it. That branch's guard is not built, so I could not run it.
- Two repairs for 4.1, neither modelled: the refusal could say that every clone must be asked for its last-seen head
  first; or it could print that head's counter, so that two people can compare.
- 4.2 was not reproduced with `tessr`, for the same reason: the guard it slips past is not built.

## 7. What was not covered

- **Bounds.** Three clones at most, two mints per clone, two drafts, five Ledger commits, two resets, and one crash,
  rewind or deletion per history. A rewind and a deletion never meet in one run. A fault that needs more is not seen.
- **That a mint ends.** The retry budget and the eight attempts of RUL-201, the winner's wait of RUL-19, and starvation.
  A mint here may give up at any moment.
- **Left out of the model:** Local mode and its publication, a purge and its floor, a clear and its witness, the
  Horizon, retirement and restore, several registries in one push, the names of the Global registry, adoption of files
  that state a number, numbers written by hand, forks and mirror copies, the reset ref beside the Ledger ref, and older
  builds of `tessr`.
- **A mint that pushes first** may do so at any time in the model. The design allows it only where its clone wrote the
  last two commits, so the model tries more orders than the design does.
- **The code**, but for the one trial of 4.1.
