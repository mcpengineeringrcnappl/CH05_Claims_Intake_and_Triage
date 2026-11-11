import pytest
from pydantic import ValidationError

from app.jsonrpc import failure, success, validate_request


def test_jsonrpc_20_request_id_and_params_are_preserved():
    request = validate_request({"jsonrpc": "2.0", "id": "trace-41", "method": "tools/call",
                               "params": {"name": "policy_lookup", "arguments": {"claim_type": "auto"}}})
    assert request.id == "trace-41"
    assert request.params["name"] == "policy_lookup"
    assert success(request.id, {"status": "ok"}).model_dump(exclude_none=True) == {
        "jsonrpc": "2.0", "id": "trace-41", "result": {"status": "ok"}}


def test_jsonrpc_error_shape_and_invalid_version():
    result = failure(17, -32602, "Invalid params", {"field": "claim_type"})
    assert result.error.code == -32602
    assert result.error.data == {"field": "claim_type"}
    with pytest.raises(Exception):
        validate_request({"jsonrpc": "1.0", "id": 17, "method": "tools/call", "params": {}})
