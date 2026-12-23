import sys,glob,re,collections
sys.path.insert(0,sys.argv[2])
import shallow
from docutils import nodes,utils
from docutils.core import publish_doctree
from docutils.parsers.rst import roles,directives,Directive
class G(Directive):
    has_content=True; optional_arguments=100; final_argument_whitespace=True
    option_spec=collections.defaultdict(lambda: directives.unchanged)
    def run(self):
        c=nodes.container(); self.state.nested_parse(self.content,self.content_offset,c); return [c]
class L(Directive):
    has_content=True; optional_arguments=100; final_argument_whitespace=True
    option_spec=collections.defaultdict(lambda: directives.unchanged)
    def run(self):
        l=nodes.literal_block("\n".join(self.content),"\n".join(self.content)); l["ls"]=[o+1 for o in range(self.content_offset,self.content_offset+len(self.content))]; return [l]
used=collections.Counter()
def generic(name,raw,text,lineno,inliner,options={},content=[]):
    used[name]+=1; n=nodes.inline(raw,utils.unescape(text)); n["role"]=name; n["rawtext"]=raw; return [n],[]
import docutils.parsers.rst.roles as R
orig=R.role
def role(name,*a):
    return generic,[]
R.role=role
D=("code-block","code","sourcecode","literalinclude","highlight","productionlist","math","parsed-literal","raw")
for d in D: directives.register_directive(d,L)
for f in ("seealso","versionadded","canonical-doc","canonical-pypa-spec","canonical-typing-spec","canonical-doc","grammar-snippet","pep-banner","tab","tabs","superseded","rejected","withdrawn","note","index","toctree","function","class","method","csv-table","figure","list-table","versionchanged","doctest","testcode","py:function","deprecated","rubric","mermaid","graphviz","plot","attribute","data","module","currentmodule","only","collapse","dropdown","tab-set","tab-item","c:function","py:class","py:method","py:attribute","py:data","option","glossary"):
    directives.register_directive(f,G)
files=sorted(glob.glob(sys.argv[1]))
tot=collections.Counter(); bad=[]; badt=[]; tok=collections.Counter(); unk=collections.Counter()
for f in files:
    s=open(f,encoding="utf-8").read()
    t,h,lit=shallow.rst(s)
    dt=publish_doctree(s,settings_overrides={"report_level":5,"halt_level":6,"doctitle_xform":False,"raw_enabled":True,"file_insertion_enabled":False,"syntax_highlight":"none","input_encoding":"unicode","warning_stream":False})
    o=[]
    def walk(n,lv):
        for c in n.children:
            if isinstance(c,nodes.section): o.append((re.sub(r"\W+","",c[0].astext()),lv)); walk(c,lv+1)
            elif hasattr(c,"children"): walk(c,lv)
    walk(dt,1)
    for sm in dt.findall(nodes.system_message):
        m=re.search(r'Unknown directive type "([^"]+)"',sm.astext())
        if m: unk[m.group(1)]+=1
    role_strip=lambda x:re.sub(r"\W+","",re.sub(r":[\w:+.-]+:`(?:~|!)?([^`<]*?)(?:\s*<[^`]*>)?`",r"\1",re.sub(r"`([^`<]*?)\s*<[^`>]*>`__?",r"\1",x)))
    m=[(role_strip(x),lv) for _,lv,x in h]
    o=[(re.sub(r"\W+","",a),b) for a,b in o]
    tot["oracle heads"]+=len(o); tot["shallow heads"]+=len(m)
    co,cm=collections.Counter(a for a,_ in o),collections.Counter(a for a,_ in m)
    miss=sum((co-cm).values()); extra=sum((cm-co).values())
    tot["missed"]+=miss; tot["extra"]+=extra; tot["level only"]+= (sum((collections.Counter(o)-collections.Counter(m)).values())-miss)
    if o!=m: tot["files differ"]+=1; bad.append((f.split("/")[-1],list((co-cm))[:3],list((cm-co))[:3]))
    # roles
    want=[n for n in dt.findall(nodes.inline) if n.get("role","").lower()=="pep"]
    tot["pep roles oracle"]+=len(want)
    rx=re.compile(r"(?<![\w:]):pep:`([^`]+)`",re.S|re.I)
    alls=list(rx.finditer(s)); tot["pep roles text"]+=len(alls); tot["  over a line break"]+=sum("\n" in x.group(0) for x in alls)
    inlit=[x for x in alls if s.count("\n",0,x.start())+1 in lit]; tot["  in shallow literal lines"]+=len(inlit)
    for x in want: tok["forms:"+re.sub(r"\d+","N",re.sub(r"^.*<",r"text <",x.astext().replace("\n"," ")))[:40]]+=1
    for x in re.finditer(r"\bPEP[- ]\d+",s):
        ln=s.count("\n",0,x.start())+1; tot["PEP-N/PEP N tokens"]+=1; tot["  those in literal"]+= ln in lit
    # literal text of the oracle
    ol=sum(len([q for q in b.astext().split("\n") if q.strip()]) for b in dt.findall(lambda n:isinstance(n,(nodes.literal_block,nodes.doctest_block))) if not isinstance(b.parent,nodes.system_message))
    tot["literal lines oracle"]+=ol; tot["literal lines shallow"]+=len(lit)
    if ol!=len(lit): tot["files literal differs"]+=1; badt.append((f.split("/")[-1],ol,len(lit)))
print(len(files)); [print(f"{k:32}{v}") for k,v in tot.items()]; print(unk); print(tok.most_common(12))
for b in bad[:25]: print(b)
print(len(badt),badt[:20])
