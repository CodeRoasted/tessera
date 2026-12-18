"""AC-584: the knowledge base's two workflow templates, `docs/kb-guide/templates/`, run as written, with only what
each marks to fill in filled.

- **Publish**, `kb-publish.yml`, is run as a GitHub-hosted runner runs its job (`support.workflow`) against a fresh
  repository holding the view fixture, a test Ed25519 key in its secrets and an upload step that copies to a local
  directory; the package index is a directory holding a wheel of the tree under test.
- **Deploy**, `kb-deploy.sh`, is run by `sh` in an environment with no `tessr`, its HOME empty, its download step
  copying from that directory. `claude` is a stand-in on its PATH: an MCP host that starts the servers the
  `--mcp-config` it is given declares, as Claude Code does, and calls `brief` on its prompt as the first tool call of
  the session. The model's own choice of a tool is Claude Code's, not the template's, and is not what this proves.

The templates run on a Linux runner and in a Linux container; this module runs on Linux alone."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from support import kbimport
from support import workflow
from support.builds import built_wheel
from support.kbrepos import Sandbox, view_fixture
from support.world import REPO, run_bounded, windows_environment, write_lf

pytestmark = [pytest.mark.reads_repository,
              pytest.mark.skipif(sys.platform != "linux", reason="the templates run on Linux: a hosted ubuntu runner "
                                                                  "and a Linux container")]

TEMPLATES = REPO / "docs/kb-guide/templates"
PUBLISH = TEMPLATES / "kb-publish.yml"
DEPLOY = TEMPLATES / "kb-deploy.sh"
VIEW = "public"
POLICY = 'schema = 1\n\n[views.public]\ninclude = ["*"]\ndangling = "remove"\n'
TEAM = "platform"
CITED = "-".join(("ADR", "2"))
"""An Address of the view fixture the view shows, built so this file cites nothing."""
UNALLOCATED = "-".join(("ADR", "99"))
SECRET = "TESSERA_KB_SIGNING_KEY"
UPLOAD = 'cp "$RUNNER_TEMP/kb/$KB_VIEW.kb.zip" "$RUNNER_TEMP/kb/$KB_VIEW.kb.manifest.json.sig" "{}"\n'
STANDIN = '''\
#!{python}
"""A stand-in for `claude -p <prompt> ... --mcp-config <file> ...`: each server of the file started as Claude Code
starts it, initialized, and `brief` of the prompt called as the session's first tool call; what it saw, as JSON."""
import json, os, subprocess, sys
argv = sys.argv[1:]
prompt = argv[argv.index("-p") + 1]
servers = json.load(open(argv[argv.index("--mcp-config") + 1]))["mcpServers"]
seen = {{"argv": argv, "kb_dir": os.environ.get("TESSR_KB_DIR"), "servers": sorted(servers)}}
server = servers["tessera"]
door = subprocess.Popen([server["command"], *server["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        text=True)
def ask(message):
    door.stdin.write(json.dumps(message) + "\\n")
    door.stdin.flush()
    return json.loads(door.stdout.readline()) if "id" in message else None
ask({{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {{"protocolVersion": "2025-11-25",
     "capabilities": {{}}, "clientInfo": {{"name": "claude-code", "version": "0"}}}}}})
ask({{"jsonrpc": "2.0", "method": "notifications/initialized"}})
answer = ask({{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
              "params": {{"name": "brief", "arguments": {{"address": prompt}}}}}})["result"]
door.stdin.close()
door.wait()
seen["refused"] = answer.get("isError", False)
seen["brief"] = json.loads(answer["content"][0]["text"]) if not seen["refused"] else answer["content"][0]["text"]
print(json.dumps(seen))
'''


@pytest.fixture(scope="module")
def index(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    """The package index both templates install from: a directory holding a wheel of the tree under test, and its
    version, which fills in each template's `TESSR_VERSION`."""
    wheel = built_wheel(tmp_path_factory.mktemp("index"))
    return wheel.parent, wheel.name.split("-")[1]


class Team:
    """A team's fresh repository holding the view fixture and its views.toml, and its signing key."""

    def __init__(self, root: Path):
        self.box = Sandbox(root / "fixture")
        self.clone = view_fixture(self.box)
        write_lf(self.clone / "views.toml", POLICY)
        self.box.commit_all(self.clone, "Declare the public view")
        self.box.push(self.clone)
        self.remote = self.box.root / "view.git"
        self.key = kbimport.key(root / "keys", TEAM)
        self.root = root

    def machine(self, index: tuple[Path, str], home: Path) -> dict[str, str]:
        """A runner's environment: the system's PATH alone, an empty HOME holding git's identity, and the package
        index the wheel's directory stands in for."""
        home.mkdir(parents=True)
        config = home / ".gitconfig"
        config.write_bytes(b"[user]\n\tname = Runner\n\temail = runner@example.invalid\n"
                           b"[protocol \"file\"]\n\tallow = always\n[advice]\n\tdetachedHead = false\n")
        return {"PATH": "/usr/bin:/bin", "HOME": str(home), "LANG": "C.UTF-8", "GIT_CONFIG_GLOBAL": str(config),
                "GIT_CONFIG_NOSYSTEM": "1", "PIP_NO_INDEX": "1", "PIP_FIND_LINKS": str(index[0])}

    def publish(self, index: tuple[Path, str], name: str, depth: int | None = None) -> tuple[workflow.Job, Path]:
        """The Publish template run once as a job of this repository, its upload copying into a new directory."""
        where = self.root / name
        destination = where / "storage"
        destination.mkdir(parents=True)
        filled = workflow.filled(workflow.load(PUBLISH), "publish", {"TESSR_VERSION": index[1], "KB_VIEW": VIEW},
                                 {"upload": UPLOAD.format(destination)})
        secrets = {SECRET: self.key.private.read_text("utf-8")}
        job = workflow.run(filled, "publish", self.remote, where / "runner", secrets,
                           self.machine(index, where / "home"), depth)
        return job, destination

    def trust(self, path: Path, key_line: str | None = None) -> Path:
        write_lf(path, f'schema = 1\n\n[teams.{TEAM}]\nkey = "{key_line or self.key.line}"\n')
        return path


@pytest.fixture(scope="module")
def team(tmp_path_factory: pytest.TempPathFactory):
    made = Team(tmp_path_factory.mktemp("team"))
    try:
        yield made
    finally:
        made.box.stop()


@pytest.fixture(scope="module")
def published(team: Team, index: tuple[Path, str]) -> tuple[workflow.Job, Path]:
    return team.publish(index, "published")


def test_ac584_publish_exits_0_and_uploads_the_file_and_its_signature(published):
    job, storage = published
    assert job.passed, job.log()
    assert sorted(path.name for path in storage.iterdir()) == [f"{VIEW}.kb.manifest.json.sig", f"{VIEW}.kb.zip"], \
        job.log()


def test_ac584_ssh_keygen_verifies_the_uploaded_signature_with_the_keys_public_half(team, published, tmp_path):
    _, storage = published
    with zipfile.ZipFile(storage / f"{VIEW}.kb.zip") as archive:
        manifest = archive.read("manifest.json")
    signers = tmp_path / "allowed_signers"
    write_lf(signers, f"{TEAM} {team.key.line}\n")
    done = run_bounded(["ssh-keygen", "-Y", "verify", "-n", "tessera-kb", "-f", str(signers), "-I", TEAM, "-s",
                        str(storage / f"{VIEW}.kb.manifest.json.sig")], input=manifest, capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")


def test_ac584_tessr_kb_verify_over_a_trust_file_pinning_the_key_names_the_publisher(team, published, tmp_path):
    _, storage = published
    trust = team.trust(tmp_path / "trust.toml")
    done = kbimport.cli(team.box, tmp_path, "kb", "verify", str(storage / f"{VIEW}.kb.zip"), "--trust", str(trust),
                        "--json")
    assert done.returncode == 0, done.stderr
    assert f'"{TEAM}"' in done.stdout and "publisher" in done.stdout, done.stdout


def test_ac584_publish_of_a_commit_check_refuses_fails_at_the_export_and_uploads_nothing(index, tmp_path):
    team = Team(tmp_path / "team")
    try:
        write_lf(team.clone / "NOTES.md", f"This cites {UNALLOCATED}, which no one allocated.\n")
        # A commit the clone's own hook would refuse, as one made where no hook is installed lands.
        team.box.git(team.clone, "add", "-A")
        team.box.git(team.clone, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "A citation of nothing")
        team.box.push(team.clone)
        job, storage = team.publish(index, "refused")
    finally:
        team.box.stop()
    export = next(step for step in job.steps if step.name == "export")
    assert job.failed_at == "export" and "E-KB-CHECK" in export.output, job.log()
    assert not job.ran("sign") and not job.ran("upload") and job.ran("stop tessr"), job.log()
    assert job.ran(ENGINE_LOG_STEP), job.log()
    assert list(storage.iterdir()) == [], job.log()


def test_ac584_publish_on_a_shallow_checkout_fails_e_check_shallow_and_uploads_nothing(team, index):
    job, storage = team.publish(index, "shallow", depth=1)
    assert job.failed_at == "export" and "E-CHECK-SHALLOW" in job.log(), job.log()
    assert not job.ran("sign") and not job.ran("upload"), job.log()
    assert list(storage.iterdir()) == [], job.log()


JOB_TOKEN_STEP = "fetch the ledgers"
"""The one step given the job's token, as the basic credential `x-access-token:<token>` of that step's git fetch."""
ENGINE_LOG_STEP = "engine log"
"""The step that prints a failed export's engine log, unless it holds a credential's shape, which its `shapes=` lines
name: a pattern, never a credential."""


def without_shapes(step: dict) -> dict:
    if step.get("name") != ENGINE_LOG_STEP:
        return step
    kept = [line for line in step["run"].splitlines() if not line.lstrip().startswith("shapes=")]
    return {**step, "run": "\n".join(kept)}


def test_ac584_no_step_of_either_template_holds_a_credential_a_url_or_a_listener():
    """No step holds a credential, a URL or a listener. Two credentials are named, each where one step reads it: the
    signing key, the secret of the environment only the default branch may enter, and the job's token, which the
    checkout does not keep and the ledger fetch alone is given."""
    publish = workflow.load(PUBLISH)
    job = publish["jobs"]["publish"]
    assert job["environment"] == "kb-publish" and job["if"] == workflow.DEFAULT_BRANCH, job
    checkout = next(step for step in job["steps"] if "actions/checkout@" in step.get("uses", ""))
    assert checkout["with"]["persist-credentials"] is False, checkout
    given = [step["name"] for step in job["steps"] if workflow.JOB_TOKEN.search(json.dumps(step))]
    assert given == [JOB_TOKEN_STEP], given
    deploy = DEPLOY.read_text("utf-8")
    texts = [json.dumps(without_shapes(step)) if step.get("name") != JOB_TOKEN_STEP else
             workflow.JOB_TOKEN.sub("", json.dumps(step)).replace("x-access-token:", "", 1)
             for step in job["steps"]] + [deploy]
    for text in texts:
        assert not re.search(r"https?://", text), text
        assert not re.search(r"(?i)token|password|listen|--port|\bnc\b|socat", text), text
    secrets = [found for text in texts for found in workflow.SECRET.findall(text)]
    assert secrets == [SECRET], secrets
    assert "trust.toml" not in deploy.split("download() {")[1].split("}")[0], deploy


CREDENTIAL_SHAPES = {
    "a GitHub token": "gh" + "s_" + "A1b2" * 9,
    "a fine-grained token": "github" + "_pat_" + "A1b2_" * 8,
    "a basic authorization": "AUTHORIZATION: " + "basic " + "eDphYmNkZWZnaGlqa2w=",
    "an access-token credential": "x-access-" + "token:" + "abcdefghijkl",
    "an Anthropic API key": "sk-" + "ant-" + "abcdefghijkl",
    "a private key": "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
}
"""One sample of each shape ci/engine_logs.py refuses, built here so that this file holds none."""


def engine_log_step(tmp_path: Path, log: str | None) -> subprocess.CompletedProcess:
    """The Publish template's engine log step run by bash in a checkout whose engine wrote `log`, or no log."""
    step = next(step for step in workflow.load(PUBLISH)["jobs"]["publish"]["steps"]
                if step.get("name") == ENGINE_LOG_STEP)
    assert step["if"] == "failure()", step
    workspace, temp = tmp_path / "workspace", tmp_path / "temp"
    (workspace / ".git/tessera").mkdir(parents=True)
    temp.mkdir()
    if log is not None:
        write_lf(workspace / ".git/tessera/engine.log", log)
    return run_bounded(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]], cwd=workspace,
                       env={"PATH": "/usr/bin:/bin", "RUNNER_TEMP": str(temp), "LANG": "C.UTF-8",
                            **windows_environment()},
                       capture_output=True, encoding="utf-8")


def test_ac584_a_failed_exports_engine_log_is_printed_cut_to_its_last_256_kib(tmp_path):
    lines = "".join(f"line {n:06d} of the engine's account\n" for n in range(20000))
    done = engine_log_step(tmp_path, lines)
    assert done.returncode == 0, done.stderr
    assert done.stdout.endswith("line 019999 of the engine's account\n"), done.stdout[-200:]
    assert len(done.stdout.encode("utf-8")) == 262144 and "line 000000 " not in done.stdout


def test_ac584_no_engine_log_is_said_and_passes(tmp_path):
    done = engine_log_step(tmp_path, None)
    assert (done.returncode, done.stdout) == (0, "the engine wrote no log\n"), done


@pytest.mark.parametrize("kind", sorted(CREDENTIAL_SHAPES))
def test_ac584_an_engine_log_holding_a_credentials_shape_is_not_printed(tmp_path, kind):
    sample = CREDENTIAL_SHAPES[kind]
    done = engine_log_step(tmp_path, f"the engine started\nconfig {sample} read\nthe engine stopped\n")
    assert done.returncode == 1, (kind, done)
    assert sample not in done.stdout + done.stderr and "the engine started" not in done.stdout, (kind, done)
    assert "credential's shape" in done.stdout, done.stdout


def deployed(team: Team, index: tuple[Path, str], storage: Path, root: Path, address: str,
             left: tuple[str, ...] = ()) -> tuple[dict, Path]:
    """The Deploy template run once by `sh`, its download copying every file of `storage`, its prompt `address`, its
    knowledge folder holding the files `left` from an earlier start; what the stand-in `claude` saw, and the folder."""
    root.mkdir(parents=True)
    bin_dir = root / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(Path(getattr(sys, "_base_executable", sys.executable)))
    claude = bin_dir / "claude"
    write_lf(claude, STANDIN.format(python=Path(getattr(sys, "_base_executable", sys.executable))))
    claude.chmod(0o755)
    held = team.trust(root / "deployment-trust.toml")
    text = DEPLOY.read_text("utf-8")
    placeholder = ('download() {\n  echo "fill in download(): copy the knowledge base files and their signatures into '
                   '$1" >&2\n  return 1\n}\n')
    assert 'TESSR_VERSION=""\n' in text and placeholder in text, text
    script = root / "kb-deploy.sh"
    write_lf(script, text.replace('TESSR_VERSION=""\n', f'TESSR_VERSION="{index[1]}"\n')
             .replace(placeholder, f'download() {{\n  cp "{storage}"/* "$1"/\n}}\n'))
    env = team.machine(index, root / "home")
    env.update({"PATH": f"{bin_dir}:/usr/bin:/bin", "KB_TRUST": str(held)})
    folder = root / "home" / "tessera-kb"
    for name in left:
        folder.mkdir(exist_ok=True)
        (folder / name).write_bytes(b"an earlier start's file\n")
    try:
        done = run_bounded(["sh", str(script), address], cwd=root, env=env, capture_output=True, encoding="utf-8")
    finally:
        subprocess.run([str(root / "home/tessr/bin/tessr"), "system", "engine", "stop"], cwd=root,
                       env={**env, "TESSR_KB_DIR": str(folder)}, capture_output=True, timeout=120)
    assert done.returncode == 0, f"kb-deploy.sh exited {done.returncode}\n{done.stdout}\n{done.stderr}"
    return json.loads(done.stdout), folder


def test_ac584_deploy_installs_tessr_and_the_sessions_first_brief_answers_from_the_import(team, published, index,
                                                                                          tmp_path):
    job, storage = published
    assert job.passed, job.log()
    seen, folder = deployed(team, index, storage, tmp_path / "deploy", CITED)
    assert seen["servers"] == ["tessera"] and seen["kb_dir"] == str(folder), seen
    assert not seen["refused"], seen
    brief = seen["brief"]
    assert brief["knowledge_base"]["parts"][0]["publisher"] == TEAM, brief["knowledge_base"]
    assert brief["knowledge_base"]["refused"] == [], brief["knowledge_base"]
    assert sorted(path.name for path in folder.iterdir()) == sorted(
        [f"{VIEW}.kb.zip", f"{VIEW}.kb.manifest.json.sig", "trust.toml"]), list(folder.iterdir())


def test_ac584_deploy_places_the_deployments_trust_file_and_replaces_the_folder_of_an_earlier_start(
        team, published, index, tmp_path):
    _, storage = published
    planted = tmp_path / "storage"
    shutil.copytree(storage, planted)
    other = kbimport.key(tmp_path / "other", "intruder")
    team.trust(planted / "trust.toml", other.line)
    seen, folder = deployed(team, index, planted, tmp_path / "deploy", CITED, left=("gone.kb.zip",))
    assert (folder / "trust.toml").read_text("utf-8") == (tmp_path / "deploy/deployment-trust.toml").read_text(
        "utf-8")
    assert not seen["refused"] and seen["brief"]["knowledge_base"]["parts"][0]["publisher"] == TEAM, seen
    assert seen["brief"]["knowledge_base"]["refused"] == [] and not (folder / "gone.kb.zip").exists(), seen
