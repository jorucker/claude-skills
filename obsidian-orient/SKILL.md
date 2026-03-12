---
name: obsidian-orient
description: Use to read key Obsidian vault files and build context for architectural or pipeline decisions without a full session start. Trigger when user says "orient", "what's the current state", "read the vault", or when starting a research task that needs current architecture context.
allowed-tools:
  - Read
  - Bash
---

# Obsidian Orientation

Read the following files in order to build current context. Stop after each section and incorporate what you find before proceeding.

## 1 — Status (what's pending)

Read: `/Users/jorucker/code/Notes/CloudPlatformBuild/Status/Task Status.md`

Surface: pending approvals, blocked tasks, outstanding questions.

## 2 — Open Decisions (what's contested)

Read: `/Users/jorucker/code/Notes/CloudPlatformBuild/Architecture/Decision Guide — Open Items.md`

Surface: any deferred decisions or items that affect current work.

## 3 — Design Change Log (what's been applied)

Read: `/Users/jorucker/code/Notes/CloudPlatformBuild/Architecture/Design Change Log.md`

Surface: the most recent entry — what decisions were applied, what agents ran, what was NOT re-run.

## 4 — Agent Catalog (what agents exist)

Read: `/Users/jorucker/code/Notes/CloudPlatformBuild/Architecture/Agent Catalog.md`

Surface: any agent relevant to current task.

## 5 — Most recent session log

```bash
ls /Users/jorucker/code/Notes/CloudPlatformBuild/Sessions/ | sort | tail -1
```

Then read that file. Surface: any unresolved blockers, recent decisions.

---

## Output format

After reading all files, report:

**Current architecture state:** [2–3 sentences on latest pipeline run + decision apply results]

**Open decisions:** [bulleted list of contested/deferred items from Decision Guide]

**Pending work:** [task IDs + titles from Task Status.md awaiting action]

**Key context for this session:** [anything from session log relevant to current task]
