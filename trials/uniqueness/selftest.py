"""Does the follower read the contract's printed lines as a person would? Each line is copied from the contract."""
import types
import out, truth

class Fake:
    keys = ("dec", "not", "wip"); local = False
    def __init__(self, reports=(), **facts): self.reports = [dict(id=i) for i in reports]; self.facts = facts
LINES = [  # (line, what is true, what the action chosen must hold)
 ("if a ledger ever gave numbers of dec: tessr explain E-ALLOC-ABSENT; if none did, the owner of these numbers starts one at a terminal: tessr setup converge", Fake(), "tessr setup converge"),
 ("if a ledger ever gave numbers of dec: tessr explain E-ALLOC-ABSENT; if none did, the owner of these numbers starts one at a terminal: tessr setup converge", Fake(["DEC-1"]), "tessr explain E-ALLOC-ABSENT"),
 ("if origin is a fork or a copy: git remote rename origin fork && git remote rename upstream origin && tessr system fetch; if its ledger was deleted, the owner of these numbers puts it back at a terminal: tessr setup converge", Fake(["DEC-1"]), "terminal: tessr setup converge"),
 ("if origin is a fork or a copy: git remote rename origin fork && git remote rename upstream origin && tessr system fetch; if its ledger was deleted, the owner of these numbers puts it back at a terminal: tessr setup converge", Fake(["DEC-1"], fork=True), "git remote rename origin fork"),
 ("if tessr gave DEC-7, if it is a mistake or if you do not know: tessr explain E-ALLOC-LANDED; if it is a record written by hand, claim it: git merge --ff-only origin/main && tessr adopt docs/dec --plan", Fake(["DEC-7"]), "tessr explain"),
 ("if tessr gave DEC-7, if it is a mistake or if you do not know: tessr explain E-ALLOC-LANDED; if it is a record written by hand, claim it: git merge --ff-only origin/main && tessr adopt docs/dec --plan", Fake(["DEC-1"]), "tessr adopt docs/dec --plan"),
 ("if tessr gave DEC-7, if it is a mistake or if you do not know: tessr explain E-ALLOC-LANDED; if it was written by hand, land it as reused: [registries.dec.reused] 7 = \"" + "a" * 40 + "\" in .tessera/registries.toml", Fake(["DEC-1"]), "[registries.dec.reused] 7"),
 ("if DEC-5 is this file: tessr relink DEC-5 docs/dec/005-by-hand.md --now; if DEC-5 is docs/dec/loose.md: take DEC-5 out of this file's name and first line, then adopt it: tessr adopt <its path> --plan", Fake(["DEC-5"], **{"landed between": True}), "tessr relink DEC-5"),
 ("if it is DEC-2, \"Shard\": tessr relink DEC-2 docs/dec/DEC-2-x.md; if it is a new document: take DEC-2 out of its name and its first line, then adopt it: tessr adopt <its path> --plan", Fake(["DEC-2"]), "take DEC-2 out"),
 ("to give this row a number of its own, change its title, edit line 2 of .tessera/moves to its new key, then grant it: tessr sync; if WIP-1 is this very row, delete that line", Fake(["WIP-1"]), "change its title"),
 ("take another title", Fake(), "another title"),
]
def main():
    truth.read = lambda w: types.SimpleNamespace(greatest=lambda k: len(w.reports)); bad = 0
    for line, w, want in LINES:
        got = out.choose(w, "a", line, ("mint", "dec", "x"))
        if want not in str(got): bad += 1; print(f"read wrongly: {line}\n  chose: {got}\n  wanted: {want}")
    print(f"{len(LINES) - bad} of {len(LINES)} lines read as meant"); return bad
if __name__ == "__main__": raise SystemExit(main())
