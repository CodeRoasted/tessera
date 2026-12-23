import subprocess,re,json,os,sys,datetime as D
B='/tmp/claude-0/s/749649225957/scratchpad/';SRC=B+'trials/src/'
# id,repo,category,lang,docs regex,(kind,...) numbering,cite regex,cite pathspecs,why,issued,licence,earlier
P=lambda r:('path',r)
C=lambda r,*s:('content',r,s)
L=[
('govuk-aws','alphagov/govuk-aws','decision records (adr-tools)','en',r'^docs/.*\.md$',P(r'^docs/architecture/decisions/(\d{4})-.*\.md$'),r'\]\([0-9]{4}-[a-z0-9-]+\.md',['docs'],'adr-tools house style in an infrastructure repository; once maintained, now quiet','next integer, by adr-tools on the author\'s machine','MIT',1),
('jabref','JabRef/jabref','decision records (MADR, in a code repository)','en',r'^docs/.*\.md$',P(r'^docs/decisions/(\d{4})-.*\.md$'),r'ADR-[0-9]{4}',['docs/code-howtos','*.java'],'MADR records beside a Java application, cited from docs and from source comments','next integer chosen by the author (no written rule found)','MIT',0),
('moj-modplatform','ministryofjustice/modernisation-platform','decision records (own house style)','en',r'^(architecture-decision-record|docs|source)/.*\.(md|erb)$',P(r'^architecture-decision-record/(\d{4})-.*\.md$'),r'\]\([0-9]{4}-[a-z0-9-]+\.md|architecture-decision-record/[0-9]{4}',['architecture-decision-record/0*','source'],'records with emoji status and a hand-kept index, in a very busy Terraform repository','next integer chosen by the author (no written rule found)','MIT',0),
('k8s-keps','kubernetes/enhancements','enhancement proposals, numbered by issue','en',r'^keps/.*\.(md|yaml)$',P(r'^keps/sig-[^/]+/(\d+)-[^/]+/README\.md$'),r'KEP-[0-9]{2,}',['keps/*README.md'],'largest proposal set with issue numbers; a directory per proposal, with yaml metadata','GitHub tracking-issue number','Apache-2.0',1),
('go-proposals','golang/proposal','enhancement proposals, numbered by issue','en',r'^(design/.*|[^/]+)\.md$',P(r'^design/(\d+)[-/].*\.md$'),r'(golang\.org|go\.dev)/(issue|design)/[0-9]+|\]\([0-9]+-[a-z-]+\.md',['design'],'issue-numbered like KEPs, but flat files and citations by URL; low traffic','GitHub issue number of the proposal','BSD-3-Clause',0),
('rust-rfcs','rust-lang/rfcs','requests for comments, numbered by pull request','en',r'^text/.*\.md$',P(r'^text/(\d{4})-.*\.md$'),r'RFC #?[0-9]{2,}',['text'],'the reference pull-request-numbered process; files go from 0000- to their number','number of the pull request that proposes it','Apache-2.0 OR MIT',1),
('ember-rfcs','emberjs/rfcs','requests for comments, numbered by pull request','en',r'^text/.*\.md$',P(r'^text/(\d{4})-.*\.md$'),r'RFC ?#[0-9]+|rfcs/blob/[^ )]*text/[0-9]{4}',['text'],'same numbering as Rust, with stage front matter and imported ember-cli and ember-data RFCs that share numbers','number of the pull request that proposes it','none found in the repository',0),
('swift-evolution','swiftlang/swift-evolution','enhancement proposals, own sequential numbers','en',r'^(proposals|visions|policies)/.*\.md$',P(r'^proposals/(\d{4})-.*\.md$'),r'SE-[0-9]{4}',['proposals'],'sequential numbers not tied to an issue or pull request, plus a second series (ST) in a subfolder','sequence number per series; who gives it is not written in the repository','Apache-2.0 with Swift exception',0),
('peps','python/peps','proposals in reStructuredText','en',r'^peps/.*\.rst$',P(r'^peps/pep-(\d{4})\.rst$'),r':pep:`[0-9]+',['peps'],'reStructuredText with a dedicated citation role and chosen, non-sequential numbers','author takes a free number, an editor confirms it (PEP 1)','public domain / CC0 (per document)',0),
('asvs','OWASP/ASVS','standard with numbered requirements','en, plus 8 translations',r'^[45]\.\d/.*\.md$',C(r'^\| \*\*([0-9]+\.[0-9]+\.[0-9]+)\*\*','5.0/en'),r'(section|chapter|requirement|see) .{0,40}V?[0-9]+\.[0-9]+',['5.0/en'],'requirements are table rows, renumbered between editions and copied into translations','chapter.section.requirement position, set by the editors','CC-BY-SA-4.0',1),
('mastg','OWASP/mastg','test cases (linked to a standard)','en',r'^(tests|tests-beta|techniques|tools|knowledge|best-practices|demos|Document)/.*\.md$',P(r'/(MASTG-(?:TEST|TECH|TOOL|KNOW|BEST|DEMO|APP)-\d{4})(?:/[^/]*)?\.md$'),r'@MASTG-(TEST|KNOW|TECH|TOOL)-[0-9]{4}',['tests-beta','techniques'],'several id series that cite each other with @ID, and cite the MASVS standard','provisional id in the pull request (MASTG-TEST-0x01), real id given by the team at merge (.github/instructions)','CC-BY-SA-4.0',0),
('wstg','OWASP/wstg','test plans and test cases','en',r'^document/.*\.md$',C(r'^\|(WSTG-[A-Z]+-[0-9]+)\s*\|','document'),r'\]\((\.\./)?[0-9]{2}-[A-Za-z_/0-9-]+\.md',['document'],'test guide whose id (WSTG-INFO-02) differs from its file number, both changed by the version 5 move','category and position, set by the editors','CC-BY-SA-4.0',0),
('prom-runbooks','prometheus-operator/runbooks','runbooks','en',r'^content/.*\.md$',P(r'^content/runbooks/[^/]+/([A-Za-z]\w+)\.md$'),r'\{\{< ref ',['content/runbooks'],'one page per alert, named not numbered; once maintained, now quiet','no number: the alert name is the key','Apache-2.0',0),
('nist-oscal','usnistgov/oscal-content','security controls (NIST OSCAL)','en',r'^(src|nist\.gov)/.*\.(xml|json|yaml)$',C(r'^ *"id": "([a-z]{2}-[0-9]+(\.[0-9]+)?)",','nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json'),r'"href": "#[a-z]{2}-[0-9.]+"',['nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json'],'control ids inside generated XML, JSON and YAML, with almost no prose','family and position, set by NIST','public domain (US government)',0),
('rhel9-cis','ansible-lockdown/RHEL9-CIS','security controls (CIS benchmark)','en',r'(\.md$|^tasks/section_.*\.yml$)',C(r'name: "([0-9]+(\.[0-9]+){2,}) \|','tasks'),r'rule_[0-9]+[._][0-9._]+',['README.md','templates'],'external control numbers used as keys in Ansible tasks; renumbered at each benchmark edition','position in the CIS benchmark, an outside body','MIT',0),
('comply-soc2','strongdm/comply','security controls (SOC 2 policy set)','en',r'^(themes|example)/.*\.(md|yml)$',C(r'^([A-Z]{1,2}[0-9]+\.[0-9]+):','themes/comply-soc2/standards/TSC-2017.yml'),r'^ +- [A-Z]{1,2}[0-9]+\.[0-9]+',['themes/comply-soc2'],'policy and procedure documents that name in front matter the criteria they satisfy; once maintained','AICPA criterion number, an outside body','Apache-2.0',0),
('ms-terminal','microsoft/terminal','specifications in Markdown inside a code repository','en',r'^doc/.*\.md$',P(r'^doc/specs/(?:drafts/)?#?(\d+)[ -].*\.md$'),r'\[?#[0-9]{3,5}\]?',['doc/specs'],'specs keyed by issue number in paths that hold # and spaces, among C++ sources','GitHub issue number','MIT',0),
('gesetze','bundestag/gesetze','legal text','de',r'^[^/]+/[^/]+/index\.md$',P(r'^[^/]+/([^/]+)/index\.md$'),r'§ [0-9]+ des (Strafgesetz|Bürgerlichen)',['s'],'German federal law, one file per act, cited by section sign; huge files, one bulk update per commit; once maintained','section number, set by the legislator','Unlicense (texts are public domain)',0),
('who-immz','WorldHealthOrganization/smart-immunizations','medical and health text','en',r'^input/(pagecontent/.*\.md|fsh/.*\.fsh)$',P(r'^input/fsh/.*/(IMMZ[A-Z]?\d+\w*)\.fsh$'),r'IMMZ\.[A-Z][0-9.]+[A-Z0-9.]*',['input/pagecontent','input/fsh'],'WHO immunisation guideline: business processes, decision tables and indicators with structured ids','process letter, step and table, set by the WHO authors','CC-BY-NC-SA-3.0-IGO',0),
('ss14-docs','space-wizards/docs','game design documents','en',r'^src/en/.*\.md$',P(r'^src/en/.*/proposals/([^/]+)\.md$'),r'\]\(\.\.?/[^)]*\.md',['src/en/space-station-14'],'Space Station 14 design documents and proposals, named not numbered, merged by review','no number: a file name in a proposals folder','MPL-2.0',0),
('hugo-docs','gohugoio/hugoDocs','documentation site','en',r'^content/.*\.md$',P(r'^content/(\d{3,})-.*\.md$'),r'^\[[^]]+\]: /',['content/en'],'plain documentation site, dense links by site path, no numbered document: a negative case','no number','Apache-2.0',0),
('cosmos-sdk','cosmos/cosmos-sdk','monorepo with docs in many packages','en',r'\.md$',P(r'^docs/architecture/adr-(\d{3})-.*\.md$'),r'ADR[ -][0-9]{3}|adr-[0-9]{3}',['x','docs/docs','*.go'],'README files in many Go modules, a docs tree with numbered pages, and ADRs cited from both','next integer, chosen by the author (docs/architecture/PROCESS.md)','Apache-2.0',0),
('rgaa','DISIC/accessibilite.numerique.gouv.fr','standard with numbered requirements, not in English','fr',r'^src/.*\.md$',P(r'^src/rgaa/criteres/(\d+\.\d+)/index\.md$'),r'crit[èe]res? [0-9]+\.[0-9]+',['src'],'French accessibility criteria, one folder per criterion and one file per test','theme.criterion.test position, set by the administration','Licence Ouverte 2.0 (texts), MIT (code)',0),
('future-standards','future-architect/coding-standards','guide not in English','ja',r'^documents/.*\.md$',P(r'^documents/.*/(\d{3,})-.*\.md$'),r'\]\(#[^)]+\)',['documents'],'Japanese coding standards in long files, with links to Japanese heading anchors','no number: headings','CC-BY-4.0',0),
('slips','satoshilabs/slips','registry kept as a table','en',r'\.md$',C(r'^\| *([0-9]+) *\| *(0x[0-9a-f]+|[A-Za-z0-9$]+)','slip-0044.md'),r'SLIP-[0-9]{4}',['slip-00[0-9][0-9].md','slip-01*.md'],'numbered proposals, one of which (SLIP-0044) is itself a registry with a row per coin','SLIP: maintainers; coin type: a free value chosen in the pull request','CC-BY-SA-4.0',1),
('multicodec','multiformats/multicodec','registry kept as a table','en',r'(^table\.csv|\.md)$',C(r', *(0x[0-9a-f]+),','table.csv'),r'(specified|defined) (in|by) |https?:',['table.csv'],'one CSV file, hexadecimal codes, almost no prose','a free hexadecimal code chosen in the pull request, "first come, first assign" (README)','MIT',0),
('jenkins-jep','jenkinsci/jep','AsciiDoc','en',r'\.adoc$',P(r'^jep/(\d+)/README\.adoc$'),r'JEP-[0-9]+|link:.*jep/[0-9]+',['jep'],'AsciiDoc proposals, a directory per number, number blocks by type','given by an editor when the draft is approved (JEP-1)','CC-BY-SA-4.0',0),
('riscv-isa','riscv/riscv-isa-manual','AsciiDoc','en',r'\.adoc$',C(r'^\[#(norm:[^,\]]+)','src'),r'<<[a-z][a-z0-9_-]+',['src'],'a specification as one book: AsciiDoc anchors and cross-references instead of numbered files','no number: named anchors','CC-BY-4.0',0),
('stylecop','DotNetAnalyzers/StyleCopAnalyzers','error-code and lint-rule catalogue','en, plus cs, ru, zh',r'^documentation/.*\.md$',P(r'^documentation/(S[AX]\d{4})\.md$'),r'S[AX][0-9]{4}',['documentation/*.md'],'one page per numbered rule, with full translated copies that repeat the same ids','number in a block per category; how it is chosen is not written in the repository','MIT',0),
('ruff','astral-sh/ruff','error-code and lint-rule catalogue','en',r'^(docs/.*\.md|crates/ruff_linter/src/codes\.rs|crates/ruff_linter/src/rules/.*/rules/.*\.rs)$',C(r'^\s*\(([A-Za-z0-9]+, "[0-9A-Z]+")\) =>','crates/ruff_linter/src/codes.rs'),r'\(`[A-Z]+[0-9]{3,}`\)',['docs'],'codes allocated in Rust source, with the documentation in doc comments, not files','upstream linter code, or next number in the RUF block','MIT',0),
]
def g(r,*a,ok=(0,)):
    p=subprocess.run(['git','-c','core.quotepath=false','-c','diff.renameLimit=5000','-C',SRC+r.replace('/','__')+'.git',*a],capture_output=True)
    if p.returncode not in ok: raise SystemExit(f'{r} {a[:3]} {p.stderr[:300]}')
    return p.stdout.decode('utf8','replace')
def measure(e):
    id,r,cat,lang,dr,num,cr,cps,why,iss,lic,early=e; dre=re.compile(dr)
    files=[f for f in g(r,'ls-tree','-r','--name-only','-z','HEAD').split('\0') if f]
    tip,date,_=g(r,'log','-1','--format=%H %cI %ct').split()
    log=g(r,'log','--first-parent','-m','--no-renames','--name-only','-z','--format=%x01%H %ct %cI%x02','HEAD')
    fp=[]
    for part in log.split('\x01')[1:]:
        h,b=part.split('\x02',1); s,t,i=h.split()
        fp.append((s,int(t),i,any(dre.search(x) for x in b.replace('\n','\0').split('\0') if x)))
    idx=[k for k,c in enumerate(fp) if c[3]]
    w=None
    for a in range(len(idx)-4):
        if fp[idx[a]][1]-fp[idx[a+4]][1]<=30*86400:
            t=fp[idx[a]][1]; b=a
            while b+1<len(idx) and 0<=t-fp[idx[b+1]][1]<=30*86400: b+=1
            hi,lo=idx[a],idx[b]
            if b-a<4: continue
            base=fp[lo+1][0] if lo+1<len(fp) else None
            new=ren=nn=0
            for k in idx[a:b+1]:
                if k+1>=len(fp): continue
                z=g(r,'diff-tree','-r','-M','--name-status','-z',fp[k+1][0],fp[k][0]).split('\0'); j=0
                while j<len(z)-1:
                    st=z[j]
                    if st[0] in 'RC':
                        if dre.search(z[j+2]): ren+=st[0]=='R'; new+=st[0]=='C'
                        j+=3
                    else:
                        if st[0]=='A' and dre.search(z[j+1]):
                            new+=1; nn+= num[0]=='path' and bool(re.search(num[1],z[j+1]))
                        j+=2
            w=dict(from_sha=base,to_sha=fp[hi][0],from_date=fp[lo][2],to_date=fp[hi][2],commits=b-a+1,all_commits=int(g(r,'rev-list','--count',(base+'..' if base else '')+fp[hi][0])),new_docs=new,renamed_docs=ren)
            if num[0]=='path': w['new_numbered_docs']=nn
            break
    if num[0]=='path':
        m=[(f,x.group(1)) for f in files if (x:=re.search(num[1],f))]
        nd=dict(pattern=num[1],kind='files',count=len(m),distinct_ids=len({x for _,x in m}))
    else:
        out=g(r,'grep','-hIP','-e',num[1],'HEAD','--',*num[2],ok=(0,1)).splitlines()
        ids=[x.group(1) for l in out if (x:=re.search(num[1],l))]
        nd=dict(pattern=num[1],kind='entries in '+', '.join(num[2]),count=len(ids),distinct_ids=len(set(ids)))
    nd['documents']=sum(bool(dre.search(f)) for f in files); nd['issued']=iss
    ci=[]
    for l in g(r,'grep','-nIE','-e',cr,'HEAD','--',*cps,ok=(0,1)).splitlines():
        p,n,t=l[5:].split(':',2) if l.count(':')>=3 else (l,'0','')
        if int(n or 0)<4 or t.startswith('#'): continue
        x=re.search(cr,t)
        own=re.search(r'\d{2,}',os.path.basename(p)); 
        if x and own and own.group().lstrip('0') in x.group(): continue
        s=max(0,(x.start() if x else 0)-50); ci.append(dict(where=f'{p}:{n}',text=t[s:s+150].strip()))
    ex=[];seen=set()
    for q in (.1,.4,.7,.9):
        if ci:
            c=ci[int(q*len(ci))]; f=c['where'].rsplit(':',1)[0]
            if f not in seen and len(ex)<3: seen.add(f); ex.append(c)
    sz=int(subprocess.check_output(['du','-sm',SRC+r.replace('/','__')+'.git']).split()[0])
    return dict(id=id,url='https://github.com/'+r,category=cat,why=why,earlier_trial=bool(early),language=lang,clone=SRC+r.replace('/','__')+'.git',commit=tip,commit_date=date,commits=int(g(r,'rev-list','--count','HEAD')),size_mb=sz,tracked_files=len(files),numbered_docs=nd,documents_pattern=dr,how_it_cites=dict(pattern=cr,matching_lines=len(ci),examples=ex),window=w,licence=lic)
from concurrent.futures import ThreadPoolExecutor
if __name__=='__main__':
    with ThreadPoolExecutor(4) as x: R=list(x.map(measure,L))
    json.dump(R,open(B+'work/epic/studies/adoption/projects.json','w'),ensure_ascii=False,indent=1)
    for p in R:
        w=p['window'] or {}; n=p['numbered_docs']
        print(p['id'],p['size_mb'],n['count'],n['distinct_ids'],n['documents'],'| W',w.get('commits'),w.get('all_commits'),w.get('new_docs'),w.get('renamed_docs'),w.get('from_date','')[:10],w.get('to_date','')[:10],'| cites',p['how_it_cites']['matching_lines'])
        for c in p['how_it_cites']['examples'][:3]: print('     ',c['where'][-90:],'|',c['text'][:110])
