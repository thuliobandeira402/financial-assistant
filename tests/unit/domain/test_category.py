from uuid import uuid4

import pytest

from financial_assistant.domain.entities.category import Category, CategoryType
from financial_assistant.domain.exceptions import (
    InvalidCategoryError,
    InvalidCategoryTypeError,
)


def test_create_valid_category_and_strip_name() -> None:
    category = Category(
        id=uuid4(),
        user_id=uuid4(),
        name="  Groceries  ",
        category_type="expense",  # type: ignore[arg-type]
    )
    assert category.name == "Groceries"
    assert category.category_type == CategoryType.EXPENSE


def test_category_invalid_type_raises_error() -> None:
    with pytest.raises(InvalidCategoryTypeError):
        Category(
            id=uuid4(),
            user_id=uuid4(),
            name="Transfer",
            category_type="transfer",  # type: ignore[arg-type]
        )


def test_category_empty_name_raises_error() -> None:
    with pytest.raises(InvalidCategoryError):
        Category(
            id=uuid4(),
            user_id=uuid4(),
            name="   ",
            category_type=CategoryType.INCOME,
        )
