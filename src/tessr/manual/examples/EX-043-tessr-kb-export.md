# EX-43 — tessr kb export

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use git\n\nSecrets stay out of it, as DEC-2 says.\n' > docs/decisions/DEC-1.md
printf '# DEC-2 — Keep secrets out of the repository\n' > docs/decisions/DEC-2.md
git add . && git commit -q -m "First decisions"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
printf 'schema = 1\n\n[views.public]\ninclude = ["decisions"]\nexclude = ["DEC-2"]\ndangling = "remove"\n' > views.toml
git add . && git commit -q -m "Declare Tessera registries and a public view"
git push -q origin main
tessr init > /dev/null
tessr system identity > /dev/null
```

## 2. See what the view shows and which citations leave it, writing nothing

```console
$ tessr kb export public --plan
view public at bf15a22f48d716c201e1cd2c0a32764bbb2f40ed
shown:
  decisions  1 entry, 0 sections
leaving the view: 1 citation, in 1 group
decisions (registry): 1 citation from 1 shown entry
  DEC-2  1
    DEC-1  docs/decisions/DEC-1.md:3  address DEC-2
```

## 3. Write the view's knowledge base file, and its manifest beside it

```console
$ tessr kb export public > /dev/null
```

```stderr
tessr: notice[export]: No policy hides what a shown text says of a withheld entry in words of its own, and unless dangling is "redact" its title, written as words, may stay.
  A published file cannot be called back: read it before you send it.
```
