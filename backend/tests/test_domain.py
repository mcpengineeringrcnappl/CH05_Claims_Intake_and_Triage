import pytest
from pydantic import ValidationError

from app.domain import EXISTING_CLAIMS, authorize, evidence_checklist, get_policy, triage
from app.models import AppError, IntakeInput


def test_claim_workspace_and_policy_scopes_are_enforced():
    assert authorize("demo-adjuster", "claims-east")["role"] == "claims adjuster"
    with pytest.raises(AppError) as error:
        authorize("demo-policyholder", "claims-west")
    assert error.value.status == 403
    assert get_policy("auto", "claims-east")["policy_id"] == "POL-AUTO-100"
    assert evidence_checklist("auto", "claims-east")["items"]


def test_triage_marks_manual_review_without_a_coverage_decision():
    result = triage("liability", "claims-west")
    assert result["triage"] == "manual_review"
    assert result["policy"]["status"] == "review"
    assert "claim_id" in EXISTING_CLAIMS[("claims-east", "auto")]
    assert len(result["sources"]) == 3


def test_strict_intake_rejects_extra_fields_and_unknown_claim_types():
    with pytest.raises(ValidationError):
        IntakeInput(workspace_id="claims-east", claim_type="auto", arbitrary_url="https://example.invalid")
    with pytest.raises(ValidationError):
        IntakeInput(workspace_id="claims-east", claim_type="fraud")
