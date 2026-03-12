# Skill: goose-model
# Trigger: user says "pick a goose model", "what tier", "run goose", "/goose-model"

Read the file `/Users/jorucker/code/scroll/.goose/task.md`.

Classify the task using this rubric, then output the recommendation and the exact command to run.

## Tier rubric

**fast** — ALL of these are true:
- Only shell commands (builds, pushes, verifications, `td` commands)
- No source file edits required
- No TypeScript or code reasoning needed
- Examples: run migrations, push to Supabase, verify an endpoint, run typecheck and report

**standard** — DEFAULT. Use when:
- Task involves editing source files (components, API routes, lib files)
- TypeScript fixes or minor code changes
- Mechanical but requires reading code first
- Most Goose tasks fall here

**heavy** — Use when:
- Multiple interdependent files need changes
- New feature implementation from scratch
- Architectural wiring (new routes, new DB tables + migrations + API + UI)
- Task has more than ~5 implementation steps with code changes

## Model map

| Tier | Provider | Model | Why |
|---|---|---|---|
| fast | claude-code | claude-haiku-4-5-20251001 | Fastest, cheapest — no reasoning needed |
| standard | claude-code | claude-sonnet-4-6 | Best balance of speed + code quality |
| heavy | claude-code | claude-sonnet-4-6 | Strongest reasoning for complex implementation |

All tiers use `claude-code` provider (routes through local Claude CLI, already authenticated,
reliable tool calling — unlike gpt-5.3-codex which lacks tool calling support).

## Output format

Always output:
1. **Tier:** fast | standard | heavy
2. **Reason:** one sentence
3. **Command:**
   ```bash
   ./scripts/goose-brief.sh --run --tier <tier>
   ```

If task.md is empty or missing, say so and stop — do not recommend a tier.
If the task has both shell-only and code-editing steps, use standard.
