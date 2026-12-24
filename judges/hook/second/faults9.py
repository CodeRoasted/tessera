"""faults9.py <part> <parts>: my planted faults, one at a time in a scratch copy; the first test of the piece that catches each."""
import subprocess, sys, shutil, os
from pathlib import Path
SRC = Path("/home/user/wt/verdict9"); part, parts = int(sys.argv[1]), int(sys.argv[2])
C, I, E, G, S, N = (f"src/tessr/{x}" for x in ("citations/check.py", "citations/ignore.py", "foundation/errors.py", "config/config.py", "engine/service.py", "registries/names.py"))
F = [
 ("a count never compared", C, "if error.subject in given and error.excess <= given[error.subject]}", "if error.subject in given}"),
 ("a count strictly lower is needed", C, "error.excess <= given[error.subject]}", "error.excess < given[error.subject] or not error.excess and not given[error.subject]}"),
 ("E-SHAPE-COUNT in a changed file is new", C, "(error.path not in touched or error.code == \"E-SHAPE-COUNT\")", "error.path not in touched"),
 ("stale entries old only by ignore.toml", C, "    if touched & {REGISTRIES_FILE, ignore.IGNORE_FILE}:\n        never +=", "    if ignore.IGNORE_FILE in touched:\n        never +="),
 ("stale entries old only by registries.toml", C, "    if touched & {REGISTRIES_FILE, ignore.IGNORE_FILE}:\n        never +=", "    if REGISTRIES_FILE in touched:\n        never +="),
 ("hides whatever the Moves file does", C, "    if moving.MOVES_FILE not in touched:\n        given.update", "    if True:\n        given.update"),
 ("a file that was an Entry's hides too", C, 'replace(portable, hides="E-ENTRY-UNREGISTERED") if path in judgement.unregistered\n                           else portable)', 'replace(portable, hides="E-ENTRY-UNREGISTERED"))'),
 ("links and citations of one family", E, 'for family in ("E-CITE-", "E-LINK-") if', 'for family in ("E-CITE-",) if'),
 ("a citation known by its code", E, 'for family in ("E-CITE-", "E-LINK-") if', 'for family in ("E-LINK-",) if'),
 ("an unbound Entry known by its path", C, "about=(diagnostic.code, registry.key, number),", "about=(),"),
 ("a shape finding known without its key", C, "about=(finding.code, path, finding.line, finding.column, finding.rule))", "about=(finding.code, path, finding.line, finding.column))"),
 ("directives known by their code", C, 'word, about = directive.word, ("directive", directive.location)', "word, about = directive.word, ()"),
 ("rebound files not judged", C, "        changed |= others\n        shaped += shapes(others)", "        pass"),
 ("rebound files: shape alone", C, "        changed |= others\n", ""),
 ("rebound by Entry alone, drafts forgotten", C, "for path, entry_id in judged.drafts.items()}\n        for entry in judged.entries", "for path, entry_id in {}.items()}\n        for entry in judged.entries"),
 ("listed debt files not judged", C, "*(path for path, _, _ in listed_debt), *state.citation_debt}", "*state.citation_debt}"),
 ("the Desired state's debt files not judged", C, "*(path for path, _, _ in listed_debt), *state.citation_debt}", "*(path for path, _, _ in listed_debt)}"),
 ("item files not judged", C, "changed |= {*(entry.path for entry in lists.judged), ", "changed |= {"),
 ("a draft not known by its number", C, "cited = {entry_id} if number is None else {entry_id, draft.registry.entry_id(number)}", "cited = {entry_id}"),
 ("a state that changes not whole", C, "            if before is None or entry.state != before.state and not (entry.resolves and before.resolves):\n                out.whole.add(entry.entry_id)\n            elif", "            if before is None:\n                out.whole.add(entry.entry_id)\n            elif"),
 ("an Entry new in the view not whole", C, "            if before is None or entry.state != before.state and", "            if before is not None and entry.state != before.state and"),
 ("a moved file compared only at its new path", C, "(entry.path in changed or before.path in changed or entry.path != before.path)", "(entry.path in changed)"),
 ("the refused form not whole", C, "        if differing and (refused or was_refused):\n            self.whole.add(entry_id)", "        pass"),
 ("merge hook: SECTION items stale", C, "entry.code in (*LINEAGE_CODES, \"E-CITE-SECTION\")", "entry.code in LINEAGE_CODES"),
 ("merge hook: debt not spared", C, "changed, {path for path, _ in skipped or ()})", "changed, set())"),
 ("merge hook: CITE-FROM behind forgotten", C, "for citation in [*routed, *behind]}", "for citation in routed}"),
 ("merge hook: base judged with history", C, "judging_branch(), first, refreshed, history))", "judging_branch(), first, refreshed, True))"),
 ("base config read by its own schema alone", C, "replace(format_context(git), released=base)", "replace(format_context(git), released=False)"),
 ("a bump leaves every shape finding old", C, "    never = rules_changed_since(was) if type(was) is int else ()", "    never = ()"),
 ("a bump, codes of the last schema alone", G, "if raised > schema for code in codes)", "if raised == schema + 1 for code in codes)"),
 ("the base's lists are its own", C, "    return with_outcomes(own, judging, removed)", "    return own"),
 ("a pattern removed forgotten", C, '"exclude": own.citation_exclude, "history": own.citation_history, "debt": own.citation_debt}[name]', '"exclude": (), "history": (), "debt": own.citation_debt}[name]'),
 ("an unjudgeable base still trusted", C, "            if beneath is None or any(path.startswith(TESSERA_DIR) for path in touched):", "            if any(path.startswith(TESSERA_DIR) for path in touched):"),
 ("a Moves change judged from what it touches", C, "any(path.startswith(TESSERA_DIR) for path in touched):", "touched & {REGISTRIES_FILE, ignore.IGNORE_FILE}:"),
 ("debt lists every file under --changed", C, "        debt = [error for error in debt if error.path in touched]", "        pass"),
 ("editor flag by buffers alone", S, "changed and proposed is None and (units is not None or bool(buffers))", "changed and proposed is None and bool(buffers)"),
 ("a landing finding may be old: exit 2", C, "             and error.exit_code != EXIT_ENVIRONMENT and not", "             and not"),
 ("base branch None", C, "        if asked is not None:\n            return asked.branch\n", "        if asked is not None:\n            return None\n"),
 ("unlocated finding asked", C, "asked = [error for error in kept if error.path not in (None, NOWHERE)\n", "asked = [error for error in kept if error.path is not NOWHERE\n"),
]
TESTS = [f"tests/citations/test_check_changed_{x}.py" for x in "caused known elsewhere drafted merge released bump before unjudged scope cost property".split()] + ["tests/citations/test_check_debt_outcomes.py", "tests/citations/test_check_debt_stale.py", "tests/citations/test_check_debt.py", "tests/citations/test_ignore.py", "tests/citations/test_check.py", "tests/registries/test_names_adoption.py"]
if __name__ == "__main__":
    T = Path(f"/home/user/lab/trials/verdict9/faults-{part}"); shutil.rmtree(T, ignore_errors=True)
    subprocess.run(["bash", "-c", f"mkdir -p {T} && git -C {SRC} archive HEAD | tar x -C {T} && cd {T} && git init -q . && git add -A && git -c user.name=a -c user.email=a@b commit -qm x"], check=True)
    for n, (name, f, old, new) in enumerate(F):
        if n % parts != part: continue
        p = T / f; s = p.read_text()
        if s.count(old) != 1: print(n, name, "-> NOT PLANTED", s.count(old), flush=True); continue
        p.write_text(s.replace(old, new))
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "--tb=no", "-p", "no:cacheprovider", *TESTS], cwd=T, capture_output=True, text=True)
        print(n, name, "->", ([l[:190] for l in r.stdout.splitlines() if l.startswith(("FAILED", "ERROR"))] or ["NOT CAUGHT " + (r.stdout.splitlines() or [r.stderr[-300:]])[-1]])[0], flush=True); p.write_text(s)
    shutil.rmtree(T, ignore_errors=True)
