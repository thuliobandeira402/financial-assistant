from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from langchain_core.tools import tool

from financial_assistant.adapters.etl.csv_parser import CsvParser
from financial_assistant.adapters.etl.pdf_parser import PdfParser
from financial_assistant.adapters.etl.txt_parser import TxtParser
from financial_assistant.adapters.etl.xlsx_parser import XlsxParser


def extract_document(file_name: str):
    """Uses the right parser based on the filename"""
    suffix = Path(file_name).suffix.lower()
    suffix_dict = {
        ".csv": CsvParser(),
        ".xlsx": XlsxParser(),
        ".txt": TxtParser(),
        ".pdf": PdfParser(),
    }

    if suffix not in suffix_dict:
        raise ValueError("File not supported, must be a PDF, CSV, XLSX or TXT.")
    right_parser = suffix_dict[suffix]
    valid_items, errors = right_parser.parse(Path(file_name))
    return {
        "valid_items": [item.model_dump(mode="json") for item in valid_items],
        "errors": errors,
    }


def validate_transactions(transactions: list[dict]):
    valid_items = []
    errors = []
    for transaction in transactions:
        line = transaction.get("source_line")
        page = transaction.get("source_page")
        pageline_tracking = None
        if page is not None:
            pageline_tracking = f"page: {page}, line: {line}."
        else:
            pageline_tracking = f"line: {line}."

        if not (transaction.get("description") or "").strip():
            errors.append(f"Missing columns (description): {pageline_tracking}")
            continue
        if transaction.get("tx_type") not in {"INCOME", "EXPENSE"}:
            errors.append(
                f"Invalid transaction type: {transaction.get('tx_type')}, {pageline_tracking}"
            )
            continue

        try:
            amount = Decimal(str(transaction.get("amount")))
        except (InvalidOperation, ValueError, TypeError) as exc:
            errors.append(f"Invalid amount: {exc}. {pageline_tracking}")
            continue

        if amount <= 0:
            errors.append(f"Amount must be higher than 0. {pageline_tracking}")
            continue

        try:
            tx_date = date.fromisoformat(str(transaction.get("tx_date")))
        except ValueError:
            errors.append(
                f"Invalid date: {transaction.get('tx_date')}, {pageline_tracking}"
            )
            continue

        if tx_date > date.today():
            errors.append(f"Future date not allowed: {tx_date}, {pageline_tracking}")
            continue

        valid_items.append(transaction)

    return {"valid_items": valid_items, "errors": errors}


@tool
def extract_and_validate_document(file_name: str):
    """Extract and validate a document"""
    raw = extract_document(file_name)
    validated = validate_transactions(raw["valid_items"])
    return {
        "valid_items": validated["valid_items"],
        "errors": raw["errors"] + validated["errors"],
    }
