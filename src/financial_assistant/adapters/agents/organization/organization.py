from pydantic import BaseModel

from financial_assistant.config import settings

groq_api_key = settings.groq_api_key
if not groq_api_key:
    raise ValueError("Missing Groq api key.")


class OrganizationAgent(BaseModel): ...
