-------------------------- MODULE PrintedLines --------------------------
(* DOES THE NEXT LINE GET YOU TO THE END, AND HARM NOTHING ON THE WAY?      *)
(*                                                                          *)
(* tessr ends its answers on a line, `next:`. The line says in words what   *)
(* is yours to do (commit these files, push, finish the merge), then names  *)
(* one command. The rule (ADR-26.2.24.2): the line is made from what the    *)
(* clone holds now, never from the command that ran before; it asks for one *)
(* commit at most; and a command that follows a landing fetches first.      *)
(*                                                                          *)
(* Two routes are followed here from start to end: a folder is declared     *)
(* (its documents land, then the configuration, then the numbers start),    *)
(* and provisional numbers become final. The declaration is the first one   *)
(* or a further one, beside agents' files that name what stood before, or   *)
(* none. A reader does each act that the line says, or skips them and runs  *)
(* its command at once. Meanwhile, others stage a file of theirs, begin a   *)
(* merge, or push to the remote.                                            *)
(*                                                                          *)
(* WHAT IT PROVES, in every order, within the bounds of each run:           *)
(* - Harmless. No line takes a file that it does not name into a commit,    *)
(*   nor ends a merge that its reader began.                                *)
(* - GetsOn. A line whose acts are done, and whose command has run, is not  *)
(*   printed again.                                                         *)
(* - Arrives. A reader who follows the lines comes to the end, once the     *)
(*   others have stopped.                                                   *)
(* Each run named broken-* leaves the rule out in one place, and TLC finds  *)
(* what goes wrong.                                                         *)
(*                                                                          *)
(* WHAT IT LEAVES OUT. A reader who commits other files than the line names *)
(* does harm that no line can prevent. A merge or a push that ends in a     *)
(* conflict is the reader's. The reader stays on one branch. That a line is *)
(* right to ask for a word in a document is no part of this file: only its  *)
(* writer knows. Each tessr command is one step here; its own guards are    *)
(* the matter of ADR-2 and ADR-8. That the code prints these lines is held  *)
(* by its tests, which take every state of this file.                       *)
EXTENDS Naturals, Sequences

CONSTANTS
  Remote,   \* whether the clone has a remote
  Branch,   \* where the reader stands: "main" or "topic"
  Route,    \* "declare" or "numbers"
  Meddling, \* how many times others act
  Broken    \* "none", or the place where the rule is left out

VARIABLES
  s,        \* what the clone and its remote hold
  line,     \* the last line printed
  asked,    \* the same line as it was printed, before any of its acts was done
  left,     \* what others may still do
  wrong     \* the promises broken

vars == <<s, line, asked, left, wrong>>

\* Where a change stands: in the files, committed on the reader's branch, on the remote's main and
\* not known here, on main as this clone knows it.
Files == 1
Here == 2
Away == 3
Known == 4
\* Staged during a rebase, for the commit that it makes again.
Staged == 5
\* The agents' files may not exist.
None == 0
Places == {"docs", "conf", "agents", "entry"}

(* THE LINE, FROM THE STATE ALONE *)
Say(act, on) == [act |-> act, on |-> on]
Line(said, fetch, run) == [said |-> said, fetch |-> fetch /\ Remote /\ Broken # "no fetch", run |-> run]
Nothing == Line(<<>>, FALSE, "nothing")

\* A rebase goes on only once no file that git tracks holds a change that is not staged. A new file stops nothing.
Tracked(r) == {"entry"} \cup (IF r.further THEN {"conf"} ELSE {}) \cup (IF r.old THEN {"agents"} ELSE {})
Stops(r) == {f \in Tracked(r) : r[f] = Files}
Finish(r) ==
  CASE r.op = "none" -> <<>>
    [] r.op = "merge" -> IF Broken = "the merge is not told" THEN <<>> ELSE <<Say("finish", "the merge")>>
    [] r.op = "rebase" -> (IF Stops(r) # {} /\ Broken # "the rebase is not told" THEN <<Say("stage", "ours")>> ELSE <<>>)
                          \o <<Say("finish", "the rebase")>>
\* The acts that bring one change to main: its commit, then its landing.
\* The agents' files go with the configuration that they name, and what is left goes in one commit.
With(what) == CASE what = "conf" -> {"conf", "agents"} [] what = "the rest" -> {"docs", "agents"} [] OTHER -> {what}
Unstaged(r, f) == r[f] = Files /\ (r.op # "rebase" \/ f \notin Tracked(r))
Waits(r, what) == \E f \in With(what) : Unstaged(r, f)
Commit(r, what) == IF Waits(r, what) THEN <<Say("commit", what)>> ELSE <<>>
Landing(r) ==
  IF Branch = "topic" THEN <<Say("land", "main")>>
  ELSE IF ~Remote THEN <<>>
  ELSE (IF r.seen THEN <<Say("merge", "origin/main")>> ELSE <<>>) \o <<Say("push", "main")>>
Acts(r, what) == Finish(r) \o Commit(r, what) \o Landing(r)

OnMain(r) == r.further \/ r.conf = Known \/ Broken = "the agents before a landing"
Declared(r) ==
  IF r.agents # None /\ ~r.fresh /\ OnMain(r) THEN Line(<<>>, FALSE, "setup agents")
  ELSE IF r.docs # Known /\ r.conf = Files /\ Broken # "one commit for both" THEN Line(Acts(r, "docs"), TRUE, "init")
  ELSE IF r.conf # Known THEN Line(Acts(r, "conf"), TRUE, "init")
  ELSE IF ~r.ledger THEN Line(<<>>, FALSE, "converge")
  ELSE IF ~r.numbered THEN Line(<<>>, FALSE, "adopt --plan")
  ELSE IF r.agents = None THEN Line(<<>>, FALSE, "setup agents")
  ELSE IF r.docs # Known \/ r.agents # Known THEN Line(Acts(r, "the rest"), FALSE, "nothing")
  ELSE Nothing
Numbered(r) ==
  IF ~r.final THEN Line(<<>>, FALSE, "sync")
  ELSE IF r.entry # Known THEN Line(Acts(r, "entry"), FALSE, "nothing")
  ELSE Nothing
Next1(r) == IF Route = "declare" THEN Declared(r) ELSE Numbered(r)

Start ==
  IF Route = "declare"
  THEN [docs : {Files, Known}, conf : {Files, Here}, entry : {Known}, ledger : {FALSE}, numbered : {FALSE}, final : {TRUE},
        further : BOOLEAN, agents : {None, Known}, old : BOOLEAN, fresh : {FALSE},
        op : {"none", "merge", "rebase"}, behind : {FALSE}, seen : {FALSE}, other : {"clean", "staged"}]
  ELSE [docs : {Known}, conf : {Known}, entry : {Files, Known}, ledger : {TRUE}, numbered : {TRUE}, final : {FALSE},
        further : {FALSE}, agents : {Known}, old : {TRUE}, fresh : {TRUE},
        op : {"none", "merge", "rebase"}, behind : {FALSE}, seen : {FALSE}, other : {"clean", "staged"}]
Init ==
  /\ s \in {r \in Start : r.old = (r.agents = Known) /\ (r.op = "rebase" => Stops(r) = {}) /\ (~Remote /\ Branch = "main" => r.conf # Here)}
  /\ line = Next1(s) /\ asked = line
  /\ left = Meddling /\ wrong = {}

(* THE READER *)
\* Where a commit made here stands at once.
Made == IF Branch = "main" /\ ~Remote THEN Known ELSE Here
\* The commit hook refuses a document that has no number in a tree that declares its folder.
HookPasses(what) == "docs" \in With(what) => s.conf = Files \/ s.numbered
Together(what) == what = "conf" /\ s.docs # Known /\ Broken = "one commit for both"
Holds(what) == [r \in DOMAIN s |-> IF r \in With(what) /\ s[r] = Files THEN Made ELSE s[r]]
Moved(to) == [r \in DOMAIN s |-> IF r \in Places /\ s[r] = Here THEN to ELSE s[r]]

Done(new, harm) ==
  /\ s' = new /\ wrong' = wrong \cup harm
  /\ line' = [line EXCEPT !.said = Tail(@)] /\ UNCHANGED <<asked, left>>
\* The first act of the line, where git takes it. A commit of named files is refused during a merge, a push while the
\* remote is ahead.
Do ==
  /\ line.said # <<>>
  /\ LET a == Head(line.said) IN
     \/ a.act = "stage" /\ Done([r \in DOMAIN s |-> IF r \in Stops(s) THEN Staged ELSE s[r]], {})
     \/ a.act = "finish" /\ (s.op = "rebase" => Stops(s) = {})
        /\ Done([r \in DOMAIN s |-> IF r = "op" THEN "none" ELSE IF r \in Places /\ s[r] = Staged THEN Made ELSE s[r]], {})
     \/ a.act = "commit" /\ Broken # "no file is named" /\ s.op = "none" /\ HookPasses(a.on) /\ ~Together(a.on)
        /\ Done(Holds(a.on), {})
     \/ a.act = "commit" /\ Broken = "no file is named" /\ HookPasses(a.on)
        /\ Done([Holds(a.on) EXCEPT !.op = "none", !.other = "clean"],
                IF s.other = "staged" \/ s.op # "none" THEN {"Harmless"} ELSE {})
     \/ a.act = "merge" /\ s.op = "none" /\ Done([s EXCEPT !.behind = FALSE, !.seen = FALSE], {})
     \/ a.act = "push" /\ ~s.behind /\ Done(Moved(Known), {})
     \/ a.act = "land" /\ Done(Moved(IF Remote THEN Away ELSE Known), {})

\* The command of the line, whether its words were done or not. A line that names none is asked for again by the
\* command that printed it.
Command == IF line.run # "nothing" THEN line.run ELSE "sync"
Fetched(r) ==
  IF line.fetch \/ (Remote /\ Command = "sync")
  THEN [q \in DOMAIN r |-> IF q \in Places /\ r[q] = Away THEN Known
                           ELSE IF q = "seen" THEN r.behind ELSE r[q]]
  ELSE r
Ran(r) ==
  CASE Command = "converge" /\ r.conf = Known -> [r EXCEPT !.ledger = TRUE]
    [] Command = "adopt" /\ r.ledger -> [r EXCEPT !.numbered = TRUE]
    [] Command = "sync" /\ ~r.final -> [r EXCEPT !.final = TRUE, !.entry = Files]
    [] Command = "setup agents" /\ (r.further \/ r.conf = Known) -> [r EXCEPT !.agents = Files, !.fresh = TRUE]
    [] OTHER -> r
Printed(r) ==
  IF Command = "adopt --plan" /\ r.ledger /\ ~r.numbered THEN Line(<<>>, FALSE, "adopt")
  ELSE IF Command = "converge" /\ Broken = "a command that says nothing" THEN Nothing
  ELSE Next1(r)
Run ==
  /\ line # Nothing
  /\ line.said # <<>> \/ line.run # "nothing"
  /\ LET new == Ran(Fetched(s)) IN
     /\ s' = new /\ line' = Printed(new) /\ asked' = line'
     /\ wrong' = wrong \cup (IF line.said = <<>> /\ line' = asked THEN {"GetsOn"} ELSE {})
  /\ UNCHANGED left

(* THE OTHERS *)
Meddle ==
  /\ left > 0 /\ left' = left - 1
  /\ \/ s.other = "clean" /\ s' = [s EXCEPT !.other = "staged"]
     \/ s.op = "none" /\ s' = [s EXCEPT !.op = "merge"]
     \/ s.op = "none" /\ Stops(s) = {} /\ s' = [s EXCEPT !.op = "rebase"]
     \/ Remote /\ ~s.behind /\ s' = [s EXCEPT !.behind = TRUE]
  /\ UNCHANGED <<line, asked, wrong>>

\* A last landing that no command follows is known here at the next fetch, whoever makes it.
Landed == {Away, Known}
Arrived == /\ s.docs \in Landed /\ s.conf = Known /\ s.ledger /\ s.numbered /\ s.final
           /\ s.agents \in Landed /\ s.fresh /\ s.entry \in Landed
Over == line.said = <<>> /\ line.run = "nothing" /\ UNCHANGED vars
Next == Do \/ Run \/ Meddle \/ Over
Spec == Init /\ [][Next]_vars /\ WF_vars(Do) /\ WF_vars(Run)

Harmless == "Harmless" \notin wrong
GetsOn == "GetsOn" \notin wrong
Arrives == <>Arrived
==========================================================================
