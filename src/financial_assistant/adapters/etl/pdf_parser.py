from pathlib import Path

from pydantic import ValidationError
from pypdf import PdfReader

from financial_assistant.application.schemas.schemas import TransactionInput


class PdfParser:
    def parse(self, file_path: Path) -> tuple[list[TransactionInput], list[str]]:
        valid_items: list[TransactionInput] = []
        errors: list[str] = []

        reader = PdfReader(file_path)
        line_num = 0

        for page_num, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            for line in text.splitlines():
                line_num += 1
                stripped = line.strip()

                if not stripped or "|" not in stripped:
                    continue

                parts = [p.strip() for p in stripped.split("|")]
                if len(parts) != 4:
                    errors.append(
                        f"Linha {line_num}: expected 4 columns, got {len(parts)}."
                    )
                    continue

                if parts[0].upper() == "DATA" and parts[1].upper() == "TIPO":
                    continue

                amount = parts[2].replace("R$", "").strip()
                try:
                    tx = TransactionInput(
                        tx_date=parts[0],
                        amount=amount,
                        tx_type=parts[1],
                        description=parts[3],
                        source_line=line_num,
                        source_page=page_num,
                    )
                    valid_items.append(tx)
                except ValidationError as exc:
                    errors.append(f"Linha {line_num}: {exc.errors()[0]['msg']}")

        return valid_items, errors
