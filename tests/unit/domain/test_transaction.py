from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from financial_assistant.domain.entities.transaction import (
    Transaction,
    TransactionType,
)
from financial_assistant.domain.exceptions import (
    InvalidAmountError,
    InvalidTransactionError,
)
from financial_assistant.domain.value_objects.money import Money


def test_create_valid_expense_transaction_and_strip_description() -> None:
    tx = Transaction(
        id=uuid4(),
        user_id=uuid4(),
        account_id=uuid4(),
        transaction_date=date(2026, 12, 16),
        description="  Supermarket  ",
        amount=Money(Decimal("120.50"), "BRL"),
        transaction_type="expense",  # type: ignore[arg-type]
    )
    assert tx.transaction_type == TransactionType.EXPENSE
    assert tx.description == "Supermarket"


def test_create_valid_refund_transaction() -> None:
    original_id = uuid4()
    tx = Transaction(
        id=uuid4(),
        user_id=uuid4(),
        account_id=uuid4(),
        transaction_date=date(2026, 12, 16),
        description="Order refund",
        amount=Money(Decimal("50.00"), "BRL"),
        transaction_type=TransactionType.REFUND,
        original_transaction_id=original_id,
    )
    assert tx.transaction_type == TransactionType.REFUND
    assert tx.original_transaction_id == original_id


def test_create_valid_transfer_transaction() -> None:
    group_id = uuid4()
    tx = Transaction(
        id=uuid4(),
        user_id=uuid4(),
        account_id=uuid4(),
        transaction_date=date(2026, 12, 16),
        description="Pix transfer",
        amount=Money(Decimal("200.00"), "BRL"),
        transaction_type=TransactionType.TRANSFER,
        transfer_group_id=group_id,
    )
    assert tx.transaction_type == TransactionType.TRANSFER
    assert tx.transfer_group_id == group_id


def test_transaction_invalid_type_raises_error() -> None:
    with pytest.raises(InvalidTransactionError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="Invalid type",
            amount=Money(Decimal("10.00"), "BRL"),
            transaction_type="crypto",  # type: ignore[arg-type]
        )


def test_transaction_invalid_amount_type_raises_error() -> None:
    with pytest.raises(InvalidAmountError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="Invalid amount type",
            amount=Decimal("10.00"),  # type: ignore[arg-type]
            transaction_type=TransactionType.EXPENSE,
        )


def test_transaction_zero_or_negative_amount_raises_error() -> None:
    with pytest.raises(InvalidAmountError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="Zero amount",
            amount=Money(Decimal("0.00"), "BRL"),
            transaction_type=TransactionType.EXPENSE,
        )


def test_transaction_empty_description_raises_error() -> None:
    with pytest.raises(InvalidTransactionError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="   ",
            amount=Money(Decimal("25.00"), "BRL"),
            transaction_type=TransactionType.EXPENSE,
        )


def test_refund_without_original_transaction_id_raises_error() -> None:
    with pytest.raises(InvalidTransactionError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="Refund without original",
            amount=Money(Decimal("50.00"), "BRL"),
            transaction_type=TransactionType.REFUND,
        )


def test_transfer_without_group_id_raises_error() -> None:
    with pytest.raises(InvalidTransactionError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="Transfer without group",
            amount=Money(Decimal("200.00"), "BRL"),
            transaction_type=TransactionType.TRANSFER,
        )


def test_non_transfer_with_group_id_raises_error() -> None:
    with pytest.raises(InvalidTransactionError):
        Transaction(
            id=uuid4(),
            user_id=uuid4(),
            account_id=uuid4(),
            transaction_date=date(2026, 12, 16),
            description="Expense with group",
            amount=Money(Decimal("30.00"), "BRL"),
            transaction_type=TransactionType.EXPENSE,
            transfer_group_id=uuid4(),
        )
