from typing import TypedDict

from langchain.tools import tool
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import JsonValue, ValidationError

from .domain import PROTOCOL_VERSION, triage
from .mcp_adapter import MCPAdapter
from .models import AppError, Triage


class ClaimsState(TypedDict):
    evidence: dict[str, dict[str, JsonValue]]
    steps: list[str]
    result: dict[str, JsonValue]


class ClaimsIntakeAgent:
    """Fixed, evidence-first LangGraph host; no coverage decision or claim submission."""

    def __init__(self, adapter: MCPAdapter):
        self.adapter = adapter

    async def run(self, actor: str, workspace: str, claim_type: str, request_id: str,
                  question: str, trace: str) -> Triage:
        async with self.adapter.connect(actor, workspace, trace) as client:
            await client.get_prompt("guided_claim_intake", {"claim_type": claim_type})

            @tool
            async def claims_read_tool(name: str, arguments: dict[str, JsonValue]) -> dict[str, JsonValue]:
                """Invoke a registered read-only claims capability through the scoped MCP session."""
                if name not in {"policy_lookup", "evidence_checklist", "claim_status"}:
                    raise AppError("permission_denied", "The triage graph cannot invoke claim-write tools.", 403)
                return await self.adapter.invoke(client, actor, workspace, request_id, name, arguments, trace)

            stages = [("policy_context", "policy_lookup"), ("evidence_context", "evidence_checklist"),
                      ("claim_context", "claim_status")]
            graph = StateGraph(ClaimsState)
            previous = START
            for stage, method in stages:
                async def read_stage(state, current=stage, capability=method):
                    response = await claims_read_tool.ainvoke({"name": capability, "arguments": {"claim_type": claim_type}})
                    return {"evidence": {**state["evidence"], capability: response}, "steps": [*state["steps"], current]}
                graph.add_node(stage, read_stage)
                graph.add_edge(previous, stage)
                previous = stage

            def compose(state):
                evidence = state["evidence"]
                documents = [Document(page_content=str(value), metadata={"source": value.get("source", {})}) for value in evidence.values()]
                prompt = ChatPromptTemplate.from_messages([
                    ("system", "Use synthetic policy and claim data only. Do not decide coverage, liability or payment."),
                    ("human", "Prepare a correlated intake triage summary for claim type {claim_type}. Note: {question}"),
                ])
                formatted = prompt.invoke({"claim_type": claim_type, "question": question})
                if len(formatted.to_messages()) != 2 or len(documents) != 3:
                    raise AppError("provider_contract", "Claim intake evidence context is incomplete.", 502)
                summary = triage(claim_type, workspace)
                sources = []
                for value in evidence.values():
                    source = value.get("source")
                    if isinstance(source, dict) and source not in sources:
                        sources.append(source)
                result = {**summary, "sources": sources, "rpc_request_id": request_id,
                          "rpc_version": "2.0", "workflow_steps": [*state["steps"], "compose_intake"],
                          "limitations": "Synthetic claims only. Triage is not a coverage, fraud, liability or payment decision; no claim has been submitted."}
                try:
                    validated = Triage.model_validate(result)
                except ValidationError as error:
                    raise AppError("provider_contract", "Claims evidence did not match the triage response contract.", 502) from error
                return {"result": validated.model_dump(mode="json")}

            graph.add_node("compose_intake", compose)
            graph.add_edge(previous, "compose_intake")
            graph.add_edge("compose_intake", END)
            with tracing_context(enabled=False):
                result = await graph.compile().ainvoke({"evidence": {}, "steps": [], "result": {}}, config={"recursion_limit": 8})
            return Triage.model_validate(result["result"])
