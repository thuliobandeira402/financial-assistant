from csv import DictReader
from pathlib import Path

from pydantic import ValidationError

from financial_assistant.application.schemas.schemas import TransactionInput


class CsvParser:
    REQUIRED_COLUMNS = frozenset({"transaction_date", "type", "amount", "description"})

    def parse(self, file_path: Path) -> tuple[list[TransactionInput], list[str]]:
        valid_items: list[TransactionInput] = []
        errors: list[str] = []

        with file_path.open("r", encoding="utf-8", newline="") as f:
            reader = DictReader(f)

            if not reader.fieldnames:
                raise ValueError("Empty CSV.")

            missing = self.REQUIRED_COLUMNS - set(reader.fieldnames)
            if missing:
                raise ValueError(f"Missing columns: {sorted(missing)}.")

            for line_num, row in enumerate(reader, start=2):
                if not row or not any(
                    str(v).strip() for v in row.values() if v is not None
                ):
                    continue

                try:
                    tx = TransactionInput(
                        tx_date=row["transaction_date"],
                        amount=row["amount"],
                        tx_type=row["type"],
                        description=row["description"].strip(),
                        source_line=line_num,
                        source_page=None,
                    )
                    valid_items.append(tx)
                except ValidationError as exc:
                    errors.append(f"Linha {line_num}: {exc.errors()[0]['msg']}")

        return valid_items, errors
