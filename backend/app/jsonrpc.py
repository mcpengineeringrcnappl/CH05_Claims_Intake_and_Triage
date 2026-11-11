from .models import AppError, JsonRpcRequest, JsonRpcResponse

ERRORS = {
    "parse_error": (-32700, "Parse error"),
    "invalid_request": (-32600, "Invalid request"),
    "method_not_found": (-32601, "Method not found"),
    "invalid_params": (-32602, "Invalid params"),
    "internal_error": (-32603, "Internal error"),
}


def validate_request(value: object) -> JsonRpcRequest:
    try:
        request = JsonRpcRequest.model_validate(value)
    except Exception as error:
        raise AppError("invalid_jsonrpc_request", "JSON-RPC request must use version 2.0, an ID, method and object params.", 422) from error
    return request


def success(request_id: str | int, result: dict) -> JsonRpcResponse:
    return JsonRpcResponse(jsonrpc="2.0", id=request_id, result=result)


def failure(request_id: str | int | None, code: int, message: str, data: dict | None = None) -> JsonRpcResponse:
    return JsonRpcResponse(jsonrpc="2.0", id=request_id,
                            error={"code": code, "message": message, "data": data})
