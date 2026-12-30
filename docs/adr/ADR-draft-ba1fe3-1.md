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
   contract is checked on every input up to a stated size, by enumeration or by a CrossHair run that ends confirmed. A
   CrossHair run that ends with no counterexample is a search, as a random draw is, and closes no criterion.
3. **The histories come from the model.** Where the rule has a TLA+ model, the core is run on every step of the model's
   state graph, at bounds that the model states, on a store in memory.
4. **A test of a whole command stays for what is assumed**: what git, the disk and the system do, and that the command
   calls the core.

Each guarantee says what is checked, up to which size, and what is assumed. An enumeration says nothing of a larger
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
| `pure`, `deterministic`, `thread_safe` | a mark, with its check (section 2.6) | a mark, with no cost |
| `has`, `raises`, `safe` | not used | not used |
| the linter of deal | on, in CI | absent |

- **A contract that stays on starts no process and reads no file**, and takes about the time of its own function. Those
  of a Ledger's texts read the whole text back, once for each commit written: what is recorded there is for good.
- **An effect is never judged at run time.** A wrong claim would fail a command that is right. deal's own `pure` turns a
  lack of memory into a violation, and its audit hook stays until the process ends.

### 2.4. What a violation does

A violation is a defect of Tessera. It is never the user's error.

- **In the engine** it is refused `E-ENGINE-INTERNAL`, exit 2, as any other defect. The sentence of the contract is in
  what `found` says. A commit of a Ledger is judged before it is pushed.
- **In a command** it is refused the same way, and no Python traceback is printed. Where the engine had answered, the
  refusal says that the act was done and names each number given, so nobody runs a mint twice (ADR-3).
- **The Prompt hint gives no hint and exits 0**, as for each of its failures.

### 2.5. Where a contract lives, and what it replaces

- **It stands on the function that decides**, never on each caller. A caller that can skip that function is a missing
  door, and the door comes first.
- **A sentence of a docstring moves into a contract when it relates one call's arguments to its result**, and a program
  can judge it. The docstring keeps one sentence, what the function is for. A reason or a limit of git stays prose.
- **A contract may hold one side of its rule**, the one whose breach is for good. Those of `following`, `Held.passed` and
  `stops` stop a number given wrongly. They let the first skip a number, the second name none, and the third refuse too
  much. The enumeration holds the other side of the first two. For `stops`, ADR-2.2 says what is refused, and holds it.
- **A contract says more than its own code.** It is written from the rule. One that copies the function's expression is
  not written.
- **Each contract is seen to fail**, on a fault planted for it.
- **A test retires when the enumeration fails on each fault that this test catches**, planted to show it.
- **A criterion that a contract holds keeps one sentence**, what a user can rely on. Its cases leave with their tests.

### 2.6. The marks, each with its check

`pure` is written as deal writes it, so its linter reads it. `deterministic` and `thread_safe` stand in
`foundation/properties.py`. A mark whose function has no check fails the suite.

| Mark | It says | Its check | What the check leaves out |
|---|---|---|---|
| `pure` | it opens no file, lists no folder, starts no program, opens no socket and prints nothing | the linter, and Python's audit events on each enumerated input | a read of the clock, of the environment, or of a file's state by `os.stat` |
| `deterministic` | the same arguments give the same bytes | each enumerated input, asked twice, in two processes that differ by hash seed, time zone, locale and folder | another hash seed |
| `thread_safe` | calls at once give what some order of them gives | every schedule of two calls, one bytecode at a time, with at most one switch away from a call that could go on | three calls, more switches, and what runs inside C code |

### 2.7. The first scope

This record holds the functions of the table, whose bounds are in its criterion. The rules of a guarantee are decided in
the guarantee's own record, with its types, its doors, its model and their criteria.

| Guarantee | Here | In its own record |
|---|---|---|
| A number belongs to one document, for ever | the texts of a Ledger; `following`, `Held.passed`, `Places.taken` | who is given a number, and the door that grants it (ADR-2.2) |
| A citation keeps its meaning, or is questioned | nothing | what `follow` returns (ADR-6.2) |
| What could not be read is never taken for absent | nothing | the type of a thing not read (ADR-29.2.5, ADR-22.2.5) |
| A printed line never makes the state worse | the words of a line: `operand`, `quoted`, `visible` | a later record: one door for a command to type, and what each verb does to a repository |

What the words assume is that `sh` and `bash` read a line as the user's shell does. The remote's exchange of a ref, and a
Ledger commit that a person writes by hand, stay with ADR-2.2.

### 2.8. The linter in CI

deal's linter runs on each pull request with every rule on: it judges marked functions alone, so an old file owes
nothing. It comes from our fork's release, pinned by its hash.

## 3. Why

- **Why a copy.** An index of packages refuses one that depends on a git address, and deal's own release lets a
  violation pass: on four threads, 76,120 of 80,000. The engine's build is the digest of the package, so a dependency
  outside it could change under a running engine.
- **Why contracts stay on for a user.** A number given wrongly is given for good, so a stopped command is the smaller
  harm. Most contracts cost 0.4 microseconds a call. Those of a Ledger's texts cost 2 ms a commit at 1,000 rows and
  20 ms at 10,000, where a mint takes over a second. A whole `tessr check` of this repository spends 38 ms in contracts,
  of about two minutes on a loaded machine. Each command pays 5 ms of processor time at its start, and 0.6 MB.
- **Why enumeration first.** CrossHair confirmed none of the functions tried in 30 s each.
- **Why the type comes first.** A contract on `build_child` refused a lost row. Taking the changed rows alone needs no
  contract, and no caller changed.
- **What breaks if this is wrong.** A contract that is wrong turns a right command into `E-ENGINE-INTERNAL`. One did so
  on trial: `pure`, on a function that reads files through an iterator. Hence section 2.3.

## 4. Consequences

- 2,568 lines of deal are read by an audit of the package, and the licence of the package names MIT. The scans of the
  source that refuse `repr` and `os.environ` list the copy.
- ADR-19.2 lists `deal` in `foundation`, and `properties` once the marks stand there.
- A bound is part of a criterion. Whoever raises it changes the criterion.

## 5. Alternatives rejected

- **icontract.** Its contracts are values alone: it has no word for an effect.
- **deal as a dependency, with a layer of ours.** The switch that all threads share is inside deal. The layer would
  replace deal's own functions as it is imported, in the user's process.
- **Contracts in the tests alone.** The release would give the wrong number in silence.
- **Contracts that a user can turn off.** No user can judge which one is safe to lose.
- **Random draws as the check.** They found nothing in 3,000 draws of `stops`, whose contract then said too little.

## 6. Acceptance criteria

- AC-draft-ba1fe3-2 — The package holds a copy of deal, equal to its fork's
- AC-draft-ba1fe3-3 — A contract that breaks is refused as a defect, and no number is given past it
- AC-draft-ba1fe3-4 — The pure core holds on every input up to a stated size
- AC-draft-ba1fe3-5 — A mark stands with its check
