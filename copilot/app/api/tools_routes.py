"""Debug endpoints: see the tools and run one by hand, without any LLM.

They exist only when COPILOT_DEBUG=true; otherwise they answer 404 as if they were not there. They are for
development: running a tool directly shows exactly what the model will be given in Phase 3.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Request

from app.tools.registry import ToolRegistry

tools_router = APIRouter(prefix="/v1/tools")


def _registry(request: Request) -> ToolRegistry:
    if not request.app.state.settings.debug:
        raise HTTPException(status_code=404, detail="Not Found")
    registry = request.app.state.tools
    if registry is None:
        raise HTTPException(status_code=503, detail="tools are not configured: set COPILOT_RO_PASSWORD")
    return registry


@tools_router.get("")
async def list_tools(request: Request) -> list[dict[str, Any]]:
    return _registry(request).specs()


@tools_router.post("/{name}/invoke")
async def invoke_tool(name: str, request: Request,
                      args: Annotated[dict[str, Any] | None, Body()] = None) -> dict[str, Any]:
    # Errors come back as {"error": ..., "retryable": ...} with HTTP 200: they are results, like the model sees them.
    return await _registry(request).invoke(name, args)
