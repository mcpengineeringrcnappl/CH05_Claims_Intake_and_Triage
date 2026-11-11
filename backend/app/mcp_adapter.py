import json
import sys
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.shared.exceptions import MCPError

from .domain import CAPABILITY_NAMES, PROTOCOL_VERSION, SIDE_EFFECT_CAPABILITIES
from .jsonrpc import failure, success, validate_request
from .models import AppError
from .store import Store

READ_TOOLS = {"policy_lookup", "evidence_checklist", "claim_status"}
WRITE_TOOLS = {"create_claim_draft"}
ALL_TOOLS = READ_TOOLS | WRITE_TOOLS
ERROR_CODES = {"parse_error": -32700, "invalid_request": -32600, "method_not_found": -32601,
               "invalid_params": -32602, "internal_error": -32603, "permission_denied": -32003,
               "not_found": -32004, "conflict": -32009}


class MCPAdapter:
    def __init__(self, store: Store, telemetry=None):
        self.store = store
        self.telemetry = telemetry

    @asynccontextmanager
    async def connect(self, actor: str, workspace: str, trace: str):
        self.store.guard(actor, workspace)
        params = StdioServerParameters(
            command=sys.executable,
            cwd=Path(__file__).resolve().parent.parent,
            args=["-m", "app.claims_mcp", "--actor", actor, "--workspace", workspace, "--trace", trace],
            env={"DATABASE_URL": self.store.dsn, "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1",
                 "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"},
        )
        try:
            async with Client(params, read_timeout_seconds=5) as client:
                if client.protocol_version != PROTOCOL_VERSION:
                    raise AppError("protocol_mismatch", "Claims server negotiated an unsupported MCP protocol version.", 502)
                yield client
        except (TimeoutError, OSError, MCPError) as error:
            raise AppError("dependency_unavailable", "Claims MCP server is unavailable; inspect history before retrying.", 503, True) from error

    async def invoke(self, client, actor: str, workspace: str, request_id: str,
                     name: str, arguments: dict, trace: str) -> dict:
        if name not in ALL_TOOLS:
            raise AppError("permission_denied", "The claims host cannot invoke an unregistered capability.", 403)
        self.store.guard(actor, workspace, name)
        rpc_id = f"{request_id}:{uuid.uuid4().hex}"
        rpc_request = validate_request({"jsonrpc": "2.0", "id": rpc_id, "method": "tools/call",
                                        "params": {"name": name, "arguments": arguments}})
        started = time.monotonic()
        outcome = "failed"
        try:
            if self.telemetry:
                with self.telemetry.tracer.start_as_current_span("mcp.jsonrpc.request") as span:
                    span.set_attribute("rpc.system", "jsonrpc")
                    span.set_attribute("rpc.method", rpc_request.method)
                    span.set_attribute("rpc.id", rpc_id)
                    result = await client.call_tool(name, arguments)
            else:
                result = await client.call_tool(name, arguments)
            if result.is_error:
                text = "\n".join(item.text for item in result.content if item.type == "text")
                try:
                    detail = json.loads(text)
                except json.JSONDecodeError as error:
                    raise AppError("provider_contract", "Claims MCP tool returned an invalid error object.", 502) from error
                error = {"code": ERROR_CODES.get(detail.get("category"), -32000),
                         "message": detail.get("message", "Claims MCP request failed."),
                         "data": {"category": detail.get("category", "provider_error"),
                                  "retryable": detail.get("retryable", False)}}
                response = failure(rpc_request.id, error["code"], error["message"], error["data"])
                if response.id != rpc_request.id or response.error is None or response.result is not None:
                    raise AppError("provider_contract", "JSON-RPC error response did not match its request ID.", 502)
                raise AppError(error["data"]["category"], error["message"], int(detail.get("status", 502)),
                               bool(error["data"]["retryable"]))
            if not isinstance(result.structured_content, dict):
                raise AppError("provider_contract", "Claims MCP tool returned no structured result.", 502)
            response = success(rpc_request.id, result.structured_content)
            if response.id != rpc_request.id or response.error is not None:
                raise AppError("provider_contract", "JSON-RPC response ID does not match the request.", 502)
            outcome = "completed"
            return response.result
        finally:
            duration = round((time.monotonic() - started) * 1000)
            self.store.record_invocation(request_id, actor, workspace, rpc_id, name, outcome, duration, PROTOCOL_VERSION, trace)
            if self.telemetry:
                self.telemetry.record_tool(name, outcome, duration)

    async def catalogue(self, actor: str, workspace: str, trace: str) -> list[dict]:
        self.store.guard(actor, workspace)
        async with self.connect(actor, workspace, trace) as client:
            tools = (await client.list_tools()).tools
            resources = (await client.list_resource_templates()).resource_templates
            prompts = (await client.list_prompts()).prompts
            found = [{"name": item.name, "kind": "tool", "description": item.description or "",
                      "input_schema": item.input_schema, "uri": None} for item in tools]
            found += [{"name": item.name, "kind": "resource", "description": item.description or "",
                       "input_schema": {}, "uri": str(item.uri_template)} for item in resources]
            found += [{"name": item.name, "kind": "prompt", "description": item.description or "",
                       "input_schema": {arg.name: "string" for arg in item.arguments or []}, "uri": None} for item in prompts]
            enabled = self.store.capabilities(workspace)
            output = []
            for item in found:
                if item["name"] not in CAPABILITY_NAMES:
                    raise AppError("provider_contract", "Claims server advertised an unregistered capability.", 502)
                if enabled.get(item["name"], False):
                    output.append({**item, "id": item["name"], "side_effect": item["name"] in SIDE_EFFECT_CAPABILITIES,
                                   "owner": "Claims operations team", "protocol_version": client.protocol_version})
            if {item["name"] for item in found} != set(CAPABILITY_NAMES):
                raise AppError("provider_contract", "Claims discovery differs from the approved capability catalogue.", 502)
            return output

    async def read_resource(self, actor: str, workspace: str, claim_id: str, trace: str) -> dict:
        self.store.guard(actor, workspace, "claim_record")
        uri = f"claims://{workspace}/claims/{claim_id}"
        async with self.connect(actor, workspace, trace) as client:
            result = await client.read_resource(uri)
            if len(result.contents) != 1 or not hasattr(result.contents[0], "text"):
                raise AppError("provider_contract", "Claim resource has an invalid representation.", 502)
            try:
                value = json.loads(result.contents[0].text)
            except json.JSONDecodeError as error:
                raise AppError("provider_contract", "Claim resource returned invalid JSON.", 502) from error
            if value.get("claim", {}).get("workspace_id") != workspace or value.get("claim", {}).get("claim_id") != claim_id:
                raise AppError("provider_contract", "Claim resource scope did not match the request.", 502)
            return value

    async def create_claim_draft(self, actor: str, workspace: str, request_id: str,
                                 approval_id: str, trace: str) -> dict:
        async with self.connect(actor, workspace, trace) as client:
            return await self.invoke(client, actor, workspace, request_id, "create_claim_draft",
                                     {"approval_id": approval_id}, trace)
