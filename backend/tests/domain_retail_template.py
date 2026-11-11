import pytest
from pydantic import ValidationError

from app.domain import EXISTING_CLAIMS, authorize, evidence_checklist, get_policy, triage
from app.jsonrpc import failure, success, validate_request
from app.models import AppError, IntakeInput


def test_claim_workspace_and_policy_scopes_are_explicit():
    assert authorize("demo-adjuster", "claims-east")["role"] == "claims adjuster"
    with pytest.raises(AppError) as error:
        authorize("demo-policyholder", "claims-west")
    assert error.value.status == 403
    assert get_policy("auto", "claims-east")["policy_id"] == "POL-AUTO-100"
    assert evidence_checklist("auto", "claims-east")["items"]


def test_triage_flags_manual_review_without_making_coverage_decision():
    result = triage("liability", "claims-west")
    assert result["triage"] == "manual_review"
    assert result["policy"]["status"] == "review"
    assert "No coverage decision" in result["limitations"]
    assert EXISTING_CLAIMS[("claims-east", "auto")]["status"] == "evidence_needed"


def test_strict_intake_and_jsonrpc_contracts():
    with pytest.raises(ValidationError):
        IntakeInput(workspace_id="claims-east", claim_type="auto", unexpected="value")
    request = validate_request({"jsonrpc": "2.0", "id": "claim-42", "method": "tools/call",
                               "params": {"name": "policy_lookup", "arguments": {"claim_type": "auto"}}})
    response = success(request.id, {"status": "accepted"})
    assert response.id == "claim-42" and response.result["status"] == "accepted"
    error = failure(42, -32602, "Invalid params", {"field": "claim_type"})
    assert error.error.code == -32602 and error.error.data["field"] == "claim_type"
    with pytest.raises(Exception):
        validate_request({"jsonrpc": "1.0", "id": 1, "method": "tools/call", "params": {}})
