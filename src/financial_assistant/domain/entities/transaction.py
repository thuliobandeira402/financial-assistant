from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from uuid import UUID

from ..exceptions import InvalidAmountError, InvalidTransactionError
from ..value_objects.money import Money


class TransactionType(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"
    TRANSFER = "transfer"
    REFUND = "refund"


@dataclass
class Transaction:
    id: UUID
    user_id: UUID
    account_id: UUID
    transaction_date: date
    description: str
    amount: Money
    transaction_type: TransactionType
    category_id: UUID | None = None
    document_id: UUID | None = None
    source_id: str | None = None
    transfer_group_id: UUID | None = None
    original_transaction_id: UUID | None = None

    def __post_init__(self):
        if not isinstance(self.transaction_type, TransactionType):
            try:
                self.transaction_type = TransactionType(self.transaction_type)
            except ValueError as exc:
                raise InvalidTransactionError(
                    f"Invalid transaction type: {self.transaction_type}"
                ) from exc
        if (
            self.transfer_group_id is not None
            and self.transaction_type != TransactionType.TRANSFER
        ):
            raise InvalidTransactionError(
                "Transfer group ID can only be set for transfer transactions."
            )

        if not isinstance(self.amount, Money):
            raise InvalidAmountError("Amount must be a Money instance.")
        if self.amount.amount <= Decimal("0.00"):
            raise InvalidAmountError("Transaction amount must be greater than zero.")
        if not self.description or not self.description.strip():
            raise InvalidTransactionError("Transaction description cannot be empty.")

        if (
            self.transaction_type == TransactionType.REFUND
            and not self.original_transaction_id
        ):
            raise InvalidTransactionError(
                "Refund transactions must reference an original transaction."
            )
        if (
            self.transaction_type == TransactionType.TRANSFER
            and not self.transfer_group_id
        ):
            raise InvalidTransactionError(
                "Transfer transactions must be part of a transfer group."
            )

        self.description = self.description.strip()
