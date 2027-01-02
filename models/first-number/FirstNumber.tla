----------------------------- MODULE FirstNumber -----------------------------
(* TWO REGISTRIES, ONE PREFIX: CAN BOTH GIVE A NUMBER UNDER IT?             *)
(*                                                                          *)
(* A prefix is free until a number is given, so it may pass from one        *)
(* registry to another. A clone that has not fetched that still mints in    *)
(* the first one. Each registry has a ledger of its own, so each push is    *)
(* right by itself. This file is that race, as a small machine: clones that *)
(* read the refs one by one, push, tell or release, and may be killed after *)
(* any step. A checker, TLC, tries every order.                             *)
(*                                                                          *)
(* THE RULE. A push that gives a number in a ledger that holds none also    *)
(* moves the ref refs/tessera/prefix/<PREFIX> to that commit, if the ref is *)
(* still as the clone read it. The remote takes both, or none.              *)
(* THE RULE THAT IT REPLACES (Rule = "look back"). The push gives the       *)
(* number alone. The clone then reads the ledgers again, and releases the   *)
(* number where the other ledger holds one.                                 *)
(*                                                                          *)
(* WHAT IT PROMISES.                                                        *)
(* - OneLedger. At each moment, one ledger at most holds a number under the *)
(*   prefix.                                                                *)
(* - ToldOnce. One registry at most ever told a number under it.            *)
(* - NeverStuck. Where no ledger holds a number, a clone that reads and     *)
(*   pushes alone is accepted, unless the ledger that the ref names is gone.*)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED.                                               *)
(* - The remote takes the refs of an atomic push together, or none. A clone *)
(*   may still read one before the push and the other after it.             *)
(* - Each commit of a ledger is new, so a lease tells each from the others. *)
(* THE LIMITS. Each found-*.cfg shows one.                                  *)
(* - A clone of an earlier build moves no ref.                              *)
(* - A ledger is lost and the same registry starts it again: what it had    *)
(*   told is forgotten once its new number is released.                     *)
(* WHAT IT DOES NOT CHECK. The code, a hand that deletes a ref, more than   *)
(* two registries, three clones or a few commits.                           *)
(* HOW TO RUN IT: as ../core-rules, with this file's name. The first line   *)
(* of each .cfg says what to expect.                                        *)
EXTENDS Naturals, FiniteSets

CONSTANTS
  Rule,     \* "ref"; "look back"; "ref unread": the ref moves, and what it names is not compared with the ledgers read
  Old,      \* the clones whose build knows nothing of the ref, and looks back
  Before,   \* "nothing"; "a gave", by an older build; "a lost": its ledger is gone, and its ref stands
  Commits   \* how many commits a ledger takes

Keys == {"a", "b"}
Clones == 1..3
Key(c) == IF c = 2 THEN "b" ELSE "a"
Other(k) == IF k = "a" THEN "b" ELSE "a"
None == [k |-> "none", v |-> 0]
Unread == [v |-> 99, holds |-> {}]

VARIABLES
  led,    \* each ledger: v, its count of commits; holds, its numbers that are not released
  ref,    \* the commit that the ref names: the ledger k, its commit v
  at, view, seen, mine, told
vars == <<led, ref, at, view, seen, mine, told>>

Init ==
  /\ led = [k \in Keys |-> IF k = "a" /\ Before = "a gave" THEN [v |-> 1, holds |-> {1}] ELSE [v |-> 0, holds |-> {}]]
  /\ ref = (IF Before = "a lost" THEN [k |-> "a", v |-> Commits + 1] ELSE None)
  /\ told = (IF Before = "nothing" THEN {} ELSE {"a"})
  /\ at = [c \in Clones |-> "idle"]
  /\ view = [c \in Clones |-> [k \in Keys |-> Unread]]
  /\ seen = [c \in Clones |-> None]
  /\ mine = [c \in Clones |-> 0]

With(c) == Rule # "look back" /\ c \notin Old
Free(v) == v.holds = {}
AllRead(c) == \A k \in Keys : view[c][k] # Unread

Starts(c) ==
  /\ at[c] = "idle" /\ at' = [at EXCEPT ![c] = "reads"]
  /\ view' = [view EXCEPT ![c] = [k \in Keys |-> Unread]] /\ seen' = [seen EXCEPT ![c] = [k |-> "unread", v |-> 0]]
  /\ mine' = [mine EXCEPT ![c] = 0] /\ UNCHANGED <<led, ref, told>>
ReadsLedger(c, k) ==
  /\ at[c] \in {"reads", "looks back"} /\ view[c][k] = Unread
  /\ view' = [view EXCEPT ![c][k] = led[k]] /\ UNCHANGED <<led, ref, at, seen, mine, told>>
ReadsRef(c) ==
  /\ at[c] = "reads" /\ seen[c].k = "unread"
  /\ seen' = [seen EXCEPT ![c] = ref] /\ UNCHANGED <<led, ref, at, view, mine, told>>
Ready(c) == at[c] = "reads" /\ AllRead(c) /\ seen[c].k # "unread"
\* The prefix is the other registry's: its ledger holds a number, or the ref names a commit that the ledger read lacks.
Refused(v, s, k, rule) ==
  /\ Free(v[k])
  /\ \/ ~Free(v[Other(k)])
     \/ rule = "ref" /\ s.k = Other(k) /\ s.v > v[Other(k)].v
GivesUp(c) ==
  /\ Ready(c) /\ Refused(view[c], seen[c], Key(c), IF With(c) THEN Rule ELSE "look back")
  /\ at' = [at EXCEPT ![c] = "idle"] /\ UNCHANGED <<led, ref, view, seen, mine, told>>
Pushes(c) ==
  LET k == Key(c)
      first == Free(view[c][k])
      n == led[k].v + 1
  IN  /\ Ready(c) /\ ~Refused(view[c], seen[c], k, IF With(c) THEN Rule ELSE "look back") /\ led[k].v < Commits
      /\ IF led[k] = view[c][k] /\ (With(c) /\ first => ref = seen[c])
         THEN /\ led' = [led EXCEPT ![k] = [v |-> n, holds |-> @.holds \cup {n}]]
              /\ ref' = (IF With(c) /\ first THEN [k |-> k, v |-> n] ELSE ref)
              /\ mine' = [mine EXCEPT ![c] = n]
              /\ at' = [at EXCEPT ![c] = IF With(c) \/ ~first THEN "tells" ELSE "looks back"]
              /\ view' = [view EXCEPT ![c][Other(k)] = IF With(c) \/ ~first THEN @ ELSE Unread]
         ELSE at' = [at EXCEPT ![c] = "idle"] /\ UNCHANGED <<led, ref, view, mine>>
      /\ UNCHANGED <<seen, told>>
Tells(c) ==
  /\ at[c] = "tells" \/ (at[c] = "looks back" /\ AllRead(c) /\ Free(view[c][Other(Key(c))]))
  /\ told' = told \cup {Key(c)} /\ at' = [at EXCEPT ![c] = "idle"] /\ UNCHANGED <<led, ref, view, seen, mine>>
\* A number is released for the prefix (the former rule), or for a name that the default branch already gave (any rule).
Releases(c) ==
  LET k == Key(c) IN
  /\ at[c] = "tells" \/ (at[c] = "looks back" /\ AllRead(c) /\ ~Free(view[c][Other(k)]))
  /\ led' = [led EXCEPT ![k] = [v |-> @.v + 1, holds |-> @.holds \ {mine[c]}]]
  /\ at' = [at EXCEPT ![c] = "idle"] /\ UNCHANGED <<ref, view, seen, mine, told>>
Killed(c) ==
  at[c] \notin {"idle", "dead"} /\ at' = [at EXCEPT ![c] = "dead"] /\ UNCHANGED <<led, ref, view, seen, mine, told>>

Next == \E c \in Clones :
  \/ Starts(c) \/ ReadsRef(c) \/ GivesUp(c) \/ Pushes(c) \/ Tells(c) \/ Releases(c) \/ Killed(c)
  \/ \E k \in Keys : ReadsLedger(c, k)
Spec == Init /\ [][Next]_vars

OneLedger == \E k \in Keys : Free(led[k])
ToldOnce == Cardinality(told) <= 1
NeverStuck == (\A k \in Keys : Free(led[k])) /\ Before # "a lost" => \A k \in Keys : ~Refused(led, ref, k, Rule)
=============================================================================
