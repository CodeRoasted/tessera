import subprocess,sys,re,os
B="/tmp/claude-0/s/575538055764/scratchpad/judge-rule/mut"; H=B+"/src/tessr/citations/foreign_history.py"
F=[
("relink lines written in a former prefix are not read",'if current(entry_id) == parsed.entry_id','if entry_id == parsed.entry_id'),
("section lines written in a former prefix are not read",'if current(step.source) == offer.address)\n','if step.source == offer.address)\n'),
("titles compared as written, links not masked",'Section(granted(node.identity), node.rooted_body','Section(granted(node.title), node.rooted_body'),
("titles not read through the Ledger's map",'granted = self.source.granted\n','granted = str\n'),
("bodies compared as written, not rooted",'node.rooted_body, granted(node.title), node.body','node.body, granted(node.title), node.body'),
("a line's body compared with the rooted one",'granted(node.title), node.body,\n','granted(node.title), node.rooted_body,\n'),
("Addresses compared with their case",'address = question.offer.address.lower()','address = question.offer.address'),
("a symbolic link is a document",'after if new.startswith("100") else None','after if new != "000000" else None'),
("an exact move followed to where it went alone",'for ends, others in ((gone[held], come[held]), (come[held], gone[held])):','for ends, others in ((gone[held], come[held]),):'),
("an exact move followed to where it came from alone",'for ends, others in ((gone[held], come[held]), (come[held], gone[held])):','for ends, others in ((come[held], gone[held]),):'),
("exact moves read against the first parent alone",'for commit, parent in commits]','for commit, parent in commits[:1]]'),
("a former prefix's form does not stop the proof",'if held and any(form != now for form in forms):','if held and any(form != now for prefix, form in declared[state[0]] if prefix == question.registry.prefix):'),
("the storage said before the sections",'if otherwise is not None and not versions:','if otherwise is not None:'),
("the tip's folder alone",'if prefix in _prefixes(question) and isinstance(form[-1], str))}','if False)}'),
("a Registry at the repository's root",'(locator if folder == ROOT else f"{folder}/{locator}", None)','(f"{folder}/{locator}", None)'),
("rows headed in a former prefix not read",'registry.slugs, registry.former)','registry.slugs)'),
("a row's version named by its whole file",'(self.git.object_oid("blob", text), version))','(oid, version))'),
("versions compared at one path alone",'pairs.update((old, new) for old in held[before] for new in held[after])','pairs.update((old, new) for place, a in stands[before].items() for b in [stands[after].get(place)] if b for old, _ in texts.get((question.offer, a, place[1]), []) for new, _ in texts.get((question.offer, b, place[1]), []) if old in held[before] and new in held[after])'),
("a confirm line read both ways",'or (old.named, new.named, old.recorded) in confirmed)','or (old.named, new.named, old.recorded) in confirmed or (new.named, old.named, new.recorded) in confirmed)'),
("a merge compared with its first parent alone",'for parent in parents:\n                    if self.states','for parent in parents[:1]:\n                    if self.states'),
("a large file passed over",'raise _Unread(f"it holds a file of more than {CONTENT_BYTES >> 20} MB")','out.read(int(size) + 1); continue'),
("a rewritten history passes",'{offer: why or rewritten for','{offer: why for'),
("relink lines not read",'for _, entry_id, path in view.moves().relink_lines:','for _, entry_id, path in ():'),
("step 2 compares the title alone where the body is empty",'if (new.title, new.body) in before.elsewhere or','if not new.empty and (new.title, new.body) in before.elsewhere or'),
("the elsewhere of step 2 leaves out nested sections",'if other != address)))','if other != address and other.count(".") <= address.count("."))))'),
]
T=lambda i: ["tests/citations/test_foreign_history_rule.py"] if i not in (20,21) else ["tests/citations/test_foreign_history_read.py","-k","not hangs and not signals and not killed"]
if __name__=="__main__":
    env={**os.environ,"PATH":"/opt/tv/bin:"+os.environ["PATH"],"PYTHONPATH":B+"/src"}
    src=open(H).read()
    for i,(n,a,b) in enumerate(F):
        if len(sys.argv)>1 and str(i) not in sys.argv[1:]: continue
        if src.count(a)!=1: print(i,"NOT APPLIED",n,src.count(a),flush=True); continue
        open(H,"w").write(src.replace(a,b))
        try:
            r=subprocess.run(["timeout","400","pytest","-x","-q","-p","no:cacheprovider","-n","6","--dist","worksteal","--tb=line","-rf",
              *T(i)],cwd=B,env=env,capture_output=True,text=True)
        finally: open(H,"w").write(src)
        red=[l[:170] for l in r.stdout.splitlines() if l.startswith("FAILED")]
        print(i,"RED" if red else "SURVIVES",n,"|",r.stdout.splitlines()[-1:],*red[:2],sep="  ",flush=True)
