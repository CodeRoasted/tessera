import sys,json,re,collections,subprocess,glob,html,os
sys.path.insert(0,sys.argv[2]); import shallow
files=sorted(f for f in glob.glob(sys.argv[1],recursive=True) if os.path.isfile(f))
out=subprocess.run(["node",sys.argv[2]+"/oracle_adoc.js",sys.argv[3],*files],capture_output=True,text=True)
if out.returncode: print(out.stderr[-800:])
c=collections.Counter(); bad=[]; norm=lambda x:re.sub(r"\W+","",html.unescape(re.sub(r"<[^>]*>","",x or "")))
clean=lambda x:norm(re.sub(r"(?:link:|https?:)[^\[\s]*\[([^\]]*)\]",r"\1",x))
for l in out.stdout.splitlines():
    r=json.loads(l); s=open(r["f"],encoding="utf-8").read(); t,h,lit=shallow.adoc(s); c["files"]+=1
    ot=norm(r.get("title")); c["title same"]+= ot==(clean(t[1]) if t else "")
    if ot!=(clean(t[1]) if t else ""): bad.append((r["f"][-40:],"TITLE",r.get("title"),t))
    o=[(norm(x[2]),x[1]) for x in r["heads"]]; m=[(clean(x),lv) for _,lv,x in h if lv>1 or not t or x!=t[1]]
    co,cm=collections.Counter(a for a,_ in o),collections.Counter(a for a,_ in m)
    c["heads oracle"]+=len(o); c["missed"]+=sum((co-cm).values()); c["extra"]+=sum((cm-co).values()); c["files differ"]+= co!=cm
    if co!=cm: bad.append((r["f"][-40:],list(co-cm)[:3],list(cm-co)[:3]))
    c["lit oracle"]+=sum(x[1] for x in r["lit"]); c["lit shallow"]+=len(lit)
    for x in re.finditer(r"\bJEP-\d+",s):
        c["JEP-N"]+=1; c["  in literal"]+= (s.count("\n",0,x.start())+1) in lit
        ln=s[s.rfind("\n",0,x.start())+1:x.start()]; c["  in // comment line"]+= ln.lstrip().startswith("//"); c["  own title line"]+= s.count("\n",0,x.start())==0
print(dict(c)); [print(b) for b in bad[:25]]
