import csv
from pathlib import Path

from langchain_google_genai import ChatGoogleGenerativeAI
from sklearn.metrics import classification_report, f1_score

from financial_assistant.adapters.agents.tools.organization_tools import (
    categorize_batch,
)
from financial_assistant.config import settings

LEDGER_CSV = Path("data/synthetic/canonical/transactions.csv")
PROMPT_PATH = Path("src/financial_assistant/adapters/agents/prompts/categorization_prompt.md")


CATEGORIES_CSV = Path("data/synthetic/canonical/categories.csv")


def load_category_map(csv_path: Path) -> dict[str, str]:
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return {row["id"].strip(): row["name"].strip() for row in reader}


def load_ground_truth(csv_path: Path, limit: int = 500) -> tuple[list[dict], list[str]]:
    category_map = load_category_map(CATEGORIES_CSV)
    txs: list[dict] = []
    y_true: list[str] = []

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            txs.append(
                {
                    "tx_date": row["transaction_date"],
                    "tx_type": row["type"],
                    "amount": row["amount"],
                    "description": row["description"],
                }
            )
            y_true.append(category_map[row["category_id"].strip()])
            if len(txs) >= limit:
                break

    return txs, y_true

def main():
    assert LEDGER_CSV.exists(), f"Não achei {LEDGER_CSV}"
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    txs, y_true = load_ground_truth(LEDGER_CSV, limit=500)

    primary_llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    temperature=0,
    api_key=settings.google_api_key,  
    )
    fallback_llms = [
        ChatGoogleGenerativeAI(
            model="gemini-3.5-flash",
            temperature=0,
            api_key=settings.google_api_key,
        ),
        ChatGoogleGenerativeAI(
            model="gemini-3.6-flash",
            temperature=0,
            api_key=settings.google_api_key,
        ),
    ]

    result = categorize_batch(
        transactions=txs,
        llm=primary_llm,
        fallback_llms=fallback_llms,
        system_prompt=system_prompt,
        batch_size=100,
    )

    y_pred = [item["category"].strip() for item in result]

    present_labels = sorted(set(y_true))
    macro_f1 = f1_score(y_true, y_pred, labels=present_labels, average="macro", zero_division=0)
    print(f"\n=== Macro-F1 (n={len(y_true)}): {macro_f1:.4f} (meta >= 0.90) ===\n")
    print(classification_report(y_true, y_pred, labels=present_labels, zero_division=0))


if __name__ == "__main__":
    main()