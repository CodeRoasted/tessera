# ADR-24 — Writing rules: what each Registry's entries say

## 1. Context

Each Registry of this repository holds one kind of text, and no rule said which. The User guide filled with the
history of how its behaviours were built: dated measurements, commit ids, accounts of who decided what and why. A
user who opens the guide to do a task reads the history of the code instead (RUL-151).

## 2. Decision

The writing rules are stated once, here, in this section (ruled, RUL-151). An agent that writes or rewrites an
Entry of this repository reads them here: `tessr brief ADR-24.2`. They cover the entries of this repository's
registries, and they sit beside the house wording rule (ADR-23.2.5.1), which says where a declared name takes its
capital. Each Registry's entries do one job, and the job decides what text they hold: reference, a decision, or
history.

### 2.1. Reference and history

- **Reference** states what the current build does and what a reader can do with it: a behaviour, a limit, a
  default, a format, an error code, an option. It is rewritten when the behaviour changes.
- **History** states what happened: a measurement at a commit, a date, a commit id, who decided what, why one
  design was chosen over another, how a behaviour came to be, what an earlier build did. It was true at a
  coordinate, and stays true of that coordinate.
- **How a writer tells them apart.**
  - **The change test.** Imagine the behaviour changes tomorrow. A reference sentence becomes false and is
    rewritten. A history sentence stays true as written, since it is about a past coordinate. "The engine stops
    after 10 minutes idle, by default" becomes false when the default changes: reference. "Measured 1.4 s on
    2026-11-05" stays true forever: history, and it goes to a measurement.
  - **The marks of history.** Any of these makes a sentence history: a date; a commit id or a branch name;
    "measured on", "at commit", "landed", "was built", "became", "we decided", "no longer"; "now" set against an
    earlier build; a person or a role as the actor (the Founder, a reviewer); a number that depends on the machine or
    the tree rather than on the code, such as a timing or a count of files or matches.
  - **A number the build guarantees is reference**: a timeout, a cap, a byte bound, a default, an exit code.
  - **An example's output is reference**, whatever it prints: a commit id or a date in a command's output, such as
    its Coordinate stamp, is the format the reader will see, not history.
  - **A reason is reference when it tells the reader what they will meet**: "so the next command starts it
    again". A reason that says why this design beat another is a decision: it lives in its ADR, and the guide
    cites that section.
- **Build state is neither, and no prose states it** (RUL-198). Whether something is built is computed from the tests
  that cite its criterion, and the one word written is `postponed`, on a criterion. ADR-1.2 says what such a test proves
  and what holds until the migration ends. No new text says `built on <date>`. One that a decision record already holds
  leaves when its section is next rewritten (section 2.3).

### 2.2. The User guide: reference, and no history

This rule is hard: every chapter is rewritten to it (section 2.6).

- **For the user**: tight and task-first. An example is short: a command and the lines of its output the reader
  needs, never a transcript.
- **A chapter opens with the experience, then the reference, and closes with what stands behind it** (RUL-151):
  1. **What the user gets**: a short, concrete example, such as a document before and after;
  2. **A short numbered walkthrough of the task**, step by step;
  3. **The reference**: the exact formats, tables and settings a user or an integrator needs;
  4. **The closing sections**: the acceptance criteria, then the decisions (below).

  A reader understands what the tool does for them before they meet how it is built. Within the reference, a section
  still leads with what it lets the reader do and how.
- **A section's title says what the reader finds there**: "What each gesture does", not "Requests". A section may be
  renumbered, emptied or split, and the restructure lands with its `tessr fix renumber`: the moves it writes into the
  tree tell every Citation of a moved section where it went, on every branch that merges the change (RUL-153,
  UG-8.4). A retitle lands in a commit of its
  own, with the section's body unchanged, so that every Citation of it follows the new title (UG-8.4, rule R3); a
  retitle and a body edit in one commit break those citations with `E-CITE-IDENTITY` until they are confirmed.
- **Plain sentences** (RUL-151). One idea per sentence. A list or a table replaces a chain of colons, semicolons
  and appositions. A term the house wording capitalises keeps its capital (ADR-23.2.5.1).
- **No glossary in a chapter** (RUL-151). A declared name is a Citation: hovering it, or `tessr brief`, defines it.
- **The guide speaks to the reader about the reader's repository.** Where it means Tessera's own source repository,
  as an example or as the place something is built from, it says "Tessera's source repository" every time, never
  "this repository". The guide lives inside that repository, so "this repository" reads as the reader's and misleads
  them.
- **Only the user's and the integrator's side** (RUL-151): how to use the tool, and how it behaves from where they
  stand, including what an editor-plugin author needs, such as the token legend and the requests. How tessr does it,
  the mechanism, is not in the guide:
  - a sentence that states a guarantee becomes an acceptance criterion, which a test proves;
  - a sentence that states a reason goes to the ADR that decides it;
  - knowledge that fits nowhere else and is not plain from the code goes in the code, as a comment at the site
    where it is needed, as close to it as possible;
  - the rest is dropped, since the code is the authority on how it works.

  A doctrine for code comments and for linking code to the documents is not designed for Tessera yet; a closed set
  of comment forms whose citations are checked is its end direction. Until it is, such a comment is plain and short, at its site.
- **The exact reference material stays, in full**: help texts, error tables, output formats, option lists,
  configuration keys and their defaults, the token legend. A user looks it up, and a test may read it: the fixed help texts of
  UG-19.4 are read from their code blocks by `tests/doors/test_cli_help.py`, so the guide and the tool cannot
  drift. Tight applies to the prose around it, never to this material.
- **No traceability inline** (RUL-151). A chapter's prose cites no ADR, AC or RUL. A reference to another chapter of
  the guide stays inline where the reader needs it. The chapter's closing sections list the rest:
  - **"Acceptance criteria"**, the criteria whose referencing home the chapter is (ADR-17), one list item each;
  - **"Decisions"**, the chapter's last section: a table with one row per section that has any, in section order, its
    columns the section (number and title) and its decisions (ADR sections and rulings), each an address alone, which
    hovering titles. A section with none has no row.

  A chapter whose criteria section stands before other sections may move it after them, with its `tessr fix renumber`;
  "Decisions" is the last section. The guide cites no measurement, audit, baseline or design note: they are the
  private half's records, which cite the public half and are never cited by it (ADR-33.2.10).
- **No history.** No date, no commit id, no branch, no "measured on", no measured number, no "we decided
  because", no account of how a behaviour came to be or of what an earlier build did, no work that is planned
  rather than built.
- **Nothing is lost.** A fact leaves the guide only once it lives in a measurement, a decision record, a ruling or
  a criterion. The guide lists a criterion, a decision record or a ruling in its closing sections, on the row of the
  section where the fact stood; a measurement is the private half's, and the guide lists none.
  Mechanism prose is no such fact: it needs no home.

  | What the sentence holds | Where it lives |
  |---|---|
  | A number measured at a coordinate: a timing, a count over a tree, a rate | A MEAS Entry of the private half, new or existing |
  | Why a design was chosen, and what it was chosen over | The ADR that decides it |
  | The Founder's own words, and what was put to him | The RUL that records them, in the private half alone (RUL-190) |
  | A guarantee of how the tool behaves | An AC, which a test proves |
  | Knowledge of the mechanism that fits nowhere else and is not plain from the code | A comment in the code, at its site |
  | How tessr does it, with no guarantee or reason in it | Nowhere: the code is the authority |
  | Only provenance: the commit that built or changed a behaviour, the day it landed | git's own history; it leaves with no new home and no Citation |

### 2.3. Decision records: the decision as state

This rule is soft until design notes, a Temporary registry of decisions in flight, and a graduation from them to
an ADR exist. Until then a decision record is the only home of its decision's history, and purging it would lose
that knowledge. Whether the rule becomes hard is ruled when they exist.

- **A decision states what is decided and why, as state**, in the present tense: "the engine exits after an idle
  period, so an idle clone holds no process". It never tells the order in which the decision was reached.
- **History is kept to the bare minimum.** The Context states the problem as it stands. A number the decision
  rests on stands with its coordinate: its date, and the machine where the number depends on it. A public decision
  record cites no measurement, audit or baseline, and names no commit id, since the public repository carries none
  of this repository's history (ADR-33.2.10). A ruling is cited by its id: no public file quotes or retells the
  Founder (RUL-190).
- **No batch purges the decision records.** A writer who adds to an ADR, or rewrites one of its sections, writes
  that text to this rule.

### 2.4. History by nature: measurements and rulings

- **A measurement is history**: what was measured, how, at which coordinate (commit, machine, date), the numbers,
  and what they mean. Prose is expected.
- **A ruling is history**: its date, its decision and what it informs. The Founder's own words, verbatim, and
  what was put to him are kept in the private half alone, and no public file quotes or retells him (RUL-190).
  Prose is expected.
- **An audit and a baseline are history too**: an audit's findings and a baseline's comparison hold at their
  coordinate.
- **Each is kept short, as hygiene**: one statement per fact, and what another Entry already holds is cited, never
  retold.

### 2.5. The other registries

- **A criterion is a testable clause**, standing alone and citing no Address of any other Registry except the
  names of the Global registry and other criteria (ADR-17). A clause states a property in the present tense. History has no
  place in one, since no test can prove it.
- **A task states work**: what is to be done and when it is done, in the fields of its Entry shape (ADR-21). It is
  kept short, as hygiene.
- **A design note is an open design**: a problem, its alternatives, the strategy behind them and the questions still
  open. It may hold history and leave a question unanswered. It states nothing as decided: what the Founder decides
  leaves it for a decision record, what is planned leaves it for tasks.
- **A Lexicon row's Meaning is reference**: what the name means, never how it came to be declared, renamed or
  retired. That history is the Ledger's.
- **A case is a signpost**: an Entry of the User cases says what a reader in a situation can do, and where the
  detail is. It holds none of the detail. Its shape, which a test proves, is ADR-32.2.5; a person judges the
  rest:
  - **The question is the reader's.** It is written as they would ask it before they know Tessera's words. A
    declared name stands in a question only where the reader has met it on their screen. A question nobody would
    ask in those words is dropped, and two questions with one answer are one section.
  - **The answer says what Tessera offers**: the possibilities, in the order to try them, and what each costs the
    reader, such as "the number stays spent". It opens with the answer itself: what to do, or "No".
  - **No mechanism.** How `tessr` does it, a file's format, the name of a ref, the list of a command's options,
    what a plan prints: each is the guide's or the manual's, and the answer points there.
  - **No output.** Nothing `tessr` prints is quoted, save an error code or the few words of a message by which a
    reader recognises their situation.
  - **Nothing unbuilt.** A case is reference (section 2.1): it states what the current build does, and is rewritten
    when the behaviour changes. It names no command and no behaviour that the build does not carry, and writes no
    "soon" and no "not yet". Where the build offers nothing, the answer says so first, then what remains.
  - **Every answer points**, and to the place that holds what the answer left out, never to a neighbouring topic.
    A sentence that restates the place it points to is cut.
  - **No traceability, no history.** A case ships, so it writes no Address of a decision, a criterion or a ruling
    (ADR-32.2.1), and it holds no date, no commit and no account of how a behaviour came to be.

### 2.6. Applying the rule

- **A tool applies a part of the rule that a machine decides, and a person judges meaning.** A check whose
  verdict is a fact about the text is Tessera's work like any other check: a date where the Registry's rule allows
  none, an appended amendment, `not built` outside a code span. Whether a sentence is reference or history is a
  judgement of meaning: a date, a commit id or the word "measured" also appear in reference, in an example's output
  or a format, and only a reader tells which a sentence is. A tool never rewrites prose on its own judgement.
- **New text is written to the rule from the start.**
- **The User guide is rewritten chapter by chapter.** UG-5.1 is the trial chapter, and the Founder reviews it in full. The
  other chapters follow in batches, and he reviews each batch from a sample.
- **Each rewrite is proved before it lands:**
  - every sentence it removes is listed with its home: an address, which the guide lists in its closing sections;
    git, for provenance alone; or none, for mechanism prose;
  - a fact with no home gets one first: the MEAS, ADR section or RUL that holds it lands before the rewrite or in
    the same commit;
  - the exact reference material is unchanged by the rewrite, and the tests that read it pass;
  - `tessr check --tree staged` exits 0.

## 3. Why

- **A user guide is read to do a task.** History costs every reader and serves none, and a dated number in a
  guide reads as a promise about the current build that is false once the code moves on.
- **One home per fact, cited**: a measurement, a decision and a ruling each have their Registry, and a Citation
  keeps them one hop from the guide, so `tessr brief` reaches them both ways and nothing is lost.
- **Exact reference stays in the guide** because a user looks it up there, and because a test that reads it ties
  the guide to the tool.
- **A decision record keeps a little history** because, until design notes exist, it has nowhere else to go.
- **A tool applies what a machine decides** because a check runs on every change and misses no case it decides,
  and deciding such a check is what Tessera does. A judgement of meaning stays with a reader, since a tool that
  guessed it would refuse true text.
- **One place for every rule**, cited by Address, is what a skill can point an agent to, as the house wording
  rule is (ADR-23.2.5.1).

## 4. Consequences

- **The User guide gets shorter**, and a number that only the guide held gains a MEAS Entry.
- **A decision record's section** is written as state the next time it is rewritten, not in a batch.
- **When design notes and graduation exist**, section 2.3 is ruled again.

## 5. Alternatives rejected

- **Moving the exact reference material to the acceptance criteria**, leaving the guide as task prose. A user
  would read criteria to learn an error code, and the tests' source of the help texts would move with it.
- **Purging the decision records of history now.** With no Registry for decisions in flight, their history would
  be lost.
- **Stating the whole rule in ADR-21, the Entry shape.** An Entry shape is a declared contract that `check`
  applies, and most of this rule is a judgement of meaning. Stated there whole, it would read as checked.
- **A check that judges whether a sentence is history.** A commit id or a dated number is reference in an
  example's output and history in a sentence about a build, and only a reader tells which (section 2.6).
- **Citing the decisions and criteria inline, at each behaviour.** A chain of addresses interrupts the sentence the
  user reads, and serves the maintainer, who finds them in the closing sections.
- **A glossary in each chapter.** It would restate the Lexicon, which hovering a declared name already reads.
- **Stating the rule only in a skill.** A skill is not an Entry: it has no Address, and no Citation reaches it.
- **A technical specification Registry kept one to one with the User guide**, for the mechanism. It would hold two
  descriptions of one behaviour, kept in step by hand, with nothing testing the second. Mechanism knowledge that
  fits nowhere else goes in a comment at its site in the code (section 2.2).

## 6. Acceptance criteria

None. A person judges the meaning this rule asks about (section 2.6), and a check that applies a part a machine
decides carries its own criteria.
