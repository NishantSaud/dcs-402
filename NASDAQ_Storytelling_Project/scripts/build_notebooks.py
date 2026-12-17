"""Regenerate and execute the analysis notebooks from their plain-Python sources.

Sources live in notebooks/py/*.py in "percent" format: ``# %%`` starts a code
cell and ``# %% [markdown]`` starts a markdown cell. Editing the .py file and
re-running this script keeps notebooks reviewable as plain text and fully
reproducible.

Run from the project root:
    .venv/bin/python scripts/build_notebooks.py            # all notebooks
    .venv/bin/python scripts/build_notebooks.py 03         # only those whose name starts with 03
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR, NB_DIR = ROOT / "notebooks" / "py", ROOT / "notebooks"


def py_to_notebook(src: Path) -> nbformat.NotebookNode:
    cells, kind, buf = [], None, []

    def flush():
        text = "\n".join(buf).strip("\n")
        if kind is None or not text:
            return
        if kind == "md":
            lines = [l[2:] if l.startswith("# ") else (l[1:] if l.startswith("#") else l) for l in text.split("\n")]
            cells.append(nbformat.v4.new_markdown_cell("\n".join(lines)))
        else:
            cells.append(nbformat.v4.new_code_cell(text))

    for line in src.read_text().split("\n"):
        if line.startswith("# %%"):
            flush()
            buf, kind = [], ("md" if "[markdown]" in line else "code")
            continue
        buf.append(line)
    flush()
    return nbformat.v4.new_notebook(cells=cells, metadata={
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"}})


def main(prefix: str = "") -> int:
    failed = 0
    for src in sorted(SRC_DIR.glob(f"{prefix}*.py")):
        nb = py_to_notebook(src)
        try:
            ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(NB_DIR)}})
            status = "ok"
        except Exception as exc:  # keep going so every notebook is attempted
            failed += 1
            status = f"FAILED: {type(exc).__name__}"
        out = NB_DIR / f"{src.stem}.ipynb"
        nbformat.write(nb, out)
        print(f"{out.relative_to(ROOT)}: {len(nb.cells)} cells, {status}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
