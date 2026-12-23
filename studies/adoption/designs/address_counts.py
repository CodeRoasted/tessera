"""Counts, in the pinned clones of the thirty projects, what each rule of `address-citation.md` reads and finds.

    python3 -I address_counts.py [--project <id>] [--list <class>]

Read-only: it reads git objects of the clones `../projects.json` names, with Tessera's own markdown parser. It never
runs a project's code and uses no network. `--list` prints each occurrence of one class, for a reader to judge."""
import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src"))
from tessr.documents.anchors import markdown_anchors  # noqa: E402
from tessr.documents.markdown import front_matter_end, parse, written_links  # noqa: E402
from tessr.citations.citations import read_parse  # noqa: E402

URL = re.compile(r"https?://[^\s<>\"`\]\[|\\^{}]+")
SHA = re.compile(r"[0-9a-f]{7,40}$")
G = r"https?://(?:www\.)?github\.com/"
RAW = r"https?://raw\.githubusercontent\.com/"

# id: (own repositories, former names included; other hosts that serve a path of the tree; pattern of a path of a
#      document, its number captured; prefix; addresses by number; addresses by page, the number then the title)
NUM = {
    "govuk-aws": (r"^docs/architecture/decisions/(\d{4})-", "ADR", [], []),
    "jabref": (r"^docs/decisions/(\d{4})-", "ADR", [], [r"https?://devdocs\.jabref\.org/decisions/(\d{4})-([^/#?]+?)(?:\.html)?(?=[#?]|$)"]),
    "moj-modplatform": (r"^architecture-decision-record/(\d{4})-", "ADR", [], []),
    "k8s-keps": (r"^keps/(?:[^/]+/)+?0*(\d+)-", "KEP",
                 [G + r"kubernetes/(?:enhancements|features)/issues/(\d+)", r"https?://(?:kep|features)\.k8s\.io/(\d+)"], []),
    "go-proposals": (r"^design/(\d+)[-/]", "PROPOSAL",
                     [r"https?://(?:golang\.org|go\.dev)/issues?/(\d+)", G + r"golang/go/issues/(\d+)"],
                     [r"https?://(?:golang\.org|go\.dev)/design/(\d+)(?:-([^/#?]+?))?(?:\.md)?(?=[#?/]|$)"]),
    "rust-rfcs": (r"^text/(\d{4})-", "RFC", [G + r"rust-lang/rfcs/(?:pull|issues)/(\d+)"],
                  [r"https?://rust-lang\.github\.io/rfcs/(\d{4})-([^/#?]+?)(?:\.html)?(?=[#?]|$)"]),
    "ember-rfcs": (r"^text/(\d{4})-", "RFC", [G + r"emberjs/rfcs/(?:pull|issues)/(\d+)"],
                   [r"https?://(?:emberjs\.github\.io/rfcs|rfcs\.emberjs\.com/id)/(\d{4})-([^/#?]+?)(?:\.html)?/?(?=[#?]|$)"]),
    "swift-evolution": (r"^proposals/(\d{4})-", "SE", [], [r"https?://(?:www\.)?swift\.org/swift-evolution/#\??(?:proposal=|id=)?SE-(\d+)()"]),
    "peps": (r"^peps/pep-(\d{4})\.rst$", "PEP", [], [r"https?://(?:www\.python\.org/dev/peps|peps\.python\.org)/pep-(\d{1,4})()"]),
    "ms-terminal": (r"^doc/specs/(?:drafts/)?#?(\d+)[ -]", "SPEC", [G + r"microsoft/terminal/(?:issues|pull)/(\d+)"], []),
    "cosmos-sdk": (r"^docs/architecture/adr-(\d{3})-", "ADR", [], [r"https?://docs\.cosmos\.network/(?:main|v[\d.]+)/architecture/adr-(\d{3})-([^/#?]+?)(?:\.html)?(?=[#?]|$)"]),
    "slips": (r"^slip-(\d{4})\.md$", "SLIP", [], []),
    "jenkins-jep": (r"^jep/(\d+)/", "JEP", [G + r"jenkinsci/jep/(?:pull|issues)/(\d+)"], []),
}
OWN = {"k8s-keps": ["kubernetes/enhancements", "kubernetes/features"], "swift-evolution": ["swiftlang/swift-evolution", "apple/swift-evolution"],
       "peps": ["python/peps"], "wstg": ["OWASP/wstg", "OWASP/www-project-web-security-testing-guide"],
       "mastg": ["OWASP/mastg", "OWASP/owasp-mastg", "OWASP/owasp-mstg"], "slips": ["satoshilabs/slips"]}
HOSTS = {"k8s-keps": [r"https?://git\.k8s\.io/enhancements/()"],
         "go-proposals": [r"https?://go\.googlesource\.com/proposal/\+/(?:refs/heads/)?([^/]+)/"]}


def git(clone, *args):
    return subprocess.run(["git", "-C", clone, *args], check=True, capture_output=True).stdout


def contents(clone, records):
    """The text blobs of `records`, `(path, oid)` each, read by one `cat-file --batch`."""
    process = subprocess.Popen(["git", "-C", clone, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for path, oid in records:
        process.stdin.write(oid.encode() + b"\n")
        process.stdin.flush()
        size = int(process.stdout.readline().split()[2])
        data = process.stdout.read(size + 1)[:-1]
        if b"\0" not in data[:8000]:
            yield path, data
    process.stdin.close()
    process.wait()


def trim(url):
    """GitHub's autolink rule for the end of a bare URL: trailing punctuation, an unmatched closing parenthesis."""
    while url and (url[-1] in "?!.,:*_~'\";" or url[-1] == ")" and url.count(")") > url.count("(")):
        url = url[:-1]
    return url


def urls(path, data):
    """Every absolute URL of a text, and every link's destination: line, URL, the place it is written in."""
    text = data.decode("utf-8", "replace")
    lines = text.split("\n")
    if not path.endswith(".md"):
        for number, line in enumerate(lines, 1):
            for found in URL.finditer(line):
                yield number, trim(found[0]), "text"
        return
    document = parse(data, tables=True)
    body = front_matter_end(document.source)
    code, spans = read_parse(document)[:2]                     # code and raw HTML blocks, code spans, destinations
    taken = collections.defaultdict(list)
    for link in written_links(document):
        for number in range(link.line, link.end_line + 1):       # the whole link: a URL in its text is its text
            taken[number].append((link.column if number == link.line else 0,
                                  link.end_column if number == link.end_line else 10 ** 6))
        definition = re.match(r"\[[^\]]+\]:", lines[link.line - 1][link.column:])
        yield link.line, link.destination, "definition" if definition else "link"
    for number, line in enumerate(lines, 1):
        for found in URL.finditer(line):
            at = found.start()
            if any(low <= at < high for low, high in taken[number]):
                continue
            if number <= body:
                place = "front matter"
            elif number in code or any(low <= at < high for low, high in spans.get(number, [])):
                place = "code"
            else:
                place = "bare"
            yield number, trim(found[0]), place


class Project:
    def __init__(self, record):
        self.id, self.clone, self.commit = record["id"], record["clone"], record["commit"]
        slug = record["url"].split("github.com/")[1]
        self.head = git(self.clone, "symbolic-ref", "HEAD").decode().strip().split("/")[-1]
        self.records, self.paths, self.directories = [], set(), {""}
        for row in git(self.clone, "ls-tree", "-r", "-z", self.commit).split(b"\0"):
            if row:
                meta, _, name = row.partition(b"\t")
                mode, kind, oid = meta.decode().split()
                path = name.decode("utf-8", "replace")
                self.paths.add(path)
                if mode in ("100644", "100755"):
                    self.records.append((path, oid))
                while "/" in path:
                    path = path.rsplit("/", 1)[0]
                    self.directories.add(path)
        names = "|".join(map(re.escape, OWN.get(self.id, [slug])))
        self.files = [re.compile(G + rf"(?:{names})/(?:blob|tree|raw|edit|blame)/(?:refs/heads/)?([^/#?]+)/?", re.I),
                      re.compile(RAW + rf"(?:{names})/(?:refs/heads/)?([^/#?]+)/", re.I),
                      *map(re.compile, HOSTS.get(self.id, []))]
        rule = NUM.get(self.id)
        self.document, self.prefix, numbers, pages = rule or (None, None, [], [])
        self.numbers, self.pages = [re.compile(r + r"(?!\d)", re.I) for r in numbers], [re.compile(r) for r in pages]
        self.document = self.document and re.compile(self.document)
        self.held = collections.defaultdict(set)
        for path in self.paths:
            number = self.number(path)
            if number is not None:
                self.held[number].add(path)

    def texts(self):
        return contents(self.clone, self.records)

    def path_of(self, url):
        """The path of the tree a file address names, or None."""
        found = next((found for pattern in self.files if (found := pattern.match(url))), None)
        return found and unquote(url[found.end():].split("#")[0].split("?")[0]).strip("/")

    def number(self, path):
        found = self.document and self.document.match(path)
        return int(found[1]) if found and int(found[1]) else None

    def address(self, url):
        """`(kind, state, number)` of a URL: kind file, number, page or None (elsewhere)."""
        for pattern in self.files:
            found = pattern.match(url)
            if found:
                ref = found[1] or self.head
                rest = self.path_of(url)
                lands = rest in self.paths or rest in self.directories
                number = self.number(rest + "/") if self.number(rest) is None else self.number(rest)
                if SHA.match(ref):
                    where = "commit"
                elif ref == self.head or ref == "HEAD":
                    where = "default branch"
                elif ref in ("main", "master"):
                    where = "former branch"
                else:
                    where = "other ref"
                return "file", f"{where}, {'lands' if lands else 'dead'}", number if lands else None if number not in self.held else number
        for pattern in self.pages:
            found = pattern.match(url)
            if found:
                number, title = int(found[1]), found[2]
                if number not in self.held:
                    return "page", "no document", number
                stems = {re.sub(r"\.(md|rst)$", "", path.rsplit("/", 1)[-1]).lstrip("0123456789-") for path in self.held[number]}
                same = not title or title.lower() in {stem.lower() for stem in stems} or self.id == "cosmos-sdk" and any(s.endswith(title) for s in stems)
                return "page", "lands" if same else "another title", number
        for pattern in self.numbers:
            found = pattern.match(url)
            if found:
                return "number", "lands" if int(found[1]) in self.held else "no document", int(found[1])
        return None, "", None


def offsets(text):
    """The offset of each line of a text, 1-based."""
    out = [0, 0]
    for line in text.split("\n"):
        out.append(out[-1] + len(line) + 1)
    return out


def link_texts(text, document):
    """`(start, end, destination)` for each text of a link: an inline link's, a full, collapsed or shortcut reference's,
    and a definition's own label; and the ranges no Citation is read in, code and destinations."""
    starts, out, labels, unread = offsets(text), [], {}, []
    code, spans = read_parse(document)[:2]                     # code and raw HTML blocks, code spans, destinations
    unread += [(starts[line], starts[line + 1]) for line in code if line + 1 < len(starts)]
    unread += [(starts[line] + low, starts[line] + high) for line, found in spans.items() for low, high in found]
    for link in written_links(document):
        start, at = starts[link.line] + link.column, starts[link.destination_line] + link.destination_start
        unread.append((at, starts[link.destination_line] + link.destination_end))
        definition = re.match(r"\[([^\]]+)\]:", text[start:at])
        if definition:
            labels.setdefault(definition[1].casefold(), link.destination)
        out.append((start, at, link.destination))
    for found in re.finditer(r"\[((?:[^\[\]\\]|\\.)+)\](?:\[((?:[^\[\]\\]|\\.)*)\])?(?![(:])", text):
        label = (found[2] or found[1]).casefold()
        if label in labels and not any(low <= found.start() < high for low, high in unread):
            out.append((found.start(), found.end(), labels[label]))
    return out, unread


def landing(project, path, destination):
    """Where a link's destination leads: `(kind, state, number)`, kind `relative`, `inside` (its own file), an address
    of `Project.address`, or `elsewhere`."""
    if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|//", destination):
        kind, state, number = project.address(destination)
        return (kind or "elsewhere"), state, number
    target = unquote(destination.split("#")[0].split("?")[0])
    if not target:
        return "inside", "", None
    base = path.split("/")[:-1] if not target.startswith("/") else []
    for piece in target.strip("/").split("/"):
        base = base[:-1] if piece == ".." else base if piece in (".", "") else [*base, piece]
    landed = "/".join(base)
    number = project.number(landed)
    return "relative", "lands" if landed in project.paths or landed in project.directories else "dead", \
        project.number(landed + "/") if number is None else number


def read(project):
    """Every occurrence: `(class, path, line, detail)`. A class is a tuple a counter can hold."""
    prefix = project.prefix
    token = prefix and re.compile(rf"(?<![A-Za-z0-9_-]){prefix}([- ])0*([1-9]\d*)(?![A-Za-z0-9_])")
    anchors = {}
    for path, data in project.texts():
        if b"http" not in data and not (prefix and prefix.encode() in data):
            continue
        own, cited_by_token = project.number(path), collections.defaultdict(set)
        if token:
            text = data.decode("utf-8", "replace")
            links, unread = link_texts(text, parse(data, tables=True)) if path.endswith(".md") else ([], [])
            for found in token.finditer(text):
                if any(low <= found.start() < high for low, high in unread):
                    continue
                spelling, number = "dash" if found[1] == "-" else "space", int(found[2])
                line = text.count("\n", 0, found.start()) + 1
                if spelling == "dash":
                    cited_by_token[line].add(number)
                around = [link for link in links if link[0] <= found.start() < link[1]]
                if not around:
                    if number not in project.held:
                        yield ("id", spelling, "not held", "no link"), path, line, text.split("\n")[line - 1].strip()[:160]
                    continue
                start, end, destination = max(around)
                kind, state, lands_on = landing(project, path, destination)
                others = {int(other[2]) for other in token.finditer(text[start:end])}
                known = lands_on in project.held and state.endswith("lands")
                to = kind if kind in ("elsewhere", "inside") else f"{kind}, " + (
                    "dead" if state.endswith("dead") else "no document" if not known else
                    "same" if lands_on in others else "ANOTHER")
                yield ("id", spelling, "held" if number in project.held else "not held", to), path, line, \
                    f"{text[start:end]!r} -> {destination}"
        for line, url, place in urls(path, data):
            kind, state, number = project.address(url)
            if not kind:
                continue
            itself = own is not None and number == own
            document = "itself" if itself else "a document" if number in project.held else "none"
            yield ("address", kind, state, document, place), path, line, url
            if document == "a document" and state.endswith("lands") and "commit" not in state and "other" not in state and place != "code":
                beside = "beside its id" if number in cited_by_token[line] else "alone"
                yield ("edge", kind, "markdown" if path.endswith(".md") and place != "front matter" else "text", beside), path, line, f"{number}\t{url}"
            if kind == "file" and "#" in url and state in ("default branch, lands", "former branch, lands") and place in ("link", "definition", "bare"):
                rest, fragment = project.path_of(url), unquote(url.split("#", 1)[1])
                if rest.endswith(".md") and fragment:
                    if rest not in anchors:
                        anchors[rest] = set(markdown_anchors(git(project.clone, "show", f"{project.commit}:{rest}")))
                    lowered = {anchor.lower() for anchor in anchors[rest]}
                    verdict = "lands" if fragment in anchors[rest] else "letter case" if fragment.lower() in lowered else "dead"
                    yield ("anchor", verdict), path, line, url


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--project")
    options.add_argument("--list", help="a regular expression over the class, printed as in the table")
    chosen = options.parse_args()
    for record in json.loads((HERE.parent / "projects.json").read_text()):
        if chosen.project and record["id"] != chosen.project:
            continue
        project = Project(record)
        counted = collections.Counter()
        for found, path, line, detail in read(project):
            name = " · ".join(found)
            counted[name] += 1
            if chosen.list and re.search(chosen.list, name):
                print(f"{record['id']}\t{name}\t{path}:{line}\t{detail}")
        if not chosen.list:
            print(f"== {record['id']} (default branch {project.head}, {len(project.held)} numbers held)")
            for name, count in sorted(counted.items()):
                print(f"{count:7}  {name}")


if __name__ == "__main__":
    main()
