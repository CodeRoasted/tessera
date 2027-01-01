----------------------------- MODULE NamesLeft -----------------------------
(* CAN A NUMBER PASS TO ANOTHER DOCUMENT, OR A FILE NAME TO ANOTHER NUMBER? *)
(*                                                                          *)
(* A number is given to a document, and stands at the file that a line of   *)
(* the tree names, else where git's moves have it, else where the Default   *)
(* branch has it. An author renames, edits, retitles, writes, puts one file *)
(* over another, deletes, copies an old version, commits, adopts, and takes *)
(* back a line, in every order. tessr reads names, texts, titles, lines and *)
(* the history alone. What people know, which document is whose, is in      *)
(* mean, truth, said and had: no rule reads them, and the promises are      *)
(* judged by them. A tree that passes lands. A sync records it, or comes    *)
(* later. Another author may land one act meanwhile (Theirs), and a tree    *)
(* that check refuses may land (Reds).                                      *)
(*                                                                          *)
(* WHAT IT PROMISES, of each tree that passes.                              *)
(* - Number. A number stands at its document, or at a copy under the same   *)
(*   title, where the record can tell that document or its author said      *)
(*   where it is by a line.                                                 *)
(* - Link. No number stands at a name that another number has had, and no   *)
(*   file is the place of two.                                              *)
(* - Named, of every state. The rule finds each name that a number has had, *)
(*   whenever sync ran.                                                     *)
(* - Arrives. Who answers what is asked, as it is, ends on such a tree.     *)
(*                                                                          *)
(* WHAT IT LEAVES OUT.                                                      *)
(* - A document whose text and title both changed since they were recorded, *)
(*   moved with no line: the record cannot tell it. Once such a tree lands, *)
(*   nothing more is claimed of that number.                                *)
(* - Two numbers with one title, as a number given to a copy makes them:    *)
(*   nothing is claimed of a document that both know. Nobody here writes    *)
(*   the title of another. One text under another title.                    *)
(* - A document written over in its own file: notice[title] tells it.       *)
(* - An author who means the older of two copies of his document.           *)
(* - A template that names a file by its number: a new name is always free. *)
(* - Two other authors, a rebase, and what a branch that is behind is told  *)
(*   but the merge: here it is asked nothing else before it.                *)
(* - retire, a File registry, the hook, a reset, a history written again.   *)
(* - Links as such. Link is on names: a relative link in a file that moves  *)
(*   changes its path, and nothing here holds it.                           *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Docs, Nums, Names, Hands, Unread, Commits, Theirs, Reds, Broken
VARIABLES
  main,   \* what the Default branch holds at each name
  work,   \* what the author's tree holds
  ln,     \* number -> the name that a relink line of the author's tree gives it, 0 for none
  led,    \* number -> the name that the Ledger records, 0 for a number not given yet
  mln,    \* number -> the name that a landed line gives it, and that no sync has recorded, 0 for none
  seed,   \* number -> the names that the Ledger recorded for it, or that a landed line gave it
  edge,   \* the moves that git proves in the Default branch's history, <<from, to>>
  had,    \* number -> each name where the Default branch has had its document (what is so, and no rule reads)
  fork,   \* what the Default branch held where the author's branch left it, or last merged it
  base,   \* the last commit of the author's branch
  walk,   \* number -> where git's exact moves have it in that commit, 0 for nowhere
  know,   \* number -> the titles recorded for it
  top,    \* number -> its newest version on the Default branch
  mean,   \* number -> the document it was given to (what people know, and no rule reads)
  truth,  \* document -> where its author has it, 0 for nowhere (the same)
  said,   \* number -> the name that its author last said by a line (the same)
  hands, theirs, reds
branch == <<fork, base, walk, theirs, reds>>
vars == <<main, work, ln, led, mln, seed, edge, had, know, top, mean, truth, said, hands, branch>>

\* A version of a document: whose it is, its title (0 the first, 1 a new one), its text (0 as landed first, 1 edited).
None == [d |-> 0, t |-> 0, x |-> 0]
Ver == [d : Docs, t : {0, 1}, x : {0, 1}]
Title(c) == <<c.d, c.t>>
Given == {n \in Nums : led[n] # 0}
Reads(n) == ~(n \in Unread /\ top[n] = [d |-> n, t |-> 1, x |-> 0])   \* a reader fails on that version

(* THE RULE. T is the tree, L its lines. *)
ByRecord(c, n) == c # None /\ (c = top[n] \/ Title(c) \in know[n])
Newest(c, n) == c # None /\ (\/ c = top[n]
                             \/ Reads(n) /\ Title(c) = Title(top[n])
                             \/ "an old title settles" \in Broken /\ ByRecord(c, n))
\* Where the Default branch has the number.
Place(n) == IF mln[n] # 0 THEN mln[n] ELSE led[n]
\* The names of a number: from those recorded, along the moves of the history.
RECURSIVE Along(_)
Along(S) == LET more == S \cup {q \in Names : \E p \in S : <<p, q>> \in edge} IN IF more = S THEN S ELSE Along(more)
NamesOf(n) == LET S == seed[n] \cup {led[n], Place(n)} IN IF "names as recorded alone" \in Broken THEN S ELSE Along(S)
Others(p, n) == \E m \in Given \ {n} : p \in NamesOf(m)
Barred(p, n) == Others(p, n) /\ "a name passes on" \notin Broken
Stands(T, p) == p # 0 /\ T[p] # None
Anothers(c, n) == ~ByRecord(c, n) /\ \E m \in Given \ {n} : ByRecord(c, m)

\* Where a tree has a number with no line: where the Default branch has it, else where git's moves take it, commit by
\* commit; a name that the Default branch has emptied, by the text or the title alone.
\* A file that can be the place of n: no other number's name, document, or line.
Fits(T, L, q, n) == /\ ~Barred(q, n) /\ ~Anothers(T[q], n)
                    /\ "two numbers for one file" \in Broken \/ ~\E m \in Given \ {n} : L[m] = q
Exact(T, L, n) == LET W == walk[n] IN {q \in Names :
  /\ Stands(base, W) /\ T[q] = base[W] /\ base[q] = None /\ Fits(T, L, q, n)
  \* Of two documents alike that both left, git cannot tell which one came.
  /\ \/ "two numbers for one file" \in Broken
     \/ ~\E m \in Given \ {n} : Stands(base, walk[m]) /\ base[walk[m]] = base[W] /\ T[walk[m]] = None}
first(a, b) == IF a # 0 THEN a ELSE b
Moved(T, L, n) == IF Stands(T, walk[n]) THEN IF Fits(T, L, walk[n], n) THEN walk[n] ELSE 0
                  ELSE IF Cardinality(Exact(T, L, n)) = 1 THEN CHOOSE q \in Exact(T, L, n) : TRUE ELSE 0
There(T, L, n) ==
  IF Stands(T, Place(n)) /\ Newest(T[Place(n)], n) THEN Place(n)
  ELSE first(Moved(T, L, n), first(IF Stands(T, Place(n)) THEN Place(n) ELSE 0,
                                   IF Stands(T, led[n]) /\ ByRecord(T[led[n]], n) THEN led[n] ELSE 0))
\* A line counts where its file stands. One to a name that the number had before counts where nothing else is its place,
\* or where its document is there, and its place does not hold its newest version.
Counts(T, L, n) == LET p == L[n]
                       h == There(T, L, n) IN
  /\ Stands(T, p) /\ ~Barred(p, n)
  \* One file, one number.
  /\ "two numbers for one file" \in Broken \/ ~\E m \in Given \ {n} : L[m] = p
  /\ "a line takes any document" \in Broken \/ ~Anothers(T[p], n)
  /\ \/ p \notin NamesOf(n) \/ h \in {0, p}
     \/ (ByRecord(T[p], n) /\ ~Newest(T[h], n))
Home(T, L, n) == LET line == IF Counts(T, L, n) THEN L[n] ELSE 0 IN
  IF "the place before the line" \in Broken
  THEN first(IF Stands(T, led[n]) THEN led[n] ELSE 0, first(line, There(T, L, n))) ELSE first(line, There(T, L, n))
Homes(T, L) == {Home(T, L, n) : n \in Given} \ {0}
\* The number's own place holds its document. Nothing is read in any other file.
Settled(T, L, n) == LET h == Home(T, L, n) IN h # 0 /\ Newest(T[h], n)
Open(T, L, n) == n \in Given /\ ~Settled(T, L, n)

\* The findings.
Landed(n) == seed[n] # {}
Lost(T, L) == {n \in Given : Home(T, L, n) = 0 /\ Landed(n)}
\* Where the newest version of a document was not read, no title tells whose the text at its place is. The tree changes
\* another file too, and no line of it answers.
NotRead(T, L) == IF "not read is not said" \in Broken THEN {} ELSE
  {n \in Given : LET h == Home(T, L, n) IN
                 /\ ~Reads(n) /\ h # 0 /\ T[h] # top[n] /\ L[n] # h
                 /\ \E p \in Names \ {h} : T[p] # main[p]
                 /\ ~("an old copy answers" \in Broken /\ \E p \in Names : ByRecord(T[p], n))}
\* At a name of one number, the document of another that is open.
Wrong(T, L) == IF "another's document is not asked about" \in Broken THEN {} ELSE
  {p \in Names : T[p] # None /\ \E n \in Given :
     /\ p \in NamesOf(n) /\ ~ByRecord(T[p], n)
     /\ \E m \in Given \ {n} : Open(T, L, m) /\ ByRecord(T[p], m)}
Free(T, L) == {p \in Names : T[p] # None /\ p \notin Homes(T, L)}
May(T, L, p) == {n \in Given :
  Open(T, L, n) /\ (ByRecord(T[p], n) \/ (p \in NamesOf(n) /\ ~\E m \in Given : ByRecord(T[p], m)))}
Taken(p) == \E n \in Given : p \in NamesOf(n)
NoRead(T) == {p \in Names : \E n \in Unread : T[p] = [d |-> n, t |-> 1, x |-> 0] /\ T[p] = top[n]}
\* A file with no number that stood where the branch left is told, and passes, but for one with a claim on a number or a
\* name. One that the change adds, or renames, is refused.
Tells(T, L) == {p \in Free(T, L) : /\ fork[p] # None
                                  /\ ("a claim is told" \in Broken \/ (May(T, L, p) = {} /\ ~Taken(p)))}
Dead(T, L) == {n \in {k \in Given : L[k] # 0} :
  IF "the place before the line" \in Broken THEN Home(T, L, n) # L[n] ELSE
       \/ ~Stands(T, L[n])
       \/ (L[n] \notin NamesOf(n) /\ Home(T, L, n) # L[n])   \* one to a name that the number had is an old line
       \/ ("two numbers for one file" \notin Broken /\ \E m \in Given \ {n} : L[m] = L[n])}
Green(T, L) ==
  Dead(T, L) = {} /\ Lost(T, L) = {} /\ NotRead(T, L) = {} /\ Wrong(T, L) = {} /\ Free(T, L) \ Tells(T, L) = {}
  /\ NoRead(T) = {}

Adoptable(p) == /\ p \in Free(work, ln)
                /\ ("the place before the line" \in Broken \/ \A n \in Given : ln[n] # p)
                /\ ("a name passes on" \in Broken \/ ~Taken(p))
                /\ ("adoption asks nothing" \in Broken \/ ~\E n \in Given : Open(work, ln, n) /\ ByRecord(work[p], n))

(* THE AUTHOR. *)
\* Of two copies of his document, he never means the older one.
NotOlder(T, p, d) == \/ truth[d] = 0
                     \/ T[truth[d]].d # d
                     \/ T[p].t >= T[truth[d]].t
Put(T, p, c) == [T EXCEPT ![p] = c]
\* What people know of a file that goes to q, or is written over.
Goes(p, q) == [d \in Docs |-> IF truth[d] = p THEN q ELSE IF truth[d] = q THEN 0 ELSE truth[d]]
Rename(p, q) == /\ work' = [work EXCEPT ![q] = work[p], ![p] = None] /\ truth' = Goes(p, q)
Shared == <<main, led, mln, seed, edge, had, know, top>>
Same == UNCHANGED <<Shared, mean, branch>>
Act == /\ hands < Hands /\ hands' = hands + 1
Move == /\ Act /\ \E p, q \in Names : work[p] # None /\ work[q] = None /\ Rename(p, q)
        /\ UNCHANGED <<ln, said>> /\ Same
\* One document put over another.
Over == /\ Act /\ \E p, q \in Names : p # q /\ work[p] # None /\ work[q] # None
             \* An old version put over its own document is that document.
             /\ IF work[p].d = work[q].d /\ truth[work[q].d] = q
                THEN work' = [work EXCEPT ![q] = work[p], ![p] = None] /\ UNCHANGED truth ELSE Rename(p, q)
        /\ UNCHANGED <<ln, said>> /\ Same
\* Nobody edits a file into the title of another.
Edit == /\ Act /\ \E p \in Names, t \in {0, 1} :
             /\ work[p] # None /\ t >= work[p].t /\ [work[p] EXCEPT !.t = t, !.x = 1] # work[p]
             /\ \A q \in Names \ {p} : Title(work[q]) # <<work[p].d, t>>
             /\ work' = Put(work, p, [work[p] EXCEPT !.t = t, !.x = 1])
        /\ UNCHANGED <<ln, truth, said>> /\ Same
Write == /\ Act /\ \E p \in Names, d \in Docs :
              /\ \A n \in Given : mean[n] # d /\ truth[d] = 0 /\ work[p] = None
              /\ work' = Put(work, p, [d |-> d, t |-> 0, x |-> 0]) /\ truth' = [truth EXCEPT ![d] = p]
         /\ UNCHANGED <<ln, said>> /\ Same
\* An old version of a landed document, which has another title now, put at a free name.
Copy == /\ Act /\ \E p \in Names, n \in Given :
             /\ work[p] = None /\ mean[n] # 0 /\ <<n, 0>> \in know[n]
             /\ truth[mean[n]] # 0 /\ work[truth[mean[n]]].t = 1
             /\ work' = Put(work, p, [d |-> n, t |-> 0, x |-> 0])
        /\ UNCHANGED <<ln, truth, said>> /\ Same
Delete == /\ Act /\ \E p \in Names : work[p] # None /\ (\A d \in Docs : truth[d] # p) /\ work' = Put(work, p, None)
          /\ UNCHANGED <<ln, truth, said>> /\ Same
\* He takes back what he said, and nothing asked him to.
Unline == /\ Act /\ \E n \in Nums :
               /\ ln[n] # 0 /\ ln' = [ln EXCEPT ![n] = 0] /\ said' = [said EXCEPT ![n] = 0]
               /\ truth' = [d \in Docs |-> IF d = mean[n] /\ work[Place(n)].d = d /\ NotOlder(work, Place(n), d)
                                             THEN Place(n) ELSE truth[d]]
          /\ UNCHANGED work /\ Same

\* tessr adopt, typed or printed.
Adopts(p) == /\ Adoptable(p) /\ Nums \ Given # {}
  /\ LET n == CHOOSE k \in Nums \ Given : \A j \in Nums \ Given : k <= j
         \* Of two files alike, the one that gets a number of its own is the copy.
         twins == {k \in Given : Home(work, ln, k) # 0 /\ Title(work[Home(work, ln, k)]) = Title(work[p])}
         d == {e \in Docs : truth[e] = p /\ \A k \in twins : mean[k] # e} IN
     /\ led' = [led EXCEPT ![n] = p] /\ know' = [know EXCEPT ![n] = {Title(work[p])}]
     /\ top' = [top EXCEPT ![n] = work[p]]
     \* Past the limit that Known states, a document can get a second number: nothing more is claimed of the first.
     /\ mean' = [m \in Nums |-> IF m = n THEN IF d = {} THEN 0 ELSE CHOOSE e \in d : TRUE
                                ELSE IF mean[m] # 0 /\ truth[mean[m]] = p /\ ~ByRecord(work[p], m) THEN 0 ELSE mean[m]]
     /\ truth' = [e \in Docs |-> LET m == {k \in twins : mean[k] = e} IN
          IF truth[e] = p /\ m # {} THEN Home(work, ln, CHOOSE k \in m : TRUE) ELSE truth[e]]
  /\ UNCHANGED <<main, work, ln, mln, seed, edge, had, said, hands, branch>>
Adopt == \E p \in Names : Adopts(p)
Numbered(p) == \E n \in Given : mean[n] # 0 /\ truth[mean[n]] = p
AdoptNew == \E p \in Names : ~Numbered(p) /\ Adopts(p)

\* A commit on the author's branch: git's moves are read from one to the next.
Commit == /\ Commits /\ base # work /\ base' = work
          /\ walk' = [n \in Nums |-> IF n \notin Given THEN 0 ELSE There(work, ln, n)]
          /\ UNCHANGED <<Shared, mean, work, ln, truth, said, hands, fork, theirs, reds>>

(* THE ANSWERS, each given by an author who says what is. *)
Behind == fork # main
New(q) == work[q] = None /\ ~Taken(q)
Own(n, p) == mean[n] # 0 /\ truth[mean[n]] = p
Would(n, p) == Counts(work, [m \in Nums |-> IF m = n THEN p ELSE IF ln[m] = p THEN 0 ELSE ln[m]], n)
Freed(n, p) == "relink needs an empty place" \notin Broken \/ Home(work, ln, n) \in {0, p}
\* tessr relink n p. Where the line would not count, the file takes a new name first.
Relink(n, p) == /\ Freed(n, p) /\ (Open(work, ln, n) \/ Home(work, ln, n) = p)
                /\ ~\E m \in Given \ {n} : Home(work, ln, m) = p /\ Settled(work, ln, m)
                /\ IF Would(n, p) THEN ln[n] # p /\ ln' = [ln EXCEPT ![n] = p] /\ UNCHANGED <<work, truth>>
                   ELSE \E q \in Names : New(q) /\ Rename(p, q) /\ ln' = [ln EXCEPT ![n] = q]
Aside(p) == (\E q \in Names : New(q) /\ Rename(p, q)) /\ UNCHANGED ln
\* The last version of the document, put back at its place.
Back(n) == /\ mean[n] # 0 /\ truth[mean[n]] = 0 /\ work[Place(n)] = None /\ "nothing says to put it back" \notin Broken
           /\ work' = Put(work, Place(n), top[n]) /\ truth' = [truth EXCEPT ![mean[n]] = Place(n)] /\ UNCHANGED ln
\* The same where another file has taken the place: that one is renamed first.
BackOver(n) == /\ mean[n] # 0 /\ truth[mean[n]] = 0 /\ UNCHANGED ln
               /\ \E q \in Names : New(q) /\ work' = [work EXCEPT ![q] = work[Place(n)], ![Place(n)] = top[n]]
                                   /\ truth' = [Goes(Place(n), q) EXCEPT ![mean[n]] = Place(n)]
Told(n) == /\ "a line to another's name is deleted" \notin Broken
           /\ Own(n, ln[n]) /\ Barred(ln[n], n) /\ ~Anothers(work[ln[n]], n)
Answer ==
  \/ \E n \in Lost(work, ln) : Back(n) \/ \E p \in Names : Own(n, p) /\ Relink(n, p)
  \/ \E n \in NotRead(work, ln) : BackOver(n) \/ \E p \in Names : Own(n, p) /\ Relink(n, p)
  \/ \E p \in Wrong(work, ln) : Aside(p)
  \* Two copies of one document, one of them its number's: he keeps that one.
  \/ \E n \in Given : LET p == IF mean[n] = 0 THEN 0 ELSE truth[mean[n]]
                         h == Home(work, ln, n) IN
        /\ p \in Free(work, ln) /\ Settled(work, ln, n) /\ work[h].d = work[p].d
        /\ work' = Put(work, p, None) /\ truth' = [truth EXCEPT ![mean[n]] = h] /\ UNCHANGED ln
  \/ \E p \in Free(work, ln) \ Wrong(work, ln) : LET may == May(work, ln, p) IN
        \/ \E n \in may : Own(n, p) /\ (Relink(n, p) \/ (~Freed(n, p) /\ Aside(Home(work, ln, n))))
        \/ /\ ~\E n \in may : Own(n, p)
           /\ \/ Taken(p) /\ Aside(p)
              \* An old copy: its author takes it away.
              \/ /\ ~Taken(p) /\ (\E n \in may : ByRecord(work[p], n)) /\ (\A d \in Docs : truth[d] # p)
                 /\ work' = Put(work, p, None) /\ UNCHANGED <<ln, truth>>
  \* A line is edited, to where its document is now, or deleted. Of two that name one file, that of its document stays.
  \* Where a line names a file that has the name of another number, and its document is there, the file is renamed.
  \/ \E n \in Dead(work, ln) : Told(n) /\ Relink(n, ln[n])
  \/ \E n \in Dead(work, ln) : /\ ~Told(n) /\ ~(Own(n, ln[n]) /\ \E m \in Given \ {n} : ln[m] = ln[n])
                               /\ LET p == IF mean[n] = 0 THEN 0 ELSE truth[mean[n]] IN
                                  ln' = [ln EXCEPT ![n] = IF p \notin {0, Place(n), ln[n]} /\ Would(n, p) THEN p ELSE 0]
                               /\ UNCHANGED <<work, truth>>
Reply == /\ ~Behind /\ Answer /\ UNCHANGED hands /\ Same
         /\ said' = [n \in Nums |-> IF ln'[n] # 0 THEN ln'[n]
                                    \* What he said is over once his document has left that name.
                                    ELSE IF mean[n] # 0 /\ (truth'[mean[n]] = Place(n) \/ truth'[mean[n]] # said[n])
                                         THEN 0 ELSE said[n]]

(* THE DEFAULT BRANCH. *)
\* The numbers of S land with the tree T, each at its file. sync has written the line of a move that one step hides.
Lands(S, T, at) ==
  LET one(n) == Landed(n) /\ T[at[n]] = main[Place(n)] /\ main[at[n]] = None /\ T[Place(n)] = None
      moves == {n \in S : at[n] # Place(n) /\ one(n)} IN
  /\ main' = T
  /\ mln' = [n \in Nums |-> IF n \notin S THEN mln[n] ELSE IF at[n] = led[n] THEN 0 ELSE at[n]]
  /\ edge' = edge \cup {<<Place(n), at[n]>> : n \in moves}
  /\ seed' = [n \in Nums |-> IF n \in S /\ (~Landed(n) \/ (at[n] # Place(n) /\ n \notin moves))
                             THEN seed[n] \cup {at[n]}
                             ELSE seed[n]]
  /\ had' = [n \in Nums |-> IF n \in S THEN had[n] \cup {at[n]} ELSE had[n]]
  /\ know' = [n \in Nums |-> IF n \in S THEN know[n] \cup {Title(T[at[n]])} ELSE know[n]]
  /\ top' = [n \in Nums |-> IF n \in S THEN T[at[n]] ELSE top[n]]
AtHome == [n \in Nums |-> IF n \in Given THEN Home(work, ln, n) ELSE 0]
Landing(S) ==
  /\ Lands(S, work, AtHome) /\ fork' = work /\ base' = work
  /\ walk' = [n \in Nums |-> IF n \in S THEN AtHome[n] ELSE IF n \in Given THEN Place(n) ELSE 0]
  \* Past the limit that Known states, nothing more is claimed of the number.
  \* Nor of one whose document is gone, and was written over in its own file.
  /\ mean' = [n \in Nums |-> IF mean[n] # 0 /\ n \in S /\ work[AtHome[n]].d # mean[n] /\ truth[mean[n]] = 0 THEN 0
                             ELSE IF mean[n] # 0 /\ n \in S /\ truth[mean[n]] # 0
                               /\ Title(work[AtHome[n]]) # Title(work[truth[mean[n]]]) THEN 0 ELSE mean[n]]
  /\ UNCHANGED <<work, ln, led, truth, said, hands, theirs>>
Land == /\ ~Behind /\ Green(work, ln) /\ (work # main \/ \E n \in Given : ~Landed(n) /\ AtHome[n] # 0)
        /\ Landing({n \in Given : AtHome[n] # 0}) /\ UNCHANGED reds
\* A tree that check refuses lands all the same. The numbers whose own documents are at their places land.
Red == /\ reds < Reds /\ reds' = reds + 1 /\ ~Behind /\ ~Green(work, ln) /\ work # main
       /\ Landing({n \in Given : AtHome[n] # 0 /\ ByRecord(work[AtHome[n]], n)})
Sync == /\ work = main /\ \E n \in Given : mln[n] # 0
        /\ led' = [n \in Nums |-> Place(n)] /\ mln' = [n \in Nums |-> 0]
        /\ seed' = [n \in Nums |-> IF Landed(n) THEN seed[n] \cup {Place(n)} ELSE {}]
        \* The lines that it records go, and the old ones.
        /\ ln' = [n \in Nums |-> IF ln[n] = Place(n) \/ ln[n] \in NamesOf(n) THEN 0 ELSE ln[n]]
        /\ UNCHANGED <<main, work, edge, had, know, top, mean, truth, said, hands, branch>>

(* ANOTHER AUTHOR, who lands one move, edit or new document while the branch is open. *)
AnotherLands ==
  /\ theirs < Theirs /\ theirs' = theirs + 1
  /\ \/ \E n \in Given, q \in Names, c \in Ver : LET p == Place(n) IN
           /\ Landed(n) /\ main[p] # None /\ ByRecord(main[p], n)
           /\ c.d = main[p].d /\ c.t >= main[p].t /\ c.x >= main[p].x
           /\ q = p \/ (main[q] = None /\ ~Barred(q, n) /\ (q \notin NamesOf(n) \/ c = main[p]))
           /\ \A m \in Given \ {n} : ~ByRecord(c, m)
           /\ [main EXCEPT ![p] = None, ![q] = c] # main
           /\ Lands({n}, [main EXCEPT ![p] = None, ![q] = c], [m \in Nums |-> IF m = n THEN q ELSE Place(m)])
           /\ UNCHANGED <<led, mean>>
     \/ \E d \in Docs, q \in Names : LET c == [d |-> d, t |-> 0, x |-> 0]
                                          n == CHOOSE k \in Nums \ Given : \A j \in Nums \ Given : k <= j IN
           /\ Nums \ Given # {} /\ truth[d] = 0 /\ (\A m \in Given : mean[m] # d) /\ main[q] = None /\ ~Taken(q)
           /\ main' = Put(main, q, c) /\ led' = [led EXCEPT ![n] = q] /\ seed' = [seed EXCEPT ![n] = {q}]
           /\ had' = [had EXCEPT ![n] = {q}] /\ know' = [know EXCEPT ![n] = {Title(c)}] /\ top' = [top EXCEPT ![n] = c]
           /\ mean' = [mean EXCEPT ![n] = d] /\ UNCHANGED <<mln, edge>>
  /\ UNCHANGED <<work, ln, truth, said, hands, fork, base, walk, reds>>
\* git merges file by file. Where both sides changed one, the author keeps either; or git takes an edit to the name that
\* the other side gave the file.
Merged == LET both == {p \in Names : work[p] # fork[p] /\ main[p] # fork[p] /\ work[p] # main[p]}
              plain == [p \in Names |-> IF work[p] = fork[p] THEN main[p] ELSE work[p]] IN
  {[p \in Names |-> IF p \in K THEN main[p] ELSE plain[p]] : K \in SUBSET both}
  \cup {[plain EXCEPT ![p] = None, ![q] = work[p]] : <<p, q>> \in
          {x \in both \X Names : main[x[1]] = None /\ main[x[2]] = fork[x[1]] /\ fork[x[2]] = None
                                    /\ work[x[2]] = None}}
  \cup {[plain EXCEPT ![p] = None, ![q] = main[p]] : <<p, q>> \in
          {x \in both \X Names : work[x[1]] = None /\ work[x[2]] = fork[x[1]] /\ fork[x[2]] = None
                                    /\ main[x[2]] = None}}
Merge == /\ Behind /\ fork' = main
         /\ \E T \in Merged :
              /\ work' = T /\ base' = T
              /\ walk' = [n \in Nums |-> IF n \notin Given THEN 0 ELSE IF Stands(T, Place(n)) THEN Place(n)
                                          ELSE IF Stands(T, walk[n]) THEN walk[n] ELSE 0]
              \* Of two lines for one number, he keeps one: his, or the one that landed.
              /\ \E K \in SUBSET {n \in Nums : ln[n] # 0 /\ mln[n] # 0} :
                   ln' = [n \in Nums |-> IF n \in K THEN 0 ELSE ln[n]]
              /\ truth' = [d \in Docs |->
                    LET all == {p \in Names : T[p].d = d /\ \A q \in Names : T[q].d = d => T[p].t >= T[q].t}
                        lined == {p \in all : \E n \in Given : mean[n] = d /\ p = ln'[n]}
                        its == {p \in all : \E n \in Given : mean[n] = d /\ p = Place(n)}
                        one(S) == CHOOSE p \in S : TRUE IN
                    IF lined # {} THEN one(lined) ELSE IF its # {} THEN one(its) ELSE IF truth[d] \in all THEN truth[d]
                    ELSE IF all # {} THEN one(all) ELSE 0]
         /\ said' = [n \in Nums |-> ln'[n]]
         /\ UNCHANGED <<Shared, mean, hands, theirs, reds>>

Began == [n \in Nums |-> [d |-> n, t |-> IF n \in Unread THEN 1 ELSE 0, x |-> 0]]
Init ==
  /\ main = [p \in Names |-> IF p <= 2 THEN Began[p] ELSE None] /\ work = main /\ fork = main /\ base = main
  /\ led = [n \in Nums |-> IF n <= 2 THEN n ELSE 0] /\ walk = led /\ mln = [n \in Nums |-> 0] /\ ln = mln
  /\ had = [n \in Nums |-> IF n <= 2 THEN {n} ELSE {}] /\ seed = had /\ edge = {}
  /\ know = [n \in Nums |-> IF n <= 2 THEN {<<n, 0>>} ELSE {}]
  /\ top = [n \in Nums |-> IF n <= 2 THEN Began[n] ELSE None]
  /\ mean = led /\ truth = [d \in Docs |-> IF d <= 2 THEN d ELSE 0]
  /\ said = mln /\ hands = 0 /\ theirs = 0 /\ reds = 0

Next == Move \/ Over \/ Edit \/ Write \/ Copy \/ Delete \/ Unline \/ Adopt \/ Reply \/ Commit
        \/ Land \/ Red \/ Sync \/ AnotherLands \/ Merge
Spec == Init /\ [][Next]_vars

(* WHAT IT PROMISES, of each tree that passes. *)
\* What the record can tell: a title, unless a number given to a mere copy has it too; or what the author said.
Known(n) == LET p == truth[mean[n]] IN
  \/ ByRecord(work[p], n) /\ ~\E m \in Given \ {n} : mean[m] = 0 /\ ByRecord(work[p], m)
  \/ p = said[n] \/ (~Reads(n) /\ ln[n] = 0)
\* A number that has not landed, and whose file is gone, stands nowhere.
Number == Green(work, ln) => \A n \in Given :
            LET h == Home(work, ln, n) IN
            h # 0 /\ mean[n] # 0 /\ truth[mean[n]] # 0 /\ Known(n) =>
              h = truth[mean[n]] \/ Title(work[h]) = Title(work[truth[mean[n]]])
Link == Green(work, ln) => \A n \in Given : \A m \in Given \ {n} :
          Home(work, ln, n) \notin had[m] /\ (Home(work, ln, n) # 0 => Home(work, ln, n) # Home(work, ln, m))
\* The rule finds each name, whenever sync ran.
Named == \A n \in Given : NamesOf(n) = had[n] \cup {led[n]}
\* Who answers what is asked, as it is, arrives; save where a document or a name is lacking.
Lacks == \/ \E n \in Given : mean[n] # 0 /\ truth[mean[n]] \notin {0, Home(work, ln, n)} /\ ~Known(n)
         \/ \E n \in Given : Landed(n) /\ (mean[n] = 0 \/ (truth[mean[n]] = 0 /\ work[Place(n)] # None))
         \/ NoRead(work) # {} \/ Nums \ Given = {} \/ ~\E q \in Names : New(q)
Arrives == <>[](Green(work, ln) \/ Lacks)
Live == Spec /\ WF_vars(Reply) /\ WF_vars(AdoptNew) /\ WF_vars(Merge)
=============================================================================
