from pathlib import Path

from langchain.agents import create_agent

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "organization_prompt.md"


def build_organization_agent(llm, tools: list):
    """Build the Organization Agent with injected LLM and authorized tools."""
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8")
    return create_agent(
        model=llm,
        tools=tools,
        system_prompt=system_prompt,
    )