"""MCP over SDK memory streams in the app, or stdio for independent clients."""

import os
from contextvars import ContextVar
from datetime import date
from typing import Annotated
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field
from .domain import Policy, Preference, Topic, Workflow, Strict, TODAY
from .evidence import Reads
from .storage import connect, authenticate


class ReadOnlyMCP(FastMCP):
    async def list_tools(self):
        items = await super().list_tools()
        for item in items:
            item.inputSchema["additionalProperties"] = False
        return items

    async def call_tool(self, name, arguments):
        permitted = next(
            (
                t.inputSchema["properties"]
                for t in await self.list_tools()
                if t.name == name
            ),
            {},
        )
        if not permitted or set(arguments) - set(permitted):
            raise ValueError("Unknown tool or parameter")
        return await super().call_tool(name, arguments)


server = ReadOnlyMCP("Recall evidence", log_level="WARNING")
context: ContextVar[Reads] = ContextVar("authorized_reads")
read_only = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, openWorldHint=False
)


class Documents(Strict):
    records: list[Policy] = Field(max_length=40)


class Memory(Strict):
    preference: Preference | None


@server.tool(annotations=read_only)
def search_evidence(
    topic: Topic,
    query: Annotated[str, Field(min_length=1, max_length=150)],
    limit: Annotated[int, Field(ge=1, le=8)] = 3,
) -> Documents:
    """Rank authorized published documents by lexical and concept similarity."""
    return Documents(records=context.get().search(topic, query, limit))


@server.tool(annotations=read_only)
def read_evidence(
    source: Annotated[str, Field(pattern="^[a-zA-Z0-9_-]{1,64}$")],
) -> Documents:
    """Read one known version by its opaque ID."""
    d = context.get().read(source)
    return Documents(records=[d] if d else [])


@server.tool(annotations=read_only)
def lookup_policy_at_time(
    topic: Topic, dates: Annotated[list[date], Field(min_length=1, max_length=2)]
) -> Documents:
    """Find candidate policies for the requested effective dates."""
    return Documents(records=context.get().lookup(topic, dates))


@server.tool(annotations=read_only)
def get_effective_preference(workflow: Workflow) -> Memory:
    """Get the current user's permitted response style."""
    return Memory(preference=context.get().preference(workflow))


async def invoke(client, name, args):
    result = await client.call_tool(name, args)
    if result.isError:
        raise ValueError("Invalid tool result")
    model = Memory if name == "get_effective_preference" else Documents
    return model.model_validate(result.structuredContent).model_dump(mode="json")


if __name__ == "__main__":
    db = connect()
    context.set(
        Reads(db, authenticate(db, os.environ["MEMORY_KEY"]), date.fromisoformat(TODAY))
    )
    server.run(transport="stdio")
