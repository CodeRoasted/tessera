"""Count what each way of reading a site's links would remove and hide, on the pinned clones. Read-only.

Usage: python3 -I site_links_count.py [--list <rule> | --debt | --root] [<project>...]

Links and anchors are read by this clone's own `tessr` code (`src/tessr`), so the base run is C5 as built. Each rule adds
readings to the base: a link C5 accepts stays accepted, and one it refuses is read again. `caught` answers one question
for each link the rule alone accepts: with the file it lands on deleted, is the link refused? `--debt` counts what
`check_links = false` hides in the seven folders where `init` or `setup declare` drafted it, against a list of files.
`--root` guesses the site's folder from the refused links that start with `/`: the folder above the linking file from
which most of them land. `RULES` holds them, `SITE` what a maintainer
would declare, read from the project's own site configuration. A finding's class is the trial's (`findings.csv.gz`).
Not run: `citations.exclude`, directives, any site build.
"""
import collections, csv, gzip, json, posixpath, re, subprocess, sys, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src"))
from tessr.config import wildmatch  # noqa: E402
from tessr.documents.anchors import line_count, line_fragment, markdown_anchors  # noqa: E402
from tessr.documents.destinations import resolve  # noqa: E402
from tessr.documents.markdown import parse, plain_text, written_links  # noqa: E402

TRIALS = HERE.parent / "trials"
PROJECTS = {p["id"]: p for p in json.loads((HERE.parent / "projects.json").read_text())}
CASE = "letter case only"

# Where each site serves its root from, from the configuration named beside it.
SITE = {
    "hugo-docs": ["content/en"],     # hugo.toml, module.mounts
    "prom-runbooks": ["content"],    # Hugo's default; config.yaml names none
    "rgaa": ["src"],                 # .eleventy.js, dir.input
    "ss14-docs": ["src"],            # book.toml, src
    "who-immz": ["input/pagecontent"],  # the FHIR publisher's folder; sushi-config.yaml lists its pages
    "cosmos-sdk": ["docs/docs"],     # docs/docusaurus.config.js, routeBasePath "/"
    "ruff": ["docs"],                # mkdocs.template.yml, default docs_dir
    "jabref": ["docs"],              # docs/_config.yml
    "wstg": ["website"],             # website/_config.yml
    "rust-rfcs": ["text"],           # book.toml; the book is generated from text/
    "mastg": ["Document"],           # Document/SUMMARY.md
    "future-standards": ["."],       # .vitepress/config.mjs at the root
}

SITE["go-proposals"] = ["design"]  # Gitiles renders the repository; no site configuration

# What `links.untracked` can say today, for the same projects (the trials' own lists where they wrote one).
UNTRACKED = {
    "hugo-docs": None,               # read from the trial's config/registries.toml
    "cosmos-sdk": None, "ruff": None,
    "who-immz": ["input/pagecontent/*.html", "input/pagecontent/*.zip", "input/pagecontent/*.tgz", "annexes/*.html"],
    "rgaa": ["methode/**", "obligations/**", "infos/**", "ressources/**", "doc/**", "rgaa/**", "accueil/**"],
    "ss14-docs": ["en/**"],
    "prom-runbooks": ["docs/**"],
    "go-proposals": ["design/44167/44167/**"],
    "nist-oscal": ["src/nist.gov/SP800-53/rev4/json/**", "build/generated"],
}

# What it says beside a declared site: only what the build makes, and the two notations of hugo-docs.
BESIDE = {"hugo-docs": ["**/g", "**/{{%*"], "rgaa": [], "ss14-docs": [], "prom-runbooks": [],
          "who-immz": ["input/pagecontent/artifacts.html", "input/pagecontent/*.zip", "input/pagecontent/*.tgz", "annexes/*.html"]}

# The folders whose links the drafted `check_links = false` leaves unjudged.
OFF = {
    "govuk-aws": "docs/architecture/decisions/**", "cosmos-sdk": "docs/architecture/**", "go-proposals": "design/**",
    "mastg": "best-practices/**", "rust-rfcs": "text/**", "k8s-keps": "keps/sig-node/**", "slips": "slip-*.md",
}

# name -> the readings it adds
RULES = {
    "root": {"root"},
    "root+md": {"root", "md"},
    "root+md+html": {"root", "md", "html"},
    "root+md+html+index": {"root", "md", "html", "index"},     # and no folder without one
    "root+md+html+lower": {"root", "md", "html", "lower"},
    "no key: md+html+lower everywhere": {"md", "html", "lower", "everywhere"},
    "explicit ids": {"ids"},
    "definition terms": {"terms"},
    "anchor case": {"case"},
    "shortcode destination": {"shortcode"},
    "SITE": {"root", "md", "html", "index", "lower", "ids"},
    "SITE + terms": {"root", "md", "html", "index", "lower", "ids", "terms"},
    "UNTRACKED": {"untracked"},
    "SITE + UNTRACKED": {"root", "md", "html", "index", "lower", "ids", "untracked", "beside"},
}
EXPLICIT = re.compile(r"\{:?[^{}]*#([^\s{}]+)[^{}]*\}\s*#*\s*$")
SHORTCODE = re.compile(r"\{\{[<%{]|\{%")


class Tree:
    def __init__(self, project):
        self.repo, self.commit = project["clone"], project["commit"]
        self.oids, self.data, self.known, self.explicit, self.terms = {}, {}, {}, {}, {}
        out = subprocess.run(["git", "-C", self.repo, "ls-tree", "-r", "-z", self.commit], capture_output=True,
                             check=True).stdout
        self.paths = set()
        for record in out.split(b"\0"):
            if record:
                meta, _, path = record.partition(b"\t")
                name = path.decode("utf-8", "surrogateescape")
                self.paths.add(name)
                if meta[:3] == b"100":
                    self.oids[name] = meta.split()[2].decode()
        self.dirs = {""}
        for path in self.paths:
            while (path := posixpath.dirname(path)) not in self.dirs:
                self.dirs.add(path)
        self.lower = collections.defaultdict(list)
        for path in self.paths | self.dirs:
            self.lower[path.lower()].append(path)
        self.load([p for p in self.oids if p.endswith(".md")])

    def load(self, paths):
        paths = [p for p in paths if p not in self.data]
        if not paths:
            return
        out = subprocess.run(["git", "-C", self.repo, "cat-file", "--batch"], check=True, capture_output=True,
                             input="".join(self.oids[p] + "\n" for p in paths).encode()).stdout
        at = 0
        for path in paths:
            end = out.index(b"\n", at)
            size = int(out[at:end].split()[2])
            self.data[path] = out[end + 1:end + 1 + size]
            at = end + 2 + size

    def lands(self, path):
        return path in self.paths or path in self.dirs

    def anchors(self, path):
        if path not in self.known:
            self.known[path] = set(markdown_anchors(self.data[path]))
        return self.known[path]

    def ids(self, path):
        """Ids a heading states, `{#id}` or `{: #id}`."""
        if path not in self.explicit:
            found, document = set(), parse(self.data[path], tables=True)

            def visit(block):
                if block.kind == "heading":
                    text = plain_text(block.text(), document.refmap)
                    if match := EXPLICIT.search(text) or EXPLICIT.search(block.text()):
                        found.add(match[1])
                for child in block.children:
                    visit(child)
            visit(document.root)
            self.explicit[path] = found
        return self.explicit[path]

    def term_ids(self, path):
        """Ids of definition-list terms (Goldmark's autoDefinitionTermID), by GitHub's slug, read from the lines."""
        if path not in self.terms:
            lines = self.data[path].decode("utf-8", "replace").split("\n")
            self.terms[path] = {a for i, line in enumerate(lines[:-1]) if line.strip()
                                and re.match(r"\s*:\s+\S", next((n for n in lines[i + 1:i + 3] if n.strip()), ""))
                                for a in markdown_anchors(("# " + line.strip() + "\n").encode())}
        return self.terms[path]


def site_of(source, roots):
    """The deepest declared root whose folder holds `source`, None when none does."""
    held = [r for r in roots if r == "." or source.startswith(r + "/")]
    return max(held, key=len) if held else None


def candidates(tree, source, destination, rule, root):
    """The paths a link is read at as an address of the site."""
    first = resolve(source, destination)
    if "everywhere" in rule or root is None:
        base = first.path
        root = ""
    else:
        root = "" if root == "." else root
        base = posixpath.normpath(posixpath.join(root, first.path)) if destination.startswith("/") else first.path
    tries = [base]
    if "md" in rule:
        tries.append(base + ".md")
    if "html" in rule and base.endswith(".html"):
        tries.append(base[:-5] + ".md")
    if "index" in rule:
        tries += [posixpath.join(base, name) for name in ("index.md", "_index.md", "README.md")]
    if "lower" in rule:
        # a page served at its path in lower case: the link writes it so, below the root
        size = len(root) + 1 if root else 0
        tries += [p for t in tries for p in tree.lower.get(t.lower(), ())
                  if p != t and p[:size] == t[:size] and p[size:].lower() == t[size:]]
    return tries


def patterns_of(name, rule):
    return BESIDE[name] if "beside" in rule and name in BESIDE else untracked(name)


def as_path(tree, first, rule=frozenset()):
    """C5 as built on one resolved link."""
    if first.above_root or not tree.lands(first.path):
        return "E-LINK-TARGET"
    return None if fits(tree, first.path, first.fragment, rule) else "E-LINK-ANCHOR"


def judge(tree, source, destination, rule, roots, patterns, gone=frozenset()):
    """`(None, the path landed on)`, or `(code, resolved)`; `gone` are paths read as deleted."""
    first = resolve(source, destination)
    if "shortcode" in rule and SHORTCODE.search(destination):
        return None, None
    code = as_path(tree, first) if first.path not in gone else "E-LINK-TARGET"
    if code is None:
        return None, None
    if first.above_root:
        return code, first
    anchor_rules = rule & {"case", "terms", "ids"}
    if anchor_rules and first.path not in gone and as_path(tree, first, anchor_rules) is None:
        return None, first.path
    root = site_of(source, roots)
    if rule & {"everywhere"} or ("root" in rule and root is not None):
        landed = [p for p in candidates(tree, source, destination, rule, root) if tree.lands(p) and p not in gone]
        if "index" in rule:                           # a folder is a page by its index file alone
            landed = [p for p in landed if p in tree.paths]
        landed.sort(key=lambda p: p in tree.dirs)     # a file before the folder of its name
        for path in landed:
            if fits(tree, path, first.fragment, rule):
                return None, path
            if path in tree.paths:
                code = "E-LINK-ANCHOR"
        if landed:
            return code, first
    if "untracked" in rule and not tree.lands(first.path) and any(wildmatch.matches(p, first.path) for p in patterns):
        return None, None
    return code, first


def fits(tree, path, fragment, rule):
    """Whether `path` holds `fragment`, by GitHub's rule and those `rule` adds."""
    if not fragment or path in tree.dirs or path not in tree.oids:
        return True
    if path.endswith(".md"):
        known = tree.anchors(path)
        if fragment in known:
            return True
        if "ids" in rule and fragment in tree.ids(path):
            return True
        if "terms" in rule and fragment in tree.term_ids(path):
            return True
        return "case" in rule and fragment.lower() in {a.lower() for a in known}
    tree.load([path])
    if b"\0" in tree.data[path][:8000]:
        return True
    lines = line_fragment(fragment)
    return lines is None or all(1 <= n <= line_count(tree.data[path]) for n in lines)


def classes(name):
    """The trial's class of each finding, by code, file, line and target as the trial wrote it."""
    out = collections.defaultdict(list)
    path = TRIALS / name / "findings.csv.gz"
    for row in csv.DictReader(gzip.open(path, "rt")):
        if row["code"].startswith("E-LINK"):
            target = row.get("target") or row.get("found") or ""
            out[row["code"], row["file"], int(row["line"])].append((target, row["class"], row["reason"]))
    return out


def untracked(name):
    patterns = UNTRACKED.get(name, [])
    if patterns is None:
        patterns = tomllib.loads((TRIALS / name / "config" / "registries.toml").read_text())["links"]["untracked"]
    return patterns


def read(name):
    tree = Tree(PROJECTS[name])
    links = [(path, link.line, link.destination) for path in sorted(p for p in tree.oids if p.endswith(".md"))
             for link in written_links(parse(tree.data[path], tables=True))]
    return tree, [link for link in links if resolve(link[0], link[2]) is not None]


def run(name, listed=None):
    tree, relative = read(name)
    roots, known = SITE.get(name, []), classes(name)
    base = {}
    for number, (path, line, destination) in enumerate(relative):
        code, resolved = judge(tree, path, destination, frozenset(), [], [])
        if code:
            entries = known.get((code, path, line), [])
            pick = next((e for e in entries if e[0] in (destination, resolved.path, f"#{resolved.fragment}",
                         f"{resolved.path}#{resolved.fragment}")), entries[0] if entries else None)
            if pick:
                entries.remove(pick)
            kind = pick[1] if pick else "unclassed"
            if code == "E-LINK-ANCHOR" and resolved.path in tree.data and resolved.fragment and \
                    resolved.fragment.lower() in {a.lower() for a in tree.anchors(resolved.path)}:
                kind = CASE
            base[number] = (code, kind)
    print(f"== {name}: {len(tree.data)} files read, {len(relative)} relative links, base {len(base)}: "
          f"{dict(collections.Counter(k for _, k in base.values()))}; trial rows unmatched "
          f"{sum(map(len, known.values()))}", flush=True)
    for title, rule in RULES.items():
        patterns = patterns_of(name, rule)
        verdicts = {n: judge(tree, relative[n][0], relative[n][2], rule, roots, patterns) for n in base}
        gone = {n: path for n, (code, path) in verdicts.items() if code is None}
        turned = sum(1 for n, (code, _) in verdicts.items() if code and code != base[n][0])
        caught = sum(1 for n, path in gone.items() if path is not None and
                     judge(tree, relative[n][0], relative[n][2], rule, roots, patterns, {path})[0])
        if gone or turned:
            print(f"   {title}: removes {len(gone)} {dict(collections.Counter(base[n][1] for n in gone))}, caught "
                  f"{caught}" + (f"; {turned} go from target to anchor" if turned else "")
                  + f"; left {len(base) - len(gone)} in {len({relative[n][0] for n in base if n not in gone})} files", flush=True)
        if listed == title:
            for n in base:
                state = "gone" if n in gone else "turned" if verdicts[n][0] != base[n][0] else "left"
                print("      ", state, base[n][1], *relative[n], "->", gone.get(n))


def debt(name):
    tree, relative = read(name)
    inside = [link for link in relative if wildmatch.matches(OFF[name], link[0])]
    refused = collections.Counter(p for p, _, d in inside if judge(tree, p, d, frozenset(), [], [])[0])
    kept = sum(1 for p, _, _ in inside if p in refused)
    units = {posixpath.dirname(p) or p for p in refused}
    files = {p for p in tree.data if wildmatch.matches(OFF[name], p)}
    print(f"{name} {OFF[name]}: {len(files)} files, {len(inside)} relative links, none judged today; "
          f"{sum(refused.values())} refused in {len(refused)} files, {len(units)} folders; listing those files: {len(inside) - kept} links "
          f"judged and blocking, {kept} judged as debt", flush=True)


def guess(name):
    tree, relative = read(name)
    votes, total = collections.Counter(), 0
    rule = RULES["SITE"]
    for path, _, destination in relative:
        if not destination.startswith("/") or not judge(tree, path, destination, frozenset(), [], [])[0]:
            continue
        total += 1
        folder = posixpath.dirname(path)
        while True:
            if any(p in tree.paths for p in candidates(tree, path, destination, rule, folder or ".")):
                votes[folder or "."] += 1
            if not folder:
                break
            folder = posixpath.dirname(folder)
    print(f"{name}: {total} refused links start with /; {votes.most_common(3)}", flush=True)


def main(args):
    listed = None
    if args[:1] == ["--root"]:
        for name in args[1:] or list(PROJECTS):
            guess(name)
        return
    if args[:1] == ["--debt"]:
        for name in args[1:] or OFF:
            debt(name)
        return
    if args[:1] == ["--list"]:
        listed, args = args[1], args[2:]
    for name in args or list(PROJECTS):
        run(name, listed)


if __name__ == "__main__":
    main(sys.argv[1:])
