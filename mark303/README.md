<div align="center">

# ⟦M303⟧ M A R K 3 0 3

### Convert documents into Markdown.

</div>

Mark303 converts PDF, PowerPoint, Word, Excel, HTML, CSV, JSON, XML, and plain text files into Markdown. Single conversions are saved in `Documents/Mark303/<file type>/`; multi-file conversions create a ZIP in `Documents/Mark303/ZIP/`. The Python package and import name are `mark303`.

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
