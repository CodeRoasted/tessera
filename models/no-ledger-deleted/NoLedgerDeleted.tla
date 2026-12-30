------------------------------ MODULE NoLedgerDeleted ------------------------------
(* No Ledger is deleted by Tessera (ADR-13.2). What a build before this one left is still there: a floor for each purge,
   and the clear's witness. Two clones and two keys work under one prefix. Acts of the old build (purge, clear, a Horizon
   that frees a floor's numbers) come first; then the repository is upgraded, and the new build acts.
   The property: the new build gives no number that the clone which asks has seen, that any Ledger of the remote records,
   or that a Ledger which the old build deleted recorded.
   Left out: files, the history of the Default branch (models/borne-numbers), a clone of the old build at work after the
   upgrade, and a number that only a clone which does not ask has seen: no rule can hold these two. ADR-13.2 states the first. *)
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS Clones, Keys, MaxN, MaxT,
          HorizonFrees,     \* TRUE: a floor behind the Horizon is not read by the new build either
          DropsUncovered,   \* TRUE: a mark whose Ledger is gone is dropped, covered or not
          CountsLedger,     \* TRUE: a grant counts from its own Ledger alone
          SharesPrefix      \* TRUE: a second key takes a prefix under which another Ledger gave numbers

VARIABLES new,        \* the repository is upgraded
          declared,   \* the key that declares the prefix, or "none"
          led,        \* the remote's Ledger of each key: a sequence of [n, t]; empty where there is none
          line,       \* per key, the greatest counter that a purge of it recorded: the floor's `purged` line
          wit,        \* the counter of the clear's witness; `ended`, the heads that it lists
          ended,
          behind,     \* the Horizon stands past every purge and clear made so far
          mark,       \* per clone and key, the head last seen
          saw,        \* per clone, every number that it ever saw given
          gone,       \* every number of a Ledger that a purge or a clear deleted
          t, bad
vars == <<new, declared, led, line, wit, ended, behind, mark, saw, gone, t, bad>>

None == <<>>
Last(s) == s[Len(s)]
Count(s) == IF s = None THEN 0 ELSE Last(s).n
Numbers(s) == {s[i].n : i \in 2..Len(s)}               \* the first element starts the Ledger and gives nothing
Prefix(a, b) == Len(a) <= Len(b) /\ a = SubSeq(b, 1, Len(a))
Max(S) == CHOOSE x \in S : \A y \in S : y <= x
OnRemote == UNION {Numbers(led[k]) : k \in Keys}
Floor == Max({line[k] : k \in Keys})

\* What the old records say. The old build reads none behind the Horizon; the new one reads them always.
Unread == behind /\ (~new \/ HorizonFrees)
Records == IF Unread THEN 0 ELSE Max({Floor, wit})

Covered(c, k) == LET m == mark[c][k] IN
    \/ line[k] >= Count(m)
    \/ ended[k] # None /\ (Prefix(m, ended[k]) \/ wit >= Count(m))
Sound(c, k) == LET m == mark[c][k] IN
    m = None \/ (led[k] # None /\ Prefix(m, led[k])) \/ Covered(c, k) \/ (DropsUncovered /\ led[k] = None)
Reads(c) == \A k \in Keys : Sound(c, k)

Init == /\ new = FALSE /\ declared = "none" /\ led = [k \in Keys |-> None] /\ line = [k \in Keys |-> 0] /\ wit = 0
        /\ ended = [k \in Keys |-> None] /\ behind = FALSE /\ mark = [c \in Clones |-> [k \in Keys |-> None]]
        /\ saw = [c \in Clones |-> {}] /\ gone = {} /\ t = 0 /\ bad = FALSE

Fetch(c) == /\ Reads(c) /\ mark' = [mark EXCEPT ![c] = led] /\ saw' = [saw EXCEPT ![c] = @ \cup OnRemote]
            /\ UNCHANGED <<new, declared, led, line, wit, ended, behind, gone, t, bad>>

\* A key has the prefix where no other Ledger gave a number under it. After a purge the prefix is free. Each act asks
\* again, since a person's word can put another Ledger back meanwhile.
Free(k) == SharesPrefix \/ \A other \in Keys \ {k} : Numbers(led[other]) = {}
Declare(k) == /\ declared # k /\ Free(k)
              /\ declared' = k
              /\ UNCHANGED <<new, led, line, wit, ended, behind, mark, saw, gone, t, bad>>
Withdraw == /\ declared # "none" /\ declared' = "none"
            /\ UNCHANGED <<new, led, line, wit, ended, behind, mark, saw, gone, t, bad>>

Write(c, k, head, n) ==
    /\ led' = [led EXCEPT ![k] = head]
    /\ mark' = [mark EXCEPT ![c] = [led EXCEPT ![k] = head]]
    /\ saw' = [saw EXCEPT ![c] = @ \cup OnRemote \cup (IF n = 0 THEN {} ELSE {n})]
    /\ bad' = (bad \/ (new /\ n # 0 /\ n \in saw[c] \cup OnRemote \cup gone))
    /\ t' = t + 1 /\ UNCHANGED <<new, declared, line, wit, ended, behind, gone>>

\* The new build starts a Ledger at 0: each grant counts from the old records by itself, so the start need not.
Start(c) == /\ t < MaxT /\ declared # "none" /\ led[declared] = None /\ Reads(c) /\ Free(declared)
            /\ Write(c, declared, <<[n |-> IF new THEN 0 ELSE Records, t |-> t]>>, 0)
Grant(c) == /\ t < MaxT /\ declared # "none" /\ led[declared] # None /\ Reads(c) /\ Free(declared)
            /\ LET from == IF CountsLedger /\ new THEN Count(led[declared]) ELSE Max({Count(led[declared]), Records})
               IN  from < MaxN /\ Write(c, declared, Append(led[declared], [n |-> from + 1, t |-> t]), from + 1)

\* A person's word puts a Ledger back, declared or not, as the clone that lacks it saw it.
PutBack(c, k) == /\ new /\ led[k] = None /\ mark[c][k] # None /\ ~Covered(c, k)
                 /\ led' = [led EXCEPT ![k] = mark[c][k]]
                 /\ UNCHANGED <<new, declared, line, wit, ended, behind, mark, saw, gone, t, bad>>
\* The remote loses the end of a Ledger, or all of it.
Lose(k) == /\ led[k] # None /\ \E i \in 0..(Len(led[k]) - 1) : led' = [led EXCEPT ![k] = SubSeq(@, 1, i)]
           /\ UNCHANGED <<new, declared, line, wit, ended, behind, mark, saw, gone, t, bad>>

\* The old build.
Purge(c, k) == /\ ~new /\ declared # k /\ led[k] # None /\ Prefix(led[k], mark[c][k]) \* a rewound remote hides nothing from this clone
               /\ line' = [line EXCEPT ![k] = Max({@, Count(led[k]), Count(mark[c][k])})]
               /\ led' = [led EXCEPT ![k] = None] /\ gone' = gone \cup Numbers(led[k])
               /\ mark' = [mark EXCEPT ![c][k] = None] /\ behind' = FALSE
               /\ UNCHANGED <<new, declared, wit, ended, saw, t, bad>>
Clear(c) == /\ ~new /\ declared = "none" /\ \E k \in Keys : led[k] # None
            /\ Reads(c)
            /\ wit' = Max({wit, Floor} \cup {Count(led[k]) : k \in Keys} \cup {Count(mark[c][k]) : k \in Keys})
            /\ ended' = [k \in Keys |-> IF led[k] # None THEN led[k] ELSE ended[k]]
            /\ gone' = gone \cup OnRemote /\ led' = [k \in Keys |-> None] /\ line' = [k \in Keys |-> 0]
            /\ mark' = [mark EXCEPT ![c] = [k \in Keys |-> None]] /\ behind' = FALSE
            /\ UNCHANGED <<new, declared, saw, t, bad>>
Move == /\ ~behind /\ (Floor > 0 \/ wit > 0) /\ behind' = TRUE
        /\ UNCHANGED <<new, declared, led, line, wit, ended, mark, saw, gone, t, bad>>
Upgrade == /\ ~new /\ new' = TRUE
           /\ UNCHANGED <<declared, led, line, wit, ended, behind, mark, saw, gone, t, bad>>

Next == \/ Withdraw \/ Move \/ Upgrade
        \/ \E c \in Clones : Fetch(c) \/ Start(c) \/ Grant(c) \/ Clear(c)
        \/ \E k \in Keys : Declare(k) \/ Lose(k)
        \/ \E c \in Clones, k \in Keys : Purge(c, k) \/ PutBack(c, k)
Spec == Init /\ [][Next]_vars

NoNumberTwice == ~bad
\* No clone is shut for good: where one is refused, a person's word, or a reset that joins both histories, is there.
WayOut == \A c \in Clones, k \in Keys : new /\ ~Sound(c, k) => led[k] # None \/ ENABLED PutBack(c, k)
=============================================================================
