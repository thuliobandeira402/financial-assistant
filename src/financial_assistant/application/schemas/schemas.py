from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict

from financial_assistant.domain.value_objects.date_range import DateRange
from financial_assistant.domain.value_objects.money import Money

class TransactionInput(BaseModel):
    tx_date: date
    amount: Decimal = Field(gt=0)
    tx_type: Literal["INCOME", "EXPENSE"]
    description: str = Field(min_length=1)
    source_line: int | None = None
    source_page: int | None = None


class ImportReport(BaseModel):
    total_read: int = 0
    inserted: int = 0
    skipped_duplicates: int = 0
    failed: int = 0
    errors: list[str] = Field(default_factory=list)
    file_name: str = Field(min_length=1)


AllowedCategory = Literal[
    "Salário",
    "Freelance",
    "Alimentação",
    "Transporte",
    "Moradia",
    "Lazer",
    "Saúde",
    "Outros",
    "Pendente",
]


class TransactionClassification(BaseModel):
    index: int = Field(
        ..., ge=0, description="Zero-based index of the transaction in the XML batch."
    )
    category: AllowedCategory = Field(
        ..., description="Exact allowed category name matching the transaction."
    )


class ClassificationBatchOutput(BaseModel):
    classifications: list[TransactionClassification]


class AnalysisInput(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    period: DateRange
    total_income: Money
    total_expense: Money
    net_balance: Money
    by_category: dict[str, Money] = Field(default_factory=dict)


class AnlysisOutput(BaseModel):
    summary: str
    highlights: list[str]
    suggestions: list[str]
