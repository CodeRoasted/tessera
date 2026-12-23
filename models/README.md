# Models

Each folder holds a small machine that describes one method of Tessera, and the `.cfg` files that TLC runs it with. TLC
tries every order of steps within the limits of a `.cfg` file, and prints the steps that break a promise.

| Folder | The question |
|---|---|
| `kept-answer` | Is an answer that the engine kept still true? |
| `number-grants` | Can one number be given to two documents, with one remote? Words, marks, landings, resets, purges |
| `number-drafts` | Which document is a number for? Provisional ids, titles, places, relinks |
| `number-homes` | Who gives the numbers when there is more than one place to ask? Local mode, forks, copies |

The three `number-*` models describe ADR-2, ADR-13 and ADR-34 as the branch `contract/ledger-trust-2` states them. The
first page of each module says what it promises, what it takes for granted and what it leaves out.

## Run them

Take Java, and `tla2tools.jar` from the release v1.7.4 of tlaplus/tlaplus on GitHub. Then, in this folder:

```
python3 run.py --jar <path>/tla2tools.jar
```

It runs the three `number-*` folders, prints one row for each run, and exits 1 when a run does not end as the first line
of its file says. `--only pass-` runs the files whose name holds that text, and `--show` prints the steps TLC found. One
run takes ten minutes at most.

## What each kind of file means

| File | What it is |
|---|---|
| `pass-*` | Every rule is kept, and each promise named on its `INVARIANTS` line must hold |
| `broken-*` | One rule is taken away, and the promise named breaks. The script also runs it with the rule kept, and that run passes |
| `spare-*` | One rule is taken away, and the promises hold all the same: another rule covers them |
| `trace-*` | Every rule is kept, and the promise breaks: a limit of the design. A `trace-reach*` is no fault: it shows that a passing run is not empty |

## The limits that a trace shows

| File | The accident | Stated in |
|---|---|---|
| `number-grants/trace-kept`, `trace-rewind` | the Ledger is restored from an older copy | ADR-2.4 |
| `number-grants/trace-whole-copy` | that copy takes the Default branch back too | ADR-2.4 |
| `number-grants/trace-stale-put-back` | a clone that was behind runs the printed push | ADR-2.4 |
| `number-grants/trace-wrong-start`, `trace-wrong-put-back` | a wrong word | ADR-2.4 |
| `number-grants/trace-late-start`, `trace-late-put-back` | a word that was true when it was given | ADR-2.4 |
| `number-grants/trace-late-reset` | the same, for the reset of a deleted Ledger | **no record** names a reset |
| `number-grants/trace-older-tessr` | one clone runs an older `tessr` | ADR-2.4 |
| `number-grants/trace-rebuilt-marks` | the file of the marks is rebuilt | ADR-2.4, ADR-34.2.7 |
| `number-grants/trace-draft-again` | a draft's number lands in a file numbered by hand | ADR-2.2, as a rule |
| `number-grants/trace-low-reset` | a deleted Ledger is reset with a number that is too low | **no record** |
| `number-grants/trace-floor-in-flight`, `trace-floor-unread` | a Ledger is purged and put back while a mint is under way, or before a clone that did not fetch since pushes first | **no record** |
| `number-grants/trace-joined-reset` | a reset joins two histories while a mint of each waits for its read-back | **no record** |
| `number-drafts/trace-one-title`, `trace-one-place` | two drafts share an id, and a title or a place | ADR-2.4 |
| `number-drafts/trace-one-path` | one path is adopted on two branches | ADR-2.4 |
| `number-drafts/trace-wrong-relink`, `trace-relink-one-title` | a relink is given to another document | ADR-2.4 |
| `number-drafts/trace-branch-behind` | a branch lacks the title that was validated | ADR-2.2, in general words |
| `number-drafts/trace-unread-title` | no commit states a grant's title | **no record** |
| `number-drafts/trace-cited-draft` | a Citation of a draft that is on another branch | **no record** |
| `number-homes/trace-local-clones`, `trace-switched` | several clones are in Local mode | ADR-2.4 |
| `number-homes/trace-mirror`, `trace-fork-word` | a copy or a fork grants numbers | ADR-2.4 |
| `number-homes/trace-floor-stays` | a floor is not published with the ledgers | **no record** |
| `number-homes/trace-published-again` | a clone publishes a second time, unasked, after the remote's Ledger was deleted | **no record** |

`number-grants/pass-floor-read`, `number-grants/pass-joined-reset` and `number-homes/pass-floor-published` each try a rule
that closes one of these traces. No record holds those rules.

## The model of a Ledger's end

The branch `epic/proof--model-numbers` holds a model named `NumberEndings`: how a purge and a clear are pressed, their
lines, the witness and the Horizon. `number-grants` does not repeat it. Here an ending is one step that leaves one
counter, which is enough to check the rule that a grant counts from the greatest counter on record.
