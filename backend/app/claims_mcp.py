import argparse
import json
import os

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ToolAnnotations
from pydantic import JsonValue

from .domain import CAPABILITY_NAMES, ClaimsDomain
from .models import AppError
from .store import Store

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


def build_server(domain: ClaimsDomain):
    server = MCPServer("Claims Intake and Triage", version="1.0.0",
                       instructions="Synthetic insurance claims only. Claim status is not a coverage decision. Draft creation requires a separate approved snapshot and never submits a claim.")

    def safe_call(function, *args):
        try:
            return function(*args)
        except AppError as error:
            raise ToolError(json.dumps({"category": error.category, "message": error.message,
                                        "status": error.status, "retryable": error.retryable})) from error

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def policy_lookup(claim_type: str) -> dict[str, JsonValue]:
        """Read synthetic policy coverage metadata; not an entitlement or coverage decision."""
        return safe_call(domain.policy, claim_type)

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def evidence_checklist(claim_type: str) -> dict[str, JsonValue]:
        """Return a versioned synthetic evidence checklist for the selected claim type."""
        return safe_call(domain.checklist, claim_type)

    @server.tool(annotations=READ_ONLY, structured_output=True)
    def claim_status(claim_type: str) -> dict[str, JsonValue]:
        """Read an existing synthetic claim status in the scoped workspace."""
        return safe_call(domain.status, claim_type)

    @server.tool(annotations=WRITE, structured_output=True)
    def create_claim_draft(approval_id: str) -> dict[str, JsonValue]:
        """Create a local claim draft from an approved snapshot; never submits or settles a claim."""
        try:
            return domain.store.execute_approved(domain.actor, domain.workspace_id, approval_id, domain.trace)
        except AppError as error:
            raise ToolError(json.dumps({"category": error.category, "message": error.message,
                                        "status": error.status, "retryable": error.retryable})) from error

    @server.resource("claims://{workspace_id}/claims/{claim_id}", name="claim_record", mime_type="application/json")
    def claim_record(workspace_id: str, claim_id: str) -> str:
        try:
            if workspace_id != domain.workspace_id:
                raise AppError("permission_denied", "Resource workspace does not match the authorized session.", 403)
            return json.dumps(domain.resource(claim_id), default=str)
        except AppError as error:
            raise ResourceError(error.message) from error

    @server.prompt(name="guided_claim_intake")
    def guided_claim_intake(claim_type: str) -> str:
        """Return the reviewed claim-intake prompt template, version 1.0."""
        domain.store.guard(domain.actor, domain.workspace_id, "guided_claim_intake")
        if claim_type not in {"auto", "property", "liability"}:
            raise ToolError("Unsupported synthetic claim type.")
        return ("Claim intake template v1.0. Validate message correlation, show policy and evidence sources, "
                "avoid coverage decisions, and require a separate adjuster approval before creating a local draft. "
                f"Synthetic claim class: {claim_type}.")

    if len(CAPABILITY_NAMES) != 6:
        raise RuntimeError("Claims MCP registry does not match the server declarations")
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--actor", choices=["demo-policyholder", "demo-adjuster", "demo-fraud", "demo-admin"], required=True)
    parser.add_argument("--workspace", choices=["claims-east", "claims-west"], required=True)
    parser.add_argument("--trace", required=True)
    args = parser.parse_args()
    domain = ClaimsDomain(Store(os.environ["DATABASE_URL"]), args.actor, args.workspace, args.trace)
    build_server(domain).run(transport="stdio")


if __name__ == "__main__":
    main()
