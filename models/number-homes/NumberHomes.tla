---------------------------- MODULE NumberHomes ----------------------------
(* WHO GIVES THE NUMBERS, WHERE THERE IS MORE THAN ONE PLACE TO ASK?        *)
(*                                                                          *)
(* ../number-grants takes one remote. A Ledger can have another home:       *)
(* - in Local mode each clone holds its own (ADR-2.2, Local mode, RUL-11);  *)
(* - a fork, or a copy of the remote, is a second remote that a clone may   *)
(*   be set to (ADR-2.2, A remote that holds no Ledger may be a fork).      *)
(* This file describes the homes, how a clone goes from one to another, and *)
(* the publication of a Local mode Ledger. TLC looks for an order of steps  *)
(* that breaks a promise.                                                   *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - Told. A number is given to one holder, wherever it was given.          *)
(* - Whole. A publication takes no grant away from a remote.                *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED, and the record that states it.                *)
(* - A write at one home is one step: ../number-grants for a remote, and    *)
(*   ADR-2.2 (Local mode, the engine's serial queue) for a clone.           *)
(* - A person who is asked answers truly, unless Limits says otherwise. He  *)
(*   knows each number that was given, each purge, and which remote is the  *)
(*   repository's own: ADR-2.2 (No Ledger starts without a person's word).  *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK. The code. Resets and their refs. A clear: it     *)
(* leaves a counter as a purge does. The Default branch: a number that      *)
(* landed would stop some of these grants, so this is the worst case.       *)
(* Anything larger than the limits of the .cfg files.                       *)
(*                                                                          *)
(* HOW TO RUN IT, and what each kind of .cfg file means: ../README.md.      *)
(* HOW TO READ THE REST. The last block of the first page of                *)
(* ../kept-answer/KeptAnswer.tla explains the signs.                        *)
EXTENDS Naturals, FiniteSets, Sequences, TLC

CONSTANTS Clones,
          Local,        \* the clones that begin in Local mode. The others begin on the origin
          MaxAsks,      \* mints of one clone
          MaxMoves,     \* times a clone is set to another home, a publication included
          MaxPurges,    \* purges
          MaxDeletes,   \* times somebody deletes a Ledger by hand, a clone's own or the origin's
          Limits,       \* what may happen, though it breaks a promise, see below
          Mend,         \* rules that no record holds, tried here
          Broken        \* "none", or the one rule taken away

(* The first three are limits that ADR-2.4 states. No record states the     *)
(* last two: see ../README.md.                                              *)
ASSUME Limits \subseteq {"several clones are in Local mode", "a copy holds the ledgers too",
                         "a wrong word puts a Ledger in a fork", "the floor stays in the clone",
                         "a published Ledger still waits in its clone"}
ASSUME Mend \subseteq {"a publication takes the floor"}

Origin == <<"origin">>
Copy == <<"copy">>
Remotes == {Origin, Copy}          \* a home is written <<name>>, so that TLC can compare any two

VARIABLES
  led,     \* what each home holds: on, whether it holds a Ledger; from, the counter it started at; line, its grants
           \* in order: <<number, holder>>
  floor,   \* the counter that a purge left at each home
  at,      \* each clone: home; on, from and line, its High-water mark
  told,    \* pairs <<number, holder>> reported
  moves, purges, deletes, whole
vars == <<led, floor, at, told, moves, purges, deletes, whole>>

Max(S) == IF S = {} THEN 0 ELSE CHOOSE n \in S : \A m \in S : m <= n
Empty == [on |-> FALSE, from |-> 0, line |-> <<>>]
Begun(n) == [on |-> TRUE, from |-> n, line |-> <<>>]
Count(l) == IF l.line = <<>> THEN l.from ELSE l.line[Len(l.line)][1]
Before(l, k) == k.on /\ l.from = k.from /\ Len(l.line) <= Len(k.line) /\ SubSeq(k.line, 1, Len(l.line)) = l.line     \* k is l, or built on it

(* A clone's home is a remote, or the clone itself, written <<c>>.          *)
Homes == Remotes \cup {<<c>> : c \in Clones}
Own(c) == at[c].home = <<c>>
Mark(c) == [on |-> at[c].on, from |-> at[c].from, line |-> at[c].line]
Good(c) == LET h == at[c].home IN ~at[c].on \/ Before(Mark(c), led[h]) \/ (floor[h] > 0 /\ Count(Mark(c)) <= floor[h])

Init ==
  /\ led = [h \in Homes |-> IF h = Origin /\ Local = {} THEN Begun(0) ELSE Empty]
  /\ floor = [h \in Homes |-> 0]
  /\ at = [c \in Clones |-> [home |-> IF c \in Local THEN <<c>> ELSE Origin, on |-> FALSE, from |-> 0, line |-> <<>>]]
  /\ told = {} /\ moves = 0 /\ purges = 0 /\ deletes = 0 /\ whole = TRUE

Marked(c, l) == at' = [at EXCEPT ![c].on = l.on, ![c].from = l.from, ![c].line = l.line]

Mint(c) ==
  LET h == at[c].home
      k == Cardinality({p \in told : p[2][1] = c}) + 1
      n == Max({Count(led[h]), floor[h]}) + 1
      l == [led[h] EXCEPT !.line = Append(@, <<n, <<c, k>>>>)]
  IN
  /\ led[h].on /\ Good(c) /\ k <= MaxAsks
  /\ led' = [led EXCEPT ![h] = l] /\ Marked(c, l) /\ told' = told \cup {<<n, <<c, k>>>>}
  /\ UNCHANGED <<floor, moves, purges, deletes, whole>>

(* The words. A Ledger starts in the repository's own home, where no other  *)
(* home holds one, and where nothing was ever given or a purge is known to  *)
(* hold what was. None is started or put back in a fork or a copy.          *)
Recorded == Max({floor[h] : h \in Homes})
Start(c) ==
  LET h == at[c].home IN
  /\ ~led[h].on /\ (~at[c].on \/ (floor[h] > 0 /\ Good(c)))
  /\ \/ h # Copy /\ (\A k \in Homes : ~led[k].on) /\ \A p \in told : p[1] <= Recorded
     \/ Own(c) /\ "several clones are in Local mode" \in Limits
     \/ Broken = "nobody is asked"
  /\ Recorded > floor[h] => "the floor stays in the clone" \in Limits
  /\ led' = [led EXCEPT ![h] = Begun(IF Broken = "a new Ledger does not read the floor" THEN 0 ELSE floor[h])]
  /\ UNCHANGED <<floor, at, told, moves, purges, deletes, whole>>

PutBack(c) ==
  LET h == at[c].home IN
  /\ ~led[h].on /\ at[c].on /\ ~Good(c)
  /\ \/ Own(c) /\ (Broken = "a switched clone puts its own mark back" \/ \A d \in Clones : Count(Mark(d)) <= Count(Mark(c)))
     \/ h = Copy /\ ("a wrong word puts a Ledger in a fork" \in Limits \/ Broken = "nobody is asked")
  /\ led' = [led EXCEPT ![h] = Mark(c)]
  /\ UNCHANGED <<floor, at, told, moves, purges, deletes, whole>>

(* A clone of a remote that goes to Local mode takes the remote's own head  *)
(* first, since its mark may be behind. Its floor comes with the fetch.     *)
TakeOver(c) ==
  /\ Own(c) /\ ~led[<<c>>].on /\ at[c].on /\ led[Origin].on /\ Before(Mark(c), led[Origin])
  /\ led' = [led EXCEPT ![<<c>>] = led[Origin]] /\ floor' = [floor EXCEPT ![<<c>>] = floor[Origin]]
  /\ UNCHANGED <<at, told, moves, purges, deletes, whole>>

---------------------------------------------------------------------------
(* FROM ONE HOME TO ANOTHER.                                                *)
Move == moves < MaxMoves /\ moves' = moves + 1

(* The configuration that sets Local mode reaches a clone.                  *)
GoLocal(c) ==
  /\ Move /\ at[c].home = Origin /\ at' = [at EXCEPT ![c].home = <<c>>]
  /\ "several clones are in Local mode" \in Limits \/ Clones = {c} \/ Broken = "a switched clone puts its own mark back"
  /\ UNCHANGED <<led, floor, told, purges, deletes, whole>>

(* A remote is declared, and the clone publishes its Ledger there as it is. *)
(* A remote that holds another history refuses it.                          *)
Publish(c) ==
  LET mine == led[<<c>>]   theirs == led[Origin] IN
  /\ Move /\ Own(c)
  /\ at' = [at EXCEPT ![c].home = Origin]
  /\ led' = IF mine.on /\ (~theirs.on \/ Before(theirs, mine) \/ Broken = "a publication replaces what the remote holds")
            THEN [led EXCEPT ![Origin] = mine,
                             ![<<c>>] = IF "a published Ledger still waits in its clone" \in Limits THEN @ ELSE Empty] ELSE led
  /\ whole' = (whole /\ (theirs.on => Before(theirs, led'[Origin])))
  /\ floor' = IF "a publication takes the floor" \in Mend
              THEN [floor EXCEPT ![Origin] = Max({floor[Origin], floor[<<c>>]})] ELSE floor
  /\ UNCHANGED <<told, purges, deletes>>

(* The clone still holds the Ledger it published. Where the remote's was    *)
(* deleted since, it is taken for one that waits, and nobody is asked.      *)
PublishAgain(c) ==
  /\ at[c].home = Origin /\ led[<<c>>].on /\ ~led[Origin].on
  /\ "a published Ledger still waits in its clone" \in Limits
  /\ led' = [led EXCEPT ![Origin] = led[<<c>>]] /\ Marked(c, led[<<c>>])
  /\ UNCHANGED <<floor, told, moves, purges, deletes, whole>>

(* A fork holds no Ledger. A copy made with git clone --mirror holds all.   *)
SetTo(c, h) ==
  /\ Move /\ at[c].home \in Remotes \ {h} /\ at' = [at EXCEPT ![c].home = h]
  /\ UNCHANGED <<led, floor, told, purges, deletes, whole>>
Mirror ==
  /\ "a copy holds the ledgers too" \in Limits /\ ~led[Copy].on /\ led[Origin].on /\ Move
  /\ led' = [led EXCEPT ![Copy] = led[Origin]] /\ floor' = [floor EXCEPT ![Copy] = floor[Origin]]
  /\ UNCHANGED <<at, told, purges, deletes, whole>>

Purge(c) ==
  LET h == at[c].home IN
  /\ purges < MaxPurges /\ purges' = purges + 1 /\ led[h].on /\ h # Copy
  /\ floor' = [floor EXCEPT ![h] = Max({@, Count(led[h]), Count(Mark(c))})] /\ led' = [led EXCEPT ![h] = Empty]
  /\ UNCHANGED <<at, told, moves, deletes, whole>>
Delete(c) ==
  /\ deletes < MaxDeletes /\ deletes' = deletes + 1 /\ at[c].home # Copy /\ led[at[c].home].on
  /\ led' = [led EXCEPT ![at[c].home] = Empty]
  /\ UNCHANGED <<floor, at, told, moves, purges, whole>>

Next == Mirror \/ \E c \in Clones :
          \/ Mint(c) \/ Start(c) \/ PutBack(c) \/ TakeOver(c) \/ GoLocal(c) \/ Publish(c) \/ PublishAgain(c) \/ Purge(c) \/ Delete(c)
          \/ \E h \in Remotes : SetTo(c, h)
Spec == Init /\ [][Next]_vars

Told == \A p, q \in told : p[1] = q[1] => p[2] = q[2]
Whole == whole

(* Not a promise: it must be violated, or the runs above prove nothing.     *)
NeverPublished == ~\E p, q \in told : /\ p[2][1] # q[2][1] /\ led[Origin].on /\ Local # {}
                                      /\ {p, q} \subseteq {led[Origin].line[i] : i \in 1..Len(led[Origin].line)}
============================================================================
