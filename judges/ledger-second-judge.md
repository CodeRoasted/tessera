# Judge 5b on the ledger contract
Trials: /dev/shm/p5-judge2/t*.sh, logs beside them. main = be154a71. Load 13 to 20 all along: times are rough.

# VERDICT: ACCEPTED, for my points (3, 5, 6, 7), on the code of 7c3c0381
Condition: a green whole run of the joined tip de405b29 (src equal to 7c3c0381), but for AGENTS.md. My trials ran on ce286e18;
the change since, in `_counters` of recovery/clear.py, I read, and saw one test of it green. No finding below loses or
doubles a number on this code, but for the mark that cannot be written (2 below), which is main's too.

## Open on the accepted code, all low
A. `adopt` and `sync` in `dec` are refused E-FORM-NAME for a badly named file of `log`, a Registry that waits for its
   Ledger; `mint` and `retire` in `dec` go on (t30.sh n bad; control t30.sh n good). "One Registry waits alone" is not
   kept there, and `adopt` lost main's words `while converging registry log (not among your arguments)`. Main refused all
   four. This is the case that the new fixture of a_side_effect_names_the_other_registry leaves covered by nothing, and
   its docstring ("no act in another one meets that refusal") is false for these two.
B. t26.sh low: a draft whose number a purge recorded is refused where no reachable clone holds the purged head. The only
   printed action is to go to a clone that holds it; explain E-RESOLVE-SHALLOW speaks of a shallow history. By hand, a
   new draft of the document gets a new id.
C. Nothing tests `(not created yet)` any more: fault F13 stayed green (31 passed). The criterion still states it.
D. AC-64 no longer covers a row that has not landed and holds the next id (E-MINT-EXISTS in a File registry); I found no
   other test of it, by grep.
E. Items 2, 4 and 5 of round 1 stand. Item 3 is settled by the contract (an adoption's plan fetches nothing).

## Round 2: 2f9096d7, then d27e1f84, then ce286e18
- Round 1's finding 1 is repaired: DEC-1 on the three builds.
- Found at 2f9096d7 and repaired at d27e1f84: a validation in a fresh clone released DEC-1, in use, and gave DEC-4.
- `setup converge` refused for one Ledger now names what it had landed (`already landed: wip, floor DEC at 2`).
- Main's build reads `release` and a published floor, and gives the next free number (t22.sh, t24.sh). Limit, as before:
  main's own mint that pushes first still gives DEC-3 again after an undone purge.
- Ordinary work, output compared between builds. At ce286e18: t5, 7, 8, 9, 15, 17, 22, 23, 24, 26. At d27e1f84 only:
  t6, 12, 16, 18, 19, 21.
- A clone that main's build published from Local mode, back in Local mode before any fetch, is told to restore its old
  mark, below the numbers the remote gave since (t23.sh o). I did not follow that line to a second DEC-3.

## Repaired tests, 2c8f49c4 (whole diff read; faults on a sample, one process)
Caught: AC-512, AC-513, could_not_start (F1); AC-165 (F2); AC-23, detect_proposes_renames (F3, F5); AC-82a (F4); AC-347,
init_leaves, AC-5 (F5); AC-135 (F6); verbs table (F7, F8); landed number's plan with a remote and AC-219 (F9), in Local
mode (F10); AC-130, AC-354, refused_fetch [system fetch] (F11; its [setup converge] case stayed green); AC-64 (F12).
Not caught: F13, item C. Read only, no fault of mine: the others.

## Faults for the table's attacks, on 98174fff
b: map blind for adoptions, 1 red. c: read-back judged for mints alone, 4 red, the adoption's cases; the validation's own
fault was queued on 2f9096d7 and dropped. d: adoption 1 red, validation 1 red. `_landed_elsewhere` off: 2 red.
Stayed green: a head put back silently by a validation (the cases I selected hold no validation), and the head of the
view ignored by a plan (the case selected runs the act). Both need a wider selection; not run.

## Cost on ce286e18 (git processes, main / new, one round, load 20: times mean nothing)
check 46/46, not level 67/67; mint 33/30 then 31/28, not level 41/43; mint --plan 21/24; sync 118/121, not level 164/173;
sync --plan 108/122; adopt 39/34, not level 47/43; adopt --plan 16/29; draft stop --plan 846/855, not level 254/260;
applied 528/528. test_ledger_costs.py (30, 38, 36, 259): 4 passed.

## The last whole run I found, 51464908961 at 04a46322: 16 failed
It lacks ce286e18 and 7c3c0381. AC-246 and AC-19 read the clone's own ref after a publication, which the contract now deletes;
two cases of `landed_number_itself` expected the adoption's plan refused; AC-472 and reset_way_back [clear] were the code's,
repaired since; AC-138 is the layout of the tests; AGENTS.md is left red on purpose. At de405b29 I ran a selection of these
(29 passed, 0 failed): all but AGENTS.md and those AC-246 cases whose name does not hold `the_ledger_lands`.

## Not tried
A clear by hand on 7c3c0381; Windows, macOS, other Pythons; times on a quiet machine; a hosted remote; the hook's
adopt_on_commit in item A; a remote with a separate push address; the validation's fault for attack c.
The whole suite was not run here.

# Round 1: 98174fff
## 1. One drafted document is given two numbers after its landed file was renamed (code; medium; REFUSED)
`t15.sh n moved` gives DEC-2, exit 0, check 0 findings; main gives DEC-1 again. AC-draft-65e3d9-1 "Once is once".
Cause (read): mapped.py `_landed_elsewhere` does not follow a later move. Controls unmoved / retitled in place: DEC-1.
Red test 7adb9b64 (epic/numbers--ledger-judge2): 3 red, 1 green at 98174fff; 4 green on main's code.
## 2. A read whose mark cannot be written answers and says nothing (low to medium; same on main)
t11d.sh: immutable high-water.json, `status` prints counter 2, the mark stays at 1, the Ledger is rewound, the clone is
given DEC-2 again. ADR-2.2: the mark is on the disk before the command answers. Main gives DEC-2 too (15 s blocked).
## 3. `adopt --plan` announces a number its act refuses (contract contradicts itself; low; same on main)
AC-draft-65e3d9-2 against ADR-5.2/AC-219. Three red tests.
## 4. A title freed by a relink not yet recorded is refused (low; new)
t16.sh: `relink WIP-1` to a new key, then `mint wip "fix login"`: E-MINT-EXISTS, `take another title`; after landing and
`tessr sync` it is granted. Main granted it at once. The message does not name the sync.
## 5. Upgrade: a stray number that landed and was deleted long ago stops every mint (contract's choice; medium to know)
t6.sh: DEC-900 landed past the hook and deleted under main's build, then DEC-2 minted. After the upgrade `check` and
`init` say nothing and every mint and adoption is refused E-ALLOC-LANDED. The printed way out (reused) works, but must land.
## Table, "attack first"
a. 12 ledger files at 98174fff: 325 passed, 4 failed, 38 min 51 s. The 4: three `adopt --plan` cases (3 above) and the last
   line of the reset test, which contradicts UGD-18's table. So the once-never-green cases there do pass.
   Faults: a `n` that puts back: 8 red. `yes`, empty, end taken as `y`: 5 red. First map line taken: 7 red.
   Map read by the present title only: 2 red. No choice between two numbers: 1 red.
b. "granted once": with the map blind for adoptions only [as-it-stands] is red. By hand (t20.sh, moved) the product still
   gives one row: git's move detection binds the file. The fault changes nothing there, so the test is not wrong.
c. adoption, landing between fetch and push: by hand refused, nothing printed, printed relink works, loose.md gets DEC-3
   (t21.sh w). Fault planted: DEC-2 is given (t21.sh mE). Validation over two registries: held (t17.sh).
d. reused: adoption and validation pass over it (t21.sh w). Fault planted: the adoption gives DEC-2 (mE).
   The validation's fault was not shown by hand: DEC-2 was taken already.
Fault `_landed_elsewhere` always False: test_merged_history stays green. Being run on more files.
## Cost, this repository's history (git processes, main / new; 2 rounds, client and engine)
check 56/56, not level 67/67; mint 32/29, 28/26, not level 41/43; mint --plan 21/24; sync 118/120, not level 164/172;
adopt 39/35, not level 47/44; adopt --plan 16/30; draft stop --plan 846/855, not level 254/260; applied 528/527.
Times (12 alternated rounds): check 7.9/8.1 s, mint --plan 703/694 ms, adopt --plan 657/914 ms, status 827/824 ms.
