# EX-draft-c6971f-1 — tessr kb verify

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
tessr kb export public > /dev/null
```

## 2. Check a knowledge base file whole: exit 0 says it is as stated

```console
$ tessr kb verify public.kb.zip > /dev/null
```

## 3. A file that is no knowledge base file is refused

```console
$ tessr kb verify views.toml  # exits 1
```

```stderr
tessr: error[E-KB-MEMBER]: views.toml: the file is no zip archive; expected a knowledge base file, found no zip end record ending the file.
  next: name the knowledge base file the export wrote
```
