------------------------ MODULE EngineEnvironment ------------------------
(* DOES EACH COMMAND GET THE ANSWER OF ITS OWN SETTINGS?                    *)
(*                                                                          *)
(* tessr has a program that stays in the background, the engine. One engine *)
(* serves every command of a clone. Two commands can come with different    *)
(* settings: another home folder, another git, other access to the remote.  *)
(* Each command sends its settings with its question, and the engine uses   *)
(* them for that question alone (ADR-3.2.2).                                *)
(*                                                                          *)
(* The danger is what the engine keeps from one command to the next. This   *)
(* file describes that as a small machine: commands, someone who edits      *)
(* files meanwhile, and three things that are kept. A checker, TLC, takes   *)
(* the steps in every possible order.                                       *)
(*                                                                          *)
(* WHAT IT PROVES, in every order, within the bounds of each run:           *)
(* - Own. An answer is what git says under the command's own settings, of   *)
(*   the files as they were at some moment while the command waited.        *)
(* - Reached. A command that writes to the remote, or reads from it,        *)
(*   succeeds when its own settings give access, and fails when they do not.*)
(* - Ended. Every command is answered. None waits for another's settings.   *)
(* Each run named broken-* leaves one rule out, and TLC finds the wrong     *)
(* answer that follows.                                                     *)
(*                                                                          *)
(* WHAT IT LEAVES OUT. The network either works or not for given settings.  *)
(* Git answers in one step: a question that reads while a file changes is   *)
(* the matter of models/kept-record. The engine never stops here, since no  *)
(* setting makes it stop. That no program reads the engine's own settings   *)
(* is taken as true: a test holds it.                                       *)
EXTENDS Naturals, FiniteSets, Sequences

CONSTANTS
  Clients,  \* who sends commands, each with settings of its own
  Env,      \* [Clients -> the settings of each]
  View,     \* [settings -> the configuration file that they lead git to]
  Access,   \* the settings that can reach the remote
  Commands, \* how many commands each client sends
  Writes,   \* how many edits are made
  Broken    \* "none", or the rule that is left out

VARIABLES
  tree,     \* the version of the documents
  conf,     \* the version of each configuration file
  edits,    \* the edits still to come
  kept,     \* the state that find, brief and the hint answer from
  paused,   \* the settings under which a fetch has just failed
  queue,    \* the commands that wait to write to the remote, in order
  ask,      \* what each client is asking
  left,     \* the commands each has still to send
  seen,     \* every state of the files since each client asked
  wrong     \* the promises that an answer has broken

vars == <<tree, conf, edits, kept, paused, queue, ask, left, seen, wrong>>

Settings == {Env[c] : c \in Clients}
Files == {View[e] : e \in Settings}
Now == [tree |-> tree, conf |-> conf]
\* What git says under settings e of the files as they stand in w.
Git(e, w) == <<w.tree, View[e], w.conf[View[e]]>>
\* The settings that git is given for a question of client c.
Used(c) == IF Broken = "git gets the first command's settings" THEN Env[1] ELSE Env[c]
None == [up |-> FALSE]

Init ==
  /\ tree = 0 /\ conf = [f \in Files |-> 0] /\ edits = Writes
  /\ kept = None /\ paused = {} /\ queue = <<>> /\ wrong = {}
  /\ ask = [c \in Clients |-> "nothing"]
  /\ left = [c \in Clients |-> Commands]
  /\ seen = [c \in Clients |-> {}]

\* An edit of the documents, or of one configuration file. The watch sees it if it watches that file.
Watched == {View[e] : e \in kept.proved}
Edited(sees) ==
  /\ edits > 0 /\ edits' = edits - 1
  /\ kept' = IF kept.up /\ sees THEN [kept EXCEPT !.touched = TRUE] ELSE kept
  /\ seen' = [c \in Clients |-> IF ask[c] = "nothing" THEN {} ELSE seen[c] \cup {[tree |-> tree', conf |-> conf']}]
  /\ UNCHANGED <<paused, queue, ask, left, wrong>>
Edit ==
  \/ tree' = tree + 1 /\ conf' = conf /\ Edited(TRUE)
  \/ \E f \in Files : tree' = tree /\ conf' = [conf EXCEPT ![f] = @ + 1] /\ Edited(kept.up /\ f \in Watched)

Ask(c, what) ==
  /\ ask[c] = "nothing" /\ left[c] > 0
  /\ left' = [left EXCEPT ![c] = @ - 1]
  /\ ask' = [ask EXCEPT ![c] = what]
  /\ seen' = [seen EXCEPT ![c] = {Now}]
  /\ queue' = IF what = "write" THEN Append(queue, c) ELSE queue
  /\ UNCHANGED <<tree, conf, edits, kept, paused, wrong>>

Answered(cs) ==
  /\ ask' = [c \in Clients |-> IF c \in cs THEN "nothing" ELSE ask[c]]
  /\ seen' = [c \in Clients |-> IF c \in cs THEN {} ELSE seen[c]]
  /\ UNCHANGED <<tree, conf, edits, left>>
Said(c, answer) == wrong' = IF \E w \in seen[c] : answer = Git(Env[c], w) THEN wrong ELSE wrong \cup {"Own"}

\* tessr check builds its answer afresh.
Check(c) ==
  /\ ask[c] = "check" /\ Said(c, Git(Used(c), Now)) /\ Answered({c})
  /\ UNCHANGED <<kept, paused, queue>>

\* The kept state answers at once where the watch vouches for it under these settings.
ByWatch(c) ==
  /\ ask[c] = "find" /\ kept.up /\ ~kept.touched
  /\ Used(c) \in kept.proved \/ Broken = "the watch vouches for any settings"
  /\ Said(c, kept.said) /\ Answered({c})
  /\ UNCHANGED <<kept, paused, queue>>

\* Otherwise git is asked again under these settings. The same answer proves the state for them too.
ByAsking(c) ==
  /\ ask[c] = "find" /\ kept.up /\ kept.said = Git(Used(c), Now)
  /\ kept' = [kept EXCEPT !.touched = FALSE, !.proved = {Used(c)} \cup IF kept.touched THEN {} ELSE @]
  /\ Said(c, kept.said) /\ Answered({c})
  /\ UNCHANGED <<paused, queue>>

\* Another answer makes a new state.
Refresh(c) ==
  /\ ask[c] = "find" /\ ~(kept.up /\ kept.said = Git(Used(c), Now))
  /\ kept' = [up |-> TRUE, said |-> Git(Used(c), Now), proved |-> {Used(c)}, touched |-> FALSE]
  /\ Said(c, Git(Used(c), Now)) /\ Answered({c})
  /\ UNCHANGED <<paused, queue>>

Outcome(cs, works) ==
  wrong' = IF \E c \in cs : works # (Env[c] \in Access) THEN wrong \cup {"Reached"} ELSE wrong

\* A read that needs the remote fetches, unless a fetch under the same settings has just failed.
Fetch(c) ==
  /\ ask[c] = "fetch"
  /\ LET pause == IF Broken = "one pause for all" THEN paused # {} ELSE Used(c) \in paused
         works == ~pause /\ Used(c) \in Access
     IN /\ Outcome({c}, works)
        /\ paused' = IF works THEN paused \ {Used(c)} ELSE paused \cup {Used(c)}
  /\ Answered({c}) /\ UNCHANGED <<kept, queue>>
PauseEnds == paused # {} /\ paused' = {} /\ UNCHANGED <<tree, conf, edits, kept, queue, ask, left, seen, wrong>>

\* One push serves the commands at the head of the queue that have the same settings.
Together(n) == \A i \in 1..n : Env[queue[i]] = Env[queue[1]] \/ Broken = "one push for all"
Push ==
  /\ queue # <<>>
  /\ LET n == CHOOSE m \in 1..Len(queue) : Together(m) /\ (m = Len(queue) \/ ~Together(m + 1))
         served == {queue[i] : i \in 1..n}
     IN /\ Outcome(served, Used(queue[1]) \in Access)
        /\ queue' = SubSeq(queue, n + 1, Len(queue))
        /\ Answered(served)
  /\ UNCHANGED <<kept, paused>>

Serve(c) == Check(c) \/ ByWatch(c) \/ ByAsking(c) \/ Refresh(c) \/ Fetch(c)
Over == (\A c \in Clients : ask[c] = "nothing" /\ left[c] = 0) /\ UNCHANGED vars
Next == \/ Edit \/ Push \/ PauseEnds \/ Over
        \/ \E c \in Clients : Serve(c) \/ \E what \in {"check", "find", "fetch", "write"} : Ask(c, what)

Spec == Init /\ [][Next]_vars /\ WF_vars(Push) /\ \A c \in Clients : WF_vars(Serve(c))

Own == "Own" \notin wrong
Reached == "Reached" \notin wrong
Ended == \A c \in Clients : ask[c] # "nothing" ~> ask[c] = "nothing"

\* The settings of the runs. Settings 1 and 2 are two terminals of one user: git reads one file under both.
Three == [c \in Clients |-> c]
OneHome == [e \in {1, 2, 3} |-> IF e = 3 THEN "other" ELSE "home"]
===========================================================================
