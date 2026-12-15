---
name: Update Nixpkgs Stats
description: Rebuild the nixpkgs contribution stats table on the stats branch of sophronesis/nixpkgs
---

Update the nixpkgs contribution stats table on the `stats` branch of `sophronesis/nixpkgs`.

The nixpkgs repo is at `~/projects/nixpkgs`.

## Steps

### 1. Fetch my PRs

Run:
```
gh pr list --repo NixOS/nixpkgs --author sophronesis --state all --json number,title,state,url,createdAt --limit 100
```

### 2. Extract package names and classify PRs

From each PR title, extract the package name (the part before the colon, e.g. "attyx" from "attyx: init at 0.2.47").

Classify type from the title:
- "init" -> "new"
- "fix" -> "fix"
- anything else (version bump, update, etc.) -> "update"

Map state: MERGED -> "merged", OPEN -> "open", CLOSED -> "closed".

### 3. Search for related PRs by others

For each unique package name from step 2, search for PRs by other authors:
```
gh search prs --repo NixOS/nixpkgs "<package-name>:" --json number,title,state,author,createdAt
```

Filter results: only include PRs where the title starts with the exact package name followed by a colon (e.g. `attyx:`). Discard PRs by `sophronesis`. Discard PRs about different packages that just happen to match on keywords.

Classify these the same way as step 2. Set author to their GitHub username.

### 4. Find maintained packages on master

Switch to a clean view of master and grep for packages where `sophronesis` is listed in the package's `meta.maintainers`. Use `git ls-tree` to read tracked files without dirtying the working tree:

```bash
cd ~/projects/nixpkgs
# fetch fresh master from NixOS/nixpkgs - NOT origin! origin is the
# sophronesis fork whose master is months stale; upstream is NixOS/nixpkgs
git fetch upstream master
# search for sophronesis in package files on master
git grep -l "sophronesis" upstream/master -- 'pkgs/' 2>/dev/null
```

For each match, extract the package name from the path (`pkgs/by-name/XX/<name>/package.nix` -> `<name>`; `pkgs/development/python-modules/<name>/default.nix` -> `<name>`). De-duplicate.

These are the **maintained packages** - the ones live on master under your maintainership.

### 5. Compute "waiting for merge"

From step 2, take all PRs where `state == "open"` and the author is sophronesis. Group by package name (some PRs cover multiple packages - e.g. an init PR that adds the main app plus several library deps; treat that as a single PR but list each touched package).

These are the **open inits / fixes / updates awaiting merge**. List them as `[#NNNN] package-name` rows.

### 6. Build the table

Combine all PRs (mine + others), sort by date descending. For my PRs, set author to "me".

Format as this exact markdown structure:

```
# nixpkgs contributions

my packages and issues on [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs). upstream code lives on the `master` branch.

## summary

- **maintained on master**: N packages
- **waiting for merge**: M PRs

## maintained packages

- `package-a`
- `package-b`
...

## waiting for merge

| # | package | type | date |
|---|---------|------|------|
| [#NNNN](url) | package-name | new/fix/update | YYYY-MM-DD |
...

## pull requests

| # | package | type | status | author | date |
|---|---------|------|--------|--------|------|
| [#NNNN](url) | package-name | new/fix/update | open/merged/closed | me/username | YYYY-MM-DD |
...

---

*last updated: YYYY-MM-DD*
```

Get the current date with `date '+%Y-%m-%d'` for the "last updated" line.

### 7. Commit and push

```bash
cd ~/projects/nixpkgs
git stash  # save any uncommitted work
git checkout stats
```

Write the generated markdown to `~/projects/nixpkgs/README.md`, then:

```bash
git add README.md
git commit -m "update contribution stats"
git push origin stats
```

Then restore previous branch:
```bash
git checkout -  # go back to previous branch
git stash pop 2>/dev/null  # restore stashed work if any
```

### 8. Report

Show the user a summary of what changed (new PRs added, status changes, additions to maintained list, etc.). Include the current totals: maintained count and waiting-for-merge count.
