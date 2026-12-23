from pathlib import Path

from openpyxl import load_workbook
from pydantic import ValidationError

from financial_assistant.application.schemas.schemas import TransactionInput


class XlsxParser:
    REQUIRED_COLUMNS = frozenset({"date", "type", "amount", "description"})

    def parse(self, file_path: Path) -> tuple[list[TransactionInput], list[str]]:
        valid_items: list[TransactionInput] = []
        errors: list[str] = []

        wb = load_workbook(file_path, read_only=True, data_only=True)
        try:
            ws = wb["Transactions"] if "Transactions" in wb.sheetnames else wb.active
            if ws is None:
                raise ValueError("Empty XLSX workbook.")

            rows = ws.iter_rows(values_only=True)
            header_row = next(rows, None)
            if not header_row:
                raise ValueError("Empty XLSX sheet.")

            headers = [str(h).strip() if h is not None else "" for h in header_row]
            missing = self.REQUIRED_COLUMNS - set(headers)
            if missing:
                raise ValueError(f"Missing columns: {sorted(missing)}.")

            col_idx = {name: i for i, name in enumerate(headers) if name}

            for line_num, row in enumerate(rows, start=2):
                if not row or not any(v is not None and str(v).strip() for v in row):
                    continue

                try:
                    raw_date = row[col_idx["date"]]
                    raw_amount = row[col_idx["amount"]]
                    raw_type = row[col_idx["type"]]
                    raw_desc = row[col_idx["description"]]

                    tx = TransactionInput(
                        tx_date=raw_date,
                        amount=str(raw_amount).replace("R$", "").strip()
                        if raw_amount is not None
                        else "",
                        tx_type=str(raw_type).strip() if raw_type is not None else "",
                        description=str(raw_desc).strip()
                        if raw_desc is not None
                        else "",
                        source_line=line_num,
                        source_page=None,
                    )
                    valid_items.append(tx)
                except (ValidationError, IndexError) as exc:
                    if isinstance(exc, ValidationError):
                        msg = exc.errors()[0]["msg"]
                    else:
                        msg = str(exc)
                    errors.append(f"Linha {line_num}: {msg}")
        finally:
            wb.close()

        return valid_items, errors
