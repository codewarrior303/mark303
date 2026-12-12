from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .converter import Mark303

mcp = FastMCP("mark303")


@mcp.tool()
def convert_to_markdown(file_path: str) -> str:
    """Convert a local document, image, or audio file into clean Markdown (with offline OCR & speech-to-text)."""
    return Mark303().convert(file_path).text_content


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
