import csv
import hashlib
import io
import json
import random
import re
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from faker import Faker
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

SEED = 42
OUTPUT_DIR = Path("data/synthetic")
CANONICAL_DIR = OUTPUT_DIR / "canonical"
DOCUMENTS_DIR = Path("data/raw")
FIXTURES_DIR = OUTPUT_DIR / "fixtures"

NUM_USERS = 10
TX_PER_USERS = 1000
START_DATE = date(2026, 1, 1)


def deterministic_uuid(rng: random.Random) -> str:
    """Generate a reproducible UUID using the provided Random instance."""
    return str(UUID(int=rng.getrandbits(128), version=4))


def sha256_file(path: Path) -> str:
    """Compute the SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    """Write a list of dictionaries to a UTF-8 CSV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def split_users_deterministic(
    users: list[dict[str, str]],
) -> dict[str, list[dict[str, str]]]:
    """Split the 10 users into 6 dev, 2 val, and 2 test."""
    return {
        "dev": users[:6],
        "val": users[6:8],
        "test": users[8:10],
    }


def write_txt_statement(path: Path, user_name: str, rows: list[dict[str, str]]) -> None:
    """Write a plain-text bank statement in pt_BR for a single user."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"EXTRATO BANCARIO SINTETICO - {user_name}",
        "DATA       | TIPO     | VALOR       | DESCRICAO",
        "-" * 72,
    ]
    for r in rows:
        lines.append(
            f"{r['transaction_date']} | {r['type']:<8} | R$ {r['amount']:>8} | {r['description']}"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_xlsx_statement(path: Path, rows: list[dict[str, str]]) -> None:
    """Write a byte-for-byte deterministic Excel (.xlsx) bank statement."""
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    fixed_dt = datetime(2026, 1, 1, 0, 0, 0)
    wb.properties.created = fixed_dt
    wb.properties.modified = fixed_dt

    ws = wb.active
    ws.title = "Transactions"

    headers = ["date", "type", "amount", "description", "account_id"]
    ws.append(headers)

    for r in rows:
        ws.append(
            [
                r["transaction_date"],
                r["type"],
                r["amount"],
                r["description"],
                r["account_id"],
            ]
        )

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    fixed_zip_dt = (2026, 1, 1, 0, 0, 0)
    fixed_iso = "2026-01-01T00:00:00Z"

    with (
        zipfile.ZipFile(buf, "r") as src,
        zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst,
    ):
        for info in sorted(src.infolist(), key=lambda i: i.filename):
            data = src.read(info.filename)
            # openpyxl overwrites created/modified timestamps inside core.xml on save()
            if info.filename == "docProps/core.xml":
                xml = data.decode("utf-8")
                xml = re.sub(
                    r"(<dcterms:(?:created|modified)[^>]*>)[^<]+(</dcterms:(?:created|modified)>)",
                    rf"\g<1>{fixed_iso}\g<2>",
                    xml,
                )
                data = xml.encode("utf-8")
            new_info = zipfile.ZipInfo(filename=info.filename, date_time=fixed_zip_dt)
            new_info.compress_type = info.compress_type
            dst.writestr(new_info, data)


def write_pdf_statement(path: Path, user_name: str, rows: list[dict[str, str]]) -> None:
    """Write a textual PDF statement (first 40 transactions) for a single user."""
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    _, height = A4

    y = height - 40
    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, y, f"Extrato Financeiro - {user_name}")
    y -= 25

    c.setFont("Courier", 8)
    for r in rows:
        if y < 40:
            c.showPage()
            c.setFont("Courier", 8)
            y = height - 40
        line = f"{r['transaction_date']} | {r['type']:<7} | R$ {r['amount']:>8} | {r['description'][:40]}"
        c.drawString(40, y, line)
        y -= 14

    c.save()


def generate_error_fixtures(sample_rows: list[dict[str, str]]) -> list[Path]:
    """Generate intentionally malformed CSV files to test Week 2 ingestion."""
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    # 1. Re-import / duplicated rows
    dup_path = FIXTURES_DIR / "duplicate_rows.csv"
    write_csv(dup_path, sample_rows[:3] + sample_rows[:3])
    created.append(dup_path)

    # 2. Invalid amount ("abc" instead of a numeric decimal)
    bad_amount_rows = [dict(r) for r in sample_rows[:3]]
    bad_amount_rows[1]["amount"] = "abc"
    bad_amount_path = FIXTURES_DIR / "invalid_amount.csv"
    write_csv(bad_amount_path, bad_amount_rows)
    created.append(bad_amount_path)

    # 3. Missing required column ('amount')
    missing_col_rows = [
        {k: v for k, v in r.items() if k != "amount"} for r in sample_rows[:3]
    ]
    missing_col_path = FIXTURES_DIR / "missing_column.csv"
    write_csv(missing_col_path, missing_col_rows)
    created.append(missing_col_path)

    return created

DESCRIPTION_TEMPLATES: dict[str, list[str]] = {
    "Saúde": [
        "DROGASIL {city}",
        "DROGA RAIA {city}",
        "PAGUE MENOS {city}",
        "DROGARIA SAO PAULO {city}",
        "UNIMED {city}",
        "HAPVIDA {city}",
        "AMIL ASSISTENCIA",
        "LABORATORIO {last_name}",
        "DIAGNOSTICOS {last_name}",
        "CLINICA {last_name}",
    ],
    "Salário": [
        "TED RECEBIDA - {company}",
        "CRED FOLHA {company}",
        "DEP EM CONTA - {company}",
        "PROVENTOS {company}",
        "PAGAMENTO FOLHA {company}",
    ],
    "Freelance": [
        "TRANSF PIX {name} - SERV",
        "ORDEM DE PAGAMENTO {company}",
        "HONORARIOS {company}",
        "DOC RECEBIDO {company} - PROJ",
        "PGTO PRESTACAO SERV {company}",
    ],
    "Alimentação": [
        "IFD*{last_name} {city}",
        "PAG*{last_name} BURGER",
        "MP*{last_name} HORTIFRUTI",
        "ATACADAO {city}",
        "CARREFOUR {city}",
        "SPOLETO {city}",
        "OUTBACK {city}",
        "PANIFICADORA {last_name}",
        "BISTRO {last_name}",
    ],
    "Transporte": [
        "UBER *TRIP",
        "UBER *PENDING",
        "99*POP",
        "AUTO POSTO {last_name}",
        "SHELL BOX {city}",
        "IPIRANGA {city}",
        "ESTAPAR {city}",
        "SEM PARAR",
        "CCR {city}",
        "VEM COMUM",
    ],
    "Moradia": [
        "NEOENERGIA {city}",
        "COMPESA {city}",
        "ENEL {city}",
        "SABESP {city}",
        "VIVO FIBRA",
        "CLARO NET",
        "EDIFICIO {last_name}",
        "IMOBILIARIA {last_name}",
        "QUINTOANDAR",
        "COMGAS",
    ],
    "Lazer": [
        "NETFLIX.COM",
        "SPOTIFY",
        "AMAZON PRIME",
        "DL*GOOGLE YOUTUBE",
        "CINEMARK",
        "UCI KINOPLEX",
        "SYMPLA *{word}",
        "STEAMGAMES.COM",
        "PLAYSTATION NETWORK",
        "CERVEJARIA {last_name}",
    ],
    "Outros": [
        "PIX ENVIADO {name}",
        "PAG*{company}",
        "MP*{name}",
        "COMPRA CARTAO DEB {company}",
        "TRANSFERENCIA {name}",
        "{company}",
    ],
}

def generate_description(
    cat_name: str,
    tx_type: str,
    rng: random.Random,
    fake: Faker,
) -> str:
    """Generate a realistic description matching the given category."""
    if cat_name == "Outros":
        if tx_type == "INCOME":
            templates = [
                "PIX RECEBIDO {name}",
                "ESTORNO {company}",
                "REEMBOLSO {company}",
                "TRANSF MESMA TITULARIDADE",
            ]
        else:
            templates = [
                "PIX ENVIADO {name}",
                "PAG*{company}",
                "MP*{name}",
                "COMPRA CARTAO DEB {company}",
                "{company}",
            ]
    else:
        templates = DESCRIPTION_TEMPLATES.get(cat_name)
        if not templates:
            return fake.company()

    template = rng.choice(templates)
    return template.format(
        company=fake.company().upper(),
        name=fake.name().upper(),
        last_name=fake.last_name().upper(),
        city=fake.city().upper(),
        street=fake.street_name().upper(),
        word=fake.word().upper(),
    )

def generate_canonical_ledger(seed: int = SEED) -> dict[str, list[dict[str, str]]]:
    """Generate deterministic users, accounts, categories, and transactions in pt_BR/BRL."""
    rng = random.Random(seed)
    fake = Faker("pt_BR")
    fake.seed_instance(seed)

    users: list[dict[str, str]] = []
    accounts: list[dict[str, str]] = []
    categories: list[dict[str, str]] = []
    transactions: list[dict[str, str]] = []

    default_categories = [
        ("Salário", "INCOME"),
        ("Freelance", "INCOME"),
        ("Outros", "INCOME"),
        ("Alimentação", "EXPENSE"),
        ("Transporte", "EXPENSE"),
        ("Moradia", "EXPENSE"),
        ("Lazer", "EXPENSE"),
        ("Saúde", "EXPENSE"),
        ("Outros", "EXPENSE")
    ]

    for u_idx in range(NUM_USERS):
        user_id = deterministic_uuid(rng)
        users.append(
            {
                "id": user_id,
                "name": fake.name(),
                "email": f"user{u_idx + 1}@example.com",
            }
        )

        user_accounts = []
        for acc_name, acc_type, init_bal in [
            ("Conta Corrente", "CHECKING", Decimal("2500.00")),
            ("Cartão de Crédito", "CREDIT", Decimal("0.00")),
        ]:
            acc_id = deterministic_uuid(rng)
            row = {
                "id": acc_id,
                "user_id": user_id,
                "name": acc_name,
                "type": acc_type,
                "initial_balance": f"{init_bal:.2f}",
                "currency": "BRL",
            }
            accounts.append(row)
            user_accounts.append(acc_id)

        user_cats: dict[str, list[tuple[str, str]]] = {"INCOME": [], "EXPENSE": []}
        for cat_name, cat_type in default_categories:
            cat_id = deterministic_uuid(rng)
            categories.append(
                {
                    "id": cat_id,
                    "user_id": user_id,
                    "name": cat_name,
                    "type": cat_type,
                }
            )
            user_cats[cat_type].append((cat_id, cat_name))

        for t_idx in range(TX_PER_USERS):
            tx_type = "INCOME" if rng.random() < 0.15 else "EXPENSE"
            amount_cents = (
                rng.randint(150000, 800000)
                if tx_type == "INCOME"
                else rng.randint(1000, 60000)
            )
            amount = Decimal(amount_cents) / Decimal(100)
            tx_date = START_DATE + timedelta(days=rng.randint(0, 364))
            account_id = rng.choice(user_accounts)
            category_id, category_name = rng.choice(user_cats[tx_type])
            description = generate_description(category_name, tx_type, rng, fake)

            dedup_raw = f"{account_id}|{tx_date.isoformat()}|{tx_type}|{amount:.2f}|{description}|{t_idx}"
            dedup_key = hashlib.sha256(dedup_raw.encode("utf-8")).hexdigest()

            transactions.append(
                {
                    "id": deterministic_uuid(rng),
                    "account_id": account_id,
                    "document_id": "",
                    "category_id": category_id,
                    "description": description,
                    "amount": f"{amount:.2f}",
                    "type": tx_type,
                    "transaction_date": tx_date.isoformat(),
                    "deduplication_key": dedup_key,
                }
            )

    return {
        "users": users,
        "accounts": accounts,
        "categories": categories,
        "transactions": transactions,
    }


def main() -> None:
    """Generate the canonical ledger, split documents, error fixtures, and manifest."""
    ledger = generate_canonical_ledger(SEED)
    files_manifest: dict[str, dict[str, object]] = {}

    # 1. Save canonical ledger tables
    for name, rows in ledger.items():
        csv_path = CANONICAL_DIR / f"{name}.csv"
        write_csv(csv_path, rows)
        files_manifest[f"canonical/{name}.csv"] = {
            "count": len(rows),
            "sha256": sha256_file(csv_path),
        }

    # Lookup map: account_id -> user_id
    acc_to_user = {acc["id"]: acc["user_id"] for acc in ledger["accounts"]}

    # Group transactions by user
    tx_by_user: dict[str, list[dict[str, str]]] = {u["id"]: [] for u in ledger["users"]}
    for tx in ledger["transactions"]:
        uid = acc_to_user[tx["account_id"]]
        tx_by_user[uid].append(tx)

    # 2. Split dev / val / test and render raw documents
    splits = split_users_deterministic(ledger["users"])
    for split_name, split_users in splits.items():
        split_dir = DOCUMENTS_DIR / split_name
        for u in split_users:
            uid = u["id"]
            user_txs = tx_by_user[uid]
            prefix = u["email"].split("@")[0]

            csv_doc = split_dir / f"{prefix}.csv"
            txt_doc = split_dir / f"{prefix}.txt"
            xlsx_doc = split_dir / f"{prefix}.xlsx"
            pdf_doc = split_dir / f"{prefix}.pdf"

            write_csv(csv_doc, user_txs)
            write_txt_statement(txt_doc, u["name"], user_txs)
            write_xlsx_statement(xlsx_doc, user_txs)
            write_pdf_statement(pdf_doc, u["name"], user_txs)

            for doc_path in (csv_doc, txt_doc, xlsx_doc, pdf_doc):
                rel = doc_path.as_posix()
                files_manifest[rel] = {
                    "count": len(user_txs),
                    "sha256": sha256_file(doc_path),
                }

    # 3. Error fixtures
    fixture_paths = generate_error_fixtures(ledger["transactions"])
    for fp in fixture_paths:
        rel = fp.relative_to(OUTPUT_DIR).as_posix()
        files_manifest[rel] = {
            "sha256": sha256_file(fp),
        }

    manifest = {
        "seed": SEED,
        "num_users": NUM_USERS,
        "total_transactions": len(ledger["transactions"]),
        "splits": {k: [u["email"] for u in v] for k, v in splits.items()},
        "files": files_manifest,
    }

    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"Dataset generated in {OUTPUT_DIR} and {DOCUMENTS_DIR} | Manifest: {manifest_path}"
    )


if __name__ == "__main__":
    main()
