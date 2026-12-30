# ADR-draft-ba1fe3-1 — Contracts in the code: a type or one door first, then a pure core held on every input up to a stated size

## 1. Context

Most of what Tessera promises is held by tests that run a whole command on one history. Such a test shows that one
history is right. The next defect is in a history that nobody wrote.

One example, in `LandedNumbers.stops`, the function that says whether a number may be given. Someone wrote `DOC-5` by
hand, it landed, and it was removed. `DOC-7` landed after it. Adopting another file that stated 5 was refused. Adopting
that file and the one of `DOC-7` together passed, and `DOC-5` then belonged to another document. The 45 tests of
`test_ledger_landed.py` run whole commands, and none met it. All 500,000 small inputs of the function took 4 s, and the
wrong ones were among them.

Python has a library for design by contract, deal: a statement beside a function that says what it needs and what it
gives. This record decides how it enters the package, and where a contract is the wrong tool.

## 2. Decision

### 2.1. How a guarantee is given

A guarantee takes the first of these that can hold it. The next one covers only what is left.

1. **A type or one door makes the wrong state impossible to write.** No contract then repeats it.
2. **A pure core holds the rule, with a contract.** It takes values and returns values: no git, no disk, no clock. Its
   contract is judged on every input up to a stated size, by enumeration. A search that found nothing, by CrossHair or
   by random draws, proves nothing and closes no criterion.
3. **The histories come from the model.** Where the rule has a TLA+ model, the core is run on every step of the model's
   state graph, at bounds that the model states, on a store in memory.
4. **A test of a whole command stays for what is assumed**: what git, the disk and the system do, and that the command
   calls the core.

Each guarantee says what is proven, up to which size, and what is assumed. An enumeration says nothing of a larger
input, unless the function treats each part of its input apart from the others.

### 2.2. A copy of deal in the package

- **The run-time part of our fork is copied into `src/tessr/foundation/deal/`**, each file byte for byte, with its
  licence. The linter, the command line and the test helpers of deal are left out. The package still depends on nothing.
- **Its `__init__.py` is ours.** It gives back `sys.excepthook`, which deal replaces as it is imported, and keeps
  contracts on whatever `python -O` or `NO_COLOR` says.
- **A test compares the copy with the fork's release**, by the digest of each file. A change is made in the fork first.
- **Why the fork and not deal itself**: deal turns contracts off for the whole process while it judges one, so a
  violation on another thread passes. The engine serves on several threads.

### 2.3. What runs, and when

| What | In the tests | In the user's `tessr` |
|---|---|---|
| `pre`, `post`, `ensure` | on | on |
| `pure`, `deterministic`, `thread_safe` | a mark, with its proof (section 2.6) | a mark, with no cost |
| `has`, `raises`, `safe` | not used | not used |
| the linter of deal | on, in CI | absent |

- **A contract that stays on is cheap.** It costs a few microseconds a call, starts no process and reads no file. One
  that costs more is a property of the enumeration alone.
- **An effect is never judged at run time.** A wrong claim would fail a command that is right. deal's own `pure` turns a
  lack of memory into a violation, and its audit hook stays until the process ends.

### 2.4. What a violation does

A violation is a defect of Tessera. It is never the user's error.

- **In the engine** it is refused `E-ENGINE-INTERNAL`, exit 2, as any other defect. The sentence of the contract is in
  what `found` says. A commit of a Ledger is judged before it is pushed.
- **In a command, before or after the engine answers**, it is refused the same way. No Python traceback is printed.
- **The Prompt hint gives no hint and exits 0**, as for each of its failures.

### 2.5. Where a contract lives, and what it replaces

- **It stands on the function that decides**, never on each caller. A caller that can skip that function is a missing
  door, and the door comes first.
- **A sentence of a docstring moves into a contract when it relates one call's arguments to its result**, and a program
  can judge it. The docstring keeps one sentence, what the function is for. A reason or a limit of git stays prose.
- **A contract says more than its own code.** It is written from the rule. One that copies the function's expression is
  not written.
- **Each contract is seen to fail**, on a fault planted for it.
- **A test retires when the enumeration fails on each fault that this test catches.** The faults are planted to show it.
  The owner of this repository approves each list.

### 2.6. The marks, each with its proof

`pure` is written as deal writes it, so its linter reads it. `deterministic` and `thread_safe` stand in
`foundation/properties.py`. A mark whose function has no proof fails the suite.

| Mark | It says | Its proof | What the proof leaves out |
|---|---|---|---|
| `pure` | no side effect | the linter, and deal's run-time check on each enumerated input | the linter follows one call, and sees neither `os.open` nor `Path.read_bytes` |
| `deterministic` | the same arguments give the same bytes | each enumerated input, asked twice, in two processes that differ by hash seed, time zone, locale and folder | another hash seed |
| `thread_safe` | calls at once give what some order of them gives | every schedule of two calls, one bytecode at a time, with at most one switch away from a call that could go on | three calls, more switches, and what runs inside C code |

### 2.7. The first scope

| Guarantee | The type or the door | The core, and every input up to | Assumed |
|---|---|---|---|
| A number belongs to one document, for ever | `ledger.build_child` takes the rows that change and keeps the others: no caller can drop one | `LandedNumbers.stops`: 3 numbers, 2 places, counters 0 to 3. `following`, `Held.passed`: 6 numbers. `Places.taken`: 2 rows held, 2 new. The readers and writers of `entries`, `names`, `acts` and `map`: 2 lines | the remote compares and swaps a ref; no person writes a Ledger commit by hand |
| A citation keeps its meaning, or is questioned | `identity.follow` returns `Kept` or `Questioned`, never a flag beside an address | `follow`, with `_followed` and `_reformed`: 3 sections over 1 step, 2 sections over 2 | two texts are the same when their bytes are |
| What could not be read is never taken for absent | `Found`, `Absent` with its proof, `Unread` with its cause. Neither of the last two has a truth value, so `if not head` fails | the function that chooses among the three: every combination of what the clone knows | git tells a missing object from a damaged one |
| A printed line never makes the state worse | a line to type is a `Command`, made by one function for each verb that Tessera prints | the words: every text of 2 characters and every special text of 3, read back by `sh` and `bash`. Each verb: every small state of the tree, the index and a merge | nothing changes between the print and the paste |

- **The rule of the first line** is ADR-2.2's. The contract is on `stops`, and the reader of the numbers that a file
  states has its own, on `converge.stated_at`.
- **The type of the third line starts at `LedgerView`**, where a Ledger is present, absent or not fetched, then goes to
  `Git.read_objects`. A type checker judges the files listed for it. The list grows and never shrinks.
- **The fourth guarantee is the weakest.** The words of a line are proven. What a verb does to a repository is run on
  every small state, not proven, since git is not ours. A state that is larger, or that changes before the paste, is
  outside the guarantee.

### 2.8. The linter in CI

deal's linter runs on each pull request with every rule on: it judges marked functions alone, so an old file owes
nothing. It comes from our fork's release, pinned by its hash.

## 3. Why

- **Why a copy.** An index of packages refuses one that depends on a git address, and deal's own release lets a
  violation pass: on four threads, 76,120 of 80,000. The engine's build is the digest of the package, so a dependency
  outside it could change under a running engine.
- **Why contracts stay on for a user.** A number given wrongly is given for good, so a stopped command is the smaller
  harm. A contract costs 0.4 microseconds a call. A whole `tessr check` of this repository spends 38 ms in them, of
  about two minutes on a loaded machine. Each command pays 5 ms of processor time at its start, and 0.6 MB.
- **Why enumeration, and not CrossHair.** CrossHair confirmed none of the functions tried in 30 s. It stays a way to
  look for a counterexample.
- **Why the type comes first.** A contract on `build_child` refused a lost row. Taking the changed rows alone needs no
  contract, and the callers did not change.
- **What breaks if this is wrong.** A contract that is wrong turns a right command into `E-ENGINE-INTERNAL`. One did so
  on trial: `pure`, on a function that reads files through an iterator. Hence section 2.3.

## 4. Consequences

- 2,568 lines of deal are read by an audit of the package, and the licence of the package names MIT. The scans of the
  source that refuse `repr` and `os.environ` list the copy.
- ADR-19.2 names `deal`, `known` and `properties` in the row of `foundation`.
- A bound is part of a criterion. Whoever raises it changes the criterion.
- The type of a thing not read is a change of 38 places in two files for `LedgerView`, and of about 100 calls for git's
  objects. It lands in steps, one reader at a time.

## 5. Alternatives rejected

- **icontract.** Its contracts are values alone: it has no word for an effect.
- **deal as a dependency, with a layer of ours.** The switch that all threads share is inside deal. The layer would
  replace deal's own functions as it is imported, in the user's process.
- **Contracts in the tests alone.** The release would give the wrong number in silence.
- **Contracts that a user can turn off.** No user can judge which one is safe to lose.
- **Random draws as the proof.** They found nothing in 3,000 draws of `stops`, whose contract then said too little. They
  stay a way to look for a fault.

## 6. Acceptance criteria

- AC-draft-ba1fe3-2 — The package holds a copy of deal, equal to its fork's
- AC-draft-ba1fe3-3 — A contract that breaks is refused as a defect, and no number is given past it
- AC-draft-ba1fe3-4 — The pure core holds on every input up to a stated size
- AC-draft-ba1fe3-5 — A mark stands with its proof
