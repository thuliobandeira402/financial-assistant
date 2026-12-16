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


class InvalidAccountError(DomainError):
    """Exception raised for general account errors"""

    def __init__(self, message="Invalid account error."):
        self.message = message
        super().__init__(self.message)


class InvalidAccountTypeError(InvalidAccountError):
    """Exception raised for invalid account types."""

    def __init__(self, message="Invalid account type."):
        self.message = message
        super().__init__(self.message)


class InvalidCategoryError(DomainError):
    """Exception raised for general categories errors."""

    def __init__(self, message="Invalid category."):
        self.message = message
        super().__init__(self.message)


class InvalidCategoryTypeError(InvalidCategoryError):
    """Exception raised for Invalid category type."""

    def __init__(self, message="Invalid category type."):
        self.message = message
        super().__init__(self.message)


class InvalidDateRangeError(DomainError):
    """Exception raised for general date range errors."""

    def __init__(self, message="Invalid date range."):
        self.message = message
        super().__init__(self.message)
