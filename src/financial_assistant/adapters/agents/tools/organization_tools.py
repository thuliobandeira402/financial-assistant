from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.sax.saxutils import escape

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
import time
from financial_assistant.adapters.etl.csv_parser import CsvParser
from financial_assistant.adapters.etl.pdf_parser import PdfParser
from financial_assistant.adapters.etl.txt_parser import TxtParser
from financial_assistant.adapters.etl.xlsx_parser import XlsxParser
from financial_assistant.application.schemas.schemas import ClassificationBatchOutput

from uuid import UUID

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

def _invoke_with_retry(structured_llm, messages, max_attempts: int = 3):
    for attempt in range(max_attempts):
        try:
            return structured_llm.invoke(messages)
        except Exception as exc:
            err_text = str(exc)
            is_retryable = "503" in err_text or "429" in err_text or "UNAVAILABLE" in err_text
            if not is_retryable or attempt == max_attempts - 1:
                raise
            time.sleep(2 ** (attempt + 1))  # 2s, 4s

def categorize_batch(
    transactions: list[dict],
    llm,
    system_prompt: str,
    batch_size: int = 100,
    fallback_llms: list | None = None,
) -> list[dict]:
    structured_llm = _build_structured_chain(llm, fallback_llms)
    categorized: list[dict] = []

    for start in range(0, len(transactions), batch_size):
        if start > 0:
            time.sleep(4.5)
        batch = transactions[start : start + batch_size]
        xml_payload = format_batch_xml(batch)

        result = _invoke_with_retry(
            structured_llm,
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=xml_payload),
            ],
        )

        cat_by_idx = {item.index: item.category for item in result.classifications}

        for idx, tx in enumerate(batch):
            tx_copy = dict(tx)
            tx_copy["category"] = cat_by_idx.get(idx, "Outros")
            categorized.append(tx_copy)

    return categorized


def _build_structured_chain(primary_llm, fallback_llms: list | None = None):
    primary_structured = primary_llm.with_structured_output(ClassificationBatchOutput)
    if not fallback_llms:
        return primary_structured

    fallback_structured = [
        fb.with_structured_output(ClassificationBatchOutput)
        for fb in fallback_llms
    ]
    return primary_structured.with_fallbacks(fallback_structured)

def build_organization_tools(
    llm,
    categorization_prompt: str,
    save_transactions_fn,
    user_id: UUID,
    account_id: UUID,
    file_path: str,
    file_hash: str,
    fallback_llms: list,
) -> list:
    """Build Organization Agent tools with injected LLM and prompt."""

    pipeline_state: dict[str, list] = {
        "valid_items": [],
        "categorized_items": [],
        "errors": [],
    }

    @tool
    def extract_and_validate_document(file_name: str) -> dict:
        """Extract and validate a document, storing valid items in pipeline state."""
        raw = extract_document(file_name)
        validated = validate_transactions(raw["valid_items"])
        all_errors = raw["errors"] + validated["errors"]

        pipeline_state["valid_items"] = validated["valid_items"]
        pipeline_state["categorized_items"] = []
        pipeline_state["errors"] = all_errors

        return {
            "valid_count": len(validated["valid_items"]),
            "error_count": len(all_errors),
            "errors_sample": all_errors[:5],
        }

    @tool
    def categorize_transactions() -> dict:
        """Categorize validated transactions from pipeline state in XML batches.
        Call this after extract_and_validate_document finds valid items.
        """
        valid_items = pipeline_state["valid_items"]
        if not valid_items:
            pipeline_state["categorized_items"] = []
            return {"categorized_count": 0, "status": "no_valid_items"}

        categorized = categorize_batch(
            transactions=valid_items,
            llm=llm,
            system_prompt=categorization_prompt,
            batch_size=100,
            fallback_llms=fallback_llms,
        )
        pipeline_state["categorized_items"] = categorized
        return {
            "categorized_count": len(categorized),
            "status": "success",
        }

    @tool
    def save_transactions() -> dict:
        """Persist categorized transactions from pipeline state atomically with idempotent deduplication.
        Call this after categorize_transactions succeeds.
        """
        categorized_items = pipeline_state["categorized_items"]
        if not categorized_items:
            return {
                "read": 0,
                "inserted": 0,
                "duplicated": 0,
                "rejected": 0,
                "status": "success",
            }
        return save_transactions_fn(
            categorized_items=categorized_items,
            user_id=user_id,
            account_id=account_id,
            file_path=file_path,
            file_hash=file_hash,
        )

    return [
        extract_and_validate_document,
        categorize_transactions,
        save_transactions,
    ]