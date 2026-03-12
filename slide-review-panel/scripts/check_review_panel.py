#!/usr/bin/env python3
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Check and build slide review panel metadata.")
    parser.add_argument("--pack-dir", default="stakeholder-pack")
    parser.add_argument("--out-dir", default="stakeholder-pack/review")
    args = parser.parse_args()

    pack_dir = Path(args.pack_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    required = [
        pack_dir / "executive-deck.md",
        pack_dir / "architect-appendix.md",
        pack_dir / "approval-brief.md",
    ]

    missing = [str(p) for p in required if not p.exists()]
    available = len(missing) == 0

    panel = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "available": available,
        "roles": [
            {
                "role": "Technical Executive Reviewer",
                "focus": ["decision clarity", "business outcomes", "risk posture", "approval asks"],
            },
            {
                "role": "Lead Architect Reviewer",
                "focus": ["architecture coherence", "integration contracts", "quality attributes", "governance"],
            },
            {
                "role": "Lead Developer Reviewer",
                "focus": ["implementation feasibility", "delivery plan", "testability", "ownership realism"],
            },
        ],
        "required_inputs": [str(p) for p in required],
        "missing_inputs": missing,
    }

    (out_dir / "review-panel.json").write_text(json.dumps(panel, indent=2), encoding="utf-8")

    lines = [
        "# Review Panel Status",
        "",
        f"Generated: {panel['generated_at_utc']}",
        f"Panel available: {'YES' if available else 'NO'}",
        "",
        "## Roles",
    ]
    for r in panel["roles"]:
        lines.append(f"- {r['role']}: {', '.join(r['focus'])}")

    if missing:
        lines.extend(["", "## Blockers"])
        for m in missing:
            lines.append(f"- Missing: {m}")

    (out_dir / "review-panel-status.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Review panel status written to: {out_dir}")


if __name__ == "__main__":
    main()
