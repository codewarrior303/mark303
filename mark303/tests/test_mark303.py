from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mark303.src.converter import Mark303
from mark303.src.mcp_server import convert_to_markdown


class TestMark303(unittest.TestCase):
    def test_convert_plain_text_and_mcp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "notes.txt"
            sample.write_text("Hello Mark303\nLine 2", encoding="utf-8")

            res = Mark303().convert(sample)
            self.assertIn("Hello Mark303", res.text_content)

            mcp_out = convert_to_markdown(str(sample))
            self.assertEqual(mcp_out, res.text_content)

    def test_convert_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "data.json"
            sample.write_text('{"project": "mark303", "ok": true}', encoding="utf-8")

            res = Mark303().convert(sample)
            self.assertIn("mark303", res.text_content)


if __name__ == "__main__":
    unittest.main()
