"""Random walks: 8 to 16 acts by two or three clones, chosen by the seed among what people, hosts and crashes do. Each walk
leans on one way (`lean`), so that rare states meet. The oracle judges at the end."""
import re, shutil
import truth
from out import must, must_validate

LEANS = {  # act: weight, added to the common ones
 "plain": {}, "drafts": dict(draft=30, validate=30, take=15, backup=6, retitle=8), "landed": dict(hand=14, land=30, rewind=12, pull=10),
 "record": dict(purge=10, clear=6, undo=12, reset=8), "missing": dict(delete=14, fresh=14, reset=8), "place": dict(row=40, adoptrow=12, land=15),
 "names": dict(name=40, delete=5, draft=10, validate=12)}
COMMON = dict(mint=30, land=10, adopt=8, sync=5, fetch=3, retire=3, kill=8, gitfault=8, draft=4, validate=4)

def walk(w, rng, seed):
    lean = sorted(LEANS)[seed % len(LEANS)]; weights = {k: COMMON.get(k, 0) + LEANS[lean].get(k, 0) for k in {**COMMON, **LEANS[lean]}}; w.log.append(f"# walk: {lean}")
    heads, saved, branch, undo, fresh = {}, {}, 0, [], 0; keys = {"place": ["wip"], "names": ["lexicon", "dec"]}.get(lean, ["dec", "dec", "not"])
    acts = sorted(weights); rounds = rng.randint(8, 16)
    for _ in range(rounds):
        c, key = rng.choice(w.names), rng.choice(keys); kind = rng.choices(acts, [weights[a] for a in acts])[0]
        for k in w.keys: heads.setdefault(k, []); h = w.head(k); heads[k] += [h] if h and h not in heads[k] else []
        cur = w.git(c, "branch", "--show-current")
        if any(not w.head(k) for k in w.keys) and rng.random() < .4: w.word(c, "setup", "converge")     # somebody asks the owner, who knows
        if kind == "mint": w.mint(c, key, None, *(["--also", w.title()] if key in ("dec", "not") and rng.random() < .2 else []))
        elif kind == "name": w.mint(c, "lexicon")
        elif kind == "row": w.mint(c, "wip", rng.choice(["tok801 login", "tok801, login", "tok802", "Tok802", w.title()]))
        elif kind == "adoptrow":
            f = w.root / c / "docs/wip.md"; f.write_text(f.read_text() + f"| {rng.choice(['tok801 Login', 'tok803'])} |  |\n"); w.git(c, "add", "-A"); w.run(c, "adopt", "docs/wip.md")
        elif kind == "adopt": f = w.file(c, f"docs/not/{w.title()}.md", w.log and f"tok{w.tok:03}"); w.git(c, "add", "-A"); w.run(c, "adopt", f)
        elif kind == "hand" and "dec" in w.keys:
            t = truth.read(w); n = t.greatest("dec") + rng.randint(1, 3); f = w.hand(c, "dec", n)
            if not w.land(c): (w.root / c / f).unlink(missing_ok=True)
        elif kind == "land": w.land(c)
        elif kind == "pull": w.commit(c); w.pull(c); (w.root / c / ".git/MERGE_HEAD").exists() and w.git(c, "merge", "--abort")
        elif kind == "sync": w.run(c, "sync")
        elif kind == "fetch": w.run(c, "system", "fetch")
        elif kind == "retire":
            mine = [r["id"] for r in w.reports if r["id"][:3] == "DEC"]; mine and w.run(c, "retire", rng.choice(mine), "--force", "--now")
        elif kind == "draft":
            if cur == "main": w.commit(c); branch += 1; w.git(c, "switch", "-qc", f"{c}{branch}"); w.run(c, "draft", "start")
            w.mint(c, key); w.commit(c, "draft"); w.push(c)
        elif kind == "validate": w.validate(c)
        elif kind == "retitle":
            f = next(iter((w.root / c / "docs/dec").glob("DEC-draft-*")), None)
            if f: f.write_text(f.read_text().replace(" tok", " Retitled tok", 1)); w.commit(c, "retitle")
        elif kind == "take":
            w.commit(c); w.git(c, "fetch", "-q", "origin", check=False); there = sorted(x for x in w.git("r.git", "for-each-ref", "--format=%(refname:short)", "refs/heads").split() if x != "main")
            if there: b = rng.choice(there); w.git(c, "switch", "-q", b, check=False); w.git(c, "merge", "-q", "--ff-only", f"origin/{b}", check=False)
        elif kind == "backup":
            if c in saved and rng.random() < .7:
                w.stop(c); g = w.root / c / ".git/tessera"; shutil.rmtree(g, ignore_errors=True); shutil.copytree(saved.pop(c), g); w.forget(c); w.log.append(f"# {c}'s .git/tessera put back from a backup")
            elif (w.root / c / ".git/tessera").exists(): w.stop(c); d = w.root / f"bak-{c}"; shutil.rmtree(d, ignore_errors=True); shutil.copytree(w.root / c / ".git/tessera", d); saved[c] = d
        elif kind == "rewind" and len(heads.get(key, ())) > 1 and w.head(key): w.rewind(key, rng.choice(heads[key][:-1]))
        elif kind == "delete" and w.head(key): w.delete(key)
        elif kind == "fresh" and fresh < 2: fresh += 1; w.clone(f"d{fresh}"); w.mint(f"d{fresh}", key)
        elif kind == "reset": w.button(c, key, "ledger", "reset", key, *(["--floor", str(max(rng.randint(1, 9), truth.read(w).greatest(key)))] if rng.random() < .4 or not w.head(key) else []))
        elif kind == "purge" and cur == "main" and "purged" not in w.flags:
            w.flags.add("purged"); r = w.purge(c, "dec"); undo = re.findall(r"then (tessr ledger reset .*)", r.out); w.redeclare(c)
        elif kind == "clear" and cur == "main" and "cleared" not in w.flags:
            w.flags.add("cleared"); w.clear(c); w.git(c, "revert", "--no-edit", "HEAD", check=False); w.redeclare(c); [w.pull(x) for x in w.names if x != c]
        elif kind == "undo":
            r = w.sh(c, undo.pop()) if undo else w.run(c, "ledger", "reset", "dec", "--plan")
            for n in r.nexts:
                if "git push" in n: w.sh(c, n[n.index("git push"):])
        elif kind == "kill": w.kill_at(c, rng.randint(1, 90)); w.mint(c, key); w.unfault(c)
        elif kind == "gitfault": w.fault(c, rng.choice(["fail", "lost", "stop", "stopafter", "late"]), rng.choice(["push", "fetch"]), rng.randint(1, 2)); w.mint(c, key); w.unfault(c)
    c = rng.choice(w.names)                                           # at the end one clone's work must go on
    if w.git(c, "branch", "--show-current") == "main": w.pull(c); (w.root / c / ".git/MERGE_HEAD").exists() and w.git(c, "merge", "--abort"); must(w, c, "mint", keys[0], w.title())
    else: must_validate(w, c)
