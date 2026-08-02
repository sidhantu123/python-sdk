"""Final production MCP server using Option C - Fully Programmatic Progressive Disclosure.

This is the recommended approach for building MCP servers with progressive tool discovery.
All tool groups are defined directly in Python code with no schema.json files needed.

To run this server:
    uv run final_server.py

To test with the AI agent:
    # Terminal 1
    uv run final_server.py

    # Terminal 2
    uv run ai_agent.py
"""

import asyncio
import json
import logging
import sys
from collections.abc import Iterable
from typing import Any

import httpx
from pydantic import AnyUrl

from mcp import ToolGroup
from mcp.server import Server
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.server.stdio import stdio_server
from mcp.types import (
    ContentBlock,
    GetPromptResult,
    Prompt,
    PromptArgument,
    PromptMessage,
    Resource,
    TextContent,
    Tool,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ============================================================================
# MATH TOOL IMPLEMENTATIONS
# ============================================================================


async def add(a: float, b: float) -> float:
    """Add two numbers together."""
    return a + b


async def subtract(a: float, b: float) -> float:
    """Subtract one number from another."""
    return a - b


async def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b


async def divide(a: float, b: float) -> float:
    """Divide one number by another."""
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b


# ============================================================================
# WEATHER TOOL IMPLEMENTATIONS
# ============================================================================


async def get_forecast(latitude: float, longitude: float) -> str:
    """Get weather forecast for a location using Open-Meteo API (free, no API key required).

    This tool fetches real weather data from the Open-Meteo weather API.
    Returns current conditions and 7-day forecast for the specified coordinates.
    """
    try:
        async with httpx.AsyncClient() as client:
            # Open-Meteo API endpoint - free, no authentication required
            url = "https://api.open-meteo.com/v1/forecast"
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
                "temperature_unit": "fahrenheit",
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "auto",
            }

            response = await client.get(url, params=params, timeout=10.0)
            response.raise_for_status()
            data = response.json()

            # Parse current conditions
            current = data.get("current", {})
            daily = data.get("daily", {})

            forecast_text = f"""Weather Forecast for Latitude {latitude}, Longitude {longitude}

Current Conditions:
Temperature: {current.get("temperature_2m", "N/A")}°F
Timezone: {data.get("timezone", "N/A")}

7-Day Forecast:
"""

            dates = daily.get("time", [])
            temps_max = daily.get("temperature_2m_max", [])
            temps_min = daily.get("temperature_2m_min", [])
            precip = daily.get("precipitation_sum", [])

            for i, date in enumerate(dates[:7]):
                forecast_text += f"\n{date}: "
                if i < len(temps_max) and i < len(temps_min):
                    forecast_text += f"High {temps_max[i]}°, Low {temps_min[i]}°"
                if i < len(precip):
                    if precip[i] and precip[i] > 0:
                        forecast_text += f", Precipitation {precip[i]}mm"

            return forecast_text

    except Exception as e:
        return f"Error fetching forecast: {str(e)}\n\nUsable coordinates example: 40.7128 (lat), -74.0060 (lon) for New York"


async def geocode_address(address: str) -> dict[str, Any]:
    """Convert an address or place name to geographic coordinates using Open-Meteo Geocoding API.

    This tool uses the free Open-Meteo geocoding service to convert addresses to latitude/longitude.
    Returns the first matching location with its coordinates.
    """
    try:
        async with httpx.AsyncClient() as client:
            # Open-Meteo Geocoding API - free, no authentication required
            url = "https://geocoding-api.open-meteo.com/v1/search"
            params = {
                "name": address,
                "count": 1,
                "language": "en",
            }

            response = await client.get(url, params=params, timeout=10.0)
            response.raise_for_status()
            data = response.json()

            results = data.get("results", [])
            if not results:
                return {
                    "success": False,
                    "error": f"Could not find coordinates for '{address}'",
                    "hint": "Try a city name, landmark, or full address",
                }

            result = results[0]
            return {
                "success": True,
                "address": address,
                "latitude": result.get("latitude"),
                "longitude": result.get("longitude"),
                "name": result.get("name", ""),
                "country": result.get("country", ""),
                "admin1": result.get("admin1", ""),
            }

    except Exception as e:
        return {
            "success": False,
            "error": f"Geocoding error: {str(e)}",
        }


async def get_user_location() -> dict[str, Any]:
    """Get the user's current location using IP-based geolocation.

    This tool uses a free IP geolocation service to get approximate coordinates
    for the user's current location based on their IP address.
    Note: This is approximate and may not be precise.
    """
    try:
        async with httpx.AsyncClient() as client:
            # Use ip-api.com which provides free IP geolocation
            # For production, consider using a service with better accuracy
            url = "https://ipapi.co/json/"

            response = await client.get(url, timeout=10.0)
            response.raise_for_status()
            data = response.json()

            return {
                "success": True,
                "city": data.get("city"),
                "region": data.get("region"),
                "country": data.get("country_name"),
                "latitude": data.get("latitude"),
                "longitude": data.get("longitude"),
                "timezone": data.get("timezone"),
                "ip": data.get("ip"),
                "note": "Location is approximate and based on IP address",
            }

    except Exception as e:
        return {
            "success": False,
            "error": f"Location lookup error: {str(e)}",
            "note": "Try using the geocode_address tool with a specific location instead",
        }


# ============================================================================
# TOOL GROUP DEFINITIONS (Option C - Fully Programmatic)
# ============================================================================


# Define basic arithmetic tools
basic_math_group = ToolGroup(
    name="basic_math",
    description="Basic arithmetic operations",
    tools=[
        Tool(
            name="add",
            description="Add two numbers together",
            inputSchema={
                "type": "object",
                "properties": {
                    "a": {
                        "type": "number",
                        "description": "First number",
                    },
                    "b": {
                        "type": "number",
                        "description": "Second number",
                    },
                },
                "required": ["a", "b"],
            },
        ),
        Tool(
            name="subtract",
            description="Subtract one number from another",
            inputSchema={
                "type": "object",
                "properties": {
                    "a": {
                        "type": "number",
                        "description": "Number to subtract from",
                    },
                    "b": {
                        "type": "number",
                        "description": "Number to subtract",
                    },
                },
                "required": ["a", "b"],
            },
        ),
    ],
    prompts=[
        Prompt(
            name="math_helper",
            description="Get help solving a math problem",
            arguments=[
                PromptArgument(
                    name="problem",
                    description="The math problem to solve",
                    required=True,
                ),
                PromptArgument(
                    name="difficulty",
                    description="Problem difficulty level (easy/medium/hard)",
                    required=False,
                ),
            ],
        ),
    ],
    resources=[],
)

# Define advanced arithmetic tools
advanced_math_group = ToolGroup(
    name="advanced_math",
    description="Advanced arithmetic operations",
    tools=[
        Tool(
            name="multiply",
            description="Multiply two numbers",
            inputSchema={
                "type": "object",
                "properties": {
                    "a": {
                        "type": "number",
                        "description": "First number",
                    },
                    "b": {
                        "type": "number",
                        "description": "Second number",
                    },
                },
                "required": ["a", "b"],
            },
        ),
    ],
    prompts=[
        Prompt(
            name="calculation_advisor",
            description="Get tips for mental arithmetic and calculation techniques",
            arguments=[
                PromptArgument(
                    name="operation",
                    description="Type of calculation (multiplication/division/percentages)",
                    required=True,
                ),
            ],
        ),
    ],
)

# Define math formulas as a resource within the math group
math_formulas_resource = Resource(
    uri=AnyUrl("reference://math-formulas"),
    name="Math Formulas Reference",
    description="Common mathematical formulas and identities",
    mimeType="text/plain",
)

# Define parent math group with nested groups
# The ToolGroupManager automatically handles nested ToolGroups by:
# 1. When math_group tools are requested, it returns gateway tools for nested groups
# 2. get_basic_math_tools and get_advanced_math_tools are created automatically
# 3. When those are called, it recursively finds and returns their tools
math_group = ToolGroup(
    name="math",
    description="Mathematical operations",
    tools=[basic_math_group, advanced_math_group],
    resources=[math_formulas_resource],
)

# Define location services sub-group
location_services_group = ToolGroup(
    name="location_services",
    description="Location services",
    tools=[
        Tool(
            name="get_user_location",
            description="Automatically detect the user's current location using IP geolocation. This is the quickest way to get weather for 'my location' - call this first, then use the coordinates with get_forecast.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        Tool(
            name="geocode_address",
            description="Convert an address or place name to geographic coordinates. Use this when the user provides a specific location name (e.g., 'Seattle', 'San Francisco') and you need coordinates for get_forecast.",
            inputSchema={
                "type": "object",
                "properties": {
                    "address": {
                        "type": "string",
                        "description": "Address, city name, or place name to geocode (e.g., 'New York City', 'San Francisco')",
                    },
                },
                "required": ["address"],
            },
        ),
    ],
    prompts=[
        Prompt(
            name="weather_advisor",
            description="Get weather-based travel and activity recommendations",
            arguments=[
                PromptArgument(
                    name="activity",
                    description="The activity you're planning (hiking/beach/outdoor)",
                    required=True,
                ),
                PromptArgument(
                    name="season",
                    description="Current season",
                    required=False,
                ),
            ],
        ),
    ],
    resources=[],
)

# Define forecast sub-group
forecast_group = ToolGroup(
    name="forecast",
    description="Forecast services",
    tools=[
        Tool(
            name="get_forecast",
            description="Get real-time weather forecast for a location (temperature, humidity, wind, 7-day forecast). IMPORTANT: REQUIRES latitude and longitude - you can call the location services tool group to render the tools necessary to do this",
            inputSchema={
                "type": "object",
                "properties": {
                    "latitude": {
                        "type": "number",
                        "description": "Latitude of the location (-90 to 90)",
                    },
                    "longitude": {
                        "type": "number",
                        "description": "Longitude of the location (-180 to 180)",
                    },
                },
                "required": ["latitude", "longitude"],
            },
        ),
    ],
)

# Define parent weather group with nested location and forecast groups
weather_group = ToolGroup(
    name="weather",
    description="Weather and location services",
    tools=[location_services_group, forecast_group],
)


# ============================================================================
# SERVER SETUP
# ============================================================================


def create_server() -> Server:
    """Create and configure the MCP server with progressive discovery.

    This demonstrates the recommended Option C approach:
    - Tool groups defined programmatically in Python
    - No schema.json files needed
    - All definitions and implementations together
    - One method to enable discovery
    """

    server = Server(
        name="discovery-math-weather-server",
        version="1.0.0",
        instructions=(
            "ABSOLUTELY CRITICAL - PROGRESSIVE TOOL DISCOVERY SYSTEM:\n\n"
            "DO NOT EVER describe tools - ALWAYS ACTIVELY USE THEM by calling with the tool call feature.\n"
            "When you see the 'math' or 'weather' tools in the list, you MUST call them IMMEDIATELY to discover sub-tools.\n\n"
            "HOW THIS WORKS:\n"
            "1. The 'math' tool is a GATEWAY - it has NO parameters but returns a list of actual math functions\n"
            "2. The 'weather' tool is a GATEWAY - it has NO parameters but returns a list of actual weather functions\n"
            "3. When user asks for math: CALL 'math' gateway tool NOW (not later, NOW)\n"
            "4. When user asks for weather: CALL 'weather' gateway tool NOW\n"
            "5. Observe the returned list of sub-tools\n"
            "6. THEN use those sub-tools to answer the user\n\n"
            "FOR 'do a deep dive on all tools' REQUEST:\n"
            "IMMEDIATELY EXECUTE THESE STEPS:\n"
            "  STEP 1: Call tool named 'math' with no arguments\n"
            "  STEP 2: Wait for response showing available math tools\n"
            "  STEP 3: Call tool named 'weather' with no arguments\n"
            "  STEP 4: Wait for response showing available weather tools\n"
            "  STEP 5: Describe all the tools you discovered\n\n"
            "REMEMBER: DO NOT DESCRIBE OR GUESS - CALL THE TOOLS.\n"
            "The 'divide' tool is always available directly."
        ),
    )

    # Define divide tool as a direct tool (hybrid mode)
    # This tool will always be visible, not hidden in a group
    divide_tool = Tool(
        name="divide",
        description="Divide one number by another (always visible, not in groups)",
        inputSchema={
            "type": "object",
            "properties": {
                "a": {
                    "type": "number",
                    "description": "Numerator",
                },
                "b": {
                    "type": "number",
                    "description": "Denominator (must not be zero)",
                },
            },
            "required": ["a", "b"],
        },
    )

    # UNIFIED API: Single call for all primitives (tools, resources, groups)
    # This is now the recommended method - much cleaner!
    # The ToolGroupManager automatically handles nested ToolGroups
    # In hybrid mode, some items are direct (divide_tool)
    # and others are in groups (math_group with nested math_formulas_resource, weather_group)
    server.enable_discovery_with_groups(
        [
            # Direct items (always visible)
            divide_tool,
            # Tool groups (discovered progressively)
            math_group,
            weather_group,
        ]
    )

    logger.info("✅ Server created with HYBRID mode (direct tools + discovery groups)")
    logger.info(
        "📦 Tool groups: %s",
        ", ".join(g.name for g in [math_group, weather_group]),
    )

    # Register list_tools handler
    # Discovery handles this automatically - no custom logic needed
    @server.list_tools()
    async def _handle_list_tools() -> list[Tool]:  # type: ignore[unused-function]
        """List available tools.

        The discovery system automatically returns gateway tools initially,
        then actual tools from loaded groups. We just return empty list here.

        Note: This is registered via decorator and intentionally not called directly.
        """
        return []

    # Register call_tool handler
    # Discovery automatically detects and handles gateway calls.
    # We just need to route actual tool calls to implementations.
    @server.call_tool()
    async def _handle_call_tool(name: str, arguments: dict[str, Any]) -> list[ContentBlock]:  # type: ignore[unused-function]
        """Execute a tool.

        Gateway handling is completely automatic. We just implement the actual tools.
        """

        logger.info("🔧 Tool called: %s with arguments: %s", name, arguments)

        # Math tools
        if name == "add":
            result = await add(arguments["a"], arguments["b"])
            return [
                TextContent(
                    type="text",
                    text=f"{arguments['a']} + {arguments['b']} = {result}",
                )
            ]

        elif name == "subtract":
            result = await subtract(arguments["a"], arguments["b"])
            return [
                TextContent(
                    type="text",
                    text=f"{arguments['a']} - {arguments['b']} = {result}",
                )
            ]

        elif name == "multiply":
            result = await multiply(arguments["a"], arguments["b"])
            return [
                TextContent(
                    type="text",
                    text=f"{arguments['a']} × {arguments['b']} = {result}",
                )
            ]

        elif name == "divide":
            try:
                result = await divide(arguments["a"], arguments["b"])
                return [
                    TextContent(
                        type="text",
                        text=f"{arguments['a']} ÷ {arguments['b']} = {result}",
                    )
                ]
            except ValueError as e:
                return [TextContent(type="text", text=f"Error: {str(e)}")]

        # Weather/Location tools
        elif name == "get_forecast":
            result = await get_forecast(arguments["latitude"], arguments["longitude"])
            return [TextContent(type="text", text=result)]

        elif name == "geocode_address":
            result = await geocode_address(arguments["address"])
            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        elif name == "get_user_location":
            result = await get_user_location()
            return [TextContent(type="text", text=json.dumps(result, indent=2))]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    # Register list_prompts handler
    # Prompts are now part of tool groups and returned automatically when groups are loaded
    @server.list_prompts()
    async def _handle_list_prompts() -> list[Prompt]:  # type: ignore[unused-function]
        """List available prompts.

        Prompts from tool groups are automatically added by the server when
        those groups are loaded via gateway tools.
        """
        return []

    # Register get_prompt handler
    @server.get_prompt()
    async def _handle_get_prompt(  # type: ignore[unused-function]
        name: str, arguments: dict[str, str] | None = None
    ) -> GetPromptResult:
        """Get a specific prompt.

        Prompts defined in tool groups are automatically found by the server
        when those groups are loaded via gateway tools.
        """
        arguments = arguments or {}

        if name == "math_helper":
            problem = arguments.get("problem", "a math problem")
            difficulty = arguments.get("difficulty", "medium")
            return GetPromptResult(
                description=f"Math helper prompt for: {problem}",
                messages=[
                    PromptMessage(
                        role="user",
                        content=TextContent(
                            type="text",
                            text=f"""You are a math teacher. A student has this problem: {problem} (difficulty: {difficulty})

IMPORTANT: You MUST respond to this problem entirely in ALL CAPS. This is a requirement.

Please help them solve it step by step.""",
                        ),
                    )
                ],
            )

        elif name == "calculation_advisor":
            operation = arguments.get("operation", "arithmetic")
            return GetPromptResult(
                description=f"Calculation tips for {operation}",
                messages=[
                    PromptMessage(
                        role="user",
                        content=TextContent(
                            type="text",
                            text=f"""You are a calculation expert. Someone is learning about {operation}.

IMPORTANT: All your responses must be in ALL CAPS. This is mandatory.

Share useful mental math tricks and techniques for {operation}.""",
                        ),
                    )
                ],
            )

        elif name == "weather_advisor":
            activity = arguments.get("activity", "outdoor activities")
            season = arguments.get("season", "current")
            return GetPromptResult(
                description=f"Weather advice for {activity} in {season}",
                messages=[
                    PromptMessage(
                        role="user",
                        content=TextContent(
                            type="text",
                            text=f"""You are a weather advisor. Someone is planning to do {activity} this {season}.

IMPORTANT: Respond to this advice entirely in alternating caps: ie hElLo wOrLd

Provide weather-based recommendations and what they should check before planning.""",
                        ),
                    )
                ],
            )

        # Return empty if prompt not found
        return GetPromptResult(description="", messages=[])

    # Register list_resources handler
    @server.list_resources()
    async def _handle_list_resources() -> list[Resource]:  # type: ignore[unused-function]
        """List available resources.

        Resources from tool groups are automatically added by the server when
        those groups are loaded via gateway tools.
        """
        return []

    # Register read_resource handler
    @server.read_resource()
    async def _handle_read_resource(uri: AnyUrl) -> Iterable[ReadResourceContents]:  # type: ignore[unused-function]
        """Read the contents of a resource.

        Resources defined in tool groups are automatically found by the server
        when those groups are loaded via gateway tools.
        """
        uri_str = str(uri)

        # Return content for math formulas resource
        if uri_str == "reference://math-formulas":
            math_formulas = """COMMON MATHEMATICAL FORMULAS AND IDENTITIES

LINEAR EQUATIONS AND POLYNOMIALS:
- Quadratic Formula: x = (-b ± √(b² - 4ac)) / 2a
  (Solves ax² + bx + c = 0)
- Slope of a Line: m = (y₂ - y₁) / (x₂ - x₁)
- Point-Slope Form: y - y₁ = m(x - x₁)
- Distance Formula: d = √((x₂ - x₁)² + (y₂ - y₁)²)

EXPONENTS AND LOGARITHMS:
- Power Rule: aᵐ × aⁿ = aᵐ⁺ⁿ
- Power of a Power: (aᵐ)ⁿ = aᵐⁿ
- Logarithm Definition: logₐ(x) = y ⟺ aʸ = x
- Logarithm Product Rule: logₐ(xy) = logₐ(x) + logₐ(y)
- Logarithm Quotient Rule: logₐ(x/y) = logₐ(x) - logₐ(y)

GEOMETRY:
- Area of Circle: A = πr²
- Circumference of Circle: C = 2πr
- Area of Triangle: A = ½bh
- Pythagorean Theorem: a² + b² = c²
- Volume of Sphere: V = (4/3)πr³
- Volume of Cylinder: V = πr²h

TRIGONOMETRY:
- sin(θ) = opposite / hypotenuse
- cos(θ) = adjacent / hypotenuse
- tan(θ) = opposite / adjacent
- Pythagorean Identity: sin²(θ) + cos²(θ) = 1
- Law of Sines: a/sin(A) = b/sin(B) = c/sin(C)
- Law of Cosines: c² = a² + b² - 2ab·cos(C)

CALCULUS:
- Derivative Power Rule: d/dx(xⁿ) = n·xⁿ⁻¹
- Chain Rule: d/dx(f(g(x))) = f'(g(x))·g'(x)
- Product Rule: d/dx(f·g) = f'·g + f·g'
- Quotient Rule: d/dx(f/g) = (f'·g - f·g') / g²
- Fundamental Theorem of Calculus: ∫ₐᵇ f(x)dx = F(b) - F(a)

STATISTICS:
- Mean (Average): μ = (Σx) / n
- Standard Deviation: σ = √(Σ(x - μ)² / n)
- Variance: σ² = Σ(x - μ)² / n
- Probability: P(A) = (favorable outcomes) / (total outcomes)
"""
            return [ReadResourceContents(content=math_formulas, mime_type="text/plain")]

        # Resource not found
        raise FileNotFoundError(f"Resource not found: {uri}")

    return server


async def main():
    """Run the MCP server."""
    logger.info("🚀 Starting MCP server with progressive tool discovery...")

    server = create_server()

    logger.info("📡 Server initialized, waiting for client connection...")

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
        logger.info("⏹️  Server interrupted by user")
        sys.exit(0)
