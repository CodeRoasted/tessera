------------------------------ MODULE CoreRules ------------------------------
(* THE CORE RULES, ALL AT ONCE: DOES A CITATION STILL LEAD TO WHAT ITS       *)
(* AUTHOR MEANT, OR IS IT ASKED ABOUT?                                       *)
(*                                                                          *)
(* Tessera gives numbers, prefixes and sections. Registries are declared,   *)
(* ended and declared again, sections move, the Horizon advances, and two   *)
(* authors work at once. This file is the rules of the record "What Tessera *)
(* gave keeps its meaning", as a small machine: a few facts, and the acts   *)
(* that change them. A checker, TLC, takes the acts in every possible order *)
(* and looks for one that breaks a promise. If there is one, it prints it   *)
(* act by act.                                                              *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - KeptOrQuestioned. In each commit, a line that the check lets pass      *)
(*   leads to what its author meant.                                        *)
(* - RightRepair. A new Address that the check gives holds the section that *)
(*   the line means.                                                        *)
(* - LateBranch. A branch is refused for what it changed, never for what    *)
(*   main did since, but for one thing: a registry that had no number when  *)
(*   the branch left, and gave its first one since under another prefix.    *)
(* - WayOut. From each state of a working tree, refused or not, four steps  *)
(*   at most of what is printed lead to a tree that passes, where each line *)
(*   that is left means what it meant.                                      *)
(*                                                                          *)
(* THE LIMITS, let in by their names in Limits. Each found-*.cfg shows one: *)
(* it leaves the name out, or takes the act "rows".                         *)
(* - "a line accepted before it lands". A refused line is accepted as debt  *)
(*   in the change that writes it, or at a merge whose two sides mean two   *)
(*   sections by it. The commit then ends the question.                     *)
(* - "a word on a late branch". A branch holds a word. Main declares a     *)
(*   registry of that prefix and gives that number. The merge reads the     *)
(*   word as an id.                                                         *)
(* - "two repositories merged, unprepared". Both used one prefix.           *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED.                                               *)
(* - Git gives the commit that a branch left, the parents of a merge, and   *)
(*   the lines that stand in each. A rebase reads as the merge that it      *)
(*   replaces.                                                              *)
(* - Each landing runs the check. A person who answers answers rightly, and *)
(*   takes out a line when what it meant is gone.                           *)
(* - A line is written, and committed before the page changes again. Two    *)
(*   sections with one title are ../one-title's.                            *)
(* - A section moved to another page leaves its line in the moves file.     *)
(* - Two registries never give their first number under one prefix at once.  *)
(*   ADR-2 says what the read-back of a push refuses to a clone that is     *)
(*   behind.                                                                *)
(* - The ledger of registry a records two prefixes, S and P, as a           *)
(*   repository that changed it once under an earlier build: its table may  *)
(*   declare either, and no other.                                          *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code. A test puts small inputs to the function that `check` calls. *)
(* - Two rows that exchange their ids when a Row form changes: the act      *)
(*   "rows", which found-rows-exchanged.cfg alone takes.                    *)
(* - File names and glossary names, documents that move without a number in *)
(*   their name, retired names, drafts, scopes, cite policies.              *)
(* - A merge in which both sides changed one page line by line: here one    *)
(*   side's page is kept. Two merges open at once.                          *)
(* - Anything larger than the limits of the .cfg files: three registries,   *)
(*   five prefixes, five lines, two pages; four acts of all kinds, or six   *)
(*   of the kinds that one file names.                                      *)
(* - How often a right line is asked about.                                 *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from a release of            *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-all.cfg CoreRules.tla             *)
(* The first line of each .cfg file says what to expect. A pass-*.cfg must  *)
(* end with "No error has been found", with the count of states it names. A *)
(* broken-*.cfg takes one rule out, and must end in a violation. A          *)
(* found-*.cfg shows a limit, and ends in one too. TLCEval changes no       *)
(* value: it makes the checker compute one once. The last block of the      *)
(* first page of ../kept-answer/KeptAnswer.tla explains the signs.          *)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
  Acts,       \* the acts that authors may do
  MaxActs,    \* how many of them, over both sides
  Aside,      \* TRUE: another author lands acts on main beside the branch
  Ways,       \* how a branch lands: "merge", "squash" (a rebase reads as it)
  Word,       \* where the old words `R-1` stand: "main", "branch", "none"
  Broken,     \* the one rule taken out, "" for none
  Limits      \* the limits let in, each a stated one

On(rule) == Broken # rule

Keys == {"a", "b", "c"}
Prefixes == {"P", "Q", "R", "S", "T"}    \* S, one that registry a had under an earlier build
Lines == 1..5
None == [p |-> "-", n |-> 0, s |-> 0, w |-> "-", v |-> "-", f |-> FALSE, h |-> FALSE, t |-> <<"-", "-">>]
Gone == [on |-> FALSE, p |-> "-", f |-> FALSE]

VARIABLES main, base, head, work, merging, led, acts
vars == <<main, base, head, work, merging, led, acts>>

Range(s) == {s[i] : i \in DOMAIN s}
Min(S) == CHOOSE x \in S : \A y \in S : x <= y

----------------------------------------------------------------------------
(* THE TREE. cfg: the configuration. x, y: the pages of DEC-1 and of NOTE-1, *)
(* a section being its title and whether it has an Address.                  *)

Page(T, d) == CASE d = "x" -> T.x [] d = "y" -> T.y [] OTHER -> <<>>
KeyOfDoc(d) == IF d = "x" THEN "a" ELSE "b"
Form(T, d) == T.cfg[KeyOfDoc(d)].f

Labelled(pg) == SelectSeq(pg, LAMBDA e : e.a)
AtForm(pg, f, s) ==
  LET l == Labelled(pg)
      i == IF f THEN Len(l) + 1 - s ELSE s
  IN  IF s > 0 /\ s <= Len(l) THEN l[i].t ELSE "-"
IdAt(T, d, s) ==
  LET l == Labelled(Page(T, d)) i == IF Form(T, d) THEN Len(l) + 1 - s ELSE s
  IN  IF s > 0 /\ s <= Len(l) THEN l[i].i ELSE "-"
PlacesOf(T, d, id) == {s \in 1..Len(Page(T, d)) : IdAt(T, d, s) = id}    \* what its author knows, and no check does
TitleAt(T, d, s) == AtForm(Page(T, d), Form(T, d), s)
Places(T, d, t) == {s \in 1..Len(Page(T, d)) : TitleAt(T, d, s) = t}
Count(T, d, t) ==
  LET pg == Page(T, d)
  IN  Cardinality({i \in DOMAIN pg : pg[i].t = t /\ (pg[i].a \/ On("a heading with no address is counted"))})
Once(T, d, t) == Count(T, d, t) = 1 /\ Places(T, d, t) # {}
Place(T, d, t) == Min(Places(T, d, t))

----------------------------------------------------------------------------
(* WHAT A PREFIX NAMES, in the tree T.                                       *)

Guarded(k) == Range(led[k].own)    \* what its Ledger recorded; nothing while it gave no number
Numbered(k) == DOMAIN led[k].row # {}
Keeps(k, p) == p \in Guarded(k)    \* a prefix that k may declare, once it gave a number: any that its Ledger records
\* The Registry of the prefix; "ended", of one that this tree does not declare, or not under it; "none", a word.
Reads(T, p, from) ==
  IF \E k \in Keys : T.cfg[k].on /\ T.cfg[k].p = p
  THEN CHOOSE k \in Keys : T.cfg[k].on /\ T.cfg[k].p = p
  ELSE IF \E k \in Keys : p \in Guarded(k)
  THEN LET k == CHOOSE j \in Keys : p \in Guarded(j)
       IN  IF On("an id left behind is refused")
              /\ (T.cfg[k].on \/ ~main.cfg[k].on \/ \E C \in from : C.cfg[k].on)    \* else main alone declares it
           THEN "ended" ELSE "none"
  ELSE "none"

----------------------------------------------------------------------------
(* WHAT THE CHECK SAYS. from: the commits that T is compared with, the one   *)
(* its change left and its parents. pars: its parents, in their order.       *)

\* The registries whose table is refused for its prefix.
Clash(T) ==
  {k \in Keys : T.cfg[k].on /\
     \/ \E j \in Keys \ {k} : T.cfg[j].on /\ T.cfg[j].p = T.cfg[k].p
     \/ On("a prefix never changes once a number was given") /\ Numbered(k) /\ ~Keeps(k, T.cfg[k].p)
     \/ On("a prefix has one registry") /\ ~Numbered(k) /\ \E j \in Keys \ {k} : T.cfg[k].p \in Guarded(j)}
Active(k) == \E n \in DOMAIN led[k].row : led[k].row[n].st = "active"
Removed(T, from) ==
  {k \in Keys : ~T.cfg[k].on /\ Active(k)
     /\ IF On("a change is compared with the commit it left")
        THEN \E C \in from : C.cfg[k].on ELSE main.cfg[k].on}
Bytes(l) == <<l.p, l.n, l.s>>
Says(kind, d, t, to) == [kind |-> kind, d |-> d, t |-> t, to |-> to]
NoPlace == <<"-", 0>>

Meant(l, T, d) ==
  IF On("an old line is read by its own configuration") \/ Form(T, d) = l.f THEN l.w ELSE l.v

\* A line that means the title m of d, and is at the section s.
Follow(T, d, s, m) ==
  IF Once(T, d, m)
  THEN IF TitleAt(T, d, s) = m THEN Says("ok", d, m, NoPlace) ELSE Says("moved", d, m, <<d, Place(T, d, m)>>)
  ELSE IF \E v \in T.moves : v.t = m /\ d = "x"
  THEN LET v == CHOOSE u \in T.moves : u.t = m
       IN  IF Once(T, "y", m) THEN Says("moved", d, m, <<"y", Place(T, "y", m)>>)
           ELSE IF On("a move counts while its target holds the title") THEN Says("asked", d, m, NoPlace)
           ELSE Says("moved", d, m, <<"y", v.s>>)
  ELSE Says("asked", d, m, NoPlace)

Written(T, d, s) ==
  IF TitleAt(T, d, s) = "-" THEN Says("asked", d, "-", NoPlace) ELSE Says("ok", d, TitleAt(T, d, s), NoPlace)

\* The line l, at the section l.s of d, where the line q of a parent stood with another Address.
Changed(T, d, l, C, i) ==
  LET q == C.line[i]
      r == {k \in Keys : q.p \in Guarded(k)}    \* its Registry may have left
      was == CHOOSE k \in r : TRUE
      e == IF r # {} /\ q.n \in DOMAIN led[was].row THEN led[was].row[q.n].d ELSE "-"
      m == Meant(q, T, e)
  IN  IF q.s = 0 \/ e \notin {"x", "y"} THEN Written(T, d, l.s)
      ELSE IF e = d
      THEN IF Once(T, d, m) /\ Place(T, d, m) = l.s THEN Says("ok", d, m, NoPlace)
           ELSE IF Count(T, d, m) > 0
                   \/ (On("a line whose section is gone is asked about") /\ TitleAt(T, d, l.s) # m)
           THEN Says("asked", d, m, NoPlace)
           ELSE Written(T, d, l.s)
      ELSE IF e = "x" /\ \E v \in T.moves : v.t = m
      THEN IF TitleAt(T, "y", l.s) = m /\ Once(T, "y", m) THEN Says("ok", d, m, NoPlace)
           ELSE IF On("a line whose section is gone is asked about") THEN Says("asked", d, m, NoPlace)
           ELSE Written(T, d, l.s)
      ELSE Written(T, d, l.s)

\* `tessr fix confirm`: a line of the Moves file says that the line means what stands at its Address now.
Confirmed(l) == l.h /\ l.w = "yes"
Section(i, T, pars, from, d) ==
  LET l == T.line[i]
      same == {j \in DOMAIN pars : pars[j].line[i] # None /\ Bytes(pars[j].line[i]) = Bytes(l)}
      held == {j \in DOMAIN pars : pars[j].line[i] # None}
      says(j) == Follow(T, d, l.s, Meant(pars[j].line[i], T, d))
  IN  IF Confirmed(l) THEN Written(T, d, l.s)
      ELSE IF same # {} THEN (IF \A j \in same : says(j) = says(Min(same)) THEN says(Min(same)) ELSE Says("asked", d, "-", NoPlace))
      ELSE IF held = {} \/ l.h THEN Written(T, d, l.s)
      ELSE IF \E j \in held : Changed(T, d, l, pars[j], i).kind = "asked"
      THEN Changed(T, d, l, pars[CHOOSE j \in held : Changed(T, d, l, pars[j], i).kind = "asked"], i)
      ELSE Written(T, d, l.s)

\* What a line says in T: what it reads as, or why it is refused.
Verdict(i, T, pars, from) ==
  LET l == T.line[i]
      r == Reads(T, l.p, from)
  IN  IF r = "ended" THEN Says("left", "-", "-", NoPlace)
      ELSE IF r = "none" THEN Says("word", "word", "", NoPlace)
      ELSE IF l.n \notin DOMAIN led[r].row THEN Says("unknown", "-", "-", NoPlace)
      ELSE LET row == led[r].row[l.n]
               d == IF r = "b" /\ T.swap /\ ~On("a row keeps its number")
                    THEN (IF row.d = "y" THEN "w" ELSE "y") ELSE row.d
           IN  IF row.st = "released" THEN Says("released", "-", "-", NoPlace)
               ELSE IF l.s = 0 THEN Says("ok", d, "", NoPlace)
               ELSE IF d \notin {"x", "y"} THEN Says("unknown", "-", "-", NoPlace)
               ELSE Section(i, T, pars, from, d)

Fine(v) == v.kind \in {"ok", "word"}
Swapped(T) == T.swap /\ On("a row keeps its number")
Refused(T, from) == Clash(T) # {} \/ Removed(T, from) # {}
\* A person accepts a finding as debt on a line that landed, that a parent holds, and that means
\* one section in the parents that hold it. On any other line, the commit would end the question.
Accepted(T, i, pars, from) ==
  /\ i \in T.debt
  /\ \/ "a line accepted before it lands" \notin Limits
     \/ /\ \A S \in {Range(pars), {C \in from : C.landed}} :
             \E C \in S : C.line[i] # None /\ Bytes(C.line[i]) = Bytes(T.line[i])
        /\ \A C, D \in Range(pars) : Bytes(C.line[i]) = Bytes(D.line[i]) => C.line[i].w = D.line[i].w
Clean(T, pars, from) ==
  /\ ~Refused(T, from) /\ ~Swapped(T)
  /\ \A i \in Lines : T.line[i] # None => Fine(Verdict(i, T, pars, from)) \/ Accepted(T, i, pars, from)

----------------------------------------------------------------------------
(* THE PRINTED LINES, each followed as it says.                              *)

Put(T, i, d, s, hand) ==
  LET k == KeyOfDoc(d)
      n == IF \E m \in DOMAIN led[k].row : led[k].row[m].d = d /\ led[k].row[m].st # "released"
           THEN CHOOSE m \in DOMAIN led[k].row : led[k].row[m].d = d /\ led[k].row[m].st # "released" ELSE 0
  IN  IF n = 0 \/ ~T.cfg[k].on THEN [T EXCEPT !.line[i] = None, !.debt = @ \ {i}]
      ELSE [T EXCEPT !.line[i] = [@ EXCEPT !.p = T.cfg[k].p, !.n = n, !.s = s, !.h = hand], !.debt = @ \ {i}]
Out(T, i) == [T EXCEPT !.line[i] = None, !.debt = @ \ {i}]

\* `tessr fix`: what is certain.
FixLine(T, i, pars, from) ==
  LET v == IF T.line[i] = None THEN Says("ok", "-", "-", NoPlace) ELSE Verdict(i, T, pars, from)
  IN  IF v.kind # "moved" THEN T ELSE Put(T, i, v.to[1], v.to[2], FALSE)
Fix(T, pars, from) ==
  IF Refused(T, from) THEN T
  ELSE [T EXCEPT !.line = TLCEval([i \in Lines |-> FixLine(T, i, pars, from).line[i]]),
                     !.debt = {i \in @ : FixLine(T, i, pars, from).line[i] = T.line[i]}]

\* A person's answer: the Address of what the line means, where it has one.
AnswerLine(T, i, pars, from) ==
  LET l == T.line[i]
      v == Verdict(i, T, pars, from)
      d == l.t[1]
      give == IF d = "word" THEN Out(T, i)
            ELSE IF l.s = 0 THEN (IF d \in {"x", "y"} THEN Put(T, i, d, 0, TRUE) ELSE Out(T, i))
            ELSE IF PlacesOf(T, d, l.t[2]) # {} THEN Put(T, i, d, Min(PlacesOf(T, d, l.t[2])), TRUE)
            ELSE IF PlacesOf(T, "y", l.t[2]) # {} THEN Put(T, i, "y", Min(PlacesOf(T, "y", l.t[2])), TRUE)
            ELSE Out(T, i)
  IN  IF l = None \/ Fine(v) \/ Accepted(T, i, pars, from) THEN l
      ELSE IF give.line[i] # None /\ l.s > 0 /\ Bytes(give.line[i]) = Bytes(l) THEN [give.line[i] EXCEPT !.w = "yes"]
      ELSE give.line[i]
\* The answer to a refused configuration: the table back, a prefix that its Ledger records, or a free one.
Config(T, from) ==
  LET free(k) == {p \in Prefixes : \A j \in Keys \ {k} : p \notin Guarded(j) /\ T.cfg[j].p # p}
  IN  [T EXCEPT !.swap = FALSE, !.cfg = TLCEval([k \in Keys |->
        IF k \in Removed(T, from) THEN (CHOOSE C \in from \cup {main} : C.cfg[k].on).cfg[k]
        ELSE IF k \notin Clash(T) THEN T.cfg[k]
        ELSE IF Numbered(k) THEN [T.cfg[k] EXCEPT !.p = CHOOSE p \in Prefixes : Keeps(k, p)]
        ELSE IF free(k) = {} THEN Gone ELSE [T.cfg[k] EXCEPT !.p = CHOOSE p \in free(k) : TRUE]])]
Lines1(T, pars, from) == LET A == [T EXCEPT !.line = TLCEval([i \in Lines |-> AnswerLine(T, i, pars, from)])]
                         IN  [A EXCEPT !.debt = {i \in @ : A.line[i] = T.line[i]}]
Followed(T, pars, from) ==
  TLCEval(IF Clean(T, pars, from) THEN T
          ELSE IF Refused(T, from) \/ T.swap THEN Config(T, from)
          ELSE LET F == TLCEval(Fix(T, pars, from)) IN IF F # T THEN F ELSE Lines1(T, pars, from))

----------------------------------------------------------------------------
(* GIT. A line keeps what it was written for while its bytes are a parent's. *)

\* The limits on a line that reads as an id: a limit let in once is let in for good, so a commit takes the reading.
Excused(i, T, from) ==
  \/ "a word on a late branch" \in Limits /\ T.line[i].t[1] = "word" /\ Reads(T, T.line[i].p, from) = "c"
  \/ "two repositories merged, unprepared" \in Limits /\ T.line[i].t[1] = "other"
Stamp(T, pars, landed, from) ==
  TLCEval([T EXCEPT !.landed = landed,
            !.line = [i \in Lines |->
     LET l == T.line[i]
         same == {j \in DOMAIN pars : pars[j].line[i] # None /\ Bytes(pars[j].line[i]) = Bytes(l)}
         r == Reads(T, l.p, {})
         d == IF r \in Keys /\ l.n \in DOMAIN led[r].row THEN led[r].row[l.n].d ELSE "-"
         t == IF l.t[1] = "word" /\ Excused(i, T, from) THEN <<d, "">> ELSE l.t
     IN  IF l = None THEN None
         ELSE IF same # {} /\ ~Confirmed(l) THEN [pars[Min(same)].line[i] EXCEPT !.t = t]
         ELSE IF l.s = 0 \/ d \notin {"x", "y"} THEN [l EXCEPT !.t = t, !.w = "-", !.v = "-", !.f = FALSE, !.h = FALSE]
         ELSE [l EXCEPT !.w = TitleAt(T, d, l.s), !.v = AtForm(Page(T, d), ~Form(T, d), l.s), !.f = Form(T, d), !.h = FALSE]]])

Pick(b, o, t) == IF o = t THEN {o} ELSE IF o = b THEN {t} ELSE IF t = b THEN {o} ELSE {o, t}
SetOf(b, o, t) == (o \cap t) \cup (o \ b) \cup (t \ b)
Merges(B, O, T) ==
  {[cfg |-> [k \in Keys |-> CASE k = "a" -> ca [] k = "b" -> cb [] k = "c" -> cc],
    landed |-> FALSE, x |-> x, y |-> y, swap |-> sw, moves |-> O.moves \cup T.moves,
    debt |-> SetOf(B.debt, O.debt, T.debt),
    line |-> [i \in Lines |-> ln[i]]] :
     ca \in Pick(B.cfg["a"], O.cfg["a"], T.cfg["a"]), cb \in Pick(B.cfg["b"], O.cfg["b"], T.cfg["b"]),
     cc \in Pick(B.cfg["c"], O.cfg["c"], T.cfg["c"]),
     x \in Pick(B.x, O.x, T.x), y \in Pick(B.y, O.y, T.y), sw \in Pick(B.swap, O.swap, T.swap),
     ln \in {[i \in Lines |-> LET two == Pick(Bytes(B.line[i]), Bytes(O.line[i]), Bytes(T.line[i]))
                               IN  IF Bytes(O.line[i]) \in two /\ (Bytes(T.line[i]) \notin two \/ ~theirs) THEN O.line[i] ELSE T.line[i]] :
             theirs \in BOOLEAN}}

----------------------------------------------------------------------------
(* THE ACTS OF AN AUTHOR, each on a tree T.                                  *)

Line(p, n, s, w, v, d, t) == [p |-> p, n |-> n, s |-> s, w |-> w, v |-> v, f |-> FALSE, h |-> FALSE, t |-> <<d, t>>]
Sec(t) == [t |-> t, a |-> TRUE, i |-> t]
New(pg) == \A i \in DOMAIN pg : pg[i].t # "N"
Edits(T, from) ==
  (IF "insert" \in Acts /\ New(T.x) THEN {[T EXCEPT !.x = <<Sec("N")>> \o @]} ELSE {})
  \cup (IF "replace" \in Acts
        THEN {[T EXCEPT !.x[i] = Sec("N")] : i \in IF New(T.x) THEN {j \in DOMAIN T.x : T.x[j].t = "B" /\ Count(T, "x", "B") = 1} ELSE {}}
             \cup {[T EXCEPT !.y[i] = [Sec("N") EXCEPT !.i = "M"]] : i \in IF New(T.y) THEN {j \in DOMAIN T.y : T.y[j].t = "B"} ELSE {}}
        ELSE {})
  \cup (IF "label" \in Acts
        THEN {[T EXCEPT !.x = Append([@ EXCEPT ![i].a = FALSE], [Sec(T.x[i].t) EXCEPT !.i = "C"])] :
                i \in {j \in DOMAIN T.x : T.x[j].t = "B" /\ T.x[j].a /\ Count(T, "x", "B") = 1}}
        ELSE {})
  \cup (IF "move" \in Acts /\ PlacesOf(T, "x", "B") # {} /\ Count(T, "x", "B") = 1 /\ Count(T, "y", "B") = 0
        THEN LET M == [T EXCEPT !.x = SelectSeq(@, LAMBDA e : e.t # "B"), !.y = Append(@, Sec("B"))]
             IN  {[M EXCEPT !.moves = {[t |-> "B", s |-> Place(M, "y", "B")]}]}
        ELSE {})
  \cup (IF "form" \in Acts /\ T.cfg["a"].on THEN {[T EXCEPT !.cfg["a"].f = ~@]} ELSE {})
  \cup (IF "rows" \in Acts /\ T.cfg["b"].on /\ ~T.swap THEN {[T EXCEPT !.swap = TRUE]} ELSE {})
  \cup (IF "prefix" \in Acts
        THEN {[T EXCEPT !.cfg[k].p = p] : k \in {j \in {"a", "c"} : T.cfg[j].on}, p \in {"P", "R", "S", "T"}} \ {T} ELSE {})
  \cup (IF "remove" \in Acts /\ T.cfg["a"].on /\ ~Active("a") THEN {[T EXCEPT !.cfg["a"] = Gone]} ELSE {})
  \cup (IF "again" \in Acts /\ ~T.cfg["a"].on
        THEN {[T EXCEPT !.cfg["a"] = [on |-> TRUE, p |-> p, f |-> FALSE]] : p \in {"P", "R"}} ELSE {})
  \cup (IF "declare" \in Acts /\ ~T.cfg["c"].on
        THEN {[T EXCEPT !.cfg["c"] = [on |-> TRUE, p |-> p, f |-> FALSE]] : p \in {"P", "R"}} ELSE {})
  \cup (IF "import" \in Acts /\ T.line[3] = None    \* another repository is merged, whose Registry gave P too
        THEN {[T EXCEPT !.line[3] = Line("P", 1, 0, "-", "-", "other", "")]} ELSE {})
  \cup (IF "debt" \in Acts
        THEN {[T EXCEPT !.debt = @ \cup {i}] : i \in {j \in Lines : T.line[j] # None /\ T.line[j].s > 0 /\ j \notin T.debt}} ELSE {})

\* A line that the author writes: any Address that his tree reads, and its meaning is what stands there.
Writes(T, pars, from) ==
  IF "write" \notin Acts \/ T.line[3] # None \/ Refused(T, from) THEN {}
  ELSE {U \in {[T EXCEPT !.line[3] = [p |-> p, n |-> n, s |-> s, w |-> "-", v |-> "-", f |-> FALSE, h |-> TRUE, t |-> <<"-", "-">>]] :
                 p \in Prefixes, n \in 1..2, s \in 0..2} :
          LET l == U.line[3] IN Reads(U, l.p, from) \in Keys /\ Verdict(3, U, pars, from).kind = "ok"
             /\ LET v == Verdict(3, U, pars, from) IN l.s > 0 => Once(U, v.d, v.t)}    \* two of one title: ../one-title
WithTruth(U, pars, from) ==
  LET v == Verdict(3, U, pars, from) IN [U EXCEPT !.line[3].t = <<v.d, IF U.line[3].s = 0 THEN "" ELSE IdAt(U, v.d, U.line[3].s)>>]
\* A line written from memory: x, by a prefix that its Registry had once.
Remembers(T, from) ==
  IF "write" \notin Acts \/ T.line[3] # None \/ Refused(T, from) \/ ~T.cfg["a"].on \/ 1 \notin DOMAIN led["a"].row THEN {}
  ELSE {[T EXCEPT !.line[3] = [Line(p, 1, 0, "-", "-", "x", "") EXCEPT !.h = TRUE]] : p \in Guarded("a")}

----------------------------------------------------------------------------
OldWord == Line("R", 1, 0, "-", "-", "word", "")
Start ==
  [cfg |-> [k \in Keys |-> CASE k = "a" -> [on |-> TRUE, p |-> "P", f |-> FALSE]
                             [] k = "b" -> [on |-> TRUE, p |-> "Q", f |-> FALSE] [] k = "c" -> Gone],
   landed |-> TRUE,
   x |-> <<Sec("A"), Sec("B")>>, y |-> <<Sec("Y")>>, swap |-> FALSE, moves |-> {}, debt |-> {},
   line |-> [i \in Lines |-> CASE i = 1 -> Line("P", 1, 0, "-", "-", "x", "") [] i = 2 -> Line("P", 1, 2, "B", "A", "x", "B")
                               [] i = 4 -> Line("Q", 1, 0, "-", "-", "y", "")
                               [] i = 5 -> (IF Word = "main" THEN OldWord ELSE None) [] OTHER -> None]]
Row(d) == [d |-> d, st |-> "active"]
Init ==
  /\ main = Start /\ base = Start /\ merging = <<>> /\ acts = 0
  /\ head = (IF Word = "branch" THEN [Start EXCEPT !.line[5] = OldWord] ELSE Start) /\ work = head
  /\ led = [k \in Keys |-> CASE k = "a" -> [row |-> (1 :> Row("x")), own |-> <<"S", "P">>]
                             [] k = "b" -> [row |-> (1 :> Row("y") @@ 2 :> Row("w")), own |-> <<"Q">>]
                             [] k = "c" -> [row |-> <<>>, own |-> <<>>]]

Parents == <<head>> \o merging
From == {base} \cup Range(Parents)
Spend == acts < MaxActs /\ acts' = acts + 1

Author ==
  /\ Spend
  /\ \A i \in Lines : ~work.line[i].h    \* the limit "a line not committed first", of ../one-title
  /\ work' \in Edits(work, From) \cup Remembers(work, From)
               \cup {WithTruth(U, Parents, From) : U \in Writes(work, Parents, From)}
  /\ UNCHANGED <<main, base, head, merging, led>>
\* The printed lines are followed, one step.
Follows ==
  /\ work' = Followed(work, Parents, From) /\ work' # work
  /\ UNCHANGED <<main, base, head, merging, led, acts>>
Commit ==
  /\ work # head \/ merging # <<>>
  /\ Clean(work, Parents, From)
  /\ base' = (IF merging # <<>> THEN merging[1] ELSE base) /\ merging' = <<>>
  /\ head' = Stamp(work, Parents, FALSE, From) /\ work' = head'
  /\ UNCHANGED <<main, led, acts>>
\* The branch merges main. A branch rebased on main is judged as that merge.
MergeMain ==
  /\ work = head /\ merging = <<>> /\ main # base
  /\ work' \in Merges(base, head, main) /\ merging' = <<main>>
  /\ UNCHANGED <<main, base, head, led, acts>>
Land ==
  /\ work = head /\ merging = <<>> /\ head # base
  /\ \E M \in Merges(base, head, main), way \in Ways :
       /\ Clean(M, <<main, head>>, {base, main, head})
       /\ main' = Stamp(M, IF way = "merge" THEN <<main, head>> ELSE <<main>>, TRUE, {base, main, head})
  /\ base' = main' /\ head' = main' /\ work' = main' /\ UNCHANGED <<merging, led, acts>>
\* Another author: one act, what is printed then followed, and it lands.
Other ==
  /\ Aside /\ Spend
  /\ \E E \in Edits(main, {main}) :
       LET one == Followed(E, <<main>>, {main})
           two == Followed(one, <<main>>, {main})
       IN  /\ Clean(two, <<main>>, {main}) /\ main' = Stamp(two, <<main>>, TRUE, {main})
  /\ main' # main /\ UNCHANGED <<base, head, work, merging, led>>

Next1(l) == IF DOMAIN l.row = {} THEN 1 ELSE 1 + CHOOSE n \in DOMAIN l.row : \A m \in DOMAIN l.row : m <= n
\* The first number that a registry gives fixes the prefix that main declares, as the clone that mints last saw main.
Mint ==
  /\ "mint" \in Acts /\ Spend
  /\ \E k \in {"a", "c"}, seen \in {main, base} :
       /\ seen.cfg[k].on /\ Clash(seen) = {} /\ \A n \in DOMAIN led[k].row : led[k].row[n].d # "z"
       /\ LET l == IF ~On("a later registry counts on") /\ ~Active(k) THEN [led[k] EXCEPT !.row = <<>>] ELSE led[k]
              n == Next1(l)
          IN  led' = [led EXCEPT ![k] = [row |-> l.row @@ (n :> Row("z")),
                                     own |-> IF Numbered(k) THEN l.own ELSE <<seen.cfg[k].p>>]]
  /\ UNCHANGED <<main, base, head, work, merging>>
Retire ==
  /\ "remove" \in Acts /\ Spend /\ Active("a")
  /\ led' = [led EXCEPT !["a"].row = [n \in DOMAIN @ |-> [@[n] EXCEPT !.st = IF @ = "active" THEN "retired" ELSE @]]]
  /\ UNCHANGED <<main, base, head, work, merging>>
\* `tessr ledger reset`: the number of x is taken back, and x is adopted again.
Reset ==
  /\ "reset" \in Acts /\ Spend /\ main.cfg["a"].on /\ led["a"].row[1].st = "active"
  /\ led' = [led EXCEPT !["a"].row = [@ EXCEPT ![1].st = "released"] @@ (Next1(led["a"]) :> Row("x"))]
  /\ UNCHANGED <<main, base, head, work, merging>>
\* The Horizon moves to the last commit of main: each line that stands there then means what its Address holds there.
Horizon ==
  /\ "horizon" \in Acts /\ Spend
  /\ \A i \in Lines : main.line[i] # None /\ main.line[i].s > 0 /\ (i \notin main.debt \/ On("the horizon refuses a debt"))
                        => Fine(Verdict(i, main, <<main>>, {main}))
  /\ main' = Stamp(main, <<>>, TRUE, {main}) /\ main' # main
  /\ UNCHANGED <<base, head, work, merging, led>>

Next == Author \/ Follows \/ Commit \/ MergeMain \/ Land \/ Other \/ Mint \/ Retire \/ Reset \/ Horizon
Spec == Init /\ [][Next]_vars

----------------------------------------------------------------------------
(* THE PROMISES.                                                             *)

Wrong(i, T, pars, from) ==
  /\ T.line[i] # None /\ ~Excused(i, T, from)
  /\ LET v == Verdict(i, T, pars, from)
         t == T.line[i].t
              id == IF v.kind = "ok" /\ T.line[i].s > 0 THEN IdAt(T, v.d, T.line[i].s) ELSE ""
     IN  Fine(v) /\ ~(id = t[2] /\ (v.d = t[1] \/ t[2] = "B"))    \* B alone can move to another page
\* A line of a branch that is behind, read as a word there: its own configuration does not have the prefix yet, or main
\* declared that Registry again meanwhile. The merge judges it.
Behind(T, i) ==
  /\ \A k \in Keys : T.cfg[k].p # T.line[i].p
  /\ \/ T.line[i].t[1] = "word"
     \/ \E k \in Keys : T.line[i].p \in Guarded(k) /\ ~T.cfg[k].on /\ main.cfg[k].on
KeptOrQuestioned ==
  /\ \A i \in Lines : ~Wrong(i, main, <<main>>, {main})
  /\ \A i \in Lines : Wrong(i, head, <<head>>, {base, head}) => Behind(head, i)
\* A new Address that the check gives holds the section that the line means.
RightRepair ==
  \A i \in Lines : work.line[i] # None =>
    LET v == Verdict(i, work, Parents, From)
    IN  v.kind = "moved" /\ ~Excused(i, work, From) => IdAt(work, v.to[1], v.to[2]) = work.line[i].t[2]
\* A branch is refused for what it changed, or for the prefix of a registry that had no number when the branch left.
Late(k) == base.cfg[k].on /\ head.cfg[k] = base.cfg[k] /\ Numbered(k) /\ ~Keeps(k, base.cfg[k].p)
LateBranch == Refused(head, {base, head}) => \E k \in Keys : head.cfg[k] # base.cfg[k] \/ Late(k)
\* From each refused state, the printed lines lead to a clean one, where each line that is left means what it meant.
WayOut ==
  LET one == Followed(work, Parents, From)
      two == Followed(one, Parents, From)
      tre == Followed(two, Parents, From)
      end == Followed(tre, Parents, From)
  IN  Clean(end, Parents, From) /\ \A i \in Lines : Wrong(i, end, Parents, From) => Behind(end, i)

=============================================================================
