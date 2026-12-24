from h9 import *
import h9
def case(f):
    if __name__ == "__main__" and (not only or f.__name__ in only):
        print("####", f.__name__, "|", (f.__doc__ or "").strip(), flush=True)
        try: f()
        except Exception as e: import traceback; print("!!"); traceback.print_exc(limit=5, file=sys.stdout)
def run(r, line, show=True):
    q = subprocess.run(["bash", "-c", line], cwd=r.p, env=r.env, capture_output=True, text=True)
    if show: print(f"  $ {line} -> {q.returncode}", *["\n       " + l[:200] for l in (q.stdout + q.stderr).splitlines()[:9]])
    return q
@case
def merge_conflict():
    """both sides rewrite REC-1 at the same lines, the side moving the cited section; settled ours, theirs, mixed; a.md is in neither side"""
    for how in ("--ours", "--theirs", "mixed"):
        r = mk("mf", {"a.md": "See REC-1.1.\n"}); r.git("checkout", "-q", "-b", "side"); r.write({"docs/adr/REC-1.md": rec(1, X, A)}); r.commit("side"); r.git("checkout", "-q", "main"); r.write({"docs/adr/REC-1.md": rec(1, A, ("Why", "Delta words."))}); r.commit("main")
        q = merge(r, "side"); print(" ", how, "merge", q.returncode)
        if how == "mixed": r.write({"docs/adr/REC-1.md": rec(1, ("Why", "Delta words."), A)})
        else: r.git("checkout", how, "docs/adr/REC-1.md")
        r.git("add", "-A"); go(r, "settled"); print("  HEAD", full(r, "HEAD")); r.close()
@case
def merge_line_from_side():
    """a.md identical on both sides, its line written on both; the section moved on one before it was written there"""
    r = mk("ml", {}); r.git("checkout", "-q", "-b", "side"); r.write({"docs/adr/REC-1.md": rec(1, X, A)}); r.commit("s1"); r.write({"a.md": "See REC-1.1.\n"}); r.commit("side cites Other")
    r.git("checkout", "-q", "main"); r.write({"a.md": "See REC-1.1.\n", "docs/adr/REC-1.md": rec(1, A, ("Why", "q"))}); r.commit("main cites Notes"); q = merge(r, "side"); print("  merge", q.returncode)
    r.git("checkout", "--ours", "docs/adr/REC-1.md"); r.git("add", "-A"); go(r, "settled ours: nothing changes but the parents"); print("  HEAD", full(r, "HEAD")); r.close()
@case
def conflict_marker():
    """an old conflict marker in an untouched file; a new one"""
    m = "<<<<<<< a\nx\n=======\ny\n>>>>>>> b\n"; r = mk("cm", {"z.txt": "1\n"}); r.write({"c.md": m}); r.commit("old"); r.write({"z.txt": "2\n"}); r.git("add", "-A"); go(r, "other file"); r.write({"c.md": m + "more\n"}); r.git("add", "-A"); go(r, "that file"); r.close()
@case
def conf_with_docs():
    """a key, a relocation, a declaration, a form, beside documents and an old finding"""
    r = mk("cd", {"o.md": "See REC-9.\n", "a.md": "See REC-1.1.\n"}); c = r.read(REG)
    r.write({REG: c.replace('title = "D"', 'title = "E"'), "docs/adr/REC-1.md": rec(1, X, A, B)}); r.git("add", "-A"); go(r, "title and a section moved"); r.git("reset", "-q", "--hard")
    r.write({REG: c.replace('prefix = "REC"', 'prefix = "DEC"')}); r.git("add", "-A"); go(r, "prefix alone"); r.git("reset", "-q", "--hard")
    r.write({REG: c.replace('syntax = "{label}. "', 'syntax = "{label}) "')}); r.git("add", "-A"); go(r, "form alone, files keep theirs"); r.git("reset", "-q", "--hard")
    r.write({REG: c.replace('path = "docs/adr"', 'path = "docs/dec"')}); r.git("mv", "docs/adr", "docs/dec"); r.git("add", "-A"); go(r, "relocation with its files"); r.git("reset", "-q", "--hard"); r.git("clean", "-fdq")
    P = '[registries.plans]\nprefix = "PLAN"\ntitle = "P"\ncounter_start = 1\n[registries.plans.storage]\nkind = "directory"\npath = "docs/plans"\n'
    r.write({REG: c + P, "docs/plans/PLAN-1.md": "# P\n", "b.md": "See PLAN-1 and PLAN-3.\n", "a.md": "See REC-1.1 and PLAN-1.\n"}); r.git("add", "-A"); go(r, "declaration, its files, a citation of none"); r.write({"b.md": "See PLAN-1.\n"}); r.git("add", "-A"); go(r, "corrected"); r.t("setup", "converge"); print("  HEAD", full(r, "HEAD"))
    r.git("rm", "-qr", "docs/plans"); r.write({REG: c, "b.md": "x\n"}); r.git("add", "-A"); go(r, "the declaration removed with its files; a.md still cites PLAN-1"); r.close()
@case
def scope():
    """a foreign Scope: its Entry retired and renamed there; commits here that touch nothing of it, touch the citing file, declare or drop the scope"""
    L = R({REG: cf(names=False).replace('name = "x"', 'name = "lib"\nscope = "lib"').replace("REC", "LIB"), "docs/adr/LIB-1.md": rec(1, A, B).replace("REC", "LIB")}, False, "lib"); url = L.root / "pub.git"; 
    def pub(): shutil.rmtree(url, ignore_errors=True); subprocess.run(["git", "clone", "-q", "--mirror", str(L.p), str(url)], check=True)
    pub(); r = mk("sc", {"a.md": "See lib::LIB-1.1.\n", "z.txt": "1\n"}, extra=f'[scopes.lib]\nurl = "{url}"\n'); run(r, "tessr system fetch"); print("  HEAD", full(r, "HEAD"))
    L.write({"docs/adr/LIB-1.md": rec(1, X, A, B).replace("REC", "LIB")}); L.commit("moved"); pub(); run(r, "tessr system fetch"); print("  HEAD", full(r, "HEAD"))
    r.write({"z.txt": "2\n"}); r.git("add", "-A"); go(r, "innocent"); r.write({REG: r.read(REG).replace('title = "D"', 'title = "E"')}); r.git("add", "-A"); go(r, "innocent key"); r.write({"a.md": "See lib::LIB-1.1.\nmore\n"}); r.git("add", "-A"); go(r, "the citing file"); r.git("reset", "-q", "--hard")
    r.write({IGN: ig(("E-CITE-STALE", "a.md", "lib::LIB-1.1", 1))}); r.git("add", "-A"); go(r, "an item for it"); print("  HEAD", full(r, "HEAD")); r.write({REG: re.sub(r'\[scopes.lib\]\nurl.*\n', "", r.read(REG))}); r.git("add", "-A"); go(r, "the scope dropped"); r.git("reset", "-q", "--hard")
    L.write({"docs/adr/LIB-1.md": rec(1, A, B).replace("REC", "LIB")}); L.commit("back"); pub(); run(r, "tessr system fetch"); print("  HEAD", full(r, "HEAD")); r.write({"z.txt": "3\n"}); r.git("add", "-A"); go(r, "innocent, the item stale by a fetch"); r.close(); L.close()
@case
def drafts():
    """drafting: mint, cite, remove, validate; each commit under the hook"""
    r = mk("dr", {}, True); r.git("push", "-q", "origin", "main"); r.git("checkout", "-q", "-b", "t"); run(r, "tessr draft start", False); r.git("add", "-A"); go(r, "drafting"); m = run(r, 'tessr mint adr "New"', False).stdout; i = re.search(r"REC-draft-\w+-\d+", m)[0]; f = f"docs/adr/{i}.md"; r.write({f: r.read(f) + "\n## 1. One\n\nfirst\n\n## 2. Two\n\nsecond\n", "b.md": f"See {i}.2.\n", "c.md": f"See {i}.\n"}); r.git("add", "-A"); go(r, "minted and cited")
    r.write({f: r.read(f).replace("\n## 2. Two\n\nsecond\n", "")}); r.git("add", "-A"); go(r, "section 2 gone"); r.git("reset", "-q", "--hard"); r.write({f: r.read(f).replace("## 1. One\n\nfirst\n\n## 2. Two\n\nsecond", "## 1. Two\n\nsecond\n\n## 2. One\n\nfirst")}); r.git("add", "-A"); go(r, "sections exchanged"); r.git("reset", "-q", "--hard")
    r.git("rm", "-q", f); go(r, "draft's file removed"); r.git("reset", "-q", "--hard"); r.git("mv", f, "docs/adr/new.md"); go(r, "draft's file renamed"); r.git("reset", "-q", "--hard"); t = r.read(MOV); r.write({MOV: "".join(l for l in t.splitlines(True) if i not in l)}); r.git("add", "-A"); go(r, "its line taken back"); r.git("reset", "-q", "--hard")
    r.git("push", "-q", "-u", "origin", "t"); q = run(r, "tessr draft stop --plan"); d = re.search(r"tessr draft stop --digest \S+", q.stdout + q.stderr)
    if d: run(r, d[0]); r.git("add", "-A"); go(r, "validated"); print("  HEAD", full(r, "HEAD"))
    r.close()
@case
def released():
    """the count of a list, history and exclude with an item, in one commit with a document"""
    r = mk("re", {"a.md": "See REC-9.\n\nSee REC-9 too.\n", "z.txt": "1\n"}); r.write({IGN: ig(("E-CITE-UNKNOWN", "a.md", "REC-9", 2))}); r.git("add", "-A"); go(r, "items alone")
    r.write({"a.md": "See REC-9.\n\nnone.\n"}); r.git("add", "-A"); go(r, "one cleared, the count kept"); r.write({IGN: ig(("E-CITE-UNKNOWN", "a.md", "REC-9", 1))}); r.git("add", "-A"); go(r, "and lowered"); c = r.read(REG)
    r.write({REG: c + '[citations]\nhistory = ["a.md"]\n', IGN: None}); r.git("add", "-A"); go(r, "history in place of the item, one commit"); r.git("reset", "-q", "--hard"); r.write({REG: c + '[citations]\nhistory = ["a.md"]\n'}); r.git("add", "-A"); go(r, "history alone, the item left"); r.git("reset", "-q", "--hard")
    r.write({REG: c + '[citations]\ndebt = ["a.md"]\n', IGN: None}); r.git("add", "-A"); q = go(r, "debt in place of the item, one commit"); r.close()
@case
def follow_debt():
    """the next: of a renamed debt file followed"""
    r = mk("fo", {"d.md": "See REC-9.\n"}, cite='debt = ["d.md"]\n'); r.git("mv", "d.md", "d2.md"); go(r, "rename"); run(r, "tessr setup detect"); r.git("add", "-A"); go(r, "after setup detect"); r.write({"d2.md": "See REC-1.\n"}); r.git("add", "-A"); go(r, "paid"); run(r, "tessr fix"); r.git("add", "-A"); go(r, "after fix"); print("  HEAD", full(r, "HEAD")); r.close()
@case
def clears_link():
    """the file a debt file, and an ignored link, missed is added"""
    r = mk("cl", {"d.md": "A [l](t.md) x.\n", "e.md": "A [l](t.md) x.\n", "z.txt": "1\n"}, cite='debt = ["d.md"]\n'); r.write({IGN: ig(("E-LINK-TARGET", "e.md", None, 1))}); r.git("add", "-A"); print("  HEAD staged", full(r)); go(r, "item"); r.write({"t.md": "# T\n"}); r.git("add", "-A"); go(r, "t.md added"); run(r, "tessr fix"); r.git("add", "-A"); go(r, "after fix"); r.write({IGN: None}); r.git("add", "-A"); go(r, "after the item's next"); r.close()
@case
def adopt_hook():
    """policy.adopt_on_commit: an adoption by the hook, beside an old finding, and where the citation is of the number to come"""
    r = mk("ah", {"o.md": "See REC-9.\n"}, True, extra="[policy]\nadopt_on_commit = true\n"); r.write({"docs/adr/new.md": "# New\n\nSee REC-1.\n"}); r.git("add", "-A"); go(r, "a new document"); print("  HEAD", full(r, "HEAD")); r.close()
@case
def scope2():
    """the foreign section goes: innocent commits, an item, then the foreign repair makes the item stale without any commit here"""
    L = R({REG: cf(names=False).replace('name = "x"', 'name = "lib"\nscope = "lib"').replace("REC", "LIB"), "docs/adr/LIB-1.md": rec(1, A, B).replace("REC", "LIB")}, False, "lib"); url = L.root / "pub.git"; 
    def pub(): shutil.rmtree(url, ignore_errors=True); subprocess.run(["git", "clone", "-q", "--mirror", str(L.p), str(url)], check=True)
    pub(); r = mk("sc", {"a.md": "See lib::LIB-1.2.\n", "e.md": "See lib::LIB-1.2.\n", "z.txt": "1\n", REG: cf(extra=f'[scopes.lib]\nurl = "{url}"\n', cite='debt = ["e.md"]\n')}, extra=f'[scopes.lib]\nurl = "{url}"\n'); run(r, "tessr system fetch", False); print("  HEAD", full(r, "HEAD"))
    L.write({"docs/adr/LIB-1.md": rec(1, A).replace("REC", "LIB")}); L.commit("cut"); pub(); run(r, "tessr system fetch", False); print("  HEAD", full(r, "HEAD"))
    r.write({"z.txt": "2\n"}); r.git("add", "-A"); go(r, "innocent"); r.write({REG: r.read(REG).replace('title = "D"', 'title = "E"')}); r.git("add", "-A"); go(r, "innocent key"); r.write({"a.md": "See lib::LIB-1.2.\nmore\n"}); r.git("add", "-A"); go(r, "the citing file"); r.git("reset", "-q", "--hard")
    c = r.read(REG); r.write({REG: c.replace(f'[scopes.lib]\nurl = "{url}"\n', "")}); r.git("add", "-A"); go(r, "the scope dropped"); r.git("reset", "-q", "--hard")
    r.write({REG: c.replace('["e.md"]', '["e.md", "a.md"]')}); r.git("add", "-A"); go(r, "debt for it"); print("  HEAD", full(r, "HEAD"))
    L.write({"docs/adr/LIB-1.md": rec(1, A, B).replace("REC", "LIB")}); L.commit("back"); pub(); run(r, "tessr system fetch", False); print("  HEAD", full(r, "HEAD")); r.write({"z.txt": "3\n"}); r.git("add", "-A"); go(r, "innocent, the entry stale by a fetch"); r.close(); L.close()
@case
def names_more():
    """a name in an untouched file: retired and dropped; renamed; the row moved to the other file; a directive over it; TERM ids"""
    r = mk("nm", {"docs/n1.md": NH + "| Rod | x |\n| Bolt | y |\n", "b.md": "The Rod turns.\n", "c.md": "A Rod. <!-- tessr:ignore quoted -->\n", "d.md": "See TERM-1.\n"}); print("  HEAD", full(r, "HEAD"))
    r.write({"docs/n1.md": NH + "| Bolt | y |\n", "docs/n2.md": NH + "| Rod | x |\n"}); r.git("add", "-A"); go(r, "the row moved to n2"); r.write({"docs/n2.md": NH}); r.git("add", "-A"); go(r, "row gone"); r.git("reset", "-q", "--hard")
    r.write({"docs/n2.md": NH + "| Shaft | x |\n"}); r.git("add", "-A"); go(r, "renamed in place"); r.git("reset", "-q", "--hard"); r.t("retire", "TERM-1", "--force"); print("  retired; HEAD", full(r, "HEAD")); r.write({"docs/n2.md": NH}); r.git("add", "-A"); go(r, "retired, row gone"); r.git("reset", "-q", "--hard"); r.write({"docs/n1.md": NH + "| Bolt | new words |\n"}); r.git("add", "-A"); go(r, "another row edited"); r.close()
@case
def file_registry():
    """a File registry: a row cited elsewhere removed, renumbered, its section gone, its text moved to another row"""
    F = '[registries.rules]\nprefix = "RUL"\ntitle = "R"\ncounter_start = 1\n[registries.rules.storage]\nkind = "file"\npath = "docs/rules.md"\n[registries.rules.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n[registries.rules.document]\nkind = "markdown"\n[[registries.rules.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
    t = "# R\n\n## RUL-1 — One\n\nx\n\n### 1. Notes\n\nalpha\n\n### 2. Scope\n\nbeta\n\n## RUL-2 — Two\n\ny\n"; r = mk("fr", {"docs/rules.md": t, "a.md": "See RUL-1.1, RUL-2.\n", "o.md": "See RUL-7.\n"}, extra=F)
    for w, n in (("row 2 gone", t[:t.index("## RUL-2")]), ("sections exchanged", t.replace("1. Notes\n\nalpha", "1. Scope\n\nbeta", 1).replace("2. Scope\n\nbeta", "2. Notes\n\nalpha", 1)), ("row 1 twice", t + "\n## RUL-1 — Again\n\nz\n"), ("an unregistered row", t + "\n## RUL-3 — Three\n\nz\n"), ("a line of prose above", t.replace("# R\n", "# R\n\nwords\n")), ("the rows exchanged", "# R\n\n" + t[t.index("## RUL-2"):] + "\n" + t[t.index("## RUL-1"):t.index("## RUL-2")])):
        r.write({"docs/rules.md": n}); r.git("add", "-A"); go(r, w); r.git("reset", "-q", "--hard", "HEAD") if "prose" not in w else None
    r.close()
