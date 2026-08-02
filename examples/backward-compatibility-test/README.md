# Backward Compatibility Test

This directory contains test implementations that verify the progressive discovery implementation is completely backward compatible with existing MCP servers and clients.

## What This Tests

This test ensures that:

- **Existing MCP servers work unchanged** - A traditional server without any discovery code
- **Existing MCP clients work unchanged** - A traditional client using standard patterns
- **No breaking changes** - The discovery feature is entirely opt-in
- **is_discovery_enabled defaults to False** - Discovery is disabled by default
- **All traditional tool calls work** - Normal tool listing and execution

## Files

- `standard_server.py` - Traditional MCP server (NO progressive discovery)
- `standard_client.py` - Traditional MCP client that tests the server
- `README.md` - This file

## Running the Test

Terminal 1 - Start the server:
```bash
cd examples/backward-compatibility-test
uv run standard_server.py
```

Terminal 2 - Run the client test:
```bash
cd examples/backward-compatibility-test
uv run standard_client.py
```

## Expected Output

The client will:
1. Connect to the server
2. List all 6 tools (add, subtract, multiply, divide, get_time, get_greeting)
3. Call each tool with test arguments
4. Verify results are correct
5. Print "BACKWARD COMPATIBILITY TEST PASSED"

## Key Verification Points

The test verifies:

- **No gateway tools present** - Tools are listed directly, not via gateway tools
- **Direct tool access** - All tools available immediately on connection
- **Tool execution** - All tools can be called and return correct results
- **is_discovery_enabled = False** - Server confirms discovery is disabled

## What This Proves

If this test passes, it proves that:

- The progressive discovery implementation is non-breaking
- Existing MCP servers will continue to work as-is
- Users can safely upgrade to a version with discovery
- No migration or changes required for existing code
