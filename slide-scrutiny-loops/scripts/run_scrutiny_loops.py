#!/usr/bin/env python3
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


REQUIRED_HEADINGS_DECK = [
    "## Slide 1: Decision Summary",
    "## Slide 2: Why This Project",
    "## Slide 3: Architecture Direction",
    "## Slide 4: Top Risks and Mitigations",
    "## Slide 5: Approval Asks",
]

REQUIRED_HEADINGS_APPENDIX = [
    "## 1) Component Inventory",
    "## 2) Integration Contracts",
    "## 3) Governance Controls",
    "## 4) Open Technical Decisions",
]

REQUIRED_DESIGN_DOCS = [
    "01-system-context.md",
    "02-requirements-spec.md",
    "03-architecture-spec.md",
    "04-data-model.md",
    "05-interface-contracts.md",
    "06-nfrs-and-slos.md",
    "07-risk-register.md",
    "08-verification-and-validation.md",
    "09-diagram-requirements.md",
]


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def exists_nonempty(p: Path) -> bool:
    return p.exists() and p.stat().st_size > 0


def check_coverage(deck: str, appendix: str, brief: str, pack_dir: Path):
    issues = []
    for h in REQUIRED_HEADINGS_DECK:
        if h not in deck:
            issues.append(f"Missing deck heading: {h}")
    for h in REQUIRED_HEADINGS_APPENDIX:
        if h not in appendix:
            issues.append(f"Missing appendix heading: {h}")
    if "## 8) Decisions Required for Approval" not in brief:
        issues.append("Brief missing explicit approval decision section")

    design_dir = pack_dir / "design"
    for doc in REQUIRED_DESIGN_DOCS:
        if not exists_nonempty(design_dir / doc):
            issues.append(f"Missing or empty design doc: design/{doc}")

    if not exists_nonempty(pack_dir / "generated" / "architecture.drawio"):
        issues.append("Missing diagram source: generated/architecture.drawio")
    if not exists_nonempty(pack_dir / "generated" / "architecture-diagram.png"):
        issues.append("Missing required diagram image export: generated/architecture-diagram.png")

    return issues


def check_coherence(deck: str, appendix: str, brief: str):
    issues = []
    if "Readiness:" not in deck:
        issues.append("Deck missing explicit readiness metric")
    if "Readiness status:" not in brief and "Human-review ready" not in brief:
        issues.append("Brief missing explicit readiness disposition")
    if "Approve" not in deck:
        issues.append("Deck lacks explicit approval asks")

    arch_decisions = len(re.findall(r"^- .*architecture", brief, flags=re.IGNORECASE | re.MULTILINE))
    if arch_decisions == 0:
        issues.append("Brief lacks architecture decision bullets")

    return issues


def check_decision_precision(deck: str, appendix: str, brief: str, pack_dir: Path):
    issues = []
    decision_lines = [line for line in brief.splitlines() if line.strip().startswith("- Approve")]
    if len(decision_lines) < 3:
        issues.append("Less than 3 explicit approval decisions in brief")
    if "Owner" not in appendix:
        issues.append("Appendix does not clearly expose ownership accountability")
    if "Mitigation" not in deck:
        issues.append("Deck risks are missing mitigation language")

    council = pack_dir / "review" / "council-approval.md"
    if not exists_nonempty(council):
        issues.append("Missing council approval record: review/council-approval.md")
    else:
        text = read(council)
        if "Status: APPROVED" not in text:
            issues.append("Council approval status is not APPROVED")

    return issues


def loop_findings(loop_idx: int, deck: str, appendix: str, brief: str, pack_dir: Path):
    if loop_idx == 1:
        raw = check_coverage(deck, appendix, brief, pack_dir)
        gate = "coverage"
    elif loop_idx == 2:
        raw = check_coherence(deck, appendix, brief)
        gate = "coherence"
    else:
        raw = check_decision_precision(deck, appendix, brief, pack_dir)
        gate = "approval-readiness"

    findings = {
        "loop": loop_idx,
        "gate": gate,
        "status": "pass" if not raw else "needs-work",
        "role_findings": {
            "Technical Executive Reviewer": [],
            "Lead Architect Reviewer": [],
            "Lead Developer Reviewer": [],
        },
    }

    for issue in raw:
        findings["role_findings"]["Technical Executive Reviewer"].append(issue)
        findings["role_findings"]["Lead Architect Reviewer"].append(issue)
        findings["role_findings"]["Lead Developer Reviewer"].append(issue)

    return findings


def write_loop_report(path: Path, f):
    lines = [
        f"# Scrutiny Loop {f['loop']}",
        "",
        f"Gate: {f['gate']}",
        f"Status: {f['status'].upper()}",
        "",
    ]
    for role, items in f["role_findings"].items():
        lines.append(f"## {role}")
        if items:
            for i in items:
                lines.append(f"- {i}")
        else:
            lines.append("- No blocking findings")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Run multi-loop slide scrutiny process.")
    parser.add_argument("--pack-dir", default="stakeholder-pack")
    parser.add_argument("--review-dir", default="stakeholder-pack/review")
    parser.add_argument("--loops", type=int, default=3)
    args = parser.parse_args()

    pack_dir = Path(args.pack_dir)
    review_dir = Path(args.review_dir)
    review_dir.mkdir(parents=True, exist_ok=True)

    panel_path = review_dir / "review-panel.json"
    if not panel_path.exists():
        raise SystemExit(f"Missing review panel file: {panel_path}")

    panel = json.loads(panel_path.read_text(encoding="utf-8"))
    if not panel.get("available", False):
        raise SystemExit("Review panel is not available. Resolve blockers in review-panel-status.md first.")

    deck = read(pack_dir / "executive-deck.md")
    appendix = read(pack_dir / "architect-appendix.md")
    brief = read(pack_dir / "approval-brief.md")

    loops = max(1, args.loops)
    all_findings = []
    for i in range(1, loops + 1):
        f = loop_findings(i, deck, appendix, brief, pack_dir)
        all_findings.append(f)
        write_loop_report(review_dir / f"loop-{i}.md", f)

    open_issues = sum(len(items) for f in all_findings for items in f["role_findings"].values())

    summary_lines = [
        "# Scrutiny Summary",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Loops run: {loops}",
        f"Open role findings: {open_issues}",
        "",
        "## Loop Status",
    ]
    for f in all_findings:
        summary_lines.append(f"- Loop {f['loop']} ({f['gate']}): {f['status'].upper()}")
    (review_dir / "scrutiny-summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    package_lines = [
        "# Human Review Package",
        "",
        "This package is ready for final human review by technical executive and architecture leads only when all loops pass and council status is APPROVED.",
        "",
        "## Included Artifacts",
        "- stakeholder-pack/design/*",
        "- stakeholder-pack/executive-deck.md",
        "- stakeholder-pack/architect-appendix.md",
        "- stakeholder-pack/approval-brief.md",
        "- stakeholder-pack/generated/architecture.drawio",
        "- stakeholder-pack/generated/architecture-diagram.png",
        "- review/loop-1.md",
        "- review/loop-2.md",
        "- review/loop-3.md",
        "- review/scrutiny-summary.md",
        "- review/council-approval.md",
    ]
    (review_dir / "human-review-package.md").write_text("\n".join(package_lines) + "\n", encoding="utf-8")

    print(f"Scrutiny loops complete. Review outputs in: {review_dir}")


if __name__ == "__main__":
    main()
