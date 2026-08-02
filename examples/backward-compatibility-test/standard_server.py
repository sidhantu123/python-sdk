"""Standard MCP Server (No Progressive Discovery) - Backward Compatibility Test

This server demonstrates that existing MCP servers work unchanged
with the progressive discovery implementation in place.

To run:
    uv run standard_server.py
"""

import asyncio
import logging
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import ContentBlock, TextContent, Tool

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# ============================================================================
# TOOL IMPLEMENTATIONS
# ============================================================================


async def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b


async def subtract(a: float, b: float) -> float:
    """Subtract two numbers."""
    return a - b


async def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b


async def divide(a: float, b: float) -> float:
    """Divide two numbers."""
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b


async def get_time() -> str:
    """Get current time."""
    from datetime import datetime

    return datetime.now().isoformat()


async def get_greeting(name: str) -> str:
    """Get a greeting for someone."""
    return f"Hello, {name}!"


# ============================================================================
# SERVER SETUP (TRADITIONAL APPROACH - NO DISCOVERY)
# ============================================================================


def create_server() -> Server:
    """Create a traditional MCP server without progressive discovery.

    This demonstrates that is_discovery_enabled defaults to False
    and the server works exactly like any standard MCP server.
    """
    server = Server(
        name="backward-compatibility-test-server",
        version="1.0.0",
        instructions="Traditional MCP server with no discovery enabled.",
    )

    # Verify discovery is disabled by default
    assert not server.is_discovery_enabled, "Discovery should be disabled by default"
    logger.info("Server created with is_discovery_enabled = %s", server.is_discovery_enabled)

    # Register tools the traditional way
    @server.list_tools()
    async def list_tools() -> list[Tool]:
        """List all available tools."""
        return [
            Tool(
                name="add",
                description="Add two numbers",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "a": {"type": "number", "description": "First number"},
                        "b": {"type": "number", "description": "Second number"},
                    },
                    "required": ["a", "b"],
                },
            ),
            Tool(
                name="subtract",
                description="Subtract two numbers",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "a": {"type": "number", "description": "First number"},
                        "b": {"type": "number", "description": "Second number"},
                    },
                    "required": ["a", "b"],
                },
            ),
            Tool(
                name="multiply",
                description="Multiply two numbers",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "a": {"type": "number", "description": "First number"},
                        "b": {"type": "number", "description": "Second number"},
                    },
                    "required": ["a", "b"],
                },
            ),
            Tool(
                name="divide",
                description="Divide two numbers",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "a": {"type": "number", "description": "Numerator"},
                        "b": {"type": "number", "description": "Denominator"},
                    },
                    "required": ["a", "b"],
                },
            ),
            Tool(
                name="get_time",
                description="Get current time",
                inputSchema={"type": "object", "properties": {}, "required": []},
            ),
            Tool(
                name="get_greeting",
                description="Get a greeting",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Name to greet"},
                    },
                    "required": ["name"],
                },
            ),
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any]) -> list[ContentBlock]:
        """Execute a tool."""
        logger.info("Tool called: %s with args: %s", name, arguments)

        if name == "add":
            result = await add(arguments["a"], arguments["b"])
            return [TextContent(type="text", text=f"{arguments['a']} + {arguments['b']} = {result}")]

        elif name == "subtract":
            result = await subtract(arguments["a"], arguments["b"])
            return [TextContent(type="text", text=f"{arguments['a']} - {arguments['b']} = {result}")]

        elif name == "multiply":
            result = await multiply(arguments["a"], arguments["b"])
            return [TextContent(type="text", text=f"{arguments['a']} * {arguments['b']} = {result}")]

        elif name == "divide":
            try:
                result = await divide(arguments["a"], arguments["b"])
                return [TextContent(type="text", text=f"{arguments['a']} / {arguments['b']} = {result}")]
            except ValueError as e:
                return [TextContent(type="text", text=f"Error: {str(e)}")]

        elif name == "get_time":
            result = await get_time()
            return [TextContent(type="text", text=f"Current time: {result}")]

        elif name == "get_greeting":
            result = await get_greeting(arguments["name"])
            return [TextContent(type="text", text=result)]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    return server


async def main():
    """Run the server."""
    logger.info("Starting traditional MCP server (no discovery)...")

    server = create_server()

    try:
        async with stdio_server() as streams:
            await server.run(
                streams[0],
                streams[1],
                server.create_initialization_options(),
            )
    except Exception:
        logger.exception("Server error")
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server interrupted")
        sys.exit(0)
