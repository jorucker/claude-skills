---
name: td-gh-obsidian-sync
description: Keep TD issues, GitHub issues/projects/PRs, and Obsidian task notes aligned. Use when planning work, starting TD tasks, updating status, opening PRs, or closing work so records stay synchronized.
---

# TD GitHub Obsidian Sync

## Overview
Use this skill when work is tracked in both `td` and GitHub, with context artifacts in Obsidian.

## Core Rules
- Before planning or starting implementation, gather context from both GitHub and Obsidian.
- Every TD work item must map to one GitHub object (issue or PR) and one Obsidian note section.
- Keep status synchronized at state transitions: `open`, `in_progress`, `in_review`, `done`, `blocked`.
- Use branch and PR hygiene: branch per task, small focused PRs, close branches after merge.

## Context-First Workflow
1. Identify target TD item (`td-xxx`) and read it fully.
2. Find linked GitHub issue/PR and inspect latest comments/checks.
3. Find linked Obsidian note (or create one) and read previous decisions.
4. Summarize current truth (scope, blockers, acceptance).
5. Start or continue work only after all three sources are aligned.

## Object Mapping
Use the mapping contract in `references/mapping.md`.

Required metadata on each side:
- TD description includes: `GitHub: <owner/repo#issue-or-pr>` and `Obsidian: <vault/path#heading>`.
- GitHub issue body includes: `TD: <td-id>` and `Obsidian: <vault/path#heading>`.
- Obsidian note section includes: `TD: <td-id>` and `GitHub: <owner/repo#issue-or-pr>`.

## State Sync Triggers
When status changes, update all systems in the same work session.

- TD `open` -> `in_progress`:
  - Create/switch branch `feat/<td-id>-<slug>` (or `fix/...`).
  - Update GitHub issue status label / project column to in progress.
  - Add start log in Obsidian note.
- TD `in_progress` -> `in_review`:
  - Open PR linked to GitHub issue and TD ID.
  - Move issue/project card to review.
  - Add PR link + test evidence in Obsidian.
- TD `in_review` -> `done`:
  - Merge PR using repo policy.
  - Close issue/project card.
  - Mark TD done and append completion note in Obsidian.
- Any -> `blocked`:
  - Mark TD blocked with reason.
  - Add GitHub label/comment with blocker.
  - Add blocker + owner + next check date in Obsidian.

## Gitflow Hygiene
- Branch naming: `<type>/<td-id>-<short-slug>` where type in `feat|fix|chore|docs|refactor`.
- One TD task per branch unless explicitly grouped.
- Rebase or merge main before PR if required by repo policy.
- PR must include: scope, linked TD ID, linked GitHub issue, test evidence.
- Delete branch after merge.

## Operational Checklist
Use `references/checklist.md` as a runbook at task start and finish.

## Output Requirements
When asked to run this workflow, output:
- Current mapping table (TD <-> GitHub <-> Obsidian)
- Sync actions performed
- Remaining drift (if any)
- Next action owner
