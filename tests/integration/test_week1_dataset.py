import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.generate_dataset import (
    OUTPUT_DIR,
    SEED,
    generate_canonical_ledger,
    sha256_file,
)


def test_canonical_ledger_is_deterministic() -> None:
    """Running the generator twice with the same seed must produce identical data."""
    first = generate_canonical_ledger(SEED)
    second = generate_canonical_ledger(SEED)
    assert first == second


def test_ledger_counts_and_unique_dedup_keys() -> None:
    """Verify expected row counts and uniqueness of deduplication keys."""
    ledger = generate_canonical_ledger(SEED)
    assert len(ledger["users"]) == 10
    assert len(ledger["transactions"]) == 10_000

    dedup_keys = [tx["deduplication_key"] for tx in ledger["transactions"]]
    assert len(dedup_keys) == len(set(dedup_keys))


def test_manifest_hashes_match_disk() -> None:
    """Verify that every file listed in manifest.json matches its SHA-256 on disk."""
    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    for rel_path, meta in manifest["files"].items():
        if rel_path.startswith("data/"):
            file_path = Path(rel_path)
        else:
            file_path = OUTPUT_DIR / rel_path

        assert file_path.exists(), f"Missing generated file: {file_path}"
        assert sha256_file(file_path) == meta["sha256"], f"Hash mismatch: {file_path}"
