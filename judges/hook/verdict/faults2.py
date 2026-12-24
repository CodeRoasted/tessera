"""faults.py <first> <last>: planted faults in a copy of the build, one at a time; the first test that catches each."""
import subprocess, sys, shutil, os
from pathlib import Path
SRC = Path("/home/user/wt/verdict6"); a = "t" + sys.argv[1]
C, I, L, G = (f"src/tessr/{x}" for x in ("citations/check.py", "citations/ignore.py", "citations/links.py", "config/config.py"))
F = [
 ("exit 2 may be old", C, " and error.path not in touched\n                 and error.exit_code != EXIT_ENVIRONMENT", " and error.path not in touched\n                "),
 ("a location-less finding may be old", C, "if error.path not in (None, NOWHERE) and error.path not in touched", "if error.path not in touched"),
 ("message not compared", C, "    old = {id(error) for error in elsewhere\n           if (error.code, error.location, worded.get(_given(error), error.message)) in given}", "    places = {g[:2] for g in given}\n    old = {id(error) for error in elsewhere if (error.code, error.location) in places}"),
 ("reworded message compared", C, "worded.get(_given(error), error.message)) in given}", "error.message) in given}"),
 ("bump keeps old shapes", C, "and not error.code.startswith(ruled)]", "]"),
 ("lists of the base's own", C, "        own = with_outcomes(own, state, lambda name: ())", "        pass"),
 ("removed entries forgotten", C, "return tuple(entry for entry in judges if entry in was and entry not in now)", "return ()"),
 ("lowered count forgotten", C, "if now.get(finding, 0) < was.get(finding, 0) and (", "if finding not in now and ("),
 ("base judged under its own name", C, "tree = CommitTree(git, judged.label, base)", 'tree = CommitTree(git, "HEAD", base)'),
 ("fetch state not carried", C, "outcome = run(git, index, base, False, cache, view, fetched=fetched,", "outcome = run(git, index, base, False, cache, view, fetched=False,"),
 ("base's branch its own", C, "        if asked is not None:\n            return asked.branch\n", ""),
 ("incomplete base trusted", C, "    if outcome.arms_run != list(ARMS):\n        return None\n", ""),
 ("stale item judged in its list's file", C, "frozenset(waived.get(error.location, error.path) for error in elsewhere)", "frozenset(error.path for error in elsewhere)"),
 (".tessera/ judged from what it touches", C, "if any(path.startswith(TESSERA_DIR) for path in touched):", "if REGISTRIES_FILE in touched:"),
 ("directives of unchanged files", C, "directives = table.directives if redeclared and not editor else None", "directives = None"),
 ("a removed name not looked for", C, "        if named_before is not None:\n            cited +=", "        if False:\n            cited +="),
 ("landing on the tree alone", L, "if len({verdict(link, resolved, judged, tracked) for judged, tracked in sides}) > 1}", "if verdict(link, resolved, *sides[0])[0] is False}"),
 ("drafts not compared", C, "    for entry_id in {*mine, *theirs}:", "    for entry_id in {*mine}:"),
 ("moved entry not compared", C, "(entry.path in changed or before.path in changed or entry.path != before.path)", "entry.path in changed"),
 ("retitled not turned", C, "or not current[address][0] or current[address][0] != previous[address][0]}", "}"),
 ("refused form not whole", C, "        if differing and (refused or was_refused):\n            self.whole.add(entry_id)", ""),
 ("place taken by another file ignored", C, "        if taken:\n            renames", "        if False:\n            renames"),
 ("pattern not escaped", C, "detect.toml_string(wildmatch.literal(registry.locator(member)))", "detect.toml_string(registry.locator(member))"),
 ("every candidate of an ungranted ledger", C, "alone = _undeciding(registry, judgement, alone) or alone", "pass"),
 ("released reader not used for the base", C, "replace(format_context(git), released=base)", "format_context(git)"),
 ("a carried declaration's lists forgotten", C, "    return replace(own, **lists(judging), carried=carried)", "    return replace(own, **lists(judging))"),
 ("debt growth judges all", C, "        reached = changed | turned(files)\n        files = [path for path in files if path in reached]", "        pass"),
 ("draft shapes of unchanged files", C, "for error in drafted().shaped(entry_id) if changed is None or error.path in changed]", "for error in drafted().shaped(entry_id)]"),
 ("editor judges whole", C, "        if changed is not None and editor:", "        if False:"),
]
TESTS = [f"tests/citations/test_check_changed_{x}.py" for x in ("before", "bump", "caused", "cost", "scope", "unjudged")] + ["tests/citations/test_check_debt_outcomes.py", "tests/citations/test_check_debt_stale.py", "tests/citations/test_ignore.py", "tests/migrations/test_move_redeclare_wider.py"]
T = Path(f"/home/user/lab/trials/verdict6/faults-{a}"); shutil.rmtree(T, ignore_errors=True)
subprocess.run(["bash", "-c", f"mkdir -p {T} && git -C {SRC} archive HEAD | tar x -C {T} && cd {T} && git init -q . && git add -A && git -c user.name=a -c user.email=a@b commit -qm x"], check=True)
C_ = "tests/citations/test_check_changed_"
MAP = {4: "bump", 5: "caused", 6: "caused", 9: "before", 10: "caused", 11: "unjudged before", 12: "cost before", 16: "caused", 17: "caused", 18: "caused scope", 19: "caused", 24: "bump", 26: "cost", 27: "caused scope", 28: "scope"}
for n in map(int, sys.argv[1].split(",")):
    name, f, old, new = F[n]
    TESTS = [f"{C_}{x}.py" for x in MAP[n].split()] if n in MAP else {3: ["tests/migrations/test_move_redeclare.py"], 15: ["tests/citations/test_check_debt_stale.py", "tests/citations/test_ignore.py"], 20: ["tests/citations/test_check.py"], 22: ["tests/migrations/test_move_redeclare_wider.py"], 23: ["tests/migrations/test_move_redeclare_wider.py", "tests/migrations/test_move_redeclare.py"], 25: ["tests/citations/test_check_debt_outcomes.py"]}[n]
    p = T / f; s = p.read_text(); assert s.count(old) == 1, (name, s.count(old)); p.write_text(s.replace(old, new))
    r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "--tb=no", "-p", "no:cacheprovider", *TESTS], cwd=T, capture_output=True, text=True)
    print(n, name, "->", ([l[:170] for l in r.stdout.splitlines() if l.startswith(("FAILED", "ERROR"))] or ["NOT CAUGHT " + (r.stdout.splitlines() or [r.stderr[-300:]])[-1]])[0], flush=True); p.write_text(s)
shutil.rmtree(T, ignore_errors=True)
