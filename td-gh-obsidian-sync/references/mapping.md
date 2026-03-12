# Mapping Contract

Use one canonical tuple per task:
- `td_id`: `td-...`
- `github_ref`: `owner/repo#123` (issue) and optional `owner/repo/pull/456`
- `obsidian_ref`: `vault/path/to/note.md#Heading`

## Suggested Frontmatter Block (Obsidian)
```yaml
td: td-abc
github_issue: owner/repo#123
github_pr: owner/repo/pull/456
status: in_progress
updated: 2026-03-07
```

## Suggested TD Description Fields
- `GitHub: owner/repo#123`
- `Obsidian: vault/path/to/note.md#Heading`

## Suggested GitHub Issue Footer
- `TD: td-abc`
- `Obsidian: vault/path/to/note.md#Heading`

## Drift Rules
Treat records as drifted if any of these mismatch:
- Status mismatch across TD/GitHub/Obsidian
- Missing link in any system
- PR merged but TD not done
- TD done but GitHub issue still open
