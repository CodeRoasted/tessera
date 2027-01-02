------------------------------ MODULE NoLedgerDeleted ------------------------------
(* No Ledger is deleted by Tessera (ADR-13.2), and a prefix has one Registry (ADR-1.2). What a build before this one left is
   still there: a floor for each purge, and the clear's witness. First come the acts of the old build: purge, clear, and a
   Horizon that frees the counts behind it. Then the repository is upgraded, and the new build acts. Each of its writes is
   three steps: a fetch, a push that lands only on the head which that fetch brought, and a read-back. One more step undoes
   what the read-back refused: it releases the number, or takes the prefix out. Other clones act between them, and the Default branch changes.
   The property: no number that the new build tells is the number of two documents, as far as anybody can know. What can be
   known is what the clone has seen, what the remote's Ledgers record, and what a Ledger that the old build deleted recorded.
   A number reads under the prefix it was given in, and under each that its Ledger recorded later.
   Left out: files; the history of the Default branch (models/borne-numbers); copies of a Ledger under another name.
   Left out too, since no rule can hold them: a number that only a clone which does not ask has seen, and, as ADR-13.2 states,
   a clone of the old build at work after the upgrade, and a count that the old build's clear forgot. The last one is shown by
   limit-clear-forgets.cfg; every other file takes the old clear to keep each count. *)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS Clones, Keys, Prefixes, MaxN, MaxT,
          Begin,      \* whether the repository starts upgraded, with nothing of the old build
          Losses,     \* how many times the remote loses a Ledger, or its end, or a run is killed
          Without     \* the rules taken out, by name
On(rule) == rule \notin Without

VARIABLES new,     \* the repository is upgraded
          cfg,     \* per key, the prefix that the Default branch declares, or "-"
          led,     \* the remote's Ledger of each key: a sequence of [p, n, g, t], where g says that the commit gives n
                   \* A later entry of the same t undoes it.
          line,    \* per prefix and key, the floor's `purged` line: `all`, its counter; `live`, what the old build still reads
          count,   \* per prefix, the counter of the clear's witness, in the same two parts
          cut,     \* per key, the heads that the floors list as purged
          ended,   \* per key, the Ledger that the witness lists deleted
          view,    \* per clone, the declarations that its last fetch brought
          mark,    \* per clone and key, the head last seen
          saw,     \* per clone, every number that it ever saw
          pend,    \* per clone, its push that landed and is not read back: the key, its prefix, its time, and whether it
                   \* was refused and is to be released
          told,    \* the times of the numbers that somebody was told
          gone,    \* every number of a Ledger that the old build deleted
          lost, t, bad
vars == <<new, cfg, led, line, count, cut, ended, view, mark, saw, pend, told, gone, lost, t, bad>>
old  == <<line, count, cut, ended, gone>>

None == <<>>
Nobody == [k |-> "-", p |-> "-", t |-> 0, out |-> FALSE]
Last(s) == s[Len(s)]
Count(s) == IF s = None THEN 0 ELSE Last(s).n
IsPrefix(a, b) == Len(a) <= Len(b) /\ a = SubSeq(b, 1, Len(a))
Max(S) == CHOOSE x \in S : \A y \in S : y <= x
Void(s, i) == \E j \in DOMAIN s : j > i /\ s[j].t = s[i].t
Gives(s) == {i \in DOMAIN s : s[i].g /\ ~Void(s, i)}
\* The prefixes that a Ledger records: while it holds no number, the last alone; then each one since its first number, but one
\* that was taken out. So they are the prefixes under which it holds a number, once it holds one.
Recorded(s) == IF s = None THEN {} ELSE {Last(s).p} \cup UNION {{s[j].p : j \in {x \in i..Len(s) : ~Void(s, x)}} : i \in Gives(s)}
\* The broken guard reads the last line of the file alone, which a grant under an earlier line does not move.
LastLine(s, i) == LET firsts == {j \in 1..i : \A x \in 1..(j - 1) : s[x].p # s[j].p} IN s[Max(firsts)].p
Owned(s) == IF ~On("a Ledger guards every prefix that it records") THEN {LastLine(s, i) : i \in Gives(s)}
            ELSE IF Gives(s) = {} THEN {} ELSE Recorded(s)
Numbers(s) == UNION {{[p |-> s[j].p, n |-> s[i].n, t |-> s[i].t] : j \in {x \in i..Len(s) : ~Void(s, x)}} : i \in Gives(s)}
OnRemote == UNION {Numbers(led[k]) : k \in Keys}
Known(c) == {x \in saw[c] \cup OnRemote \cup gone : x.t \in told}
Clash(c, mine) == \E x \in mine, y \in Known(c) : x.p = y.p /\ x.n = y.n /\ x.t # y.t

(* ---- the old records ---- *)
Floor(p) == Max({line[p][k].all : k \in Keys})
Live(p) == Max({line[p][k].live : k \in Keys} \cup {count[p].live})
Records(p) == IF On("old records count") THEN (IF On("the Horizon frees nothing") THEN Max({Floor(p), count[p].all}) ELSE Live(p)) ELSE 0
\* An old record holds p: a floor, or a count of the witness.
Held(p) == \/ Floor(p) > 0
           \/ On("the witness holds a prefix") /\ count[p].all > 0

\* An old record lists the end of the mark's Ledger, or counts as far as it under each prefix which that Ledger records.
Covered(c, k) ==
  LET m == mark[c][k] IN
  \/ \E head \in cut[k] \cup {ended[k]} : head # None /\ IsPrefix(m, head)
  \/ IF On("a record covers the prefixes that it counts")
       THEN \A p \in Recorded(m) : Max({Floor(p), count[p].all}) >= Count(m)
       ELSE \E p \in Prefixes : line[p][k].all >= Count(m)
Sound(c, k) == LET m == mark[c][k] IN
  \/ m = None
  \/ led[k] # None /\ IsPrefix(m, led[k])
  \/ Covered(c, k)
  \/ ~On("an uncovered mark is refused") /\ led[k] = None
Reads(c) == \A k \in Keys : Sound(c, k)

(* ---- one prefix, one Registry: L the Ledgers read ---- *)
Free(L, k, p) == ~On("a prefix has one Registry") \/ \A o \in Keys \ {k} : p \notin Owned(L[o])

Init == /\ new = Begin /\ cfg = [k \in Keys |-> "-"] /\ led = [k \in Keys |-> None]
        /\ line = [p \in Prefixes |-> [k \in Keys |-> [all |-> 0, live |-> 0]]]
        /\ count = [p \in Prefixes |-> [all |-> 0, live |-> 0]] /\ cut = [k \in Keys |-> {}] /\ ended = [k \in Keys |-> None]
        /\ view = [c \in Clones |-> [k \in Keys |-> "-"]] /\ mark = [c \in Clones |-> [k \in Keys |-> None]]
        /\ saw = [c \in Clones |-> {}] /\ pend = [c \in Clones |-> Nobody] /\ told = {} /\ gone = {}
        /\ lost = 0 /\ t = 1 /\ bad = FALSE

\* A person lands a configuration: no two tables with one prefix.
Declare(k, p) == /\ cfg[k] # p /\ (p = "-" \/ \A o \in Keys \ {k} : cfg[o] # p)
                 /\ cfg' = [cfg EXCEPT ![k] = p]
                 /\ UNCHANGED <<new, led, old, view, mark, saw, pend, told, lost, t, bad>>
\* ... or gives one table the prefix of another, which goes.
Replace(k, o) == /\ k # o /\ cfg[o] # "-" /\ cfg' = [cfg EXCEPT ![k] = cfg[o], ![o] = "-"]
                 /\ UNCHANGED <<new, led, old, view, mark, saw, pend, told, lost, t, bad>>
Fetch(c) == /\ pend[c] = Nobody /\ Reads(c) /\ <<view[c], mark[c]>> # <<cfg, led>>
            /\ view' = [view EXCEPT ![c] = cfg] /\ mark' = [mark EXCEPT ![c] = led]
            /\ saw' = [saw EXCEPT ![c] = @ \cup OnRemote]
            /\ UNCHANGED <<new, cfg, led, old, pend, told, lost, t, bad>>

(* ---- the new build: what a push writes is judged on the view, and lands only on the head of that view ---- *)
Push(c, k, p, head) ==
  /\ led[k] = mark[c][k] /\ led' = [led EXCEPT ![k] = head]
  /\ pend' = [pend EXCEPT ![c] = [k |-> k, p |-> p, t |-> t, out |-> FALSE]]
  /\ t' = t + 1 /\ UNCHANGED <<new, cfg, old, view, mark, saw, told, lost, bad>>
Act(c, k) == new /\ t <= MaxT /\ pend[c] = Nobody /\ view[c][k] # "-"
Start(c, k) == LET p == view[c][k] IN
  /\ Act(c, k) /\ mark[c][k] = None /\ Free(mark[c], k, p)
  /\ Push(c, k, p, <<[p |-> p, n |-> Records(p), g |-> FALSE, t |-> t]>>)
Switch(c, k) == LET p == view[c][k]  s == mark[c][k] IN
  /\ Act(c, k) /\ s # None /\ p \notin Recorded(s) /\ Free(mark[c], k, p) /\ (Held(p) => Gives(s) = {})
  /\ Push(c, k, p, Append(s, [p |-> p, n |-> Count(s), g |-> FALSE, t |-> t]))
Grant(c, k) == LET p == view[c][k]  s == mark[c][k] IN
  /\ Act(c, k) /\ s # None /\ p \in Recorded(s) /\ Free(mark[c], k, p)
  /\ LET n == Max({Count(s), Records(p)}) + 1
     IN  n <= MaxN /\ Push(c, k, p, Append(s, [p |-> p, n |-> n, g |-> TRUE, t |-> t]))
\* The read-back tells what landed, or refuses it. It is a fetch, so the marks move where each is sound.
ReadBack(c) ==
  LET a == pend[c]
      at == {i \in DOMAIN led[a.k] : led[a.k][i].t = a.t}
      gives == \E i \in at : led[a.k][i].g        \* else it records a prefix, under which each earlier number now reads
      mine == {x \in Numbers(led[a.k]) : x.p = a.p /\ IF gives THEN x.t = a.t ELSE x.t \in told}
      judged == On("the read-back judges the prefix") /\ (gives \/ On("a prefix recorded is judged"))
      tells == at # {} /\ (judged => Free(led, a.k, a.p))
  IN  /\ a # Nobody /\ ~a.out
      /\ pend' = [pend EXCEPT ![c] = IF at # {} /\ ~tells /\ On("a refused push is undone") THEN [a EXCEPT !.out = TRUE] ELSE Nobody]
      /\ told' = IF tells THEN told \cup {a.t} ELSE told
      /\ bad' = (bad \/ (tells /\ Clash(c, mine)))
      /\ IF Reads(c) THEN /\ mark' = [mark EXCEPT ![c] = led] /\ view' = [view EXCEPT ![c] = cfg]
                          /\ saw' = [saw EXCEPT ![c] = @ \cup OnRemote]
                     ELSE UNCHANGED <<mark, view, saw>>
      /\ UNCHANGED <<new, cfg, led, old, lost, t>>

Release(c) ==
  LET a == pend[c]
      at == {i \in DOMAIN led[a.k] : led[a.k][i].t = a.t}
      back(s, i) == IF s[i].g \/ i = 1 \/ i < Len(s) THEN Last(s).p ELSE s[i - 1].p
  IN  /\ a # Nobody /\ a.out /\ pend' = [pend EXCEPT ![c] = Nobody]
      /\ led' = IF at = {} THEN led ELSE
                  [led EXCEPT ![a.k] = Append(@, [p |-> back(@, CHOOSE i \in at : TRUE), n |-> Count(@), g |-> FALSE, t |-> a.t])]
      /\ UNCHANGED <<new, cfg, old, view, mark, saw, told, lost, t, bad>>
Killed(c) == /\ pend[c] # Nobody /\ lost < Losses /\ lost' = lost + 1 /\ pend' = [pend EXCEPT ![c] = Nobody]
             /\ UNCHANGED <<new, cfg, led, old, view, mark, saw, told, t, bad>>

\* A person's word puts a Ledger back, declared or not, as the clone that lacks it saw it.
PutBack(c, k) == /\ new /\ pend[c] = Nobody /\ led[k] = None /\ mark[c][k] # None /\ ~Covered(c, k)
                 /\ led' = [led EXCEPT ![k] = mark[c][k]]
                 /\ UNCHANGED <<new, cfg, old, view, mark, saw, pend, told, lost, t, bad>>
Lose(k) == /\ lost < Losses /\ led[k] # None /\ lost' = lost + 1
           /\ \E i \in 0..(Len(led[k]) - 1) : led' = [led EXCEPT ![k] = SubSeq(@, 1, i)]
           /\ UNCHANGED <<new, cfg, old, view, mark, saw, pend, told, t, bad>>

(* ---- the old build: one step for each act, the guard of every recorded prefix, and the counts that its Horizon reads ---- *)
Reading(c) == ~new /\ Reads(c)
Wrote(c, k, head, gives) ==
  /\ led' = [led EXCEPT ![k] = head] /\ mark' = [mark EXCEPT ![c] = led'] /\ view' = [view EXCEPT ![c] = cfg]
  /\ told' = told \cup gives /\ saw' = [saw EXCEPT ![c] = @ \cup UNION {Numbers(led'[j]) : j \in Keys}]
  /\ t' = t + 1 /\ UNCHANGED <<new, cfg, old, pend, lost, bad>>
Alone(k, p) == \A o \in Keys \ {k} : p \notin Recorded(led[o])
OldStart(c, k) == /\ Reading(c) /\ t <= MaxT /\ cfg[k] # "-" /\ led[k] = None /\ Alone(k, cfg[k])
                  /\ Wrote(c, k, <<[p |-> cfg[k], n |-> Live(cfg[k]), g |-> FALSE, t |-> t]>>, {})
OldSwitch(c, k) == /\ Reading(c) /\ t <= MaxT /\ cfg[k] # "-" /\ led[k] # None /\ cfg[k] \notin Recorded(led[k])
                   /\ Alone(k, cfg[k]) /\ Live(cfg[k]) = 0
                   /\ Wrote(c, k, Append(led[k], [p |-> cfg[k], n |-> Count(led[k]), g |-> FALSE, t |-> t]), {})
OldGrant(c, k) == /\ Reading(c) /\ t <= MaxT /\ cfg[k] # "-" /\ led[k] # None /\ cfg[k] \in Recorded(led[k])
                  /\ LET n == Max({Count(led[k]), Live(cfg[k])}) + 1
                     IN  n <= MaxN /\ Wrote(c, k, Append(led[k], [p |-> cfg[k], n |-> n, g |-> TRUE, t |-> t]), {t})
\* A Ledger that gave no number leaves no floor.
Purge(c, k) ==
  LET n == Max({Count(led[k]), Count(mark[c][k])}) IN
  /\ ~new /\ cfg[k] = "-" /\ led[k] # None /\ IsPrefix(led[k], mark[c][k])
  /\ line' = [p \in Prefixes |-> IF p \notin Recorded(mark[c][k]) \/ Gives(mark[c][k]) = {} THEN line[p] ELSE
                [line[p] EXCEPT ![k] = [all |-> Max({@.all, n}), live |-> Max({@.live, n})]]]
  /\ cut' = [cut EXCEPT ![k] = IF Gives(mark[c][k]) = {} THEN @ ELSE @ \cup {led[k]}]
  /\ led' = [led EXCEPT ![k] = None] /\ gone' = gone \cup Numbers(led[k]) /\ mark' = [mark EXCEPT ![c][k] = None]
  /\ UNCHANGED <<new, cfg, count, ended, view, saw, pend, told, lost, t, bad>>
\* The clear folds into the witness each Ledger's counter and each floor that the Horizon reads, and deletes them all.
Clear(c) ==
  LET n(p) == Max({0} \cup {IF On("a clear keeps every count") THEN line[p][k].all ELSE line[p][k].live : k \in Keys}
                  \cup {Max({Count(led[k]), Count(mark[c][k])}) : k \in {j \in Keys : p \in Recorded(led[j]) \cup Recorded(mark[c][j])}})
  IN  /\ ~new /\ Reads(c) /\ \A k \in Keys : cfg[k] = "-"
      /\ (\E k \in Keys : led[k] # None) \/ (\E p \in Prefixes : Floor(p) > 0)
      /\ count' = [p \in Prefixes |-> [all |-> Max({count[p].all, n(p)}), live |-> Max({count[p].live, n(p)})]]
      /\ ended' = [k \in Keys |-> IF led[k] # None THEN led[k] ELSE ended[k]]
      /\ cut' = [k \in Keys |-> {}]
      /\ line' = [p \in Prefixes |-> [k \in Keys |-> [all |-> 0, live |-> 0]]]
      /\ gone' = gone \cup OnRemote /\ led' = [k \in Keys |-> None] /\ mark' = [mark EXCEPT ![c] = [k \in Keys |-> None]]
      /\ UNCHANGED <<new, cfg, view, saw, pend, told, lost, t, bad>>
Move == /\ ~new /\ \E p \in Prefixes : Live(p) > 0
        /\ line' = [p \in Prefixes |-> [k \in Keys |-> [line[p][k] EXCEPT !.live = 0]]]
        /\ count' = [p \in Prefixes |-> [count[p] EXCEPT !.live = 0]]
        /\ UNCHANGED <<new, cfg, led, cut, ended, view, mark, saw, pend, told, gone, lost, t, bad>>
\* Nothing reads `live` after it, but for the broken Horizon.
Upgrade == /\ ~new /\ new' = TRUE
           /\ UNCHANGED <<cfg, led, old, view, mark, saw, pend, told, lost, t, bad>>

Next == \/ Move \/ Upgrade
        \/ \E k \in Keys, p \in Prefixes \cup {"-"} : Declare(k, p)
        \/ \E k, o \in Keys : Replace(k, o)
        \/ \E k \in Keys : Lose(k)
        \/ \E c \in Clones : Fetch(c) \/ ReadBack(c) \/ Release(c) \/ Killed(c) \/ Clear(c)
        \/ \E c \in Clones, k \in Keys : \/ Start(c, k) \/ Switch(c, k) \/ Grant(c, k) \/ PutBack(c, k)
                                         \/ OldStart(c, k) \/ OldSwitch(c, k) \/ OldGrant(c, k) \/ Purge(c, k)
Spec == Init /\ [][Next]_vars
Same == Permutations(Clones) \cup Permutations(Keys) \cup Permutations(Prefixes)

NoNumberTwice == ~bad
\* False once a prefix that one Ledger recorded for nothing serves another, each of them giving numbers: a slip costs nothing.
SlipCosts == ~\E k, o \in Keys : k # o /\ \E i \in DOMAIN led[k], x \in Gives(led[k]), y \in Gives(led[o]) :
               /\ led[k][i].p \notin Recorded(led[k]) /\ led[o][y].p = led[k][i].p
               /\ led[o][y].t > led[k][x].t /\ {led[k][x].t, led[o][y].t} \subseteq told
\* Nobody is left with a prefix of two Ledgers, for which a Registry that did nothing wrong would have to change its own.
OnePrefix == (lost = 0 /\ \A c \in Clones : pend[c] = Nobody) =>
               \A p \in Prefixes : Cardinality({k \in Keys : p \in Owned(led[k])}) <= 1
\* No clone is shut for good: where one is refused, a person's word, or a reset that joins both histories, is there.
WayOut == \A c \in Clones, k \in Keys : new /\ ~Sound(c, k) => led[k] # None \/ pend[c] # Nobody \/ ENABLED PutBack(c, k)
=============================================================================
