from dataclasses import dataclass
from decimal import Decimal

from ..exceptions import CurrencyMismatchError, InvalidAmountError


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self):
        if isinstance(self.amount, float) or not isinstance(self.amount, Decimal):
            raise InvalidAmountError("Amount must be a Decimal, not a float.")
        if not self.amount.is_finite():
            raise InvalidAmountError("Amount must be a finite number.")
        if not isinstance(self.currency, str) or len(self.currency) != 3:
            raise CurrencyMismatchError("Currency must be a 3-letter string.")

        normalized_currency = self.currency.upper()
        object.__setattr__(self, "currency", normalized_currency)
        object.__setattr__(
            self,
            "amount",
            self.amount.quantize(Decimal("0.01"), rounding="ROUND_HALF_UP"),
        )

    def __add__(self, other):
        if not isinstance(other, Money):
            raise TypeError("Can only add Money to Money.")
        if self.currency != other.currency:
            raise CurrencyMismatchError("Cannot add amounts with different currencies.")
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other):
        if not isinstance(other, Money):
            raise TypeError("Can only subtract Money from Money.")
        if self.currency != other.currency:
            raise CurrencyMismatchError(
                "Cannot subtract amounts with different currencies."
            )
        return Money(self.amount - other.amount, self.currency)

    @classmethod
    def zero(cls, currency: str):
        return cls(Decimal("0.00"), currency)
