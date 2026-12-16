class DomainError(Exception):
    """Base class for domain-specific exceptions."""


class InvalidTransactionError(DomainError):
    """Exception raised for invalid transactions."""

    def __init__(self, message="Invalid transaction."):
        self.message = message
        super().__init__(self.message)


class CurrencyMismatchError(DomainError):
    """Exception raised for currency mismatches."""

    def __init__(self, message="Currency mismatch error."):
        self.message = message
        super().__init__(self.message)


class InvalidAmountError(DomainError):
    """Exception raised for invalid amounts."""

    def __init__(self, message="Invalid amount."):
        self.message = message
        super().__init__(self.message)
