from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True)
class ValidationError:
    code: str
    message: str
    field: str | None = None


class OrderValidator:
    """Validates an order payload.

    Changes (v2):
      - supports items as either list[dict] or dict[sku] -> qty
      - validates order_id length (>= 6)
      - validates email with regex if present
      - returns *sorted* errors by field for stable tests
    """

    def _normalize_items(self, items: Any) -> list[dict]:
        if isinstance(items, list):
            return items
        if isinstance(items, dict):
            out: list[dict] = []
            for sku, qty in items.items():
                out.append({"sku": sku, "qty": qty})
            return out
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
            for i, it in enumerate(items):
                if not isinstance(it, dict):
                    errors.append(ValidationError(code="type", message="item must be dict", field=f"items[{i}]"))
                    continue
                sku = it.get("sku")
                qty = it.get("qty")
                if not isinstance(sku, str) or not sku.strip():
                    errors.append(ValidationError(code="required", message="sku is required", field=f"items[{i}].sku"))
                if not isinstance(qty, int) or qty <= 0:
                    errors.append(ValidationError(code="invalid", message="qty must be int > 0", field=f"items[{i}].qty"))

        cur = order.get("currency")
        if cur is not None:
            if not isinstance(cur, str) or len(cur) != 3 or not cur.isalpha():
                errors.append(ValidationError(code="invalid", message="currency must be 3-letter string", field="currency"))
            else:
                order["currency"] = cur.upper()

        email = order.get("customer_email")
        if email is not None and (not isinstance(email, str) or not _EMAIL_RE.match(email)):
            errors.append(ValidationError(code="invalid", message="customer_email must be valid email", field="customer_email"))

        # stable order
        return sorted(errors, key=lambda e: (e.field or "", e.code, e.message))
