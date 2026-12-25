from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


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
