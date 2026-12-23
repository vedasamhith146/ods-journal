"""Retrieval helpers for journal search and memory echo."""
import re
import json
from config import DEFAULT_VAULT
import db


# Common stop words to skip
STOP_WORDS = {
    "the", "is", "am", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could", "should",
    "may", "might", "must", "can", "shall",
    "a", "an", "and", "but", "or", "nor", "so", "yet",
    "at", "by", "for", "with", "through", "between", "under", "above", "below",
    "to", "of", "in", "out", "on", "off", "over", "into", "onto",
    "from", "up", "down", "as", "than", "then",
    "i", "you", "he", "she", "it", "we", "they",
    "me", "him", "her", "us", "them",
    "my", "your", "his", "its", "our", "their",
    "this", "that", "these", "those",
    "what", "which", "who", "whom", "whose",
    "when", "where", "why", "how",
    "all", "any", "both", "each", "few", "more", "most", "other", "some",
    "such", "no", "not", "only", "own", "same", "too", "very",
    "just", "also", "now", "here", "there",
}


def sanitize_fts_query(query):
    """
    Sanitize a query for FTS5 search.
    
    - Strips punctuation and special FTS5 characters (?, ", *, -, etc.)
    - Skips common stop words
    - Builds a safe FTS5 OR query string
    - Returns "" if no usable keywords remain
    """
    if not query or not query.strip():
        return ""
    
    # Remove special FTS5 characters and punctuation
    # Keep only alphanumeric and spaces
    cleaned = re.sub(r'[^\w\s]', ' ', query)
    
    # Split into words
    words = cleaned.split()
    
    # Filter out stop words and empty strings
    keywords = []
    for word in words:
        word_lower = word.lower()
        if word_lower not in STOP_WORDS and len(word) > 0:
            keywords.append(word)
    
    if not keywords:
        return ""
    
    # Build OR query
    return " OR ".join(keywords)


def search_entries(query, vault_name=DEFAULT_VAULT, limit=5, exclude_date=None):
    """
    Search entries using FTS5.
    
    - Uses sanitized query
    - Excludes exclude_date if given
    - Parses tags JSON back to list
    - Includes a clean short snippet
    - Returns [] if nothing matches or query is empty
    """
    sanitized = sanitize_fts_query(query)
    if not sanitized:
        return []
    
    conn = db.get_connection(vault_name)
    cursor = conn.cursor()
    
    # Build query with optional date exclusion
    if exclude_date:
        cursor.execute("""
            SELECT e.date, e.mood, e.energy, e.tags, e.headline, e.body, e.word_count, e.closed,
                   snippet(entries_fts, 2, '<mark>', '</mark>', '...', 20) as snippet
            FROM entries_fts
            JOIN entries e ON entries_fts.date = e.date
            WHERE entries_fts MATCH ? AND e.date != ?
            ORDER BY rank
            LIMIT ?
        """, (sanitized, exclude_date, limit))
    else:
        cursor.execute("""
            SELECT e.date, e.mood, e.energy, e.tags, e.headline, e.body, e.word_count, e.closed,
                   snippet(entries_fts, 2, '<mark>', '</mark>', '...', 20) as snippet
            FROM entries_fts
            JOIN entries e ON entries_fts.date = e.date
            WHERE entries_fts MATCH ?
            ORDER BY rank
            LIMIT ?
        """, (sanitized, limit))
    
    results = []
    for row in cursor.fetchall():
        # Parse tags JSON
        tags = json.loads(row["tags"]) if row["tags"] else []
        
        results.append({
            "date": row["date"],
            "mood": row["mood"],
            "energy": row["energy"],
            "tags": tags,
            "headline": row["headline"],
            "body": row["body"],
            "word_count": row["word_count"],
            "closed": bool(row["closed"]),
            "snippet": row["snippet"]
        })
    
    conn.close()
    return results


def get_recent_entries(limit=10, vault_name=DEFAULT_VAULT, exclude_date=None):
    """
    Get the latest entries from the database.
    
    Used for timeline questions like "How did my thoughts change over the past month?"
    """
    conn = db.get_connection(vault_name)
    cursor = conn.cursor()
    
    if exclude_date:
        cursor.execute("""
            SELECT date, mood, energy, tags, headline, body, word_count, closed
            FROM entries
            WHERE date != ?
            ORDER BY date DESC
            LIMIT ?
        """, (exclude_date, limit))
    else:
        cursor.execute("""
            SELECT date, mood, energy, tags, headline, body, word_count, closed
            FROM entries
            ORDER BY date DESC
            LIMIT ?
        """, (limit,))
    
    entries = []
    for row in cursor.fetchall():
        tags = json.loads(row["tags"]) if row["tags"] else []
        
        entries.append({
            "date": row["date"],
            "mood": row["mood"],
            "energy": row["energy"],
            "tags": tags,
            "headline": row["headline"],
            "body": row["body"],
            "word_count": row["word_count"],
            "closed": bool(row["closed"])
        })
    
    conn.close()
    return entries


def get_memory_echo(draft_text="", exclude_date=None, vault_name=DEFAULT_VAULT):
    """
    Find one relevant past entry using search_entries on draft_text.
    
    - Never excludes exclude_date from search (it's the current entry being written)
    - Falls back to a recent past entry if draft_text is blank or has no match
    - Extracts a clean 1-2 sentences verbatim quote
    - Returns {"date", "headline", "mood", "quote"} or None if no past entries exist
    """
    # Try to find relevant entry using search
    if draft_text and draft_text.strip():
        results = search_entries(draft_text, vault_name=vault_name, limit=1, exclude_date=exclude_date)
        if results:
            entry = results[0]
            quote = _extract_quote(entry["body"])
            return {
                "date": entry["date"],
                "headline": entry["headline"],
                "mood": entry["mood"],
                "quote": quote
            }
    
    # Fallback: get most recent entry (excluding current date if provided)
    recent = get_recent_entries(limit=1, vault_name=vault_name, exclude_date=exclude_date)
    if recent:
        entry = recent[0]
        quote = _extract_quote(entry["body"])
        return {
            "date": entry["date"],
            "headline": entry["headline"],
            "mood": entry["mood"],
            "quote": quote
        }
    
    return None


def _extract_quote(body, max_sentences=2):
    """
    Extract a clean 1-2 sentence verbatim quote from body text.
    
    Splits on sentence boundaries and takes first max_sentences sentences.
    """
    if not body:
        return ""
    
    # Split on sentence boundaries (period, exclamation, question mark followed by space or end)
    sentences = re.split(r'[.!?]+\s+', body.strip())
    
    # Take first max_sentences sentences
    quote_sentences = sentences[:max_sentences]
    
    # Rejoin with proper punctuation
    quote = ". ".join(quote_sentences)
    if quote and not quote.endswith(('.', '!', '?')):
        quote += "."
    
    return quote