# claude-skills

Claude Code skill library — reusable skills for architecture, delivery, and engineering workflows.

## Installation

Copy any skill directory into `~/.claude/skills/<skill-name>/`. Claude Code will detect it automatically.

## Skills

| Skill | Description |
|-------|-------------|
| `arch-team-mvp-delivery` | Convert scrutiny/risk findings into MVP architecture packages with owners and milestones |
| `commit` | Conventional commit messages with type, scope, and subject |
| `decision-pipeline` | Full decision log ingestion, impact analysis, and re-run workflow |
| `dev-browser` | Browser automation with persistent page state (Playwright-based) |
| `drawio-gen` | Generate production-quality AWS/Azure architecture `.drawio` diagrams |
| `drawio-mcp-export-review` | Export draw.io diagrams to PNG for stakeholder review packets |
| `generate-plan-decision-xls` | Reconcile PM Excel files against Obsidian vault and regenerate outputs |
| `git-safe` | Worktree-safe git/GitHub operations — avoids branch checkout conflicts |
| `ingest-xls` | Ingest Decision Log / Project Plan Excel into Obsidian vault |
| `obsidian-orient` | Read key vault files and build context for architecture decisions |
| `plan-assessment` | Council-based plan review across seven domain-expert perspectives |
| `prd` | Generate Product Requirements Documents as structured JSON |
| `push-to-prod` | Commit and push with auto-deploy gate checks |
| `rationalize-plan-decisions` | Drift analysis between Obsidian vault and Excel decision/plan files |
| `session-start` | Register session with task tracker and surface pending work |
| `slide-review-panel` | Build executive + architecture slide review panels |
| `slide-scrutiny-loops` | Run 3-loop executive + architecture scrutiny over stakeholder slides |
| `td-gh-obsidian-sync` | Keep TD issues, GitHub issues/PRs, and Obsidian notes aligned |
| `tyson-sprint-plan` | Generate Sprint Plan slides in Tyson MSR deck style |
| `ux-review` | UI/UX design review against product principles and quality standards |

## Structure

Each skill follows this layout:

```
<skill-name>/
  SKILL.md          # skill definition — triggers, instructions, tool list
  scripts/          # supporting scripts (optional)
  references/       # reference docs the skill loads at runtime (optional)
```

## Requirements

- Claude Code CLI
- Python 3.11+ (for Python-based skills)
- Node.js / Bun (for `dev-browser`)
