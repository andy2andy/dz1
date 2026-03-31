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
