"""Configuration for ODS Journal."""
import os
from pathlib import Path

# Project structure
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data" / "vaults"
DEFAULT_VAULT = "personal"
SUPPORTED_VAULTS = {"personal", "demo"}

# ODS API settings
ODS_BASE_URL = os.environ.get("ODS_BASE_URL", "http://localhost:4000/v1")
ODS_MODEL = os.environ.get("ODS_MODEL", "ods/current")

# Server settings
HOST = "127.0.0.1"
PORT = 5050


def get_vault_path(vault_name: str) -> Path:
    """Return the path to a vault directory, raising ValueError if unsupported."""
    if vault_name not in SUPPORTED_VAULTS:
        raise ValueError(f"Unsupported vault: {vault_name}")
    return DATA_DIR / vault_name


def get_entries_path(vault_name: str) -> Path:
    """Return the path to the entries directory for a vault."""
    if vault_name not in SUPPORTED_VAULTS:
        raise ValueError(f"Unsupported vault: {vault_name}")
    return DATA_DIR / vault_name / "entries"