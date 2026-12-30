---------------------------- MODULE BorneNumbers ----------------------------
(* CAN A NUMBER THAT A DOCUMENT BEARS GO TO ANOTHER, OR BE TAKEN FROM IT?   *)
(*                                                                          *)
(* The other models start from the Ledger. Here a file's own name can state *)
(* a number too, before any Ledger holds it. One variable is new, main: for *)
(* each document of the Default branch, what its name states.               *)
(*   none      no number                                                    *)
(*   <<"t",n>> n, read by the naming that the Registry declares             *)
(*   <<"s",n>> n, by its own name alone, for sure                           *)
(*   <<"m",n>> maybe n                                                      *)
(* Two clones fetch, decide, push with a lease, and read back. Meanwhile    *)
(* anybody lands a file by hand or renames one. TLC tries every order.      *)
(*                                                                          *)
(* WHAT IT PROMISES.                                                        *)
(* - Kept. An adoption gives a document the number that its name stated, or *)
(*   a person named that document's own path.                               *)
(* - First. Where a document bears a number that tessr reported as given to  *)
(*   another, it came to bear it after that report, or the other bore the   *)
(*   number too.                                                            *)
(* - Once. A number that was reported never changes hands.                  *)
(*                                                                          *)
(* WHAT IT LEAVES OUT. How a name is read: the acceptance criteria name the forms. A      *)
(* Ledger that is rewound, reset or purged: number-endings has it. A        *)
(* document minted in a clone is told before its file lands, and it can     *)
(* land under another name by hand: E-ENTRY-NAME, not modeled.              *)
EXTENDS Integers, FiniteSets, TLC

CONSTANTS Clones, D, R, N,  \* clones; documents 1..D; names state 1..R; numbers 1..N
          Hands,            \* how many landings and renames people make by hand
          Broken            \* "" for the design, or the rule taken out

VARIABLES main, led, at, told, said, late, was, hands
vars == <<main, led, at, told, said, late, was, hands>>

Docs == 1..D
none == <<"n", 0>>
gone == <<"g", 0>>           \* the document is not on the Default branch
Names == {none} \cup ({"t", "s", "m"} \X (1..R))
Max(S) == CHOOSE x \in S : \A y \in S : y <= x

Borne(m) == IF Broken = "the declared naming alone" THEN {m[d][2] : d \in {e \in Docs : m[e][1] = "t"}}
            ELSE {m[d][2] : d \in {e \in Docs : m[e][1] \in {"t", "s", "m"}}}
Rows(l) == {n \in 1..N : l.row[n] # 0}
Holds(l, d) == \E n \in 1..N : l.row[n] = d
\* A number read by the declared naming, above the counter and in no row, stops a grant (AC-621).
Stopped(m, l) == \E d \in Docs : m[d][1] = "t" /\ m[d][2] > l.cnt /\ l.row[m[d][2]] = 0

\* The k-th number after x that no row holds and no document bears.
Free(x, m, l) == {n \in (x + 1)..N : n \notin Borne(m) /\ n \notin Rows(l)}
Kth(S, k) == CHOOSE n \in S : Cardinality({y \in S : y < n}) = k - 1

(* THE RULE, one function of what was fetched: the documents T of an act, of which P by their own path. *)
Claims(m, T) == {d \in T : m[d][1] = "t"}
Counted(m, T, P) == {d \in T : \/ m[d][1] \in {"n", "g"}
                               \/ m[d][1] = "m" /\ (d \in P \/ Broken = "a folder numbers a maybe")
                               \/ m[d][1] = "s" /\ Broken = "a sure name gets the next number"}
Refused(m, l, T) ==
  \/ \E d \in T : m[d][1] = "s" /\ Broken # "a sure name gets the next number"
  \/ \E d \in Claims(m, T) : \/ l.row[m[d][2]] # 0
                             \/ \E e \in Docs \ {d} : m[e] = m[d]
Given(m, l, T, P) ==
  LET top == Max({l.cnt} \cup {m[d][2] : d \in Claims(m, T)})
      new == Counted(m, T, P)
      free == Free(top, m, l)
  IN IF Cardinality(free) < Cardinality(new) THEN {}
     ELSE {<<d, m[d][2]>> : d \in Claims(m, T)}
          \cup {<<d, Kth(free, Cardinality({e \in new : e <= d}))>> : d \in new}

Empty == [cnt |-> 0, row |-> [n \in 1..N |-> 0]]
Quiet == [got |-> FALSE, view |-> [m |-> [d \in Docs |-> gone], l |-> Empty], op |-> {}, sent |-> FALSE]
Init == /\ main \in [Docs -> Names \cup {gone}]
        /\ led = Empty
        /\ at = [c \in Clones |-> Quiet]
        /\ told = {} /\ said = {} /\ late = {} /\ was = {} /\ hands = 0

Fetch(c) == /\ at[c].op = {}
            /\ at' = [at EXCEPT ![c].got = TRUE, ![c].view = [m |-> main, l |-> led]]
            /\ UNCHANGED <<main, led, told, said, late, was, hands>>

Act(c, T, P) ==
  /\ at[c].op = {} /\ at[c].got
  /\ LET m == at[c].view.m  l == at[c].view.l IN
     /\ ~Refused(m, l, T)
     /\ Given(m, l, T, P) # {}
     /\ Counted(m, T, P) # {} => ~\E d \in Docs \ T : m[d][1] = "t" /\ m[d][2] > l.cnt /\ l.row[m[d][2]] = 0
     /\ at' = [at EXCEPT ![c].op = Given(m, l, T, P)]
     /\ said' = said \cup {d \in P : m[d][1] = "m"}
  /\ UNCHANGED <<main, led, told, late, was, hands>>

Unheld(c) == {d \in Docs : at[c].view.m[d] # gone /\ ~Holds(at[c].view.l, d)}
Folder(c) == at[c].got /\ Unheld(c) # {} /\ Act(c, Unheld(c), {})
Path(c) == at[c].got /\ \E d \in Unheld(c) : Act(c, {d}, {d})
\* A mint, or a draft that a validation numbers: a document that the Default branch does not have.
Mint(c) == at[c].got /\ \E d \in Docs : at[c].view.m[d] = gone /\ ~Holds(at[c].view.l, d) /\ Act(c, {d}, {d})

Push(c) ==   \* the lease: the Ledger is the one the act was decided on, else the act is decided again
  /\ at[c].op # {} /\ ~at[c].sent
  /\ IF led = at[c].view.l
     THEN /\ led' = [cnt |-> Max({led.cnt} \cup {g[2] : g \in at[c].op}),
                     row |-> [n \in 1..N |-> IF \E g \in at[c].op : g[2] = n
                                             THEN (CHOOSE g \in at[c].op : g[2] = n)[1] ELSE led.row[n]]]
          /\ at' = [at EXCEPT ![c].sent = TRUE]
          /\ was' = was \cup {<<g[1], at[c].view.m[g[1]], g[2]>> : g \in at[c].op}
     ELSE /\ at' = [at EXCEPT ![c] = Quiet] /\ UNCHANGED <<led, was>>
  /\ UNCHANGED <<main, told, said, late, hands>>

Bore(g) == \E w \in was : w[1] = g[1] /\ w[3] = g[2] /\ w[2][2] = g[2]
Alone(g) == Bore(g) \/ g[2] \notin Borne([main EXCEPT ![g[1]] = gone])
ReadBack(c) ==   \* the Default branch comes with the Ledger, and the act reports or is refused
  /\ at[c].sent
  /\ told' = IF Broken = "no read-back" \/ \A g \in at[c].op : Alone(g) THEN told \cup at[c].op ELSE told
  /\ at' = [at EXCEPT ![c] = Quiet]
  /\ UNCHANGED <<main, led, said, late, was, hands>>

Crash(c) == /\ at[c].op # {} /\ at' = [at EXCEPT ![c] = Quiet]
            /\ UNCHANGED <<main, led, told, said, late, was, hands>>

Named(d, name) == /\ main' = [main EXCEPT ![d] = name]
                /\ late' = (late \cup {<<d, g[2]>> : g \in {t \in told : t[1] # d /\ t[2] = name[2]}})
                           \ {<<d, n>> : n \in (1..N) \ {name[2]}}
ByHand ==   \* a landing, a rename or a removal, past every gate
  /\ hands < Hands /\ hands' = hands + 1
  /\ \E d \in Docs, name \in Names \cup {gone} : name # main[d] /\ ~Holds(led, d) /\ Named(d, name)
  /\ UNCHANGED <<led, at, told, said, was>>
Lands ==    \* the file of a mint that was reported
  /\ \E g \in told : main[g[1]] = gone /\ Named(g[1], <<"t", g[2]>>)
  /\ UNCHANGED <<led, at, told, said, was, hands>>

Next == \/ \E c \in Clones : Fetch(c) \/ Folder(c) \/ Path(c) \/ Mint(c) \/ Push(c) \/ ReadBack(c) \/ Crash(c)
        \/ ByHand \/ Lands
Spec == Init /\ [][Next]_vars

Kept == \A w \in was : w[2][2] \in {0, w[3]} \/ w[1] \in said
First == \A g \in told : \A d \in Docs \ {g[1]} : main[d][2] = g[2] => <<d, g[2]>> \in late \/ Bore(g)
Once == /\ \A g \in told : led.row[g[2]] = g[1]
        /\ \A g, h \in told : g[2] = h[2] => g[1] = h[1]
Alike == Permutations(Clones)
=============================================================================
