from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from financial_assistant.adapters.agents.tools.organization_tools import (
    build_organization_tools,
)


class DummyLLM:
    def with_structured_output(self, schema):
        return SimpleNamespace()


@pytest.mark.parametrize(
    "filename",
    ["user1.csv", "user1.xlsx", "user1.txt", "user1.pdf"],
)
def test_extract_and_validate_all_supported_formats(filename: str):
    file_path = Path("data/raw/dev") / filename
    assert file_path.exists(), f"Arquivo não encontrado: {file_path}"

    tools = build_organization_tools(
        llm=DummyLLM(),
        fallback_llms=[],
        categorization_prompt="Categorize.",
        save_transactions_fn=lambda **kwargs: {},
        user_id=uuid4(),
        account_id=uuid4(),
        file_path=str(file_path),
        file_hash=f"hash_{filename}",
    )
    extract_tool = next(t for t in tools if t.name == "extract_and_validate_document")

    result = extract_tool.invoke({"file_name": str(file_path)})
    print(f"\n{filename}: valid={result['valid_count']}, errors={result['error_count']}")

    assert result["valid_count"] > 0