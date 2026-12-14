# EX-draft-c6971f-2 — tessr kb import

## 1. Setup

```sh
mkdir ../source
(cd ../source && git init -q --bare -b main ../../remote.git)
(cd ../source && git init -q -b main)
(cd ../source && mkdir -p docs/decisions)
(cd ../source && printf '# DEC-1 — Use git\n\nSecrets stay out of it, as DEC-2 says.\n' > docs/decisions/DEC-1.md)
(cd ../source && printf '# DEC-2 — Keep secrets out of the repository\n' > docs/decisions/DEC-2.md)
(cd ../source && git add . && git commit -q -m "First decisions")
(cd ../source && git remote add origin ../../remote.git)
(cd ../source && git push -q -u origin main)
(cd ../source && git remote set-head origin --auto > /dev/null)
(cd ../source && tessr init --defaults > /dev/null)
(cd ../source && printf 'schema = 1\n\n[views.public]\ninclude = ["decisions"]\nexclude = ["DEC-2"]\ndangling = "remove"\n' > views.toml)
(cd ../source && git add . && git commit -q -m "Declare Tessera registries and a public view")
(cd ../source && git push -q origin main)
(cd ../source && tessr init > /dev/null)
(cd ../source && tessr system identity > /dev/null)
(cd ../source && tessr kb export public > /dev/null)
(cd ../source && unzip -p public.kb.zip manifest.json > public.kb.manifest.json)
(cd ../source && tessr system engine stop > /dev/null)
ssh-keygen -q -t ed25519 -N "" -C "" -f ../key
ssh-keygen -Y sign -q -f ../key -n tessera-kb ../source/public.kb.manifest.json
cp ../source/public.kb.zip ../source/public.kb.manifest.json.sig .
mkdir -p .tessera/kb
printf 'schema = 1\n\n[teams.acme]\nkey = "%s"\n' "$(cut -d ' ' -f 1,2 ../key.pub)" > .tessera/kb/trust.toml
```

## 2. Outside a clone, add a file to what the engine answers from

```console
$ tessr kb import public.kb.zip
imported remote  commit 4c0f9addee045a9e9b305a69e6e7fa54dc45ab67, committed 2026-01-01T00:00:00Z, from acme, a view that withholds
lasts: until the engine stops
next: put the file in <root>/acme/.tessera/kb to keep it
```
