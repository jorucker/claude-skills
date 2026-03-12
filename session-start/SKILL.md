---
name: session-start
description: Use at the start of every new session or after /clear. Registers the session with td, reads pending task state and recent session log, and surfaces what needs attention. Trigger when user says "start session", "new session", or "orient me".
allowed-tools:
  - Bash
  - Read
---

# Session Start

Run the following steps in order to orient this session:

## Step 1 — Register the session and surface pending tasks

```bash
td usage --new-session
td list
```

## Step 2 — Read the task status mirror

Read `/Users/jorucker/code/Notes/CloudPlatformBuild/Status/Task Status.md` to see what is pending approval, awaiting review, or blocked.

## Step 3 — Read the most recent session log

```bash
ls /Users/jorucker/code/Notes/CloudPlatformBuild/Sessions/ | sort | tail -3
```

Then read the most recent `.md` file. Look for:
- Any `#blocker` entries that were left unresolved
- Any `#decision` entries that affect current work
- The last `#session` end entry to understand where things were left

## Step 4 — Log session start

```bash
./scripts/log.sh "session start — <summarise topic in a few words>" --tag session
```

Replace `<summarise topic>` with what this session will cover based on what you found in steps 1–3.

## Step 5 — Report to user

Summarise:
1. Next task to work on (from `td list` / `td next`)
2. Anything awaiting approval that requires a different session to approve
3. Any unresolved blockers from the last session log
4. Open questions from `Architecture/Decision Guide — Open Items.md` if relevant

Do NOT start implementing anything until the user confirms what to work on.

State the session scope in one line when confirming. If the user tries to expand to a second unrelated task mid-session, flag it and suggest starting a new session — keeping each session to one task type reduces API cost significantly.
