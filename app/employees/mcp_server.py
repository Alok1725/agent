"""MCP server with a few narrow, read-only tools about employees."""

from mcp.server.mcpserver import MCPServer

from app.employees.access import Identity


def build_server(who: Identity, database_url: str) -> MCPServer:
    return MCPServer("hr-helpdesk-employees")
