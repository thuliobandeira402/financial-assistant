from decimal import Decimal
from uuid import uuid4

import pytest

from financial_assistant.domain.entities.account import Account, AccountType
from financial_assistant.domain.exceptions import (
    InvalidAccountError,
    InvalidAccountTypeError,
    InvalidAmountError,
)
from financial_assistant.domain.value_objects.money import Money


def test_create_valid_account_and_strip_name() -> None:
    account = Account(
        id=uuid4(),
        user_id=uuid4(),
        name="  Nubank Checking  ",
        account_type="checking",  # type: ignore[arg-type]
        initial_balance=Money(Decimal("1500.00"), "BRL"),
    )
    assert account.name == "Nubank Checking"
    assert account.account_type == AccountType.CHECKING
    assert account.initial_balance == Money(Decimal("1500.00"), "BRL")


@pytest.mark.parametrize(
    "balance",
    [
        Money(Decimal("0.00"), "BRL"),
        Money(Decimal("-450.75"), "BRL"),
    ],
)
def test_account_allows_zero_and_negative_initial_balance(balance: Money) -> None:
    account = Account(
        id=uuid4(),
        user_id=uuid4(),
        name="Credit Card",
        account_type=AccountType.CREDIT_CARD,
        initial_balance=balance,
    )
    assert account.initial_balance == balance


def test_account_invalid_type_raises_error() -> None:
    with pytest.raises(InvalidAccountTypeError):
        Account(
            id=uuid4(),
            user_id=uuid4(),
            name="Brokerage",
            account_type="investment",  # type: ignore[arg-type]
            initial_balance=Money(Decimal("0.00"), "BRL"),
        )


def test_account_empty_name_raises_error() -> None:
    with pytest.raises(InvalidAccountError):
        Account(
            id=uuid4(),
            user_id=uuid4(),
            name="   ",
            account_type=AccountType.WALLET,
            initial_balance=Money(Decimal("50.00"), "BRL"),
        )


def test_account_invalid_initial_balance_type_raises_error() -> None:
    with pytest.raises(InvalidAmountError):
        Account(
            id=uuid4(),
            user_id=uuid4(),
            name="Savings",
            account_type=AccountType.SAVINGS,
            initial_balance=100.00,  # type: ignore[arg-type]
        )
