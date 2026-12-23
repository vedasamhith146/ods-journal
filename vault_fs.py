"""Filesystem operations for ODS Journal vaults."""
import re
from datetime import datetime
from pathlib import Path
from config import get_vault_path, get_entries_path, DEFAULT_VAULT


def validate_date(date_str: str) -> bool:
    """Validate YYYY-MM-DD format and reject invalid dates or path traversal."""
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        return False
    if ".." in date_str:
        return False
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def save_entry(
    date_str: str,
    body: str,
    mood: str = "",
    energy: str = "",
    tags: list[str] = None,
    headline: str = "",
    closed: bool = False,
    vault_name: str = DEFAULT_VAULT,
) -> dict:
    """Save a journal entry with frontmatter and return metadata."""
    if not validate_date(date_str):
        raise ValueError(f"Invalid date: {date_str}")
    
    entries_dir = get_entries_path(vault_name)
    entries_dir.mkdir(parents=True, exist_ok=True)
    
    entry_path = entries_dir / f"{date_str}.md"
    
    # Build frontmatter
    tags_str = ", ".join(tags) if tags else ""
    frontmatter = f"""---
date: {date_str}
mood: {mood}
energy: {energy}
tags: {tags_str}
headline: {headline}
closed: {str(closed).lower()}
---

"""
    
    entry_path.write_text(frontmatter + body, encoding="utf-8")
    
    return {
        "path": str(entry_path),
        "body": body,
        "word_count": len(body.split()),
    }


def load_entry(date_str: str, vault_name: str = DEFAULT_VAULT) -> dict | None:
    """Load a journal entry, parsing frontmatter and body. Returns None if missing."""
    if not validate_date(date_str):
        return None
    
    entry_path = get_entries_path(vault_name) / f"{date_str}.md"
    if not entry_path.exists():
        return None
    
    content = entry_path.read_text(encoding="utf-8")
    
    # Parse frontmatter
    if not content.startswith("---\n"):
        return None
    
    parts = content.split("---\n", 2)
    if len(parts) < 3:
        return None
    
    frontmatter_text = parts[1]
    body = parts[2].lstrip("\n")
    
    # Parse frontmatter fields
    frontmatter = {}
    for line in frontmatter_text.strip().split("\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            frontmatter[key.strip()] = value.strip()
    
    # Convert closed to boolean
    closed = frontmatter.get("closed", "false").lower() == "true"
    
    return {
        "date": frontmatter.get("date", date_str),
        "mood": frontmatter.get("mood", ""),
        "energy": frontmatter.get("energy", ""),
        "tags": [t.strip() for t in frontmatter.get("tags", "").split(",") if t.strip()],
        "headline": frontmatter.get("headline", ""),
        "closed": closed,
        "body": body,
        "word_count": len(body.split()),
    }


def delete_entry(date_str: str, vault_name: str = DEFAULT_VAULT) -> bool:
    """Delete a journal entry file. Returns True if deleted, False otherwise."""
    if not validate_date(date_str):
        return False
    
    entry_path = get_entries_path(vault_name) / f"{date_str}.md"
    if entry_path.exists():
        entry_path.unlink()
        return True
    return False


def list_entries(vault_name: str = DEFAULT_VAULT) -> list[str]:
    """List all entry dates, sorted newest-first."""
    entries_dir = get_entries_path(vault_name)
    if not entries_dir.exists():
        return []
    
    dates = []
    for entry_path in entries_dir.glob("*.md"):
        date_str = entry_path.stem
        if validate_date(date_str):
            dates.append(date_str)
    
    return sorted(dates, reverse=True)


def append_spark(text: str, vault_name: str = DEFAULT_VAULT, timestamp: str = None) -> None:
    """Append a timestamped spark to sparks.md."""
    vault_path = get_vault_path(vault_name)
    vault_path.mkdir(parents=True, exist_ok=True)
    
    sparks_path = vault_path / "sparks.md"
    import re
    if not (isinstance(timestamp, str) and re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$", timestamp)):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    with open(sparks_path, "a", encoding="utf-8") as f:
        f.write(f"- [{timestamp}] {text}\n")


def load_sparks(vault_name: str = DEFAULT_VAULT) -> list[str]:
    """Load all sparks from sparks.md."""
    sparks_path = get_vault_path(vault_name) / "sparks.md"
    if not sparks_path.exists():
        return []
    
    content = sparks_path.read_text(encoding="utf-8")
    sparks = []
    for line in content.strip().split("\n"):
        if line.startswith("- ["):
            sparks.append(line)
    
    return sparks


def delete_spark(index: int, vault_name: str = DEFAULT_VAULT) -> bool:
    """Delete the spark at the given index. Returns True if deleted, False if out of range."""
    sparks = load_sparks(vault_name)
    if not (0 <= index < len(sparks)):
        return False
    del sparks[index]
    sparks_path = get_vault_path(vault_name) / "sparks.md"
    content = "\n".join(sparks) + "\n" if sparks else ""
    sparks_path.write_text(content, encoding="utf-8")
    return True


def load_profile(vault_name: str = DEFAULT_VAULT) -> dict:
    """Load user profile from profile.json. Returns {"name": ""} if missing."""
    import json
    profile_path = get_vault_path(vault_name) / "profile.json"
    if not profile_path.exists():
        return {"name": ""}
    
    try:
        content = profile_path.read_text(encoding="utf-8")
        return json.loads(content)
    except (json.JSONDecodeError, Exception):
        return {"name": ""}


def save_profile(profile: dict, vault_name: str = DEFAULT_VAULT) -> dict:
    """Save user profile to profile.json."""
    import json
    vault_path = get_vault_path(vault_name)
    vault_path.mkdir(parents=True, exist_ok=True)
    
    profile_path = vault_path / "profile.json"
    profile_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    
    return profile