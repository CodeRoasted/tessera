----------------------------- MODULE NamesLeft -----------------------------
(* CAN A NUMBER PASS TO ANOTHER DOCUMENT, OR A FILE NAME TO ANOTHER NUMBER? *)
(*                                                                          *)
(* A number is given to a document, and stands at the file that a line of   *)
(* the tree names, else where the Default branch has it. An author renames, *)
(* edits, retitles, writes, deletes, copies an old version, adopts, and     *)
(* takes back a line, in every order. tessr reads names, texts, titles and  *)
(* lines alone. What people know, which document is whose, is in mean,      *)
(* truth and said: no rule reads them, and the promises are judged by them. *)
(* A tree that passes lands. A sync records it, or comes later.             *)
(*                                                                          *)
(* WHAT IT PROMISES, of each tree that passes.                              *)
(* - Number. A number stands at its document, or at a copy under the same   *)
(*   title, where the record can tell that document or its author said      *)
(*   where it is by a line.                                                 *)
(* - Link. No number stands at a name that another number has had, and no   *)
(*   file is the place of two.                                              *)
(* - Arrives. Who answers what is asked, as it is, ends on such a tree.     *)
(*                                                                          *)
(* WHAT IT LEAVES OUT.                                                      *)
(* - A document whose text and title both changed since they were recorded, *)
(*   moved with no line: the record cannot tell it. Once such a tree lands, *)
(*   nothing more is claimed of that number.                                *)
(* - Two documents with one title, or with none: nobody here gives a file   *)
(*   the title of another. One text under another title.                    *)
(* - Two branches at once, a branch that is behind, a rebase: the tree that *)
(*   is judged is the one that lands.                                       *)
(* - A document written over in its own file: notice[title] tells it.       *)
(* - A template that names a file by its number: a new name is always free. *)
(* - retire, a File registry, the hook, a colleague's numbers, a reset.     *)
(* - Links as such. Link is on names: a relative link in a file that moves  *)
(*   changes its path, and nothing here holds it.                           *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Docs, Nums, Names, Hands, Unread, Broken
VARIABLES
  main,   \* what the Default branch holds at each name
  work,   \* what the author's tree holds
  ln,     \* number -> the name that a relink line of the author's tree gives it, 0 for none
  led,    \* number -> the name that the Ledger records, 0 for a number not given yet
  mln,    \* number -> the name that a landed line gives it, and that no sync has recorded, 0 for none
  had,    \* number -> each name where the Default branch has had its document
  know,   \* number -> the titles recorded for it
  top,    \* number -> its newest version on the Default branch
  mean,   \* number -> the document it was given to (what people know, and no rule reads)
  truth,  \* document -> where its author has it, 0 for nowhere (the same)
  said,   \* number -> the name that its author last said by a line (the same)
  hands
vars == <<main, work, ln, led, mln, had, know, top, mean, truth, said, hands>>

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
Others(p, n) == \E m \in Given \ {n} : p \in had[m] \/ led[m] = p
Barred(p, n) == Others(p, n) /\ "a name passes on" \notin Broken
Stands(T, p) == p # 0 /\ T[p] # None
\* Where the Default branch has the number.
Place(n) == IF mln[n] # 0 THEN mln[n] ELSE led[n]
\* A line counts where its file stands. One to a name that the number had before counts where its document is there and
\* not at its place, or where its place is empty.
Counts(T, L, n) == LET p == L[n] IN
  /\ Stands(T, p) /\ ~Barred(p, n)
  \* One file, one number.
  /\ "two numbers for one file" \in Broken \/ ~\E m \in Given \ {n} : L[m] = p
  /\ ByRecord(T[p], n) \/ "a line takes any document" \in Broken \/ ~\E m \in Given \ {n} : ByRecord(T[p], m)
  /\ \/ p \notin had[n] \/ p = Place(n) \/ ~Stands(T, Place(n))
     \/ (ByRecord(T[p], n) /\ ~ByRecord(T[Place(n)], n))
Followed(T, L, n) == {q \in Names :
  /\ T[q] = main[Place(n)] /\ T[q] # None /\ main[q] = None /\ ~Barred(q, n)
  /\ "two numbers for one file" \in Broken \/ ~\E m \in Given \ {n} : L[m] = q
  \* Of two documents alike that both left, git cannot tell which one came.
  /\ \/ "two numbers for one file" \in Broken
     \/ ~\E m \in Given \ {n} : had[m] # {} /\ main[Place(m)] = main[Place(n)] /\ T[Place(m)] = None}
Home(T, L, n) ==
  LET line == IF Counts(T, L, n) THEN L[n] ELSE 0
      landed == IF Stands(T, mln[n]) THEN mln[n] ELSE 0
      \* a name that the Default branch has emptied: by the text or the title alone
      record == IF Stands(T, led[n]) /\ (mln[n] = 0 \/ ByRecord(T[led[n]], n) \/ "the place before the line" \in Broken)
                THEN led[n] ELSE 0
      follow == IF Cardinality(Followed(T, L, n)) = 1 THEN CHOOSE q \in Followed(T, L, n) : TRUE ELSE 0
      first(a, b) == IF a # 0 THEN a ELSE b
  IN IF "the place before the line" \in Broken THEN first(record, first(line, follow))
     ELSE first(line, first(landed, first(record, follow)))
Homes(T, L) == {Home(T, L, n) : n \in Given} \ {0}
\* The number's own place holds its document. Nothing is read in any other file.
Settled(T, L, n) == LET h == Home(T, L, n) IN h # 0 /\ Newest(T[h], n)
Open(T, L, n) == n \in Given /\ ~Settled(T, L, n)

\* The findings.
Lost(T, L) == {n \in Given : Home(T, L, n) = 0 /\ had[n] # {}}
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
     /\ p \in had[n] \cup {led[n]} /\ ~ByRecord(T[p], n)
     /\ \E m \in Given \ {n} : Open(T, L, m) /\ ByRecord(T[p], m)}
Free(T, L) == {p \in Names : T[p] # None /\ p \notin Homes(T, L)}
May(T, L, p) == {n \in Given :
  Open(T, L, n) /\ (ByRecord(T[p], n) \/ (p \in had[n] /\ ~\E m \in Given : ByRecord(T[p], m)))}
Taken(p) == \E n \in Given : p \in had[n] \/ led[n] = p
NoRead(T) == {p \in Names : \E n \in Unread : T[p] = [d |-> n, t |-> 1, x |-> 0] /\ T[p] = top[n]}
Dead(T, L) == {n \in {k \in Given : L[k] # 0} :
  IF "the place before the line" \in Broken THEN Home(T, L, n) # L[n] ELSE
       \/ ~Stands(T, L[n])
       \/ (L[n] \notin had[n] /\ Home(T, L, n) # L[n])   \* one to a name that the number had is an old line
       \/ ("two numbers for one file" \notin Broken /\ \E m \in Given \ {n} : L[m] = L[n])}
Green(T, L) ==
  Dead(T, L) = {} /\ Lost(T, L) = {} /\ NotRead(T, L) = {} /\ Wrong(T, L) = {} /\ Free(T, L) = {} /\ NoRead(T) = {}

Adoptable(p) == /\ p \in Free(work, ln)
                /\ ("the place before the line" \in Broken \/ \A n \in Given : ln[n] # p)
                /\ ("a name passes on" \in Broken \/ ~Taken(p))
                /\ ("adoption asks nothing" \in Broken \/ ~\E n \in Given : Open(work, ln, n) /\ ByRecord(work[p], n))

(* THE AUTHOR. *)
Put(T, p, c) == [T EXCEPT ![p] = c]
\* What people know of a file that goes to q, or is written over.
Goes(p, q) == [d \in Docs |-> IF truth[d] = p THEN q ELSE IF truth[d] = q THEN 0 ELSE truth[d]]
Rename(p, q) == /\ work' = [work EXCEPT ![q] = work[p], ![p] = None] /\ truth' = Goes(p, q)
Same == UNCHANGED <<main, led, mln, had, know, top, mean>>
Act == /\ hands < Hands /\ hands' = hands + 1
Move == /\ Act /\ \E p, q \in Names : work[p] # None /\ work[q] = None /\ Rename(p, q)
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
Unline == /\ Act /\ \E n \in Nums : ln[n] # 0 /\ ln' = [ln EXCEPT ![n] = 0] /\ said' = [said EXCEPT ![n] = 0]
          /\ UNCHANGED <<work, truth>> /\ Same

\* tessr adopt, typed or printed.
Adopts(p) == /\ Adoptable(p) /\ Nums \ Given # {}
  /\ LET n == CHOOSE k \in Nums \ Given : \A j \in Nums \ Given : k <= j
         d == {e \in Docs : truth[e] = p /\ \A m \in Given : mean[m] # e} IN
     /\ led' = [led EXCEPT ![n] = p] /\ know' = [know EXCEPT ![n] = {Title(work[p])}]
     /\ top' = [top EXCEPT ![n] = work[p]]
     /\ mean' = [mean EXCEPT ![n] = IF d = {} THEN 0 ELSE CHOOSE e \in d : TRUE]
     \* Of two files alike, the one that gets a number of its own is the copy.
     /\ truth' = [e \in Docs |-> LET m == {k \in Given : mean[k] = e /\ Home(work, ln, k) # 0} IN
          IF truth[e] = p /\ \E k \in m : Title(work[Home(work, ln, k)]) = Title(work[p])
          THEN Home(work, ln, CHOOSE k \in m : TRUE) ELSE truth[e]]
  /\ UNCHANGED <<main, work, ln, mln, had, said, hands>>
Adopt == \E p \in Names : Adopts(p)
Numbered(p) == \E n \in Given : mean[n] # 0 /\ truth[mean[n]] = p
AdoptNew == \E p \in Names : ~Numbered(p) /\ Adopts(p)

\* Each answer, given by an author who says what is.
New(q) == work[q] = None /\ ~Taken(q)
Own(n, p) == mean[n] # 0 /\ truth[mean[n]] = p
Relink(n, p) == /\ ~Barred(p, n) /\ p \notin Homes(work, ln) \ {Home(work, ln, n)} /\ ln' = [ln EXCEPT ![n] = p]
Untitled(c) == [c EXCEPT !.t = 1, !.x = 1]
Answer ==
  \/ \E n \in Lost(work, ln) : \E p \in Names : Own(n, p) /\ ln[n] # p /\ Relink(n, p) /\ UNCHANGED <<work, truth>>
  \/ \E n \in NotRead(work, ln) : LET h == Home(work, ln, n) IN
        \/ Own(n, h) /\ Relink(n, h) /\ UNCHANGED <<work, truth>>
        \/ ~Own(n, h) /\ (\E q \in Names : New(q) /\ Rename(h, q)) /\ UNCHANGED ln
  \/ \E p \in Wrong(work, ln) : (\E q \in Names : New(q) /\ Rename(p, q)) /\ UNCHANGED ln
  \/ \E p \in Free(work, ln) \ Wrong(work, ln) : LET may == May(work, ln, p) IN
        \/ \E n \in may : /\ Own(n, p)
              /\ IF Home(work, ln, n) = 0 THEN ln[n] # p /\ Relink(n, p) /\ UNCHANGED <<work, truth>>
                 ELSE (\E q \in Names : New(q) /\ Rename(Home(work, ln, n), q)) /\ UNCHANGED ln
        \/ /\ ~\E n \in may : Own(n, p)
           /\ \/ Taken(p) /\ (\E q \in Names : New(q) /\ Rename(p, q)) /\ UNCHANGED ln
              \* An old copy: its author takes it away.
              \/ /\ ~Taken(p) /\ (\E n \in may : ByRecord(work[p], n)) /\ (\A d \in Docs : truth[d] # p)
                 /\ work' = Put(work, p, None) /\ UNCHANGED <<ln, truth>>
  \/ \E n \in Dead(work, ln) :
        /\ LET p == IF mean[n] = 0 THEN 0 ELSE truth[mean[n]] IN
           IF p \in {0, Place(n)} \/ "the place before the line" \in Broken THEN ln' = [ln EXCEPT ![n] = 0]
           ELSE Relink(n, p)
        /\ UNCHANGED <<work, truth>>

Reply == /\ Answer /\ UNCHANGED hands /\ Same
         /\ said' = [n \in Nums |-> IF ln'[n] # 0 THEN ln'[n]
                                    ELSE IF mean[n] # 0 /\ truth'[mean[n]] = Place(n) THEN 0 ELSE said[n]]

Land == /\ Green(work, ln) /\ (work # main \/ \E n \in Given : had[n] = {})
        /\ main' = work
        /\ LET h == [n \in Nums |-> IF n \in Given THEN Home(work, ln, n) ELSE 0] IN
           /\ mln' = [n \in Nums |-> IF h[n] = led[n] THEN 0 ELSE h[n]]
           /\ had' = [n \in Nums |-> IF h[n] = 0 THEN had[n] ELSE had[n] \cup {h[n]}]
           /\ know' = [n \in Nums |-> IF h[n] = 0 THEN know[n] ELSE know[n] \cup {Title(work[h[n]])}]
           /\ top' = [n \in Nums |-> IF h[n] = 0 THEN top[n] ELSE work[h[n]]]
           \* Past the limit that Known states, nothing more is claimed of the number.
           /\ mean' = [n \in Nums |-> IF mean[n] # 0 /\ h[n] # 0 /\ truth[mean[n]] # 0
                                        /\ Title(work[h[n]]) # Title(work[truth[mean[n]]]) THEN 0 ELSE mean[n]]
        /\ UNCHANGED <<work, ln, led, truth, said, hands>>
Sync == /\ work = main /\ \E n \in Given : mln[n] # 0
        /\ led' = [n \in Nums |-> Place(n)] /\ mln' = [n \in Nums |-> 0]
        \* The lines that it records go, and the old ones.
        /\ ln' = [n \in Nums |-> IF ln[n] = Place(n) \/ ln[n] \in had[n] THEN 0 ELSE ln[n]]
        /\ UNCHANGED <<main, work, had, know, top, mean, truth, said, hands>>

Init ==
  /\ \E two \in {1, 2} :
     LET first == [n \in Nums |-> [d |-> n, t |-> IF n \in Unread THEN 1 ELSE 0, x |-> 0]] IN
     /\ main = [p \in Names |-> IF p <= 2 THEN first[p] ELSE None]
     /\ led = [n \in Nums |-> IF n <= 2 THEN n ELSE 0]
     /\ know = [n \in Nums |-> IF n <= 2 THEN {<<n, 0>>} ELSE {}]
     /\ top = [n \in Nums |-> IF n <= 2 THEN first[n] ELSE None]
  /\ work = main /\ ln = [n \in Nums |-> 0] /\ mln = [n \in Nums |-> 0]
  /\ had = [n \in Nums |-> IF n <= 2 THEN {n} ELSE {}]
  /\ mean = [n \in Nums |-> IF n <= 2 THEN n ELSE 0]
  /\ truth = [d \in Docs |-> IF d <= 2 THEN d ELSE 0]
  /\ said = [n \in Nums |-> 0] /\ hands = 0

Next == Move \/ Edit \/ Write \/ Copy \/ Delete \/ Unline \/ Adopt \/ Reply \/ Land \/ Sync
Spec == Init /\ [][Next]_vars

(* WHAT IT PROMISES, of each tree that passes. *)
Known(n) == LET p == truth[mean[n]] IN ByRecord(work[p], n) \/ p = said[n] \/ (~Reads(n) /\ ln[n] = 0)
Number == Green(work, ln) => \A n \in Given : mean[n] # 0 /\ truth[mean[n]] # 0 /\ Known(n) =>
            LET h == Home(work, ln, n) IN
            h = truth[mean[n]] \/ Title(work[h]) = Title(work[truth[mean[n]]])
Link == Green(work, ln) => \A n \in Given : \A m \in Given \ {n} :
          Home(work, ln, n) \notin had[m] /\ (Home(work, ln, n) # 0 => Home(work, ln, n) # Home(work, ln, m))
\* Who answers what is asked, as it is, arrives; save where a document or a name is lacking.
Lacks == \/ \E n \in Given : mean[n] # 0 /\ truth[mean[n]] \notin {0, Home(work, ln, n)} /\ ~Known(n)
         \/ \E n \in Given : had[n] # {} /\ (mean[n] = 0 \/ truth[mean[n]] = 0)
         \/ NoRead(work) # {} \/ Nums \ Given = {} \/ ~\E q \in Names : New(q)
Arrives == <>[](Green(work, ln) \/ Lacks)
Live == Spec /\ WF_vars(Reply) /\ WF_vars(AdoptNew)
=============================================================================
