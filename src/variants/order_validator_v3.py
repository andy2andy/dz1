from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ValidationError:
    code: str
    message: str
    field: str | None = None


class OrderValidator:
    """Validates an order payload.

    Changes (v3):
      - introduces optional 'total' and validates it equals sum(item.price * qty)
      - supports item.price (float/int >= 0)
      - does NOT validate email or currency
      - returns errors in insertion order (not stable)
    """

    def validate(self, order: dict) -> list[ValidationError]:
        errors: list[ValidationError] = []

        if not isinstance(order, dict):
            return [ValidationError(code="type", message="order must be dict")]

        items = order.get("items")
        if not isinstance(items, list) or not items:
            errors.append(ValidationError(code="required", message="items must be a non-empty list", field="items"))
            return errors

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
            if not isinstance(price, (int, float)) or price < 0:
                errors.append(ValidationError(code="invalid", message="price must be number >= 0", field=f"items[{i}].price"))
                price = 0
            if isinstance(qty, int) and qty > 0 and isinstance(price, (int, float)) and price >= 0:
                total_calc += float(price) * qty

        total = order.get("total")
        if total is not None:
            if not isinstance(total, (int, float)) or total < 0:
                errors.append(ValidationError(code="invalid", message="total must be number >= 0", field="total"))
            else:
                if abs(float(total) - total_calc) > 1e-6:
                    errors.append(ValidationError(code="invalid", message="total does not match sum(items)", field="total"))

        return errors
