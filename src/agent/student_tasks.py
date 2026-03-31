"""Deterministic helper tasks for the MCP practice project.

The original template expects cloud LLM calls. For this exercise we provide a
reproducible implementation that uses retrieved rules + detected features to
build tests and reports without external services.
"""

from __future__ import annotations

import platform
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Tuple


# ============================================================
# 1️⃣ Генерация тестов
# ============================================================

async def generate_tests_with_llm(
    user_goal: str,
    features: Dict[str, Any],
    rag_chunks: Any,
    merged_source: str,
) -> str:
    """Generate deterministic pytest tests from retrieved rules and features."""

    supports_total = bool(features.get("total")) and "price" in merged_source
    supports_currency = bool(features.get("currency"))
    supports_email = bool(features.get("email"))
    supports_mapping_items = bool(features.get("supports_items_mapping"))
    min_len = features.get("order_id_min_length")

    parts: list[str] = [
        "from __future__ import annotations",
        "",
        "import pytest",
        "",
        "from build.order_validator import OrderValidator",
        "",
        "",
        "def _codes_fields(errors):",
        "    return sorted(((e.code, e.field) for e in errors), key=lambda x: (x[1] if x[1] is not None else '', x[0]))",
        "",
        "",
        "def _sort_pairs(pairs):",
        "    return sorted(pairs, key=lambda x: (x[1] if x[1] is not None else '', x[0]))",
        "",
        "",
        "@pytest.fixture()",
        "def validator():",
        "    return OrderValidator()",
        "",
        "",
        "def test_valid_order_happy_path(validator):",
        "    order = {",
        "        'order_id': 'ORD123',",
        "        'items': [{'sku': 'ABC', 'qty': 2, 'price': 10.0}],",
        "        'currency': 'usd',",
        "        'customer_email': 'user@example.com',",
        "        'total': 20.0,",
        "    }",
        "    assert validator.validate(order) == []",
    ]

    if supports_currency:
        parts += [
            "    assert order['currency'] == 'USD'",
        ]

    parts += [
        "",
        "",
        "@pytest.mark.parametrize(",
        "    ('payload', 'expected'),",
        "    [",
        "        (None, [('type', None)]),",
        "        ({}, [('required', 'items'), ('required', 'order_id')]),",
        "    ],",
        ")",
        "def test_top_level_validation_cases(validator, payload, expected):",
        "    errors = validator.validate(payload)",
        "    assert _codes_fields(errors) == _sort_pairs(expected)",
        "",
        "",
        "@pytest.mark.parametrize(",
        "    ('items', 'expected'),",
        "    [",
        "        ([{}], [('required', 'items[0].sku'), ('invalid', 'items[0].qty')]),",
        "        ([{'sku': 'ABC', 'qty': 0}], [('invalid', 'items[0].qty')]),",
        "        ([{'sku': '', 'qty': 1}], [('required', 'items[0].sku')]),",
        "        ([42], [('type', 'items[0]')]),",
        "    ],",
        ")",
        "def test_item_level_validation_cases(validator, items, expected):",
        "    payload = {'order_id': 'ORD123', 'items': items}",
        "    errors = validator.validate(payload)",
        "    assert _codes_fields(errors) == _sort_pairs(expected)",
    ]

    if min_len:
        parts += [
            "",
            "",
            "def test_order_id_min_length_is_validated(validator):",
            "    payload = {'order_id': '12345', 'items': [{'sku': 'ABC', 'qty': 1}]}",
            "    errors = validator.validate(payload)",
            "    assert _codes_fields(errors) == [('invalid', 'order_id')]",
        ]

    if supports_mapping_items:
        parts += [
            "",
            "",
            "def test_items_can_be_passed_as_mapping(validator):",
            "    payload = {'order_id': 'ORD123', 'items': {'SKU1': 2, 'SKU2': 1}}",
            "    assert validator.validate(payload) == []",
        ]

    if supports_currency:
        parts += [
            "",
            "",
            "@pytest.mark.parametrize(",
            "    'currency',",
            "    ['US', '12$', 123],",
            ")",
            "def test_currency_format_is_validated(validator, currency):",
            "    payload = {'order_id': 'ORD123', 'items': [{'sku': 'ABC', 'qty': 1}], 'currency': currency}",
            "    errors = validator.validate(payload)",
            "    assert _codes_fields(errors) == [('invalid', 'currency')]",
        ]

    if supports_email:
        parts += [
            "",
            "",
            "@pytest.mark.parametrize(",
            "    'email',",
            "    ['plainaddress', 'bad@domain', 123],",
            ")",
            "def test_customer_email_is_validated(validator, email):",
            "    payload = {'order_id': 'ORD123', 'items': [{'sku': 'ABC', 'qty': 1}], 'customer_email': email}",
            "    errors = validator.validate(payload)",
            "    assert _codes_fields(errors) == [('invalid', 'customer_email')]",
        ]

    if supports_total:
        parts += [
            "",
            "",
            "def test_total_matches_sum_of_item_price_times_qty(validator):",
            "    payload = {",
            "        'order_id': 'ORD123',",
            "        'items': [{'sku': 'ABC', 'qty': 2, 'price': 10.0}],",
            "        'total': 19.0,",
            "    }",
            "    errors = validator.validate(payload)",
            "    assert _codes_fields(errors) == [('invalid', 'total')]",
            "",
            "",
            "@pytest.mark.parametrize(",
            "    ('item', 'expected'),",
            "    [",
            "        ({'sku': 'ABC', 'qty': 1, 'price': -1}, [('invalid', 'items[0].price')]),",
            "        ({'sku': 'ABC', 'qty': 1, 'price': 'x'}, [('invalid', 'items[0].price')]),",
            "    ],",
            ")",
            "def test_item_price_is_validated_when_present(validator, item, expected):",
            "    payload = {'order_id': 'ORD123', 'items': [item]}",
            "    errors = validator.validate(payload)",
            "    assert _codes_fields(errors) == _sort_pairs(expected)",
            "",
            "",
            "def test_total_must_be_non_negative_number(validator):",
            "    payload = {'order_id': 'ORD123', 'items': [{'sku': 'ABC', 'qty': 1, 'price': 1}], 'total': -1}",
            "    errors = validator.validate(payload)",
            "    assert _codes_fields(errors) == [('invalid', 'total')]",
        ]

    return "\n".join(parts) + "\n"


# ============================================================
# 2️⃣ Preflight: проверка, что тесты запускаются
# ============================================================

async def preflight_tests(project_root: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_order_validator.py"],
        cwd=str(project_root),
        capture_output=True,
        text=True,
    )
    return {"exit_code": proc.returncode, "output": (proc.stdout or "") + "\n" + (proc.stderr or "")}


# ============================================================
# 3️⃣ Запуск тестов
# ============================================================

async def run_tests(project_root: Path) -> Dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_order_validator.py"],
        cwd=str(project_root),
        capture_output=True,
        text=True,
    )
    return {"exit_code": proc.returncode, "output": (proc.stdout or "") + "\n" + (proc.stderr or "")}


# ============================================================
# 4️⃣ Разбор результата pytest
# ============================================================


def summarize_pytest_result(exit_code: int, output: str) -> Tuple[str, str]:
    status = "PASS" if exit_code == 0 else "FAIL"
    if status == "PASS":
        passed_match = re.search(r"(\d+) passed", output)
        passed = passed_match.group(1) if passed_match else "all"
        return status, f"All generated pytest scenarios passed ({passed} tests)."

    lines = [line.rstrip() for line in output.splitlines()]
    interesting = [
        line for line in lines
        if "FAILED" in line or "ERROR" in line or "E   " in line or "AssertionError" in line
    ]
    if not interesting:
        interesting = lines[-12:]
    findings = "\n".join(f"- {line}" for line in interesting[:12])
    return status, findings


# ============================================================
# 5️⃣ Что именно тестировалось
# ============================================================


def build_what_was_tested(features: Dict[str, Any], rag_chunks: Any) -> str:
    bullets = [
        "- Happy path for a valid order payload.",
        "- Top-level type validation for `order` and required fields `order_id` / `items`.",
        "- Item-level validation for `sku`, `qty`, empty items, and non-dict items.",
    ]
    if features.get("order_id_min_length"):
        bullets.append(f"- Boundary validation for `order_id` minimum length ({features['order_id_min_length']} characters).")
    if features.get("supports_items_mapping"):
        bullets.append("- Support for `items` passed as a mapping of `sku -> qty`.")
    if features.get("currency"):
        bullets.append("- Optional `currency` format validation and uppercase normalization.")
    if features.get("email"):
        bullets.append("- Optional `customer_email` format validation.")
    if features.get("total"):
        bullets.append("- Optional `price` and `total` consistency checks (`sum(price * qty)`).")
    if rag_chunks:
        doc_names = sorted({chunk.get("doc", "?") for chunk in rag_chunks if isinstance(chunk, dict)})
        bullets.append("- Rules were derived from RAG context: " + ", ".join(f"`{name}`" for name in doc_names) + ".")
    return "\n".join(bullets)


# ============================================================
# 6️⃣ Финальный отчёт
# ============================================================


def render_test_report(
    user_goal: str,
    status: str,
    findings: str,
    pytest_output: str,
    what_was_tested: str,
    template_path: Path,
) -> str:
    template = template_path.read_text(encoding="utf-8")
    next_steps = (
        "Promote merged validator and keep generated tests in CI."
        if status == "PASS"
        else "Review failing assertions, adjust merge logic, and rerun the pipeline."
    )
    vars = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": status,
        "python": platform.python_version(),
        "pytest": "pytest (via python -m pytest)",
        "os": platform.platform(),
        "what_was_tested": what_was_tested,
        "pytest_output": pytest_output[:2000],
        "findings": findings,
        "next_steps": next_steps + f"\n- Goal: {user_goal}",
    }
    out = template
    for key, value in vars.items():
        out = out.replace("{{" + key + "}}", value)
    return out
