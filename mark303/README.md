<div align="center">

# ⟦M303⟧ M A R K 3 0 3

### Convert documents into Markdown.

</div>

Mark303 converts PDF, PowerPoint, Word, Excel, HTML, CSV, JSON, XML, and plain text files into Markdown. Single conversions are saved directly in `Documents/Mark303/<file type>/`; multi-file conversions create `Mark303 - YYYY-MM-DD.zip` in `Documents/Mark303/ZIP/`, with all selected Markdown files directly inside one dated folder when extracted. The Python package and import name are `mark303`.

From the repository root, install with:

```bash
python -m pip install -e mark303
```

Convert a file to a Markdown file in the matching type folder:

```bash
m303 input.pdf
```

Or use the Python API:

```python
from mark303.init import Mark303

result = Mark303().convert("input.pdf")
print(result.text_content)
```
