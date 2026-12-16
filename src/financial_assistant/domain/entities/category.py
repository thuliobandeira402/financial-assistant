from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from ..exceptions import InvalidCategoryError, InvalidCategoryTypeError


class CategoryType(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass
class Category:
    id: UUID
    user_id: UUID
    name: str
    category_type: CategoryType

    def __post_init__(self):
        if not isinstance(self.category_type, CategoryType):
            try:
                self.category_type = CategoryType(self.category_type)
            except ValueError as exc:
                raise InvalidCategoryTypeError(
                    f"Invalid category type: {self.category_type}"
                ) from exc

        if not self.name or not self.name.strip():
            raise InvalidCategoryError("Name cannot be empty.")

        self.name = self.name.strip()
