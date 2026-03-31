from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class ValidationError:
    code: str
    message: str
    field: str | None = None


class OrderValidator:
    """Validates an order payload.

    Contract (v1):
      - required fields: order_id (str), items (list[dict])
      - each item requires: sku (str), qty (int > 0)
      - optional: currency (str, 3 letters), customer_email (str)
    """

    def validate(self, order: dict) -> list[ValidationError]:
        errors: list[ValidationError] = []

        if not isinstance(order, dict):
            return [ValidationError(code="type", message="order must be dict")]

        order_id = order.get("order_id")
        if not isinstance(order_id, str) or not order_id.strip():
            errors.append(ValidationError(code="required", message="order_id is required", field="order_id"))

        items = order.get("items")
        if not isinstance(items, list) or not items:
            errors.append(ValidationError(code="required", message="items must be a non-empty list", field="items"))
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
        if cur is not None and (not isinstance(cur, str) or len(cur) != 3 or not cur.isalpha()):
            errors.append(ValidationError(code="invalid", message="currency must be 3-letter string", field="currency"))

        email = order.get("customer_email")
        if email is not None and (not isinstance(email, str) or "@" not in email):
            errors.append(ValidationError(code="invalid", message="customer_email must look like email", field="customer_email"))

        return errors
