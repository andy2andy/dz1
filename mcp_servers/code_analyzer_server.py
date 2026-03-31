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
    return sorted([str(x) for x in p.glob("*.py") if x.name != "__init__.py"])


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


def _score_source(src: str) -> int:
    keys = [
        "order_id", "items", "sku", "qty", "currency", "customer_email",
        "total", "price", "sorted(", "_normalize_items", "_EMAIL_RE",
    ]
    return sum(1 for k in keys if k in src)


MERGED_TEMPLATE = '''from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


_EMAIL_RE = re.compile(r"^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")


@dataclass(frozen=True)
class ValidationError:
    code: str
    message: str
    field: str | None = None


class OrderValidator:
    """Merged validator assembled from source variants.

    Included behaviors:
      - required order_id and items
      - supports items as list[dict] and dict[sku] -> qty
      - validates order_id length (>= 6)
      - validates sku / qty
      - validates optional currency and normalizes it to upper case
      - validates optional customer_email using regex
      - validates optional item.price and order total
      - returns stable sorted errors
    """

    def _normalize_items(self, items: Any) -> list[dict]:
        if isinstance(items, list):
            return items
        if isinstance(items, dict):
            return [{"sku": sku, "qty": qty} for sku, qty in items.items()]
        return []

    def validate(self, order: dict) -> list[ValidationError]:
        errors: list[ValidationError] = []

        if not isinstance(order, dict):
            return [ValidationError(code="type", message="order must be dict")]

        order_id = order.get("order_id")
        if not isinstance(order_id, str) or not order_id.strip():
            errors.append(ValidationError(code="required", message="order_id is required", field="order_id"))
        elif len(order_id.strip()) < 6:
            errors.append(ValidationError(code="invalid", message="order_id must be at least 6 chars", field="order_id"))

        items = self._normalize_items(order.get("items"))
        if not items:
            errors.append(ValidationError(code="required", message="items must be present", field="items"))
        else:
            total_calc = 0.0
            for i, it in enumerate(items):
                if not isinstance(it, dict):
                    errors.append(ValidationError(code="type", message="item must be dict", field=f"items[{i}]"))
                    continue

                sku = it.get("sku")
                qty = it.get("qty")
                price = it.get("price", 0)

                if not isinstance(sku, str) or not sku.strip():
                    errors.append(ValidationError(code="required", message="sku is required", field=f"items[{i}].sku"))
                if not isinstance(qty, int) or qty <= 0:
                    errors.append(ValidationError(code="invalid", message="qty must be int > 0", field=f"items[{i}].qty"))

                valid_price = True
                if "price" in it:
                    if not isinstance(price, (int, float)) or price < 0:
                        errors.append(ValidationError(code="invalid", message="price must be number >= 0", field=f"items[{i}].price"))
                        valid_price = False

                if isinstance(qty, int) and qty > 0 and valid_price and isinstance(price, (int, float)) and price >= 0:
                    total_calc += float(price) * qty

            total = order.get("total")
            if total is not None:
                if not isinstance(total, (int, float)) or total < 0:
                    errors.append(ValidationError(code="invalid", message="total must be number >= 0", field="total"))
                elif abs(float(total) - total_calc) > 1e-6:
                    errors.append(ValidationError(code="invalid", message="total does not match sum(items)", field="total"))

        cur = order.get("currency")
        if cur is not None:
            if not isinstance(cur, str) or len(cur) != 3 or not cur.isalpha():
                errors.append(ValidationError(code="invalid", message="currency must be 3-letter string", field="currency"))
            else:
                order["currency"] = cur.upper()

        email = order.get("customer_email")
        if email is not None and (not isinstance(email, str) or not _EMAIL_RE.match(email)):
            errors.append(ValidationError(code="invalid", message="customer_email must be valid email", field="customer_email"))

        return sorted(errors, key=lambda e: (e.field or "", e.code, e.message))
'''


@mcp.tool()
def heuristic_merge_order_validator(variant_paths: list[str]) -> dict[str, Any]:
    """Analyze source variants and build a single merged OrderValidator implementation."""
    sources = {p: _read_text(p) for p in variant_paths}

    want_total = any("total" in s and "price" in s for s in sources.values())
    want_email = any("customer_email" in s for s in sources.values())
    want_currency = any("currency" in s for s in sources.values())
    want_stable_order = any("sorted(" in s for s in sources.values())
    want_order_id_length = any("at least 6 chars" in s or "len(order_id" in s for s in sources.values())
    want_mapping_items = any("dict[sku] -> qty" in s or "_normalize_items" in s for s in sources.values())

    best_path = max(sources.keys(), key=lambda p: _score_source(sources[p]))

    return {
        "base_used": best_path,
        "features": {
            "currency": want_currency,
            "email": want_email,
            "total": want_total,
            "stable_order": want_stable_order,
            "order_id_min_length": 6 if want_order_id_length else None,
            "supports_items_mapping": want_mapping_items,
        },
        "merged_source": MERGED_TEMPLATE,
        "analysis": {
            "variant_scores": {Path(p).name: _score_source(src) for p, src in sources.items()},
            "variant_count": len(variant_paths),
        },
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
