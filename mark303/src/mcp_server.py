from __future__ import annotations

import os
import sys

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from .converter import Mark303

mcp = MCPServer("mark303")


@mcp.tool()
def convert_to_markdown(file_path: str) -> str:
    """Convert a local document, image, or audio file into clean Markdown (with offline OCR & speech-to-text)."""
    return Mark303().convert(file_path).text_content


def main() -> None:
    if "--http" in sys.argv:
        port = int(os.environ.get("PORT", "8000"))
        mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
