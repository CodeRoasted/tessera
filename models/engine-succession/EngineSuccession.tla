------------------------- MODULE EngineSuccession -------------------------
(* CAN A REQUEST BE LOST, OR SERVED TWICE, WHILE THE ENGINE ENDS?           *)
(*                                                                          *)
(* tessr has a program that stays in the background, the engine. Every      *)
(* command is a small program, a client, that sends the engine one request. *)
(* An engine ends for many reasons: nobody asked it anything for a while,   *)
(* somebody stops it, a client of another build of tessr replaces it, the   *)
(* package on disk changed, or it is killed. Clients go on asking all that  *)
(* time, and the next client starts the next engine. A lock file and a file *)
(* that names the engine, engine.json, are all they share. ADR-3 says how   *)
(* they use them.                                                           *)
(*                                                                          *)
(* This file describes that method as a small machine: a few facts, and the *)
(* steps that change them. A checker, TLC, takes the steps in every         *)
(* possible order and looks for an order that breaks a promise. If there is *)
(* one, TLC prints it step by step.                                         *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - OneEngine. At most one engine has the lock, and only that one works    *)
(*   (ADR-3.2).                                                             *)
(* - Once. A write takes effect once at most, whatever is sent again        *)
(*   (ADR-3.3.3, AC-237).                                                   *)
(* - Told. A write that is reported done has taken effect. One that is      *)
(*   refused has not, and never will. Nor has one whose client gave up      *)
(*   before it sent the request itself: it says "the request was not        *)
(*   served".                                                               *)
(* - NoLoss. When no engine is killed and no client gives up, no write is   *)
(*   reported lost, however many engines end (ADR-3.3.1, ADR-3.3.2, AC-240).*)
(* - Settled. After a lost write, the client is told which command reads    *)
(*   the state. What that command shows no longer changes by that write.    *)
(*   The real tool does not keep this one: see TWO FINDINGS.                *)
(* - Stopped. "engine stopped" is said once that engine has ended (AC-238). *)
(* - NoneRan. "no engine running" is said only while the lock is free, so   *)
(*   not of an engine that has the lock and no engine.json yet (AC-270).    *)
(* - Found. An engine that serves is the one engine.json names (ADR-3.2).   *)
(* - SameBuild. A request is served by an engine of the client's build      *)
(*   (ADR-3.2). Current: and never by one whose package changed on disk     *)
(*   before the request came (ADR-3.3.15).                                  *)
(* - Retires. An engine that refuses a request because its package changed  *)
(*   also stops itself (ADR-3.3.15).                                        *)
(* - StaleIdle. A client whose own package changed starts no engine, and    *)
(*   stops none for a request of its own (ADR-3.3.5).                       *)
(* - Ends. Every request ends, and needs no deadline for it, as long as all *)
(*   the clients run one install of tessr. With two installs it does not    *)
(*   hold: see TWO INSTALLS.                                                *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED. If one of these is false, a promise may fail. *)
(* - The operating system frees the lock of a program that dies, and never  *)
(*   gives it to two (ADR-3.2 relies on it; AC-188 and AC-236 try it).      *)
(* - Nobody deletes the lock file while an engine runs. Stated in no        *)
(*   record, and tessr itself can break it: "tessr setup clear" stops the   *)
(*   engine, and then deletes the whole folder that holds the lock file     *)
(*   (_cleared in src/tessr/doors/cli.py). An engine that another command   *)
(*   starts between the two keeps a lock that no later client can see.      *)
(* - All the clients of a clone run one install of tessr. ADR-3.4 allows    *)
(*   two: see TWO INSTALLS.                                                 *)
(* - No client takes an answer from a program that is not the engine that   *)
(*   engine.json names, even one that got its port (ADR-3.2, AC-241).       *)
(* - A git program that the engine started ends with it. Stated in no       *)
(*   record, and FALSE today: see TWO FINDINGS.                             *)
(* - A client that has the go-ahead sends its request within 5 seconds.     *)
(*   ADR-3.3.2 states the 5 seconds.                                        *)
(* - A connection to this same computer breaks only when one end closes it. *)
(*   Stated in no record. If it broke alone, a write would be reported      *)
(*   lost, which is safe.                                                   *)
(* - A step that stays possible is taken in the end. Ends needs it.         *)
(* - A client that stopped an engine hears of it, and looks at the lock,    *)
(*   before the next engine has it, if not each time then sooner or later.  *)
(*   It is woken when the lock is free (test_engine_stop.py tries it), and  *)
(*   an engine needs longer than that to start. Stated in no record.        *)
(*   Without it, a stop and a write can chase each other for ever: the      *)
(*   write starts an engine, the stop finds it named and stops it too, and  *)
(*   so on. The real clients then end by their deadlines.                   *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code. Tests do that.                                               *)
(* - Anything larger than the limits of the .cfg files.                     *)
(* - What a write does. Here it is one push, which lands whole or not at    *)
(*   all, and then the engine reads it back. An engine killed between two   *)
(*   writes of one command leaves half of it, and nothing here shows it.    *)
(* - Two clones that write to one remote.                                   *)
(* - Time. The 15 seconds a client waits for an engine or for a lock, and   *)
(*   the pause between two starts, are left out: here a client waits as     *)
(*   long as something can still happen.                                    *)
(* - The instant for which a client that looks at the lock holds it. An     *)
(*   engine that starts then tries again (AC-236).                          *)
(* - Doors that wait for nothing (the hint and the completion), and the one *)
(*   that waits until a set instant and no longer (within, in client.py).   *)
(* - Several mints that the engine serves in one operation. Here each write *)
(*   is done alone.                                                         *)
(* - An engine that stops because its clone was moved, and one that cannot  *)
(*   start.                                                                 *)
(* - A write that the remote refuses. Here every push lands.                *)
(* - A read, or a stop, whose client gives up. Here only a write's client   *)
(*   does.                                                                  *)
(* - The command that a person runs again after "the request was not        *)
(*   served".                                                               *)
(* - A change of the package between a client's look at its own package and *)
(*   its start of an engine. Here the two are one step.                     *)
(* - What the engine keeps in memory: models/kept-answer.                   *)
(*                                                                          *)
(* TWO INSTALLS. Two installs of tessr used on one clone restart each       *)
(* other's engine: ADR-3.4 says so, and calls it correct. When both are     *)
(* used at the same time, each can stop the engine that the other started   *)
(* before it answers, again and again: broken-two-installs.cfg shows it.    *)
(* Only the clients' own deadlines end that. The other promises hold there, *)
(* as far as pass-two-installs.cfg tries them.                              *)
(*                                                                          *)
(* TWO FINDINGS. The real tool breaks Settled in two ways.                  *)
(* tests/doors/test_client_lost_mint.py does both with the real tessr.      *)
(* - broken-stale-copy.cfg. After a lost mint, the client names the command *)
(*   "tessr status", which shows the Ledger as this clone last fetched it.  *)
(*   An engine killed after its push landed never fetched that. So the      *)
(*   number that the mint was given is not shown. A fetch before the status *)
(*   mends it.                                                              *)
(* - broken-git-outlives.cfg. The push of a killed engine goes on, and a    *)
(*   remote may finish what it already received. So even a fetched state    *)
(*   may still change. No number is given twice, but one is spent.          *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from the release v1.7.4 of   *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-two-writes.cfg \                  *)
(*        EngineSuccession.tla                                              *)
(* The first lines of each .cfg file say what to expect and what it tries.  *)
(* A pass-*.cfg must end with "No error has been found". A broken-*.cfg     *)
(* takes away one rule, or one thing taken for granted, and must end in an  *)
(* error that says "violated". A control-*.cfg has the bounds of a broken   *)
(* one and every rule, and must pass.                                       *)
(* TLC 1.7.4 can miss a fault (tlaplus/tlaplus issue 1515), so run a        *)
(* changed model on a 1.8.0 build too. The two must agree. Every .cfg file  *)
(* here was run whole on both on 2026-12-23, and they agreed: the same      *)
(* verdict, and for a passing run the same number of states. The last change *)
(* of that day added promises, faults and the outcome "unsent". The files   *)
(* that it reaches were run again on both. The others were not: they never  *)
(* give up and break no new rule, so their steps are the same.              *)
(*                                                                          *)
(* HOW TO READ THE REST. Each block below is one step: first the lines that *)
(* say when it can happen, then what it changes. x' is x after the step.    *)
(* The signs are explained at the head of models/kept-answer.               *)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS Writers, Readers, Stoppers,  \* the clients, by what they ask: a write, a read, "engine stop"
          MaxEngines,   \* engines that live or are still remembered at one moment (Room)
          MaxKills,     \* engines killed
          MaxIdles,     \* times an engine ends because nobody asks
          MaxUpgrades,  \* times the package on disk changes
          MayGiveUp,    \* whether a client stops waiting for an answer that does not come
          Broken        \* "none", or the one rule or thing taken for granted that is taken away

Clients == Writers \cup Readers \cup Stoppers
Engines == 1..MaxEngines

(* A request is a client and a number: 1 for what it asks, 2 for what it    *)
(* asks afterwards, when a write was lost.                                  *)
Requests == (Clients \X {1}) \cup (Writers \X {2})
Own == <<"engine", 0>>                 \* a stop that the engine asks of itself

VARIABLES
  lock,     \* the engine that has the lock, or 0
  file,     \* the engine that engine.json names, or 0 when there is no file. It may name a dead one
  disk,     \* the build of the package on disk
  eng,      \* each engine, see below
  conn,     \* each request's connection, see below
  client,   \* each client, see below
  landed,   \* for each writer, how many times its write took effect at the remote
  known,    \* for each writer, what this clone knows of that
  left,     \* writers whose push goes on after its engine died
  kills, idles

(* An engine's fields.                                                      *)
(*   at     gone (dead, or never started), boot, holds (it has the lock),   *)
(*          serves, drained (every answer is written), cleaned              *)
(*   build  the build it runs                                               *)
(*   stop   no, asked (it refuses new work), taken (its queue is closed)    *)
(*   queue  the writes and stops that wait. It does them one at a time      *)
(*   job    the write it does now, or None, and whether that has landed     *)
(* A connection's fields.                                                   *)
(*   to, what   the engine, and what is asked: write, read, stop            *)
(*   at     none, head (sent, without the request itself), go (the engine   *)
(*          said: send it), body (sent), queued, running, reading, and then *)
(*          what comes back: ok, busy (the engine is stopping), other (of   *)
(*          another build), closed (it ended before the request was sent),  *)
(*          cut (it ended after that, and no answer came)                   *)
(*   saw    what a read found                                               *)
(* A client's fields.                                                       *)
(*   pc     idle, lock (it looks at the lock), file (it reads engine.json), *)
(*          answer (it waits for one), release (it waits for the lock to be *)
(*          free, after a stop), done                                       *)
(*   n      which of its requests it makes                                  *)
(*   goal   write, read, stop                                               *)
(*   held   whether it found the lock taken                                 *)
(*   to     the engine it last sent a stop to                               *)
(*   began  the engine it started last, or 0                                *)
(*   build  the build it runs                                               *)
(*   out    how its first request ended: ok, none (nothing to stop), stale  *)
(*          (its package changed), lost, late (it gave up after it sent the *)
(*          request itself), unsent (it gave up before)                     *)
(*   saw    what it read after a lost write, or Unread                      *)

vars == <<lock, file, disk, eng, conn, client, landed, known, left, kills, idles>>

None == <<"none", 0>>
Unread == 9
NoJob == [who |-> None, landed |-> FALSE]
NoEngine == [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> NoJob]
NoConn == [to |-> 0, what |-> "none", at |-> "none", saw |-> 0]
TwoInstalls == Broken = "two installs"
Package(c) == IF ~TwoInstalls THEN disk ELSE IF c \in Writers THEN 1 ELSE 2   \* the build of c's package on disk
Goal(c) == IF c \in Writers THEN "write" ELSE IF c \in Readers THEN "read" ELSE "stop"

Alive == {"holds", "serves", "drained", "cleaned"}
Unanswered == {"go", "body", "queued", "running", "reading"}   \* what the engine owes an answer
Replies == {"ok", "busy", "other"}

Init ==
  /\ lock = 0 /\ file = 0 /\ disk = 1
  /\ eng = [e \in Engines |-> NoEngine]
  /\ conn = [r \in Requests |-> NoConn]
  /\ client = [c \in Clients |-> [pc |-> "idle", n |-> 1, goal |-> Goal(c), held |-> FALSE, to |-> 0, began |-> 0,
                                  build |-> 1, out |-> "", saw |-> Unread]]
  /\ landed = [c \in Writers |-> 0] /\ known = [c \in Writers |-> 0] /\ left = {}
  /\ kills = 0 /\ idles = 0

Owed(e) == {r \in Requests : conn[r].to = e /\ conn[r].at \in Unanswered}
Req(c) == <<c, client[c].n>>

---------------------------------------------------------------------------
(* THE ENGINE'S LIFE.                                                       *)

(* Of two engines that start at once, one gets the lock. The other ends.    *)
Boot(e) ==
  /\ eng[e].at = "boot"
  /\ IF lock = 0 \/ Broken = "no lock"
     THEN lock' = e /\ eng' = [eng EXCEPT ![e].at = "holds"]
     ELSE lock' = lock /\ eng' = [eng EXCEPT ![e] = NoEngine]
  /\ UNCHANGED <<file, disk, conn, client, landed, known, left, kills, idles>>

Serve(e) ==   \* it listens, then writes engine.json
  /\ eng[e].at = "holds" /\ file' = e /\ eng' = [eng EXCEPT ![e].at = "serves"]
  /\ UNCHANGED <<lock, disk, conn, client, landed, known, left, kills, idles>>

(* Nobody waits for an answer, and nobody asked for a while.                *)
Idle(e) ==
  /\ idles < MaxIdles /\ eng[e].at = "serves" /\ eng[e].stop = "no" /\ Owed(e) = {}
  /\ idles' = idles + 1
  /\ eng' = [eng EXCEPT ![e].stop = "asked", ![e].queue = Append(@, Own)]
  /\ UNCHANGED <<lock, file, disk, conn, client, landed, known, left, kills>>

(* The next thing in the queue. A stop closes the queue: what waits behind  *)
(* it is told that the engine is stopping, and was not done.                *)
IsStop(r) == r = Own \/ (r \in Requests /\ conn[r].what = "stop")
Take(e) ==
  /\ eng[e].at = "serves" /\ eng[e].stop # "taken" /\ eng[e].job = NoJob /\ eng[e].queue # <<>>
  /\ LET next == Head(eng[e].queue)
         rest == Tail(eng[e].queue)
         behind == {rest[i] : i \in 1..Len(rest)}
     IN IF IsStop(next)
        THEN /\ eng' = [eng EXCEPT ![e].stop = "taken", ![e].queue = <<>>]
             /\ conn' = [r \in Requests |->
                           IF r = next THEN [conn[r] EXCEPT !.at = "ok"]
                           ELSE IF r \in behind
                           THEN [conn[r] EXCEPT !.at = IF Broken = "the queue is dropped" THEN "cut" ELSE "busy"]
                           ELSE conn[r]]
        ELSE /\ eng' = [eng EXCEPT ![e].queue = rest, ![e].job = [who |-> next, landed |-> FALSE]]
             /\ conn' = [conn EXCEPT ![next].at = "running"]
  /\ UNCHANGED <<lock, file, disk, client, landed, known, left, kills, idles>>

(* A write has two moments: it lands at the remote, and the engine reads it *)
(* back and answers.                                                        *)
Land(e) ==
  /\ eng[e].at \in Alive /\ eng[e].job # NoJob /\ ~eng[e].job.landed
  /\ landed' = [landed EXCEPT ![eng[e].job.who[1]] = @ + 1]
  /\ eng' = [eng EXCEPT ![e].job.landed = TRUE]
  /\ UNCHANGED <<lock, file, disk, conn, client, known, left, kills, idles>>
Finish(e) ==
  /\ eng[e].at \in Alive /\ eng[e].job # NoJob
  /\ eng[e].job.landed \/ Broken = "answers before it lands"
  /\ known' = [known EXCEPT ![eng[e].job.who[1]] = landed[eng[e].job.who[1]]]
  /\ conn' = [conn EXCEPT ![eng[e].job.who].at = "ok"]
  /\ eng' = [eng EXCEPT ![e].job = NoJob]
  /\ UNCHANGED <<lock, file, disk, client, landed, left, kills, idles>>

(* The stop waits for every answer that is owed.                            *)
Drain(e) ==
  /\ eng[e].at = "serves" /\ eng[e].stop = "taken"
  /\ Owed(e) = {} \/ Broken = "ends before its answers"
  /\ eng' = [eng EXCEPT ![e].at = "drained"]
  /\ UNCHANGED <<lock, file, disk, conn, client, landed, known, left, kills, idles>>

(* It closes its door, removes the file if the file is its own, and then    *)
(* frees the lock. A connection that it never answered is closed.           *)
Shut(e) == [r \in Requests |-> IF conn[r].to # e THEN conn[r]
                               ELSE IF conn[r].at \in {"head", "go"} THEN [conn[r] EXCEPT !.at = "closed"]
                               ELSE IF conn[r].at \in Unanswered THEN [conn[r] EXCEPT !.at = "cut"]
                               ELSE conn[r]]
LockFirst == Broken = "the lock before the file"
Clean(e) ==
  /\ eng[e].at = "drained" /\ conn' = Shut(e) /\ eng' = [eng EXCEPT ![e].at = "cleaned"]
  /\ IF LockFirst THEN lock' = 0 /\ file' = file
     ELSE lock' = lock /\ file' = IF file = e THEN 0 ELSE file
  /\ UNCHANGED <<disk, client, landed, known, left, kills, idles>>
Release(e) ==
  /\ eng[e].at = "cleaned"
  /\ IF LockFirst THEN file' = 0 /\ lock' = lock ELSE lock' = 0 /\ file' = file
  /\ eng' = [eng EXCEPT ![e] = NoEngine]
  /\ UNCHANGED <<disk, conn, client, landed, known, left, kills, idles>>

(* An engine is killed. The system frees the lock, and engine.json stays.   *)
(* An answer that was being written comes whole or not (cut).               *)
Kill(e, cut) ==
  /\ kills < MaxKills /\ eng[e].at \in Alive /\ kills' = kills + 1
  /\ lock' = IF lock = e THEN 0 ELSE lock
  /\ conn' = [r \in Requests |-> IF cut /\ conn[r].to = e /\ conn[r].at \in Replies
                                 THEN [conn[r] EXCEPT !.at = "cut"] ELSE Shut(e)[r]]
  /\ left' = IF Broken = "git outlives its engine" /\ eng[e].job # NoJob /\ ~eng[e].job.landed
             THEN left \cup {eng[e].job.who[1]} ELSE left
  /\ eng' = [eng EXCEPT ![e] = NoEngine]
  /\ UNCHANGED <<file, disk, client, landed, known, idles>>

LandLate(c) ==   \* only for broken-git-outlives.cfg: the push of a dead engine lands
  /\ c \in left /\ left' = left \ {c} /\ landed' = [landed EXCEPT ![c] = @ + 1]
  /\ UNCHANGED <<lock, file, disk, eng, conn, client, known, kills, idles>>

Upgrade ==
  /\ disk <= MaxUpgrades /\ disk' = disk + 1
  /\ UNCHANGED <<lock, file, eng, conn, client, landed, known, left, kills, idles>>

---------------------------------------------------------------------------
(* THE ENGINE ANSWERS. A write and a read come in two steps: first who asks *)
(* and from which build, and the request itself only after the engine's     *)
(* go-ahead. A stop comes in one. An engine that is drained gives no        *)
(* go-ahead: it closes the connection (Clean).                              *)

Judge(r) ==
  LET e == conn[r].to
      e_build == eng[e].build
      other == Broken # "builds not compared" /\ client[r[1]].build # e_build
      outdated == Broken # "an old engine serves on" /\ ~TwoInstalls /\ disk # e_build
      asked == \E i \in 1..Len(eng[e].queue) : eng[e].queue[i] = Own
  IN
  /\ conn[r].at = "head" /\ eng[e].at = "serves"
  /\ IF conn[r].what = "stop"
     THEN IF eng[e].stop = "no"
          THEN /\ conn' = [conn EXCEPT ![r].at = "queued"] /\ eng' = [eng EXCEPT ![e].queue = Append(@, r)]
          ELSE /\ conn' = [conn EXCEPT ![r].at = "busy"] /\ eng' = eng
     ELSE IF other \/ outdated
          THEN /\ conn' = [conn EXCEPT ![r].at = "other"]
               /\ eng' = IF outdated /\ eng[e].stop = "no" /\ ~asked /\ Broken # "an old engine only refuses"
                         THEN [eng EXCEPT ![e].queue = Append(@, Own)] ELSE eng
          ELSE /\ conn' = [conn EXCEPT ![r].at = IF eng[e].stop = "no" THEN "go" ELSE "busy"] /\ eng' = eng
  /\ UNCHANGED <<lock, file, disk, client, landed, known, left, kills, idles>>

Accept(r) ==
  LET e == conn[r].to IN
  /\ conn[r].at = "body" /\ eng[e].at = "serves"
  /\ IF eng[e].stop # "no" THEN conn' = [conn EXCEPT ![r].at = "busy"] /\ eng' = eng
     ELSE IF conn[r].what = "read" THEN conn' = [conn EXCEPT ![r].at = "reading"] /\ eng' = eng
     ELSE conn' = [conn EXCEPT ![r].at = "queued"] /\ eng' = [eng EXCEPT ![e].queue = Append(@, r)]
  /\ UNCHANGED <<lock, file, disk, client, landed, known, left, kills, idles>>

(* A read does not wait in the queue. After a lost write it asks the remote *)
(* first. "The clone's copy is read" takes that away.                       *)
Read(r) ==
  /\ conn[r].at = "reading"
  /\ conn' = [conn EXCEPT ![r].at = "ok",
                ![r].saw = IF r[1] \notin Writers THEN 0
                           ELSE IF Broken = "the clone's copy is read" THEN known[r[1]] ELSE landed[r[1]]]
  /\ UNCHANGED <<lock, file, disk, eng, client, landed, known, left, kills, idles>>

---------------------------------------------------------------------------
(* THE CLIENT.                                                              *)

Same == UNCHANGED <<lock, file, disk, landed, known, left, kills, idles>>
Asks(c) == client[c].pc \notin {"idle", "done"}

Ask(c) ==   \* the command starts, from the package on disk
  /\ client[c].pc = "idle" /\ client' = [client EXCEPT ![c].pc = "lock", ![c].build = Package(c)]
  /\ Same /\ UNCHANGED <<eng, conn>>

LookLock(c) ==
  /\ client[c].pc = "lock" /\ client' = [client EXCEPT ![c].pc = "file", ![c].held = (lock # 0)]
  /\ Same /\ UNCHANGED <<eng, conn>>

(* Its first request ends in one of the ways of out. A second one is a stop *)
(* and then a read, or a read alone (Follow).                               *)
Done(c, how) ==
  client' = [client EXCEPT ![c] =
    IF @.n = 1 THEN [@ EXCEPT !.pc = "done", !.out = how]
    ELSE IF @.goal = "stop" /\ how # "stale" THEN [@ EXCEPT !.pc = "lock", !.goal = "read"]
    ELSE [@ EXCEPT !.pc = "done"]]
Again(c) == client' = [client EXCEPT ![c].pc = "lock", ![c].to = 0]

(* A client whose own package is no longer the one on disk starts and stops *)
(* no engine: any engine it could start would be of another build.          *)
Stale(c) == client[c].build # Package(c) /\ Broken # "a stale client goes on"

(* The number of a dead engine is used again once nothing names it.         *)
Free == {e \in Engines : /\ eng[e].at = "gone" /\ file # e
                         /\ \A c \in Clients : client[c].to # e
                         /\ \A q \in Requests : conn[q].to # e}
Send(c, what, e) == conn' = [conn EXCEPT ![Req(c)] = [NoConn EXCEPT !.to = e, !.what = what,
                      !.at = IF what # "stop" /\ Broken = "no go-ahead" THEN "body" ELSE "head"]]
Listens(e) == eng[e].at \in {"serves", "drained"}

NobodyThere(c) ==   \* it found the lock free
  /\ client[c].pc = "file" /\ ~client[c].held
  /\ IF client[c].goal = "stop"
     THEN (IF lock = 0 THEN Done(c, "none") ELSE Again(c)) /\ eng' = eng
     ELSE IF Stale(c) /\ Broken # "a stale client starts one" THEN Done(c, "stale") /\ eng' = eng
     ELSE IF client[c].began # 0 /\ eng[client[c].began].at = "boot" THEN Again(c) /\ eng' = eng
     ELSE /\ Free # {}
          /\ LET e == CHOOSE e \in Free : \A f \in Free : e <= f IN
             /\ eng' = [eng EXCEPT ![e] = [NoEngine EXCEPT !.at = "boot", !.build = Package(c)]]
             /\ client' = [client EXCEPT ![c].pc = "lock", ![c].began = e, ![c].to = 0]
  /\ Same /\ UNCHANGED conn

SomebodyThere(c) ==   \* it found the lock taken
  LET other == file # 0 /\ client[c].goal # "stop" /\ eng[file].at # "gone" /\ eng[file].build # client[c].build
                 /\ Broken # "builds not compared"
      what == IF other THEN "stop" ELSE client[c].goal
  IN
  /\ client[c].pc = "file" /\ client[c].held
  /\ IF file = 0
     THEN (IF what = "stop" /\ Broken = "no file, no engine" THEN Done(c, "none") ELSE Again(c)) /\ conn' = conn
     ELSE IF ~Listens(file) THEN Again(c) /\ conn' = conn          \* the connection is refused
     ELSE IF other /\ Stale(c) THEN Done(c, "stale") /\ conn' = conn
     ELSE /\ Send(c, what, file)
          /\ client' = [client EXCEPT ![c].pc = "answer", ![c].to = IF what = "stop" THEN file ELSE @]
  /\ Same /\ UNCHANGED eng

SendBody(c) ==   \* after the go-ahead
  /\ client[c].pc = "answer" /\ conn[Req(c)].at = "go"
  /\ conn' = [conn EXCEPT ![Req(c)].at = "body"] /\ Same /\ UNCHANGED <<eng, client>>

(* A write that was sent and has no answer may have been done: it is not    *)
(* sent again. All else is.                                                 *)
Hear(c) ==
  LET k == conn[Req(c)] IN
  /\ client[c].pc = "answer" /\ k.at \in Replies \cup {"closed", "cut"}
  /\ IF k.what = "stop"                                    \* whatever came back, the stop was sent
     THEN /\ conn' = [conn EXCEPT ![Req(c)] = NoConn]
          /\ IF Broken = "a stop does not wait" /\ client[c].goal = "stop" THEN Done(c, "ok")
             ELSE client' = [client EXCEPT ![c].pc = "release"]
     ELSE IF k.at = "other" /\ ~Stale(c) /\ Listens(k.to)   \* it stops that engine, to start its own
     THEN Send(c, "stop", k.to) /\ client' = [client EXCEPT ![c].to = k.to]
     ELSE /\ conn' = [conn EXCEPT ![Req(c)] = NoConn]
          /\ CASE k.at = "ok" /\ client[c].n = 2 -> client' = [client EXCEPT ![c].pc = "done", ![c].saw = k.saw]
               [] k.at = "ok" /\ client[c].n = 1 -> Done(c, "ok")
               [] k.at = "other" /\ Stale(c)    -> Done(c, "stale")
               [] k.at = "cut" /\ k.what = "write" /\ Broken # "a lost write is sent again" -> Done(c, "lost")
               [] OTHER                         -> Again(c)
  /\ Same /\ UNCHANGED eng

(* After a stop: until the lock is free, or until engine.json names another *)
(* engine. That one never got the stop, so it is asked in its turn.         *)
FoundFree(c) ==
  /\ client[c].pc = "release" /\ lock = 0
  /\ IF client[c].goal = "stop" THEN Done(c, "ok") ELSE Again(c)
  /\ Same /\ UNCHANGED <<eng, conn>>
FoundAnother(c) ==
  /\ client[c].pc = "release" /\ lock # 0 /\ file \notin {0, client[c].to}
  /\ Broken # "a stop waits for any lock"
  /\ Again(c) /\ Same /\ UNCHANGED <<eng, conn>>

(* The client's wait has a bound (ADR-3.3.4). The engine goes on with what  *)
(* it has. If the request itself was not sent yet, it never will be, and    *)
(* the client says that it was not served.                                  *)
GiveUp(c) ==
  /\ MayGiveUp /\ client[c].pc = "answer"
  /\ conn[Req(c)].what = "write" /\ conn[Req(c)].at \in Unanswered \cup {"head"}
  /\ IF conn[Req(c)].at \in {"head", "go"}
     THEN /\ conn' = [conn EXCEPT ![Req(c)] = IF Broken = "an unsent write is served" THEN [@ EXCEPT !.at = "body"]
                                                                                    ELSE NoConn]
          /\ Done(c, "unsent")
     ELSE conn' = conn /\ Done(c, "late")
  /\ Same /\ UNCHANGED eng

(* The person does what the refusal says. After "lost": read the state.     *)
(* After "late": stop the engine, and then read the state.                  *)
Follow(c) ==
  /\ c \in Writers /\ client[c].pc = "done" /\ client[c].n = 1 /\ client[c].out \in {"lost", "late"}
  /\ client' = [client EXCEPT ![c].pc = "lock", ![c].n = 2, ![c].build = Package(c), ![c].began = 0, ![c].to = 0,
                  ![c].goal = IF client[c].out = "late" /\ Broken # "read without a stop" THEN "stop" ELSE "read"]
  /\ Same /\ UNCHANGED <<eng, conn>>

---------------------------------------------------------------------------
(* ALL THE STEPS TOGETHER.                                                  *)

Engine(e) == Boot(e) \/ Serve(e) \/ Take(e) \/ Land(e) \/ Finish(e) \/ Drain(e) \/ Clean(e) \/ Release(e)
Reply(r) == Judge(r) \/ Accept(r) \/ Read(r)
Client(c) == LookLock(c) \/ NobodyThere(c) \/ SomebodyThere(c) \/ SendBody(c) \/ Hear(c)
             \/ FoundFree(c) \/ FoundAnother(c)
Next == \/ \E e \in Engines : Engine(e) \/ Idle(e) \/ \E cut \in BOOLEAN : Kill(e, cut)
        \/ \E r \in Requests : Reply(r)
        \/ \E c \in Clients : Ask(c) \/ Client(c) \/ GiveUp(c) \/ Follow(c)
        \/ \E c \in Writers : LandLate(c)
        \/ Upgrade

Spec == Init /\ [][Next]_vars /\ (\A e \in Engines : WF_vars(Engine(e)))
             /\ (\A r \in Requests : WF_vars(Reply(r)))
             /\ (\A c \in Clients : /\ WF_vars(Client(c))
                                    /\ SF_vars(FoundFree(c)) /\ SF_vars(lock = 0 /\ Hear(c)))

---------------------------------------------------------------------------
(* THE PROMISES of the first page, as TLC checks them.                      *)

OneEngine == \A e \in Engines : eng[e].at \in {"holds", "serves", "drained"} \/ eng[e].job # NoJob => lock = e

Once == \A c \in Writers : landed[c] <= 1

Told == \A c \in Writers : /\ client[c].out = "ok" => landed[c] >= 1
                           /\ client[c].out \in {"stale", "unsent"} => landed[c] = 0

NoLoss == \A c \in Writers : client[c].out # "lost"

Settled == \A c \in Writers : client[c].saw # Unread => client[c].saw = landed[c]

Stopped == \A c \in Stoppers : client[c].out = "ok" => eng[client[c].to].at = "gone"

NoneRan == [][\A c \in Stoppers : client[c].out # "none" /\ client'[c].out = "none" => lock = 0]_vars

Found == \A e \in Engines : eng[e].at = "serves" => file = e

SameBuild == \A r \in Requests : conn[r].at \in Unanswered /\ conn[r].what # "stop" /\ client[r[1]].n = r[2]
               => eng[conn[r].to].build = client[r[1]].build

Current == [][\A r \in Requests : conn[r].at = "head" /\ conn'[r].at = "go" => eng[conn[r].to].build = disk]_vars

Retires == [][\A r \in Requests :
  conn[r].at = "head" /\ conn'[r].at = "other" /\ eng[conn[r].to].build # disk
    => LET e == eng'[conn[r].to] IN e.stop # "no" \/ \E i \in 1..Len(e.queue) : e.queue[i] = Own]_vars

StaleIdle == [][\A c \in Clients :
  client[c].build # Package(c) /\ client'[c] # client[c]
    => /\ \A e \in Engines : ~(eng[e].at = "gone" /\ eng'[e].at = "boot")
       /\ client[c].goal # "stop" => ~(conn[Req(c)].what # "stop" /\ conn'[Req(c)].what = "stop")]_vars

(* Not a promise: the bound MaxEngines never stops a client from starting   *)
(* an engine.                                                               *)
Room == \A c \in Clients : client[c].pc = "file" /\ ~client[c].held /\ client[c].goal # "stop" => Free # {}

Ends == \A c \in Clients : Asks(c) ~> ~Asks(c)

(* Two clients that ask the same differ by their name alone. So the largest *)
(* runs try only one of two orders that are the same once the names are     *)
(* exchanged.                                                               *)
Alike == Permutations(Writers) \cup Permutations(Readers)
===========================================================================
