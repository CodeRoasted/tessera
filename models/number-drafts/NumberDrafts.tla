--------------------------- MODULE NumberDrafts ---------------------------
(* WHICH DOCUMENT IS A NUMBER FOR?                                          *)
(*                                                                          *)
(* ../number-grants checks that two clones never win one number. That is    *)
(* not enough. A clone must also know which document a number was given to: *)
(* a draft that another clone validated has its number already, and a       *)
(* second document that looks like it has none. ADR-2.2 and ADR-34.2.9 tell *)
(* two documents apart by what they state: a Provisional id, a title, and   *)
(* the place where they stand.                                              *)
(*                                                                          *)
(* This file describes that as a small machine, and TLC looks for an order  *)
(* of steps that breaks a promise.                                          *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - OneDocument. A number means one document. What a clone reads it as      *)
(*   counts, not only what the Ledger holds.                                *)
(* - OneNumber. A document gets one number, whichever clone validates it.    *)
(* - OnePlace. Two entries never hold one place: a path, a row's key in its *)
(*   file, or a declared name.                                              *)
(* - RightCite. A Citation that Tessera rewrites names the document that    *)
(*   its writer meant.                                                      *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED, and the record that states it.                *)
(* - A grant lands on the Ledger it was computed on, or is computed again:  *)
(*   ../number-grants, and ADR-2.2 (Never twice).                           *)
(* - A clone can print a Provisional id that another one printed: a clone   *)
(*   put back from a backup, machines started from one image. ADR-2.4. Here *)
(*   any two documents may share an id.                                     *)
(* - A place is the key made of the title: ADR-2.2 (A place holds one       *)
(*   Entry). Two titles can give one key. A path and a name are the same    *)
(*   case with one title for one key. Where Keyed is FALSE the file's name  *)
(*   holds the number, so that no two documents have one place.             *)
(* - A document's text goes through states, one after the other, and a       *)
(*   branch holds one of them. Two branches that edit one draft in two ways *)
(*   are not tried.                                                         *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK. The code. How git merges two files of one path.  *)
(* An Entry moved after its grant. Aliases of a name. Anything larger than  *)
(* the limits of the .cfg files.                                            *)
(*                                                                          *)
(* HOW TO RUN IT, and what each kind of .cfg file means: ../README.md.      *)
(* HOW TO READ THE REST. The last block of the first page of                *)
(* ../kept-answer/KeptAnswer.tla explains the signs.                        *)
EXTENDS Naturals, FiniteSets, Sequences, TLC

CONSTANTS Clones,
          Docs,         \* the documents, as their writers know them
          Ids,          \* the Provisional ids that may be printed
          Titles,       \* some of "cache", "cache,", "shard" and "queue". The first two give one key
          Keyed,        \* whether a place comes from the title
          MaxStates,    \* states of one document's text
          MaxEndings,   \* entries retired, removed or released
          Limits,       \* what may happen, though it breaks a promise, see below
          Broken        \* "none", or the one rule taken away

(* The first five are limits that ADR-2 states. No record states the last   *)
(* two: see ../README.md.                                                   *)
ASSUME Limits \subseteq {"one id and one title", "a branch lacks the state that was validated",
                         "a path is read as its Entry", "a relink is given to another document",
                         "one title in the clone that gave the number",
                         "a title the Ledger does not state", "a cited draft is not validated"}

VARIABLES
  doc,     \* each document: id, its Provisional id or None; states, its titles in order
  has,     \* has[c][d]: the last state of d that the branch of c holds, 0 for none
  ledger,  \* the Ledger: rows, and map, the pairs <<id, number>>
  act,     \* what each clone does: the document, and the Ledger it read
  means,   \* pairs <<number, document>>: a clone reported it, or reads the number so
  cited,   \* pairs <<number, document>>: a Citation rewritten to the number, and what its writer meant
  ended    \* endings so far
vars == <<doc, has, ledger, act, means, cited, ended>>

None == "none"
Idle == [d |-> None, led |-> [rows |-> {}, map |-> {}]]
Key(t) == IF t = "cache," THEN "cache" ELSE t

(* A row: n, the number; title, the one its Ledger commit states; place;    *)
(* by, the clone that gave it; state. "for" is the document it was given    *)
(* to, which no rule reads.                                                 *)
Row(n) == CHOOSE r \in ledger.rows : r.n = n

Range(s) == {s[i] : i \in 1..Len(s)}
Now(c, d) == doc[d].states[has[c][d]]
Past(c, d) == {doc[d].states[i] : i \in 1..has[c][d]}

(* Two documents that share an id never share a title, at any moment, or,   *)
(* where a place comes from the title, a key.                               *)
Same(t, u) == t = u \/ (Keyed /\ Key(t) = Key(u))
Apart(ds) == \A d, e \in Docs : d # e /\ ds[d].id = ds[e].id /\ ds[d].id # None =>
                                  ~\E t \in Range(ds[d].states), u \in Range(ds[e].states) : Same(t, u)
MayShare(ds) == "one id and one title" \in Limits \/ Apart(ds)

Init ==
  /\ doc \in [Docs -> [id : Ids \cup {None}, states : {<<t>> : t \in Titles}]] /\ MayShare(doc)
  /\ has \in [Clones -> [Docs -> {0, 1}]] /\ \A d \in Docs : \E c \in Clones : has[c][d] = 1
  /\ ledger = [rows |-> {}, map |-> {}]
  /\ act = [c \in Clones |-> Idle]
  /\ means = {} /\ cited = {} /\ ended = 0

---------------------------------------------------------------------------
(* THE BRANCHES.                                                            *)

(* A commit gives the document another title, and so, where Keyed, another  *)
(* place, its draft line edited with it.                                    *)
Retitle(c, d) ==
  /\ act[c].d = None /\ has[c][d] = Len(doc[d].states) /\ Len(doc[d].states) < MaxStates
  /\ ~\E m \in means : m[2] = d /\ Row(m[1]).by = c                 \* in this clone it is no draft any more
  /\ \E t \in Titles \ {Now(c, d)} : doc' = [doc EXCEPT ![d].states = Append(@, t)]
  /\ MayShare(doc')
  /\ has' = [has EXCEPT ![c][d] = @ + 1]
  /\ UNCHANGED <<ledger, act, means, cited, ended>>

Merge(c, d) ==
  /\ act[c].d = None /\ \E b \in Clones : has[b][d] > has[c][d] /\ has' = [has EXCEPT ![c][d] = has[b][d]]
  /\ UNCHANGED <<doc, ledger, act, means, cited, ended>>

---------------------------------------------------------------------------
(* A GRANT, for a draft (a document with an id) or at once (with none).     *)

(* The map's lines that are this draft's: the title of the number's grant,  *)
(* or its place, is the draft's, now or in an earlier state.                *)
Titled(c, d) ==
  Past(c, d) \cup (IF Broken = "a merged document's past is the draft's"
                   THEN UNION {Past(c, e) : e \in {x \in Docs : has[c][x] > 0 /\ doc[x].id = doc[d].id}} ELSE {})
Lines(id) == {m[2] : m \in {x \in ledger.map : x[1] = id}}
Its(c, d) ==
  {n \in Lines(doc[d].id) :
     \/ Broken = "the map is read by the id alone"
     \/ Row(n).title = "unread"                         \* a title that no reachable commit states: the draft's
     \/ \E t \in IF Broken = "the draft's earlier states are not read" THEN {Now(c, d)} ELSE Titled(c, d) :
          Same(t, Row(n).title)}

(* A draft that stood at a place, and moved away from it, is not the Entry  *)
(* that another act gave the place.                                         *)
Followed(c, d) ==
  IF Keyed /\ Broken = "a moved draft is read as the Entry of its old place"
  THEN {r.n : r \in {x \in ledger.rows : x.place \in {Key(t) : t \in Past(c, d) \ {Now(c, d)}}}} ELSE {}

PlaceOf(t, n) == IF Keyed THEN Key(t) ELSE n
Holds(r) == r.state # "released" /\ ~(Broken = "a retired Entry frees its place" /\ r.state = "retired")
Held(t, led) ==
  Keyed /\ \E r \in led.rows : /\ Holds(r)
                      /\ IF Broken = "titles are compared, not places" THEN r.title = t ELSE r.place = Key(t)

Known(d) == \E m \in means : m[2] = d
Sees(c, d) == \/ "a branch lacks the state that was validated" \in Limits
              \/ \A n \in Lines(doc[d].id) : Row(n).for = d => \E t \in Past(c, d) : Same(t, Row(n).title)

(* The clone reads the Ledger, and finds what it would refuse.              *)
Read(c, d) ==
  /\ act[c].d = None /\ has[c][d] > 0 /\ Sees(c, d)
  /\ doc[d].id = None => ~Known(d)
  /\ IF doc[d].id # None /\ Its(c, d) \cup Followed(c, d) # {}
     THEN /\ \E n \in Its(c, d) \cup Followed(c, d) : means' = means \cup {<<n, d>>}
          /\ act' = act
     ELSE /\ ~Held(Now(c, d), ledger)
          /\ act' = [act EXCEPT ![c] = [d |-> d, led |-> ledger]] /\ means' = means
  /\ UNCHANGED <<doc, has, ledger, cited, ended>>

(* Its push lands on the Ledger it read. Where another act came between, it *)
(* reads the new one, and everything it refuses is looked for again.        *)
Write(c) ==
  LET d == act[c].d
      n == Cardinality(ledger.rows) + 1
      t == Now(c, d)
      s == IF "a title the Ledger does not state" \in Limits THEN {t, "unread"} ELSE {t}
  IN
  /\ act[c].d # None
  /\ act' = [act EXCEPT ![c] = Idle]
  /\ IF act[c].led = ledger \/ Broken = "the places are read at the first attempt alone"
     THEN /\ \E said \in s : ledger' = [
               rows |-> ledger.rows \cup {[n |-> n, title |-> said, place |-> PlaceOf(t, n), by |-> c,
                                           state |-> "active", for |-> d]},
               map |-> IF doc[d].id = None THEN ledger.map ELSE ledger.map \cup {<<doc[d].id, n>>}]
          /\ means' = means \cup {<<n, d>>}
     ELSE UNCHANGED <<ledger, means>>
  /\ UNCHANGED <<doc, has, cited, ended>>

(* An Entry is retired, or its row is removed: it keeps its place. A reset  *)
(* releases it: its place is free, and its number is given to nobody.       *)
End(r, state) ==
  /\ ended < MaxEndings /\ ended' = ended + 1 /\ r.state = "active"
  /\ ledger' = [ledger EXCEPT !.rows = (@ \ {r}) \cup {[r EXCEPT !.state = state]}]
  /\ UNCHANGED <<doc, has, act, means, cited>>

---------------------------------------------------------------------------
(* WHAT ELSE GIVES A NUMBER A MEANING.                                      *)

(* A Citation of a Provisional id, in a tree that states no draft of that   *)
(* id, of a document that no number reached there. With one line in the map *)
(* it is rewritten. With two, a person chooses.                             *)
Rewrite(c, d) ==
  LET n == Lines(doc[d].id) IN
  /\ doc[d].id # None /\ n # {}
  /\ \A e \in Docs : has[c][e] > 0 => doc[e].id # doc[d].id \/ Known(e)
  /\ Cardinality(n) = 1 \/ Broken = "a Citation of two numbers is rewritten to the first"
  /\ Known(d) \/ "a cited draft is not validated" \in Limits
  /\ cited' = cited \cup {<<CHOOSE x \in n : \A y \in n : x <= y, d>>}
  /\ UNCHANGED <<doc, has, ledger, act, means, ended>>

(* A file with no draft line stands where another document is an Entry. Its *)
(* adoption is refused, and on its branch it is read as that Entry.         *)
ReadAsEntry(c, d) ==
  /\ "a path is read as its Entry" \in Limits /\ Keyed /\ doc[d].id = None /\ has[c][d] > 0
  /\ \E r \in ledger.rows : Holds(r) /\ r.place = Key(Now(c, d)) /\ means' = means \cup {<<r.n, d>>}
  /\ UNCHANGED <<doc, has, ledger, act, cited, ended>>

(* A file numbered by hand states the number of an Entry whose document its *)
(* clone does not hold. The relink is printed alone where the clone gave    *)
(* that number, under that title. Elsewhere a person answers.               *)
Alone(c, d, r) == \/ r.by = c /\ r.title = Now(c, d)
                  \/ Broken = "the relink is printed alone for any file"
Relink(c, d) ==
  /\ doc[d].id = None /\ has[c][d] > 0 /\ ~Known(d)
  /\ \E r \in ledger.rows :
       /\ has[c][r.for] = 0 \/ r.by = c                   \* not in this clone, or on another of its branches
       /\ \/ Alone(c, d, r) /\ (r.title = Now(c, d) => "one title in the clone that gave the number" \in Limits)
          \/ "a relink is given to another document" \in Limits
       /\ means' = means \cup {<<r.n, d>>}
  /\ UNCHANGED <<doc, has, ledger, act, cited, ended>>

---------------------------------------------------------------------------
Next == \/ \E c \in Clones, d \in Docs : \/ Retitle(c, d) \/ Merge(c, d) \/ Read(c, d)
                                         \/ Rewrite(c, d) \/ ReadAsEntry(c, d) \/ Relink(c, d)
        \/ \E c \in Clones : Write(c)
        \/ \E r \in ledger.rows, s \in {"retired", "released"} : End(r, s)
Spec == Init /\ [][Next]_vars

OneDocument == \A m, k \in means : m[1] = k[1] => m[2] = k[2]
OneNumber == \A m, k \in means : m[2] = k[2] => m[1] = k[1]
OnePlace == \A r, q \in ledger.rows : r # q /\ r.state # "released" /\ q.state # "released" => r.place # q.place
RightCite == \A x \in cited : \A r \in ledger.rows : r.n = x[1] => r.for = x[2]

(* Not promises: each must be violated, or the runs above prove nothing.    *)
NeverTwoLines == \A id \in Ids : Cardinality(Lines(id)) < 2
NeverKept == ~\E d \in Docs, r \in ledger.rows : \E c \in Clones :
                 /\ <<r.n, d>> \in means /\ r.by # c /\ has[c][d] = 2 /\ Len(doc[d].states) = 2 /\ r.title # Now(c, d)

Alike == Permutations(Clones) \cup Permutations(Docs)
===========================================================================
