from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.sax.saxutils import escape

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from financial_assistant.adapters.etl.csv_parser import CsvParser
from financial_assistant.adapters.etl.pdf_parser import PdfParser
from financial_assistant.adapters.etl.txt_parser import TxtParser
from financial_assistant.adapters.etl.xlsx_parser import XlsxParser
from financial_assistant.application.schemas.schemas import ClassificationBatchOutput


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


def format_batch_xml(batch: list[dict]) -> str:
    """Formats a set of transactions in XML."""
    lines = ["<transactions>"]
    for idx, tx in enumerate(batch):
        tx_date = escape(str(tx.get("tx_date", "")))
        tx_type = escape(str(tx.get("tx_type", "")))
        amount = escape(str(tx.get("amount", "")))
        desc = escape(str(tx.get("description", "")))

        lines.append(
            f'  <tx index="{idx}" date="{tx_date}" type="{tx_type}" amount="{amount}">\n'
            f"    <description>{desc}</description>\n"
            f"  </tx>"
        )
    lines.append("</transactions>")
    return "\n".join(lines)


def categorize_batch(
    transactions: list[dict],
    llm,
    system_prompt: str,
    batch_size: int = 30,
) -> list[dict]:
    structured_llm = llm.with_structured_output(ClassificationBatchOutput)
    categorized: list[dict] = []

    for start in range(0, len(transactions), batch_size):
        batch = transactions[start : start + batch_size]
        xml_payload = format_batch_xml(batch)

        result = structured_llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=xml_payload),
            ]
        )

        cat_by_idx = {item.index: item.category for item in result.classifications}

        for idx, tx in enumerate(batch):
            tx_copy = dict(tx)
            tx_copy["category"] = cat_by_idx.get(idx, "Outros")
            categorized.append(tx_copy)

    return categorized


def build_organization_tools(llm, categorization_prompt: str) -> list:
    """Build Organization Agent tools with injected LLM and prompt."""

    @tool
    def categorize_transactions(valid_items: list[dict]) -> list[dict]:
        """Categorize validated transactions in XML batches using allowed categories.
        Call this after extract_and_validate_document returns valid items.
        """
        if not valid_items:
            return []
        return categorize_batch(
            transactions=valid_items,
            llm=llm,
            system_prompt=categorization_prompt,
            batch_size=30,
        )

    return [extract_and_validate_document, categorize_transactions]
