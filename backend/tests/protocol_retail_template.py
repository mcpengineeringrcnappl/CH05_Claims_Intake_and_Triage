import os
import sys
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from app.domain import PROTOCOL_VERSION


def params(actor="demo-adjuster", workspace="claims-east"):
    return StdioServerParameters(command=sys.executable,
                                 cwd=Path(__file__).resolve().parents[1],
                                 args=["-m", "app.claims_mcp", "--actor", actor, "--workspace", workspace, "--trace", "claims-protocol-test"],
                                 env={"DATABASE_URL": os.environ["DATABASE_URL"], "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"})


@pytest.mark.asyncio
async def test_official_sdk_claim_tools_resource_prompt_and_protocol():
    async with Client(params(), read_timeout_seconds=5) as client:
        assert client.protocol_version == PROTOCOL_VERSION
        tools = (await client.list_tools()).tools
        by_name = {item.name: item for item in tools}
        assert set(by_name) == {"policy_lookup", "evidence_checklist", "claim_status", "create_claim_draft"}
        assert by_name["policy_lookup"].annotations.read_only_hint is True
        assert by_name["create_claim_draft"].annotations.read_only_hint is False
        assert any(item.name == "claim_record" for item in (await client.list_resource_templates()).resource_templates)
        assert any(item.name == "guided_claim_intake" for item in (await client.list_prompts()).prompts)
        policy = await client.call_tool("policy_lookup", {"claim_type": "auto"})
        assert policy.is_error is False
        assert policy.structured_content["policy"]["policy_id"] == "POL-AUTO-100"
        claim = await client.read_resource("claims://claims-east/claims/CLM-E-1042")
        assert '"claim_id": "CLM-E-1042"' in claim.contents[0].text
        prompt = await client.get_prompt("guided_claim_intake", {"claim_type": "auto"})
        assert prompt.messages


@pytest.mark.asyncio
async def test_resource_cannot_cross_claims_workspace():
    async with Client(params(actor="demo-policyholder"), read_timeout_seconds=5) as client:
        with pytest.raises(Exception):
            await client.read_resource("claims://claims-west/claims/CLM-W-2077")
