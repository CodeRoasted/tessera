# EX-37 — tessr system completion

## 1. Setup

```sh
mkdir -p ~/.config/fish/completions
```

## 2. Print the script bash loads, here its first line

```console
$ tessr system completion bash | head -1
# tessr completion for bash 4.4 or later: `tessr system complete` answers every Tab; this script holds no candidate.
```

## 3. Print the script zsh loads, here its first line

```console
$ tessr system completion zsh | head -1
# tessr completion for zsh 5.1 or later: `tessr system complete` answers every Tab; this script holds no candidate.
```

## 4. Write the script where fish loads it from

```console
$ tessr system completion fish > ~/.config/fish/completions/tessr.fish
```
