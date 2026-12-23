"""python3 nf.py <build folder> <fault>...|clean|list : planted faults in the hunks of 87c3cab1/6220a149; tests of the new files"""
import sys,shutil,tempfile
from pathlib import Path
from faults import plant,tests,CHECK,CONFIG,SERVICE
HZ,CLEAR="citations/horizon.py","recovery/clear.py"
S,L,H="tests/citations/test_check_shape_bump.py","tests/citations/test_check_ledger_bump.py","tests/citations/test_check_start_bump.py"
R,W,D,V,K="tests/citations/test_check_repair_released.py","tests/config/test_config_schema_waits.py","tests/registries/test_drafted_bump.py","tests/registries/test_drafted_validation.py","tests/recovery/test_clear_released.py"
G="tests/citations/test_horizon.py"
N="tests/config/test_config_schema_newer.py"
F={
"cap-always-stripped":([(CHECK,"    if isinstance(bump, Bump):\n        shaped = ","    if True:\n        shaped = ")],S),
"cap-section-kept":([(CHECK,"or raise (?:its )?max_","or raise max_")],S),
"cap-bytes-kept":([(CHECK,r"max_\w+ in \[registries\.[^","max_lines in \\[registries\\.[^")],S),
"cap-drafted-kept":([(CHECK,"        shaped = [replace(error, next=CAP_RAISED.sub(\"\", error.next)) for error in shaped]\n","        shaped = [replace(error, next=CAP_RAISED.sub(\"\", error.next)) if error.path not in {e.path for i in drafted().stated for e in drafted().shaped(i)} else error for error in shaped]\n")],S),
"lenient-15-alone":([(CONFIG,'included (`RELEASED_SCHEMAS`); None when none does. Each distinct file is validated once."""\n    ctx = replace(format_context(git), released=True)','included (`RELEASED_SCHEMAS`); None when none does. Each distinct file is validated once."""\n    ctx = format_context(git)')],R),
"clear-15-alone":([(CLEAR,"replace(format_context(git), released=True)","format_context(git)")],K),
"draft-stop-silent":([(SERVICE,"                self.desired()\n            except DesiredRefused:\n                raise\n","                self.desired()\n            except DesiredRefused:\n                pass\n")],D+" "+N),
"draft-stop-unlocated":([(SERVICE,"                self.desired()\n            except DesiredRefused:\n                raise\n            except TesseraError:\n                pass\n","                self.desired()\n            except DesiredRefused:\n                raise\n")],D+" "+V),
"validate-set-again":([(SERVICE,"                if bump_in_flight(self.git) is not None and self._worktree_bumped():\n                    raise\n","")],W),
"validate-always-land":([(SERVICE,"if bump_in_flight(self.git) is not None and self._worktree_bumped():","if bump_in_flight(self.git) is not None:")],W),
"horizon-ungated":([(CHECK,"            bumped = own(commit, branch)\n            if gate:\n","            bumped = own(commit, branch)\n            if False:\n")],H),
"horizon-own-start":([(CHECK,"                if start is not None:\n                    bumped = with_horizon(bumped, start, None)\n","")],H),
"horizon-no-fallback":([(CHECK,"                start = start if start is not None else horizon.declared(desired)\n","")],H),
"horizon-no-key-base":([(CHECK,"replace(bumped, horizon=horizon.declared(desired)), seen.heads","bumped, seen.heads")],H),
"ledger-line-run":([(CHECK,"reach.ledgers.undo.get(key), isinstance(bump, Bump))","reach.ledgers.undo.get(key))")],L),
"ledger-line-reach":([(CHECK,"undo,\n                               isinstance(bump, Bump))","undo)")],L),
"ledger-uncited":([(CHECK,"replace(_uncited(parsed.entry_id, citation.location), bump=(\n                    f\"cite a number that the initialisation of {key} adopts, then land the schema bump\"))","_uncited(parsed.entry_id, citation.location)")],L),
"ledger-rows":([(CHECK,"take the unnumbered rows of {path} out","take the rows of {path} out")],L),
"ledger-foreign":([(CHECK,"                         bump=f\"take {path} out of the tree and land the schema bump; then put it back: if it is no record of \"\n                         f\"{registry.key}, exclude it ({excluded}); if it is: tessr setup converge && tessr adopt {path} \"\n                         \"--plan\")","                         )")],L),
"start-unjudged-passes":([(CHECK,"    unread = unread_at(git, commit)\n    if unread is not None:\n        return unread\n","")],H+" "+G),
"start-any-stop-refused":([(CHECK,"    judged = run(git, index, commit, False, cache, view, gate=False)\n    first = next((error for error in [*judged.errors, *(item.finding for item in judged.ignored or [])]\n                  if error.code in LINEAGE_CODES), None)\n    return (first.code","    judged = run(git, index, commit, False, cache, view, gate=False)\n    if judged.lineage is None and judged.errors and readable_at(git, [commit])[commit] is not None:\n        return judged.errors[0].code, judged.errors[0].location\n    first = next((error for error in [*judged.errors, *(item.finding for item in judged.ignored or [])]\n                  if error.code in LINEAGE_CODES), None)\n    return (first.code")],H+" "+G),
"start-before-config-refused":([(CHECK,"    contents, errors = _tree_config(git, CommitTree(git, commit, commit))\n    if errors:\n        return None\n","    contents, errors = _tree_config(git, CommitTree(git, commit, commit))\n    if errors:\n        return errors[0].code, errors[0].location\n")],H+" "+G),
"start-next-unproved":([(HZ,"for commit in (bumped, state.coordinate) if lineage(commit) is None), None)","for commit in (bumped, state.coordinate)), None)")],H+" "+G),
"reused-not-told":([(CHECK,"            if exc.diagnostics[0].code == \"E-HISTORY-NUMBER\":\n","            if False:\n")],L),
"reused-first-alone":([(CHECK,"for item in history[\"numbers\"]]","for item in history[\"numbers\"][:1]]")],L),
"reused-later-deletion":([(CHECK,"{item[\"commits\"][0]}","{item[\"commits\"][-1]}")],L),
"setup-horizon-writes":([(SERVICE,"        unread = checking.unread_at(self.git, commit) if not first and commit != start else None\n","        unread = None\n")],H+" "+G),
"start-next-newest":([(HZ,"        bumped = commit\n    return bumped","        return commit\n    return bumped")],H+" "+G),
}
if __name__=="__main__":
    if sys.argv[1]=="list": print(*F); sys.exit()
    b=Path(sys.argv[1])
    for n in sys.argv[2:]:
        with tempfile.TemporaryDirectory() as s:
            t=Path(s)/"tree"; shutil.copytree(b,t)
            c=n.startswith("clean:"); e,f=F[n.removeprefix("clean:")]
            if not c and (w:=plant(t,e)): print("NOT PLANTED",n,w,flush=True); continue
            files=" ".join(x for x in f.split() if (t/x).is_file())
            a,p,red,tail=tests(t,files,"test")
            print(("RED CLEAN" if c else "CAUGHT") if a else ("clean" if c else "SURVIVED") if p else "NO TEST RAN",n,f"{a} failed {p} passed",red[:2],"" if p or a else tail,flush=True)
