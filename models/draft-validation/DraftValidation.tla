-------------------------- MODULE DraftValidation --------------------------
(* CAN TWO PEOPLE VALIDATE ONE DRAFT AND BREAK IT?                          *)
(*                                                                          *)
(* A branch that drafts takes no number. A new Entry stands in it under a   *)
(* Provisional id, and other files cite that id. The end of an Entry, a     *)
(* retirement, is a line of the file .tessera/moves. `tessr draft stop      *)
(* --plan` prints what a validation would do, with a digest. `tessr draft   *)
(* stop --digest` does it: it pushes the numbers to the Ledgers on the      *)
(* remote, rewrites the files one by one, and deletes the line "drafting".  *)
(* A person then commits and pushes the branch. Two people may do this at   *)
(* once, from two clones, or a person and the App of the repository         *)
(* (CONTRIBUTING.md, "The owner's approval validates").                     *)
(*                                                                          *)
(* This file describes that as a small machine: a few facts, and the steps  *)
(* that change them. A checker, TLC, takes the steps in every possible      *)
(* order and looks for an order that breaks a promise. If there is one,     *)
(* TLC prints it step by step.                                              *)
(*                                                                          *)
(* WHAT IT PROMISES, and the record that says so.                           *)
(* - OneNumber. A draft gets one number, whoever validates. UGD-3.6: "A     *)
(*   draft is granted once."                                                *)
(* - OneRow. A draft stands once in its Ledger. The same sentence, read in  *)
(*   the Ledger's own rows.                                                 *)
(* - OneHolder. No two Entries share a number. ADR-2, its title: "a number  *)
(*   never granted twice".                                                  *)
(* - AsPlanned. What a validation grants and records is what the plan of    *)
(*   its digest said, or it does nothing. ADR-34.2.9: it "applies that plan *)
(*   alone, or is refused". One limit, AC-536: a push that loses a race     *)
(*   for a Ledger is built again, and grants the next numbers.              *)
(* - MainIsFinal. The Default branch cites no Provisional id. AC-455: it    *)
(*   "refuses a tree that holds a drafted number or name".                  *)
(* - Meant. A final id names the Entry its writer meant, in every tree.     *)
(*   AC-275 has each Citation rewritten to the number of its own draft. No  *)
(*   record states the promise in one sentence.                             *)
(* - RecordedOnce. A drafted retirement is recorded once. AC-454, its       *)
(*   title: sync "records the drafted acts of the Default branch once".     *)
(* - InOrder. An Entry's endings are recorded "in the order of the lines"   *)
(*   (ADR-34.2.9). Only pass-two-branches has two endings of one Entry.     *)
(* - AllThere. Once everybody finished and all is merged, every draft has   *)
(*   its file and its number, every citation its final id, and every ending *)
(*   is recorded. Nothing that was pushed is lost. No record states it in   *)
(*   one sentence.                                                          *)
(* - NoClash. The two results merge with no conflict. ADR-34.2.11.1: the    *)
(*   second validation leaves the tree of the first, "byte for byte".       *)
(* - FromAnyClone. ADR-34.2.11.1: "A validation another clone recorded is   *)
(*   finished from any clone."                                              *)
(* - InPlace. After a stop, in the same clone, "the same command run again  *)
(*   resumes" (ADR-34.2.9).                                                 *)
(* - StillDrafts. A branch that holds a draft with no number still drafts.  *)
(*   ADR-34.2.11.3: otherwise "the tree would be neither drafting nor       *)
(*   validated".                                                            *)
(* - Ends. Everybody can finish: it is always done in the end.              *)
(*                                                                          *)
(* WHERE THE TOOL BREAKS A PROMISE. The model found three such places, and  *)
(* the real tool was seen to do each of them: the tests of                  *)
(* tests/registries/test_drafted_two_people.py. Departs switches them.      *)
(* - "fetches again". The digest is judged on one reading of the remote,    *)
(*   then the remote is fetched again, and what that brings is applied.     *)
(*   AsPlanned fails.                                                       *)
(* - "half tree". A validation that stopped between two files is refused in *)
(*   its own clone, on the citations it had not rewritten yet. InPlace      *)
(*   fails. Another clone, or the last commit's files, finish it.           *)
(* - "own side". In a merge, the line "drafting" is read from the merged    *)
(*   tree and from HEAD, never from the other side. A validated branch that *)
(*   merges a late draft stops drafting with that draft ungranted.          *)
(*   StillDrafts fails. The code does what the table of ADR-34.2.11.3 says: *)
(*   the gap is in the record.                                              *)
(* The two pass-record files and pass-live-late take all three out. Every   *)
(* other pass-*.cfg keeps them, as the tool does. Only the two pass-record  *)
(* files check AsPlanned, InPlace and StillDrafts; each other pass-*.cfg    *)
(* says that the tool breaks them.                                          *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED. If one of these is false, a promise may fail. *)
(* - A push moves a Ledger only from the commit it was built on, and each   *)
(*   Ledger of a push lands alone (ADR-2.2).                                *)
(* - The number and the line of the map that names its draft are in one     *)
(*   Ledger commit (ADR-2.2).                                               *)
(* - Two clones never write the same Provisional id (UGD-3.2).              *)
(* - The App commits only while the branch is at the approved commit        *)
(*   (CONTRIBUTING.md).                                                     *)
(* - A pull request is checked as merged with the Default branch as it is   *)
(*   now (CONTRIBUTING.md, the up-to-date rule).                            *)
(* - The Moves file merges by union (AC-278).                               *)
(* Stated in no record:                                                     *)
(* - One file is written whole or not at all. The new file of a draft and   *)
(*   the removal of its old one are two writes.                             *)
(* - Every clone has the commit hook, nobody skips it, nobody forces a      *)
(*   push, and nobody edits by hand what a validation writes.               *)
(* - The hook knows the Ledgers as they are now. In the tool it knows them  *)
(*   as last fetched.                                                       *)
(* - A step that stays possible is taken in the end. Nobody repeats a       *)
(*   refused command for ever, or gives up one merge after another, where   *)
(*   another step helps: Discard and Rename below. Ends needs both.         *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code of tessr. Tests do that.                                      *)
(* - Anything larger than the limits of the .cfg files: two people, two     *)
(*   drafts, two Ledgers, two branches, one late push.                      *)
(* - Drafted names and renames, drafted adoptions, relinks, removals, and   *)
(*   the order of the grants that the Moves file may choose.                *)
(* - `tessr draft stop` with no digest. It promises no plan.                *)
(* - `tessr sync` where StillDrafts fails: it grants the late draft with no *)
(*   review. The machine lets the person run `tessr draft start` instead.   *)
(* - A citation inside the file of a draft. It is rewritten in the write    *)
(*   that renames the file.                                                 *)
(* - A file that already stands at a final path, and a remote that refuses, *)
(*   goes back or answers late.                                             *)
(* - policy.draft = "all", where no line states that a branch drafts.       *)
(* - That the digest changes with every change of the branch. It does not:  *)
(*   it holds the plan and the Ledgers, not the text of the files.          *)
(*                                                                          *)
(* THE CITATIONS. Each spot is one citation in one file.                    *)
(*   "p1", "p2"  the first and the second draft, cited in one file          *)
(*   "z2"        the second draft, in another file                          *)
(*   "link"      a markdown link to the file of the first draft             *)
(*   "c1"        the first draft, in a file of the branch "c" alone         *)
(*   "w1"        the first draft, in a file that arrives late               *)
(* In a tree, 0 stands for a Provisional id, and n for the final number n.  *)
(* A draft's name is the set of the files that hold it: {0}, then {0, n}    *)
(* between two writes, then {n}.                                            *)
(* THE ENDINGS. "retire" ends the Entry e. "restore" gives it back, and was *)
(* written after it. "other" ends the Entry f, on somebody else's branch.   *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from the release v1.7.4 of   *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-app.cfg DraftValidation.tla       *)
(* The first lines of each .cfg file say what to expect and what it         *)
(* tries. A pass-*.cfg must end with "No error has been found"; only the    *)
(* pass-live files check Ends. A broken-*.cfg takes away one rule of the    *)
(* design, and a found-*.cfg keeps every rule and one departure of the tool *)
(* or one stated limit. Both must end in an error that names the promise    *)
(* of their first line, and the pass-*.cfg named there is the same machine  *)
(* in the same limits with nothing taken away.                              *)
(* TLC 1.7.4 can miss a fault (tlaplus/tlaplus issue 1515), so run a        *)
(* changed model on a 1.8.0 build too. The two must agree.                  *)
(* With one worker on a busy machine, the longest run took 5 minutes        *)
(* (pass-two-ledgers, 1420430 states).                                      *)
(*                                                                          *)
(* HOW TO READ THE REST. Each block below is one step: first the lines that *)
(* say when it can happen, then what it changes. x' is x after the step.    *)
(*   /\ and      \/ or      ~ not      => implies      # is not equal to    *)
(*   \A for all      \E there is      \in is in      \notin is not in       *)
(*   \cup both sets together     \cap what two sets share                   *)
(*   S \ T is S without what is in T      {} is the empty set               *)
(*   [k |-> v] is a record whose field k holds v                            *)
(*   [f EXCEPT ![k] = v] is f with k set to v, and @ is the old value       *)
(*   <<a, b>> is a list      \o joins two lists     Append adds at the end  *)
(*   UNCHANGED lists what a step leaves alone                               *)
(*   [][Next]_vars means that every step is one of Next, or changes nothing *)
(*   <>P means that P comes in the end                                      *)
(*   WF_vars(S) means that S, if it stays possible, is taken in the end     *)
(*   SF_vars(S) the same, if S is possible again and again                  *)
EXTENDS Integers, Sequences, FiniteSets, TLC

CONSTANTS
  People,      \* who validates, each in a clone: any of "ann", "bob", "app"
  OnC,         \* those of them who work on the second branch, "c"
  Drafts,      \* the drafts of the branch: "d1", or "d1" and "d2"
  Spots,       \* the citations, see above
  Endings,     \* the drafted endings of the branch: "retire", "restore"
  Late,        \* what of these reaches the branch in one later push
  TwoLedgers,  \* whether d2 is of a second Registry
  OtherLands,  \* whether somebody else's retirement lands on main
  Union,       \* whether a merge of the Moves file may bring back a deleted line
  MaxMints,    \* numbers taken by others, in each Ledger
  MaxStops,    \* validations stopped half-way
  Departs,     \* where the tool departs from the record, see above
  Broken       \* "none", or the one rule taken away

VARIABLES
  rows,        \* each Ledger: who holds number 1, 2, ...
  map,         \* the number the map gives each draft, 0 for none
  acts,        \* the endings recorded on each Entry, in order
  given,       \* every number ever given: <<Ledger, who, number>>
  main,        \* the tree of the Default branch
  tip,         \* the tree of each branch on the remote
  joined,      \* the tree of each branch that main has already merged
  late,        \* whether the later push was made
  landed,      \* whether somebody else's retirement landed
  at,          \* each person's clone and validation, see below
  stops,       \* validations stopped so far
  astray       \* what was done that no plan said

(* A person's fields.                                                       *)
(*   pc      idle, planned, judged, fetched, granting, writing, tail        *)
(*   wt      the files on the disk     head  the last commit                *)
(*   base    the last commit of the remote's branch that head contains      *)
(*   plan    the plan whose digest was reviewed                             *)
(*   seen    the length of each Ledger as last read                         *)
(*   lines   main's Moves file as last read                                 *)
(*   left    the Ledgers whose grants did not land yet                      *)
(*   again   the Ledgers whose push lost a race                             *)
(*   num     the numbers this validation was given                          *)
(*   cut     the files are those of a stopped validation                    *)
(*   merging a merge that is not committed yet                              *)
(*   theirs  the other side of that merge                                   *)

vars == <<rows, map, acts, given, main, tip, joined, late, landed, at, stops, astray>>
ledgers == <<rows, map, acts, given>>
trees == <<main, tip, joined, late, landed>>

Regs == IF TwoLedgers THEN {"r1", "r2"} ELSE {"r1"}
Reg(d) == IF TwoLedgers /\ d = "d2" THEN "r2" ELSE "r1"
Rank(d) == IF d = "d1" THEN 1 ELSE 2
First(S) == CHOOSE d \in S : \A e \in S : Rank(d) <= Rank(e)

Means(s) == IF s \in {"p2", "z2"} THEN "d2" ELSE "d1"
IsLink(s) == s = "link"
File(s) == CASE s \in {"p1", "p2"} -> 1 [] s = "z2" -> 2 [] s = "link" -> 3 [] OTHER -> 4

Entity(l) == IF l = "other" THEN "f" ELSE "e"
Kind(l) == IF l = "restore" THEN "restore" ELSE "retire"
Generation(l) == IF l = "restore" THEN 1 ELSE 0

Absent == -1      \* no such citation in this tree
Clash == -2       \* what a merge writes where both sides changed a thing in two ways
Branches == IF OnC = {} THEN {"b"} ELSE {"b", "c"}
On(v) == IF v \in OnC THEN "c" ELSE "b"
IsApp(v) == v = "app"

Fork == [name |-> [d \in Drafts |-> {}], cite |-> [s \in Spots |-> Absent], lines |-> {}]
Drafted(b) ==
  [name |-> [d \in Drafts |-> IF d \in Late THEN {} ELSE {0}],
   cite |-> [s \in Spots |-> IF s \in Late \/ (s = "c1" /\ b = "b") THEN Absent ELSE 0],
   lines |-> {"drafting"} \cup (Endings \ Late)]

NoPlan == [grants |-> {}, acts |-> {}, heads |-> <<>>]
Zero == [d \in Drafts |-> 0]
Fresh(t) == [pc |-> "idle", wt |-> t, head |-> t, base |-> t, plan |-> NoPlan, seen |-> [r \in Regs |-> 0],
             lines |-> {}, left |-> {}, again |-> {}, num |-> Zero, cut |-> FALSE, merging |-> FALSE,
             theirs |-> Fork]
Rest(a) == [a EXCEPT !.pc = "idle", !.plan = NoPlan, !.seen = [r \in Regs |-> 0], !.lines = {}, !.left = {},
                     !.again = {}, !.num = Zero]

Init ==
  /\ rows = [r \in Regs |-> <<>>] /\ map = Zero /\ acts = [e \in {"e", "f"} |-> <<>>] /\ given = {}
  /\ main = Fork /\ tip = [b \in Branches |-> Drafted(b)] /\ joined = [b \in Branches |-> Fork]
  /\ late = (Late = {}) /\ landed = ~OtherLands
  /\ at = [v \in People |-> Fresh(Drafted(On(v)))] /\ stops = 0 /\ astray = {}

---------------------------------------------------------------------------
(* WHAT A TREE SAYS.                                                        *)

States(t, d) == 0 \in t.name[d]                  \* the draft stands under its Provisional id
Ungranted(t) == \E d \in Drafts : States(t, d) /\ map[d] = 0

(* What `tessr draft stop` refuses to start from. A citation of a draft     *)
(* that the tree states is no finding, granted or not (ADR-34.2.11.1).      *)
HalfTree(t) == \E s \in Spots :
  \/ t.cite[s] = 0 /\ ~States(t, Means(s))                            \* stale, or a broken link
  \/ t.cite[s] > 0 /\ t.cite[s] \notin t.name[Means(s)]               \* pending: no file under that number
Recorded(t) == \A s \in Spots : LET d == Means(s) IN
  /\ t.cite[s] = 0 /\ ~States(t, d) => map[d] > 0
  /\ t.cite[s] > 0 /\ t.cite[s] \notin t.name[d] => States(t, d) /\ map[d] = t.cite[s]
Refused(t) ==
  \/ IF "half tree" \in Departs THEN HalfTree(t) ELSE ~Recorded(t)
  \/ Broken = "another's grant is a finding" /\ \E d \in Drafts : States(t, d) /\ map[d] > 0

Twice(t) == \E d \in Drafts : map[d] > 0 /\ {0, map[d]} \subseteq t.name[d]   \* a draft written and not yet removed

(* What the commit hook lets pass.                                          *)
Committable(t, heads) ==
  /\ \A d \in Drafts : States(t, d) => map[d] = 0
  /\ \A s \in Spots : /\ t.cite[s] = 0 => map[Means(s)] = 0
                      /\ t.cite[s] > 0 => t.cite[s] \in t.name[Means(s)]
  /\ ~(Ungranted(t) /\ "drafting" \notin t.lines /\ \E h \in heads : "drafting" \in h.lines)

(* What the check of a pull request lets land.                              *)
Lands(t) ==
  \/ Broken = "a draft may land"
  \/ /\ "drafting" \notin t.lines
     /\ \A d \in Drafts : ~States(t, d)
     /\ \A s \in Spots : t.cite[s] # 0 /\ (t.cite[s] > 0 => t.cite[s] \in t.name[Means(s)])

---------------------------------------------------------------------------
(* A MERGE OF THREE TREES, thing by thing. The Moves file merges by union:  *)
(* where both sides changed it, a line that one side deleted may stay.      *)

Pick(b, m, t, clash) == IF m = b THEN t ELSE IF t = b \/ t = m THEN m ELSE clash
Merged(b, m, t) ==
  LET lines == (m.lines \cap t.lines) \cup (m.lines \ b.lines) \cup (t.lines \ b.lines)
      both  == Union /\ m.lines # b.lines /\ t.lines # b.lines /\ m.lines # t.lines
      back  == IF both THEN SUBSET ((m.lines \cup t.lines) \ lines) ELSE {{}}
  IN {[name  |-> [d \in Drafts |-> Pick(b.name[d], m.name[d], t.name[d], {Clash})],
       cite  |-> [s \in Spots |-> Pick(b.cite[s], m.cite[s], t.cite[s], Clash)],
       lines |-> lines \cup x] : x \in back}

---------------------------------------------------------------------------
(* THE LEDGERS.                                                             *)

(* The endings of lines L recorded over a. A line applies at its own        *)
(* generation alone: the number of acts its Entry had when it was written.  *)
RECURSIVE Applied(_, _)
Applied(a, L) ==
  LET ready == {l \in L : Generation(l) = Len(a[Entity(l)])} IN
  IF ready = {} THEN a
  ELSE LET l == CHOOSE x \in ready : TRUE IN Applied([a EXCEPT ![Entity(l)] = Append(@, Kind(l))], L)

(* Without generations a retirement applies to whatever is active.          *)
Active(q) == q = <<>> \/ q[Len(q)] = "restore"
ByState(a, L) ==
  LET one(x, l) == IF l \in L /\ (Active(x[Entity(l)]) <=> Kind(l) = "retire")
                   THEN [x EXCEPT ![Entity(l)] = Append(@, Kind(l))] ELSE x
  IN one(one(one(a, "retire"), "restore"), "other")

(* The same lines, but the last one of the file is recorded first.          *)
Backwards(a, L) ==
  LET one(x, l) == IF l \in L /\ Generation(l) >= Len(a[Entity(l)])
                   THEN [x EXCEPT ![Entity(l)] = Append(@, Kind(l))] ELSE x
  IN one(one(one(a, "restore"), "retire"), "other")
Record(a, L) == CASE Broken = "no generation" -> ByState(a, L \ {"drafting"})
                  [] Broken = "the last line comes first" -> Backwards(a, L \ {"drafting"})
                  [] OTHER -> Applied(a, L \ {"drafting"})
ToRecord(L) == {l \in L \ {"drafting"} : Len(Record(acts, L)[Entity(l)]) > Len(acts[Entity(l)])}
Inert(L) == {l \in L \ {"drafting"} : Generation(l) < Len(acts[Entity(l)])}

(* The number of draft d if the drafts of set S are granted in their order  *)
(* on Ledgers of these lengths. The map decides first.                      *)
Number(d, S, length) ==
  IF map[d] > 0 THEN map[d]
  ELSE length[Reg(d)] + Cardinality({e \in S : map[e] = 0 /\ Reg(e) = Reg(d) /\ Rank(e) <= Rank(d)})

Lengths == [r \in Regs |-> Len(rows[r])]
Stated(t) == {d \in Drafts : States(t, d)}
PlanOf(t) == [grants |-> {<<d, Number(d, Stated(t), Lengths)>> : d \in Stated(t)},
              acts |-> ToRecord(main.lines), heads |-> <<Lengths, acts>>]

Mint(r) ==   \* somebody else takes the next number
  /\ Cardinality({g \in given : g[1] = r /\ g[2] \notin Drafts}) < MaxMints
  /\ LET who == IF \E g \in given : g[1] = r /\ g[2] = "x1" THEN "x2" ELSE "x1" IN
     /\ rows' = [rows EXCEPT ![r] = Append(@, who)]
     /\ given' = given \cup {<<r, who, Len(rows[r]) + 1>>}
  /\ UNCHANGED <<map, acts, trees, at, stops, astray>>

---------------------------------------------------------------------------
(* A VALIDATION, step by step, as `tessr draft stop` takes them.            *)

Set(v, a) == at' = [at EXCEPT ![v] = a]

Plan(v) ==
  /\ at[v].pc = "idle" /\ "drafting" \in at[v].wt.lines /\ ~Refused(at[v].wt)
  /\ Set(v, [at[v] EXCEPT !.pc = "planned", !.plan = PlanOf(at[v].wt)])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

(* The digest is judged on the remote as it is read now. The tool then      *)
(* fetches the remote once more, and grants on what that fetch brought.     *)
Read(a) == [a EXCEPT !.pc = "fetched", !.seen = Lengths, !.lines = main.lines]
Judge(v) ==
  /\ at[v].pc = "planned"
  /\ Set(v, IF PlanOf(at[v].wt) # at[v].plan /\ Broken # "the digest is not compared" THEN Rest(at[v])
            ELSE IF "fetches again" \in Departs THEN [at[v] EXCEPT !.pc = "judged"] ELSE Read(at[v]))
  /\ UNCHANGED <<ledgers, trees, stops, astray>>
Fetch(v) ==
  /\ at[v].pc = "judged" /\ Set(v, Read(at[v]))
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

(* The endings that main holds are recorded first. A push that lost a race  *)
(* is computed again at once on the new head, so one step stands for it.    *)
RecordLanded(v) ==
  /\ at[v].pc = "fetched"
  /\ acts' = Record(acts, at[v].lines)
  /\ astray' = IF ToRecord(at[v].lines) \subseteq at[v].plan.acts THEN astray ELSE astray \cup {"an ending"}
  /\ LET S == Stated(at[v].wt)
         a == [at[v] EXCEPT !.left = {Reg(d) : d \in S}]
     IN Set(v, IF Broken = "the files are written first"
               THEN [a EXCEPT !.pc = "writing", !.num = [d \in Drafts |-> IF d \in S THEN Number(d, S, a.seen) ELSE 0]]
               ELSE [a EXCEPT !.pc = "granting"])
  /\ UNCHANGED <<rows, map, given, trees, stops>>

(* One push carries a commit for each Ledger, and each lands alone: only if *)
(* its Ledger is still the one the commit was built on. A draft whose       *)
(* number was in the map when the Ledger was read needs no commit.          *)
Todo(a) == {d \in Drafts : Reg(d) \in a.left /\ (States(a.wt, d) \/ a.num[d] > 0)}
Grant(v) ==
  LET a == at[v]
      S == Todo(a)
      new(r) == {d \in S : Reg(d) = r /\ (map[d] = 0 \/ map[d] > a.seen[r] \/ Broken = "the map is not asked")}
      free == Broken = "no lease"
      won == {r \in a.left : new(r) = {} \/ a.seen[r] = Len(rows[r]) \/ free}
      n(d) == Number(d, S, a.seen)
      row(r) == LET F == new(r) IN
        IF F = {} THEN <<>> ELSE IF Cardinality(F) = 1 THEN <<First(F)>> ELSE <<First(F), First(F \ {First(F)})>>
      G == {d \in S : Reg(d) \in won}
  IN
  /\ a.pc = "granting"
  /\ IF Twice(a.wt) /\ "half tree" \in Departs
     THEN Set(v, Rest(a)) /\ UNCHANGED <<ledgers, astray>>            \* E-SYNC-CONFLICT: a file holds the final path
     ELSE
     /\ rows' = [r \in Regs |-> IF r \in won /\ new(r) # {} THEN SubSeq(rows[r], 1, a.seen[r]) \o row(r) ELSE rows[r]]
     /\ map' = IF Broken = "no map" THEN map ELSE [d \in Drafts |-> IF d \in G THEN n(d) ELSE map[d]]
     /\ given' = given \cup {<<Reg(d), d, n(d)>> : d \in G}
     /\ astray' = astray \cup UNION {IF <<d, n(d)>> \in a.plan.grants THEN {}
                                     ELSE IF Reg(d) \in a.again /\ \E g \in a.plan.grants : g[1] = d
                                     THEN {"a number after a lost race"} ELSE {"a number"} : d \in G}
     /\ Set(v, [a EXCEPT !.pc = IF won = {} /\ a.left # {} THEN "granting" ELSE "writing",
                         !.left = @ \ won, !.again = @ \cup (a.left \ won), !.seen = Lengths,
                         !.num = [d \in Drafts |-> IF d \in G THEN n(d) ELSE @[d]]])
     /\ UNCHANGED acts
  /\ UNCHANGED <<trees, stops>>

(* The files, one write at a time: each draft's new file is written, then   *)
(* its old one removed; then each file that cites a draft.                  *)
Cites(t, num, links) == {s \in Spots : t.cite[s] = 0 /\ num[Means(s)] > 0 /\ (links \/ ~IsLink(s))}
Rewritten(t, num, links) ==
  LET f == CHOOSE i \in {File(s) : s \in Cites(t, num, links)} : \A s \in Cites(t, num, links) : i <= File(s)
  IN [t EXCEPT !.cite = [s \in Spots |-> IF s \in Cites(t, num, links) /\ File(s) = f THEN num[Means(s)] ELSE @[s]]]
Write(v) ==
  LET a == at[v]
      old == {d \in Drafts : States(a.wt, d) /\ a.num[d] > 0}
      d == First(old)
  IN
  /\ a.pc = "writing"
  /\ Set(v, IF old # {}
            THEN [a EXCEPT !.wt.name[d] = IF a.num[d] \in @ THEN @ \ {0} ELSE @ \cup {a.num[d]}]
            ELSE IF Cites(a.wt, a.num, TRUE) # {} THEN [a EXCEPT !.wt = Rewritten(@, a.num, TRUE)]
            ELSE [a EXCEPT !.pc = IF a.left = {} THEN "tail" ELSE "granting"])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

(* Then each citation that the map still finds stale, the recorded lines of *)
(* the Moves file, and last the line "drafting".                            *)
Finish(v) ==
  LET a == at[v]
      links == "half tree" \notin Departs
  IN
  /\ a.pc = "tail"
  /\ Set(v, IF Cites(a.wt, map, links) # {} THEN [a EXCEPT !.wt = Rewritten(@, map, links)]
            ELSE IF Inert(a.wt.lines) # {} THEN [a EXCEPT !.wt.lines = @ \ Inert(@)]
            ELSE [Rest(a) EXCEPT !.wt.lines = @ \ {"drafting"}, !.cut = FALSE])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

(* It stops between any two steps: a crash, a lost connection, a host's job *)
(* that ends. The App's clone goes with its job.                            *)
Stop(v) ==
  /\ stops < MaxStops /\ stops' = stops + 1
  /\ IF IsApp(v) THEN (at[v].pc # "idle" \/ at[v].wt # at[v].head) /\ Set(v, Fresh(tip["b"]))
     ELSE at[v].pc # "idle" /\ Set(v, [Rest(at[v]) EXCEPT !.cut = @ \/ at[v].wt # at[v].head])
  /\ UNCHANGED <<ledgers, trees, astray>>

---------------------------------------------------------------------------
(* WHAT A PERSON DOES BETWEEN TWO VALIDATIONS.                              *)

Idle(v) == at[v].pc = "idle" /\ ~IsApp(v)

(* The commit of a merge has two parents. The hook reads the line           *)
(* "drafting" of HEAD, which is the person's own side, and of no other.     *)
Parents(a) == IF a.merging /\ "own side" \notin Departs THEN {a.head, a.theirs} ELSE {a.head}

(* `tessr fix`, and the link that it leaves to the hand.                    *)
Repaired(t) == [t EXCEPT !.cite = [s \in Spots |->
  IF @[s] = 0 /\ map[Means(s)] > 0 /\ (IsLink(s) => map[Means(s)] \in t.name[Means(s)]) THEN map[Means(s)] ELSE @[s]]]
Fix(v) ==
  /\ Idle(v) /\ (at[v].cut \/ at[v].merging) /\ (Refused(at[v].wt) \/ at[v].merging) /\ Repaired(at[v].wt) # at[v].wt
  /\ Set(v, [at[v] EXCEPT !.wt = Repaired(@)])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>
MoveAway(v) ==   \* the next: line of E-SYNC-CONFLICT
  /\ Idle(v) /\ at[v].cut /\ Twice(at[v].wt) /\ "half tree" \in Departs
  /\ Set(v, [at[v] EXCEPT !.wt.name = [d \in Drafts |-> IF 0 \in @[d] THEN {0} ELSE @[d]]])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>
Discard(v) ==    \* git gives the files of the last commit back, or gives up a merge that nothing else moves on
  /\ Idle(v)
  /\ at[v].cut \/ (at[v].merging /\ ~Committable(at[v].wt, Parents(at[v])) /\ ~Ungranted(at[v].wt))
  /\ Set(v, [at[v] EXCEPT !.wt = at[v].head, !.cut = FALSE, !.merging = FALSE, !.theirs = Fork])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>
Rename(v) ==     \* `tessr sync` in a tree that does not draft: a draft that has its number takes it (AC-275)
  LET t == at[v].wt IN
  /\ Idle(v) /\ "drafting" \notin t.lines \cup at[v].head.lines /\ ~Ungranted(t) /\ Stated(t) # {}
  /\ Set(v, [at[v] EXCEPT !.wt = Repaired([t EXCEPT !.name = [d \in Drafts |-> IF 0 \in @[d] THEN {map[d]} ELSE @[d]]])])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>
StartAgain(v) == \* `tessr draft start`, the next: line of E-MOVES-DRAFTING
  /\ Idle(v) /\ "drafting" \notin at[v].wt.lines /\ Ungranted(at[v].wt)
  /\ Set(v, [at[v] EXCEPT !.wt.lines = @ \cup {"drafting"}])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

Commit(v) ==
  /\ Idle(v) /\ (at[v].wt # at[v].head \/ at[v].merging) /\ Committable(at[v].wt, Parents(at[v]))
  /\ Set(v, [at[v] EXCEPT !.head = at[v].wt, !.merging = FALSE, !.theirs = Fork,
                         !.base = IF at[v].merging THEN at[v].theirs ELSE @])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

Settled(v) == at[v].wt = at[v].head /\ ~at[v].merging /\ ~at[v].cut
Push(v) ==
  /\ Idle(v) /\ Settled(v) /\ at[v].head # at[v].base
  /\ tip[On(v)] = at[v].base \/ Broken = "a push overwrites"
  /\ tip' = [tip EXCEPT ![On(v)] = at[v].head]
  /\ Set(v, [at[v] EXCEPT !.base = at[v].head])
  /\ UNCHANGED <<ledgers, main, joined, late, landed, stops, astray>>
Pull(v) ==       \* the branch moved: a fast-forward, or a merge that Commit then judges
  /\ Idle(v) /\ Settled(v) /\ tip[On(v)] # at[v].base
  /\ \E t \in Merged(at[v].base, at[v].head, tip[On(v)]) :
       Set(v, IF at[v].head = at[v].base THEN Fresh(tip[On(v)])
              ELSE IF t = tip[On(v)] THEN Fresh(t)
              ELSE [at[v] EXCEPT !.wt = t, !.merging = TRUE, !.theirs = tip[On(v)]])
  /\ UNCHANGED <<ledgers, trees, stops, astray>>

(* The App commits and pushes in one step, only while the branch is at the  *)
(* commit that was approved. If it moved, the next approval starts anew.    *)
AppEnds ==
  /\ "app" \in People /\ at["app"].pc = "idle"
  /\ LET a == at["app"] IN
     \/ /\ tip["b"] = a.base /\ a.wt # a.base /\ Committable(a.wt, {a.head})
        /\ tip' = [tip EXCEPT !["b"] = a.wt] /\ Set("app", Fresh(a.wt))
     \/ /\ tip["b"] # a.base
        /\ IF Broken = "a push overwrites" /\ a.wt # a.base
           THEN tip' = [tip EXCEPT !["b"] = a.wt] /\ Set("app", Fresh(a.wt))
           ELSE UNCHANGED tip /\ Set("app", Fresh(tip["b"]))
  /\ UNCHANGED <<ledgers, main, joined, late, landed, stops, astray>>

---------------------------------------------------------------------------
(* THE BRANCHES MOVE.                                                       *)

(* The writer pushes what came late, on top of the branch as it is.         *)
PushLate ==
  /\ ~late /\ late' = TRUE
  /\ LET t == tip["b"]
         new(s) == LET n == t.name[Means(s)] IN IF Means(s) \in Late \/ 0 \in n THEN 0 ELSE CHOOSE x \in n : TRUE
     IN tip' = [tip EXCEPT !["b"] =
          [name  |-> [d \in Drafts |-> IF d \in Late THEN {0} ELSE t.name[d]],
           cite  |-> [s \in Spots |-> IF s \in Late THEN new(s) ELSE t.cite[s]],
           lines |-> t.lines \cup (Endings \cap Late) \cup (IF Drafts \cap Late # {} THEN {"drafting"} ELSE {})]]
  /\ UNCHANGED <<ledgers, main, joined, landed, at, stops, astray>>

Land(b) ==       \* a pull request is merged
  /\ late /\ tip[b] # joined[b]
  /\ \E t \in Merged(joined[b], tip[b], main) : Lands(t) /\ main' = t
  /\ joined' = [joined EXCEPT ![b] = tip[b]]
  /\ UNCHANGED <<ledgers, tip, late, landed, at, stops, astray>>
OtherLand ==     \* somebody else's branch, with its own retirement
  /\ ~landed /\ landed' = TRUE /\ main' = [main EXCEPT !.lines = @ \cup {"other"}]
  /\ UNCHANGED <<ledgers, tip, joined, late, at, stops, astray>>

(* `tessr sync` on main: it records what landed, then deletes the lines.    *)
SyncRecords ==
  /\ Record(acts, main.lines) # acts /\ acts' = Record(acts, main.lines)
  /\ UNCHANGED <<rows, map, given, trees, at, stops, astray>>
SyncDeletes ==
  /\ Inert(main.lines) # {} /\ main' = [main EXCEPT !.lines = @ \ Inert(@)]
  /\ UNCHANGED <<ledgers, tip, joined, late, landed, at, stops, astray>>

---------------------------------------------------------------------------
(* ALL THE STEPS TOGETHER.                                                  *)

Validate(v) == Plan(v) \/ Judge(v) \/ Fetch(v) \/ RecordLanded(v) \/ Grant(v) \/ Write(v) \/ Finish(v)
Between(v) == Fix(v) \/ MoveAway(v) \/ Discard(v) \/ Rename(v) \/ StartAgain(v) \/ Commit(v) \/ Push(v) \/ Pull(v)
Moves == PushLate \/ OtherLand \/ SyncRecords \/ SyncDeletes \/ \E b \in Branches : Land(b)
Next == \/ \E v \in People : Validate(v) \/ Between(v) \/ Stop(v)
        \/ AppEnds \/ Moves \/ \E r \in Regs : Mint(r)

Spec == Init /\ [][Next]_vars
Live == /\ Spec /\ WF_vars(AppEnds) /\ WF_vars(PushLate) /\ WF_vars(SyncRecords) /\ WF_vars(SyncDeletes)
        /\ \A b \in Branches : WF_vars(Land(b))
        /\ \A v \in People : /\ WF_vars(Validate(v)) /\ WF_vars(Fix(v)) /\ SF_vars(Discard(v))
                             /\ SF_vars(Rename(v)) /\ WF_vars(StartAgain(v)) /\ WF_vars(Commit(v)) /\ WF_vars(Push(v)) /\ WF_vars(Pull(v))

---------------------------------------------------------------------------
(* THE PROMISES of the first page, as TLC checks them.                      *)

OneNumber == \A g, h \in given : g[1] = h[1] /\ g[2] = h[2] => g[3] = h[3]
OneRow == \A r \in Regs : \A i, j \in 1..Len(rows[r]) : rows[r][i] = rows[r][j] => i = j
OneHolder == \A g, h \in given : g[1] = h[1] /\ g[3] = h[3] => g[2] = h[2]

AsPlanned == astray \subseteq {"a number after a lost race"}
ToTheNumber == astray = {}

AllTrees == {main} \cup {tip[b] : b \in Branches} \cup UNION {{at[v].wt, at[v].head} : v \in People}
Holds(d, n) == n \in 1..Len(rows[Reg(d)]) /\ rows[Reg(d)][n] = d
Meant == \A t \in AllTrees :
  /\ \A s \in Spots : t.cite[s] > 0 => Holds(Means(s), t.cite[s])
  /\ \A d \in Drafts : \A n \in t.name[d] : n > 0 => Holds(d, n)
NoClash == \A t \in AllTrees : /\ \A s \in Spots : t.cite[s] # Clash
                               /\ \A d \in Drafts : Clash \notin t.name[d]

MainIsFinal == \A s \in Spots : main.cite[s] # 0

RecordedOnce == \A e \in {"e", "f"} : \A k \in {"retire", "restore"} :
                  Cardinality({i \in 1..Len(acts[e]) : acts[e][i] = k}) <= 1

InOrder == acts["e"] \in {<<>>, <<"retire">>, <<"retire", "restore">>}

Finished == /\ late /\ landed /\ main.lines = {}
            /\ \A b \in Branches : tip[b] = joined[b]
            /\ \A v \in People : at[v].pc = "idle" /\ Settled(v) /\ at[v].base = at[v].head /\ at[v].base = tip[On(v)]
AllThere == Finished =>
  /\ \A d \in Drafts : main.name[d] = {map[d]} /\ map[d] > 0
  /\ \A s \in Spots : main.cite[s] = map[Means(s)]
  /\ \A l \in Endings \cup (IF OtherLands THEN {"other"} ELSE {}) : Generation(l) < Len(acts[Entity(l)])

FromAnyClone == \A b \in Branches : "drafting" \in tip[b].lines => ~Refused(tip[b]) /\ ~Twice(tip[b])
InPlace == \A v \in People : at[v].pc = "idle" /\ at[v].cut =>
             ~Refused(at[v].wt) /\ ~(Twice(at[v].wt) /\ "half tree" \in Departs)
StillDrafts == \A b \in Branches : Ungranted(tip[b]) => "drafting" \in tip[b].lines

Ends == <>Finished
===========================================================================
