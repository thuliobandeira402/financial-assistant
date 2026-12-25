from uuid import UUID
from decimal import Decimal, InvalidOperation
from financial_assistant.adapters.database.session import SessionLocal
from sqlalchemy import select
from datetime import date
from financial_assistant.adapters.database.models import (
    Category,
    Document,
    Transaction,
)
import hashlib
from financial_assistant.domain.entities.transaction import TransactionType
from financial_assistant.domain.entities.category import CategoryType
def save_transactions_fn(
    categorized_items: list[dict],
    user_id: UUID,
    account_id: UUID,
    file_path: str,
    file_hash: str,
    session_factory=SessionLocal,
) -> dict:
    with session_factory() as session:
        with session.begin():
            document = session.scalar(
                select(Document).where(
                    Document.user_id == user_id,
                    Document.file_hash == file_hash,
                )
            )
            if document is None:
                document = Document(
                user_id=user_id,
                file_path=file_path,
                file_hash=file_hash,
                status="processed",
                )
                session.add(document)
                session.flush()
            existing_cats = session.scalars(
                select(Category).where(Category.user_id == user_id)
            ).all()
            cat_map = {(c.name, c.type): c.id for c in existing_cats}
            inserted = 0
            duplicated = 0
            rejected = 0
            for item in categorized_items:
                try:
                    amount = Decimal(str(item["amount"]))
                    tx_date = date.fromisoformat(str(item["tx_date"]))
                    raw_type = str(item["tx_type"]).strip().upper()
                    tx_type = TransactionType[raw_type]
                    cat_type = CategoryType[raw_type]
                    description = str(item["description"]).strip()
                    category_name = str(item.get("category", "Outros")).strip()
                except (KeyError, ValueError, TypeError, InvalidOperation):
                    rejected += 1
                    continue


                if not description or amount <= 0:
                    rejected += 1
                    continue

                cat_key = (category_name, cat_type)
                category_id = cat_map.get(cat_key)

                if category_id is None:
                    new_cat = Category(
                        user_id=user_id,
                        name=category_name,
                        type=cat_type
                    )
                    session.add(new_cat)
                    session.flush()
                    category_id = new_cat.id
                    cat_map[cat_key] = category_id

                source_page = item.get("source_page")
                source_line = item.get("source_line")
                raw_key = (
                    f"{user_id}|{account_id}|{file_hash}|"
                    f"{source_page}|{source_line}|{tx_date}|{amount}|{description}"
                )
                dedup_key = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

                already_exists = session.scalar(
                    select(Transaction).where(
                        Transaction.deduplication_key == dedup_key
                    )
                )

                if already_exists is not None:
                    duplicated += 1
                    continue

                tx = Transaction(
                    account_id=account_id,
                    document_id=document.id,
                    category_id=category_id,
                    description=description,
                    amount=amount,
                    type=tx_type,
                    deduplication_key=dedup_key,
                    transaction_date=tx_date
                )
                session.add(tx)
                inserted += 1

            status = "success" if rejected == 0 else "partial"
            return {
                "read": len(categorized_items),
                "inserted": inserted,
                "duplicated": duplicated,
                "rejected": rejected,
                "status": status,
            }
                     