"""Every `next:` the hook prints followed as printed, by family, until the commit passes: commands run as they stand, a --plan then its act, steps in words made by `hand`."""
import h9
from h9 import *
SH = '[registries.adr.shape]\n'
h9.__name__ = '__main__'
def follow(r, what, hand=None, rounds=6, clean=True):
    """hand: {substring of the next: a function that does the step in words}"""
    print(f"  == {what}"); seen = set()
    for i in range(rounds):
        r.git("add", "-A"); q = subprocess.run(["git", "commit", "-m", what], cwd=r.p, env=r.env, capture_output=True, text=True); out = q.stdout + q.stderr
        errs = [re.match(r"tessr: error\[(\S+)\]: (\S+?):? ", l) for l in out.splitlines() if "error[" in l]; nx = [l.strip()[6:] for l in out.splitlines() if l.strip().startswith("next: ") and "draft stop" not in l]
        print(f"     commit {q.returncode}", [m[1] + " " + m[2] for m in errs if m][:5]);
        if not q.returncode or "nothing to commit" in out: break
        did = False
        for n in dict.fromkeys(nx):
            print("       next:", n[:230])
            for k, f in (hand or {}).items():
                if k in n: print("       -- by hand:", k, "->", f(n)); did = True; break
            else:
                m = re.findall(r"tessr (?:fix|adopt|sync|relink|retire|setup|system|registry|check|mint)\b[^;,()]*", n)
                m = [x for x in m if "<" not in x]
                if not m: continue
                cmd = m[0].strip(); did = True; a = subprocess.run(["bash", "-c", cmd], cwd=r.p, env=r.env, capture_output=True, text=True); print(f"       $ {cmd} -> {a.returncode}", (a.stdout + a.stderr).strip().replace("\n", " | ")[:330])
                if "--plan" in cmd: act = cmd.replace(" --plan", ""); a = subprocess.run(["bash", "-c", act], cwd=r.p, env=r.env, capture_output=True, text=True); print(f"       $ {act} -> {a.returncode}", (a.stdout + a.stderr).strip().replace("\n", " | ")[:200])
        if not did: print("       ?? nothing to run"); break
        key_ = (r.git("write-tree"), tuple(nx)); 
        r.git("add", "-A"); k2 = r.git("write-tree")
        if (k2, tuple(nx)) in seen: print("       ?? ROUND IN CIRCLES"); break
        seen.add((k2, tuple(nx)))
    print("     then full HEAD:", full(r, "HEAD")); clean and (r.git("reset", "-q", "--hard"), r.git("clean", "-fdq"))
def run(r, c): q = subprocess.run(["bash", "-c", c], cwd=r.p, env=r.env, capture_output=True, text=True); return f"$ {c} -> {q.returncode} " + (q.stdout + q.stderr).replace("\n", " | ")[:260]
def w(r, **f): return lambda n: r.write({k: v for k, v in f.items()}) or "done"
@case
def cite():
    r = mk("f1", {"a.md": "See REC-1.1 and REC-1.\n", "b.md": "See REC-1.2.\n", "o.md": "See REC-9.\n"})
    r.write({"docs/adr/REC-1.md": rec(1, X, A, B)}); follow(r, "sections moved")
    r.write({"docs/adr/REC-1.md": rec(1, X, ("Notes two", "Alpha body, wholly."), B)}); follow(r, "retitled and rewritten", {"if the section moved": lambda n: run(r, "tessr fix confirm REC-1.2")})
    r.write({"docs/adr/REC-1.md": rec(1, X)}); follow(r, "two sections removed", {"tessr fix renumber": lambda n: r.write({"a.md": "See REC-1.\n", "b.md": "x\n"}) or "citations dropped"})
    r.git("rm", "-q", "docs/adr/REC-1.md"); follow(r, "the document removed", {"tessr retire": lambda n: run(r, "tessr retire REC-1 --force") , "": lambda n: r.write({"a.md": "none\n"}) or "a.md cleared"}); r.close()
@case
def lists():
    def item(r): return lambda n: r.write({IGN: None}) or "item removed"
    r = mk("f2", {"a.md": "See REC-1.1.\n"}); r.write({"docs/adr/REC-1.md": rec(1, X, A)}); r.commit("moved"); r.write({IGN: ig(("E-CITE-STALE", "a.md", "REC-1.1", 1))}); r.commit("item"); print(full(r, "HEAD"))
    r.write({"docs/adr/REC-1.md": rec(1, X, ("Rew", "Else."))}); follow(r, "the ignored one turned", {"remove the item": item(r), "if the section moved": lambda n: run(r, "tessr fix confirm REC-1.1")}); r.close()
    r = mk("f3", {"a.md": "See REC-9.\n"}, cite='debt = ["a.md"]\n'); r.write({IGN: ig(("E-CITE-UNKNOWN", "a.md", "REC-9", 1))}); follow(r, "an item over debt")
    r.write({REG: r.read(REG).replace('debt = ["a.md"]', 'debt = ["a.md"]\nexclude = ["a.md"]')}); follow(r, "exclude over debt"); r.close()
    r = mk("f4", {"a.md": "See REC-9.\n", "b.md": "x\n"}); r.write({REG: r.read(REG) + '[citations]\ndebt = ["a.md"]\n', "a.md": "See REC-9.\nmore\n"}); 
    follow(r, "debt beside an edit of its file", {"alone": lambda n: (r.git("reset", "-q"), r.git("add", REG), run(r, "git commit -qm lists; git add -A"))[-1], "correct the id": lambda n: "(debt will take it)"}); r.close()
@case
def branch_lists():
    r = mk("f5", {"a.md": "See REC-9.\n", "b.md": "x\n"}); r.git("checkout", "-q", "-b", "t"); r.write({IGN: ig(("E-CITE-UNKNOWN", "a.md", "REC-9", 1))}); follow(r, "an item on a branch"); r.write({"b.md": "y\n"}); follow(r, "next commit, another file"); print("  full", full(r, "HEAD"))
    r.write({"a.md": "See REC-9.\nmore\n"}); follow(r, "then the item's file", {"correct": lambda n: r.write({"a.md": "See REC-1.\nmore\n"}) or "corrected", "remove the item": lambda n: r.write({IGN: None}) or "item removed"}); r.close()
@case
def entries():
    r = mk("f6", {"a.md": "See REC-1.1.\n", "l.md": "A [l](docs/adr/REC-1.md) x.\n"}); r.write({"docs/adr/new.md": "# New\n"}); follow(r, "a new document")
    r.git("mv", "docs/adr/REC-1.md", "docs/adr/one.md"); r.write({"docs/adr/one.md": r.read("docs/adr/one.md") + "\nmore\n"}); follow(r, "moved and edited", {"correct the link": lambda n: r.write({"l.md": "A [l](docs/adr/one.md) x.\n"}) or "link corrected", "to bind it": lambda n: run(r, "tessr relink REC-1 docs/adr/one.md")})
    r.git("mv", "docs/adr/REC-2.md", "docs/adr/two.md"); r.write({"docs/adr/REC-2.md": "# Another\n"}); follow(r, "moved, its place taken"); r.write({"docs/adr/TWO.md": "# Twin\n"}); follow(r, "a case twin", {"": lambda n: r.git("mv", "docs/adr/TWO.md", "docs/adr/other.md") or "renamed"}); r.close()
@case
def names():
    r = mk("f7", {"docs/n1.md": NH + "| Rod | x |\n", "b.md": "The Rod turns.\n", "c.md": "A Rod. <!-- tessr:ignore q -->\n"}); r.write({"docs/n2.md": NH + "| Shaft | x |\n"}); follow(r, "a new name"); r.write({"docs/n2.md": NH + "| Shaft | x |\n| Rod | y |\n"}); follow(r, "a name twice", {"": lambda n: r.write({"docs/n2.md": NH + "| Shaft | x |\n"}) or "row removed"})
    r.write({"docs/n1.md": NH}); follow(r, "a row removed", {"restore its row": lambda n: r.write({"docs/n1.md": NH + "| Rod | x |\n"}) or "restored", "remove the directive": lambda n: "(the row comes back)"}); r.t("retire", "TERM-1", "--force"); r.write({"docs/n1.md": NH}); follow(r, "retired, then removed", {"common word": lambda n: r.write({"b.md": "The rod turns.\n"}) or "lower case", "remove the directive": lambda n: r.write({"c.md": "A rod.\n"}) or "directive removed"}); r.close()
@case
def shapes():
    r = mk("f8", {"a.md": "x\n"}, shape=SH + 'max_lines = 12\n'); r.write({"docs/adr/REC-2.md": rec(2, X) + "x\n" * 15}); follow(r, "over the cap", {"": lambda n: r.write({"docs/adr/REC-2.md": rec(2, X)}) or "shortened"}); r.write({REG: cf(shape=SH + 'max_lines = 12\n[[registries.adr.shape.fields]]\nname = "Status"\n')}); follow(r, "a field required", {"": lambda n: [r.write({p: r.read(p).replace("\n", "\n\n**Status:** a\n", 1)}) for p in ("docs/adr/REC-1.md", "docs/adr/REC-2.md") if "Status" not in r.read(p)] and "added"}); r.close()
@case
def config():
    r = mk("f9", {"a.md": "See REC-1.1.\n", "o.md": "See REC-9.\n"}); c = r.read(REG); r.write({REG: c.replace('prefix = "REC"', 'prefix = "DEC"')}); follow(r, "a prefix"); r.git("reset", "-q", "--hard")
    r.write({REG: r.read(REG).replace('path = "docs/adr"', 'path = "docs/dec"')}); follow(r, "a path, files left", {"": lambda n: run(r, "git checkout HEAD -- . && tessr registry move adr --path docs/dec")}); r.close()
@case
def merging():
    for policy in ("item", "debt"):
        r = mk("fa", {"a.md": "See REC-1.1.\n", "t.txt": "0\n"}); r.write({"docs/adr/REC-1.md": rec(1, X, A)}); r.commit("moved"); r.write({IGN: ig(("E-CITE-STALE", "a.md", "REC-1.1", 1))} if policy == "item" else {REG: r.read(REG) + '[citations]\ndebt = ["a.md"]\n'}); r.commit("accepted"); r.git("checkout", "-q", "-b", "s"); r.write({"a.md": "none\n"}); r.commit("citation gone"); r.git("checkout", "-q", "main"); r.write({"t.txt": "1\n"}); r.commit("m")
        q = merge(r, "s"); print("  ", policy, "merge", q.returncode, lines(q)); follow(r, "the merge", {"remove the item": lambda n: r.write({IGN: None}) or "item removed"}); r.close()
@case
def markers():
    r = mk("fb", {"docs/adr/REC-1.md": rec(1, A), "a.md": "See REC-1.1.\n"}); r.git("checkout", "-q", "-b", "s"); r.write({"docs/adr/REC-1.md": rec(1, X)}); r.commit("s"); r.git("checkout", "-q", "main"); r.write({"docs/adr/REC-1.md": rec(1, B, A), "a.md": "See REC-1.2.\n"}); r.commit("m"); print("  merge", merge(r, "s").returncode); follow(r, "markers committed", {"keep what each": lambda n: r.write({"docs/adr/REC-1.md": rec(1, X, A)}) or "settled", "if the section": lambda n: "(after)"}); r.close()
@case
def moves():
    r = mk("fc", {"a.md": "See REC-1.1.\n"}); r.write({"docs/adr/one.md": rec(1, A, B) + "\nmore\n", "docs/adr/REC-1.md": None}); r.git("add", "-A"); r.t("relink", "REC-1", "docs/adr/one.md"); r.commit("relinked"); print(repr(r.read(MOV)), full(r, "HEAD")); r.git("checkout", "-q", "-b", "t"); r.write({MOV: None}); follow(r, "the relink line taken back", {"to bind it": lambda n: run(r, "tessr relink REC-1 docs/adr/one.md")}); r.close()
    r = mk("fd", {"a.md": "See REC-1.1.\n"}); r.write({"docs/adr/REC-1.md": rec(1, ("Renamed", "Alpha body rewritten."), B)}); r.git("add", "-A"); print(run(r, "tessr fix confirm REC-1.1")); r.commit("confirmed"); print(full(r, "HEAD")); r.git("checkout", "-q", "-b", "t"); r.write({MOV: None}); follow(r, "the confirm line taken back", {"if the section moved": lambda n: run(r, "tessr fix confirm REC-1.1")}); r.close()
