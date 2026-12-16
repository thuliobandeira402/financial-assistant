from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from financial_assistant.domain.exceptions import CurrencyMismatchError
from financial_assistant.domain.value_objects.money import Money


def test_money_creation_and_quantize() -> None:
    money = Money(Decimal("10.5"), "BRL")
    assert money.amount == Decimal("10.50")
    assert money.currency == "BRL"


def test_money_is_immutable() -> None:
    money = Money(Decimal("50.00"), "BRL")
    with pytest.raises(FrozenInstanceError):
        money.amount = Decimal("100.00")  # type: ignore[misc]


def test_money_addition_same_currency() -> None:
    m1 = Money(Decimal("10.25"), "BRL")
    m2 = Money(Decimal("5.75"), "BRL")
    result = m1 + m2
    assert result == Money(Decimal("16.00"), "BRL")


def test_money_addition_different_currencies_raises_error() -> None:
    brl = Money(Decimal("10.00"), "BRL")
    usd = Money(Decimal("10.00"), "USD")
    with pytest.raises(CurrencyMismatchError):
        _ = brl + usd


def test_money_sub_same_currency() -> None:
    m1 = Money(Decimal("20.50"), "BRL")
    m2 = Money(Decimal("21.50"), "BRL")
    result = m1 - m2
    assert result == Money(Decimal("-1.00"), "BRL")


def test_money_sub_different_currencies_raises_error() -> None:
    brl = Money(Decimal("10.00"), "BRL")
    usd = Money(Decimal("10.00"), "USD")
    with pytest.raises(CurrencyMismatchError):
        _ = brl - usd
