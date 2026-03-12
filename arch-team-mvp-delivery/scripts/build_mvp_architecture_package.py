#!/usr/bin/env python3
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def maybe_read(path: Path) -> str:
    if not path.exists():
        return ""
    return read(path)


def collect_findings(loop_text: str) -> List[str]:
    findings = []
    for line in loop_text.splitlines():
        s = line.strip()
        if s.startswith("- ") and "No blocking findings" not in s:
            findings.append(s[2:])
    return findings


def parse_risks(risk_md: str) -> List[Dict[str, str]]:
    risks = []
    for line in risk_md.splitlines():
        if not line.startswith("|") or "---" in line or "ID" in line:
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 6:
            continue
        risks.append(
            {
                "id": parts[0],
                "risk": parts[1],
                "impact": parts[2],
                "likelihood": parts[3],
                "mitigation": parts[4],
                "owner": parts[5],
            }
        )
    return risks


def parse_requirements(req_md: str) -> List[str]:
    frs = []
    for line in req_md.splitlines():
        s = line.strip()
        if s.startswith("FR-"):
            frs.append(s)
    return frs


def build_actions(findings: List[str], risks: List[Dict[str, str]]) -> List[Dict[str, str]]:
    actions = []

    if findings:
        for idx, finding in enumerate(findings, start=1):
            actions.append(
                {
                    "id": f"A-{idx:02d}",
                    "source": "Scrutiny findings",
                    "action": f"Resolve finding: {finding}",
                    "owner": "Lead Architect Reviewer",
                    "phase": "Sprint 0",
                    "status": "Open",
                }
            )

    # Always add proactive actions from risks so the MVP package is implementation-oriented.
    start = len(actions) + 1
    risk_owner_map = {
        "Product Lead": "Technical Program Manager",
        "Lead Architect": "Architecture Lead",
        "Lead Developer": "Engineering Lead",
        "Technical Executive Sponsor": "Technical Executive",
        "Program/Delivery Lead": "Delivery Manager",
    }
    for i, risk in enumerate(risks, start=start):
        owner = risk_owner_map.get(risk["owner"], risk["owner"])
        phase = "Sprint 0" if risk["impact"].lower() == "high" else "Sprint 1"
        actions.append(
            {
                "id": f"A-{i:02d}",
                "source": risk["id"],
                "action": risk["mitigation"],
                "owner": owner,
                "phase": phase,
                "status": "Open",
            }
        )
    return actions


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build MVP architecture package from review/design artifacts")
    parser.add_argument("--pack-dir", default="stakeholder-pack")
    parser.add_argument("--review-dir", default="stakeholder-pack/review")
    parser.add_argument("--out-dir", default="stakeholder-pack/mvp")
    args = parser.parse_args()

    pack_dir = Path(args.pack_dir)
    review_dir = Path(args.review_dir)
    out_dir = Path(args.out_dir)

    design_dir = pack_dir / "design"
    req_md = maybe_read(design_dir / "02-requirements-spec.md")
    arch_md = maybe_read(design_dir / "03-architecture-spec.md")
    nfr_md = maybe_read(design_dir / "06-nfrs-and-slos.md")
    risk_md = maybe_read(design_dir / "07-risk-register.md")
    interface_md = maybe_read(design_dir / "05-interface-contracts.md")
    vv_md = maybe_read(design_dir / "08-verification-and-validation.md")

    loop_findings = []
    for i in (1, 2, 3):
        loop_findings.extend(collect_findings(maybe_read(review_dir / f"loop-{i}.md")))

    risks = parse_risks(risk_md)
    frs = parse_requirements(req_md)
    actions = build_actions(loop_findings, risks)

    now = datetime.now(timezone.utc).isoformat()

    charter = f"""# Architecture Team Charter (MVP)

Generated: {now}

## Mission
Convert scrutiny/risk outcomes into an implementation-ready MVP architecture that can be executed with explicit ownership, acceptance criteria, and governance gates.

## Team Structure
- Architecture Lead: Owns target architecture, decisions, and technical integrity.
- Engineering Lead: Owns feasibility, service decomposition, and delivery sequencing.
- Data/Integration Engineer: Owns input contracts, schema quality, and integration mappings.
- QA/Validation Lead: Owns verification/validation evidence and release gate checks.
- Delivery Manager: Owns milestone tracking, dependencies, and cross-role escalation.

## Operating Cadence
- Daily architecture sync (15 min): blocker and decision triage.
- Twice-weekly design review: interface and risk closure verification.
- End-of-sprint review: council-ready evidence package update.

## Entry/Exit Gates
- Entry: review panel available, design docs complete, diagram source and PNG present.
- Exit: loop status PASS x3, open critical findings = 0, council disposition ready.
"""

    action_lines = [
        "# Findings Action Log",
        "",
        f"Generated: {now}",
        "",
        "| ID | Source | Action | Owner | Phase | Status |",
        "|---|---|---|---|---|---|",
    ]
    for a in actions:
        action_lines.append(
            f"| {a['id']} | {a['source']} | {a['action']} | {a['owner']} | {a['phase']} | {a['status']} |"
        )

    approach = [
        "# MVP Proposed Approach",
        "",
        f"Generated: {now}",
        "",
        "## Goals",
        "- Deliver a deterministic approval package pipeline with traceable evidence for each decision claim.",
        "- Keep architecture modular so renderer/tool adapters remain interchangeable.",
        "- Reach council-ready posture with measurable gates and ownership accountability.",
        "",
        "## Scope for MVP",
        "- Implement and stabilize ingestion, analysis, reporting, and governance control layers.",
        "- Produce required artifacts: brief, deck, appendix, drawio source, PNG export, and scrutiny package.",
        "- Enforce verification checks before council review.",
        "",
        "## Functional Coverage (from requirements)",
    ]
    for fr in frs:
        approach.append(f"- {fr}")
    approach.extend(
        [
            "",
            "## Delivery Strategy",
            "- Sprint 0: quality gate hardening, ownership normalization, and contract freeze.",
            "- Sprint 1: pipeline reliability and deterministic generation validation.",
            "- Sprint 2: automation polish and council-readiness rehearsal.",
        ]
    )

    architecture = f"""# MVP Architecture Documentation

Generated: {now}

## Target Architecture
{arch_md.strip()}

## Interface and Data Contracts
{interface_md.strip()}

## NFR/SLO Alignment
{nfr_md.strip()}

## Validation Controls
{vv_md.strip()}

## Architecture Decisions for MVP
- Keep layered architecture boundaries explicit to isolate generator, policy, and review concerns.
- Treat diagram outputs as first-class release artifacts (`.drawio` source + `.png` export).
- Block approval progression on missing ownership, missing mitigations, or incomplete review gates.
"""

    delivery = [
        "# MVP Delivery Plan",
        "",
        f"Generated: {now}",
        "",
        "## Milestones",
        "- M1 (Sprint 0): Contract and gate baseline finalized.",
        "- M2 (Sprint 1): Deterministic generation and scrutiny loop automation stabilized.",
        "- M3 (Sprint 2): Council review package approved for human sign-off.",
        "",
        "## Workstreams",
        "- Workstream A: Architecture and integration contract hardening.",
        "- Workstream B: Diagram generation/export quality and drift controls.",
        "- Workstream C: Governance evidence and approval readiness.",
        "",
        "## Acceptance Criteria",
        "- All actions in findings log are assigned and scheduled.",
        "- Required design docs and generated artifacts are complete and current.",
        "- Scrutiny loops 1-3 are PASS with no open blocking findings.",
        "- Council approval record is complete for final sign-off.",
        "",
        "## Dependencies",
        "- draw.io generation/export capability available.",
        "- review-panel and scrutiny-loop skills available and passing.",
        "- Obsidian sync enabled post-gate for stakeholder consumption.",
    ]

    decisions = [
        "# MVP Decision Register",
        "",
        f"Generated: {now}",
        "",
        "| Decision ID | Decision | Rationale | Owner | Status |",
        "|---|---|---|---|---|",
        "| D-01 | Layered architecture retained for MVP | Keeps modularity and change isolation | Architecture Lead | Proposed |",
        "| D-02 | Draw.io source + PNG are mandatory release artifacts | Ensures editability and review portability | Engineering Lead | Approved |",
        "| D-03 | Council gate blocks on unresolved critical findings | Prevents low-confidence approvals | Technical Executive | Approved |",
        "| D-04 | Obsidian publish is part of default gate flow | Keeps stakeholder access consistent | Delivery Manager | Approved |",
    ]

    write(out_dir / "00-arch-team-charter.md", charter)
    write(out_dir / "01-findings-action-log.md", "\n".join(action_lines))
    write(out_dir / "02-mvp-proposed-approach.md", "\n".join(approach))
    write(out_dir / "03-mvp-architecture.md", architecture)
    write(out_dir / "04-mvp-delivery-plan.md", "\n".join(delivery))
    write(out_dir / "05-mvp-decision-register.md", "\n".join(decisions))

    print(f"MVP architecture package generated in: {out_dir}")


if __name__ == "__main__":
    main()
