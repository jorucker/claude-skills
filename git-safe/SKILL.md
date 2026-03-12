---
name: git-safe
description: Use for ALL git and GitHub operations (commit, push, PR create, PR merge, branch delete). Enforces worktree-safe patterns — avoids local branch checkouts that break when the target branch is open in a sibling worktree (e.g. main). Required when using Claude Code sidecar or any worktree-based workflow.
allowed-tools:
  - Bash
---

# Worktree-Safe Git Operations

Claude Code is often invoked inside a git worktree. The **main** branch (and other long-lived branches) may be checked out in a sibling worktree simultaneously. Any git or GitHub operation that attempts a local branch checkout will fail or corrupt state.

## Core Rules

1. **Never run `gh pr merge`** — it attempts a local checkout of the target branch. Use the GitHub API directly instead.
2. **Never run `git checkout <branch>`** without first verifying the branch is not in another worktree via `git worktree list`.
3. **Never run `git switch <branch>`** for the same reason.
4. For branch deletion: use the GitHub API, not a local `git branch -d/-D`.

---

## Safe Operation Patterns

### Check current worktree state
```bash
git worktree list
```

### Commit (always safe — stays on current branch)
```bash
git add <files>
git commit -m "$(cat <<'EOF'
<message>

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

### Push current branch
```bash
git push -u origin HEAD
```

### Create a PR (safe — no checkout)
```bash
gh pr create --title "<title>" --body "$(cat <<'EOF'
<body>
EOF
)"
```

### Merge a PR — ALWAYS use the API (never `gh pr merge`)
```bash
# Get the PR number first
PR_NUM=$(gh pr view --json number -q .number)
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)

# Merge via GitHub REST API (no local checkout)
gh api "repos/${REPO}/pulls/${PR_NUM}/merge" \
  --method PUT \
  -f merge_method=squash \
  -f commit_title="<title>"
```

### Delete a remote branch after merge (use API, not local git)
```bash
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
BRANCH=$(git rev-parse --abbrev-ref HEAD)
gh api "repos/${REPO}/git/refs/heads/${BRANCH}" --method DELETE
```

### Check PR status / CI
```bash
gh pr view
gh pr checks
gh run list --limit 5
gh run view <run-id>
```

### View / comment on a PR
```bash
gh pr view --json title,body,state,reviews
gh api repos/<owner>/<repo>/pulls/<n>/comments
```

---

## Why `gh pr merge` Fails in Worktrees

`gh pr merge` runs a local `git checkout <base-branch>` before merging. If the base branch (e.g. `main`) is already checked out in a sibling worktree, git refuses:

```
fatal: 'main' is already used by worktree at '/Users/jorucker/code/CloudPlatformBuild'
```

The API-based merge (`gh api .../pulls/{n}/merge`) operates server-side and requires no local checkout.

---

## Detecting the Current Repo

```bash
# owner/repo slug for gh api calls
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
# e.g. "Deloitte-US/CloudPlatformBuild"
```

---

## Quick Reference

| Operation | Safe command |
|---|---|
| Commit | `git add <files> && git commit -m "..."` |
| Push | `git push -u origin HEAD` |
| Create PR | `gh pr create ...` |
| Merge PR | `gh api repos/$REPO/pulls/$N/merge --method PUT` |
| Delete remote branch | `gh api repos/$REPO/git/refs/heads/$BRANCH --method DELETE` |
| Check worktrees | `git worktree list` |
| PR status | `gh pr view` / `gh pr checks` |
