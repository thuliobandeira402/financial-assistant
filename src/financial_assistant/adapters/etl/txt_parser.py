from pathlib import Path

from pydantic import ValidationError

from financial_assistant.application.schemas.schemas import TransactionInput


class TxtParser:
    def parse(self, file_path: Path) -> tuple[list[TransactionInput], list[str]]:
        valid_items: list[TransactionInput] = []
        errors: list[str] = []

        with file_path.open("r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, start=1):
                if line_num <= 2:
                    continue
                if not line.strip():
                    continue
                if "|" not in line:
                    continue

                parts = [p.strip() for p in line.split("|")]
                if len(parts) != 4:
                    errors.append(
                        f"Linha {line_num}: expected 4 columns, got {len(parts)}."
                    )
                    continue

                amount = parts[2].replace("R$", "").strip()
                try:
                    tx = TransactionInput(
                        tx_date=parts[0],
                        amount=amount,
                        tx_type=parts[1],
                        description=parts[3],
                        source_line=line_num,
                        source_page=None,
                    )
                    valid_items.append(tx)
                except ValidationError as exc:
                    errors.append(f"Linha {line_num}: {exc.errors()[0]['msg']}")

        return valid_items, errors
