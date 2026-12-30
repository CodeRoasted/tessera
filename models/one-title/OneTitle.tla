------------------------------ MODULE OneTitle ----------------------------
(* ONE RULE FOR A CITATION OF A SECTION: IT MEANS A TITLE.                  *)
(*                                                                          *)
(* This is the machine of models/kept-meaning (branch                       *)
(* contract/kept-meaning), with its acts, widened, and with a second rule   *)
(* beside the first, so that one machine judges both:                       *)
(* - Rule "steps": that contract. The section is followed step by step.     *)
(* - Rule "title": a citation means a title. In one step of the page, where  *)
(*   the page holds the title once before and once after, the section is    *)
(*   where the title stands. Where it holds it several times, the section   *)
(*   is at its place if nothing in it changed and no other is the same.     *)
(*   Anything else is asked, a new title too. No page to read: asked,       *)
(*   unless each file there is another document's.                          *)
(*                                                                          *)
(* WHAT IS WIDER THAN KeptMeaning.                                          *)
(* - Twins: a section can come with the title of the one that is cited,     *)
(*   its own text or the same, as an ordinary edit. There it was a limit.   *)
(* - Others: the stranger's page is recorded as another document's.         *)
(* Here each line meant a section that stood, so "absent" is never right,   *)
(* and no state answers it. A line written before its page is not modelled. *)
(*                                                                          *)
(* THE ONE LIMIT OF RULE "title" (Exchanged): in one step, another section  *)
(* takes the title of the cited one, which has it no more, or its title and *)
(* text where the title stands twice. RUL-26: a citation means the title.   *)
(*                                                                          *)
(* The rest of the heading of KeptMeaning.tla holds here: what is taken for *)
(* granted, how to run it. The first line of each .cfg says what to expect. *)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
  Starts,     \* the pages a history can begin with, of two sections: "stubs" of one text, "own", each its text, "items", none
  Drafted,    \* TRUE: the page begins as a draft, with no number
  MaxActs,    \* how many acts
  MaxCommits, \* how many commits
  Unrecorded, \* TRUE: a page that no Ledger knows can be added
  Branches,   \* TRUE: there is a second branch
  Kinds,      \* which edits: "insert", "remove", "retitle", "reword", "head"
  Rule,       \* "steps" or "title"
  Twins,      \* TRUE: a section can come with the title of the cited one
  Others,     \* TRUE: the stranger's page is recorded as another document's
  Free,       \* the names a page can take
  Broken,     \* the rule taken out, "" for none
  Limits      \* the limits let in, each a stated one

VARIABLES
  commits,    \* the commits, in the order they were made
  heads,      \* the last commit of "main" and of "work"
  on,         \* the branch checked out
  tree,       \* the files as they are now, committed or not
  record,     \* what the Ledger recorded of the page: names, texts, page titles
  meant,      \* the section that the author of the line meant
  acts        \* how many acts were done; a commit, a switch and a merge are not counted

vars == <<commits, heads, on, tree, record, meant, acts>>

Nil   == [head |-> 0, secs |-> <<>>]   \* no page
None  == [id |-> 0, title |-> 0, text |-> 99]   \* no section
Draft == "draft"
Names == Free
Places == Names \cup {Draft}

(* A section: who it is, which no check can read, its title and its text. Text 0 is empty, text 1 is a stub's. *)
Sec(id, text) == [id |-> id, title |-> id, text |-> text]
New     == {Sec(3, 1), Sec(4, 14)}
Page(s) == [head |-> 1, secs |-> CASE s = "stubs" -> <<Sec(1, 1), Sec(2, 1)>>
                                   [] s = "own"   -> <<Sec(1, 11), Sec(2, 12)>>
                                   [] s = "items" -> <<Sec(1, 0), Sec(2, 0)>>]
Strange == [head |-> 9, secs |-> <<Sec(8, 18), Sec(9, 19)>>]

Tip  == heads[on]
Other == IF on = "main" THEN "work" ELSE "main"
Doc(t) == t.files[t.at]
Clean == tree = commits[Tip].tree
NoLine == [addr |-> 0, by |-> 0]
Range(s) == {s[i] : i \in 1..Len(s)}

Init ==
  \E s \in Starts :
    LET at == IF Drafted THEN Draft ELSE "a"
        t  == [files |-> [n \in Places |-> IF n = at THEN Page(s) ELSE Nil], at |-> at, relinks |-> {}, line |-> NoLine]
    IN /\ commits = <<[tree |-> t, first |-> 0, second |-> 0]>>
       /\ heads = [main |-> 1, work |-> 1] /\ on = "main" /\ tree = t
       /\ record = IF Drafted THEN [last |-> "", names |-> {}, docs |-> {}, heads |-> {}]
                   ELSE [last |-> "a", names |-> {"a"}, docs |-> {Page(s)}, heads |-> {1}]
       /\ meant = 0 /\ acts = 0

(* -------------------- the answer: what `tessr check` reads -------------------- *)

RECURSIVE Above(_)
Above(c) == IF c = 0 THEN {} ELSE {c} \cup Above(commits[c].first) \cup Above(commits[c].second)

RECURSIVE Chain(_)
Chain(c) == IF c = 0 THEN <<>> ELSE <<c>> \o Chain(commits[c].first)

Tree(c) == IF c = 0 THEN tree ELSE commits[c].tree

(* The page is followed over one step under its name, or moved with its text whole to a free name. *)
Linked(old, new) ==
  /\ old.at # Draft \/ new.at = Draft
  /\ \/ old.at = new.at
     \/ Doc(old) = Doc(new) /\ old.files[new.at] = Nil

(* The steps of the page, newest first: 0 is the tree, then the commits, down to the step where its history starts. *)
RECURSIVE Reach(_, _)
Reach(chain, i) == IF i = Len(chain) THEN i
                   ELSE IF Linked(Tree(chain[i + 1]), Tree(chain[i])) THEN Reach(chain, i + 1) ELSE i
Line    == <<0>> \o Chain(Tip)
Reached == SubSeq(Line, 1, Reach(Line, 1))

Whose(doc) == IF Others /\ doc.head = 9 THEN "another's"
              ELSE IF doc \in record.docs \/ doc.head \in record.heads THEN "ours" ELSE "unsaid"
Known == {Tree(c).at : c \in Range(Reached)} \cup record.names \cup tree.relinks
           \cup (IF Drafted THEN {Draft} ELSE {})

(* Which file of an old commit was the page: found, absent, or untold with the files it can be. *)
Stood(t) ==
  LET held   == {n \in Places : t.files[n] # Nil}
      ours   == {n \in held : Whose(t.files[n]) = "ours"}
      unsaid == {n \in held : Whose(t.files[n]) = "unsaid"}
      tried  == <<ours \cap Known, ours, unsaid \cap Known>>
      first  == {i \in 1..3 : tried[i] # {}}
      files  == IF first = {} THEN unsaid ELSE tried[CHOOSE i \in first : \A j \in first : i <= j]
  IN IF files = {} THEN [kind |-> "absent", files |-> {}]
     ELSE IF first # {} /\ Cardinality(files) = 1 THEN [kind |-> "found", files |-> files]
     ELSE [kind |-> "untold", files |-> files]

At(doc, k) == IF k \in 1..Len(doc.secs) THEN doc.secs[k] ELSE None

(* R1 to R3 over one step: the address of the section after it, 0 where the lineage breaks. *)
Follow(old, new, k) ==
  LET was    == old.secs[k]
      at     == At(new, k)
      Same(s) == s.title = was.title /\ s.text = was.text
      copies == {i \in 1..Len(new.secs) : Same(new.secs[i])}
      older  == {i \in 1..Len(old.secs) : Same(old.secs[i])}
      Times(doc, t) == Cardinality({i \in 1..Len(doc.secs) : doc.secs[i].title = t})
      went   == {i \in 1..Len(old.secs) : /\ old.secs[i].text = was.text
                                          /\ Times(new, old.secs[i].title) < Times(old, old.secs[i].title)}
      came   == {i \in 1..Len(new.secs) : /\ new.secs[i].text = was.text
                                          /\ Times(old, new.secs[i].title) < Times(new, new.secs[i].title)}
  IN IF at # None /\ Same(at) THEN k
     ELSE IF Cardinality(copies) = 1 /\ Cardinality(older) = 1 THEN CHOOSE i \in copies : TRUE
     ELSE IF at # None /\ at.title = was.title THEN k
     ELSE IF at # None /\ at.text = was.text /\ was.text # 0
             /\ \/ went = {k} /\ came = {k}
                \/ Broken = "a neighbour of the same text is a successor" THEN k
     ELSE 0

RECURSIVE Through(_, _, _)
Through(docs, i, k) == IF k = 0 \/ i = Len(docs) THEN k ELSE Through(docs, i + 1, Follow(docs[i], docs[i + 1], k))

(* The steps from the commit that wrote the line to the tree, each the page after it; <<>> where the history of the page
   does not reach the place at which that commit enters it. *)
Enters(by) == {i \in 2..Len(Line) : by \in Above(Line[i])}
Steps(by) ==
  LET in == CHOOSE i \in Enters(by) : \A j \in Enters(by) : j <= i
  IN IF in > Len(Reached) THEN <<>> ELSE [i \in 1..in |-> Doc(Tree(Line[in + 1 - i]))]

(* The number leads to the page: at the name the Ledger recorded last, at one a relink line gives, or moved whole from one. *)
Bound == \E c \in Range(Reached) : Tree(c).at \in {record.last} \cup tree.relinks

Silent(why) == [kind |-> "silent", why |-> why, to |-> 0]
Asked(why)  == [kind |-> "asked", why |-> why, to |-> 0]
ByStepsAnswer ==
  LET line == tree.line
      now  == At(Doc(tree), line.addr)
      old  == Tree(line.by)
      own  == line.by \in Range(Line)
      steps == Steps(line.by)
      stood == IF steps # <<>> /\ own THEN [kind |-> "found", files |-> {old.at}]
               ELSE IF Broken = "the page is looked for at its present name"
               THEN IF old.files[tree.at] # Nil THEN [kind |-> "found", files |-> {tree.at}] ELSE [kind |-> "absent", files |-> {}]
               ELSE Stood(old)
  IN IF ~Bound THEN Asked("unbound")
     ELSE IF line.by = 0 THEN IF now = None THEN Asked("none") ELSE Silent("new")
     ELSE IF steps = <<>> /\ Broken = "a page tied back begins again"
          /\ (Clean \/ Len(Reached) > 1) THEN Silent("begins")
     ELSE IF Len(Reached) = 1 /\ ~Clean /\ Broken = "a tie not committed is an answer" THEN Silent("tie")
     ELSE IF stood.kind = "absent" THEN IF now = None THEN Asked("none") ELSE Silent("absent")
     ELSE IF stood.kind = "untold" THEN
       LET can == {At(old.files[n], line.addr) : n \in stood.files} \ {None}
       IN IF Broken = "a page not told is no page" THEN IF now = None THEN Asked("none") ELSE Silent("untold")
          ELSE IF now # None /\ \A s \in can : s.title = now.title THEN Silent("all")
          ELSE IF now = None /\ can = {} THEN Asked("none") ELSE Asked("untold")
     ELSE
       LET doc == old.files[CHOOSE n \in stood.files : TRUE]
           was == At(doc, line.addr)
       IN IF was = None THEN IF now = None THEN Asked("none") ELSE Silent("absent")
          ELSE IF now # None /\ now.title = was.title THEN Silent("title")
          ELSE IF steps = <<>> THEN Asked("start")
          ELSE LET to == Through((IF own THEN <<>> ELSE <<doc>>) \o steps, 1, line.addr)
               IN IF to = line.addr THEN Silent("followed")
                  ELSE IF to = 0 THEN Asked("broken")
                  ELSE [kind |-> "stale", why |-> "moved", to |-> to]

(* -------------------- the rule "title" -------------------- *)

Parents(c) == IF c = 0 THEN {Tip} ELSE {commits[c].first, commits[c].second} \ {0}

(* Where the page stands in a commit, as that commit and its parents tell it: under the same name, or moved whole from it; else the
   one file whose text or title the Ledger recorded, or that a relink line of that commit names. {} where nothing tells. *)
RECURSIVE Loc(_)
Loc(c) ==
  LET t    == Tree(c)
      held == {n \in Places : t.files[n] # Nil}
      Next1(p) == UNION {IF t.files[n] # Nil /\ Whose(t.files[n]) # "another's" THEN {n}
                         ELSE {m \in held : t.files[m] = Tree(p).files[n] /\ Tree(p).files[m] = Nil} : n \in Loc(p)}
      came == IF c = 1 THEN {t.at} ELSE UNION {Next1(p) : p \in Parents(c)}
      ours == {n \in held : Whose(t.files[n]) = "ours"}
      tied == t.relinks \cap held
  IN IF Cardinality(ours) = 1 THEN ours ELSE IF Cardinality(came) = 1 THEN came ELSE IF Cardinality(tied) = 1 THEN tied ELSE {}
PageAt(c) == IF c = 0 THEN Doc(tree) ELSE Tree(c).files[CHOOSE n \in Loc(c) : TRUE]

Count(doc, t) == Cardinality({i \in 1..Len(doc.secs) : doc.secs[i].title = t})
Copies(doc, s) == Cardinality({i \in 1..Len(doc.secs) : doc.secs[i].title = s.title /\ doc.secs[i].text = s.text})

(* The versions that hold the line, and each two of them that follow each other among those whose page is told. *)
Bears == {c \in Above(Tip) : Tree(c).line = tree.line} \cup {0}
Told  == {c \in Bears : c = 0 \/ Loc(c) # {}}
Older(c) == IF c = 0 THEN Above(Tip) ELSE Above(c) \ {c}
Pairs == {q \in Told \X Told : /\ q[1] # 0 /\ q[1] \in Older(q[2])
                               /\ ~\E m \in Told \ {0} : m \in Older(q[2]) /\ q[1] \in Older(m)}
(* One step of a page: where the section at k is after it, 0 where nothing tells. *)
Next3(old, new, k) ==
  LET s == old.secs[k]
      with == {i \in 1..Len(new.secs) : new.secs[i].title = s.title}
  IN IF old = new THEN k
     ELSE IF (Count(old, s.title) = 1 \/ Broken = "a title twice is no doubt") /\ Cardinality(with) = 1
          THEN CHOOSE i \in with : TRUE
     ELSE IF At(new, k) = s /\ (Broken = "a title twice is no doubt" \/ (Copies(old, s) = 1 /\ Copies(new, s) = 1)) THEN k
     ELSE 0

(* Where the section that the line named is, in a version that holds the line; 0 where a step before it told nothing. *)
RECURSIVE Place(_)
Place(c) ==
  LET from == {q[1] : q \in {p \in Pairs : p[2] = c}}
      to(p) == IF Place(p) = 0 THEN 0 ELSE Next3(PageAt(p), PageAt(c), Place(p))
      all == {to(p) : p \in from}
  IN IF from = {} THEN tree.line.addr ELSE IF Cardinality(all) = 1 THEN CHOOSE k \in all : TRUE ELSE 0

ByTitleAnswer ==
  LET line == tree.line  now == At(Doc(tree), line.addr)
  IN IF ~Bound THEN Asked("unbound")
     ELSE IF line.by = 0 THEN IF now = None THEN Asked("none") ELSE Silent("new")
     ELSE IF Loc(line.by) = {} THEN
       LET can == {n \in Places : Tree(line.by).files[n] # Nil /\ Whose(Tree(line.by).files[n]) # "another's"}
       IN IF can # {} /\ Broken # "a page not told is no page" THEN Asked("untold")
          ELSE IF now = None THEN Asked("none") ELSE Silent("absent")
     ELSE IF At(PageAt(line.by), line.addr) = None THEN IF now = None THEN Asked("none") ELSE Silent("absent")
     ELSE LET k == Place(0) IN
       IF k = 0 THEN Asked("lost") ELSE IF k = line.addr THEN Silent("kept") ELSE [kind |-> "stale", why |-> "moved", to |-> k]

Answer == IF Rule = "title" THEN ByTitleAnswer ELSE ByStepsAnswer

(* The one limit of the rule "title". *)
Exchanged ==
  /\ Rule = "title" /\ "exchanged in one step" \notin Limits
  /\ \E q \in Pairs : LET old == PageAt(q[1])  new == PageAt(q[2]) IN
       \E was \in Range(old.secs), is \in Range(new.secs) :
         LET Had(id) == \E s \in Range(old.secs) : s.id = id /\ s.title = was.title
             Has1(id) == \E s \in Range(new.secs) : s.id = id /\ s.title = was.title
             Same2(doc, id) == \E s \in Range(doc.secs) : s.id = id /\ s.title = was.title /\ s.text = was.text
         IN /\ was.id = meant /\ is.id # meant /\ is.title = was.title
            /\ \/ ~Had(is.id) /\ ~Has1(meant)
               \/ is.text = was.text /\ ~Same2(old, is.id) /\ ~Same2(new, meant)

(* The limit of R3. In one step the section lost its title and its text, or was taken out, and a new one of the same text
   came at its place: the two pages read as one section with a new title. *)
Walked == LET steps == Steps(tree.line.by) IN
  IF tree.line.by = 0 \/ steps = <<>> THEN <<>>
  ELSE (IF tree.line.by \in Range(Line) THEN <<>> ELSE <<Doc(Tree(tree.line.by))>>) \o steps
Has(doc, id) == \E s \in Range(doc.secs) : s.id = id
Replaced == /\ Rule = "steps" /\ "replaced in one step" \notin Limits
            /\ \E i \in 1..Len(Walked) - 1 : \E was \in Range(Walked[i].secs), new \in Range(Walked[i + 1].secs) :
                 /\ was.id = meant /\ was.text = new.text /\ was.text # 0 /\ ~Has(Walked[i], new.id)
                 /\ \A s \in Range(Walked[i + 1].secs) : s.id = meant => s.title # was.title /\ s.text # was.text

(* -------------------- the acts -------------------- *)

Act == acts < MaxActs /\ acts' = acts + 1
(* A line is committed before the page it cites changes again: the comparison is with the last commit. *)
Written == tree.line.addr = 0 \/ tree.line.by # 0 \/ "a line not committed first" \in Limits
Put(doc) == [tree EXCEPT !.files[tree.at] = doc]
Edit ==
  LET doc == Doc(tree)
      secs == doc.secs
      With(new) == tree' = Put([doc EXCEPT !.secs = new])
      Used == UNION {UNION {{s.id : s \in Range(t.files[n].secs)} : n \in {m \in Places : t.files[m] # Nil}}
                     : t \in {commits[c].tree : c \in 1..Len(commits)} \cup {tree}}
  IN /\ Act /\ Written /\ UNCHANGED <<commits, heads, on, record, meant>>
     /\ \/ "insert" \in Kinds /\ Twins /\ Len(secs) < 3 /\ \E s \in {[id |-> 5, title |-> 1, text |-> 15], [id |-> 6, title |-> 1, text |-> 1]},
                                                              k \in 0..Len(secs) :
             s.id \notin Used /\ With(SubSeq(secs, 1, k) \o <<s>> \o SubSeq(secs, k + 1, Len(secs)))
        \/ "insert" \in Kinds /\ \E s \in New, k \in 0..Len(secs) :
             /\ s.id \notin Used /\ Len(secs) < 3
             /\ With(SubSeq(secs, 1, k) \o <<IF "one title twice" \in Limits THEN [s EXCEPT !.title = 1] ELSE s>>
                       \o SubSeq(secs, k + 1, Len(secs)))
        \/ \E k \in 1..Len(secs) :
             \/ "remove" \in Kinds /\ Len(secs) > 1 /\ With(SubSeq(secs, 1, k - 1) \o SubSeq(secs, k + 1, Len(secs)))
             \/ "retitle" \in Kinds /\ secs[k].title < 20 /\ With([secs EXCEPT ![k].title = 20 + @])
             \/ "reword" \in Kinds /\ secs[k].text \in 1..19 /\ With([secs EXCEPT ![k].text = 20 + secs[k].id])
        \/ "head" \in Kinds /\ doc.head = 1 /\ tree' = Put([doc EXCEPT !.head = 2])

Move == /\ tree.at # Draft
        /\ \E n \in Names : /\ tree.files[n] = Nil
             /\ tree' = [tree EXCEPT !.files = [@ EXCEPT ![n] = Doc(tree), ![tree.at] = Nil], !.at = n]
        /\ Act /\ UNCHANGED <<commits, heads, on, record, meant>>

Relink == /\ tree.at \in Names \ tree.relinks /\ tree' = [tree EXCEPT !.relinks = @ \cup {tree.at}]
          /\ Act /\ UNCHANGED <<commits, heads, on, record, meant>>

Sync == /\ on = "main" /\ Clean /\ tree.at # Draft
        /\ LET new == [last |-> tree.at, names |-> record.names \cup {tree.at}, docs |-> record.docs \cup {Doc(tree)},
                       heads |-> record.heads \cup {Doc(tree).head}]
           IN new # record /\ record' = new
        /\ Act /\ UNCHANGED <<commits, heads, on, tree, meant>>

(* The draft gets its number: its file takes a name, and the line that cites it is written with the number. *)
Grant == /\ tree.at = Draft /\ on = "main" /\ tree.files["a"] = Nil
         /\ tree' = [tree EXCEPT !.files = [@ EXCEPT !["a"] = Doc(tree), ![Draft] = Nil], !.at = "a",
                     !.line.by = IF Broken = "a draft's address is not read as its number" THEN 0 ELSE @]
         /\ record' = [last |-> "a", names |-> {"a"}, docs |-> {Doc(tree)}, heads |-> {Doc(tree).head}]
         /\ Act /\ UNCHANGED <<commits, heads, on, meant>>

Add == /\ Unrecorded /\ \A t \in {commits[c].tree : c \in 1..Len(commits)} \cup {tree} : Strange \notin {t.files[n] : n \in Names}
       /\ \E n \in Names : tree.files[n] = Nil /\ tree' = [tree EXCEPT !.files[n] = Strange]
       /\ Act /\ UNCHANGED <<commits, heads, on, record, meant>>

Write == /\ meant = 0
         /\ \E k \in 1..Len(Doc(tree).secs) :
              tree' = [tree EXCEPT !.line = [addr |-> k, by |-> 0]] /\ meant' = Doc(tree).secs[k].id
         /\ Act /\ UNCHANGED <<commits, heads, on, record>>

(* `tessr fix`. *)
Fix == /\ tree.line.addr # 0 /\ tree.at # Draft /\ Answer.kind = "stale" /\ ~Replaced /\ ~Exchanged
       /\ tree' = [tree EXCEPT !.line = [addr |-> Answer.to, by |-> 0]]
       /\ Act /\ UNCHANGED <<commits, heads, on, record, meant>>

(* A line not committed yet is written by the commit made of it. *)
Signed(t, c) == IF t.line.addr # 0 /\ t.line.by = 0 THEN [t EXCEPT !.line.by = c] ELSE t

Commit == /\ ~Clean /\ Len(commits) < MaxCommits
          /\ LET c == Len(commits) + 1
                 t == Signed(tree, c)
             IN commits' = Append(commits, [tree |-> t, first |-> Tip, second |-> 0]) /\ tree' = t
                /\ heads' = [heads EXCEPT ![on] = c]
          /\ UNCHANGED <<on, record, meant, acts>>

Switch == /\ Branches /\ Clean /\ on' = Other /\ tree' = commits[heads[Other]].tree
          /\ tree.at # Draft
          /\ UNCHANGED <<commits, heads, record, meant, acts>>

(* One side changed the pages, the other did not: a merge takes each part from the side that changed it. *)
Fork == CHOOSE c \in Above(heads["main"]) \cap Above(heads["work"]) :
          \A d \in Above(heads["main"]) \cap Above(heads["work"]) : d <= c
Part(t) == [files |-> t.files, at |-> t.at]
Joined ==
  LET base == commits[Fork].tree
      mine == tree
      theirs == commits[heads[Other]].tree
      pages == IF Part(mine) = Part(base) THEN theirs ELSE mine
  IN [files |-> pages.files, at |-> pages.at, relinks |-> mine.relinks \cup theirs.relinks,
      line |-> IF mine.line = base.line THEN theirs.line ELSE mine.line]
Land(kind) ==
  LET base == commits[Fork].tree
      theirs == commits[heads[Other]].tree
      c == Len(commits) + 1
      told == kind = "merge" \/ "a rewrite is not told" \notin Limits
      carried == Joined.line # NoLine /\ Joined.line.by \notin Above(Tip)
      t == IF told \/ ~carried THEN Joined ELSE [Joined EXCEPT !.line.by = c]
  IN /\ Branches /\ Clean /\ Len(commits) < MaxCommits /\ Fork \notin {heads["main"], heads["work"]}
     /\ Part(tree) = Part(base) \/ Part(theirs) = Part(base)
     /\ tree.line = base.line \/ theirs.line = base.line
     /\ commits' = Append(commits, [tree |-> t, first |-> Tip, second |-> IF told THEN heads[Other] ELSE 0])
     /\ heads' = [heads EXCEPT ![on] = c] /\ tree' = t
     /\ UNCHANGED <<on, record, meant, acts>>

Next == Edit \/ Move \/ Relink \/ Sync \/ Grant \/ Add \/ Write \/ Fix \/ Commit \/ Switch
        \/ Land("merge") \/ Land("rewrite")
Spec == Init /\ [][Next]_vars

(* -------------------- the promises -------------------- *)

Judged == tree.line.addr # 0 /\ tree.at # Draft
Holds(k) == LET s == At(Doc(tree), k) IN s # None /\ s.id = meant

KeptOrQuestioned == Judged => (Answer.kind = "silent" => Holds(tree.line.addr) \/ Replaced \/ Exchanged)
RightRepair      == Judged => (Answer.kind = "stale" => Holds(Answer.to) \/ Replaced \/ Exchanged)

=============================================================================
