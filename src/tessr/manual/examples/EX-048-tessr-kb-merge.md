# EX-48 — tessr kb merge

## 1. Setup

```sh
for name in lib app; do mkdir ../$name; (cd ../$name && git init -q -b main && mkdir -p docs/decisions && printf '# DEC-1 — Use git in %s\n' "$name" > docs/decisions/DEC-1.md && git add . && git commit -q -m "First decision" && tessr init --defaults > /dev/null && awk '{ print } /^name = /{ print "scope = \"'"$name"'\"" }' .tessera/registries.toml > ../declared && mv ../declared .tessera/registries.toml && printf 'schema = 1\n\n[views.all]\ninclude = ["decisions"]\n' > views.toml && git add . && git commit -q -m "Declare Tessera registries and a view" && tessr init > /dev/null && tessr system identity > /dev/null && tessr kb export all --out ../$name.kb.zip > /dev/null && tessr system engine stop > /dev/null); done
mkdir kb
cp ../lib.kb.zip ../app.kb.zip kb/
printf 'schema = 1\n\n[files."lib.kb.zip"]\ntrusted = true\n\n[files."app.kb.zip"]\ntrusted = true\n' > kb/trust.toml
```

## 2. Merge the folder's files into one file, written outside the folder

```console
$ tessr kb merge kb --out merged.kb.zip > /dev/null
```

## 3. A merged file written inside the folder is refused

```console
$ tessr kb merge kb --out kb/merged.kb.zip  # exits 1
```

```stderr
tessr: error[E-CLI-USAGE]: kb/merged.kb.zip: the merged file would be written inside the knowledge folder, where the next merge and the engine would read it as an input; expected a path outside kb, found kb/merged.kb.zip.
  next: write it outside the folder: tessr kb merge kb --out <a path outside it>
```
