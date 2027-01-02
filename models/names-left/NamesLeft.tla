----------------------------- MODULE NamesLeft -----------------------------
(* CAN A NUMBER PASS TO ANOTHER DOCUMENT, OR A FILE NAME TO ANOTHER NUMBER? *)
(*                                                                          *)
(* An author renames, edits, retitles, writes, puts one file over another,  *)
(* copies, deletes, adopts and takes back a line, in every order. tessr     *)
(* reads names, texts, titles, lines and the history alone. What people     *)
(* know is in mean, truth, said and had: no rule reads them, and the        *)
(* promises are judged by them. A tree that passes lands, and a sync        *)
(* records it, or comes later. Another author may land one act meanwhile    *)
(* (Theirs), and a tree that check refuses may land (Reds).                 *)
(*                                                                          *)
(* WHAT IT PROMISES, of each tree that passes.                              *)
(* - Number. A number stands at its document, or at a copy under the same   *)
(*   title, where the record can tell that document, or its author said     *)
(*   where it is by a line, or it is where the Default branch has it.       *)
(* - Once. No document has two numbers, with the same reserve.              *)
(* - Link. No number stands at a name that the Ledger recorded for another, *)
(*   or that the Default branch gives another, or goes to another's         *)
(*   document, and no file is the place of two.                             *)
(* - Arrives. Who answers what is asked, as it is, ends on such a tree.     *)
(*                                                                          *)
(* WHAT IT LEAVES OUT.                                                      *)
(* - A name that no sync recorded: found-name-between shows one that goes   *)
(*   to another number.                                                     *)
(* - Titles between two syncs. Here a title is recorded when it lands. Two  *)
(*   documents retitled since the last sync, then exchanged and landed with *)
(*   no check, pass afterwards: no title says whose each one is.            *)
(* - A document whose text and title both changed since they were recorded, *)
(*   moved with no line. Once such a tree lands, nothing more is claimed of *)
(*   that number. Nor of a document written over in its own file.           *)
(* - What a red landing puts at a number's place. Here the newest version   *)
(*   stays the last one that was its document. In the contract it is what   *)
(*   landed, and the line at the other file says so.                        *)
(* - Two numbers with one title. Nobody here writes the title of another.   *)
(* - A move that git follows from one commit to the next, and that a squash *)
(*   hides. Here a tree is compared with the Default branch in one step.    *)
(* - Two other authors, a rebase, retire, a File registry, a template that  *)
(*   names a file by its number, and links as such.                         *)
(* - Why an old line counts for nothing. Were it read, the tree would be    *)
(*   asked about, and never pass wrongly: the rule spares that question.    *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Docs, Nums, Names, Hands, Unread, Theirs, Reds, Broken
VARIABLES
  main,   \* what the Default branch holds at each name
  work,   \* what the author's tree holds
  fork,   \* what the Default branch held where the author's branch left it, or last merged it
  ln,     \* number -> the name that a relink line of the author's tree gives it, 0 for none
  place,  \* number -> the name where the Default branch has it, 0 for a number not given yet
  seed,   \* number -> the names that the Ledger recorded for it
  know,   \* number -> the titles recorded for it
  top,    \* number -> its newest version on the Default branch
  unread, \* the numbers whose newest version there does not read
  had,    \* number -> each name where the Default branch has had its document (what is so, and no rule reads)
  mean,   \* number -> the document it was given to (the same)
  truth,  \* document -> where its author has it, 0 for nowhere (the same)
  said,   \* number -> the name that its author last said by a line (the same)
  hands, theirs, reds
theirsToo == <<main, place, seed, know, top, unread, had, mean>>
vars == <<theirsToo, work, fork, ln, truth, said, hands, theirs, reds>>

\* A version of a document: whose it is, its title (0 the first, 1 a new one), its text (0 as landed first, 1 edited).
None == [d |-> 0, t |-> 0, x |-> 0]
Ver == [d : Docs, t : {0, 1}, x : {0, 1}]
Title(c) == <<c.d, c.t>>
Given == {n \in Nums : place[n] # 0}
Without(r) == r \in Broken

(* THE RULE. T is the tree, L its lines. *)
\* By the record: its newest text, or a title recorded for it. Where its newest version does not read, its title is not known.
Titles(n) == know[n] \ (IF n \in unread THEN {Title(top[n])} ELSE {})
By(c) == {n \in Given : c # None /\ (c = top[n] \/ Title(c) \in Titles(n))}
Newest(c, n) == c # None /\ (c = top[n] \/ (n \notin unread /\ Title(c) = Title(top[n])))
\* The names of a number: those recorded, and where the Default branch has it.
NamesOf(n) == seed[n] \cup {place[n]}
Taken(p) == {n \in Given : p \in NamesOf(n)}

Fits(T, q, n) == /\ q # 0 /\ T[q] # None
                 /\ Without("a name passes to no other") \/ Taken(q) \subseteq {n}
                 /\ Without("no number takes the document of another") \/ By(T[q]) = {} \/ n \in By(T[q])
Line(T, L, n) == /\ Fits(T, L[n], n)
                 /\ Without("one file has one number") \/ \A m \in Given \ {n} : L[m] # L[n]
                 /\ L[n] \notin NamesOf(n) \ {place[n]}
Left(T, n) == main[place[n]] # None /\ T[place[n]] = None
Exact(T, L, n) == {q \in Names : /\ Left(T, n) /\ T[q] = main[place[n]] /\ main[q] = None /\ Fits(T, q, n)
                                 /\ \/ Without("one file has one number")
                                    \/ \A m \in Given \ {n} : L[m] # q /\ ~(Left(T, m) /\ main[place[m]] = T[q])}
Back(T, n) == {q \in NamesOf(n) : Fits(T, q, n) /\ (By(T[q]) # {} \/ main[q] # None \/ fork[q] # None)}
One(S) == IF Cardinality(S) = 1 THEN CHOOSE q \in S : TRUE ELSE 0
first(a, b) == IF a # 0 THEN a ELSE b
\* Where a number stands: its line, its place on the Default branch, git's exact move from there, a name that it has had.
Home(T, L, n) == LET line == IF Line(T, L, n) THEN L[n] ELSE 0
                     there == IF T[place[n]] # None THEN place[n] ELSE 0 IN
  first(IF Without("the line comes first") THEN first(there, line) ELSE first(line, there),
        first(One(Exact(T, L, n)), One(Back(T, n))))
Homes(T, L) == {Home(T, L, n) : n \in Given} \ {0}
Settled(T, L, n) == LET h == Home(T, L, n) IN h # 0 /\ Newest(T[h], n)

\* The findings. Every file has one, the first that applies.
Lost(T, L) == {n \in Given : seed[n] # {} /\ Home(T, L, n) = 0}
NotRead(T, L) == IF Without("what does not read comes first") THEN {} ELSE
  {n \in unread : LET h == Home(T, L, n) IN
     h = 0 \/ (T[h] # top[n] /\ \E p \in Names \ {h} : T[p] \notin {main[p], fork[p]})}
Open(T, L, p) == {m \in By(T[p]) : ~Settled(T, L, m)}
Others(T, L) == IF Without("the document of another is asked about") THEN {} ELSE
  {p \in Homes(T, L) : Open(T, L, p) # {} /\ \A n \in Given : Home(T, L, n) = p => n \notin By(T[p])}
Free(T, L) == {p \in Names : T[p] # None /\ p \notin Homes(T, L)}
\* A file that stood there before is told and passes, but for one with a claim on a number or a name.
Told(T, L) == {p \in Free(T, L) : fork[p] # None /\ (Without("a claim is refused") \/ (By(T[p]) = {} /\ Taken(p) = {}))}
Old(n, L) == L[n] \in NamesOf(n) \ {place[n]}
Dead(T, L) == {n \in {k \in Given : L[k] # 0} : Home(T, L, n) # L[n] /\ ~Old(n, L)}
\* A file that the tree itself moves, and that does not read, is a finding at that file (ADR-40.2.5).
Fails(T) == \E p \in Names, n \in unread : T[p] = top[n] /\ T[p] # main[p]
Green(T, L) == /\ Lost(T, L) = {} /\ NotRead(T, L) = {} /\ Others(T, L) = {} /\ Dead(T, L) = {}
               /\ Free(T, L) \ Told(T, L) = {} /\ ~Fails(T)
Adoptable(p) == /\ p \in Free(work, ln) /\ NotRead(work, ln) = {} /\ \A n \in Given : ln[n] # p
                /\ Without("a name passes to no other") \/ Taken(p) = {}
                /\ Without("the document of an open number is not adopted") \/ Open(work, ln, p) = {}

(* THE AUTHOR. *)
Put(T, p, c) == [T EXCEPT ![p] = c]
Goes(p, q) == [d \in Docs |-> IF truth[d] = p THEN q ELSE IF truth[d] = q THEN 0 ELSE truth[d]]
Rename(p, q) == /\ work' = [work EXCEPT ![q] = work[p], ![p] = None] /\ truth' = Goes(p, q)
Act == /\ hands < Hands /\ hands' = hands + 1 /\ UNCHANGED <<theirsToo, fork, theirs, reds>>
\* Renamed, or put over another file. An old version put over its own document is that document, where no newer copy is left:
\* of two copies, nobody means the older one.
Move == /\ Act /\ UNCHANGED <<ln, said>> /\ \E p, q \in Names : p # q /\ work[p] # None
             /\ IF work[q] # None /\ work[p].d = work[q].d /\ truth[work[q].d] = q
                THEN /\ \A r \in Names \ {p, q} : work[r].d = work[p].d => work[r].t <= work[p].t
                     /\ work' = [work EXCEPT ![q] = work[p], ![p] = None] /\ UNCHANGED truth ELSE Rename(p, q)
\* Nobody edits a copy: that is a new document.
Edit == /\ Act /\ UNCHANGED <<ln, truth, said>> /\ \E p \in Names, t \in {0, 1} :
             /\ work[p] # None /\ truth[work[p].d] = p /\ t >= work[p].t /\ [work[p] EXCEPT !.t = t, !.x = 1] # work[p]
             /\ \A q \in Names \ {p} : Title(work[q]) # <<work[p].d, t>>
             /\ work' = Put(work, p, [work[p] EXCEPT !.t = t, !.x = 1])
Write == /\ Act /\ UNCHANGED <<ln, said>> /\ \E p \in Names, d \in Docs :
              /\ \A n \in Given : mean[n] # d /\ truth[d] = 0 /\ work[p] = None
              /\ work' = Put(work, p, [d |-> d, t |-> 0, x |-> 0]) /\ truth' = [truth EXCEPT ![d] = p]
\* A copy of a landed document, as it is or as it was, at a free name. A copy of the newest version left at the place of a
\* document that moved is a limit of ADR-5.2: the number stays there.
Copy == /\ Act /\ UNCHANGED <<ln, truth, said>> /\ \E p \in Names, n \in Given :
             /\ work[p] = None /\ mean[n] # 0 /\ truth[mean[n]] # 0
             /\ \E c \in {work[truth[mean[n]]], [d |-> mean[n], t |-> 0, x |-> 0]} :
                  Title(c) \in know[n] /\ (p = place[n] => Title(c) # Title(top[n])) /\ work' = Put(work, p, c)
Delete == /\ Act /\ UNCHANGED <<ln, truth, said>>
          /\ \E p \in Names : work[p] # None /\ (\A d \in Docs : truth[d] # p) /\ work' = Put(work, p, None)
Unline == /\ Act /\ UNCHANGED <<work, truth>>
          /\ \E n \in Nums : ln[n] # 0 /\ ln' = [ln EXCEPT ![n] = 0] /\ said' = [said EXCEPT ![n] = 0]

Own(n, p) == mean[n] # 0 /\ truth[mean[n]] = p
\* What the record would tell if every version read: no rule reads it.
Would(n, c) == c # None /\ (c = top[n] \/ Title(c) \in know[n])
\* tessr adopt, typed or printed. Of two files alike, the one that gets a number of its own is the copy.
Adopts(p) == /\ Adoptable(p) /\ Nums \ Given # {} /\ UNCHANGED <<main, top, unread, seed, had, work, fork, ln, said, hands, theirs, reds>>
  /\ LET n == CHOOSE k \in Nums \ Given : \A j \in Nums \ Given : k <= j
         twins == {m \in By(work[p]) : Own(m, p) /\ Settled(work, ln, m)}
         d == {e \in Docs : truth[e] = p /\ \A m \in twins : mean[m] # e} IN
     /\ place' = [place EXCEPT ![n] = p] /\ know' = [know EXCEPT ![n] = {Title(work[p])}]
     /\ truth' = [e \in Docs |-> IF \E m \in twins : mean[m] = e THEN Home(work, ln, CHOOSE m \in twins : mean[m] = e) ELSE truth[e]]
     \* Past the limit that Known states, a document can get a second number: nothing more is claimed of the first.
     /\ mean' = [m \in Nums |-> IF m = n THEN IF d = {} THEN 0 ELSE CHOOSE e \in d : TRUE
                                ELSE IF Own(m, p) /\ ~Would(m, work[p]) THEN 0 ELSE mean[m]]
Adopt == \E p \in Names : Adopts(p)
AdoptNew == \E p \in Names : (\A n \in Given : ~Own(n, p)) /\ (\E d \in Docs : truth[d] = p) /\ Adopts(p)

(* THE ANSWERS, each given by an author who says what is. *)
New(q) == work[q] = None /\ Taken(q) = {}
Aside(p) == (\E q \in Names : New(q) /\ Rename(p, q)) /\ UNCHANGED ln
\* tessr relink n p. Where the line would not count, the file takes a new name first.
Relink(n, p) == LET to(q) == [ln EXCEPT ![n] = q] IN
  IF Line(work, to(p), n) THEN ln[n] # p /\ ln' = to(p) /\ UNCHANGED <<work, truth>>
  ELSE \E q \in Names : New(q) /\ Rename(p, q) /\ ln' = to(q)
Restore(n) == /\ mean[n] # 0 /\ truth[mean[n]] = 0 /\ work[place[n]] = None /\ UNCHANGED ln
              /\ work' = Put(work, place[n], top[n]) /\ truth' = [truth EXCEPT ![mean[n]] = place[n]]
Answer ==
  \/ \E n \in Lost(work, ln) : Restore(n) \/ \E p \in Names : Own(n, p) /\ Relink(n, p)
  \/ \E p \in Others(work, ln) : Aside(p)
  \/ \E p \in Free(work, ln) :
       \* A copy: its author takes it away.
       \/ (\A d \in Docs : truth[d] # p) /\ work' = Put(work, p, None) /\ UNCHANGED <<ln, truth>>
       \/ Taken(p) # {} /\ Aside(p)
       \/ \E n \in Given : Own(n, p) /\ n \in By(work[p]) /\ Relink(n, p)
  \/ \E n \in Dead(work, ln) : IF Own(n, ln[n]) THEN Relink(n, ln[n])
                               ELSE ln' = [ln EXCEPT ![n] = 0] /\ UNCHANGED <<work, truth>>
Reply == /\ NotRead(work, ln) = {} /\ Answer /\ UNCHANGED <<theirsToo, fork, hands, theirs, reds>>
         /\ said' = [n \in Nums |-> IF ln'[n] # 0 THEN ln'[n] ELSE IF mean[n] # 0 /\ truth'[mean[n]] # said[n] THEN 0 ELSE said[n]]
\* The one answer where a version does not read: a version that reads, on the Default branch.
Mend == /\ (NotRead(work, ln) # {} \/ Fails(work)) /\ unread' = {}
        /\ UNCHANGED <<main, place, seed, know, top, had, mean, work, fork, ln, truth, said, hands, theirs, reds>>

(* THE DEFAULT BRANCH. *)
\* The numbers of S land with the tree T, each at its file.
Lands(S, T, at) ==
  /\ main' = T /\ place' = [n \in Nums |-> IF n \in S THEN at[n] ELSE place[n]]
  /\ seed' = [n \in Nums |-> IF n \in S /\ seed[n] = {} THEN {at[n]} ELSE seed[n]]
  /\ had' = [n \in Nums |-> IF n \in S THEN had[n] \cup {at[n]} ELSE had[n]]
  /\ know' = [n \in Nums |-> IF n \in S THEN know[n] \cup {Title(T[at[n]])} ELSE know[n]]
  /\ top' = [n \in Nums |-> IF n \in S THEN T[at[n]] ELSE top[n]]
  /\ unread' = {n \in unread : n \notin S \/ T[at[n]] = top[n]}
Behind == fork # main
AtHome == [n \in Nums |-> IF n \in Given THEN Home(work, ln, n) ELSE 0]
Landing(S) ==
  /\ Lands(S, work, AtHome) /\ fork' = work /\ UNCHANGED <<work, ln, said, hands, theirs>>
  \* Of two files alike that land, the one at the number's place is the document.
  /\ truth' = [d \in Docs |-> LET at == {AtHome[n] : n \in {m \in S : mean[m] = d}} IN
                 IF truth[d] # 0 /\ \E p \in at : Title(work[p]) = Title(work[truth[d]]) THEN CHOOSE p \in at : TRUE ELSE truth[d]]
  \* Past the limit that Known states, and of a document written over in its own file, nothing more is claimed.
  /\ mean' = [n \in Nums |-> IF mean[n] # 0 /\ n \in S /\ (IF truth[mean[n]] = 0 THEN work[AtHome[n]].d # mean[n]
                                ELSE Title(work[AtHome[n]]) # Title(work[truth[mean[n]]])) THEN 0 ELSE mean[n]]
Land == /\ ~Behind /\ Green(work, ln) /\ (work # main \/ \E n \in Given : seed[n] = {} /\ AtHome[n] # 0)
        /\ Landing({n \in Given : AtHome[n] # 0}) /\ UNCHANGED reds
\* A tree that check refuses lands all the same. The numbers whose own documents are at their places land. One refused for
\* a version that does not read is a limit of ADR-5.2: landed, it covers that version, and nothing tells what it held.
Red == /\ reds < Reds /\ reds' = reds + 1 /\ ~Behind /\ ~Green(work, ln) /\ work # main /\ NotRead(work, ln) = {}
       /\ Landing({n \in Given : AtHome[n] # 0 /\ n \in By(work[AtHome[n]])})
Sync == /\ work = main /\ \E n \in Given : place[n] \notin seed[n] \/ ln[n] # 0
        /\ seed' = [n \in Nums |-> IF seed[n] # {} THEN seed[n] \cup {place[n]} ELSE {}]
        /\ ln' = [n \in Nums |-> IF n \in Given /\ ln[n] \in NamesOf(n) THEN 0 ELSE ln[n]]
        /\ ln' # ln \/ seed' # seed
        /\ UNCHANGED <<main, place, know, top, unread, had, mean, work, fork, truth, said, hands, theirs, reds>>

(* ANOTHER AUTHOR, who lands one move or edit while the branch is open. git merges it file by file. *)
AnotherLands ==
  /\ theirs < Theirs /\ theirs' = theirs + 1 /\ UNCHANGED <<mean, work, fork, ln, truth, said, hands, reds>>
  /\ \E n \in Given, q \in Names, c \in Ver : LET p == place[n] IN
       /\ seed[n] # {} /\ main[p] # None /\ n \in By(main[p]) /\ c.d = main[p].d /\ c.t >= main[p].t /\ c.x >= main[p].x
       /\ (q = p \/ (main[q] = None /\ Taken(q) = {})) /\ By(c) \subseteq {n}
       /\ [main EXCEPT ![p] = None, ![q] = c] # main
       /\ Lands({n}, [main EXCEPT ![p] = None, ![q] = c], [m \in Nums |-> IF m = n THEN q ELSE place[m]])
\* A branch that left long ago brings back a line that landed once.
MetAgain == /\ theirs < Theirs /\ theirs' = theirs + 1 /\ \E n \in Given : \E p \in seed[n] : ln[n] = 0 /\ ln' = [ln EXCEPT ![n] = p]
            /\ UNCHANGED <<theirsToo, work, fork, truth, said, hands, reds>>
Merged == LET both == {p \in Names : work[p] # fork[p] /\ main[p] # fork[p] /\ work[p] # main[p]}
              plain == [p \in Names |-> IF work[p] = fork[p] THEN main[p] ELSE work[p]] IN
  {[p \in Names |-> IF p \in K THEN main[p] ELSE plain[p]] : K \in SUBSET both}
  \* An edit taken to the name that the other side gave the file.
  \cup {[plain EXCEPT ![p] = None, ![q] = work[p]] : <<p, q>> \in
          {x \in both \X Names : main[x[1]] = None /\ main[x[2]] = fork[x[1]] /\ fork[x[2]] = None /\ work[x[2]] = None}}
  \cup {[plain EXCEPT ![p] = None, ![q] = main[p]] : <<p, q>> \in
          {x \in both \X Names : work[x[1]] = None /\ work[x[2]] = fork[x[1]] /\ fork[x[2]] = None /\ main[x[2]] = None}}
Merge == /\ Behind /\ fork' = main /\ UNCHANGED <<theirsToo, ln, hands, theirs, reds>>
         /\ \E T \in Merged :
              /\ work' = T
              /\ truth' = [d \in Docs |->
                    LET all == {p \in Names : T[p].d = d /\ \A q \in Names : T[q].d = d => T[p].t >= T[q].t}
                        its == {p \in all : \E n \in Given : mean[n] = d /\ p = ln[n]}
                        there == {p \in all : \E n \in Given : mean[n] = d /\ p = place[n]}
                        any(S) == CHOOSE p \in S : TRUE IN
                    IF its # {} THEN any(its) ELSE IF there # {} THEN any(there) ELSE IF truth[d] \in all THEN truth[d]
                    ELSE IF all # {} THEN any(all) ELSE 0]
         /\ said' = ln

Began == [n \in Nums |-> [d |-> n, t |-> IF n \in Unread THEN 1 ELSE 0, x |-> 0]]
Init ==
  /\ main = [p \in Names |-> IF p <= 2 THEN Began[p] ELSE None] /\ work = main /\ fork = main
  /\ place = [n \in Nums |-> IF n <= 2 THEN n ELSE 0] /\ ln = [n \in Nums |-> 0] /\ said = ln
  /\ had = [n \in Nums |-> IF n <= 2 THEN {n} ELSE {}] /\ seed = had
  /\ know = [n \in Nums |-> IF n <= 2 THEN {<<n, 0>>, Title(Began[n])} ELSE {}]
  /\ top = [n \in Nums |-> IF n <= 2 THEN Began[n] ELSE None] /\ unread = Unread
  /\ mean = place /\ truth = [d \in Docs |-> IF d <= 2 THEN d ELSE 0]
  /\ hands = 0 /\ theirs = 0 /\ reds = 0
Next == Move \/ Edit \/ Write \/ Copy \/ Delete \/ Unline \/ Adopt \/ Reply \/ Mend \/ Land \/ Red \/ Sync
        \/ AnotherLands \/ MetAgain \/ Merge
Spec == Init /\ [][Next]_vars

(* WHAT IT PROMISES, of each tree that passes. *)
\* What the record can tell: a title, unless a number given to a mere copy has it too; or what the author said.
Known(n) == LET p == truth[mean[n]] IN
  \/ Would(n, work[p]) /\ ~\E m \in Given \ {n} : mean[m] = 0 /\ Would(m, work[p])
  \/ p = said[n]
  \/ p = place[n] /\ said[n] \in {0, p}
Number == Green(work, ln) => \A n \in Given :
            LET h == Home(work, ln, n) IN
            h # 0 /\ mean[n] # 0 /\ truth[mean[n]] # 0 /\ Known(n) =>
              h = truth[mean[n]] \/ Title(work[h]) = Title(work[truth[mean[n]]])
\* No document has two numbers.
Once == \A n, m \in Given : n # m /\ mean[n] # 0 => mean[n] # mean[m]
Link == Green(work, ln) => \A n \in Given : \A m \in Given \ {n} :
          Home(work, ln, n) \notin NamesOf(m) /\ (Home(work, ln, n) # 0 => Home(work, ln, n) # Home(work, ln, m))
          /\ (Home(work, ln, n) \notin {0, place[n]} => By(work[Home(work, ln, n)]) # {m})
\* What is given up: a name that no sync saw, between two landings, can lead to another number.
Every == Green(work, ln) => \A n \in Given : \A m \in Given \ {n} : Home(work, ln, n) \notin had[m]
Lacks == \/ \E n \in Given : mean[n] # 0 /\ truth[mean[n]] \notin {0, Home(work, ln, n)} /\ ~Known(n)
         \/ \E n \in Given : seed[n] # {} /\ (mean[n] = 0 \/ (truth[mean[n]] = 0 /\ work[place[n]] # None))
         \/ Nums \ Given = {} \/ ~\E q \in Names : New(q)
Arrives == <>[](Green(work, ln) \/ Lacks)
Live == Spec /\ WF_vars(Reply) /\ WF_vars(AdoptNew) /\ WF_vars(Mend) /\ WF_vars(Merge)
=============================================================================
