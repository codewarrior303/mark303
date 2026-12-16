from __future__ import annotations

import os
import sys

from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from mcp.types import ToolAnnotations

from .converter import Mark303

mcp = MCPServer("mark303")
_REMOTE_MODE = False
_MEDIA_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif",
    ".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm",
}


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )
)
def convert_to_markdown(file_path: str) -> str:
    """Convert a local document, image, or audio file into clean Markdown (with offline OCR & speech-to-text)."""
    if _REMOTE_MODE and Path(file_path).suffix.lower() in _MEDIA_EXTS:
        raise ValueError("Remote connector only supports document files (PDF, Word, Excel, PowerPoint, HTML, CSV, JSON, XML, TXT).")
    return Mark303().convert(file_path).text_content


def main() -> None:
    global _REMOTE_MODE
    if "--http" in sys.argv:
        _REMOTE_MODE = True
        port = int(os.environ.get("PORT", "8000"))
        mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
