from datetime import datetime, timezone

from .models import AppError

PROTOCOL_VERSION = "2026-07-28"
FIXTURE_UPDATED_AT = "2026-11-08T10:00:00Z"
WORKSPACES = {
    "claims-east": {"id": "claims-east", "name": "Northline Mutual - East Claims", "region": "Synthetic Eastern service area"},
    "claims-west": {"id": "claims-west", "name": "Northline Mutual - West Claims", "region": "Synthetic Western service area"},
}
IDENTITIES = {
    "demo-policyholder": {"id": "holder-01", "name": "Casey Lane", "role": "policyholder", "workspaces": ["claims-east"]},
    "demo-adjuster": {"id": "adjuster-01", "name": "Jordan Ellis", "role": "claims adjuster", "workspaces": ["claims-east", "claims-west"]},
    "demo-fraud": {"id": "analyst-01", "name": "Morgan Reyes", "role": "fraud analyst", "workspaces": ["claims-east", "claims-west"]},
    "demo-admin": {"id": "admin-01", "name": "Taylor Quinn", "role": "administrator", "workspaces": list(WORKSPACES)},
}
POLICIES = {
    "auto": {"policy_id": "POL-AUTO-100", "coverage": ["collision", "comprehensive", "rental"], "deductible_cents": 50000, "status": "active"},
    "property": {"policy_id": "POL-HOME-200", "coverage": ["dwelling", "personal-property", "temporary-housing"], "deductible_cents": 100000, "status": "active"},
    "liability": {"policy_id": "POL-LIAB-300", "coverage": ["personal-liability", "legal-defense"], "deductible_cents": 0, "status": "review"},
}
EVIDENCE = {
    "auto": ["Incident date and location", "Synthetic vehicle description", "Repair estimate if available", "Police report reference if applicable"],
    "property": ["Incident date and property location", "Affected-area description", "Photographs or repair estimate if available", "Temporary-housing need if applicable"],
    "liability": ["Incident date and location", "Neutral incident description", "Third-party contact reference", "Preserve relevant records"],
}
EXISTING_CLAIMS = {
    ("claims-east", "auto"): {"claim_id": "CLM-E-1042", "workspace_id": "claims-east", "claim_type": "auto", "status": "evidence_needed", "correlation_id": "fixture-claim-east-auto", "created_at": "2026-10-28T15:00:00Z"},
    ("claims-west", "property"): {"claim_id": "CLM-W-2077", "workspace_id": "claims-west", "claim_type": "property", "status": "under_review", "correlation_id": "fixture-claim-west-property", "created_at": "2026-10-30T12:15:00Z"},
}
CAPABILITY_NAMES = {
    "policy_lookup": "tool", "evidence_checklist": "tool", "claim_status": "tool",
    "create_claim_draft": "tool", "claim_record": "resource", "guided_claim_intake": "prompt",
}
SIDE_EFFECT_CAPABILITIES = {"create_claim_draft"}


def authorize(actor: str, workspace_id: str) -> dict:
    identity = IDENTITIES.get(actor)
    if not identity or workspace_id not in identity["workspaces"]:
        raise AppError("permission_denied", "This identity is not authorized for the selected claims workspace.", 403)
    return identity


def source(label: str, uri: str) -> dict:
    return {"provider": "claims-operations", "label": label, "uri": uri,
            "updated_at": FIXTURE_UPDATED_AT, "classification": "synthetic"}


def get_policy(claim_type: str, workspace_id: str) -> dict:
    policy = POLICIES.get(claim_type)
    if policy is None:
        raise AppError("not_found", "Policy type is not in the synthetic catalogue.", 404)
    return {**policy, "source": source("Synthetic policy coverage ledger", f"claims://{workspace_id}/policies/{policy['policy_id']}")}


def policy_lookup(claim_type: str, workspace_id: str) -> dict:
    return get_policy(claim_type, workspace_id)


def evidence_checklist(claim_type: str, workspace_id: str) -> dict:
    if claim_type not in EVIDENCE:
        raise AppError("not_found", "Evidence checklist is not in the synthetic catalogue.", 404)
    return {"claim_type": claim_type, "items": EVIDENCE[claim_type],
            "source": source("Reviewed synthetic evidence checklist", f"claims://{workspace_id}/checklists/{claim_type}-v1")}


def claim_status(claim_type: str, workspace_id: str) -> dict:
    claim = EXISTING_CLAIMS.get((workspace_id, claim_type))
    return {"claim": claim, "source": source("Synthetic claim status index", f"claims://{workspace_id}/claims/index")}


def triage(claim_type: str, workspace_id: str) -> dict:
    policy = get_policy(claim_type, workspace_id)
    checklist = evidence_checklist(claim_type, workspace_id)
    existing = claim_status(claim_type, workspace_id)
    reasons = [f"Policy {policy['policy_id']} is marked {policy['status']} in the synthetic fixture.",
               f"{len(checklist['items'])} evidence checklist items are available."]
    if policy["status"] == "review":
        priority = "manual_review"
        reasons.append("This policy fixture requires manual review; no coverage decision is made.")
    elif existing["claim"]:
        priority = "priority_review" if existing["claim"]["status"] == "evidence_needed" else "routine"
        reasons.append(f"An existing synthetic claim {existing['claim']['claim_id']} is available for context.")
    else:
        priority = "routine"
    return {"claim_type": claim_type, "policy": policy, "evidence_checklist": checklist["items"],
            "existing_claim": existing["claim"], "triage": priority, "rationale": reasons,
            "sources": [policy["source"], checklist["source"], existing["source"]]}


def claim_resource(claim_id: str, workspace_id: str, store) -> dict:
    if not claim_id.startswith(("CLM-E-", "CLM-W-", "CLM-D-")):
        raise AppError("not_found", "Claim is not available in the synthetic resource catalogue.", 404)
    claim = store.claim(claim_id, workspace_id)
    return {"claim": claim, "source": source("Synthetic claim resource", f"claims://{workspace_id}/claims/{claim_id}"),
            "captured_at": datetime.now(timezone.utc).isoformat()}


class ClaimsDomain:
    def __init__(self, store, actor: str, workspace_id: str, trace: str):
        authorize(actor, workspace_id)
        self.store = store
        self.actor = actor
        self.workspace_id = workspace_id
        self.trace = trace

    def policies(self):
        self.store.guard(self.actor, self.workspace_id, "policy_lookup")
        return {claim_type: get_policy(claim_type, self.workspace_id) for claim_type in POLICIES}

    def policy(self, claim_type: str):
        self.store.guard(self.actor, self.workspace_id, "policy_lookup")
        return get_policy(claim_type, self.workspace_id)

    def checklist(self, claim_type: str):
        self.store.guard(self.actor, self.workspace_id, "evidence_checklist")
        return evidence_checklist(claim_type, self.workspace_id)

    def status(self, claim_type: str):
        self.store.guard(self.actor, self.workspace_id, "claim_status")
        return claim_status(claim_type, self.workspace_id)

    def resource(self, claim_id: str):
        self.store.guard(self.actor, self.workspace_id, "claim_record")
        return claim_resource(claim_id, self.workspace_id, self.store)
