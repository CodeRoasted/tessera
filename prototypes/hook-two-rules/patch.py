import re
f="src/tessr/citations/check.py"; s=open(f).read()
def sub(a,b,n=1):
    global s
    assert s.count(a)>=1,a; s=s.replace(a,b,n)
# identity
i=s.index("def _given(error: Diagnostic)"); j=s.index("def caused(git: Git")
s=s[:i]+'''def _given(error: Diagnostic) -> tuple[str, ...]:
    code = error.code
    if code == "E-SHAPE-COUNT":
        return code, error.message.split()[1]
    if code == "E-ENTRY-UNBOUND":
        return code, error.path, error.message.split()[0].rsplit("-", 1)[-1]
    if code.startswith("E-SHAPE-"):
        return code, error.location, error.message.split("runs")[0] if "runs" in error.message else error.message
    if code[:7] in ("E-CITE-", "E-LINK-"):
        return code[:7], error.location
    return code, error.location


def _counted(error: Diagnostic) -> int:
    """How far a finding that counts is from what is expected."""
    if error.code == "E-SHAPE-COUNT":
        return int(error.found.replace(",", "").split()[0])
    return -int(error.found) if error.code == "E-IGNORE-STALE" else 0


'''+s[j:]
i=s.index("    was = plain_config(git, base)[REGISTRIES_FILE]"); j=s.index("def given_before(git: Git")
s=s[:i]+'''    was = plain_config(git, base)[REGISTRIES_FILE].get("schema") if REGISTRIES_FILE in touched else None
    ruled = rules_changed_since(was) if type(was) is int else ()
    listing = touched & {REGISTRIES_FILE, ignore.IGNORE_FILE}
    elsewhere = [error for error in kept if error.path not in (None, NOWHERE)
                 and (error.path not in touched or error.code == "E-SHAPE-COUNT")
                 and error.exit_code != EXIT_ENVIRONMENT and not error.code.startswith(ruled)
                 and not (listing and error.code in ("E-IGNORE-STALE", "E-DEBT-STALE"))]
    given = before(frozenset(waived.get(error.location, error.path) for error in elsewhere)) if elsewhere else None
    if not given:
        return kept
    old = {id(error) for error in elsewhere if _given(error) in given and _counted(error) <= given[_given(error)]}
    return [error for error in kept if id(error) not in old]


'''+s[j:]
sub('''    return {(error.code, error.location, outcome.worded.get(_given(error), error.message)) for error in outcome.errors}''','''    return {_given(error): _counted(error) for error in outcome.errors}''')
sub('''                worded[_given(last)] = worded.pop(_given(first), first.message)''','''                pass''')
# what is judged again
sub('''        changed |= turned({*(entry.path for entry in lists.judged), *(path for path, _, _ in listed_debt)})''','''        changed |= {entry.path for entry in lists.judged} | {path for path, _, _ in listed_debt}''')
sub('''            if any(path.startswith(TESSERA_DIR) for path in touched):
                changed = None''','''            if any(path.startswith(TESSERA_DIR) for path in touched) or unjudged_base(git, index, cache, view, reach, base, first, refreshed):
                changed = None''')
sub('''def given_before(git: Git''','''def unjudged_base(git, index, cache, view, reach, base, first, refreshed) -> bool:
    if base is None:
        return False
    beneath = Reach(git, index, base, cache, view, opened=CommitTree(git, "base", base), first=first, observed=refreshed, base=True)
    beneath._viewed = reach._viewed
    return beneath.configured[1] is None or beneath.stop is not None


def rebound(mine, theirs) -> set[str]:
    """The files that are not the same Entries' in the two judgements of a registry."""
    def held(judgement):
        out = {}
        for entry in judgement.entries.values():
            if entry.path is not None and entry.declares:
                out.setdefault(entry.path, set()).add((entry.entry_id, entry.state != RETIRED))
        for path, entry_id in judgement.drafts.items():
            out.setdefault(path, set()).add(entry_id)
        return out
    now, before = held(mine), held(theirs)
    return {path for path in {*now, *before} if now.get(path) != before.get(path)}


def given_before(git: Git''')
sub('''    arms += list(ARMS[1:])
''','''    if touched is not None and changed is not None and base_tree is not None:
        base_tree.prepare(state.registries.values())
        changed |= {path for key, registry in state.registries.items() if not registry.is_file
                    for path in rebound(judgements[key], judge_tree(registry, base_tree))}
    arms += list(ARMS[1:])
''')
open(f,"w").write(s)
