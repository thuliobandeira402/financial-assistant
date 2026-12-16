from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from ..exceptions import (
    InvalidAccountError,
    InvalidAccountTypeError,
    InvalidAmountError,
)
from ..value_objects.money import Money


class AccountType(str, Enum):
    CHECKING = "checking"
    SAVINGS = "savings"
    CREDIT_CARD = "credit_card"
    WALLET = "wallet"


@dataclass
class Account:
    id: UUID
    user_id: UUID
    name: str
    account_type: AccountType
    initial_balance: Money

    def __post_init__(self) -> None:
        if not isinstance(self.account_type, AccountType):
            try:
                self.account_type = AccountType(self.account_type)
            except ValueError as exc:
                raise InvalidAccountTypeError(
                    f"Invalid account type: {self.account_type}"
                ) from exc

        if not self.name or not self.name.strip():
            raise InvalidAccountError("Invalid account: name cannot be empty.")

        if not isinstance(self.initial_balance, Money):
            raise InvalidAmountError("Initial balance must be a Money instance.")

        self.name = self.name.strip()
