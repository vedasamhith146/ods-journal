"""Mind engine for ODS Journal - processes entries and extracts insights."""
import difflib
import json
import re
from datetime import datetime, timezone
from typing import Optional

import vault_fs
import db
import ods_client
from config import DEFAULT_VAULT

# Valid categories for mind facts
VALID_CATEGORIES = {"goal", "blocker", "principle", "project", "habit"}


def _is_duplicate_fact(content: str, existing_contents: list) -> bool:
    """Check if content is a duplicate of any existing fact.
    
    Returns True if exact substring match, Jaccard word overlap >= 0.45,
    overlap coefficient >= 0.50, or difflib.SequenceMatcher ratio >= 0.65.
    """
    STOPWORDS = {"the", "a", "an", "is", "are", "was", "were", "to", "of", "in", "on", "for", "with", "and", "or", "by", "my", "own", "this", "that", "be", "as", "at", "from", "it", "into", "within"}
    
    def normalize(text: str) -> set:
        """Normalize to lowercase alphanumeric words, filtering stopwords."""
        words = set(re.findall(r'\b[a-z0-9]+\b', text.lower()))
        return {w for w in words if w not in STOPWORDS and len(w) >= 2}
    
    content_norm = normalize(content)
    
    for existing in existing_contents:
        existing_norm = normalize(existing)
        
        # Exact substring match (case-insensitive)
        if content.lower() in existing.lower() or existing.lower() in content.lower():
            return True
        
        # Jaccard and overlap coefficient for meaningful keywords
        if content_norm and existing_norm:
            intersection = len(content_norm & existing_norm)
            union = len(content_norm | existing_norm)
            min_len = min(len(content_norm), len(existing_norm))
            
            if min_len >= 2:
                # Jaccard similarity
                if union > 0 and intersection / union >= 0.45:
                    return True
                
                # Overlap coefficient
                if intersection / min_len >= 0.50:
                    return True
        
        # SequenceMatcher ratio
        ratio = difflib.SequenceMatcher(None, content.lower(), existing.lower()).ratio()
        if ratio >= 0.65:
            return True
    
    return False


def close_day(date_str: str, vault_name: str = DEFAULT_VAULT, auto_approve: bool = False) -> dict:
    """
    Close a journal entry by analyzing it with ODS and extracting mind facts.
    
    Args:
        date_str: Date in YYYY-MM-DD format
        vault_name: Vault name (default: personal)
        auto_approve: If True, immediately approve all new facts (default: False)
    
    Returns:
        {
            "success": bool,
            "headline": str,
            "proposals": list[dict],
            "drift_alerts": list[dict],
            "error": str | None
        }
    """
    # Load the entry
    entry = vault_fs.load_entry(date_str, vault_name)
    if not entry:
        return {
            "success": False,
            "headline": "",
            "proposals": [],
            "drift_alerts": [],
            "error": f"Entry not found for {date_str}"
        }
    
    # Load ALL non-dismissed mind facts for context (approved, pending, achieved)
    all_facts = db.list_mind_facts(vault_name=vault_name)
    all_facts = [f for f in all_facts if f.get("status") != "dismissed"]
    
    # Build optional context lines (skip empty fields)
    mood_line = f"Mood: {entry['mood']}" if entry.get('mood') else ''
    energy_line = f"Energy: {entry['energy']}" if entry.get('energy') else ''
    tags_list = entry.get('tags', [])
    tags_line = f"Tags: {', '.join(tags_list)}" if tags_list else ''

    # Build prompt for ODS
    facts_context = ""
    if all_facts:
        facts_list = "\n".join([
            f"- [{f['category']}] {f['content']}" 
            for f in all_facts
        ])
        facts_context = f"\n\nALREADY SAVED MIND MODEL (DO NOT REPEAT OR REPHRASE ANY OF THESE):\n{facts_list}"
    
    prompt = f"""Analyze this journal entry and extract insights.

Entry date: {date_str}
{mood_line}
{energy_line}
{tags_line}

Entry body:
{entry['body']}
{facts_context}

Return a JSON object with:
- "headline": A concise one-line summary (max 80 chars)
- "proposals": Array of proposed mind facts, each with:
  * "category": One of: goal (concrete target/project/milestone), principle (timeless personal rule/value), habit (recurring daily/weekly behavior), blocker (recurring obstacle)
  * "content": Short, crisp, direct phrase (max 10-14 words) - NEVER write "User wants...", "The author...", or third-person commentary like "is explicitly defined as...". Example: "Win the ODS Dev Jam", "Complete CS-336 lectures by end of December"
  * "evidence_quote": Direct quote from the entry supporting this
- "drift_alerts": [] (leave empty)

Extract EVERY distinct, genuinely NEW goal, principle, habit, or blocker mentioned in the entry (whether explicitly listed or naturally implied).

CRITICAL: Put EACH distinct goal as its OWN separate proposal item — NEVER combine two separate goals into one sentence with 'and' (for example, if 5 goals are mentioned, output 5 separate 'goal' items!).
CRITICAL: Carefully scan EVERY sentence and list item in the entry — NEVER skip or drop a goal, habit, principle, or blocker, even if a goal sounds recurring (e.g. 'Call my sister every Sunday' is still a valid goal).

CRITICAL: Skip any item already covered in the ALREADY SAVED list (even with different wording). Returning [] when nothing is new is fine."""

    messages = [
        {"role": "system", "content": "You are a journal analysis assistant. Extract insights and patterns from journal entries. Always respond with valid JSON."},
        {"role": "user", "content": prompt}
    ]
    
    try:
        # Call ODS
        response_text = ods_client.chat_completion(messages, temperature=0.1, max_tokens=1500)
        
        # Parse JSON
        try:
            analysis = ods_client.extract_json(response_text)
        except ValueError as e:
            # Fallback: save entry as closed but no proposals
            _save_closed_entry(date_str, entry, "", [], [], vault_name)
            return {
                "success": True,
                "headline": "",
                "proposals": [],
                "drift_alerts": [],
                "error": f"Invalid JSON from ODS: {str(e)}"
            }
        
        # Extract fields
        headline = analysis.get("headline", "")
        proposals = analysis.get("proposals", [])
        drift_alerts = analysis.get("drift_alerts", [])
        
        # Filter proposals to valid categories
        valid_proposals = [
            p for p in proposals 
            if isinstance(p, dict) and p.get("category") in VALID_CATEGORIES
        ]
        
        # Get existing facts for duplicate detection (exclude dismissed)
        existing_facts = db.list_mind_facts(vault_name=vault_name)
        existing_facts = [f for f in existing_facts if f.get("status") != "dismissed"]
        existing_by_category = {}
        for fact in existing_facts:
            cat = fact.get("category")
            # Map "project" to "goal" when auto_approve=True
            if auto_approve and cat == "project":
                cat = "goal"
            if cat not in existing_by_category:
                existing_by_category[cat] = []
            existing_by_category[cat].append((fact["id"], fact.get("content", "")))
        
        # Save proposals as pending mind facts (skip duplicates)
        new_fact_ids = []
        for proposal in valid_proposals:
            category = proposal["category"]
            # Map project to goal when auto_approve is True
            if auto_approve and category == "project":
                category = "goal"
            content = proposal.get("content", "")
            
            # Check for duplicates in same category
            existing_contents = existing_by_category.get(category, [])
            existing_content_strings = [c for _, c in existing_contents]
            if _is_duplicate_fact(content, existing_content_strings):
                # Preserve multi-day provenance: add this date to the matched fact's source_date
                for fact_id, existing_content in existing_contents:
                    if _is_duplicate_fact(content, [existing_content]):
                        db.add_mind_fact_source_date(fact_id, date_str, vault_name=vault_name)
                        break
                continue  # Skip duplicate
            
            fact_id = db.add_mind_fact(
                category=category,
                content=content,
                source_date=date_str,
                evidence_quote=proposal.get("evidence_quote", ""),
                vault_name=vault_name
            )
            # Update status to pending
            conn = db.get_connection(vault_name)
            conn.execute(
                "UPDATE mind_facts SET status = ? WHERE id = ?",
                ("pending", fact_id)
            )
            conn.commit()
            conn.close()
            
            # Track new fact IDs for auto-approve
            new_fact_ids.append(fact_id)
            
            # Add to existing_by_category for subsequent duplicate checks
            existing_by_category.setdefault(category, []).append((fact_id, content))
        
        # Auto-approve if requested
        if auto_approve:
            for fact_id in new_fact_ids:
                db.update_mind_fact(fact_id, status="approved", vault_name=vault_name)
            # Skip drift alerts when auto_approve=True
            drift_alerts = []
        else:
            # Save drift alerts as pending mind facts with category "drift"
            for alert in drift_alerts:
                if isinstance(alert, dict):
                    fact_id = db.add_mind_fact(
                        category="drift",
                        content=alert.get("content", ""),
                        source_date=date_str,
                        evidence_quote=alert.get("evidence_quote", ""),
                        vault_name=vault_name
                    )
                    # Update status to pending
                    conn = db.get_connection(vault_name)
                    conn.execute(
                        "UPDATE mind_facts SET status = ? WHERE id = ?",
                        ("pending", fact_id)
                    )
                    conn.commit()
                    conn.close()
        
        # Save commitments
        commitments = analysis.get("commitments", [])
        if isinstance(commitments, list):
            for item in commitments:
                if isinstance(item, str) and item.strip():
                    db.add_commitment(date_str, item.strip(), vault_name=vault_name)
        
        # Save entry as closed
        _save_closed_entry(date_str, entry, headline, valid_proposals, drift_alerts, vault_name)
        
        return {
            "success": True,
            "headline": headline,
            "proposals": valid_proposals,
            "drift_alerts": drift_alerts,
            "error": None
        }
    
    except ods_client.ODSClientError as e:
        # Graceful fallback: save entry as closed but no proposals
        _save_closed_entry(date_str, entry, "", [], [], vault_name)
        return {
            "success": True,
            "headline": "",
            "proposals": [],
            "drift_alerts": [],
            "error": f"ODS error: {str(e)}"
        }


def _save_closed_entry(
    date_str: str,
    entry: dict,
    headline: str,
    proposals: list,
    drift_alerts: list,
    vault_name: str
) -> None:
    """Save entry as closed in both vault_fs and db."""
    # Update vault_fs
    vault_fs.save_entry(
        date_str,
        entry["body"],
        mood=entry["mood"],
        energy=entry["energy"],
        tags=entry["tags"],
        headline=headline,
        closed=True,
        vault_name=vault_name
    )
    
    # Update db
    db_entry = {
        "date": date_str,
        "mood": entry["mood"],
        "energy": entry["energy"],
        "tags": entry["tags"],
        "headline": headline,
        "body": entry["body"],
        "word_count": entry["word_count"],
        "closed": 1
    }
    db.upsert_entry(db_entry, vault_name)


def get_mind_model_summary(vault_name: str = DEFAULT_VAULT) -> dict:
    """
    Get summary of pending proposals and approved facts grouped by category.
    
    Args:
        vault_name: Vault name (default: personal)
    
    Returns:
        {
            "pending": {
                "goal": [...],
                "blocker": [...],
                ...
            },
            "approved": {
                "goal": [...],
                "blocker": [...],
                ...
            }
        }
    """
    # Get all facts
    all_facts = db.list_mind_facts(vault_name=vault_name)
    
    # Group by status and category
    pending = {}
    approved = {}
    
    for fact in all_facts:
        category = fact["category"]
        status = fact["status"]
        
        if status == "pending":
            if category not in pending:
                pending[category] = []
            pending[category].append(fact)
        elif status == "approved":
            if category not in approved:
                approved[category] = []
            approved[category].append(fact)
    
    return {
        "pending": pending,
        "approved": approved
    }
