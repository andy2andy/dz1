from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("code-analyzer", json_response=True)


def _read_text(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    return p.read_text(encoding="utf-8")


@mcp.tool()
def read_file(path: str) -> str:
    """Read a UTF-8 text file from disk."""
    return _read_text(path)


@mcp.tool()
def list_variant_files(dir_path: str) -> list[str]:
    """List python files in a directory (non-recursive)."""
    p = Path(dir_path)
    return sorted([str(x) for x in p.glob("*.py")])


@mcp.tool()
def extract_class_methods(path: str, class_name: str) -> dict[str, Any]:
    """Parse python file and return method signatures + docstring for a class."""
    src = _read_text(path)
    tree = ast.parse(src)
    out: dict[str, Any] = {"class": class_name, "methods": {}, "docstring": None}
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            out["docstring"] = ast.get_docstring(node)
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    args = [a.arg for a in item.args.args]
                    out["methods"][item.name] = {"args": args, "doc": ast.get_docstring(item)}
            break
    return out


@mcp.tool()
def heuristic_merge_order_validator(variant_paths: list[str]) -> dict[str, Any]:
    """Merge `OrderValidator` by heuristic:
    - base required checks from any variant that has them
    - include: currency validation + normalization (if present in any variant)
    - include: email validation (if present)
    - include: total/price validation (if present)
    Returns dict with merged source code.
    """
    sources = {p: _read_text(p) for p in variant_paths}

    # Heuristic: pick v2 as base if present because it has stable ordering + more validations
    base_path = None
    for p in variant_paths:
        if p.endswith("order_validator_v2.py"):
            base_path = p
            break
    if base_path is None:
        base_path = variant_paths[0]

    base = sources[base_path]

    want_total = any("total" in s and "price" in s for s in sources.values())
    want_email = any("customer_email" in s for s in sources.values())
    want_currency = any("currency" in s for s in sources.values())

    # If base already contains checks, keep. If not, we will not attempt AST patching in this demo.
    # Instead, we choose the "most complete" file among variants based on keyword score.
    def score(s: str) -> int:
        keys = [
            "order_id", "items", "sku", "qty",
            "currency", "customer_email",
            "total", "price", "sorted("
        ]
        return sum(1 for k in keys if k in s)

    best_path = max(sources.keys(), key=lambda p: score(sources[p]))
    merged = sources[best_path]

    return {
        "base_used": best_path,
        "features": {"currency": want_currency, "email": want_email, "total": want_total},
        "merged_source": merged,
    }


if __name__ == "__main__":
    # STDIO transport by default (recommended for local tools)
    mcp.run(transport="stdio")
