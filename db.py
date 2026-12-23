"""SQLite database layer for the journal app."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from config import get_vault_path, DEFAULT_VAULT


def get_connection(vault_name=DEFAULT_VAULT):
    """Get SQLite connection to vault database."""
    vault_path = get_vault_path(vault_name)
    vault_path.mkdir(parents=True, exist_ok=True)
    db_path = vault_path / "journal.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(vault_name=DEFAULT_VAULT):
    """Initialize database schema."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    # Entries table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS entries (
            date TEXT PRIMARY KEY,
            mood TEXT,
            energy INTEGER,
            tags TEXT,
            headline TEXT,
            body TEXT,
            word_count INTEGER,
            closed INTEGER,
            updated_at TEXT
        )
    """)
    
    # FTS5 virtual table for full-text search
    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5(
            date UNINDEXED,
            headline,
            tags,
            body
        )
    """)
    
    # Mind facts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mind_facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            content TEXT,
            status TEXT DEFAULT 'pending',
            source_date TEXT,
            evidence_quote TEXT,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    
    # Mirror chats table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mirror_chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT,
            answer TEXT,
            citations_json TEXT,
            lens TEXT,
            created_at TEXT
        )
    """)
    
    # Commitments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS commitments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_date TEXT NOT NULL,
            text TEXT NOT NULL,
            status TEXT DEFAULT 'open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()


def upsert_entry(entry_dict, vault_name=DEFAULT_VAULT):
    """Insert or replace an entry and sync FTS index."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    # Default updated_at to UTC ISO time if missing
    if "updated_at" not in entry_dict:
        entry_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    # Ensure tags is JSON string
    if "tags" in entry_dict and isinstance(entry_dict["tags"], list):
        entry_dict["tags"] = json.dumps(entry_dict["tags"])
    
    # Ensure closed is integer
    if "closed" in entry_dict:
        entry_dict["closed"] = int(entry_dict["closed"])
    
    # INSERT OR REPLACE into entries
    cursor.execute("""
        INSERT OR REPLACE INTO entries 
        (date, mood, energy, tags, headline, body, word_count, closed, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        entry_dict.get("date"),
        entry_dict.get("mood"),
        entry_dict.get("energy"),
        entry_dict.get("tags"),
        entry_dict.get("headline"),
        entry_dict.get("body"),
        entry_dict.get("word_count"),
        entry_dict.get("closed", 0),
        entry_dict.get("updated_at")
    ))
    
    # Sync FTS: DELETE + INSERT by date
    cursor.execute("DELETE FROM entries_fts WHERE date = ?", (entry_dict.get("date"),))
    cursor.execute("""
        INSERT INTO entries_fts (date, headline, tags, body)
        VALUES (?, ?, ?, ?)
    """, (
        entry_dict.get("date"),
        entry_dict.get("headline", ""),
        entry_dict.get("tags", ""),
        entry_dict.get("body", "")
    ))
    
    conn.commit()
    conn.close()


def delete_entry(date_str: str, vault_name=DEFAULT_VAULT):
    """Delete an entry and cascade to FTS index, mind_facts, and commitments."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    # Delete from entries table
    cursor.execute("DELETE FROM entries WHERE date = ?", (date_str,))
    
    # Delete from FTS index
    cursor.execute("DELETE FROM entries_fts WHERE date = ?", (date_str,))
    
    # Handle mind_facts with comma-separated source_date
    # Skip achieved facts (never cascade-delete achieved goals!)
    # For non-achieved: remove date_str from source_date list; only delete if no surviving dates
    matching_facts = cursor.execute(
        "SELECT id, source_date, status FROM mind_facts WHERE source_date LIKE ?",
        (f"%{date_str}%",),
    ).fetchall()
    for fact in matching_facts:
        if fact["status"] == "achieved":
            continue
        dates = [d.strip() for d in fact["source_date"].split(",") if d.strip()]
        dates = [d for d in dates if d != date_str]
        if dates:
            cursor.execute("UPDATE mind_facts SET source_date = ? WHERE id = ?", (",".join(dates), fact["id"]))
        else:
            cursor.execute("DELETE FROM mind_facts WHERE id = ?", (fact["id"],))
    
    # Delete related commitments
    cursor.execute("DELETE FROM commitments WHERE source_date = ?", (date_str,))
    
    conn.commit()
    conn.close()


def add_commitment(source_date: str, text: str, vault_name=DEFAULT_VAULT) -> int:
    """Add a commitment. Skips duplicates (same normalized text + source_date with status 'open').
    Returns the commitment id (existing or new)."""
    conn = get_connection(vault_name)
    normalized = text.strip().lower()
    existing = conn.execute(
        "SELECT id FROM commitments WHERE source_date = ? AND LOWER(TRIM(text)) = ? AND status = 'open'",
        (source_date, normalized),
    ).fetchone()
    if existing:
        conn.close()
        return existing["id"]
    cur = conn.execute(
        "INSERT INTO commitments (source_date, text) VALUES (?, ?)",
        (source_date, text.strip()),
    )
    conn.commit()
    cid = cur.lastrowid
    conn.close()
    return cid


def list_commitments(status: str | None = None, vault_name=DEFAULT_VAULT) -> list[dict]:
    """List commitments ordered by source_date DESC, id DESC. Optionally filter by status."""
    conn = get_connection(vault_name)
    if status:
        rows = conn.execute(
            "SELECT * FROM commitments WHERE status = ? ORDER BY source_date DESC, id DESC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM commitments ORDER BY source_date DESC, id DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_commitment(commitment_id: int, status: str, vault_name=DEFAULT_VAULT) -> bool:
    """Update a commitment's status. Returns True if updated."""
    conn = get_connection(vault_name)
    cur = conn.execute(
        "UPDATE commitments SET status = ? WHERE id = ?",
        (status, commitment_id),
    )
    conn.commit()
    updated = cur.rowcount > 0
    conn.close()
    return updated


def get_heatmap_data(vault_name=DEFAULT_VAULT):
    """Get ordered heatmap rows for vault cards."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT date, word_count, energy, mood, closed
        FROM entries
        ORDER BY date ASC
    """)
    
    rows = []
    for row in cursor.fetchall():
        rows.append({
            "date": row["date"],
            "word_count": row["word_count"],
            "energy": row["energy"],
            "mood": row["mood"],
            "closed": bool(row["closed"])
        })
    
    conn.close()
    return rows


def get_vault_stats(vault_name=DEFAULT_VAULT):
    """Get vault statistics including streak."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    # Total entries and words
    cursor.execute("""
        SELECT COUNT(*) as total_entries, SUM(word_count) as total_words
        FROM entries
    """)
    stats_row = cursor.fetchone()
    total_entries = stats_row["total_entries"]
    total_words = stats_row["total_words"] or 0
    
    # Current streak (consecutive days ending today or most recent)
    cursor.execute("""
        SELECT date FROM entries ORDER BY date DESC
    """)
    dates = [row["date"] for row in cursor.fetchall()]
    
    current_streak = 0
    date_objs = []
    if dates:
        # Parse dates and check consecutive
        from datetime import datetime
        for d in dates:
            try:
                date_objs.append(datetime.strptime(d, "%Y-%m-%d").date())
            except ValueError:
                continue
        
        if date_objs:
            current_streak = 1
            for i in range(len(date_objs) - 1):
                if (date_objs[i] - date_objs[i + 1]).days == 1:
                    current_streak += 1
                else:
                    break
    
    # Calculate longest streak (longest consecutive-day run across all sorted entry dates)
    longest_streak = 0
    if date_objs:
        sorted_dates = sorted(date_objs)
        longest_streak = 1
        run = 1
        for i in range(1, len(sorted_dates)):
            if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
                run += 1
            else:
                run = 1
            if run > longest_streak:
                longest_streak = run
    
    conn.close()
    return {
        "total_entries": total_entries,
        "total_words": total_words,
        "current_streak": current_streak,
        "longest_streak": longest_streak
    }


def add_mind_fact(category, content, source_date=None, evidence_quote=None, vault_name=DEFAULT_VAULT):
    """Add a mind fact and return new ID."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    now = datetime.now(timezone.utc).isoformat()
    
    cursor.execute("""
        INSERT INTO mind_facts (category, content, status, source_date, evidence_quote, created_at, updated_at)
        VALUES (?, ?, 'pending', ?, ?, ?, ?)
    """, (category, content, source_date, evidence_quote, now, now))
    
    fact_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return fact_id


def add_mind_fact_source_date(fact_id: int, new_date: str, vault_name=DEFAULT_VAULT):
    """Append new_date to a fact's comma-separated source_date if not already present."""
    conn = get_connection(vault_name)
    row = conn.execute("SELECT source_date FROM mind_facts WHERE id = ?", (fact_id,)).fetchone()
    if not row:
        conn.close()
        return
    dates = [d.strip() for d in (row["source_date"] or "").split(",") if d.strip()]
    if new_date not in dates:
        dates.append(new_date)
        conn.execute("UPDATE mind_facts SET source_date = ? WHERE id = ?", (",".join(dates), fact_id))
        conn.commit()
    conn.close()


def list_mind_facts(status=None, category=None, vault_name=DEFAULT_VAULT):
    """List mind facts with optional filters."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    query = "SELECT * FROM mind_facts WHERE 1=1"
    params = []
    
    if status:
        query += " AND status = ?"
        params.append(status)
    
    if category:
        query += " AND category = ?"
        params.append(category)
    
    query += " ORDER BY created_at DESC"
    
    cursor.execute(query, params)
    
    facts = []
    for row in cursor.fetchall():
        facts.append({
            "id": row["id"],
            "category": row["category"],
            "content": row["content"],
            "status": row["status"],
            "source_date": row["source_date"],
            "evidence_quote": row["evidence_quote"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"]
        })
    
    conn.close()
    return facts


def update_mind_fact(fact_id, status=None, content=None, vault_name=DEFAULT_VAULT):
    """Update a mind fact and return updated dict or None."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    # Check if fact exists
    cursor.execute("SELECT * FROM mind_facts WHERE id = ?", (fact_id,))
    if not cursor.fetchone():
        conn.close()
        return None
    
    # Build update query
    updates = []
    params = []
    
    if status is not None:
        updates.append("status = ?")
        params.append(status)
    
    if content is not None:
        updates.append("content = ?")
        params.append(content)
    
    if updates:
        updates.append("updated_at = ?")
        params.append(datetime.now(timezone.utc).isoformat())
        params.append(fact_id)
        
        cursor.execute(f"""
            UPDATE mind_facts SET {', '.join(updates)} WHERE id = ?
        """, params)
        conn.commit()
    
    # Return updated fact
    cursor.execute("SELECT * FROM mind_facts WHERE id = ?", (fact_id,))
    row = cursor.fetchone()
    
    if row:
        result = {
            "id": row["id"],
            "category": row["category"],
            "content": row["content"],
            "status": row["status"],
            "source_date": row["source_date"],
            "evidence_quote": row["evidence_quote"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"]
        }
    else:
        result = None
    
    conn.close()
    return result


def delete_mind_fact(fact_id, vault_name=DEFAULT_VAULT):
    """Delete a mind fact by ID. Returns True if deleted, False if not found."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM mind_facts WHERE id = ?", (fact_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def save_mirror_chat(question, answer, citations, lens="", vault_name=DEFAULT_VAULT):
    """Save a mirror chat interaction."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    now = datetime.now(timezone.utc).isoformat()
    citations_json = json.dumps(citations)
    
    cursor.execute("""
        INSERT INTO mirror_chats (question, answer, citations_json, lens, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (question, answer, citations_json, lens, now))
    
    chat_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return chat_id


def list_mirror_chats(limit=20, vault_name=DEFAULT_VAULT):
    """List mirror chats with parsed citations."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT * FROM mirror_chats ORDER BY created_at DESC LIMIT ?
    """, (limit,))
    
    chats = []
    for row in cursor.fetchall():
        citations = json.loads(row["citations_json"]) if row["citations_json"] else []
        chats.append({
            "id": row["id"],
            "question": row["question"],
            "answer": row["answer"],
            "citations": citations,
            "lens": row["lens"],
            "created_at": row["created_at"]
        })
    
    conn.close()
    return chats

def delete_mirror_chat(chat_id, vault_name=DEFAULT_VAULT):
    """Delete a mirror chat by ID."""
    conn = get_connection(vault_name)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM mirror_chats WHERE id = ?", (chat_id,))
    conn.commit()
    conn.close()
