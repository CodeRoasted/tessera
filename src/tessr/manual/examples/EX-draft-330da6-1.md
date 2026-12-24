# EX-draft-330da6-1 — tessr system post-rewrite

## 1. Setup

```sh
git init -q --bare -b main ../remote.git
git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Release rules\n\n- Tag every release.\n- Publish the notes.\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "First decision"
git remote add origin ../remote.git
git push -q -u origin main
git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries"
git push -q origin main
tessr init > /dev/null
git switch -q -c topic
printf 'We tag, see DEC-1.1.\n' > README.md
git add README.md && git commit -q -m "Cite the first rule"
```

## 2. Run it after a rebase that moved what a line cites

git gives the hook one line for each commit it rewrote, the old one then the new one, on the standard input.

```sh
git switch -q main
printf '# DEC-1 — Release rules\n\n- Test first.\n- Tag every release.\n- Publish the notes.\n' > docs/decisions/DEC-1.md
git commit -q -a -m "A rule above the others"
git switch -q topic
git rebase -q main > /dev/null 2>&1
echo "$(git rev-parse ORIG_HEAD) $(git rev-parse HEAD)" > ../rewritten
```

```console
$ tessr system post-rewrite rebase < ../rewritten  # exits 1
tessr: error[E-CITE-STALE]: README.md:1:13: DEC-1.1 cites "Tag every release.", which your rebase of 26b6e9cff7fd moved unchanged to DEC-1.2; expected DEC-1.2, found DEC-1.1.
  next: if you meant "Tag every release.": tessr fix --was 26b6e9cff7fd; if you meant "Test first.": nothing to do
tessr: notice[anchor]: DEC-1.2 is a position in a list, so an item inserted above moves it: an Anchor, written {#<name>} before the item's text, keeps its citations on it
tessr: the rebase is made, and no later check repeats this: settle it before you push
```

## 3. Run it after an amend that moved nothing: it prints nothing

```sh
git commit -q --amend -m "Cite the rule on tags"
echo "$(git rev-parse HEAD@{1}) $(git rev-parse HEAD)" > ../rewritten
```

```console
$ tessr system post-rewrite amend < ../rewritten
```
