# KBG-4 — Publish and deploy

Tessera serves nothing and authenticates no one. A team that shares its Knowledge base file publishes it to its own
storage, under that storage's access control, and signs it so that each reader can check who made it. Each agent's
deployment downloads the files it may read into its knowledge folder before the agent starts. Two templates do both,
in `docs/kb-guide/templates/` of Tessera's source repository. Copy them as they are and fill in only what each marks
`Fill in`. A file you export for your own use needs no key and no signature (section 1).

## 1. Export without a key

`tessr kb export` needs no key. It writes the file and, beside it, its manifest `<view>.kb.manifest.json`, and signs
nothing. No `tessr` command signs a file or reads a private key.

Sign a file when it leaves your hands. Its publisher signs the manifest with their own key, and each reader's trust
file pins the public half:

```sh
ssh-keygen -Y sign -n tessera-kb -f <key> <view>.kb.manifest.json
```

Section 2 does this in CI.

Before the first file leaves your hands, read what a file still tells of what its view withholds (KBG-1.4.1).

A file for your own use stays unsigned. Put it in a knowledge folder with a `trust.toml` that marks it trusted, by the
file's whole name (KBG-2, section 1):

```toml
schema = 1

[files."public.kb.zip"]
trusted = true
```

A folder with no trust file serves nothing: the engine and `tessr kb merge` refuse it, `E-KB-TRUST`. A file that no
pinned key signed, and that the trust file does not mark trusted, is left out by the engine and refused by the merge,
`E-KB-SIGNATURE`. So a file someone hands you is read only once you mark it trusted or pin its publisher's key.

## 2. Publish from CI

`kb-publish.yml` is a GitHub Actions workflow: copy it to `.github/workflows/` of the repository to publish. On each
push to the repository's Default branch, and when run by hand on it, its job enters the environment `kb-publish` and:

1. checks out the whole history, keeping no credential: the export refuses a shallow or a partial clone,
   `E-CHECK-SHALLOW`;
2. records the repository's Default branch from the push event, `git remote set-head origin`: the checkout records
   none, and a private repository's export that asks `origin` with no credential is refused, `E-CONFIG-SOURCE`;
3. installs the `tessr` release `TESSR_VERSION` names;
4. fetches the ledgers, `tessr system fetch`, the one step given the job's token;
5. exports the view `KB_VIEW` names at the commit checked out, `tessr kb export`, which refuses a commit `tessr check`
   refuses, `E-KB-CHECK` (KBG-1, section 6);
6. signs the manifest the export writes beside the file, `ssh-keygen -Y sign -n tessera-kb`, with the key the secret
   `TESSERA_KB_SIGNING_KEY` of the environment holds;
7. uploads `<view>.kb.zip` and `<view>.kb.manifest.json.sig`: the step you fill in for your storage, with its own
   credentials.

A step that fails ends the job, so a refused export signs and uploads nothing. The export step has 10 minutes. When it
fails or runs out of time, the next step prints the last 256 KiB of the engine's log to the job log, or nothing if the
log holds the shape of a credential. Fill in `TESSR_VERSION`, `KB_VIEW` and the upload step; until then each refuses,
naming what to fill in. Set the branch under `push:` to the repository's Default branch: the template names `main`, and
on a repository whose Default branch has another name it never runs on a push.

The key is a secret of the environment `kb-publish`, which only the Default branch may enter. Do not store it as a
repository secret: a branch's own copy of a workflow reads every repository secret, so anyone who can push a branch
could read the key. Make the environment once, restricted to the Default branch (here `main`):

```sh
gh api -X PUT repos/OWNER/REPO/environments/kb-publish --input - <<'JSON'
{"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
JSON
gh api -X POST repos/OWNER/REPO/environments/kb-publish/deployment-branch-policies -f name=main -f type=branch
```

Then make the key, with no passphrase, store its private half in the environment, and delete the file that holds it:

```sh
ssh-keygen -t ed25519 -N "" -C platform-ci -f kb-signing-key
gh secret set TESSERA_KB_SIGNING_KEY --env kb-publish --repo OWNER/REPO < kb-signing-key
rm kb-signing-key
```

Each deployment's `trust.toml` pins the public half, `kb-signing-key.pub` (KBG-2, section 1).

## 3. Deploy an agent

`kb-deploy.sh` is the start of an agent's deployment, run by `sh` in its container or on its host, its arguments the
agent's prompt and any further option of `claude -p`:

```sh
KB_TRUST=/etc/tessera/trust.toml sh kb-deploy.sh "What do our decisions say about caching?"
```

It installs the `tessr` release `TESSR_VERSION` names, replaces the knowledge folder (`KB_DIR`, `$HOME/tessera-kb`
by default) with the files your `download` step copies there, places the trust file `KB_TRUST` names, stops the
folder's engine, `tessr system engine stop --kb <folder>`, prints `tessr status` to standard error, and starts
`claude -p` with Tessera's MCP server serving the folder, `tessr system mcp --kb <folder>`, and `TESSR_KB_DIR` naming
it, so any `tessr` the agent runs, and the plugin's hook, read the same folder.
It needs Python 3.12 or later as `python3`, and Claude Code as `claude` with its credentials.

The trust file is the deployment's own, never one downloaded with the files: whoever can write the storage would then
choose the keys. A file in the storage named `trust.toml` is replaced by it. Fill in `TESSR_VERSION` and the
`download` step, with your storage's own credentials, which Tessera never reads.

Nothing refreshes the folder while the agent runs. The next start downloads the newer files, places the trust file and
stops the folder's engine, because an engine reads its folder once (KBG-3, section 1): the engine started after it
serves the new files under the new trust. A file it leaves out is named in `tessr status` and in every answer's
`knowledge_base.refused`; the others are served.
