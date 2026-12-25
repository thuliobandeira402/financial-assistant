import hashlib
from decimal import Decimal
from pathlib import Path

from langchain_google_genai import ChatGoogleGenerativeAI
from sqlalchemy import select

from financial_assistant.adapters.agents.organization.organization_agent import (
    build_organization_agent,
)
from financial_assistant.adapters.agents.tools.organization_tools import (
    build_organization_tools,
)
from financial_assistant.adapters.database.models import Account, Transaction, User
from financial_assistant.adapters.database.session import SessionLocal
from financial_assistant.adapters.database.transaction_repository import (
    save_transactions_fn,
)
from financial_assistant.config import settings
from financial_assistant.domain.entities.account import AccountType


def test_organization_agent_idempotent_import():
    file_path = Path("data/raw/dev/user1.csv")
    file_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()

    with SessionLocal() as session:
        with session.begin():
            user = session.scalar(
                select(User).where(User.email == "teste@exemplo.com")
            )
            if user is None:
                user = User(name="Usuário Teste", email="teste@exemplo.com")
                session.add(user)
                session.flush()

            account = session.scalar(
                select(Account).where(
                    Account.user_id == user.id,
                    Account.name == "Conta Teste",
                )
            )
            if account is None:
                account = Account(
                    user_id=user.id,
                    name="Conta Teste",
                    type=AccountType.CHECKING,
                    initial_balance=Decimal("0.00"),
                    currency="BRL",
                )
                session.add(account)
                session.flush()

            user_id = user.id
            account_id = account.id

    categorization_prompt = Path(
        "src/financial_assistant/adapters/agents/prompts/categorization_prompt.md"
    ).read_text(encoding="utf-8")

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=settings.google_api_key,
        timeout=60,
        max_retries=1,
    )

    backup_flash_35 = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash",
        api_key=settings.google_api_key,
        timeout=60,
        max_retries=1,
    )

    backup_flash_36 = ChatGoogleGenerativeAI(
        model="gemini-3.6-flash",
        api_key=settings.google_api_key,
        timeout=60,
        max_retries=1,
    )

    fallback_llms = [backup_flash_35, backup_flash_36]

    tools = build_organization_tools(
        llm=llm,
        fallback_llms=fallback_llms,
        categorization_prompt=categorization_prompt,
        save_transactions_fn=save_transactions_fn,
        user_id=user_id,
        account_id=account_id,
        file_path=str(file_path),
        file_hash=file_hash,
    )
    agent = build_organization_agent(llm=llm, tools=tools)

    # 1ª rodada: deve inserir as transações no banco
    print(">>> 1ª rodada")
    for chunk in agent.stream(
        {"messages": [("user", f"Importe o arquivo {file_path}")]},
        stream_mode="updates",
    ):
        print(chunk)

    with SessionLocal() as session:
        first_txs = session.scalars(
            select(Transaction).where(Transaction.account_id == account_id)
        ).all()
    assert len(first_txs) > 0

    # 2ª rodada: não pode duplicar nada
    print(">>> 2ª rodada")
    for chunk in agent.stream(
        {"messages": [("user", f"Importe o arquivo {file_path}")]},
        stream_mode="updates",
    ):
        print(chunk)

    with SessionLocal() as session:
        second_txs = session.scalars(
            select(Transaction).where(Transaction.account_id == account_id)
        ).all()
    assert len(second_txs) == len(first_txs)