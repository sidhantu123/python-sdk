"""Standard MCP Client (No Progressive Discovery) - Backward Compatibility Test

This client demonstrates that standard MCP client code works unchanged
with the progressive discovery implementation in place.

To run:
    # Terminal 1
    uv run standard_server.py

    # Terminal 2
    uv run standard_client.py
"""

import asyncio
import json
import logging
import sys
from typing import Any

from mcp.client.session_group import ClientSessionGroup, StdioServerParameters
from mcp.types import TextContent

logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


class StandardMCPClient:
    """Standard MCP client using traditional approach (no discovery features)."""

    def __init__(self):
        self.session_group = ClientSessionGroup()
        self.tools = {}

    async def connect(self, params: StdioServerParameters) -> None:
        """Connect to an MCP server."""
        logger.info("Connecting to server...")
        try:
            await self.session_group.__aenter__()
            await self.session_group.connect_to_server(params)
            logger.info("Connected successfully")
        except Exception as e:
            logger.error("Failed to connect: %s", e)
            raise

    async def list_tools(self) -> None:
        """List all available tools."""
        logger.info("Listing tools...")
        tools = self.session_group.tools
        self.tools = tools

        logger.info("Tools available:")
        for name, tool in tools.items():
            desc = tool.description or "No description"
            logger.info("  - %s: %s", name, desc)

        logger.info("Total tools: %d", len(tools))

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        """Call a tool and return the result."""
        logger.info("Calling tool: %s with args: %s", name, json.dumps(arguments))

        try:
            result = await self.session_group.call_tool(name, arguments)
            if result.content and len(result.content) > 0:
                content = result.content[0]
                if isinstance(content, TextContent):
                    return content.text
            return str(result)
        except Exception as e:
            logger.error("Tool call failed: %s", e)
            raise

    async def close(self) -> None:
        """Close the connection."""
        await self.session_group.__aexit__(None, None, None)
        logger.info("Connection closed")


async def main():
    """Run standard client test."""
    logger.info("=" * 80)
    logger.info("BACKWARD COMPATIBILITY TEST - STANDARD MCP CLIENT")
    logger.info("=" * 80)

    client = StandardMCPClient()

    try:
        # Connect to server (relative path from this directory)
        await client.connect(
            StdioServerParameters(
                command="uv",
                args=["run", "standard_server.py"],
            )
        )

        # List tools (traditional approach - no discovery)
        await client.list_tools()

        # Verify discovery is NOT being used
        logger.info("\nVerifying backward compatibility:")
        logger.info("- Tools listed: %d", len(client.tools))
        logger.info("- No gateway tools present: %s", "get_" not in " ".join(client.tools.keys()))
        logger.info("- All tools directly available: %s", "add" in client.tools)

        # Test tool calls
        logger.info("\nTesting tool calls:")

        # Test add
        result = await client.call_tool("add", {"a": 10, "b": 5})
        logger.info("add(10, 5) = %s", result)
        assert "15" in result, "Add result incorrect"

        # Test subtract
        result = await client.call_tool("subtract", {"a": 10, "b": 3})
        logger.info("subtract(10, 3) = %s", result)
        assert "7" in result, "Subtract result incorrect"

        # Test multiply
        result = await client.call_tool("multiply", {"a": 4, "b": 5})
        logger.info("multiply(4, 5) = %s", result)
        assert "20" in result, "Multiply result incorrect"

        # Test divide
        result = await client.call_tool("divide", {"a": 20, "b": 4})
        logger.info("divide(20, 4) = %s", result)
        assert "5" in result, "Divide result incorrect"

        # Test get_time
        result = await client.call_tool("get_time", {})
        logger.info("get_time() = %s", result)
        assert "T" in result, "Time result incorrect"

        # Test get_greeting
        result = await client.call_tool("get_greeting", {"name": "World"})
        logger.info("get_greeting('World') = %s", result)
        assert "World" in result, "Greeting result incorrect"

        logger.info("\n" + "=" * 80)
        logger.info("BACKWARD COMPATIBILITY TEST PASSED")
        logger.info("=" * 80)
        logger.info("Traditional MCP server and client work unchanged with discovery code in place")

    except Exception as e:
        logger.error("Test failed: %s", e)
        import traceback

        traceback.print_exc()
        sys.exit(1)
    finally:
        await client.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Test interrupted")
        sys.exit(0)
