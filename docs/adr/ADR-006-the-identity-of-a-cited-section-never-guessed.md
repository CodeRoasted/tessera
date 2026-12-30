# ADR-6 — The identity of a cited section, never guessed

## 1. Context

An Address names a position inside a document, and authors change what a position holds:
renumbering under a declared label, rewording a heading under the default form's slugs, swapping
two sections. A Citation written last month against `ADR-3.2` must not silently start meaning
whatever `ADR-3.2` holds today. Yet most documents are edited all the time, and nobody should be
stopped for editing a section nobody cites.

## 2. Decision

- **Only cited sections are judged** (RUL-26). A section no Citation names can be renamed,
  renumbered, moved or rewritten in silence, and a body edit that keeps a cited section's title is
  silent too.
- **A Citation means the title its Address held at the commit that introduced the citing line**, found by plain blame
  (no `-M`, `-C`, `-w` or `--first-parent`, ignored revisions cleared, the diff algorithm fixed on the command line).
  Git blames in the object view (ADR-29.2.5), text not yet committed included, where no setting and no replace ref of
  the clone reaches it. A line not yet committed means what its Address holds in the Judged tree, unless it is a line of
  `HEAD` in which Addresses alone changed, or a line of the old commits of a rebase, an amend or a squash (both below).
- **A pending change is read against `HEAD`, never against a step in between** (AC-646). Nothing records what
  stood between `HEAD` and the tree, so `check` and `tessr fix` give one answer for one state, whatever led to it.
  - **What it guarantees.**
    - `tessr fix`, run again, changes no file.
    - Where `tessr fix` repairs one Citation of a line, the others keep their own verdict.
    - Where a line of `HEAD` reads neither as it did nor as its repair, or where a list reads as neither or both,
      `check` asks, and `tessr fix` leaves it.
    - An author who makes one change, runs `tessr fix`, answers what is asked and commits before the next change never
      ends on a wrong item unasked, but for a row written by another branch's numbers and for four merges (below). Two
      changes in one commit can read as another one: the silent cases below.
  - **Which line it is.** Two lines are alike when they are equal once each Address of a section is taken out, and with
    it any `,`, `;` or `.` that ends the line. So the last element of a JSON list, which has no comma, is alike to those
    above it, and stays so once a row follows it. What this rule of a pending change says of a line's bytes leaves these
    marks out, and a line rewritten keeps its own. The rule for a rewritten work (below) keeps the whole line. A line of
    the tree is `HEAD`'s when the two are alike, in one file. Each section that `HEAD`'s line cites is followed from
    `HEAD` to the tree.

    A renamed file is the same file, whether the rename is committed, staged or in the working tree: where the older
    version does not hold a file's name, git's rename detection between the two says which file it was. Tessera gives
    git the threshold, 50%, and the limit, 1,000 files, so no setting of the user changes the answer. In a merge, the
    name that the file had in the history of the other parent is tried first. A file is new, and its lines are its
    author's, where git finds no rename: an untracked file until it is added, and a file of which more than half changed
    in the commit that renames it, as a file whose one line is repaired there.

  - **A line with no other alike** is read Citation by Citation:

    | The Citation now reads | It is |
    |---|---|
    | as in `HEAD` | `HEAD`'s, with the commit that wrote it, whatever other Address changed on the line |
    | the Address that its section has now | repaired |
    | another section of the same Entry, and its section has moved | asked about |
    | anything else | the author's writing: it means what its Address holds now |

  - **Lines alike are repaired together, or not at all.** In a list of bare ids or a table, the repair of `- DEC-1.1`
    writes `- DEC-1.2`, the bytes of the row below, so no row can be told by itself. Take the rows of `HEAD` whose
    section has moved:
    - each is there as it was: they are `HEAD`'s rows, and `tessr fix` repairs them, unless another row has the bytes of
      one of them;
    - each is there as `tessr fix` writes it, one row for each: they are repaired;
    - otherwise, or where they are there both ways, whatever row is added beside them, nothing tells, and every row that
      cites the same Entry is asked about.

    A row whose section has not moved is there as it was, and is not asked about; a second copy of it counts as one more
    row. The rows beyond `HEAD`'s, where nothing is asked, were added, and mean what their Address holds now. A repair
    that would leave a list to ask about is not written: its rows are asked about at once.

    **Rows of the same bytes get one answer.** Nothing tells one from the other. Where two of them read as two sections,
    or one of them is asked about, each of them is. Where their Address holds no section any more, each is refused as
    `HEAD`'s row is: a question would offer an Address that nothing holds.

    **A row whose section is gone comes first.** It has no repair, and is refused while it is there. Written beside it,
    the repair of another row could give two rows the same bytes, and the refusal could name the wrong one. So where a
    repair would write its bytes, the rows of the list that moved wait for it: `tessr fix` leaves them, and `check` says
    which line to answer first. Once that row is out, its bytes are the repaired row's, where every row that moved then
    reads as repaired and none is left at an Address they had. Where both have the same bytes, written by hand, nothing
    tells, and every row that cites the same Entry is asked about.
  - **An example.** `DEC-1` lists Alpha and Beta, and `HEAD` holds the rows 1.1 and 1.2. New is inserted above Alpha.

    | The rows now | How they are read | `tessr fix` |
    |---|---|---|
    | 1.1, 1.2 | as they were | writes 1.2, 1.3 |
    | 1.2, 1.3 | repaired | nothing to do |
    | 1.2, 1.3, 1.4 | repaired, one added | nothing to do |
    | 1.1, 1.2, 1.4 | as they were, one added | writes 1.2, 1.3, 1.4 |
    | 1.1, 1.2, 1.3 | both: repaired with a row for New, or as they were with one more row | asks about the three |
    | 1.2, or 1.3 | neither: one row was taken out, and nothing tells which | asks |

    With Alpha taken out instead, Beta is at 1:

    | The rows now | How they are read | `tessr fix` |
    |---|---|---|
    | 1.1, 1.2 | as they were: Alpha's is refused, and Beta's waits for it | leaves both |
    | 1.2 | as it was, Alpha's taken out | writes 1.1 |
    | 1.1 | Beta's repaired, Alpha's taken out | nothing to do |
    | 1.1, 1.1 | nothing tells which one is Beta's | asks about both |

  - **The question** is `E-CITE-STALE`, exit 1, in the same words for the same state. On a pending change, for a line
    with no other alike, then for a row:

    ```
    tessr: error[E-CITE-STALE]: notes.md:1:5: DEC-1.2 is "Two." now, and in HEAD this line cites "Alpha.", which is at DEC-1.3 now: nothing tells which one it means; expected DEC-1.3, found DEC-1.2.
      next: if you meant "Alpha.": write DEC-1.3; if you meant "Two.": add to this line a word that no such line holds; where the file takes no word: commit without this line, then write it again with the address you mean
    tessr: error[E-CITE-STALE]: list.md:3:3: DEC-1.1 is "New." now, and nothing tells whether these 3 lines were repaired since HEAD, where such lines cite "Alpha.", at DEC-1.2 now, and "Beta.", at DEC-1.3 now; expected a line that tells, found DEC-1.1.
      next: on each of these 3 lines, write the address you mean and a word that no such line holds; where the file takes no word: commit without them, then write them again with the addresses you mean
    ```

    For a row that waits, on a pending change and on a commit:

    ```
    tessr: error[E-CITE-STALE]: list.md:4:3: DEC-1.2 cites a section that is at DEC-1.1 now, and line 3, alike to it, cites one that Tessera cannot follow; expected DEC-1.1, found DEC-1.2.
      next: answer line 3 first
    ```

    On a commit, for three rows, then for one. The message names the commit, and the answer is a new commit, by anyone
    who can land one:

    ```
    tessr: error[E-CITE-STALE]: list.md:3:3: DEC-1.1 is "New." now, and nothing tells whether commit 5f1c2d3a4b5e (Claudia) repaired these 3 lines; expected a line that tells, found DEC-1.1.
      next: on each of these 3 lines, write the address you mean and a word that no such line holds, in a new commit; where the file takes no word: commit without them, then write them again with the addresses you mean
    tessr: error[E-CITE-STALE]: list.md:3:3: DEC-1.1 is "New." now, and nothing tells whether commit 5f1c2d3a4b5e (Claudia) repaired this line; expected a line that tells, found DEC-1.1.
      next: on this line, write the address you mean and a word that no such line holds, in a new commit; where the file takes no word: commit without it, then write it again with the address you mean
    ```

    - **The answer is in the file.** A line with a word that no such line holds is alike to none, so it is the author's
      own, here and in every clone.
    - **Rows are answered in one edit,** and nothing is asked after it. The `next:` gives their number. For one row on a
      pending change it says `on this line, write` and the same words, and the message `whether this line was repaired
      since HEAD`.
    - **The message says what the rows cited.** On a pending change that is no merge, it names the sections that the
      lines alike of `HEAD` cite in this Entry and that have moved: each once, in the order of these lines, with its
      Address now. Up to three are named, the last after `and`; of five, the first three, then `, and 2 more`. A section
      that is gone is not named, and where none is left to name the message ends at `since HEAD`. In a merge and on a
      commit it names none.
    - **Where the file takes no word,** as in JSON, the rows are taken out in one commit and written again in the next.
      No line of `HEAD` is then alike to them, or the others have not moved, so they are new and mean what their Address
      holds. A squash of the two commits is asked about again; two pull requests, one after the other, are not.
  - **Once committed, the history tells.** A line of `HEAD` means what these rules give it from commit to commit, each
    version of the file read against the file in each parent of its commit. Blame follows bytes, and a repair gives a
    row the bytes of its neighbour, so blame's commit can be the neighbour's. Its answer is kept as a short cut, where
    it cannot differ. The history is read where blame refuses the line, where blame names a merge, and where both of
    these hold, decided alike for a merge in progress and for its commit:
    - a commit that the one blame names does not hold, on any side of a merge, changed the lines alike to this one, be
      there one or more, or the file had another name there;
    - the Address was another section's in that commit, in the one blame names, or in between, or a section that Tessera
      cannot follow from one of them to another. A section renamed in place is still the same.

    With the history read only where blame refuses, a wrong row stays green. From the rows 1.1 and 1.2, New is inserted
    above Alpha and the rows are repaired, 1.2 and 1.3; Beta's row is taken out; New is taken back; each is a commit.
    The row 1.2 left is Alpha's. Blame gives it to the first commit, where 1.2 was Beta, and Beta is at 1.2 again. The
    history gives Alpha, and `tessr fix` writes 1.1.

    A commit with one parent that changes a line with no other alike, before it and after it, is never asked about: it
    is its author's word (RUL-27).
    - A list of one gains a row, and the question is left there past the hook. Once that list is one row again, blame
      gives the row to its old neighbour, and `tessr fix` would move a right row. Its history holds the question.
    - A question that a commit made past the hook left on lines alike lasts until these lines are answered in a new
      commit. Once the only rows left are ones that blame gives to that commit, they are its author's word.
    - A squash folds a repair and a row added later into one commit. That commit can then be asked about on the Default
      branch, where neither of the two was, and where the pull request's own check was green.
  - **A merge is read against each of its parents,** by the same rules, and gives one answer staged and committed, but
    on a branch older than the adoption (below).
    - A parent says the section of each Citation that it holds in a line alike, as it is written or as its repair would
      write it.
    - Lines alike are read together, as above. Where a parent cannot tell its rows, it says of each row every section
      that the row can be: that of each of its own rows whose section moved, and whose bytes, as they were or as
      repaired, are this row's.
    - The side that went on is believed. What a parent says rests on the commit that wrote the row it speaks of. It is
      set aside where another parent holds that commit and says another section by a commit that the first does not
      hold. Where each of the two holds the other's commit, neither is set aside.
    - A parent that can tell its row is set aside so only where the merge's lines alike are all the other parent's, and
      it rewrote none of them itself since the two parted: git gives these with no conflict. Elsewhere the author of the
      merge can have chosen the row. So one who takes the old rows of one side, over the repair of the other, is asked.
    - One section said, by a parent that can tell, is the meaning. Two sections are asked about, and so is a row that no
      parent can tell, or one that a parent holds with a question left.
    - Where no parent says anything of a Citation in a line that one of them holds alike, the merge's author wrote it,
      as from the Address of one side and the words of the other. It is asked about where its Address held another
      section in one of the parents than it holds in the merge. Elsewhere it means what its Address holds there, as
      every Citation of a new line does.

    No parent wins for being the first, nor for holding the same lines, so a merge made from either branch gives the
    same answer. Git can take one side's line with no conflict where the two sides mean two sections by it. A repair
    that would leave a list to ask about is asked about at once in a merge too.

    An example. One side inserts New and repairs the rows, 1.2 and 1.3; the other takes Beta's row out, and holds 1.1.
    The merge keeps the row 1.2: each side says Alpha, and nothing is asked. With a second item inserted by the other
    side, which repaired its rows too, the rows 1.3 and 1.4 are right by both, and nothing is asked. Where one side
    added a row 1.1 for Alpha, and the other took Alpha out and repaired Beta's row to 1.1, the merge's rows 1.1 and 1.1
    are both asked about.
  - **A tip that git tells wins over this question.** Where a rule of this record is told the tip that a work had before
    it was rewritten, that rule decides for each line that the tip proves. The line is then neither read against `HEAD`
    or a parent nor asked about here.
  - **What stays silent: two changes in one commit that read as another one.** `check` sees `HEAD` and the tree, and
    nothing between. These histories can end wrong with nothing asked, and `tessr fix` can then move a right row:
    - **A line is written or reworded, and an item moves after it.** It cannot be asked about. An item inserted with its
      own Citation leaves the same files, and a line that `HEAD` does not hold has nothing in it that could answer. A
      row so written can also stand where the repair would write: from the row 1.1, after two insertions, 1.2 and 1.3
      read as one row added and one repaired.
    - **An item is taken out, taken back or exchanged, before or after a repair.** Taken back after `tessr fix`, no
      section has moved: it is the state of an author who chose another section, and a question there would meet every
      such edit. With two items exchanged, their rows read as each other's repair once a third row is repaired by hand.
    - **A row is taken out, and another one is added.** From 1.1, 1.2, 1.3 with New inserted above, the row of Alpha out
      and 1.4 added for Gamma give 1.2, 1.3, 1.4, the bytes of an ordinary repair. From 1.1, 1.2 with Alpha taken out,
      its refused row left and Beta's row out, 1.1 reads as Beta's repair. A question there would meet every author who
      takes an item out with its row.
    - **Another row takes the Address that a row had in `HEAD`.** The list then reads as in `HEAD`, and `tessr fix`
      moves that other row. So it is when `tessr fix` is run, one more item is inserted on top, and a row is added for
      it.
    - **A question about rows is answered in part.** The rows left are read again, and can read as repaired, or as they
      were.
    - **The author of a merge writes the Address of one side with the words of the other,** and the line has the bytes
      of the other side's own, as it was or as repaired, all its Addresses or some. It is read as that side's. A
      question there would also meet lines rightly repaired in a merge. It ended wrong in 3 lists of 2,009 merges drawn.
    - **Git drops a choice in a merge.** One side repairs a line, then its author writes it for another section, in the
      bytes that it had where the two sides parted. Git sees no change on that side and takes the other one's repair
      with no conflict. The line reads as that other side's, and `tessr fix` follows its section. Both sections are
      known, but not which side chose and which one repaired. A question there would also meet an author who answers a
      conflict with the line that one side wrote for another section: 119 lists asked about in 1,008 merges drawn,
      against 100, and nearly all of the 19 were right.
    - **Git joins two lists that both sides rewrote.** From 1.1, 1.2, one side adds a row for Beta, 1.2, 1.1, 1.2. The
      other writes both rows for Beta, then exchanges the two items and repairs, 1.1, 1.1. Git gives 1.2, 1.1, 1.1 with
      no conflict. The row 1.2 was added for Beta, and reads as Alpha's, repaired. To tell it, the rows would have to be
      read where the two sides parted too.
    - **A merge mixes, by hand, the rows of two sides that each moved items.** From two rows, one side inserted an item
      and added a row, and the other exchanged two items and added a copy of a row. The author wrote four rows, some of
      each side. One was asked about; once it was answered, another read as an ordinary repair, and was wrong. It came
      once in the lists that the tester drew, and no shorter case of it was found.
    - **Main is merged into a branch older than the adoption.** While the merge is in progress on that branch, a row it
      wrote by the old numbers is silent. Once the merge is committed, `check` asks about it. It is the one case where
      the staged tree of a merge and its commit get two answers.

    One more is no change of an author's: a line with no other alike can be committed past the hook while it is asked
    about.

    **One change can read so too: a row written by the numbers of another branch.** Main moves an item, and a branch
    that does not hold the move writes a row for it, or gives a row another Address. A merge keeps the branch as a
    parent, and tells. A squash, a rebase, a cherry-pick or a patch leaves a commit where the item stands at one place
    before and after, and the row reads as an author's choice, unless `check` is told the tip that the work had before
    (below). A squash made by the host, a cherry-pick and a patch tell it nothing. So it does where the author answers a
    conflict there with the branch's old row, over the Default branch's repair. A question there would meet every row
    that an author adds. For a squash by the host, the way out is on the branch: before it, merge the Default branch
    into the branch, run `tessr fix` and answer what is asked, and do it again if the Default branch moves. Elsewhere,
    the author checks the rows they add, and each conflict answered.

  - **What it costs.** However many lists were once repaired, and however many merges brought a repair, the first check
    of a commit runs at most three git processes more than before this rule, and the same check again at most one more.
    The work grows with the commits read, never with the number of ways between them: a check reads each version of a
    file once, however many merges lead to it. A build that read it again from each merge did twice the work for each,
    and gave no answer on a branch that had merged `main` 40 times. Three things are skipped, and none can hide a doubt:
    - A version of a file beside which no commit added or took out a line alike to the one asked about. The lines alike
      are then those of the version before. So what each commit changed is listed once, and a version is read whole only
      beside such a commit, where the file was renamed, or where a merge wrote it.
    - What was read of a version, once the Derived index keeps it. A version's bytes never change, so a later commit
      reads its own versions alone.
    - A git process for one list, or for one side of a merge. The one listing of the history gives each commit's
      parents, and each write of a citing file and of a cited Entry on every side.

    Measured on this repository on 2026-12-26, medians of five runs: the first check takes 27.9 seconds of processor
    time, 667 MB and 877 git processes, against 26.0 seconds, 617 MB and 876 for `main` without this rule. The rule
    alone costs about 4.4 seconds: the same change reads the documents' headings faster, which gives 2.5 back. The next
    check takes 2.3 seconds and 33 git processes with the rule and without it. The rule reads 476 of the 832 citing
    files that blame reads, and compares 3,770 changes: they stand for 3,567 versions, 760 MB, 426 of them in
    `docs/acceptance-criteria.md`.
  - **Not chosen.**
    - **A trace of what `tessr fix` wrote,** in the clone, the index or the Moves file. The answer would depend on more
      than the state, and a trace in the clone is unknown to CI.
    - **The reading that explains the most rows.** It can be the only one and wrong, in silence, and an answer to one
      row could then move another.
    - **A question at each line whose Address alone changed.** An author who corrects a Citation would always be asked.
    - **In a merge, the first parent's reading, or the parent's since which the fewest sections moved.** The answer then
      depends on the branch the merge was made from. `tessr fix` moved right rows, and 13 of 317 merges drawn read
      otherwise staged than committed; by the rule above, none of 2,009.
    - **In a merge, the parent whose lines are the same, and the other not read.** One side repaired Beta's line to 1.3,
      the other wrote its line anew for Alpha, and git took the first with no conflict. Alpha was at 1.3 in the merge,
      and `tessr fix` wrote 1.4.
    - **In a merge, a question from each parent that cannot tell.** An author who takes one side whole is then asked for
      what the other side did: 101 lists of 784 merges drawn, against 78 by the rule above.
    - **In a merge, a parent that cannot tell left out where another one can.** From rows 1.1 and 1.3, one side inserts
      New and repairs, 1.2 and 1.4, and the other writes 1.2 for Beta. Git gives 1.2 and 1.4 with no conflict. The first
      side says Alpha, and nothing would be asked.
    - **The first of two rows with the same bytes.** One of the two is refused, and the other is wrong in silence.
    - **Blame's answer wherever it refuses nothing.** One change per commit then ended on a wrong item with nothing
      asked, in 2 of 240 histories drawn on the build of 2026-12-24.
    - **The repair written beside a row whose section is gone.** From 1.2, 1.1 with Alpha taken out, it gives 1.1, 1.1.
      The refusal can name Beta's row as Alpha's, and a word added there leaves Alpha's row wrong and green: 1,547 of
      59,174 histories of the tester's model.
    - **Rows taken out beside an insertion, the others repaired, with nothing asked.** After two insertions, the first
      of two rows answered alone left the second at the Address of the first, green and wrong. The author who takes a
      row out beside an insertion is asked: he commits one, then the other.
    - **The order of the rows, where a list reads as both.** An author who sorts a repaired list and adds a row would
      have his rows moved.
    - **The mark that ends a line as a part of its shape.** From the JSON rows 2, 1, Alpha is taken out with its row.
      The row 2 became the last, read as new writing, and stayed 2, wrong and green. In the tester's model, 108 of 4,021
      changes of a JSON list ended wrong so, and none of 4,190 of a list with no such mark. The price: two rows of a
      JSON list whose items are exchanged are asked about, as in any other list, where `tessr fix` wrote both right.
  - **What breaks if this is wrong.** An author who does what `next:` says, twice, sends a sentence or a list to the
    wrong items, and every check is green. With a guess where nothing tells, `tessr fix` moves a right line.
- **A tree judged during a merge is judged as the merge commit it becomes** (AC-243). While a merge is in progress,
  `MERGE_HEAD` names the commits that committing the staged tree will make its further parents, after `HEAD`; the
  staged and working trees are judged as that commit, with those parents, as git's own blame of them already does.
  A line blame attributes to a commit I on a merged branch, an ancestor of a `MERGE_HEAD` commit and not of `HEAD`,
  means its Address's title at I, as on any merged branch. Why
  the merged branch's commit and not the Judged tree: the committed merge attributes the line to I, so a staged tree
  that took the line as its own would read its meaning from the Judged tree, and a Citation whose section was
  retitled on `HEAD`'s side after the fork would pass the pre-commit hook and fail `E-CITE-IDENTITY` once
  committed. **What breaks if this is wrong:** with no rule, every merge whose merged branch adds a Citation line to
  a cited Registry fails the hook with `E-ENGINE-INTERNAL`, and its author can commit only past the hook, unchecked;
  with the line taken as the tree's own, the hook and the check of the commit disagree, and the hook stops being the
  check the commit will meet.
- **A commit off the first-parent chain is read where it enters the chain.** A commit a merged branch brings enters
  the Judged tree's first-parent chain at the oldest first-parent commit that has it as an ancestor; for a staged or
  working tree during a merge, at the Judged tree itself when no commit of `HEAD`'s chain has it as an ancestor and a
  `MERGE_HEAD` commit does. The Entry's path in that commit is its path where the commit enters, or the one path the
  joining step's tree diff proves it came from. The commit and its entry point are compared as one step, under the
  same rules, as a squash would make them. A commit that is an ancestor of neither `HEAD` nor a `MERGE_HEAD` commit,
  and that no old tip told to `check` holds (below), is answered `E-ENGINE-INTERNAL`, never a verdict: blame's parents
  are exactly those, so it is inferred unreachable.
  - **The node is read at the introducing commit, then at its entry point** (the clause and the merge's step built on 2026-11-18; the
    step from I to its entry point for a node absent there decided, not built; RUL-167.2). A
    Citation whose introducing commit I lies off the chain means its Address's title at I. The node is read in I's
    own tree first: absent there, the Citation never held and keeps that rule; present there and absent where I
    enters the chain, the step from I to its entry point breaks it, `E-CITE-IDENTITY` naming that step, or
    `E-CITE-STALE` where the step proves a move. `E-CITE-SECTION`'s clause `and did not where the line was written` is
    printed only when the judge read I's tree and found no node at the Address; a Citation of the Judged tree's own,
    not yet committed, says `and the line is not committed yet` in its place. A Citation of a section of a table row
    takes neither clause: a table row holds no Address inside it at any commit. **What breaks if this is wrong:** a
    stale branch merged with a removed section read `ADR-41.D1: … its section does not, and did not where the line was
    written` on the newcomer's clone, where the section stood on the branch that wrote the line: the message sent the
    author to correct an Address that was right when written, and hid the change that broke it.
  - **During a merge, a step is named for the merge.** A step of a tree judged during a merge (AC-243) that the
    merge itself makes, a node the merged branch or `HEAD`'s side removed, is named `your merge of <MERGE_HEAD sha12>`,
    never `your change`, which tells the author of the merge that they removed what the other side removed.
- **A rebase, an amend and a squash are judged as the merge that git did not write down**
  (AC-640). Each writes the author's lines again in a commit N whose history no longer holds the old
  commits. Read from N alone, a line written when `ADR-3.2` was one section means whatever `ADR-3.2` holds in N, and
  `check` passes a Citation that the merge of the same work refuses.
  - **The rule.** Let O be the tip that git says the work had before it was rewritten. A line that a rewritten commit N
    brings, and that is one of O's lines unchanged, was written by the commit W that wrote it in O. W enters the history
    at N: W and N are compared as one step, as a commit off the first-parent chain and its entry point are (above), and
    the steps after N follow.
  - **Which line is one of O's.** Neither its bytes nor blame can say. The repair of the row `- DEC-1.1` writes
    `- DEC-1.2`, which are the bytes of the row below it: read again as that row, it would be moved a second time, to
    the wrong item. A repair changes the Address, and leaves the rest of the line and its place among the lines like it.
    - A line's shape is its bytes with each Address of a section taken out.
    - In one file, the lines of one shape that the rewritten commits brought, or that are not yet committed, are matched
      in their order with the lines of that shape that O's own commits wrote. O's own commits are those the Judged
      tree's history does not hold. The file is found under its earlier name where git's blame would follow it.
    - The match holds only where the two are as many. A line whose bytes are those of its match is O's line. Any other
      is the author's writing, unless an earlier commit of O's own wrote it (below).
    - Where they are not as many, because a line alike was added, dropped or put in another file, the rule judges
      no line of that shape in that file, but for one that an earlier commit of O's own wrote. A sentence is mostly
      alone in its shape, so this reaches lists and tables of bare ids.
    - W is the commit that the rule of a pending change (above) credits the line to in O, as in the merge: the one that
      blame names, or the one that the history of the file gives, where the branch itself repaired lines alike before it
      was rewritten. By blame alone, a repaired row had the commit of its neighbour: in 2 of 187 histories drawn, a
      wrong row passed, or `tessr fix --was` moved a right one. A line that O leaves asked about is not judged, and the
      notice below is due.
    - A row alike that a merge of O's own wrote is that merge's, whatever blame names: in as many rows, each parent of
      the merge holds another at its place. The rebase drops that merge, so nothing left in N says what its rows meant.
    - One line alike dropped and another added in the same work leave as many. The match can then be wrong, and `check`
      asks about a line just written.
  - **A line that O had already corrected can come back.** A rebase writes no merge again, unless it is told
    `--rebase-merges`, and `git rebase -i` can drop any commit. What the merge or the dropped commit had corrected is
    undone with it, and no conflict says so. The line is then in N as an earlier commit of O's own wrote it, and O,
    which holds it corrected, reworded or no more, does not recognise it.
    - **It is looked for in O's own history.** A line of N that O does not match is compared, in the same way, with the
      file as each earlier commit of O's own left it. Where one of them holds as many lines of that shape, and the same
      bytes at the same place, that is the line. W is the commit that blame names there, and the finding names O.
    - **Only where the old work cites one section there.** Each version that O and its own commits gave that place is
      read as the line would be. All must lead to one section of N, at one Address. Else nothing says which one the
      author means now: the line is not judged, and the notice below is due. So a repair writes the Address that every
      version leads to, and no second run can read that line as another version.
      - A line written for Alpha, and corrected in a merge once Alpha had moved, cites Alpha all along, and is judged.
      - A line that said `DEC-1.2` by mistake, then `DEC-1.1`, cites two. Judged all the same, it would be repaired to
        `DEC-1.2` once a rebase moves Alpha there, and a second run would read the mistake there and write `DEC-1.3`,
        green.
      - Two versions of which one is of no proven section count as two.
    - **Only a line that a commit brings.** Git brings back committed lines alone. A line not yet committed is compared
      with O's last text, whether `SQUASH_MSG` or `--was` tells O, and is the author's writing where it differs, but for
      the line below. A squash writes O's last tree, so it brings nothing back.
    - **A line repaired in a squash can have the bytes of `HEAD`'s line.** Where `HEAD`'s line cites a section that has
      moved since, and O's line, repaired, cites another at the Address now written, nothing tells which one is there.
      So `check` asks, with the question of a line with no other alike (above), and `tessr fix` leaves it. Without the
      question, a second `tessr fix` moved a right line.
    - **Each name of a file that git gives is read whole**, whatever bytes it holds, and the file is judged as any
      other.
    - **The file is read under each name it had**: in N, in O, and in each commit where O's own history leaves the one N
      holds. A file that the other side renamed is so found under its earlier name.
    - **Where O holds lines of that shape, but another number of them**, more is asked: every line of the shape is that
      earlier commit's, and no other commit of O's own wrote the same bytes in the file. Otherwise the notice below is
      due.
    - **Where no earlier commit holds as many, but one wrote the line's bytes** in a line of that shape, the line is not
      judged, and the notice below is due. The row `- DEC-1.1` is corrected in a merge, a later commit adds a row, and a
      flat rebase brings `- DEC-1.1` back beside the new row: O holds as many rows and other bytes, and the only commit
      that held those bytes held one row.
    - **What else goes with a merge needs no rule.** The solution of a conflict: the rebase meets the conflict again, or
      brings back the line as above. A Citation written in the merge alone: it is gone, and nothing is left to judge. A
      line of the Moves file: the question it answered is asked again.
    - **What it costs.** Nothing where each line is O's. Otherwise git reads the file in the commits of O's own that
      changed it. Blame reads those that hold the line's bytes, and the others only once one of them does.
  - **Lines alike that are not judged are said, where one of them can be wrong.** An Address that such lines hold in N
    has another title there, or none, than in O or in a commit of O's own that wrote one of these lines. Then one notice
    for each citing file tells the author to look:

    ```
    tessr: notice[rewrite]: notes.md: 3 lines alike are not checked: their number differs from 27c950ae529a's
      next: compare them by hand: git diff 27c950ae529a -- notes.md docs/dec/DEC-1.md
    ```

    - **Only where one can be wrong.** An amend that adds a row to a list, with every title as it was, prints nothing. A
      notice at each such amend would no longer be read.
    - **An Anchor is offered.** Where one of those Addresses is a position in a list, the Anchor's line of ADR-26.2.18
      follows, once for all such notices: `tessr: notice[anchor]: DEC-1.1 and 1 more are positions in lists, so an item
      inserted above moves them: an Anchor, written {#<name>} before the item's text, keeps its citations on it`.
      Nothing is proved here, and an Anchor is what makes the next answer sure.
    - **It accuses no line.** It changes no exit code, and it counts the lines of such shapes that the
      rewritten commits brought, or that are not yet committed. For one line it says `1 line alike is not checked: the
      number of such lines differs from 27c950ae529a's`.
    - **It counts a row that blame gives to another work.** A branch is squashed, and its row repaired on the Default
      branch to `- DEC-1.2`. The branch adds a row `- DEC-1.2`, for Beta, and is squashed again. Blame gives that row to
      the repair, so the second squash seems not to bring it. The notice therefore also counts each line alike that has
      the bytes of a line of O's own and that blame gives to a commit O does not hold.
      - It is no finding: the Default branch can have meant that row as it reads.
      - Such a row passes in silence where a line added or dropped makes the two as many again, and where the squash
        changes no line of that shape.
    - **An old work that cites more than one section there** (above) is another reason: `1 line is not checked: the
      history of 27c950ae529a cites more than one section on it`, `on each` for several lines. A line that O leaves
      asked about gives the same.
    - **A line that is back, and that no earlier commit accounts for** (above), is another: `2 lines alike are not
      checked: one of them is back as an earlier commit of 27c950ae529a wrote it`, or `1 line alike is not checked: it
      is back as an earlier commit of 27c950ae529a wrote it`.
    - **It offers no `--was`,** which matches the same lines in the same way and can say no more of them.
    - **The command names both sides**: the citing file and each document that these lines cite, since the rows can be
      unchanged where the document moved. A file that has another name in O is given by both names.
    - **Two old tips that hold one shape** give another reason, `two of the squashed branches hold such lines`, or `two
      of the rewritten branches hold such lines` after a rebase. The command is then one `git diff` for each, joined by
      `&&`.
    - The `post-rewrite` hook, the commit hook of a squash and `check` print it, on a pass too, and while the lines of a
      squash are kept as written (below). The commit hook prints it after a `git reset` too (below).
  - **The rewritten commits** are the commits of the Judged tree's history that neither O nor the Default branch holds.
    Where the Default branch holds the Judged tree's own commit, they are those that O does not hold. For a squash not
    yet committed, N is the Judged tree itself.
  - **A changed line is the author's writing** (RUL-27). It means what its Address holds in N, whether a conflict
    solved, a rewording or a repair changed it. So does a line older than the branch, that the other side changed and
    the author put back. One changed line is asked about: a committed line that has again the bytes that an earlier
    commit of O's own gave it (above). Git, bringing an old line back, and an author, writing it again, leave the same
    tree. He is asked which section he meant, and to leave the line keeps it.
  - **O is told, never guessed.** Three things tell it: `--was <commit>`, which a person or the `post-rewrite` hook
    gives (ADR-26.2.18), the file `SQUASH_MSG`, which `git merge --squash` writes in the worktree's git directory, and,
    for the commit hook alone, the step back that a `git reset` leaves in the branch's reflog (below). Told nothing,
    `check` reads N as it stands.
    - **`SQUASH_MSG`** counts when its first line is `Squashed commit of the following:`, since `git rebase -i` leaves
      another text under that name. The heads of the commits its `commit <id>` lines name are each an O. It is read for
      the staged tree and the working tree, and not while a merge is in progress, nor by the `pre-merge-commit` hook,
      which git runs before it writes `MERGE_HEAD`. Git removes it at a commit, a switch of branch, a `git stash`, or a
      `git reset` with no path. `git restore`, `git checkout HEAD -- .`, `git reset -- .` and `git stash push -- <path>`
      keep it, so a squash abandoned that way still tells O; only lines that are O's are then read so.
    - **A commit it names that the clone does not hold** cannot be read. `check` prints `tessr: notice[squash]: this
      squash lists <sha12>, which this clone does not hold: what it moved in the citations of that work is not checked`,
      and judges the others. It names five at most, then `and <n> more`.
    - **32 heads at most are judged.** A head is a commit listed that is the parent of no other one listed, and git
      gives one for each branch squashed. Past 32, none is judged and no exit code changes. `check` and the hooks print
      `tessr: notice[squash]: this squash takes <n> separate works, more than 32: neither the citations it moved nor the
      documents of its numbers are checked against them`, then `  next: ask for each branch that you squashed: tessr
      check --tree staged --was <branch>`. Somebody squashes one branch, or a few, and each head costs git processes of
      its own.
    - **What it costs** (AC-647). The time is linear in the size of the text, in the commits it names and in
      the message of each commit read. The git processes grow with the heads alone. The names of files whose number a
      branch decides go to git on its standard input, or are not given to it, never on a command line, whose length the
      system bounds.
    - **One reader gives `SQUASH_MSG` and `MERGE_MSG` (below) to every part of Tessera.** No link is followed at the
      file's name, and only an ordinary file is read. The answer is its bytes, or that nothing stands there. Anything
      else is refused `E-GIT` (ADR-29.2.5) at the path of the file, with `a file of the git directory cannot be read`,
      expected `its bytes`, `found` `a symbolic link`, `a folder`, `a named pipe`, `a socket`, `a device` or the
      system's words, and `next` `make it a file that you can read: <path>`.
    - **Several old tips**, of a squash of several branches, are each read alone. Where two of them hold the same lines
      of a shape in one file, each written by the same commit, they hold one work: the lines are judged, and the finding
      names the first in the order of their ids. Any other shape that two of them hold in one file is told by neither,
      so no order of the tips changes an answer; the notice above says so.
  - **A commit after a `git reset` is told, never refused.** `git reset --soft HEAD~3`, a new item, a commit: the lines
    of the old commits and the item now enter together, and no history says that the line came first. The commit hook
    tells each line that this commit writes, that is one of O's unchanged, and that a check told nothing passes:

    ```
    tessr: notice[rewrite]: notes.md:1:10: DEC-1.1 cited "Alpha." in 3b39d9071108, which you left, and cites "New." in this commit
      next: if you meant "Alpha.": write DEC-1.2; if you meant "New.": nothing to do
    tessr: the commit is not stopped, and no later check repeats this: settle it before your next commit or rebase, which can move the addresses above
    ```

    - **It never stops the commit.** A squash has a file under which its author says "I meant the new one". A reset
      leaves none, so a refusal would lock in the author who did. The last line is left out where another finding
      refuses the commit.
    - **What it cannot read, it says is not checked, and the commit goes on.** This holds for any error met while the
      hook looks for the commits left or judges their lines: a reflog the user cannot read, a commit or a file the clone
      no longer holds, a git command that fails. A clone that keeps no reflog is no error.

      ```
      tessr: notice[rewrite]: what a git reset may have moved is not checked: .git/logs/HEAD: Permission denied
        next: if you reset this branch: tessr check --was <the commit you left>
      ```

      The text after the last colon names what could not be read and the error. Where the two reflogs prove the step
      back, the `next:` names the commit left. Where the branch's own reflog cannot be read, `<the commit you left>`
      stays, whatever the reflog of `HEAD` shows: a `git switch` writes the same step there.
    - **It names what to write in that line, and no command.** `tessr fix --was` reads the whole old work. It would also
      rewrite a line told by an earlier part and kept, and one not committed yet, which nobody has been asked about.
      Where no Address is proved, it says `write its new address`, and for a section that was dropped `correct or remove
      the citation`. Each line has its own choice, so no notice says that a choice takes several.
    - **The Address it gives is that of this commit.** Written after a further change, it can name another section, and
      `check` passes it, since the line is new writing. `tessr check --was <O>` gives the Address the section has then.
    - **The proof is a step back, read in the reflog by its ids alone.** In the reflog of `HEAD`, from its last entry
      back, a step is passed over when it changes nothing, adds one commit, or replaces the last one. A step from O to
      an ancestor X of O counts when the reflog of the branch checked out, or of a branch that points at X, holds the
      same step, and the reading goes on. Any other step ends it. Each head of the commits so left, and that `HEAD` does
      not hold, is an O.
      - A `git switch` from O to X writes the same step in the reflog of `HEAD`, and in that of no branch.
      - An amend, a pull, a merge or a rebase onto other commits is never such a step, since it does not go back.
      - The words of an entry are not read. They are no interface (ADR-26.2.18).
    - **After several resets, the last old tip that holds the line tells.** The old tips are read from the last one left
      back. The first that holds the line, the same bytes at the same place among as many alike, says what it meant, and
      no older one is asked about it.
      - The commit that made that tip wrote the line again, so its own hook asked what the line had moved from the older
        tips. The author has answered: by a repair, and the tip holds other bytes, or by leaving the line. To compare
        every tip would ask him again at each reset, and cost one reading for each.
      - Two tips that agree on the section give one answer, and so does this rule. Two that disagree hold the question
        already asked and its answer.
      - A line that the last tip had corrected, and that is written again as an older tip held it, is told from that
        older one.
    - **Lines alike that no old tip matches are said.** Where one of them has the bytes of a line of an old tip, the
      notice of the lines alike (above) is due, for the last such tip, under the same condition: an Address they hold
      has another title now.
    - **It costs what the commit writes again, never what was left.** Each question is asked only where the one before
      leaves a doubt. The limits of AC-642, 10 processes and 40, leave no margin on purpose: a build that
      needs one more changes this decision first.
      - Does a step go back? The reflogs and the commits are read from the files of the clone, with no git process. Git
        is asked only where a file cannot be read so, or once where 1,000 commits do not answer. A clone whose refs are
        a `reftable` keeps no such file, and pays two processes at each commit.
        - **The order.** Does the step add one commit, or replace the last one? Does it go forward, as a pull does? Does
          a branch's own reflog hold it? Only then is the commit reset to looked for among the ancestors of the commit
          left, by their parents alone.
        - **No date proves that a step did not go back.** A date can order a reading, and end one whose wrong answer
          only adds a notice. One that is no number git would write shortens no reading.
        - **The limit.** A commit after a pull of more than 1,000 commits, or after a reset to a commit of another line
          of history, can start git once more, though nothing went back.
      - Does this commit add a line that cites a section and that an old tip holds, byte for byte? A commit of other
        work ends here, for as long as the reflog shows the step.
      - Has a document moved? Where `.tessera/` and each Registry's storage are the same in the staged tree and in every
        commit of O's own, no section moved. A reset followed by the same commit ends here.
      - Only then are the lines judged, once for each old tip that some line is read from. AC-642 gives the
        counts.
      - No trace says that a reset is settled. The reflog shows it until a switch, a pull or a rebase, or until git
        forgets it, so the first two questions have to cost nearly nothing.
    - **`ORIG_HEAD` is no proof.** After `git reset`, then `git switch main`, it names the commit left, though nothing
      was reset to `main`. After `git reset --soft HEAD~2`, then `git reset` to unstage, it names X and the old tip is
      lost.
    - **No proof, no word**: a detached `HEAD`, a clone that keeps no reflog, and a commit made while a rebase, a merge,
      a squash, a cherry-pick, a revert or a `git am` is in progress. `tessr check --was <O>` asks.
    - **What stays silent.**
      - `git reset main`, once `main` has moved on: `main` is no ancestor of O, so nothing went back.
      - A line whose last old commit no hook questioned, left in its turn and written again: that commit was made with
        `--no-verify`, or by a cherry-pick or a merge, when the item had moved already. The last tip says what the line
        meant there. `tessr check --was <the older tip>` asks.
      - A line told, then corrected in a later commit that a second reset takes back. The branch still holds the line as
        the commit that was told wrote it, so no new commit writes it, and an item put back at its place changes
        nothing. The last tip can be silent too: `tessr check --was <the first tip>`, the commit that the notice named,
        asks.
      - Two identical lines of a file, of which the last tip holds one alone, beside the inserted item, and that are
        both written again. No document moved since that tip, so it settles each line with those bytes, and does not
        count them. Its own commit had said that they are not checked. `tessr check --was <the first tip>`, which that
        notice named, finds both.
      - Rows alike of which one was dropped and another added in the same work: they are as many as before, and a row
        whose bytes differ is read as the author's writing.
    - **What it can say too much.** A branch moved by hand with `git branch -f` leaves the same ids as a reset followed
      by `git switch -c`. So does a reset to the very commit `main` is at, followed by `git switch main`. An amend of the
      commit reset to reads as a plain commit, since git does not tell the hook. The notice stays true in the three: the
      line is O's, unchanged, and is written again.
    - **Each line is told once**, by the commit that writes it, so work cut into several commits is told part by part.
  - **No trace is kept.** O is not pushed, no ref names it, and no Ledger, Moves file or clone state records it. Git
    keeps it for as long as the clone's reflog does.
  - **The step has a name.** It is `your rebase of <O sha12>`, `your amend of`, `your squash of`, or `your rewrite of`
    where `--was` was given by hand. The rewrite is made, so the finding says `moved`, on the staged tree and the
    working tree too. A squash that is not committed `moves`.
  - **The author may have meant the new section.** N is a tree he saw, and a list position or a number is often
    written on purpose. No input says which he meant, so the `next:` is a named choice (ADR-26.2.24.7): the repair, or
    what keeps the line. After a rebase or an amend, nothing keeps it but leaving it. In a squash, this keeps it:

    ```
    mv "$(git rev-parse --git-path SQUASH_MSG)" "$(git rev-parse --git-path MERGE_MSG)"; then commit the squash
    ```

    - **The commit is in words.** A commit of the whole index would take a file that the author staged for something
      else, which no printed command does (ADR-26.2.24.2). The `mv` alone is the choice.
    - **It keeps git's text.** `MERGE_MSG` is where git reads the message of any commit it prepares, so the author's
      commit has the text and the co-authors of the squash, and `git commit --no-edit` opens no editor.
      Under that name, `check` reads the text as the author's word that he keeps the lines as written. While a
      cherry-pick, a revert or a rebase is in progress, git itself writes in that file the message of the commit it
      applies, which can be a squash's, and nothing is told.
    - **A squash's message that git left there reads as the author's word too**, with none of them in progress, since
      nothing in the file tells the two apart. It can add a notice, or the finding of a number's document. It takes no
      finding away: the lines it keeps have the verdict of a check told nothing. Left unread, the file would hide the
      finding of a number's document in a squash whose lines are kept.
    - **What the `mv` replaces.** Where the squash stopped on a conflict, git had written in `MERGE_MSG` its list of the
      files in conflict, and nothing else. That list alone is lost, and the commit's message no longer ends with it.
    - **It silences nothing but the choice he made.** Every other verdict stands, and the old commits are still read
      there by the rule of a number's document (below).
    - **He is told, and can be asked again.** While the lines are kept, the commit hook and `check` print `tessr:
      notice[squash]: 2 lines that this squash moved are kept as written`, `  next: to be asked again: tessr check
      --tree staged --was <O sha12>`.
    - **It is not offered beside a number's finding.** Where the squash holds a finding of a number's document
      (ADR-5.2), the second half of the choice is `settle the finding of <id> first, then commit again`.
    - **A section the other side dropped is asked about too.** Where a `section` line ends it and another section holds
      its Address in N, the finding is `E-CITE-DROPPED`, and the author can mean the section there now. No rewrite
      exists, so the first half is `if you meant "<old title>": correct or remove the citation`.
    - Where the Address holds nothing in N, no reading keeps the line, and the `next:` is the repair alone. For
      `E-CITE-IDENTITY` it is `if the section moved: tessr fix renumber --was <O sha12> --plan <address>=<its new
      address>`.
  - **The printed repair comes before any other `tessr fix`.** After a rebase, a plain `tessr fix` reads the line as the
    rebased commits stand. If an item has moved since, it writes an Address of the wrong section. The line is then the
    author's writing, and `tessr fix --was <O>` leaves it.
  - **Each half of the choice takes every line it can.** `tessr fix` rewrites every line it has a rewrite for, and the
    commit keeps every line left. With one line moved, the choice names the two titles. With several, each half says how
    many lines it takes, and one notice follows the findings: `each choice above takes all of these lines: to repair
    some and keep the others, first write the expected address in each line to repair, and stage it`, or `and commit it`
    for all but a squash not yet committed. A line so written is the author's, and the next check asks about the others
    alone.
  - **A right line that `check` refuses is said.** `git rebase -i` can put a line before the change that gives its
    section the Address it holds. `check`, told nothing, reads another section there, follows it, and refuses the line,
    and `tessr fix` would make it wrong. Told O, the line names the section that it named in O, so no finding is given,
    and the hook and `check --was` print:

    ```
    tessr: notice[rewrite]: notes.md:1:10: DEC-1.2 still names "Alpha.", as in 4e827b63a372, but every later check refuses it and tessr fix would make it wrong: your rebase put this line before the change that gives "Alpha." that address
      next: write this line with one more word, and commit it
    ```

    A line so written is the author's, and every check then reads it in the tree where it is right. The notice is due
    for each such line, where the check told nothing gives `E-CITE-STALE`, `E-CITE-IDENTITY` or `E-CITE-DROPPED` there.
    Where the check told nothing asks about the line (above), as after a rebase that folded a repair and an added row
    into one commit, the notice reads `but every later check asks about it: nothing in your rebase tells which section
    it means`, with the same `next:`. Where the check told O gives a finding on such a line, the second half of the
    choice is what answers that question: `if you meant "New.": add to this line a word that no such line holds`.
  - **A squash is told, then refused; a rebase is told.** Git runs the `post-merge` hook once a squash is staged, and
    asks the commit hook before it is committed. It asks none before it moves a branch at the end of a rebase, and runs
    `post-rewrite` once the rebase is made.
    - **Told when it is made** (ADR-26.2.18), while git still names O. After that, git forgets the squash at the first
      `git reset`, `git switch`, `git stash` or commit of a part of it, and the author has then read each line that
      moved, with its repair.
    - **Refused when it is committed**, as long as git names it: the author can have missed the message.
  - **Where it gives less than the merge.** A line older than the fork, that the other side changed and the author put
    back, is his writing in N, so the rule gives no finding where the merge, which knows the line's own commit, refuses
    it (AC-243, case (c)). A line put in another file since O, alone and not with its whole file, is also read as his
    writing there, and no notice says so.
  - **Where it gives more than the merge.** The Default branch and the branch each add a row for one item, which the
    Default branch moved: `- DEC-1.2` there, and `- DEC-1.1` here. The merge holds both rows, and the branch cannot tell
    its own, as it was or as repaired, so `check` asks about the row `- DEC-1.1` (above). Told O, the row `- DEC-1.1` is
    O's by its place among the rows that the rewritten commits brought, and is repaired. The tip is one more thing that
    git says, so neither answer changes. The merge asked about such rows in 26 of 271 histories drawn. The told check
    read none of them wrong, and left one not judged, which the notice named. In one more, the told check asked about a
    row of the Default branch that the merge repaired. It can ask about a right row, as any check can, but it writes no
    other Address in its place.
  - **What a finding found can differ.** The rebase meets each commit of N alone, the merge all at once, so the `found`
    of a finding can differ from the merge's. Its code and its expected value are the same, but for a section edited,
    then renamed (below), and for a row that one of the two asks about.
  - **What it does not reach, until someone gives `--was`.** The lines are read from N as it stands, green, and the
    command judges them, for as long as the clone holds the old commits:

    | What was done | The command |
    |---|---|
    | a branch squashed or rebased by its host, whose commits CI does not see as they were | `tessr check --was <branch>`, once the Default branch is pulled |
    | a squash whose message was missed, then put aside by `git stash`, `git reset`, `git switch` or a commit of a part of it | `tessr check --tree staged --was <branch>` |
    | a squash committed with `--no-verify` | `tessr check --was <branch>` |
    | a cherry-pick, `git am` | `tessr check --was <the last commit taken>`; for a patch, only where the clone holds that commit |
    | a rebase in a clone with no `post-rewrite` hook | `tessr check --was ORIG_HEAD` |
    | `git reset` to a commit the branch did not hold, such as `main` once it moved on | `tessr check --tree staged --was ORIG_HEAD`, just after the reset; else with the commit that `git reflog` shows before it |
    | a commit made with `--no-verify` after a `git reset`, or by hand while a `git am` is stopped | `tessr check --was <the commit left>` |
    | a line told after a `git reset`, whose correction a second reset took back | `tessr check --was <the commit that the notice named>` |
  - **What no `--was` reaches.** A revert writes lines that a commit of N's own history had removed: no commit is
    missing from that history, so no O brings them, and they mean what their Addresses hold now. A line never committed
    has no commit that says what it meant: carried over a `git pull`, by `git stash` or in the working tree, it means
    what its Address holds once committed. To commit before the pull lets the rebase tell it. The first commit of a
    repository, amended, and a history that `git filter-repo` wrote whole, share nothing with O and are not judged. A
    Citation of a draft that has no number yet keeps its own verdict.
  - **The message of a rebase is given once**, and a tool that hides a hook's output loses it. A record of the old tip
    in the worktree's git directory, which the next `tessr` command would print once and drop, is the way to a second
    telling; it is not taken, since it makes an answer depend on what the clone remembers.
  - **It is not the landing step.** The rule walks from N, commit by commit, as the rebased history stands. A section
    that the branch edits and then renames is followed there, and breaks in the one step of a merge: the line
    `tessr sync` writes for the landing covers that (below).
  - **The rule of a number's document is given the same O.** Where O is told, `check` gives its commits to every rule that
    reads a branch's history back, and that rule says what it makes of them: whose document holds a place (ADR-5.2) is
    one.
  - **What breaks if this is wrong.** With no rule, a rebase over an item inserted above a cited one turns every such
    Citation of the branch to its neighbour, in a tree where every check is green. With the old meaning imposed, an
    author who meant the new section is locked out of his own commit, and learns `--no-verify`.
- **Exact proofs are followed, as an exact file move is.** Along first-parent history, a cited node
  is followed when it is unchanged, moved with identical title and body, edited in place under the
  same title, or renamed in place with an unchanged, non-empty body, every body compared in its rooted form (below).
  Its verdict:
  - same title, or followed with the Address kept: resolves;
  - followed to another Address: `E-CITE-STALE`, with the exact fix, `tessr fix`;
  - anything else (title and body changed in one step, slot taken by another node, node removed,
    two exact copies), unless a confirmation or a section move covers the step: `E-CITE-IDENTITY`,
    with a named choice between `tessr fix renumber <from>=<to>` ("it moved") and `tessr fix confirm
    <address>` ("same section, renamed").
- **A node keeps the slot it holds in each commit.** A node unchanged at its Address continues as that commit's
  node, its slot included (its slug and ordinal, its label or its anchor), so a step that changes only the kind of
  slot, such as an anchor added, hands a later rename in place the slot the node then holds. Kept from an earlier
  commit, a stale slot made the first rewording of an anchored section a break, against the anchor's whole promise.
- **Bytes compare counted from the Entry's root** (decided and built on 2026-11-23). Every comparison of bytes the
  judge makes compares each side's rooted form: the body in R1 to R3 and in a node unchanged at its Address; the
  heading line, that line without its label span, and the body in a form step (below).
  - **The rooted form** of a node's bytes is their canonical form, with the opening `#` sequence of each ATX heading
    in them rewritten to `k − R + 1` signs. Only an ATX heading that the parse of the node's own document reads as a
    top-level block is rewritten, the node's own heading line included. `k` is that heading's level. `R` is the level
    of the Entry's root that the side's declaration gives: 1 for the document of a directory Registry, the Row form's
    `level` for a heading row of a File registry. The indentation before the sequence and every byte after it are
    kept. A setext heading, a heading inside a container block and a line of a code block stay as written.
  - **On a step whose two sides give one `R`, the rooted form compares as the bytes as written do.** Every top-level
    heading inside a judged body is deeper than `R`, so the rewrite is one to one there. Only a step that changes `R`,
    a change of storage kind or of a heading Row form's `level`, compares otherwise: the shift of every heading such a
    step writes (AC-126: `registry migrate` writes each heading of an Entry one level down) changes no rooted form,
    and a rename in place, an edit in place or a move made in the same step is followed as in a step of its own.
  - **The `<body>` of a `section` or `confirm` line stays the body hash as written**, of the node before the breaking
    step (below). A line keys one break at one step, whose bytes never change, so no line written before this rule
    covers less, and a line is checked by the same hash `tessr fix` writes.
  - **The rooted form is a function of what already keys the Derived index's records.** `R` comes from the storage
    kind and the Row form, which the `node-facts` record's key names, with the document's blob, and which the form
    tag of each step of a `lineage` record's key names, with the start node's body hash and heading-line hash: no key
    changes, and the records of each build live apart, so a record without the rooted hashes is never read by a
    build that compares them.
  - **Why counted from the Entry's root, not from the node's own level.** The root's level is the one offset a change
    of kind applies to every heading of an Entry: counting from it undoes that change and nothing else, so a section
    re-nested in the same step changes its rooted form as it changes its bytes in a commit of its own. Counted from
    the node's own level, a subtree moved to another depth would compare equal: the combined step would follow what
    the same change split into two commits breaks, and on a step that changes no kind the comparison would no longer
    be the bytes as written.
  - **What breaks if this is wrong.** Compared as written, one history gets two verdicts by where the citing line was
    written. With `## Beta`, holding `### Beta detail`, renamed in place in one commit of the first-parent chain and
    its Registry's storage kind changed in the next, a Citation of it written on the chain is `E-CITE-STALE` with
    its exact rewrite. The same Citation written on a branch forked before both is `E-CITE-IDENTITY`, `commit <sha>
    removes it`, since its introducing commit and its entry point are compared as one step (above). That message
    names the removal of a section `resolve` finds at its new Address, so `check` disagrees with `resolve`, and each
    such Citation is corrected by `tessr fix confirm`, one Address at a time, its line then kept in the moves file
    for good. Compared as rooted, the risk is a false identity: two sides that differ only by the offset between
    their roots' levels compare equal. That offset is exactly what a change of kind writes, and a node must still
    match by title or by slot, so the rule adds no match a step that changes no kind does not already accept. Across
    a change of kind it removes one: compared as written, another node of the same title whose body is the unshifted
    bytes, rather than the node's own shifted body, can match it by R1.
- **Each commit is read in the form it declares** (ADR-8.2, the form change). At a step whose two sides are read in
  different Document forms, a form step, a node is followed when its heading line, or its row, and its body are
  byte-identical in their rooted forms (above), to its Address under the new form, or when they differ only by the
  heading's label: the heading line with the span its own form reads as the label removed, on each side, the old
  form's on the old side and the new form's on the new, is byte-identical, and so is the body, and exactly one node
  of the new form matches. Any other node breaks there, unless a confirmation or a section move covers the step.
  A label written by hand into a heading is so proven; a heading whose text the same step also edits is not. A
  Citation of an Address the form moves is then `E-CITE-STALE`
  with its exact rewrite, never `E-CITE-SECTION`; its message names the step as every verdict does, `your change's
  form gives the Address <A′>` in the working tree and the index, `which the form commit <sha> (<author>) declares
  gives the Address <A′>` for a commit. When the step is a merge commit, the commit named is the merged side's, the
  first on its first-parent chain whose configuration declares the new form, the message adding `, brought by merge
  <sha>`: a branch that merged the default branch is never told that its own merge changed the form. That commit is
  the oldest of the unbroken run of the merged side's first-parent commits, ending at the merged parent, that declare
  the new form: the commit that set it, so a form set, undone and set again names the last setting. The merged
  parents are read in their order; when none declares the new form, the merge itself set it, and the merge is named,
  as a commit is, with no `brought by`. A commit off the
  first-parent chain, a merged branch's, is read in its own configuration too. A Row form change alone is no form step for a section's identity: a re-keyed row's nodes are
  matched by R1 to R3, and a node whose bytes are identical is followed in silence. A form step it cannot prove is a
  break like any other (ADR-8.2).
- **A step that relocates a Registry and changes its Document form is a form step** (decided 2026-11-23). The commit
  hook and `check` refuse the pair (`E-CHECK-FORM`, ADR-8.2), but history can hold it, made before that rule or
  without the hook. The Document forms the step's two sides are read in decide alone, whatever else the step changes:
  - A relocation that keeps the Document form is no form step, and neither is a change of storage kind that keeps it:
    the Row form and the heading-row reading such a change brings belong to the relocation (ADR-8.2), and its nodes
    are followed by R1 to R3, as AC-126 requires.
  - A relocating form step follows each node by the form step's rule alone. A Citation of a section the step carries
    byte for byte, or changed by its label alone, is `E-CITE-STALE`, its message naming that commit as `the form
    commit <sha> (<author>)`: the verdict the same change gives split into a relocation and a form change, and the
    Address `resolve` gives. A section whose heading or body the step also edits breaks there, `E-CITE-IDENTITY` with
    the named choice. A step that changes the Document form and the storage kind together is judged by the same rule
    (decided and built on 2026-11-23): the shift its change of kind writes into every heading (AC-126) changes no
    rooted form (above), so it proves or breaks no node by itself, and a section carried byte for byte but for that
    shift is `E-CITE-STALE`, as the same change split into a change of kind and a form change gives.
  - **Why the Document form decides.** R1 to R3 compare Addresses, titles and slots, which each form gives in its own
    terms: across two Document forms they prove nothing. Read as a relocation, the pair broke every section it cited
    with `E-CITE-IDENTITY` and a message that the commit removed a section it kept, and one history got two verdicts
    by how its commits were cut.
  - **What breaks if this is wrong.** Read as a relocation, every Citation of a section such a commit kept byte for
    byte is `E-CITE-IDENTITY`, corrected by hand one `tessr fix renumber` or `fix confirm` at a time where `tessr fix`
    rewrites it exactly, and `check` disagrees with `resolve` on where the section is. Read as a form step on any
    difference of Row form or storage kind, a change of kind alone becomes one, and every cited section of every
    migrated Registry that the same step edits in place, which R2 follows, breaks there, a verdict it does not get
    in a step that changes no kind.
- **A confirmation is recorded in the tree, in its moves file**, as a section move is (from a review of
  UG-8.4). `tessr fix confirm <address>` appends the line
  `confirm\t<address>\t<from-title>\t<to-title>\t<body>` to `.tessera/moves`, writes no Ledger and needs no
  remote; it is reviewed, reverted and abandoned with the change it confirms. Keyed by Address and titles, it
  survives a rebase; a merge commit or a squash keeps it covering its break with the lines `sync` writes on the
  branch (below, a branch writes the lines its landing needs). A Ledger's `confirms` record, written before this rule, is read by nothing
  (ADR-1.2, nothing kept for compatibility with what no release has carried).
  - **Why the Ledger held it.** A confirmation turns a refusal green with no rewrite in the prose, so a false one
    passes silently; on the Ledger it was at least outside the branch that benefits. But the Ledger write is
    reviewed by nobody, needs the network and has no undo, while a line in the tree is a line of the pull request:
    the reviewer reads it, and a revert removes it. A branch that never merges the confirmed change never holds the
    step the line covers, so nothing needs the confirmation outside the trees that hold it.
  - **What breaks if this is wrong.** On the Ledger, a mistaken confirmation is permanent and global, and a branch
    abandoned after confirming leaves a record that covers the same break on any later branch that makes it. In
    the tree, a false confirmation reaches the default branch only through a review that let the line pass.
- **Each section and confirm line carries the body it covers**, as its last field, `<body>`: the body hash of the
  node before the breaking step (the blob id of its canonical form, ADR-6.2's body identity). A line covers only a
  break of a node whose body before the step has that hash. So one Address and title reused, years later, by another
  section that moves elsewhere is another key: its line never conflicts with the old one, and the old line keeps
  covering the citations it always covered. Two lines conflict (`E-MOVES-CONFLICT`) only when their Address, title
  and body agree and their target Addresses differ, `-` counted as one, or name one section of another Entry under
  two titles, read through the Ledger's `map`: the same section, moved two ways. Two titles at one Address of the
  same Entry are two steps, a branch's walk and its landing for one, each line covering only the step that gives its
  title.
- **A branch writes the lines its landing needs** (*amended* on 2026-12-16). A merge commit and
  a squash read a branch's commits as one step (above, a commit off the first-parent chain is read where it enters
  the chain), while the branch's own check walks them one by one. A cited section the branch edits in one commit and
  renames in a later one, or renames in place and edits later, is confirmed or followed on the branch and breaks in
  that one step: the branch's `confirm` line holds the body before its own renaming commit, a body the one step
  never shows, and an exact rename followed on the branch has no line at all. So, as for a moved file (ADR-5.2, a
  relink travels with its branch):
  - The landing step is judged on the branch: with B the newest commit of the Default branch's first-parent chain
    that the Judged tree holds, the branch's commits after B are read as commits off the chain that enter it at the
    Judged tree, which is the step a merge commit or a squash makes.
  - `tessr sync` run on a branch appends, for each Citation the branch's own walk resolves or follows, with the moves
    lines the tree holds, and the landing step breaks, the line that step needs: `confirm` when the Address is kept,
    `section` when the branch followed it to another Address, its titles and `<body>` those of the landing step's
    break. Each line restates a proof the branch already holds, an exact step of its history or one of its lines,
    so that the proof survives the fold; it is never a guess. The validation of a draft runs `sync` on its branch,
    so a validated branch carries these lines as it carries its `relink` lines. A Provisional id in a line's `<to>` or
    titles stays as written, though the same `sync` grants it: a line never holds a final id before its grant, and
    every reader reads it through the Ledger's `map` (below).
  - A `section` line that a line of the tree contradicts (above: one section, two targets) is left out where `sync`
    itself rewrites the Citation to the new Address: the branch needs no line, and lands. A Citation of the old
    Address that the Default branch adds meanwhile then has none: `check` refuses it `E-CITE-IDENTITY` after the
    merge.
  - `tessr fix confirm` on a branch appends, after its own lines, the lines `sync` would write for the Addresses it
    confirms: a confirmation made once covers the branch and its landing.
  - On a branch, `check --tree staged` and the hook print a notice for each such Citation, `next: tessr sync`, and
    CI, which checks the pull request's merge commit, refuses it until the line is written.
  - A body edit after the break changes no line, the validation's rewrite of Provisional ids among them: a line
    holds the body before the breaking step.
  - **Why.** On 2026-12-16 a scratch repository showed it with no draft at all: a branch that edits a cited
    section's body, then renames it, passes `check` once confirmed, and its merge commit and its squash are each
    refused `E-CITE-IDENTITY`; a branch that renames in place, then edits, passes with nothing to confirm, and its
    merge commit and squash are refused the same way. The line the landing step needs, written on the branch,
    covered both landings, and still did after a later body edit.
  - **Not chosen.** Re-pinning the lines when a draft is validated: the validation's rewrite never touches the body
    a line holds, so the merge commit stays refused, and a branch with no draft is refused too. Excluding rewritten
    ids from the body hash: the bodies the two views compare differ in their text, not in ids, and the hash would
    gain a second canonical form. Judging a branch as its landing alone: every proof its history holds, an exact
    rename or move followed by an edit, would become a person's confirmation, which a false one passes silently, and
    ADR-5.2 decided the opposite for files. Walking a merged branch's commits on the Default branch: it reverses the
    one-step reading above, the verdict would depend on how a repository lands its branches, and a squash would
    still break while the merge commit's check passed.
  - **What breaks if this is wrong.** A branch's check judges the cited sections its change touches twice, its walk
    and the landing step. A repository that lands by rebase keeps lines its history never needs, and the moves file
    keeps every line. A Default branch that edits the section after B gives the merge commit another body before the
    step: CI refuses it, and the branch, once it takes in the Default branch, gets the notice again.
- **The moves file merges by union.** `.tessera/.gitattributes` holds the line `moves merge=union`, written with the
  moves file by the first command that creates it (`fix renumber`, `fix confirm`, `relink`, `adopt --provisional`, `mint
  --provisional`, `sync`, `registry migrate`), and never rewritten once it exists. Two branches that each append lines
  then merge with no conflict marker: git keeps both sides' lines. A line both sides wrote counts once, at its first
  occurrence. What a union can produce that the engine refuses is exactly what two people decided differently: two
  `section` or `confirm` lines for one Address, title and body with different targets, two `relink` lines for one id
  with different paths, neither an old line (ADR-5.2), each `E-MOVES-CONFLICT` at both lines, for a person to choose.
  The grant order of `draft` and `adopt` lines a union interleaves is the order the merged file states, which `sync
  --plan` shows before anything is granted. A repository whose root `.gitattributes`, or `.git/info/attributes`, sets
  another merge driver for that path keeps it: git's own precedence decides, and without union a merge of two appends
  conflicts as any text file does, its markers then refused `E-MOVES-LINE` until resolved.
- **The moves file is kept, not compacted.** A `section` or `confirm` line covers a break for every branch that
  will ever merge the step, so no time comes when it is safe to drop it; a line deleted makes its citations
  `E-CITE-IDENTITY` again, never another verdict. A `relink` line is different: once `sync` records it on the
  Ledger it is inert, and `sync` deletes it from the working tree when it records it, a deletion the user commits.
- **A section move is recorded in the tree, in its moves file** (RUL-153). `tessr fix renumber <from>=<to>`
  names where a broken section went: another Address, the Entry itself, or `-` for a section dropped on
  purpose.
  - It rewrites the working tree's refused citations and appends the line
    `section\t<from>\t<from-title>\t<to>\t<to-title>\t<body>` to `.tessera/moves`. It writes no Ledger and
    needs no remote. The line is keyed by Address and titles, as a confirmation is, never by a commit.
  - `check` reads the moves file of the tree it judges, and no other. At a breaking step, the lineage of
    the node at `<from>` with the title `<from-title>` continues at the node of `<to>` whose title is
    `<to-title>`. Each Citation of it is then `E-CITE-STALE`, with its exact fix, in every tree that
    holds both the step and the line.
  - A move to the Entry ends the lineage at the Entry: its citations are `E-CITE-STALE`, to the Entry's
    id. A move to `-` ends it there: its citations are `E-CITE-DROPPED`, naming the title they meant, and
    no rewrite is offered.
  - Two lines with one `<from>`, `<from-title>` and `<body>` and different targets (above) are refused
    `E-MOVES-CONFLICT`, located at both lines, and neither is followed. Of more lines, each names the first five others,
    in line order, then how many are left: `<target> here, another at line 2, 3, 4, 5, 6 and <k> more`. So it is for
    each kind of line that can conflict. Identical lines count once. A line written before `<body>` existed, with five
    fields, covers its Address and title whatever the body.
  - A line covers only the trees that hold it. A move recorded on a branch that never lands changes no
    verdict elsewhere, and a move reverted with its commit is gone. Deleting a line makes each Citation it
    covered `E-CITE-IDENTITY` again, never another verdict, except a line that covers a form step: deleting it
    leaves that step unproven, read as such a step is (above).
  - `sync` rewrites every `E-CITE-STALE` Citation of its working tree that has one repair, as `tessr fix` does.
  - The moves file is no configuration: it is read from the Judged tree, never from the default branch,
    and a change to it never changes which configuration judges a tree.
  - Every Address of the moves file is read with each former prefix of its Registry as the declared one
    (ADR-1.2), so a prefix change orphans no line, and an Address of a `section` line written with a Provisional id
    is read through its Registry's Ledger `map` once the map holds it (ADR-2.2), so a grant orphans no line either.
    A `draft` line's Provisional id is no Address and is read as written, never through the map: it names the draft
    `sync` grants in its turn, and `sync`, resuming after a grant that stopped part way, finds the draft by that id,
    the line being deleted only once its draft is granted. `fix renumber` takes a
    draft's Address as `<to>`, its citations rewritten to it and its line written with it; before the grant it
    leads to the draft's node in a tree that states the draft, and covers nothing in a tree that does not.
    The file is outside the Citation scope: a former prefix or a Provisional id in it is never a finding, and no
    rewrite touches it.
    - **Why read through the map rather than have `sync` rewrite the line.** A line on another branch, or in a
      clone that never runs that sync, would still name the Provisional id after the grant, and nothing would
      rewrite it there; read through the map, every copy of the line stays valid wherever it is, as a former prefix
      keeps every line valid. A rewrite would add a second writer of the file for a case the reading already
      covers.
    - **What breaks if this is wrong.** Refusing a draft target, a restructure that moves sections into a chapter
      not yet granted (the UG-20.1 split: about 255 citations) takes two landings, the chapter first, its sections'
      citations left `E-CITE-IDENTITY` meanwhile; and read through nothing, every line naming a draft would cover
      nothing from the grant on, its citations `E-CITE-IDENTITY` again.
- **A verdict takes nothing from git's environment.** An answer about a tree is the same bytes whatever git's settings
  and pathspec modes say to the user's own commands, and whichever command started the engine:
  - `log.showSignature`, `log.diffMerges`, `i18n.logOutputEncoding` and `i18n.commitEncoding`, set in any file git
    reads, by `GIT_CONFIG_COUNT`, or by `git -c`, which reaches a commit hook as `GIT_CONFIG_PARAMETERS`;
  - the pathspec modes, `GIT_LITERAL_PATHSPECS`, `GIT_GLOB_PATHSPECS`, `GIT_NOGLOB_PATHSPECS` and
    `GIT_ICASE_PATHSPECS`, which `git --literal-pathspecs commit` and its like also hand to the hook.

  A command that answers about objects finds none of them in the object view (ADR-29.2.5). For a command that runs in
  the clone, each is fixed in the environment, so no process gains an argument, but for the merge form a listing needs.
  So is `core.commitGraph`, always `false` (ADR-29.2.5). Every other setting still reaches a command that runs in the
  clone: one set in a file as the file stands, and one given by the environment as the command that started the engine
  gave it. A credential helper given with `git -c` serves the fetches of the engine that command starts, and does not
  reach an engine already running.
  - **What breaks if this is wrong.** With signed commits and `log.showSignature`, git prints the verification among the
    fields read; another output encoding changes an author's name; a pathspec mode changes which files a listing names.
    The hook then judges, or refuses to judge, by how the commit was typed.
- **Messages speak at commit time to the commit's author**: "your change" in the hook and the
  working tree, `commit <sha> (<author>)` on a commit.
- **A cited node's history crosses a relocation, and a Citation older than the history Tessera can read is never
  judged by the present tree alone.**
  - The Entry's chain, walked back from the Judged tree, continues across a step that changes its Registry's storage
    declaration (a relocation, ADR-8.2): at that step it continues at the Entry's path under the declaration before
    the step, found as binding finds it (an exact move from the former storage, ADR-5.2), and walks on there. The
    relocation's step is a move like any other, and the nodes it moves byte for byte are followed in silence; one
    that also changes the Document form is a form step (above).
  - At a step where names changed hands, two files that shift or exchange their names (ADR-5.2), it continues where the
    Entry was. Where the Entry moved with its document, that is the path that held the document before the step. Where
    the number stayed as it stands, it is the Entry's own path. The record of the Ledger tells the two, and the `relink`
    lines tell them where it does not know the document (ADR-5.2). A merge that brings the change of names is such a
    step.
  - The meaning of a Citation is read at its introducing commit, in the configuration that commit declares, whether
    or not the chain reaches that commit. When that commit's tree holds a node at the Address and the chain does not
    reach it, the lineage breaks at the chain's oldest step: the Citation resolves if the node at its Address now
    has the title it had then, and is `E-CITE-IDENTITY` with the named choice otherwise. Only a Citation written
    before its Address held any node, in a tree read in its own configuration, keeps the rule for an Address that
    never held: it resolves where the Judged tree holds the Address, `E-CITE-SECTION` where it does not.
  - **History this build cannot read is never judged as if it were absent** (amended on the implementation's
    findings). A build judges with a configuration of its own
    schema alone (ADR-1.2). In history, and at a foreign tip (ADR-33.2.3), it also reads a configuration of every
    released schema (AC-614; decided, not built).
    - **A released schema** is one that a version of `tessr` on the package index has carried, a development version
      included, since a user can install it. Schema 14 is the first, in 0.1.0.dev1 to 0.1.0.dev6. A schema no release
      has carried gets no reader: only the history of Tessera's source repository holds one.
    - **The reader of schema N** is one mapping, from a configuration of N to the same configuration as this build's
      schema spells it. The build that raises the number carries it, and no later build drops it. For 14 it changes the
      number alone, since schema 15 accepts every key of 14 (AC-593). A mapped configuration is then read as any
      other: a defect in a key the arms after C1 read leaves the commit unreadable. Every reader of a commit's
      configuration maps it, the one that finds what a repair is judged with (ADR-8.2) and the one that finds what `tessr
      setup clear` removed (ADR-13.2) included.
    - **It never reads the tree a build judges, but for the base of `--changed`** (ADR-8.2). The Judged tree and the
      Desired state are still of this build's schema, and a file of another one is refused at its `schema` key. The base
      is judged only to tell which findings were there before a change: with its configuration as this reader maps it,
      by this build's rules.
    - **What breaks if this is wrong.** Without the reader, every Citation written before a bump has no history this
      build can judge, so the bump needs an identity baseline only the older build can verify, and a user who has only
      the new one goes round between two refusals. A mapping that changes what a key means would read an old section
      wrongly in silence, so a mapping is proved by one history judged by a release of the old schema before the bump
      and by the new build after it, verdict for verdict (AC-614).
    The **readable boundary** of a Citation is the oldest commit of the Entry's chain from which every commit to the
    Judged tree declares a configuration this build reads; when none does, it is the Judged tree itself. It is a commit
    of the chain, so when the chain starts after the oldest such commit (a move and an edit relinked in one step,
    say), the boundary is the chain's oldest step; and the document read at the boundary is the Entry's file on the
    chain there, never a path the chain does not give at that commit. Before a chain can start, the Entry's own
    recorded locator never stops it: the step that moved the file there, which `tessr sync` then recorded, is
    followed back as UG-9.2's rule says, whose bar is another row's path, not the Entry's. Only a Citation whose
    introducing commit this build cannot read is ever `E-CITE-HISTORY`: one written in a readable commit before
    the chain's oldest step is judged by the rule above, its meaning read at that commit and its lineage broken at
    the chain's oldest step, never `E-CITE-HISTORY`. A Citation
    introduced before its readable boundary, whose meaning would be read in a configuration this build does not read
    (a schema no release has carried, or a file a defect leaves unreadable), is neither `OUTSIDE` nor resolved by the
    present tree: it is **`E-CITE-HISTORY`**, exit 1, located at the Citation, one verdict of C4, ignorable by name.
    - **What a commit declares.** A commit declares a configuration this build reads when its
      `.tessera/registries.toml` is readable as UGD-7.1 defines it for `check` itself: it parses as TOML, declares
      this build's schema or a released one (above), and holds no schema defect (`E-CONFIG-SCHEMA`, UG-15.3) in a key the arms after C1 read. A
      file that fails any of the three, unparsable included, is history this build cannot read: its meaning is never
      guessed. A schema defect in a key no arm reads, such as one in the `[mcp]` table, and a rule of S1–S14 broken
      (`E-CONFIG-SEMANTIC`, UGD-15) leave it readable: C2–C4 judge with that configuration (UGD-7.1), so the build
      reads it, and one definition of readable serves the run and the history (decided on 2026-11-13). A commit whose tree holds no `.tessera/registries.toml`, as in the history before
      the repository adopted Tessera, declares no configuration of its own: it is read in the configuration of the
      oldest commit after it, on the first-parent chain to the Judged tree, whose tree holds one (the Judged tree's,
      when none does), and is readable when that one is. A Citation written before the adoption thus has its lineage
      followed in the configuration the adoption declared: neither judged by the present tree alone, which is the
      guess this clause removes, nor refused for history Tessera never wrote, which would make every adopter's older
      Citations `E-CITE-HISTORY`. Every schema Tessera has declared, 1 to 9, holds that file, so no commit of an
      earlier schema is taken for history before the adoption.
    - **A boundary in your change.** When no commit to the Judged tree is readable, as with a bump from a schema no
      release has carried in the staged or working tree, the boundary is the Judged tree, read in the configuration
      C2–C4 use (UGD-7.1); a `confirm` line written there carries the body the Judged tree holds. A bump staged on an
      identity baseline (below) meets no such Citation: the identity baseline is carried to the bump's own tree, and
      every line it covers is read there.
    - Its message: `<A> was written at commit <sha12>, before commit <bsha12>, the oldest whose configuration this
      build reads; at <bsha12>, <A> holds "<title>"`, or `holds no section`, which says that the Entry's file on the
      chain at the boundary holds no node at `<A>`; with the boundary at the chain's oldest step, newer than the
      oldest readable commit, `before commit <bsha12>, where the history Tessera follows for <id> starts` in place
      of `the oldest whose configuration this build reads`; with the boundary in the staged or
      working tree, `<A> was written at commit <sha12>; this build reads no configuration older than your change; in
      your change, <A> holds "<title>"`, or `holds no section`; `expected` `a Citation whose meaning
      its history gives`; `found` `a line older than the readable history`; `next` `if it meant "<title>", tessr
      fix confirm <A>; else cite the section it meant`, or, with no section there, `cite the section it meant`.
    - **Re-affirming it.** `tessr fix confirm <A>` takes these Citations as it takes a break at `<A>`, and appends to
      the moves file, as every confirmation (ADR-6.2, a confirmation is recorded in the tree), the line
      `confirm\t<A>\t<title>\t<title>\t<body>`: the title the node at `<A>` holds at the boundary, written twice,
      and that node's body hash there, the body field's one definition (the body before the step, the boundary
      being the step). It writes no Ledger and needs no remote. A line whose two titles are equal confirms no
      rename: a node that keeps its title at its Address is followed with no confirmation, so no break ever asks
      for such a line, and its key is free to mean this: the Citations of `<A>` written before the readable
      boundary meant the node of that title and body there. The body field holds it to that one node, as it holds
      every line: an Address and title another section reused later is another key. With it, the lineage is
      walked from the boundary as every lineage is: it resolves, is `E-CITE-STALE`, or is `E-CITE-IDENTITY`, as
      the history since the boundary says. Rewriting the citing line re-affirms it too (RUL-27): the new line
      means what it names. `fix confirm` takes several Addresses in one invocation and appends one line per Address
      and title, in the order given.
    - **The pass, for history no build reads and no identity baseline covers, and how it avoids a bulk false pass.**
      A confirmation here vouches for the stretch of
      history no build reads, from the line's introducing commit to the boundary; the history since the boundary
      is judged by `check` itself once the line is written. So a triage that compares the boundary with today
      checks what `check` already checks, and nothing of the unread stretch. The pass compares the unread stretch
      instead, by a script of the pass, never shipped: for each finding it reads the Entry's document at the
      introducing commit (git reads every commit's bytes, whatever its configuration), the path given by the
      relocation's rename, and the heading at the cited Address, and compares that title and body with the
      boundary's. Equal title and equal body: `tessr fix confirm <A>`. Anything else, a title changed even in case, a
      body edited, no heading found: a person reads the citing line in its introducing commit and either confirms
      or rewrites the Address. The pass lands as one commit with its moves lines and rewrites, reviewed as one.
    - **Why a finding.** A historical reader for schemas 1 to 8 would be code kept for good to serve one
      repository's past; following an exact byte-identical move without the old declaration is the guess this
      clause exists to remove, since a byte-identical file in another folder need not be the same Registry's Entry.
      A finding asks the one person who can know, once.
  - **What breaks if this is wrong.** A chain that stops at a relocation, or at a configuration it cannot read,
    leaves every older Citation judged by whatever its Address holds today. Measured on a throwaway
    clone of the default branch on 2026-11-11: 452 of 4 004 section citations are judged so, 444 `UG` citations
    stopping at a relocation of 2026-10-27, 4 at one of 2026-11-10 and 4 `AC` citations at another of 2026-10-27, all
    relocations made under schema 6. The UG-19.2
    restructure was the first change to shift one: `renumber` rewrote the 34 citations `check` refused and left six
    of those older ones pointing at the section that took their Address. Under this clause each of the 452 is
    `E-CITE-HISTORY` on the default branch once the build lands, so the landing carries their settlement, done once:
    the `confirm` lines and the rewritten lines in the landing commit, so the default branch never sees them red.
- **An identity baseline bounds the history a Citation's judgement reads** (decided on 2026-11-13: history
  needs a point behind which nothing is read). The configuration may declare `[identity] baseline = "<commit>"`: a
  first-parent commit D of the default branch at which every Citation with segments resolved. The judge reads it at
  C, the effective identity baseline, D advanced across the commits that touch no judged path (below).
  - **What it covers: the lines C holds.** The attribution runs with C as its boundary, `git blame ^C <tip>`
    (UG-19.2). A line git credits to C itself was present at C. A line git credits to another boundary commit, an
    ancestor of C reached through a branch forked before C, may have been present at C all the same: git aligns a
    merge with its first parent by a diff, and a merge that reorders a block reads a line C holds as changed and
    passes it to the branch (measured on this repository, its baseline at the first commit of schema 9: 274 of 304 findings were such
    lines). So before anything else is read for it, such a line is looked for in C's blob of its file, at the path it
    has in the Judged tree: when that blob holds a line of the same bytes not already taken, it is taken and the line
    is C's, every identical line counted once, those git credits to C first, then the others in file order. Every
    line C holds is judged as introduced at C, its meaning the node its Address holds at C, its lineage walked from C
    to the Judged tree, and nothing before C is read for it, not even a second attribution. A line C does not hold
    keeps its own introduction, found by the same attribution with the newest earlier identity baseline below its
    boundary commit as its boundary. Not chosen: `blame --first-parent`, which credits every line a merge brings to
    the merge itself, so a branch's old line would be read as written at the merge, the merge case lost; and git's
    move detection (`-M`), which misses lines under its length threshold and changes every attribution, baseline or
    not. **Accepted limit:** two lines of the same bytes in one file are one line to git and to this rule; a branch
    line written, before C, with the very bytes of a line C holds is C's. That is the merge case: a branch forked before C keeps a
    line citing `UGD-7.1` while the default branch, before C, moved that section and rewrote its own copy of the
    line; the branch's line is not C's, and is judged from where it was written. A line of history credited to C is
    resolved by its Address alone, as a whole-Entry Citation is: history is never a finding, and C is verified
    without its history.
  - **Verified when declared, by the gate.** A tree whose configuration declares another identity baseline than the Desired
    state's is refused **`E-CHECK-BASELINE`** (exit 1, at `.tessera/registries.toml#identity.baseline`, before
    C2) unless D is a first-parent commit of the default branch the Desired state is read from, D descends from the
    Desired state's identity baseline when it has one, D is readable as this clause defines it or carried (below), and
    `check --tree D`, judged as it judges that commit, judges D's citations and gives none with segments outside the
    records the verdict `E-CITE-STALE`, `E-CITE-IDENTITY`, `E-CITE-DROPPED` or `E-CITE-HISTORY`, ignored or not. A D
    whose own tree `check` cannot judge is refused, even where D is readable or carried. A D of an older schema is one,
    a released schema included: a build reads that schema in history, and judges no document of it but for the base of
    `--changed`, by this build's rules (ADR-8.2). Only `[identity] vouched` waives this check (below). That one check, bounded by the current identity baseline, is the
    declaration's whole cost. The tree that declares it is judged with it at
    once, as a tightening is: C1 has verified it, or accepted its waiver, in that very run, so nothing unverified is
    read, and the commit that lands it, the first baseline of a history no build reads among them, passes its own
    gate. Landed, the identity baseline is the Desired state's, trusted
    as the rest of it is, and never verified again.
  - **Advanced automatically across the commits that touch no judged path.** For a Judged tree J, C is the newest
    commit of the default branch's first-parent history from D to the Desired state's commit that is an ancestor of
    J and such that, over every commit reachable from C and not from D, a merge's branches included, not only its
    first parent: each is a descendant of D (`git rev-list D..C` lists exactly what `git rev-list --ancestry-path
    D..C` lists), and each, read against every one of its parents, either changes no judged path, or changes no
    judged path but `.tessera/registries.toml` and leaves the node keys equal: the Registry set, `[global]`, `citations.exclude`,
    every Document form and every storage declaration, compared as plain TOML as `E-CHECK-BUMP` compares them
    (UGD-7.1). The second kind is the commit that declares D, a bump, or a policy change: it changes no citing line
    and no node, so it is crossed as an untouched commit is, and the advance passes the declaration itself.
    - *Amended* on 2026-12-13 (RUL-213, point 2): **the files outside the judged paths
      ride with the configuration.** The second kind reads the judged paths a step changes, never every file: a step
      that changes `.tessera/registries.toml` with the node keys equal and, beside it, only files outside every
      judged path is crossed. Each half is crossed alone for its own reason, a file outside the judged paths holding a
      Citation's line and never its meaning, so their union is too. Before it, the second kind changed no file at all
      but the configuration, and a bump committed with its tool, its build or a workflow's pinned version, was
      refused `E-CHECK-BUMP` whatever its baseline.
    The **judged paths** are: every Registry's storage path as the configuration at D declares it, a directory
    Registry's folder and a File registry's file, the Global registry's files included; everything
    under `.tessera/`, the configuration and the moves file included; and every `.gitattributes` file, wherever it
    stands, since attributes decide the bytes a document is read as (UGD-8.3). A file outside them that holds a
    Citation is not a judged path: a Citation's own file holds its line, never its meaning. Every commit between D
    and C, on any branch merged there, then holds the judged paths as D holds them, so a line written in one of them
    means at its introduction what it means at C; and since every history of C older than D passes through D, a line
    C holds that none of them wrote is a line D held, which means at C what it meant at D. Judging from C gives what
    judging from D gives, and nothing needs verifying. Both conditions are needed. A merge of a branch forked before
    D brings lines that D never held and that were written against judged paths as they stood before D, the merge
    case, so it stops the advance even when it changes only a citing file against its first parent: crossed, git
    would credit the branch's old line to C and resolve it at the section that took its Address. And a branch
    forked after D that edits a document, cites it, then reverts the edit merges with no judged change against its
    first parent, yet its line was written against the edited document; reading each of its commits against every
    parent stops the advance there. An octopus merge is read the same way, every parent's branch at once. A
    cherry-pick of an older line onto a branch forked after D writes that line in the cherry-pick's commit, where
    git credits it, as it would with no baseline (the accepted limit below, RUL-27). It costs one path-limited `git
    log -m` and one ancestry comparison over the commits since D, and it moves with every commit that leaves the judged paths alone, with no action
    of anyone. Moving the identity baseline past a commit that changes a judged path stays a declared line, verified
    as above.
  - **It changes no verdict it covers but two, and both are stated.** At a verified C, each covered line's lineage
    from its introduction reached the node its Address holds at C, so walking from C gives the verdict the whole
    history gives. The two differences: a line that resolved at C by the rule for an Address that held no node
    when it was written is now followed from C's node, a tightening; and a line of history is resolved by its
    Address. And no covered line is `E-CITE-HISTORY`, which is what an identity baseline is for.
  - **Carried over a bump, so a bump costs one line, never a pass.** C is read at its read point: C itself, or the
    Judged tree when it is reached from C by steps the advance would cross, each of the second kind above or
    touching no judged path: the staged or working tree of a HEAD that is C, and a commit whose first parent is C,
    a bump committed on a branch that has not landed, as much as a bump staged. A
    line present at C is present at the read point and means the same there, and this build reads the read point
    even when C's configuration, or D's, is of a schema it does not read. A bump from a released schema needs none of
    this (AC-614; decided, not built): its history is read, so each Citation is judged through it, with a
    baseline or without. A bump from a schema no release has carried
    is refused `E-CHECK-BUMP` when the Desired state declares no identity baseline, or when its effective identity
    baseline C, advanced as above, does not reach the bump's tree as its read point, its
    `next:` to declare the identity baseline at the default branch's tip with a build of that schema, the only one that
    can verify it, land that alone, and stage the bump on it. A bump so staged meets no `E-CITE-HISTORY`. A
    bump that changes the identity baseline is refused from every schema. Where the bump alone would pass, the `next:`
    lands it first, then the baseline, which names the landed bump or a later commit: the new build verifies a baseline
    by judging its tree, and verifies none of an older schema.
    - **The refusal guards a read point this build reads, and a read point it cannot read is refused** (RUL-213, points
      3 and 8). From a schema no release has carried, a bump that also changes a judged path beside its configuration
      stops the advance, so once it lands C stays on a commit of the schema before it. A
      Citation with segments that C holds is then `E-CITE-HISTORY`, as a line older than its readable boundary is,
      never resolved unread: C covers a line only at a read point whose configuration this build reads. The bump's refusal
      is what keeps a gated history from reaching that state.
  - **Past a judged path, moved by a reviewed line, its candidate named automatically.** Not chosen: (a) a ref the Action writes when the
    default branch's check passes: the Action would hold a token that writes `refs/tessera/*`, a secret the gate never
    needed (ADR-14), Local mode has no Action, and the ref would be one producer certifying itself outside every diff
    and review, so a wrong one re-anchors every older Citation in silence. (b) the newest passing commit, recomputed:
    deterministic, but a fresh clone, which every CI run is, recomputes it from the root, the cost an identity baseline
    exists to remove, and since an identity baseline tightens and reads records by Address, moving it is a change of
    meaning, which a person reviews. Chosen: (c), the declared key, one line in a commit the gate verifies, two
    producers, the person who declares and the check that proves. What is automatic is the advance across commits
    that touch no judged path (above), which needs no proof, and the candidate: `check`'s
    `--json` names `baseline_candidate`, the judged commit, when it is a first-parent commit of the default branch
    that would verify, at no cost beyond the check itself, and the Action prints it as a notice.
  - **Determinism.** D is a key of the Desired state, whose commit the stamp names (`configuration: default branch at
    <sha12>`), and C is a function of D, that commit and the Judged tree, whose commit the stamp's coordinate names,
    over git history those commits fix; the Ledgers the stamp names are read alike from C or D. So equal stamps give
    equal C and equal answers, and moving D, or a new commit on the default branch that moves C, is a new stamp.
    `--json`'s `configuration` adds `baseline`, `{"declared", "effective", "read_at"}`, `null` with none; the text
    stamp is unchanged. Every derived-index record attribution or an Entry's chain feeds is keyed by the read
    point.
  - **Cost.** Attribution and the chain walk read the commits from the read point to the Judged tree, and, for a
    line credited to another boundary, its branch's commits since the newest identity baseline below its fork: O(commits
    since the identity baseline), never O(history). With no identity baseline declared, nothing changes: history is read to the horizon (below), or to its
    root.
  - **Ancestry of C is read in one listing per request, never one process per commit.** Whether
    C is an ancestor of a line's introducing commit was one `git merge-base --is-ancestor` per distinct
    introducing commit since C. Measured on a throwaway clone of this repository on 2026-11-15 (the declared
    baseline and C two commits of 2026-11-14), a warm `check --tree default`: 11 such processes of 97; after 300 more first-parent
    commits each adding a whole-Entry Citation to an Entry, still 11 of 97 (1.5 s); after 100, then 200, more each
    adding a section Citation, 111 of 197 (2.2 s) and 211 of 297 (4.0 to 6.4 s): one process per commit that
    introduced a section Citation since C, about 1.7 ms each on Linux, more where a process costs more. The advance
    across untouched commits does not bound it: in a repository whose commits edit its documents, it stops at the
    first one, as it did here two commits after the declared baseline. So for a Judged tree whose commit is T, the commits of
    `C..T` are read once, in the `git rev-list --parents C..T` the read point is found with, and the commits that
    descend from C, exactly what `git rev-list --ancestry-path C..T` lists, are derived from it: a commit of the range
    descends from C when one of its parents is C or descends from it, since a parent outside the range is C or one of
    its ancestors. An introducing commit among them has C as an ancestor; one of `C..T` not among them has not; any
    other, which the attribution of T's lines never gives, is asked of `git merge-base`, so no answer depends on where
    the commit came from. Two processes per request and C, that listing and the advance's path-limited one, whatever
    the commits since C; the walk inside git stays O(commits since C), the cost this section accepts.
  - **No nudge to move the identity baseline.** Moving D stays a reviewed line (above), named by `check --json`'s
    `baseline_candidate` and the Action's notice. With ancestry read in one listing, commits since D cost git's own
    walks, not processes per commit, so a repository that moves D rarely pays no cost a nudge would remove, and a
    notice printed on every local check would nag where the advance never moves.
  - **What breaks if this is wrong.** An identity baseline that covered a line C did not hold, the merge case, would resolve
    a moved section's old Citation at the section that took its Address, the UG-19.2 failure; so coverage is git's own
    credit to C, never a date or an ancestry test. An identity baseline declared without its verification launders every
    break before it into a pass. With none, the walk grows with history (the cold first judgement of a
    5 000-commit corpus cost 6 to 9 minutes on 2026-10-28), and every pre-release bump costs a pass of every
    Citation written before it. An advance across a judged path's change would read a moved or rewritten section
    at C as if D had verified it; so the judged paths include every input of a node, `.gitattributes` among them.
  - **This repository's first identity baseline is vouched for by a ruling** (decided on 2026-11-13). Its history
    before the first commit of schema 9 (2026-11-07) is read by no build, so no commit of it verifies until its `E-CITE-HISTORY` findings are settled. The
    six Citations UG-19.2's first restructure left pointing at the section that took their Address no longer do: the
    UG-19.2 restructure of 2026-11-13 rewrote them. The identity baseline is declared at the default branch's tip the
    build lands on, in a commit whose configuration also holds `[identity] vouched = "<RUL-n>"`, the
    ruling that records it. Why the tip, not that first commit: judged with no identity baseline, the tip's 1 658
    findings are all `E-CITE-HISTORY`; judged from that commit, with a line it holds credited to it (above), the
    readable stretch to the tip holds 30 `E-CITE-HISTORY`, lines that branches forked before it brought in later and
    it never held, and one `E-CITE-IDENTITY`, `service.py:1074` citing `UGD-5`, a real change of meaning, which the
    landing rewrites before the declaration. So the waiver vouches for the history no build reads and for those 30
    branches' lines, never for a break in the readable stretch. `E-CHECK-BASELINE` waives its lineage test for that one declaration,
    and only while the Desired state declares no identity baseline and `<RUL-n>` resolves to a ruling; every other
    condition holds. The next declaration removes `vouched`, and one that keeps it, or a `vouched` beside a Desired
    state that already declares an identity baseline, is refused `E-CHECK-BASELINE`: the waiver covers one commit.
    What it accepts: every other line the history before it left wrong, among the 452 that cross the relocations
    made under schema 6, is read as resolved from then on.
- **A Registry's sections are judged from its adoption on** (built on 2026-11-17, the horizon on 2026-11-18; RUL-162.2). Tessera promises that a
  reference cannot rot from the moment it is adopted, not before: a project held to the meaning a section had before
  anyone adopted Tessera would answer for promises nobody made, as a private repository's 438 `E-CITE-IDENTITY` on 65 sections
  renamed before adoption showed.
  - **The adoption commit, derived, never stored.** A_K, for a Registry K, is the first-parent commit of the default
    branch, as the Desired state names it, whose configuration declares K while its first parent's does not, the
    newest such commit when K was withdrawn and declared again: the commit that started the unbroken run of
    declarations of K ending at the Desired state's. It is read by one path-limited `git log --first-parent
    --format=%H -- .tessera/registries.toml` and one batch read of those commits' configurations, newest first,
    stopping at the first that does not declare K, and kept in the Derived index by the Desired state's commit and K.
    No Ledger records it, so two remotes holding one declaration still write byte-identical initial Ledger commits.
    A_K behind S is S: nothing behind the start is read. A configuration this build cannot read, one that does not
    parse included, neither starts nor ends the run: the walk passes it, and the stretch it covers is judged by the
    readable boundary's clause, so `E-CITE-HISTORY` stays where it was. When the walk reaches a shallow boundary, or a
    graft, before the run ends, A_K is unknown: the floor holds S and C alone, and a Citation whose
    judgement needs the history beyond the boundary is `E-RESOLVE-SHALLOW`, exit 2, as before, never judged from a
    guessed A_K.
  - **The floor of a Citation.** A Citation of an Entry of K, or of one of its sections, is judged with the floor
    F = the newest, in the default branch's first-parent order, of the horizon S (below), the identity
    baseline's effective commit C (above), and A_K; each is a first-parent commit of that branch, or absent. Every
    line F holds is introduced at F, its meaning the node its Address holds at F, as for an identity baseline, and
    nothing before F is read for it. So a Citation that resolves at adoption is taken as resolving there, and every
    rename after adoption is judged as before. A line written before F that F does not hold keeps its own
    introduction, with F as its boundary as the identity baseline's rule gives.
  - **How the three compose.** S bounds every read and changes verdicts on purpose; C is declared and verified and
    preserves verdicts; A_K is set by the adoption, unverified, and covers only citations of K. Taking the newest
    keeps each one's promise: nothing behind S is read, nothing C verified is read again, and nothing before K's
    adoption is held against it. A declared identity baseline newer than A_K governs; one older governs only the
    registries adopted before it.
  - **In a projection, and on a branch forked before the adoption.** A Judged tree that does not contain A_K, a
    declaring commit not yet landed or a branch forked before K was declared, stands for A_K itself: every Citation of
    K is judged at the Judged tree, resolving or `E-CITE-SECTION`, never `E-CITE-IDENTITY`, which is what its merge
    will give while the default branch has not renamed the section. In a tree that contains A_K, a line git credits to
    a commit that is neither A_K nor one of its descendants, a line a branch forked before the adoption brought in, is
    introduced at its entry into the first-parent chain, the commit `git blame --first-parent` credits for it, so
    nothing written before the adoption is held against it, and every rename after its entry is judged.
  - **Unreadable history stays unreadable.** The floor never makes readable what this build cannot read: when F is
    older than a Citation's readable boundary, as when K was declared under a schema this build does not read, the
    stretch from F to the boundary is judged as the readable boundary's clause says, `E-CITE-HISTORY` included. So
    `E-CITE-HISTORY` keeps its one meaning, a line written after a Registry's adoption and before the history this
    build reads.
  - **What breaks if this is wrong.** Judged from the root, an adopter's first `check` holds every rename its history
    ever made against citations nobody can now prove, and the only remedies are hundreds of `tessr fix confirm`
    lines or an identity baseline declared over a tree its verification refuses.
- **The horizon: a commit behind which no read of Tessera looks** (built on 2026-11-18, but for an Entry's chain of
  moves, whose walk still starts at the root and gives the same verdict once every Ledger is caught up to S; RUL-158,
  RUL-159, named by RUL-169.2). History wins by default: a number a deleted file stated stays taken
  (ADR-5.2). A team that wants its numbers to start again, or its history to begin after a past it does not own,
  moves the repository's one horizon forward, and it never goes back.
  - **One rule, one key.** `[horizon] start = "<commit>"` names a first-parent commit S of the default branch. No history
    read of Tessera looks behind S: identity attribution and lineage walks (a line older than S is introduced at S, its
    meaning the node its Address holds at S), the readable boundary (no commit behind S is read, so none is history
    this build cannot read), an Entry's chain of moves (it starts at S), a Temporary registry's removal (a deletion
    behind S is known only from the Ledger), an Entry shape's rollout baseline (never behind S), the first adoption's
    removal read (ADR-5.2), and the Reset floors (ADR-13): a floor whose purge read a commit at or behind S is not
    read. Absent, S is the root, and every read is as before. There is no start per Registry: the registries cite one
    another, so they share one past (RUL-158.2). The key is new, so it arrives with a schema bump, which lands alone
    (ADR-1.2).
  - **Not the identity baseline, and why two keys** (accepted, RUL-158.2). The identity baseline D preserves verdicts:
    it is verified so that reading from it changes none, and a team moves it often, at each `baseline_candidate`, to
    bound the cost of `check`. The horizon changes verdicts on purpose: numbers it leaves behind are free again
    for a Ledger created after it. Made one key, every advance for speed would also forget, and a Registry declared
    months later would find the deleted documents its history must record already behind the horizon: the private
    repository's case of ADR-5.2, `E-CHECK-LEDGER` at every Citation of a drained design note, back by a routine move. So D descends
    from S, and S moves only by a reviewed decision to forget.
  - **Moved by `tessr setup horizon <commit> [--plan]`** (ADR-26.2.22). It writes `start = "<sha40>"` under `[horizon]`
    in the working tree's configuration, after the checks below, prints what the move frees, `wrote the working-tree
    configuration (not committed)`, and the `next:` that commits and lands it; `--plan` prints the same and writes
    nothing. A working tree whose configuration differs from the default branch's otherwise is refused
    `E-HORIZON-MIXED`, its `next:` the landing of that change first, since a move lands alone.
  - **Verified when declared, by the gate.** A tree that moves the start is refused **`E-CHECK-START`** (exit 1, at
    `.tessera/registries.toml#horizon.start`, before C2) unless: S is a first-parent commit of the default branch; S
    descends from the current start (below); the identity baseline, when declared, descends from S; `check --tree S`
    passes the identity baseline's verification at S; and every Ledger is caught up to S, every move, relink and
    removal that S's first-parent history proves being recorded by `tessr sync` (`next: tessr sync`). A move lands
    alone: anything else in the same commit is refused `E-CHECK-START`, its parts named in ADR-8.2's order, the move
    last.
  - **Never back** (RUL-158.3). A move to a commit that does not descend from the current start is refused
    `E-CHECK-START`, `found` `<new sha12>, which does not descend from the horizon <current sha12>`. On a
    configuration that declares it, the `next:` is `tessr fix`, which writes the current start back into the working
    tree's configuration, the one rewrite that is certain. `tessr setup horizon` refuses before it writes, so it
    leaves nothing to fix: its `next:` lists the commits a move may name, `name a first-parent commit after the
    horizon: git log --first-parent --format=%H <current start, 40 hex>..<the default branch's ref>`. Removing the key
    is a move to the root, refused the same way; a commit that removes the whole configuration, as `tessr setup clear`
    stages it (ADR-13), declares no start and is not judged by Tessera.
  - **How the gate knows the current start.** It is the newest of three records, which form one chain of
    descendants:
    - the Desired state's key, the default branch as last fetched;
    - the start each Ledger head records. A Ledger commit written while a horizon is in force carries a `start`
      file, `<sha40>` and a newline, that horizon; one written while none was declared carries none and reads as the
      root, so a repository that never declares a horizon writes the Ledger commits it wrote before, byte for byte.
      The convergence that follows a landed move stamps each Ledger with one
      commit whose op is `start <sha40>`, as it stamps a prefix. The high-water marks keep that record from moving
      back (ADR-2.2);
    - the start `refs/tessera/cleared` records, fetched with the Ledgers: the start in force when Tessera was last
      cleared, recorded only when one was declared (ADR-13). It outlives the Ledgers the clear deletes.
    - *Amended* (built on 2026-11-24; AC-354, AC-421): while the Desired state holds no configuration, and no
      Ledger head is in the clone, **the start a reinstall's draft takes** (below): the start of the clone's view
      of the witness when it holds one, else the newest `[horizon] start` committed on the default branch's
      first-parent history, by the same one path-limited read. The commit hook, `check --tree staged`, `check --tree
      worktree` and `check --tree <commit>` judge a tree that installs Tessera again against it, so the clone that
      ran the clear and a clone that never fetched the witness ask one question and get one answer: a draft passes
      the hook installed beside it, since it wrote that very start, and a branch merged after the clear with an
      older start is refused `E-CHECK-START`, `next: tessr fix`, in either clone. A clone learns the witness itself
      only by a fetch, the one convergence makes or `tessr system fetch`: no command fetches it before the
      configuration lands, and the clear keeps no copy of it, so its "no `refs/tessera/` ref left" holds. The read
      runs only while the default branch holds no configuration, once per judgement, and not at all when the clone
      holds the witness. **What breaks if this is wrong:** with the witness as the only record once the Ledgers are
      gone, a clone that never fetched it judged such a merge by nothing, and the hook, which the draft now installs
      before the landing, passed it with the first-configuration notice; with the witness required instead, the
      clearing clone, whose refs the clear removed, refused its own reinstall at that hook. **Accepted:** a default
      branch whose history was rewritten below the witness passes the hook in a clone that has not fetched the
      witness, the history agreeing with the draft; convergence, which fetches, refuses it `E-CONVERGE-START`
      before any Ledger is written.
    - *Amended* (built on 2026-11-24; AC-354): **while the Desired state holds no configuration, the gate always
      walks.** The record above joins the current start whatever else the clone holds: the gate takes the newest of
      the Ledger heads in the clone, the clone's view of the witness and the newest start the default branch's
      first-parent history declares, the walk run on every such judgement. Ledger heads fetched before a clear and
      a view of an earlier clear's witness are records of an older state, so neither may stand in for the walk.
      The draft keeps its own rule, the witness view when held, and nothing walked: a draft from a stale view is
      refused at its commit, `E-CHECK-START`, and `tessr fix`, its `next:`, writes the current start. **What
      breaks if this is wrong:** a teammate's clone that fetched the Ledgers before the clear and pulled the clear
      with git alone skipped the walk, holding Ledger heads, and its hook passed a branch merged after the clear
      with an older horizon. **Cost:** one path-limited `git log --first-parent` and one batch read per judgement,
      only while the default branch holds no configuration.

    A Judged tree whose start equals the one at its merge base with the default branch reads the current start: a
    branch forked before a move is not refused for the start it inherited. The Desired state's own start is no
    inheritance: a tree that keeps it while another record holds a newer one, a default branch rewritten to an older
    start and every tree checked out or forked from it, is a move back, its `next:` `tessr fix`, which writes the
    current start forward. Read as inherited, the rewritten branch's own working tree would pass, and `tessr fix`,
    `E-CONVERGE-START`'s `next:`, would write nothing. That holds only while the default branch
    declares a configuration: a tree that holds one while the Desired state holds none, a branch carrying
    `.tessera/` merged after a clear among them, installs Tessera again, and its start is judged against the current
    start, the witness's included. So such a merge is refused `E-CHECK-START`, `next: tessr fix`, from the moment the
    clear's push lands, before any reinstall converges. A tree that changes the start is judged against the current
    start. A rewrite of the default branch's configuration to an older start fakes nothing once one
    convergence has stamped the move: every `check` refuses it `E-CHECK-START` against the Ledgers' record, and
    convergence refuses to stamp an older start (`E-CONVERGE-START`, `next: tessr fix`). Two records that are not one
    chain exit 2, `E-CHECK-START`, `next: tessr ledger reset <key> --plan`.
  - **A reinstall starts from the newest horizon ever declared** (RUL-159.3). A configuration with no `[horizon]` key,
    the one `tessr init` or a first `tessr setup declare` drafts, takes as its start the newest `[horizon] start` ever
    committed on the default branch's first-parent history. When the clone's view of the witness records a start
    (`refs/tessera/fetched-cleared/<remote>`, the clone's own `refs/tessera/cleared` in Local mode), that start is
    read and nothing is walked; the draft opens no connection to the remote, so a first `init` or `setup declare`
    drafts offline as before (built on 2026-11-19). Otherwise one path-limited `git log --first-parent --format=%H <B>
    -- .tessera/registries.toml` runs, newest first, with one batch read of those commits' configuration blobs,
    stopping at the first that declares a start; the starts only move forward, so the first found is the newest. With
    none ever declared, the read starts at the root. A reinstall therefore rebuilds the numbers history holds: a clear
    frees no number (RUL-159.1). The draft writes it, prints `horizon: <sha12>, the newest ever declared on <branch>`,
    and ends its output with `to move it further: tessr setup horizon <commit>`. Cost: O(first-parent commits) walked
    by git, O(commits that touched the configuration, newest first, until a start) blobs read, run once, by the draft;
    afterwards the key holds the value and no read repeats it, so no cache is kept. Only a rewrite of git history
    takes the start further back, and then the draft's start is no older than the gate allows: the commit that lands
    it is judged against the current start, the witness's included, as last fetched, and `tessr setup converge`, which
    fetches, refuses an older one `E-CONVERGE-START`, both with `next: tessr fix`.
  - **Its output names what it frees** (RUL-158.4). `tessr setup horizon`, and `check` and the commit hook on the tree
    that moves the start, print one `notice[horizon]` per Registry and per numbered folder no Registry declares whose
    numbers the move frees, for every prefix, not only the one being restarted:
    - `notice[horizon]: <key>: the horizon <sha12> frees <PREFIX>-<a> to <PREFIX>-<b> (the floor of <PREFIX> at
      <b>, and <n> deleted files, lie behind it); an old id outside the repository now points at a different
      document`, `(<n> deleted files lie behind it)` where no floor does, for a declared Registry whose Ledger is
      absent; and for a floor behind S whose prefix no Registry declares, under the key of the Registry its newest
      purge behind S removed, the key its `purged` line names and the purge's `next:` printed;
    - `notice[horizon]: <key>: the horizon <sha12> frees <PREFIX>-<a> to <PREFIX>-<b>, the numbers at or below the
      floor of <PREFIX> at <b> that no row holds, which adoption no longer refuses; its rows keep every grant; an old
      id outside the repository now points at a different document`, for a declared Registry whose Ledger exists
      and a floor of its prefix behind S. Its counter stays, so no mint grants these numbers again, but an adoption of
      a file stating one does, and the stated limit holds as for the others (the limit built on 2026-11-19);
    - `notice[horizon]: <folder>: the horizon <sha12> frees the numbers <n> deleted files stated (<a> to <b>),
      for a registry declared there from now on`, for a numbered folder (ADR-26.2.21) that no Registry declares.

    - **A Ledger that stands loses no number to a move** (AC-draft-38e81b-2; decided, not built), but for those of a floor, as the
      second notice says. Where a deletion behind the new start left a number that no row and no `reused` line holds,
      the move is refused `E-HORIZON-REMOVED` by `tessr setup horizon`, `check` and the hook, its `next:` `tessr setup
      converge`, which records it. The Ledger records none above its counter. For such a number the `next:` is that of
      `E-ALLOC-LANDED` where the file is gone (ADR-2.2): the `reused` line, which may land with the move, or the
      document brought back and adopted.

    Each notice is its own line, in byte order of its label, then of its prefix: a floor whose key a declared
    Registry of another prefix holds prints its own line under that key, beside the Registry's, never in its place
    (built on 2026-11-19). A notice dropped is a freed number nobody named.

    A reviewed commit is the confirmation; no number is typed (RUL-158.4).
  - **Restarting a Registry's numbers from 1.** Withdraw it, its files removed, and converge; `tessr ledger purge
    <key>` writes the floor, each `purged` line now ending with the default-branch commit P the purge read; move the
    start to P or after it, `tessr setup horizon <P>`, and land it alone; declare the Registry again. The floor and
    the deleted files lie behind the start, so the new Ledger starts at `counter_start`. The purge's `next:` names that
    route: `to number <PREFIX> from 1 again, tessr setup horizon <P>, land it, then mkdir -p <path> && tessr setup
    declare <path> --key <key> --prefix <PREFIX>; to keep its numbers taken, mkdir -p <path> && tessr setup declare
    <path> --key <key> --prefix <PREFIX>`. A Registry whose last declaration is no folder, a File registry or the
    Global registry, is declared by no command, so each declaration of that route reads `restore the table declaring
    <key> that git show <C>:.tessera/registries.toml prints, and land it`, C in full the last default-branch commit
    whose configuration declared `<key>`: the `git show` runs as printed, and the table it prints is the one to
    restore (built on 2026-11-19). A purge that writes no floor frees nothing a move could restart, and prints no
    `next:`. `--forget-numbers`, `--floor <PREFIX> --forget-numbers`, `--forget` and
    `E-PURGE-FORGET` left with it (RUL-158.5).
  - **Determinism.** Every read is a function of S, of B or the Judged tree, of the configuration and of the Ledger and
    floor heads the Coordinate stamp names.
  - **A shallow clone is refused only where the start is not reached.** `E-CHECK-SHALLOW` and `E-RESOLVE-SHALLOW` are
    given only when a commit of `git rev-list <J> ^<S>` is listed in `.git/shallow`, carries a graft, or
    S is absent: a clone fetched to the start judges as a full one.
  - **What breaks if this is wrong.** Without a start, a team restarts its numbers only by a red button that deletes
    floors outside every review, and every history read walks to the root. With one key for both purposes, each
    advance for speed forgets. With a start that may move back, or a reinstall that reads from the first commit, a
    restarted number is read as taken again, or one number names two documents.
- **A version of a file that a reader fails on** is passed over, as if the history did not hold it
  (ADR-40.2.5).
- **A shallow clone never guesses**: a Citation whose introduction lies beyond the boundary cannot
  be judged (exit 2), unless that boundary lies at or behind the horizon (above).
- **The minimum git version is 2.34.1** (RUL-36); below it the Citation judge refuses to start,
  `E-GIT-VERSION`, rather than judge on an unmeasured git.
- **Accepted limit** (RUL-27): a commit that rewrites a citing line re-affirms the Citation, since blame credits
  that commit.
- **The Derived index** caches meanings and lineages, is rebuildable byte for byte from the
  repository, and never moves a Ledger ref (RUL-66).
- **An index from elsewhere is a cache miss, never an error** (from a usage audit of UG-11.1). A record that names a commit the repository does not hold, as one restored from another checkout's CI
  cache does, is ignored and rebuilt, as if absent: no git call is made with a commit the index names before the
  repository is known to hold it, so a range read never fails `E-GIT` on a missing commit. A restored index then
  only speeds what it matches. **What breaks if this is wrong:** a CI cache restore, the one way to warm a fresh
  job's index, fails the job with exit 2 on any pull request whose history differs from the cached one.
- **A record's key names exactly the bytes its value was computed from** (2026-10-28). A key that holds a git blob id
  holds a value computed from that blob's bytes; a value computed from any other bytes is keyed by their own SHA-256,
  never by a blob id. A record written before this rule lies under another build's directory and is never read, since a
  poisoned record cannot be told from an honest one. An object that the store
  lacks is fetched or refused, and never recorded as absent (ADR-29.2.5).
- **A record belongs to the build that wrote it, and the index holds one build's records** (AC-295).
  Records live under `$GIT_DIR/tessera/index/<build>/<kind>/`,
  `<build>` the build digest's 64 hex digits (UG-21.1), the digest of the package's bytes and its stated version.
  A key names its kind's inputs and no version of any kind: the hand-bumped record versions (`SCAN_VERSION`,
  `JUDGE_VERSION` and the eleven others), the `engine` field that holds the product version, `INDEX_FORMAT` and the
  `FORMAT` file leave. The build digest changes whenever any byte of the code that computes a record changes, so a
  record written by other code is never read; a version number is bumped by hand, and one missed bump serves a
  record computed by other code as a valid answer, which no test of the build's own answers can see. With the
  build, AC-194's sentences on the `FORMAT` file are rewritten to the build's directory.
  - **Pruning.** The engine prunes, holding the clone's engine lock, at its start, before its first request:
    1. every entry of `index/` other than `<build>` is renamed, at once, to `index/.prune-<random hex>`, and every
       `.prune-*` entry is then deleted in a background thread;
    2. at most once in 24 hours, timed by the modification time of `index/<build>/PRUNED`, which the pass writes
       when it ends, the same thread deletes every record of `<build>` whose modification time is more than 30 days
       before the pass started and before the engine started.

    `PRUNED` is written under `index/`, made when the pass finds none, and never above the engine's runtime
    directory (amended on 2026-11-30): a clone moved or deleted while the pass runs (ADR-3.2, its engine then
    stops) ends the pass with no `PRUNED`, said on the engine's log, so the next start runs it again. Made again at
    the old path, the directories would plant a `.git` there, in the moved clone's copy or where no clone is, and the
    rename of a `PRUNED` written before the move fails, a thread's exception, not a pass.

    A record's modification time is the time it was last written or last read from disk: a read that misses the
    record cache and accepts the record sets it. A view that writes nothing (`persist` false, `ledger reset --plan`)
    sets none. A record held in the record cache was read or written by this engine, so the second rule never
    deletes it.
  - **The bound.** Between two passes the index holds the records of one build: those read or written in the last
    30 days, those read or written since the engine started, and those written since the last pass, which runs at
    most 24 hours after the previous one at the next engine start. A former build's records are held only from a new
    build's engine start until the background deletion ends.
  - **No answer depends on it.** A key names everything its value depends on, so a deleted record is a miss,
    recomputed by the request that needs it: a deletion racing a request, or a rename into place racing a deletion,
    costs that request its latency, never its answer. The wall clock decides what is pruned, never what is
    answered.
  - **The cost.** Every change of the package's bytes starts a cold index: an upgrade, and on a clone that runs `tessr`
    from a source tree, every change of that tree's `src/tessr`. A cold first `check` on this repository took 4.8 s,
    measured on 2026-11-14. Two builds run in turn on one clone, an installed one and a source tree, each
    start cold. **What breaks if this is wrong:** keyed by versions bumped by hand, a record computed under an unbumped
    constant is a wrong answer served from disk, silently, on every clone that wrote it; unpruned, the index grows with
    every build and every blob a clone ever judged: 31 845 records, 275.7 MiB on disk in one working clone on
    2026-11-14, of which 28 090 records and 249.6 MiB keyed by a product version or a record version that build no
    longer reads.
- **Every judgement reads the bytes git would commit** (2026-10-28). The Citation table, the node
  facts and the timeline read each file of the Judged tree as its normalised blob (the path's clean
  filter, `text`, `eol` and `core.autocrlf` applied), never as raw working-tree bytes. A commit and
  the index already hold those bytes. For the working tree and an editor buffer, git computes them:
  `hash-object` names the blob, which is the bytes read when that id is theirs (git's conversion left
  them unchanged), else is read from the repository when it is there, and otherwise
  from a scratch object directory git writes for that one judgement (the repository's store as its
  alternate, `core.safecrlf=false` pinned), deleted when the judgement ends. Tessr never writes a
  working-tree blob into the repository's store and never reimplements git's conversion. A tracked
  path's kind (regular file or symbolic link) is the index's, not the filesystem's. Locations stay
  lines and characters, which a line-ending conversion preserves; an in-place rewrite (`fix`,
  `fix renumber`, `fix name`, the LSP door's rename) refuses a file whose conversion changes more than its
  line endings, `E-REWRITE-FILTER`, before writing anything. Reads that only show text (`brief`,
  `resolve`, the LSP door's cards) show the disk's bytes, keyed by their own digest.
- **A body's identity ignores its line terminators** (2026-10-28): the body hash is the blob id of the
  body's bytes with every line terminator the markdown reader splits on (CR LF, LF, a bare CR)
  written as LF; nothing else is normalised. A line-ending flip in the step of a rename or a move
  leaves the proof exact.
- **A title's identity ignores its link destinations** (RUL-125). Where the rules compare a
  node's title with the title it had (exact, edited in place), the destination of every inline link and image
  written in either title is replaced by one NUL byte first, the masked form an Entry's move is proven under
  (ADR-5.2); a title with no link compares as written, and bodies compare by their hash as before.

## 3. Why

- Tessera cannot guess node identity, so it needs a rule that is deterministic and provable: the
  title at introduction is a fact git records, and the four exact proofs mirror the file rule's
  exact move.
- Judging only cited nodes keeps Tessera silent for the ordinary edit: a user updating a document
  nobody refers to is never stopped.
- A section move is the human's answer to a break, and it is a statement about one change. It is
  reviewed in that change, reverted with its commit and abandoned with its branch, as Terraform's
  `moved` blocks and Antora's page aliases are. A branch that cites the old Address meets the step only
  by merging the change, and the merge brings the line with it, so the human decides once.
- A move never turns a refusal green on its own: it turns `E-CITE-IDENTITY` into `E-CITE-STALE`,
  whose rewrite is a diff in the same change, or into `E-CITE-DROPPED`. A false line is therefore seen by
  whoever reviews the change. A confirmation does turn a refusal green, which is one reason it stays on
  the Ledger.
- A confirmation is a human decision about one change, as a section move is, so it travels with that change
  and its review, as a relink does.
- Pinning blame's inputs makes verdicts a function of the repository, not of a user's git
  settings: measured, a configured `diff.algorithm` changes attributions on git 2.53.0 and later
  unless pinned back to `myers`.
- Git 2.34.1 is Ubuntu 22.04 LTS's: measured before any version was excluded, its attributions equal
  2.43.0's on all 4 101 Citation lines of a 10 951-commit repository and on 1 000 constructed
  histories, and it is not slower.
- The incremental attribution (blame bounded by the commits since the last check) equals the full
  build on every measured case; the first design, keyed on changed blobs, gave a wrong attribution
  on a file edited then reverted inside the range, and was replaced before any code.

- **The bytes git would commit** are what the hook, CI and a reviewer judge, so a verdict that is a
  function of them is the same in every clone. Raw bytes gave one commit two verdicts: measured on
  2026-10-28 with CRLF working-tree bytes over LF blobs (the shape of Windows' default
  `core.autocrlf=true`), a fresh clone judges HEAD `E-CITE-STALE` and a clone that ran `check --tree
  worktree` first judges the same HEAD `E-CITE-IDENTITY`, because a node-facts record computed from
  the CRLF bytes was filed under the LF blob's id. Asking git keeps every clean
  filter and attribute exact; the scratch directory keeps a validator from writing into the
  repository (measured: no object written) for 13 ms over 10 changed files, on 2026-10-28.
- **Line terminators are not content**: the reader already splits CR LF, LF and CR alike, so two
  bodies that differ only there hold the same text for every reader. The proof stays exact over a
  declared canonical form and follows nothing by similarity. Byte-exactness made a rename
  unprovable whenever an editor or a contributor without autocrlf flipped a file's line endings in
  the same commit, an invisible difference (measured on Windows 11, 2026-10-28).
- **A link destination is where a link points, not what a section is called.** `tessr registry move` rewrites
  destinations (RUL-125), and a one-line slot whose first line holds a link has an empty body, so neither the
  edit-in-place rule (title kept) nor the rename rule (non-empty body kept) could follow it across the rewrite:
  every Citation of it would be refused `E-CITE-IDENTITY` by a change no author made by hand. That holds today for a
  link in a file that does not move, read in the rules, not measured. Masking only destinations keeps every word
  of the title compared.
- **A key that names other bytes than its value's** is the one way a content-keyed record is wrong
  rather than cold; the invariant is what makes "deleting the index changes no answer" true.

## 4. Consequences

- **The working tree costs one more git read**: the changed files' normalised bytes, 13 ms over 10
  files measured on 2026-10-28, inside the 2 s edit-time budget, re-measured when built.
- **A clean filter that changes more than line endings** on a markdown file (`ident`, a custom
  filter) is judged exactly, but its working-tree locations are those of the bytes git would
  commit, and an in-place rewrite of it is refused: such a file is edited by hand.
- **Every new build starts a cold Derived index**: an upgrade's first judgement is cold, and the former build's
  records are pruned at the engine's start.
- **An edit that only changes line endings** is no change to any proof; R1's "two exact copies"
  compares bodies after the terminators are written as LF.

- **A swap that also rewrites** both sections in one step breaks both lineages; each cited one is
  refused and the human chooses, once: the moves `tessr fix renumber` records answer every branch that merges
  the change.
- **Renumbering a cited section is an ordinary edit**: the restructure lands with its `tessr fix renumber`,
  and the branches that cite the old Address follow it through `tessr sync` once they hold the step.
- **A move is keyed by the titles of the tree it was recorded from**: a title edited again before the
  commit lands leaves the line unmatched, and the Citation is refused `E-CITE-IDENTITY` again.
- **The moves file grows with every recorded move**, and its lines are kept, as Terraform keeps its
  `moved` blocks. A line may be deleted at any time; the cost is that a branch still citing the old
  Address meets `E-CITE-IDENTITY` and chooses again.
- **Two branches that make the same restructure** each record its move, or one merges the other first:
  a line on one branch covers nothing on the other.
- **The title is the meaning**: two nodes that held the same title at one Address over time are the
  same node; a body edit never reds.
- **A cited one-line item** has an empty body, so a typo fix in it is a break and costs one
  `fix confirm`.
- **Blame cost**: the full attribution build cost 10.2 s on 8 workers (69.3 s serially) on a
  repository of 10 951 first-parent commits and 4 101 Citation lines, paid once per clone; the
  commit hook's range call 51 to 66 ms. A fresh CI clone pays the full build each run unless it
  restores the index. Not measured: 100 000-commit repositories, Windows, network filesystems.
- **CI needs full history** (`fetch-depth: 0`); a shallow repository makes `check` refuse.
- **Determinism is per git version** for ambiguous lines; two versions disagreeing under the pinned
  invocation was not observed, not excluded. Versions between the measured ones are admitted by
  bracketing, inferred.
- **Tessera writes no commit-graph** (validators never write), and reads none: git trusts a damaged one (ADR-29.2.5).
  One with Bloom filters made blame several times faster.

## 5. Alternatives rejected

- **Confirmations on the Ledger.** Permanent, global, unreviewed and online-only; see section 2.
- **Compacting section lines once landed.** A branch forked before the move still needs the line when it merges,
  however late, and nothing tells when the last such branch is gone.
- **Accept re-pointed labels as a stated property** of the `number` shape, with a later check on
  identity changes between two commits. A reader would follow a renumbered Address to the wrong
  section with no signal.
- **Refuse numbered labels as Citation targets.** Stable, but it defeats letting an author's own
  numbering resolve.
- **Judge every node, cited or not.** Every edit to any section would need a decision.
- **Follow by similarity.** A guess.
- **Section moves on the Ledger** (the first design of RUL-153). The Ledger is append-only, global and
  outside review: a mistyped move could not be replaced, a move recorded from an abandoned branch steered
  a later, unrelated restructure of the same section and blamed its commit, two people's moves of one
  section were ordered silently, and a document edit needed the network.
- **A user-run `tessr index --optimize`** writing a commit-graph. The file belongs to git's own maintenance, the verb
  would only wrap one git command the user can run, `git commit-graph write --reachable --changed-paths`, and its gain
  falls on the one-time full build (69.3 s to 13.1 s serially, 10.2 s to 2.0 s on 8 workers), not on the commit hook (66
  ms to 57 ms at `HEAD~10`); writing it from a validator would break "validators never write" (UG-7.5). Tessera reads no
  such file now (ADR-29.2.5), so the verb would buy nothing.
- **A minimum git of 2.43.0**, the first version measured. It would have shut out teams on an LTS
  distribution's git with no measurement saying 2.34.1 differs.

## 6. Acceptance criteria

- AC-31 — Derived index
- AC-40 — Shallow honesty
- AC-52 — Only cited nodes are judged
- AC-53 — Meaning by plain blame
- AC-53.a — Incremental equals full
- AC-617 — No git setting or pathspec mode of the user changes what check answers
- AC-243 — A tree judged during a merge gets the verdict of the merge commit it becomes
- AC-640 — A commit that a rebase, an amend or a squash rewrote is judged as the merge git did not write down
- AC-642 — A squash that moves a citation is refused, and its author has one line for each of the two meanings
- AC-54 — Renamed in place, Address kept
- AC-55 — Followed to a new Address
- AC-646 — A pending change is read against HEAD alone: tessr fix run again changes no file, and a line of HEAD that check cannot place is asked about
- AC-56 — Unprovable change, named choice
- AC-57 — Confirmations outlive history rewrites
- AC-58 — Refusals of the new verbs
- AC-59 — Shallow honesty for citations
- AC-60 — Messages
- AC-184 — One commit, one verdict, whatever the clone judged before
- AC-185 — A line-ending flip keeps a proof exact
- AC-278 — A section move renumber writes in the tree's moves file is followed in every tree that holds it, and a dropped section is refused
- AC-295 — The Derived index holds the records of one build, under its build digest, and the engine prunes the rest without changing an answer
- AC-313 — A full check asks whether the identity baseline is an ancestor in two git processes per request, whatever the commits since it
- AC-585 — A schema bump carries the files no judged path holds, and the advance crosses it once it lands
- AC-614 — A repository at a released schema moves to the next with the new build alone, in one bump judged through the history the released schema wrote
- AC-352 — The horizon bounds every read of Tessera, is moved by tessr setup horizon, verified and landed alone, never moves back, and names every number it frees
- AC-353 — A Registry restarts its numbers from 1 by the purge of its Ledger and a move of the horizon past it, and every next line of the route runs as printed
- AC-384 — E-CITE-SECTION says the section did not exist where the line was written only when the line's own commit held none, and a merge's step names the merge
