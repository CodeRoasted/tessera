---------------------------- MODULE BorneNumbers ----------------------------
(* CAN A NUMBER THAT A DOCUMENT BEARS GO TO ANOTHER, OR BE TAKEN FROM IT?   *)
(*                                                                          *)
(* The other models start from the Ledger. Here a file's own name can state *)
(* a number too, before any Ledger holds it. One variable is new, main: for *)
(* each document of the Default branch, what its name states.               *)
(*   none      no number                                                    *)
(*   <<"t",n>> n, read by the naming that the Registry declares             *)
(*   <<"h",n>> its name holds n, and the declared naming does not read it   *)
(* Clones fetch, decide, push with a lease, and read back. Meanwhile anybody *)
(* lands a file by hand, renames one or removes one, or moves the Horizon.  *)
(* TLC tries every order. gone says what the history shows: the first       *)
(* document that left each number when no Ledger row held it. A push writes *)
(* it in the Ledger, up to its counter.                                     *)
(*                                                                          *)
(* WHAT IT PROMISES.                                                        *)
(* - Kept. An adoption gives a document the number that its name stated, or *)
(*   a person named that document's own path.                               *)
(* - First. Where a document bears a number that tessr reported as given to  *)
(*   another, it came to bear it after that report, or the other bore the   *)
(*   number too.                                                            *)
(* - Once. A number that was reported never changes hands.                  *)
(* - ForEver. A number that one document alone left is reported as given to *)
(*   no other one. A document that comes back gets it.                      *)
(*                                                                          *)
(* WHAT IT LEAVES OUT.                                                      *)
(* - How a name is read, and what tells that a document is the same one:    *)
(*   its text or its title. Here a document is known. The enumeration of    *)
(*   decide has both.                                                       *)
(* - An Entry whose file is renamed, or removed and then written again: no  *)
(*   step touches the file of a document that the Ledger holds.             *)
(* - retire, relink, restore, and a Temporary registry.                     *)
(* - The numbers that registries.<key>.reused names, and those of excluded  *)
(*   files: the enumeration has them. Here the Horizon waits for a row.     *)
(* - Those that other heads of the Ledger record.                           *)
(* - A file of the working tree that the Default branch lacks.              *)
(* - A cut clone: each clone here holds the history down to the Horizon.    *)
(*   The enumeration of decide has one.                                     *)
(* - What the history held before the first Ledger (RUL-199.1).             *)
(* - A Ledger that is rewound, reset or purged: number-endings has it.      *)
(* - A document minted in a clone is told before its file lands, and it can *)
(*   land under another name by hand: E-ENTRY-NAME.                         *)
EXTENDS Integers, FiniteSets, TLC

CONSTANTS Clones, D, R, N,  \* clones; documents 1..D; names state 1..R; numbers 1..N
          Hands,            \* how many landings and renames people make by hand
          Broken            \* "" for the design, or the rule taken out

VARIABLES main, led, at, told, said, late, was, hands,
          lost,    \* number -> the document that left it, as the history down to the Horizon shows it; 0 for none
          first    \* the same, never forgotten: what ForEver is judged by, and what a run sees that began
          \* before the Horizon moved
vars == <<main, led, at, told, said, late, was, hands, lost, first>>

Docs == 1..D
none == <<"n", 0>>
gone == <<"g", 0>>           \* the document is not on the Default branch
Names == {none} \cup ({"t", "h"} \X (1..R))
Max(S) == CHOOSE x \in S : \A y \in S : y <= x

Borne(m) == IF Broken = "the declared naming alone" THEN {m[d][2] : d \in {e \in Docs : m[e][1] = "t"}}
            ELSE {m[d][2] : d \in {e \in Docs : m[e][1] \in {"t", "h"}}}
Rows(l) == {n \in 1..N : l.row[n] # 0}
Zero == [n \in 1..N |-> 0]
Holds(l, d) == \E n \in 1..N : l.row[n] = d
\* The numbers above the counter, in no row, that a document bears or that one alone left (AC-621).
Above(m, l, x) == {n \in (l.cnt + 1)..N : l.row[n] = 0 /\ (x[n] # 0 \/ \E d \in Docs : m[d] = <<"t", n>>)}
\* The document that a number was: the Ledger's record, else the history's.
Had(l, x, n) == IF l.end[n] # 0 THEN l.end[n] ELSE x[n]

\* The k-th number after x that no row holds and no document bears.
Free(x, m, l) == {n \in (x + 1)..N : n \notin Borne(m) /\ n \notin Rows(l) /\ l.end[n] = 0}
Kth(S, k) == CHOOSE n \in S : Cardinality({y \in S : y < n}) = k - 1

(* THE RULE, one function of what was fetched: the documents T of an act, of which P by their own path. *)
Claims(m, T) == {d \in T : m[d][1] = "t"}
Counted(m, T, P) == {d \in T : \/ m[d][1] \in {"n", "g"}
                               \/ m[d][1] = "h" /\ (d \in P \/ Broken = "a folder numbers a name not read")}
Refused(m, l, x, T) ==
  \E d \in Claims(m, T) : \/ l.row[m[d][2]] # 0
                          \/ Had(l, x, m[d][2]) \notin {0, d}
                          \/ \E e \in Docs \ {d} : m[e] = m[d]
\* The greatest of them stops the act, but for the adoption of that very number.
Stopped(m, l, x, T, P) == LET A == Above(m, l, x) IN A # {} /\ LET top == Max(A) IN
  /\ ~\E d \in Claims(m, T) : m[d][2] = top
  /\ Counted(m, T, P) # {} \/ \E d \in Claims(m, T) : m[d][2] \in (l.cnt + 1)..top
Given(m, l, T, P) ==
  LET top == Max({l.cnt} \cup {m[d][2] : d \in Claims(m, T)})
      new == Counted(m, T, P)
      free == Free(top, m, l)
  IN IF Cardinality(free) < Cardinality(new) THEN {}
     ELSE {<<d, m[d][2]>> : d \in Claims(m, T)}
          \cup {<<d, Kth(free, Cardinality({e \in new : e <= d}))>> : d \in new}

Empty == [cnt |-> 0, row |-> Zero, end |-> Zero]
Quiet == [got |-> FALSE, view |-> [m |-> [d \in Docs |-> gone], l |-> Empty, x |-> Zero, h |-> [n \in 1..N |-> FALSE]], op |-> {}, sent |-> FALSE]
Init == /\ main \in [Docs -> Names \cup {gone}]
        /\ led = Empty
        /\ at = [c \in Clones |-> Quiet]
        /\ told = {} /\ said = {} /\ late = {} /\ was = {} /\ hands = 0 /\ lost = Zero /\ first = Zero

Fetch(c) == /\ at[c].op = {}
            /\ at' = [at EXCEPT ![c].got = TRUE, ![c].view = [m |-> main, l |-> led,
                                         x |-> IF Broken = "not seen is not removed" THEN Zero ELSE lost,
                                         \* behind the Horizon of this run
                                         h |-> [n \in 1..N |-> first[n] # 0 /\ lost[n] = 0]]]
            /\ UNCHANGED <<main, led, told, said, late, was, hands, lost, first>>

Act(c, T, P) ==
  /\ at[c].op = {} /\ at[c].got
  /\ LET m == at[c].view.m  l == at[c].view.l  x == at[c].view.x IN
     /\ ~Refused(m, l, x, T)
     /\ Given(m, l, T, P) # {}
     /\ ~Stopped(m, l, x, T, P)
     /\ at' = [at EXCEPT ![c].op = Given(m, l, T, P)]
     /\ said' = said \cup {d \in P : m[d][1] = "h"}
  /\ UNCHANGED <<main, led, told, late, was, hands, lost, first>>

Unheld(c) == {d \in Docs : at[c].view.m[d] # gone /\ ~Holds(at[c].view.l, d)}
Folder(c) == at[c].got /\ Unheld(c) # {} /\ Act(c, Unheld(c), {})
Path(c) == at[c].got /\ \E d \in Unheld(c) : Act(c, {d}, {d})
\* A mint, or a draft that a validation numbers: a document that the Default branch does not have.
Mint(c) == at[c].got /\ \E d \in Docs : at[c].view.m[d] = gone /\ ~Holds(at[c].view.l, d) /\ Act(c, {d}, {d})

Push(c) ==   \* the lease: the Ledger is the one the act was decided on, else the act is decided again
  /\ at[c].op # {} /\ ~at[c].sent
  /\ IF led = at[c].view.l
     THEN /\ LET top == Max({led.cnt} \cup {g[2] : g \in at[c].op}) IN
             led' = [cnt |-> top,
                     row |-> [n \in 1..N |-> IF \E g \in at[c].op : g[2] = n
                                             THEN (CHOOSE g \in at[c].op : g[2] = n)[1] ELSE led.row[n]],
                     end |-> [n \in 1..N |-> IF led.row[n] = 0 /\ n <= top THEN Had(led, at[c].view.x, n) ELSE led.end[n]]]
          /\ at' = [at EXCEPT ![c].sent = TRUE]
          /\ was' = was \cup {<<g[1], at[c].view.m[g[1]], g[2]>> : g \in at[c].op}
     ELSE /\ at' = [at EXCEPT ![c] = Quiet] /\ UNCHANGED <<led, was>>
  /\ UNCHANGED <<main, told, said, late, hands, lost, first>>

\* What the Default branch holds now: g's own document under its number, else no other document that bears the
\* number, nor, where g claimed no number by its name, one that holds it.
Bears(g) == main[g[1]] = <<"t", g[2]>>
Claimed(g) == <<g[1], <<"t", g[2]>>, g[2]>> \in was
Alone(g) == Bears(g) \/ ~\E d \in Docs \ {g[1]} : \/ main[d] = <<"t", g[2]>>
                                                 \/ (main[d] = <<"h", g[2]>> /\ ~Claimed(g) /\ Broken # "the declared naming alone")
ReadBack(c) ==   \* the Default branch comes with the Ledger, and the act reports or is refused. The run keeps the
                 \* Horizon that it began with (AC-621), so it still sees what a later move of it hides.
  /\ at[c].sent
  /\ LET seen == [n \in 1..N |-> IF at[c].view.h[n] THEN 0 ELSE first[n]] IN
     told' = IF \/ Broken = "no read-back"
                \/ /\ \A g \in at[c].op : Alone(g) /\ (seen[g[2]] \in {0, g[1]} \/ Broken = "not seen is not removed")
                   /\ Above(main, led, IF Broken = "not seen is not removed" THEN Zero ELSE seen) = {}
             THEN told \cup at[c].op ELSE told
  /\ at' = [at EXCEPT ![c] = Quiet]
  /\ UNCHANGED <<main, led, said, late, was, hands, lost, first>>

Crash(c) == /\ at[c].op # {} /\ at' = [at EXCEPT ![c] = Quiet]
            /\ UNCHANGED <<main, led, told, said, late, was, hands, lost, first>>

Named(d, name) == /\ main' = [main EXCEPT ![d] = name]
                /\ late' = (late \cup {<<d, g[2]>> : g \in {t \in told : t[1] # d /\ t[2] = name[2]}})
                           \ {<<d, n>> : n \in (1..N) \ {name[2]}}
\* d leaves the number that it bore, where no other document bears it and the Ledger gave it to nobody.
Left(d, name, x) == LET n == main[d][2] IN
  IF main[d][1] = "t" /\ name # main[d] /\ led.row[n] = 0 /\ x[n] = 0 /\ ~\E e \in Docs \ {d} : main[e] = main[d]
  THEN [x EXCEPT ![n] = d] ELSE x
ByHand ==   \* a landing, a rename or a removal, past every gate
  /\ hands < Hands /\ hands' = hands + 1
  /\ \E d \in Docs, name \in Names \cup {gone} : name # main[d] /\ ~Holds(led, d) /\ Named(d, name)
                                           /\ lost' = Left(d, name, lost) /\ first' = Left(d, name, first)
  /\ UNCHANGED <<led, at, told, said, was>>
Horizon ==  \* it moves past every removal: check refuses the move where a removal is in no Ledger
  /\ hands < Hands /\ hands' = hands + 1
  /\ \E n \in 1..N : lost[n] # 0
  /\ \A n \in 1..N : lost[n] # 0 => led.end[n] # 0 \/ led.row[n] # 0 \/ Broken = "the Horizon forgets"
  /\ lost' = Zero /\ UNCHANGED <<main, led, at, told, said, late, was, first>>
Lands ==    \* the file of a mint that was reported
  /\ \E g \in told : main[g[1]] = gone /\ Named(g[1], <<"t", g[2]>>)
  /\ UNCHANGED <<led, at, told, said, was, hands, lost, first>>

Next == \/ \E c \in Clones : Fetch(c) \/ Folder(c) \/ Path(c) \/ Mint(c) \/ Push(c) \/ ReadBack(c) \/ Crash(c)
        \/ ByHand \/ Lands \/ Horizon
Spec == Init /\ [][Next]_vars

Kept == \A w \in was : w[2][2] \in {0, w[3]} \/ w[1] \in said
First == \A g \in told : \A d \in Docs \ {g[1]} :
  main[d][2] = g[2] => <<d, g[2]>> \in late \/ Bears(g) \/ (main[d][1] = "h" /\ Claimed(g))
Once == /\ \A g \in told : led.row[g[2]] = g[1]
        /\ \A g, h \in told : g[2] = h[2] => g[1] = h[1]
ForEver == \A g \in told : first[g[2]] \in {0, g[1]}
Alike == Permutations(Clones)
=============================================================================
