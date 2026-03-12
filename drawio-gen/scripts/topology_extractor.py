"""
topology_extractor.py — Extract structured architecture topology from pipeline markdown docs.

Uses Claude API tool-use to parse markdown into a typed TopologyGraph dataclass.
No free-text output — schema-enforced via tool_choice.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

import anthropic
import subprocess

MODEL = "claude-opus-4-6"
MAX_TOKENS = 8192


def _resolve_anthropic_client() -> anthropic.Anthropic:
    """Resolve Anthropic credentials using the same chain as pipeline/auth.py."""
    import os, json

    # 1. Env var
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        return anthropic.Anthropic(api_key=api_key)

    auth_token = os.environ.get("ANTHROPIC_AUTH_TOKEN")
    if auth_token:
        return anthropic.Anthropic(auth_token=auth_token)

    # 2. macOS keychain — Claude Code credentials JSON
    try:
        r = subprocess.run(
            ["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
            capture_output=True, text=True, timeout=5,
        )
        if r.returncode == 0:
            data = json.loads(r.stdout.strip())
            token = data.get("claudeAiOauth", {}).get("accessToken", "")
            if token and not token.startswith("sk-ant-oat"):
                return anthropic.Anthropic(api_key=token)
    except Exception:
        pass

    # 3. Try pipeline auth module + SubprocessClient if available
    try:
        import sys
        pipeline_root = Path.home() / "code" / "CloudPlatformBuild"
        if str(pipeline_root) not in sys.path:
            sys.path.insert(0, str(pipeline_root))
        from pipeline.auth import resolve_auth
        auth_kwargs = resolve_auth()
        if auth_kwargs:
            return anthropic.Anthropic(**auth_kwargs)
    except Exception:
        pass

    # 4. OpenAI adapter via pipeline keychain
    try:
        import sys
        pipeline_root = Path.home() / "code" / "CloudPlatformBuild"
        if str(pipeline_root) not in sys.path:
            sys.path.insert(0, str(pipeline_root))
        from pipeline.auth import make_openai_client
        client = make_openai_client()
        if client is not None:
            return client  # type: ignore[return-value]
    except Exception:
        pass

    # 5. SubprocessClient via claude CLI (works when Claude Code session is active)
    try:
        import sys
        pipeline_root = Path.home() / "code" / "CloudPlatformBuild"
        if str(pipeline_root) not in sys.path:
            sys.path.insert(0, str(pipeline_root))
        from pipeline.subprocess_client import SubprocessClient, subprocess_available
        if subprocess_available():
            return SubprocessClient()  # type: ignore[return-value]
    except Exception:
        pass

    raise RuntimeError(
        "Could not resolve Anthropic credentials. "
        "Set ANTHROPIC_API_KEY, or ensure pipeline/subprocess_client.py is available "
        "and the claude CLI is in PATH."
    )

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Region:
    id: str                        # e.g. "us-east-1"
    label: str                     # e.g. "Primary Region: US-East-1"
    role: str                      # "primary" | "dr" | "secondary"
    cloud: str = "aws"             # "aws" | "azure" | "gcp" | "on-prem"

@dataclass
class OrgUnit:
    id: str                        # e.g. "ou-foundation"
    label: str
    parent_id: str                 # "root" or parent OU id
    region_id: str
    ou_type: str = "workload"      # "foundation" | "security" | "infrastructure" | "workload" | "sandbox"

@dataclass
class Account:
    id: str                        # e.g. "acct-gold-csbd"
    label: str
    tier: str                      # "silver" | "gold" | "platinum"
    ou_id: str
    region_id: str
    role: str = "primary"          # "primary" | "dr"
    bu: str = ""                   # business unit name

@dataclass
class Subnet:
    id: str
    label: str
    subnet_type: str               # "public" | "private" | "ipv6-only" | "transit"
    ip_stack: str = "dual"         # "dual" | "ipv4" | "ipv6"
    count: int = 1                 # e.g. x3

@dataclass
class VPC:
    id: str
    label: str
    account_id: str
    region_id: str
    cidr: str = ""
    subnets: list[Subnet] = field(default_factory=list)

@dataclass
class Service:
    id: str
    label: str
    shape_key: str                 # key into style_catalog.json shapes
    container_id: str              # which VPC / account / OU this lives in
    notes: str = ""

@dataclass
class Connection:
    id: str
    source_id: str
    target_id: str
    edge_type: str                 # key into style_catalog.json edges
    label: str = ""
    dashed: bool = False
    bidirectional: bool = False

@dataclass
class Annotation:
    id: str
    text: str
    annotation_type: str           # "auth_path" | "dr_path" | "warning" | "note"
    step_number: Optional[int] = None
    attached_to: str = ""          # service/container id this annotates

@dataclass
class TopologyGraph:
    title: str
    cloud_provider: str            # "aws" | "azure" | "multi"
    regions: list[Region] = field(default_factory=list)
    ous: list[OrgUnit] = field(default_factory=list)
    accounts: list[Account] = field(default_factory=list)
    vpcs: list[VPC] = field(default_factory=list)
    services: list[Service] = field(default_factory=list)
    connections: list[Connection] = field(default_factory=list)
    annotations: list[Annotation] = field(default_factory=list)
    on_prem_label: str = "On-Premises / Data Center"

# ---------------------------------------------------------------------------
# Claude tool definitions
# ---------------------------------------------------------------------------

_EXTRACT_TOPOLOGY_TOOL = {
    "name": "extract_topology",
    "description": "Extract structured architecture topology from cloud architecture markdown documents.",
    "input_schema": {
        "type": "object",
        "required": ["title", "cloud_provider", "regions", "ous", "accounts", "vpcs", "services", "connections", "annotations"],
        "properties": {
            "title": {"type": "string"},
            "cloud_provider": {"type": "string", "enum": ["aws", "azure", "multi"]},
            "on_prem_label": {"type": "string"},
            "regions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "label", "role", "cloud"],
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "role": {"type": "string", "enum": ["primary", "dr", "secondary"]},
                        "cloud": {"type": "string"}
                    }
                }
            },
            "ous": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "label", "parent_id", "region_id", "ou_type"],
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "parent_id": {"type": "string"},
                        "region_id": {"type": "string"},
                        "ou_type": {"type": "string", "enum": ["foundation", "security", "infrastructure", "workload", "sandbox", "exceptions", "quarantine", "suspended"]}
                    }
                }
            },
            "accounts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "label", "tier", "ou_id", "region_id"],
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "tier": {"type": "string", "enum": ["silver", "gold", "platinum"]},
                        "ou_id": {"type": "string"},
                        "region_id": {"type": "string"},
                        "role": {"type": "string", "enum": ["primary", "dr"]},
                        "bu": {"type": "string"}
                    }
                }
            },
            "vpcs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "label", "account_id", "region_id"],
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "account_id": {"type": "string"},
                        "region_id": {"type": "string"},
                        "cidr": {"type": "string"},
                        "subnets": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["id", "label", "subnet_type", "ip_stack"],
                                "properties": {
                                    "id": {"type": "string"},
                                    "label": {"type": "string"},
                                    "subnet_type": {"type": "string", "enum": ["public", "private", "ipv6-only", "transit"]},
                                    "ip_stack": {"type": "string", "enum": ["dual", "ipv4", "ipv6"]},
                                    "count": {"type": "integer"}
                                }
                            }
                        }
                    }
                }
            },
            "services": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "label", "shape_key", "container_id"],
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                        "shape_key": {
                            "type": "string",
                            "enum": ["waf", "transit_gateway", "elastic_load_balancing", "network_firewall",
                                     "internet_gateway", "end_user", "internet_cloud", "nat_gateway",
                                     "iam_identity_center", "direct_connect", "route53", "shield",
                                     "cloudtrail", "guardduty", "kms", "s3", "ec2", "vpn_gateway"]
                        },
                        "container_id": {"type": "string"},
                        "notes": {"type": "string"}
                    }
                }
            },
            "connections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "source_id", "target_id", "edge_type"],
                    "properties": {
                        "id": {"type": "string"},
                        "source_id": {"type": "string"},
                        "target_id": {"type": "string"},
                        "edge_type": {
                            "type": "string",
                            "enum": ["standard", "standard_small", "mgmt_dashed", "security_red",
                                     "security_red_dashed", "data_blue", "success_green", "neutral_dashed",
                                     "no_arrow", "classic_arrow"]
                        },
                        "label": {"type": "string"},
                        "dashed": {"type": "boolean"},
                        "bidirectional": {"type": "boolean"}
                    }
                }
            },
            "annotations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["id", "text", "annotation_type"],
                    "properties": {
                        "id": {"type": "string"},
                        "text": {"type": "string"},
                        "annotation_type": {"type": "string", "enum": ["auth_path", "dr_path", "warning", "note"]},
                        "step_number": {"type": "integer"},
                        "attached_to": {"type": "string"}
                    }
                }
            }
        }
    }
}

_SYSTEM_PROMPT = """You are a cloud architecture analyst. Extract a topology graph from architecture markdown docs. Call extract_topology with the result.

ID rules: kebab-case. regions=region-codes, OUs=ou-{name}, accounts=acct-{tier}-{bu}, services={shape_key}-{location}.
Shape map: WAF→waf, TGW→transit_gateway, ELB/ALB/NLB→elastic_load_balancing, ANFW/Network Firewall→network_firewall, IGW→internet_gateway, NAT GW→nat_gateway, IAM Identity Center→iam_identity_center, DX/Direct Connect→direct_connect, Route53→route53, GuardDuty→guardduty, KMS→kms, S3→s3, EC2→ec2, VPN→vpn_gateway.
Edge map: control-plane/auth→mgmt_dashed, firewall/inspection→security_red, data/replication→data_blue, DR failover→success_green, general→standard.
Extract subnets only when explicitly named. Annotations max 200 chars. Multi-region concepts get one entry per region. Top-level OU parent_id="root"."""

# ---------------------------------------------------------------------------
# Extractor
# ---------------------------------------------------------------------------

def _build_context(docs: dict[str, str], diagram_type: str) -> str:
    """Combine doc contents into a single extraction prompt."""
    parts = [f"Diagram type requested: {diagram_type}\n"]
    for doc_name, content in docs.items():
        # Truncate very large docs to stay within context
        truncated = content[:12000] if len(content) > 12000 else content
        parts.append(f"--- {doc_name} ---\n{truncated}\n")
    return "\n".join(parts)


def extract_topology(
    docs: dict[str, str],
    diagram_type: str = "connectivity",
    client: anthropic.Anthropic | None = None,
) -> TopologyGraph:
    """
    Extract a TopologyGraph from markdown documents via Claude tool-use.

    Args:
        docs: dict mapping filename → file content
        diagram_type: one of connectivity | ou-structure | reference | full
        client: optional pre-constructed Anthropic client (useful for testing)

    Returns:
        TopologyGraph populated from Claude's structured output
    """
    if client is None:
        client = _resolve_anthropic_client()

    context = _build_context(docs, diagram_type)

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=_SYSTEM_PROMPT,
        tools=[_EXTRACT_TOPOLOGY_TOOL],
        tool_choice={"type": "tool", "name": "extract_topology"},
        messages=[
            {
                "role": "user",
                "content": f"Extract the architecture topology from these documents:\n\n{context}"
            }
        ]
    )

    # Extract tool use block
    tool_block = next(
        (b for b in response.content if b.type == "tool_use"),
        None
    )
    if tool_block is None:
        raise RuntimeError("Claude did not return a tool_use block — unexpected response format")

    data = tool_block.input
    return _deserialize(data)


def _deserialize(data: dict) -> TopologyGraph:
    """Convert raw dict from Claude tool output into TopologyGraph dataclass."""
    regions = [Region(**r) for r in data.get("regions", [])]
    ous = [OrgUnit(**o) for o in data.get("ous", [])]
    accounts = [Account(**a) for a in data.get("accounts", [])]

    vpcs = []
    for v in data.get("vpcs", []):
        subnets = [Subnet(**s) for s in v.pop("subnets", [])]
        vpcs.append(VPC(**v, subnets=subnets))

    services = [Service(**s) for s in data.get("services", [])]
    connections = [Connection(**c) for c in data.get("connections", [])]
    annotations = [Annotation(**a) for a in data.get("annotations", [])]

    return TopologyGraph(
        title=data.get("title", "Cloud Platform Architecture"),
        cloud_provider=data.get("cloud_provider", "aws"),
        on_prem_label=data.get("on_prem_label", "On-Premises / Data Center"),
        regions=regions,
        ous=ous,
        accounts=accounts,
        vpcs=vpcs,
        services=services,
        connections=connections,
        annotations=annotations,
    )


def load_docs(output_dir: Path, diagram_type: str) -> dict[str, str]:
    """Load relevant markdown docs from a pipeline output directory."""
    DOC_MAP = {
        "connectivity": ["connectivity_architecture.md", "reference_architecture.md"],
        "ou-structure": ["ou_structure.md", "reference_architecture.md"],
        "reference":    ["reference_architecture.md", "connectivity_architecture.md", "ou_structure.md"],
        "full":         [
            "reference_architecture.md",
            "connectivity_architecture.md",
            "ou_structure.md",
            "zero_trust_security.md",
            "resiliency_dr.md",
        ],
    }
    target_docs = DOC_MAP.get(diagram_type, ["reference_architecture.md"])
    docs = {}
    for filename in target_docs:
        path = output_dir / filename
        if path.exists():
            docs[filename] = path.read_text(encoding="utf-8")
    return docs


def topology_to_json(graph: TopologyGraph) -> str:
    return json.dumps(asdict(graph), indent=2)


def topology_from_json(path: Path) -> TopologyGraph:
    data = json.loads(path.read_text(encoding="utf-8"))
    return _deserialize(data)
