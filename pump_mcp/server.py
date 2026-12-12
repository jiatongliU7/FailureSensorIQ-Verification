"""Official MCP Python SDK server, using stdio transport only."""
import asyncio
import json

from .offline_guard import install


async def serve():
    # Import after the runtime guard, so import-time side effects are covered too.
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp import types
    from .lookup import Archive

    archive = Archive()
    server = Server("pump-v1-10-lookup", version="0.6.0")

    @server.list_tools()
    async def list_tools():
        return [types.Tool(**tool) for tool in archive.tools]

    @server.call_tool()
    async def call_tool(name, arguments):
        try:
            payload = archive.call(name, arguments)
        except (ValueError, TypeError) as exc:
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=str(exc))], isError=True
            )
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")))],
            structuredContent=payload,
            isError=False,
        )

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main():
    install()
    asyncio.run(serve())


if __name__ == "__main__":
    main()
