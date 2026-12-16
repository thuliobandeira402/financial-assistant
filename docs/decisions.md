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

---

## ADR-001: Hexagonal Architecture (Ports & Adapters)
- **Status:** Implemented
- **Context:** Financial projects tend to accumulate critical business rules (calculations, dates, account consistency). Mixing these rules with SQL queries, web frameworks, or external libraries makes testing, maintenance, and swapping technologies harder.
- **Decision:** Organize the `src/financial_assistant/` package by separating responsibilities into layers with dependencies pointing inward:
  - `domain/`: pure business rules, entities, value objects, and domain exceptions. No I/O, no database, and no external dependencies.
  - `application/ports/`: contracts (interfaces) defining what the application needs from the outside world (e.g., `repositories.py`).
  - `infrastructure/` *(next stage)*: concrete implementations (adapters) of the contracts.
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
- **Why:** Not finding a record is not always a technical persistence error—the **Application / Use Case** layer decides what it means (e.g., raising an application exception, returning HTTP 404, or creating a default resource). Infrastructure errors (dropped connections, constraint violations) belong to `infrastructure/` and should only be abstracted in `application/exceptions.py` when genuinely needed.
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