------------------------ MODULE EngineEnvironment ------------------------
(* DOES EACH COMMAND GET THE ANSWER OF ITS OWN SETTINGS?                    *)
(*                                                                          *)
(* tessr has a program that stays in the background, the engine. One engine *)
(* serves every command of a clone. Two commands can come with different    *)
(* settings: another home folder, another git, other access to the remote.  *)
(* Each command sends its settings with its question.                       *)
(*                                                                          *)
(* The rule (ADR-3.2.2): what the engine remembers from a command, only a   *)
(* command of the same settings finds again. The one exception is what is   *)
(* declared to depend on contents alone. This file describes that as a      *)
(* small machine: commands, someone who edits files meanwhile, and what the *)
(* engine remembers. A checker, TLC, takes the steps in every order.        *)
(*                                                                          *)
(* WHAT IT PROVES, in every order, within the bounds of each run:           *)
(* - Own. An answer is what git says under the command's own settings, of   *)
(*   the files as they were at some moment while the command waited.        *)
(* - Reached. A command that writes to the remote, or reads from it,        *)
(*   succeeds when its own settings give access, and fails when they do not.*)
(* - Ended. Every command is answered. None waits for another's settings.   *)
(* Each run named broken-* leaves the rule out in one place, and TLC finds  *)
(* the wrong answer that follows.                                           *)
(*                                                                          *)
(* WHAT IT LEAVES OUT. The network either works or not for given settings.  *)
(* Git answers in one step: a question that reads while a file changes is   *)
(* the matter of models/kept-answer. The engine never stops here, since no  *)
(* setting makes it stop. Time is left out: how long a command waits behind *)
(* another, in the queue or at the lock of a Scope's files, is no part of   *)
(* this file. The bound on how many settings are remembered is left out:    *)
(* where a memory is dropped, the next command finds what the first one of  *)
(* those settings found. Accounts are left out. That no program reads the   *)
(* engine's own settings is taken as true: a test holds it. What the last   *)
(* fetch of the ledgers found belongs to the clone, as its files do         *)
(* (ADR-22.2.5): no step here reads it.                                     *)
EXTENDS Naturals, FiniteSets, Sequences

CONSTANTS
  Clients,  \* who sends commands, each with settings of its own
  Env,      \* [Clients -> the settings of each]
  View,     \* [settings -> the configuration file that they lead git to]
  Access,   \* the settings that can reach the remote
  Commands, \* how many commands each client sends
  Writes,   \* how many edits are made
  Broken    \* "none", or the place where the rule is left out

VARIABLES
  tree,     \* the version of the documents
  conf,     \* the version of each configuration file
  edits,    \* the edits still to come
  kept,     \* for each settings, the state that find, brief and the hint answer from
  work,     \* for each settings, the refresh of that state under way
  facts,    \* what is declared to depend on contents alone, by the version of the documents
  paused,   \* the settings under which a fetch has just failed
  queue,    \* the commands that wait to write to the remote, in order
  ask,      \* what each client is asking
  left,     \* the commands each has still to send
  seen,     \* every state of the files since each client asked
  wrong     \* the promises that an answer has broken

vars == <<tree, conf, edits, kept, work, facts, paused, queue, ask, left, seen, wrong>>

Settings == {Env[c] : c \in Clients}
Files == {View[e] : e \in Settings}
Now == [tree |-> tree, conf |-> conf]
\* What git says under settings e of the files as they stand in w.
Git(e, w) == <<w.tree, View[e], w.conf[View[e]]>>
None == [up |-> FALSE]
Idle == [on |-> FALSE]
\* Whose memory a command of settings e finds: its own.
First == CHOOSE e \in Settings : \A f \in Settings : e <= f
Mine(e, place) == IF Broken = place THEN First ELSE e

Init ==
  /\ tree = 0 /\ conf = [f \in Files |-> 0] /\ edits = Writes
  /\ kept = [e \in Settings |-> None] /\ work = [e \in Settings |-> Idle]
  /\ facts = [v \in 0..Writes |-> {}]
  /\ paused = {} /\ queue = <<>> /\ wrong = {}
  /\ ask = [c \in Clients |-> "nothing"]
  /\ left = [c \in Clients |-> Commands]
  /\ seen = [c \in Clients |-> {}]

\* An edit of the documents, or of one configuration file. The watch of a state sees the files that its settings lead to.
Edited(sees) ==
  /\ edits > 0 /\ edits' = edits - 1
  /\ kept' = [e \in Settings |-> IF kept[e].up /\ sees[e] THEN [kept[e] EXCEPT !.touched = TRUE] ELSE kept[e]]
  /\ work' = [e \in Settings |-> IF work[e].on /\ sees[e] THEN [work[e] EXCEPT !.touched = TRUE] ELSE work[e]]
  /\ seen' = [c \in Clients |-> IF ask[c] = "nothing" THEN {} ELSE seen[c] \cup {[tree |-> tree', conf |-> conf']}]
  /\ UNCHANGED <<facts, paused, queue, ask, left, wrong>>
Edit ==
  \/ tree' = tree + 1 /\ conf' = conf /\ Edited([e \in Settings |-> TRUE])
  \/ \E f \in Files : tree' = tree /\ conf' = [conf EXCEPT ![f] = @ + 1] /\ Edited([e \in Settings |-> View[e] = f])

Ask(c, what) ==
  /\ ask[c] = "nothing" /\ left[c] > 0
  /\ left' = [left EXCEPT ![c] = @ - 1]
  /\ ask' = [ask EXCEPT ![c] = what]
  /\ seen' = [seen EXCEPT ![c] = {Now}]
  /\ queue' = IF what = "write" THEN Append(queue, c) ELSE queue
  /\ UNCHANGED <<tree, conf, edits, kept, work, facts, paused, wrong>>

Answered(cs) ==
  /\ ask' = [c \in Clients |-> IF c \in cs THEN "nothing" ELSE ask[c]]
  /\ seen' = [c \in Clients |-> IF c \in cs THEN {} ELSE seen[c]]
  /\ UNCHANGED <<tree, conf, edits, left>>
Judged(cs, answer) ==
  wrong' = IF \A c \in cs : \E w \in seen[c] : answer = Git(Env[c], w) THEN wrong ELSE wrong \cup {"Own"}

\* tessr check asks git, and uses a fact that the contents alone decide: here, the version of the documents.
\* What the settings decide too is no such fact. Declared as one, the first command's answer would serve the others.
Check(c) ==
  LET e == Env[c]
      made == IF Broken = "a thing is declared by mistake" THEN Git(e, Now) ELSE <<tree>>
      fact == IF facts[tree] = {} THEN made ELSE CHOOSE x \in facts[tree] : TRUE
  IN /\ ask[c] = "check"
     /\ facts' = [facts EXCEPT ![tree] = {fact}]
     /\ Judged({c}, IF Len(fact) = 1 THEN <<fact[1], View[e], conf[View[e]]>> ELSE fact)
     /\ Answered({c}) /\ UNCHANGED <<kept, work, paused, queue>>

\* The state answers at once where the watch vouches for it.
ByWatch(c) ==
  LET k == kept[Mine(Env[c], "one state for all")]
  IN /\ ask[c] = "find" /\ k.up /\ ~k.touched
     /\ Judged({c}, k.said) /\ Answered({c})
     /\ UNCHANGED <<kept, work, facts, paused, queue>>

\* Otherwise one refresh under these settings starts, for every question that waits under them. One may start early too,
\* for no question, once a file has changed.
Waiting(e) == {c \in Clients : ask[c] = "find" /\ (Env[c] = e \/ Broken = "a refresh serves every question")}
Start(e) ==
  /\ ~work[e].on /\ (Waiting(e) # {} \/ kept[e].up) /\ ~(kept[e].up /\ ~kept[e].touched)
  /\ work' = [work EXCEPT ![e] = [on |-> TRUE, said |-> Git(e, Now), serves |-> Waiting(e), touched |-> FALSE]]
  /\ UNCHANGED <<tree, conf, edits, kept, facts, paused, queue, ask, left, seen, wrong>>
Finish(e) ==
  /\ work[e].on
  /\ LET served == {c \in work[e].serves : ask[c] = "find"}
     IN Judged(served, work[e].said) /\ Answered(served)
  /\ kept' = [kept EXCEPT ![e] = [up |-> TRUE, said |-> work[e].said, touched |-> work[e].touched]]
  /\ work' = [work EXCEPT ![e] = Idle]
  /\ UNCHANGED <<facts, paused, queue>>

Outcome(cs, works) ==
  wrong' = IF \E c \in cs : works # (Env[c] \in Access) THEN wrong \cup {"Reached"} ELSE wrong

\* A read that needs the remote fetches, unless a fetch under the same settings has just failed.
Fetch(c) ==
  /\ ask[c] = "fetch"
  /\ LET pause == Mine(Env[c], "one pause for all")
         works == pause \notin paused /\ Env[c] \in Access
     IN /\ Outcome({c}, works)
        /\ paused' = IF works THEN paused \ {pause} ELSE paused \cup {pause}
  /\ Answered({c}) /\ UNCHANGED <<kept, work, facts, queue>>
PauseEnds ==
  /\ paused # {} /\ paused' = {}
  /\ UNCHANGED <<tree, conf, edits, kept, work, facts, queue, ask, left, seen, wrong>>

\* One push serves the settings that wait first in the queue, and every command that waits under them.
Push ==
  /\ queue # <<>>
  /\ LET With(c) == Env[c] = Env[queue[1]] \/ Broken = "one push for all"
         served == {queue[i] : i \in {j \in 1..Len(queue) : With(queue[j])}}
     IN /\ Outcome(served, Env[queue[1]] \in Access)
        /\ queue' = SelectSeq(queue, LAMBDA c : ~With(c))
        /\ Answered(served)
  /\ UNCHANGED <<kept, work, facts, paused>>

Serve(c) == Check(c) \/ ByWatch(c) \/ Fetch(c)
Refresh(e) == Start(e) \/ Finish(e)
Over == (\A c \in Clients : ask[c] = "nothing" /\ left[c] = 0) /\ UNCHANGED vars
Next == \/ Edit \/ Push \/ PauseEnds \/ Over
        \/ \E e \in Settings : Refresh(e)
        \/ \E c \in Clients : Serve(c) \/ \E what \in {"check", "find", "fetch", "write"} : Ask(c, what)

Spec == /\ Init /\ [][Next]_vars /\ WF_vars(Push)
        /\ \A c \in Clients : WF_vars(Serve(c))
        /\ \A e \in Settings : WF_vars(Refresh(e))

Own == "Own" \notin wrong
Reached == "Reached" \notin wrong
Ended == \A c \in Clients : ask[c] # "nothing" ~> ask[c] = "nothing"

\* The settings of the runs. Settings 1 and 2 are two terminals of one user: git reads one file under both.
Three == [c \in Clients |-> c]
OneHome == [e \in {1, 2, 3} |-> IF e = 3 THEN "other" ELSE "home"]
===========================================================================
