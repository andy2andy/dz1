from __future__ import annotations

import pytest

from build.order_validator import OrderValidator


def _codes_fields(errors):
    return sorted(((e.code, e.field) for e in errors), key=lambda x: (x[1] if x[1] is not None else '', x[0]))


def _sort_pairs(pairs):
    return sorted(pairs, key=lambda x: (x[1] if x[1] is not None else '', x[0]))


@pytest.fixture()
def validator():
    return OrderValidator()


def test_valid_order_happy_path(validator):
    order = {
        'order_id': 'ORD123',
        'items': [{'sku': 'ABC', 'qty': 2, 'price': 10.0}],
        'currency': 'usd',
        'customer_email': 'user@example.com',
        'total': 20.0,
    }
    assert validator.validate(order) == []
    assert order['currency'] == 'USD'


@pytest.mark.parametrize(
    ('payload', 'expected'),
    [
        (None, [('type', None)]),
        ({}, [('required', 'items'), ('required', 'order_id')]),
    ],
)
def test_top_level_validation_cases(validator, payload, expected):
    errors = validator.validate(payload)
    assert _codes_fields(errors) == _sort_pairs(expected)


@pytest.mark.parametrize(
    ('items', 'expected'),
    [
        ([{}], [('required', 'items[0].sku'), ('invalid', 'items[0].qty')]),
        ([{'sku': 'ABC', 'qty': 0}], [('invalid', 'items[0].qty')]),
        ([{'sku': '', 'qty': 1}], [('required', 'items[0].sku')]),
        ([42], [('type', 'items[0]')]),
    ],
)
def test_item_level_validation_cases(validator, items, expected):
    payload = {'order_id': 'ORD123', 'items': items}
    errors = validator.validate(payload)
    assert _codes_fields(errors) == _sort_pairs(expected)


def test_order_id_min_length_is_validated(validator):
    payload = {'order_id': '12345', 'items': [{'sku': 'ABC', 'qty': 1}]}
    errors = validator.validate(payload)
    assert _codes_fields(errors) == [('invalid', 'order_id')]


def test_items_can_be_passed_as_mapping(validator):
    payload = {'order_id': 'ORD123', 'items': {'SKU1': 2, 'SKU2': 1}}
    assert validator.validate(payload) == []


@pytest.mark.parametrize(
    'currency',
    ['US', '12$', 123],
)
def test_currency_format_is_validated(validator, currency):
    payload = {'order_id': 'ORD123', 'items': [{'sku': 'ABC', 'qty': 1}], 'currency': currency}
    errors = validator.validate(payload)
    assert _codes_fields(errors) == [('invalid', 'currency')]


@pytest.mark.parametrize(
    'email',
    ['plainaddress', 'bad@domain', 123],
)
def test_customer_email_is_validated(validator, email):
    payload = {'order_id': 'ORD123', 'items': [{'sku': 'ABC', 'qty': 1}], 'customer_email': email}
    errors = validator.validate(payload)
    assert _codes_fields(errors) == [('invalid', 'customer_email')]


def test_total_matches_sum_of_item_price_times_qty(validator):
    payload = {
        'order_id': 'ORD123',
        'items': [{'sku': 'ABC', 'qty': 2, 'price': 10.0}],
        'total': 19.0,
    }
    errors = validator.validate(payload)
    assert _codes_fields(errors) == [('invalid', 'total')]


@pytest.mark.parametrize(
    ('item', 'expected'),
    [
        ({'sku': 'ABC', 'qty': 1, 'price': -1}, [('invalid', 'items[0].price')]),
        ({'sku': 'ABC', 'qty': 1, 'price': 'x'}, [('invalid', 'items[0].price')]),
    ],
)
def test_item_price_is_validated_when_present(validator, item, expected):
    payload = {'order_id': 'ORD123', 'items': [item]}
    errors = validator.validate(payload)
    assert _codes_fields(errors) == _sort_pairs(expected)


def test_total_must_be_non_negative_number(validator):
    payload = {'order_id': 'ORD123', 'items': [{'sku': 'ABC', 'qty': 1, 'price': 1}], 'total': -1}
    errors = validator.validate(payload)
    assert _codes_fields(errors) == [('invalid', 'total')]
