from pathlib import Path
from typing import Protocol

from financial_assistant.application.schemas.schemas import TransactionInput


class DocumentParser(Protocol):
    def parse(self, file_path: Path) -> list[TransactionInput]:
        """Read a raw statement file and return validated transaction inputs."""
        ...
