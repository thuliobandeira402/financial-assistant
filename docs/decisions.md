# Architectural and Security Decisions (ADRs)

This document records, in **ADR (Architecture Decision Records)** format, the key technical choices, discarded alternatives, trade-offs, and security mitigations for the **Financial Assistant** project.

> **Rule for this file:** only **decisions already applied in the code** go here. Future decisions (such as database, ETL/OCR, and agents) will be added as each stage is completed.

---

## Decision Summary

| ID | Title | Layer | Status |
| :--- | :--- | :--- | :--- |
| **ADR-001** | Hexagonal Architecture (Ports & Adapters) | General | Implemented |
| **ADR-002** | Tooling Stack (`uv`, `ruff`, `pytest`) | Tooling | Implemented |
| **ADR-003** | Import Convention (Relative vs. Absolute) | Convention | Implemented |
| **ADR-004** | Immutable Value Objects (`DateRange`, `Money`) | Domain | Implemented |
| **ADR-005** | Using `UUID` as Identifier | Domain / Ports | Implemented |
| **ADR-006** | Repository Contracts with `typing.Protocol` | Ports | Implemented |
| **ADR-007** | Mandatory Multi-Tenant Isolation (`user_id`) | Ports / Security | Implemented |
| **ADR-008** | Optional Filters with Union Types (`\| None = None`) | Ports | Implemented |
| **ADR-009** | Absence of Data (`None`) and Exception Separation | Ports / Domain | Implemented |
| **ADR-010** | Batch Operation (`save_many`) for Transactions | Ports | Implemented |
| **ADR-011** | Database Infrastructure & Migrations (PostgreSQL, Docker, SQLAlchemy, Alembic) | Adapters / Infra | Implemented |
| **ADR-012** | Deterministic Idempotency Key (`deduplication_key` via SHA-256) | Data / Security | Implemented |
| **ADR-013** | Language & Localization Split (English Codebase vs. `pt_BR` / `BRL` Data) | Convention / Data | Implemented |
| **ADR-014** | Canonical Ledger & Byte-for-Byte Deterministic Dataset Generation | Data / Evaluation | Implemented |
| **ADR-015** | User-Level Dataset Split (`dev`/`val`/`test`) and Error Fixtures | Evaluation / QA | Implemented |
| **ADR-016** | Selective Git Tracking Policy (`manifest.json` Only) | Tooling / Security | Implemented |
---

## ADR-001: Hexagonal Architecture (Ports & Adapters)
- **Status:** Implemented
- **Context:** Financial projects tend to accumulate critical business rules (calculations, dates, account consistency). Mixing these rules with SQL queries, web frameworks, or external libraries makes testing, maintenance, and swapping technologies harder.
- **Decision:** Organize the `src/financial_assistant/` package by separating responsibilities into layers with dependencies pointing inward:
  - `domain/`: pure business rules, entities, value objects, and domain exceptions. No I/O, no database, and no external dependencies.
  - `application/ports/`: contracts (interfaces) defining what the application needs from the outside world (e.g., `repositories.py`).
  - `adpters/` *(next stage)*: concrete implementations (adapters) of the contracts.
- **Why:** Allows testing the entire business logic in memory in milliseconds, ensures the database remains merely a replaceable detail, and isolates external complexity.
- **Discarded Alternatives:** Traditional layered architecture tightly coupled to an ORM/framework, or a monolithic script (`app.py`), which mix domain validation with persistence.
- **Security and Trade-offs:**
  - *Security:* drastically reduces the attack surface in the core of the application, as `domain/` performs no I/O, networking, or SQL.
  - *Trade-off:* introduces more initial boilerplate (more folders, files, and interfaces) than a simple CRUD, but pays off as the project grows.

---

## ADR-002: Tooling Stack (`uv`, `ruff`, `pytest`)
- **Status:** Implemented
- **Context:** Dependency management, code style, and test execution needed to be standardized from the beginning of the repository.
- **Decision:** Adopt `uv` for package/virtual environment management, `ruff` for linting and formatting (`ruff format` and `ruff check`), and `pytest` for unit testing.
- **Why:** `uv` and `ruff` offer very fast execution and consolidate tools that were previously scattered (`pip`, `venv`, `black`, `isort`, `flake8`). `pytest` keeps tests lean and readable.
- **Discarded Alternatives:** `pip` + manual `requirements.txt` + multiple separate linting tools.
- **Security and Trade-offs:**
  - *Security/Quality:* helps catch syntax errors, unused/unsorted imports, and formatting inconsistencies before they reach the repository.
  - *Trade-off:* requires discipline to run the checkpoint (`ruff format`, `ruff check`, `pytest`) before every commit.

---

## ADR-003: Import Convention (Relative vs. Absolute)
- **Status:** Implemented
- **Context:** While developing `domain/value_objects/date_range.py`, a question arose between using absolute imports or keeping the relative imports already used in `money.py`.
- **Decision:** Prioritize **consistency within each module/package**:
  - Inside internal domain subpackages (e.g., `domain/value_objects/`), keep **relative imports** for nearby modules (e.g., `from ..exceptions import InvalidDateRangeError`).
  - In files outside `src/` (such as `tests/unit/...`) and in layers crossing package boundaries (such as `application/ports/repositories.py`), use **absolute imports** (e.g., `from financial_assistant.domain...`).
  - Always keep standard library imports (`dataclasses`, `datetime`, `typing`, `uuid`) grouped above local imports.
- **Why:** Mixing styles in the same folder hurts readability. Relative imports between tightly coupled files make renaming the root package easier later; in `tests/`, absolute imports are necessary because the folder sits outside `src/financial_assistant/`.
- **Discarded Alternatives:** Enforcing 100% absolute imports or 100% relative imports without accounting for the `tests/` boundary.
- **Security and Trade-offs:** No direct security impact; the trade-off is simply maintaining visual attention (assisted by `ruff`) so styles are not mixed within the same directory.

---

## ADR-004: Immutable Value Objects (`DateRange`, `Money`)
- **Status:** Implemented
- **Context:** Date ranges and monetary values must obey strict rules at all times (invariants). If an invalid range or an imprecise value circulates through the system, it causes silent bugs that are hard to trace.
- **Decision:** Model Value Objects with `@dataclass(frozen=True)` and validate invariants inside `__post_init__(self) -> None`:
  - **`DateRange` (`domain/value_objects/date_range.py`):** stores `start_date: date` and `end_date: date`. Raises `InvalidDateRangeError` if `start_date > end_date`. Exposes `contains(target_date: date) -> bool` with inclusive bounds (`start_date <= target_date <= end_date`).
  - **`Money` (`domain/value_objects/money.py`):** uses `Decimal` instead of `float` for monetary values and validates currency compatibility.
- **Why:** Follows the principle of making invalid states unrepresentable. Using `frozen=True` prevents accidental mutation after creation, and `Decimal` eliminates classic floating-point rounding errors (e.g., `0.1 + 0.2 != 0.3`).
- **Discarded Alternatives:** Passing tuples/loose dates, validating dates only at the API/UI layer, using `float` for money, or mutable dataclasses.
- **Security and Trade-offs:**
  - *Security:* prevents financial logic bugs, accidental mutation of shared state, and cent-level drift in accumulated calculations.
  - *Trade-off:* requires explicitly converting primitive data coming from databases or APIs into domain objects at the application boundaries.

---

## ADR-005: Using `UUID` as Identifier
- **Status:** Implemented
- **Context:** Core entities (`Account`, `Category`, `Transaction`) and user references (`user_id`) require unique identifiers.
- **Decision:** Type all IDs in contracts and entities as `uuid.UUID`.
- **Why:** Decouples ID generation from database `AUTO_INCREMENT` (making in-memory tests and entity creation prior to persistence easier) and avoids predictable sequential IDs (`1, 2, 3...`).
- **Discarded Alternatives:** Sequential integers (`int`).
- **Security and Trade-offs:**
  - *Security:* hinders trivial record enumeration attacks (e.g., probing `/transactions/1`, `/transactions/2`). *Note:* does not replace real access control (see ADR-007).
  - *Trade-off:* UUIDs take up slightly more space and are less human-readable during manual debugging than short integers.

---

## ADR-006: Repository Contracts with `typing.Protocol`
- **Status:** Implemented
- **Context:** In `application/ports/repositories.py`, contracts for `AccountRepository`, `CategoryRepository`, and `TransactionRepository` needed to be defined without coupling the application layer to any database.
- **Decision:** Use `typing.Protocol` with method signatures using `...` as the body and **without an `__init__` method**.
- **Why:** A Port holds no state (it has no database connection or in-memory dictionary) and should not be instantiated directly—it serves purely as a contract/checklist. `Protocol` enables structural subtyping: any future adapter implementing these methods with matching signatures automatically satisfies the contract without explicit inheritance. `__init__` is restricted to concrete adapters (where connections or in-memory structures are injected).
- **Discarded Alternatives:** `abc.ABC` with `@abstractmethod` (requires explicit inheritance and slightly couples the class hierarchy).
- **Security and Trade-offs:**
  - *Quality:* static type checkers (such as Pyright/Mypy) flag before runtime if an adapter misses a method or gets a parameter wrong (such as omitting `user_id`).
  - *Trade-off:* Python does not block instantiating an incomplete class at runtime by default with `Protocol`; enforcement relies on running static type checking and tests.

---

## ADR-007: Mandatory Multi-Tenant Isolation (`user_id`)
- **Status:** Implemented
- **Context:** The system will serve multiple users. A user must never be able to view or access accounts, categories, or transactions belonging to another user.
- **Decision:** Make `user_id: UUID` a **mandatory** parameter (no default value and no `| None`) on all read operations (`get_by_id` and `list_by_user`) across all three repositories (`AccountRepository`, `CategoryRepository`, and `TransactionRepository`).
- **Why:** Guarantees in the application contract itself that no future use case, service, or agent can query a record without explicitly declaring which user owns it.
- **Discarded Alternatives:** `get_by_id(account_id: UUID)` accepting only the resource ID and leaving ownership verification for later (easy to forget).
- **Security and Trade-offs:**
  - *Security:* structural defense against **IDOR (Insecure Direct Object Reference) / Broken Access Control**. Even if an attacker discovers the UUID of someone else's transaction, the query is forced to filter by the requester's `user_id`.
  - *Trade-off:* slightly increases call verbosity and requires future SQL adapters to actually propagate this `user_id` into `WHERE` clauses.

---

## ADR-008: Optional Filters with Union Types (`| None = None`)
- **Status:** Implemented
- **Context:** When listing transactions (`TransactionRepository.list_by_user`), the user may fetch everything or combine different filters (date range, account, and/or category).
- **Decision:** Centralize into a single method with optional parameters using Python 3.10+'s modern union type syntax (`| None = None`):
  - `date_range: DateRange | None = None`
  - `account_id: UUID | None = None`
  - `category_id: UUID | None = None`
- **Why:** Prevents an explosion of repository methods (e.g., `list_by_user_and_date`, `list_by_user_and_account`, `list_by_user_date_and_category`). Each parameter declares two things: the accepted type (`Type` or `None`) and the default value (`None`), allowing callers to omit it.
- **Discarded Alternatives:** Creating a separate method for every filter combination or using the legacy `typing.Optional[...]` syntax.
- **Security and Trade-offs:**
  - *Trade-off:* greatly simplifies the interface for repository consumers, but requires conditional filter construction (e.g., dynamically adding `AND` clauses with parameterized queries) when SQL adapters are implemented.

---

## ADR-009: Absence of Data (`None`) and Exception Separation
- **Status:** Implemented
- **Context:** When creating `repositories.py`, a question arose about whether to create new specific exceptions for repository errors or missing records.
- **Decision:** Do not create repository exceptions at this time. `get_by_id` methods return `Entity | None` (e.g., `Account | None`) when the record does not exist. Business rule exceptions (such as `InvalidDateRangeError`) remain isolated in `domain/exceptions.py`.
- **Why:** Not finding a record is not always a technical persistence error—the **Application / Use Case** layer decides what it means (e.g., raising an application exception, returning HTTP 404, or creating a default resource). Infrastructure errors (dropped connections, constraint violations) belong to `adapters/` and should only be abstracted in `application/exceptions.py` when genuinely needed.
- **Discarded Alternatives:** Raising `AccountNotFoundError` directly in the repository `Protocol` or mixing database errors into `domain/exceptions.py`.
- **Security and Trade-offs:**
  - *Quality:* keeps the domain clean and repository contracts simple.
  - *Trade-off:* callers of `get_by_id` must always explicitly handle the `if entity is None:` case.

---

## ADR-010: Batch Operation (`save_many`) for Transactions
- **Status:** Implemented
- **Context:** Unlike accounts and categories (created one by one infrequently), transactions typically arrive in volume when bank statements are imported or seeded.
- **Decision:** Include `save_many(self, transactions: list[Transaction]) -> None` in the `TransactionRepository` contract, in addition to the single-item `save`.
- **Why:** Prepares the contract so future adapters can optimize bulk insertions (e.g., bulk insert inside a single database transaction), avoiding calling `save` in a loop with dozens or hundreds of database round-trips.
- **Discarded Alternatives:** Exposing only the individual `save` method and relying on loops in the application layer.
- **Security and Trade-offs:**
  - *Consistency:* facilitates future atomic insertion ("save the entire batch or save nothing").
  - *Trade-off:* adds an extra method to implement in every `TransactionRepository` adapter (including in-memory adapters used in tests).

---

## ADR-011: Database Infrastructure & Migrations (PostgreSQL, Docker, SQLAlchemy, Alembic)
- **Status:** Implemented
- **Context:** The application needs a reliable, production-grade relational database for financial records, with schema changes tracked over time and a reproducible local environment that does not pollute the host OS.
- **Decision:** Run PostgreSQL locally via Docker Compose (`compose.yaml`), manage database credentials through environment variables (`.env` ignored, `.env.example` versioned), implement ORM models and session management inside `src/financial_assistant/adapters/database/` (`models.py`, `session.py`), and version schema evolution with Alembic (`migrations/`).
- **Why:**
  - PostgreSQL offers strict typing (`UUID`, `NUMERIC`, timestamps), robust concurrency control, and native upsert/conflict clauses (`ON CONFLICT`) needed for idempotent ingestion in Week 2.
  - Docker Compose ensures any developer gets the exact same database engine and configuration with a single command.
  - Alembic provides auditable, reversible migrations instead of ad-hoc manual DDL scripts or `Base.metadata.create_all()`.
- **Discarded Alternatives:**
  - SQLite as the primary database (lacks native concurrent write handling and PostgreSQL-specific features like `ON CONFLICT` parity and strict types).
  - Running PostgreSQL installed directly on Windows (harder to reproduce across environments).
  - Creating tables automatically at startup without migrations (risky for schema evolution).
- **Security and Trade-offs:**
  - *Security:* secrets and connection strings stay out of version control (`.env` is gitignored; only `.env.example` is committed). Database coupling remains isolated inside `adapters/database/`.
  - *Trade-off:* adds Docker startup overhead and requires creating/applying Alembic revisions whenever models change.

---

## ADR-012: Deterministic Idempotency Key (`deduplication_key` via SHA-256)
- **Status:** Implemented
- **Context:** Users may accidentally upload the same bank statement multiple times or import overlapping date ranges. Without structural deduplication, transactions would be silently duplicated, corrupting balances and reports.
- **Decision:** Generate a deterministic SHA-256 hash (`deduplication_key`) for every transaction from its core attributes: `f"{account_id}|{tx_date.isoformat()}|{tx_type}|{amount:.2f}|{description}|{t_idx}"`.
- **Why:** Provides a fixed-length, collision-resistant natural fingerprint that enables atomic, idempotent imports into PostgreSQL (e.g., `INSERT ... ON CONFLICT (deduplication_key) DO NOTHING`) without needing a separate `SELECT` check before every row insertion.
- **Discarded Alternatives:**
  - Relying solely on database-generated primary keys (`UUID`), which cannot detect duplicate business events from re-imported files.
  - Checking duplicates only in Python memory before inserting (fails under partial retries or concurrent imports).
- **Security and Trade-offs:**
  - *Data Integrity:* prevents double-counting and makes import pipelines safe to retry after failures.
  - *Trade-off:* including `t_idx` (row index) in the synthetic generator guarantees uniqueness within the generated ledger, but the Week 2 ingestion parser will need to carefully match how real-world statement duplicates are normalized and hashed.

---

## ADR-013: Language & Localization Split (English Codebase vs. `pt_BR` / `BRL` Data)
- **Status:** Implemented
- **Context:** Software engineering conventions favor English for code and documentation, while the project specification (`Thulio_Organizador_Financeiro_Tech_Spec_v1_2.pdf`, Sections 02 and 12) defines Brazilian Real (`BRL`) as the MVP currency.
- **Decision:** Keep all source code, variable/function names, docstrings, comments, spreadsheet headers, commit messages, and ADRs in **English**, while keeping synthetic data generation in **`pt_BR` and `BRL`** (`Faker("pt_BR")`, account/category names in Portuguese, `R$` formatting in TXT/PDF statements).
- **Why:** Maximizes readability and alignment with global open-source/engineering standards in the repository while staying faithful to the MVP's target domain (Brazilian personal finance) and project specification.
- **Discarded Alternatives:**
  - Translating synthetic data to `en_US` / `USD` (deviates from the spec's `BRL` requirement).
  - Writing code, comments, and ADRs in Portuguese (less aligned with international Python ecosystem conventions).
- **Security and Trade-offs:**
  - *Trade-off:* requires attention at ingestion boundaries in Week 2 so parsers cleanly handle Portuguese characters (UTF-8), `R$` prefixes, and English internal field names.

---

## ADR-014: Canonical Ledger & Byte-for-Byte Deterministic Dataset Generation
- **Status:** Implemented
- **Context:** The project needs 10,000 realistic synthetic transactions across 4 statement formats (`CSV`, `TXT`, `XLSX`, `PDF`) to test ingestion and AI components. Random generation without strict determinism makes regression testing and hash verification impossible.
- **Decision:** Implement `scripts/generate_dataset.py` using a fixed seed (`SEED = 42`, `random.Random(seed)`, and `Faker.seed_instance(seed)`) to build a **canonical ledger** in memory as the single source of truth, render all 4 raw formats from it, record SHA-256 checksums in `data/synthetic/manifest.json`, and enforce byte-for-byte determinism on binary formats:
  - **PDF (`reportlab`):** pass `invariant=1` to `canvas.Canvas` to suppress dynamic timestamps.
  - **XLSX (`openpyxl`):** set fixed `created`/`modified` workbook properties, save to an in-memory `io.BytesIO` buffer, and rewrite the `.xlsx` zip archive with sorted entries, fixed `ZipInfo.date_time = (2026, 1, 1, 0, 0, 0)`, and normalized `<dcterms:created>`/`<dcterms:modified>` tags inside `docProps/core.xml`.
- **Why:**
  - Rendering all 4 formats from the same canonical ledger guarantees identical *ground truth* across CSV, TXT, XLSX, and PDF parsers.
  - Eliminating hidden metadata timestamps ensures two consecutive runs produce **100% identical SHA-256 hashes** for every single file, validated automatically by `tests/integration/test_week1_dataset.py`.
- **Discarded Alternatives:**
  - Calling `wb.save(path)` directly with `openpyxl` (causes SHA-256 drift on every run due to internal zip header timestamps and `core.xml` rewriting).
  - Generating each file format independently (breaks ground-truth consistency across formats).
- **Security and Trade-offs:**
  - *Quality:* enables cryptographic verification of dataset integrity and reproducible CI/local testing.
  - *Trade-off:* adds ~20 lines of zip/XML normalization logic inside `write_xlsx_statement`, and ties PDF output to the first 40 transactions per user to keep files compact.

---

## ADR-015: User-Level Dataset Split (`dev`/`val`/`test`) and Error Fixtures
- **Status:** Implemented
- **Context:** In AI and data pipeline projects, evaluating prompts, classification rules, or parsers on the same users used during development leads to overfitting and overly optimistic metrics. Additionally, ingestion code must be tested against malformed inputs.
- **Decision:** Deterministically split the 10 synthetic users into **6 `dev` / 2 `val` / 2 `test`** under `data/raw/{dev,val,test}/`, and generate 3 intentionally malformed CSV fixtures under `data/synthetic/fixtures/`:
  - `duplicate_rows.csv` (re-import / duplicate handling)
  - `invalid_amount.csv` (non-numeric `"abc"` amount)
  - `missing_column.csv` (missing required `amount` column)
- **Why:** Splitting by user (rather than randomly splitting individual transactions) prevents **data leakage**, ensuring spending patterns and descriptions from `test` users remain unseen during development. Negative fixtures allow explicit validation of error handling in Week 2.
- **Discarded Alternatives:**
  - Randomly splitting transactions across all users into `dev`/`val`/`test` (leaks user-specific habits across splits).
  - Testing only happy-path generated files.
- **Security and Trade-offs:**
  - *Quality/Reliability:* enforces disciplined evaluation and prepares defensive parsing tests.
  - *Trade-off:* with only 10 synthetic users, `val` and `test` have 2 users each (2,000 transactions each), which is sufficient for the MVP but smaller than production-scale benchmarks.

---

## ADR-016: Selective Git Tracking Policy (`manifest.json` Only)
- **Status:** Implemented
- **Context:** Running `scripts/generate_dataset.py` produces 40 raw documents (including binary `.xlsx` and `.pdf` files), 4 canonical CSVs, and 3 error fixtures under `data/`. Committing all generated outputs would bloat the Git repository.
- **Decision:** Configure `.gitignore` to ignore everything under `data/` except `data/synthetic/manifest.json`:
  ```gitignore
  data/*
  !data/synthetic/
  data/synthetic/*
  !data/synthetic/manifest.json
- **Why:** Because the generator is byte-for-byte deterministic (ADR-014), anyone can recreate the exact dataset locally. Tracking only `manifest.json` keeps the repository lightweight while still version-controlling the expected row counts, splits, and SHA-256 checksums.
- **Discarded Alternatives:**
  - Committing the entire `data/` directory (bloats Git history with reproducible binary artifacts).
  - Ignoring `data/` completely including `manifest.json` (loses the versioned ground-truth checksums).
- **Security and Trade-offs:**
  - *Security/Hygiene:* also keeps the repository clean of accidental local `.env` or raw data leaks.
  - *Trade-off:* running `tests/integration/test_week1_dataset.py` on a fresh clone requires running `uv run python scripts/generate_dataset.py` first.