import subprocess,sys,os
R="/tmp/claude-0/s/575538055764/scratchpad/j3-rule"; B=R+"/mut"; X=R+"/x/src/tessr/"; Y=B+"/src/tessr/"
H="citations/foreign_history.py"; O="documents/forms.py"
F=[
("F1 a folder list that does not parse ends early",H,'        if end != len(data):\n            raise EOFError(CUT_SHORT)\n\n    # -- what the',"\n    # -- what the"),
("F2 a file that takes a link's place does not come",H,'''                if mode.startswith(b"100"):
                    files.pop''','''                if not mode.endswith(b"40000"):
                    files.pop'''),
("F3 two folders of one change known at one place",H,"                        above[before, after] = []\n                        deeper.append((before, after))\n                    above[before, after].append((name, pair))","                        above[before, after] = [(name, pair)]\n                        deeper.append((before, after))"),
("F4 one pair of folder lists kept for each step",H,"is not None and pair not in pairs:","is not None and not pairs:"),
("F5 a document with an unread label is passed over",H,"                if None in found:\n","                if False:\n"),
("F6 label naming another entry not unread",O,'''or move the {place} to {other}", True))''','''or move the {place} to {other}"))'''),
("F7 two anchors on a heading not unread",O,'''f"{tokens[-2].group(0)} {token.group(0)}", True))''','''f"{tokens[-2].group(0)} {token.group(0)}"))'''),
("F8 two anchors on an item not unread",O,'''f"{token.group(0)} {tokens[1].group(0)}", True))''','''f"{token.group(0)} {tokens[1].group(0)}"))'''),
("F9 default address equal to a label's not unread",O,'''so that its address differs from {label.address}",
                                       True))''','''so that its address differs from {label.address}"))'''),
("F10 rows read without the prefixes of the keys",H,"(*registry.former, *ids)","registry.former"),
("F11 rows not read as texts",H,", (NO_PREFIX, ()))",")"),
("F12 a Ledger list that does not parse is empty",H,'''                if rows is None:
                    raise ValueError("a list of its Ledger cannot be read")
                for row in rows:''','''                for row in rows or ():'''),
("F13 folders that come or go whole not compared",H,"            if before != after:\n                yield name","            if before and after and before != after:\n                yield name"),
("F14 folder of the configuration not normalised",H,'posixpath.normpath(path) if isinstance(path, str) else ""','path if isinstance(path, str) else ""'),
("F15 a path with a carriage return is asked",H,'"\\n" in path or "\\r" in path','"\\n" in path'),
("F16 a path under another read is asked",H,''' or any(
                path[:end.start()] in at for path in at for end in re.finditer("/", path)):''',''':'''),
("F17 a row key given twice passes",H,"                    here *= 2\n","                    pass\n"),
("F18 places of one content past the bound cut",H,"                    if len(moves[oid][gone]) > PLACES:\n                        raise _Unread(PAST_LIMITS)","                    if len(moves[oid][gone]) > PLACES:\n                        moves[oid][gone].pop()"),
]
K={"F1":"cut or list or limit or halve or whole","F4":"branch or merge or exact or random","F5":"label or anchor or two_rules or matches","F6":"label or names or another","F7":"anchor or label","F8":"anchor or label","F9":"default or label or unlabelled or anchor",
"F10":"row or heading or prefix","F11":"row or heading or prefix","F12":"ledger or list or parse or read","F13":"exact or folder or path or branch","F14":"folder or configuration or declared","F15":"carriage or limits","F16":"limits or under","F17":"twice or key","F18":"limits or places or thousand or bound"}
if __name__=="__main__":
    env={**os.environ,"PATH":"/opt/tv/bin:"+os.environ["PATH"],"PYTHONPATH":B+"/src"}
    for n,f,a,b in F:
        if len(sys.argv)>1 and n.split()[0] not in sys.argv[1:]: continue
        src=open(X+f).read()
        if src.count(a)!=1: print("NOT APPLIED",n,src.count(a),flush=True); continue
        if os.environ.get("DRY"): print("ok",n); continue
        open(Y+f,"w").write(src.replace(a,b))
        try: r=subprocess.run(["timeout","560","pytest","-x","-m","not slow","-q","-p","no:cacheprovider","-n","6","--dist","worksteal","--tb=line","-rf","-k",f"(({K[n.split()[0]]}))" if not os.environ.get("ALL") else "test",*(os.environ.get("T") or "tests/citations/test_foreign_history_rule.py tests/citations/test_foreign_history_read.py tests/documents/test_forms.py").split()],cwd=B,env=env,capture_output=True,text=True)
        finally: open(Y+f,"w").write(src)
        red=[l.split("::")[-1][:170] for l in r.stdout.splitlines() if l.startswith("FAILED")]
        print("RED     " if red else "SURVIVES",n,"|",r.stdout.splitlines()[-1:],*red[:2],sep="  ",flush=True)
