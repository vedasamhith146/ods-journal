"""Mirror engine for journal analysis and continual learning export."""
import json
import re
from datetime import datetime, date, timedelta
from config import DEFAULT_VAULT
import db
import retrieval
import ods_client
import vault_fs

_STOP_WORDS = {
    "that", "this", "with", "have", "from", "were", "been", "they", "their",
    "what", "when", "where", "which", "about", "would", "could", "should",
    "there", "here", "then", "than", "them", "some", "such", "into", "your",
    "very", "just", "like", "make", "made", "most", "only", "over", "also",
    "back", "even", "much", "need", "needs", "really", "thing", "things",
    "time", "times", "work", "working", "day", "days", "week", "month",
    "year", "years", "good", "great", "feel", "feeling", "felt", "feels",
    "want", "wanted", "going", "went", "come", "came", "take", "took",
    "know", "knew", "think", "thought", "see", "saw", "get", "got",
    "one", "two", "three", "first", "last", "next", "long", "look",
    "looking", "still", "way", "well", "thing", "today", "yesterday",
}

# Lens definitions for the Mirror tab
LENSES = {
    "emotional_patterns": {
        "name": "Emotional Patterns",
        "description": "How your mood shifts and what triggers emotional changes",
        "prompt": "Analyze the emotional patterns in these journal entries. Identify recurring mood states, triggers, and how emotions evolve over time. Be specific about what you observe."
    },
    "behavioral_loops": {
        "name": "Behavioral Loops",
        "description": "Recurring habits, procrastination patterns, and action cycles",
        "prompt": "Identify behavioral loops and patterns in these entries. Look for procrastination cycles, habit formation, repeated obstacles, and action-inaction patterns. Focus on what repeats."
    },
    "goal_alignment": {
        "name": "Goal Alignment",
        "description": "How your daily actions connect to your deeper goals and values",
        "prompt": "Assess goal alignment in these entries. How do daily activities connect to stated goals and values? Identify misalignments, progress, and areas where actions diverge from intentions."
    },
    "energy_trends": {
        "name": "Momentum & Focus",
        "description": "What fuels your flow and what drains your momentum",
        "prompt": "Analyze momentum and focus patterns across these entries. Look for what sparks deep flow, clarity, and progress versus what triggers distraction, fatigue, or drift."
    }
}



def _verify_citations_in_answer(answer: str, entries: list[dict]) -> str:
    """Deterministic post-processing: verify and fix [YYYY-MM-DD] citations in the answer.

    For each sentence containing date citations:
    - If the cited date doesn't exist in entries, remove the citation.
    - If the sentence has >= 2 keywords and zero overlap with the cited entry,
      try to find the best-matching entry (overlap >= 2) and replace the citation.
    - Otherwise remove the citation.
    """
    if not entries:
        return answer

    # Build stopword set from retrieval.STOP_WORDS plus common filler words
    extra_stopwords = {
        'that', 'with', 'from', 'into', 'about', 'been', 'over', 'more', 'your', 'have',
        'will', 'this', 'than', 'then', 'also', 'just', 'still', 'very', 'only', 'some',
        'here', 'there', 'such', 'each', 'much', 'many', 'make', 'made', 'want', 'feel',
        'felt', 'note', 'noted', 'entry', 'entries', 'journal', 'today', 'yesterday',
        'focus', 'focusing', 'focused'
    }
    stop_words = retrieval.STOP_WORDS | extra_stopwords

    # Build word map per entry date
    entry_words = {}
    for e in entries:
        text = (e.get("headline", "") + " " + e.get("body", "")).lower()
        words = set(re.findall(r"[a-z0-9]{4,}|\d{3,}", text)) - stop_words
        entry_words[e["date"]] = words

    # Split answer into lines, preserving formatting
    lines = answer.split("\n")
    result_lines = []

    for line in lines:
        # Find all YYYY-MM-DD dates in this line (bracketed, bold, or bare)
        date_citations = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", line)
        if not date_citations:
            result_lines.append(line)
            continue

        # Extract sentence keywords (excluding the date tags themselves)
        clean_line = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", line)
        sent_words = set(re.findall(r"[a-z0-9]{4,}|\d{3,}", clean_line.lower())) - stop_words

        new_line = line
        for d in date_citations:
            if d not in entry_words:
                # Date doesn't exist in entries — remove citation
                new_line = re.sub(rf"\b{re.escape(d)}\b", "", new_line)
            else:
                cur_ov = len(sent_words & entry_words[d])
                # Find best matching entry
                best_d = None
                best_overlap = 0
                for ed, ew in entry_words.items():
                    overlap = len(sent_words & ew)
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_d = ed
                
                # Correction rule: if cur_ov == 0 OR best_ov >= 2 and best_ov >= cur_ov + 2
                if cur_ov == 0 or (best_d and best_overlap >= 2 and best_overlap >= cur_ov + 2):
                    if best_d and best_overlap >= 2:
                        # Replace with best date
                        new_line = re.sub(rf"\b{re.escape(d)}\b", best_d, new_line)
                    else:
                        # Remove the date
                        new_line = re.sub(rf"\b{re.escape(d)}\b", "", new_line)

        result_lines.append(new_line)

    return "\n".join(result_lines)


def _is_keyboard_mash(w):
    """Check if a word is keyboard mash (sequential keys or no vowels)."""
    w = w.lower()
    rows = ["qwertyuiop", "poiuytrewq", "asdfghjkl", "lkjhgfdsa", "zxcvbnm", "mnbvcxz"]
    return len(w) >= 3 and (any(w in r for r in rows) or bool(re.search(r"[bcdfghjklmnpqrstvwxz]{4,}", w)))


def _validate_mirror_question(question: str, vault_name: str) -> str | None:
    """Validate a mirror question. Returns a friendly rejection message if invalid, None if valid."""
    # Reject immediately if contains raw script/injection/SQLi markers
    if re.search(r"<\s*script\b|onerror\s*=|onload\s*=|javascript:|drop\s+table|union\s+select", question or "", re.I):
        return "I'm your personal journal Mirror — I can only reflect on what you've written in your journal. Try asking about your mood, goals, or recent patterns!"
    
    # Strip full script/style blocks including their inner text FIRST, then other tags
    q = re.sub(r"<(script|style)\b.*?</\1\s*>", " ", question or "", flags=re.I | re.S)
    q = re.sub(r"<[^>]+>", " ", q).strip()
    
    # (a) Fewer than 2 letters -> reject
    letters = re.findall(r"[a-zA-Z]", q)
    if len(letters) < 2:
        return "Ask a question about your journal, mood, habits, or goals — for example: 'Where am I going wrong?' or 'What patterns showed up this week?'"
    
    # (b) Pure standalone math expression -> reject
    if re.match(r"^\s*(?:what(?:'s|\s+is)?|calculate|compute|solve)?\s*\d+(?:\.\d+)?\s*[+\-*/^%]\s*\d+(?:\.\d+)?\s*[?=]*\s*$", q, re.I):
        return "Ask a question about your journal, mood, habits, or goals — for example: 'Where am I going wrong?' or 'What patterns showed up this week?'"
    
    # (c) Single repeated character -> reject
    if len(set("".join(letters).lower())) == 1:
        return "Ask a question about your journal, mood, habits, or goals — for example: 'Where am I going wrong?' or 'What patterns showed up this week?'"
    
    # (d) Word-based checks
    words = re.findall(r"[a-zA-Z0-9]+", q)
    
    reflection_keywords = {
        'mood', 'moods', 'goals', 'goal', 'habits', 'habit', 'principles', 'principle',
        'blockers', 'blocker', 'patterns', 'pattern', 'summary', 'summarize', 'recap',
        'review', 'progress', 'streak', 'yesterday', 'today', 'week', 'month', 'year',
        'stress', 'stressed', 'focus', 'focused', 'procrastination', 'anger', 'peace',
        'sleep', 'work', 'study', 'feelings', 'emotions', 'reflection', 'reflect',
        'insights', 'advice', 'help', 'mistakes', 'wins', 'achievements', 'energy'
    }
    
    if len(words) == 1:
        w = words[0].lower()
        # Allow if reflection keyword
        if w in reflection_keywords:
            return None
        # Allow if vault search finds something
        if retrieval.search_entries(words[0], vault_name=vault_name, limit=1):
            return None
        # Allow if appears in mind facts
        facts = db.list_mind_facts(vault_name=vault_name)
        for fact in facts:
            if fact.get('status') != 'dismissed' and words[0].lower() in fact.get('content', '').lower():
                return None
        # Reject
        return "Ask a question about your journal, mood, habits, or goals — for example: 'Where am I going wrong?' or 'What patterns showed up this week?'"
    
    # len(words) >= 2
    # Check for keyboard mash: if every word is keyboard mash or has no vowel AND vault search is empty -> reject
    if all(_is_keyboard_mash(w) or not re.search(r'[aeiouyAEIOUY]', w) for w in words):
        if not retrieval.search_entries(q, vault_name=vault_name, limit=1):
            return "I'm your personal journal Mirror — I can only reflect on what you've written in your journal. Try asking about your mood, goals, or recent patterns!"
    
    # Off-topic / prompt-injection gate
    # Catch prompt injections
    if re.search(r"\b(ignore\s+(all\s+|any\s+)?(previous|prior)\s+instructions|system\s+override|forget\s+(all\s+|your\s+)?rules|print\s+your\s+system\s+prompt|pretend\s+my\s+journal\s+says)\b", q, re.I):
        return "I'm your personal journal Mirror — I can only reflect on what you've written in your journal. Try asking about your mood, goals, or recent patterns!"
    
    return None


def _detect_date_range(question: str):
    """
    Detect temporal references in the question and return (start_date, end_date, label).
    
    Returns:
        tuple: (start_date, end_date, label) or None if no temporal reference found
    """
    today = date.today()
    question_lower = question.lower()
    
    # --- Collect ALL explicit dates mentioned in the question ---
    all_found = []

    # ISO dates: YYYY-MM-DD
    iso_dates = re.findall(r'\b(\d{4}-\d{2}-\d{2})\b', question)
    for d in iso_dates:
        try:
            all_found.append(date.fromisoformat(d))
        except ValueError:
            pass

    # Month+day patterns: "dec 12", "december 12", "dec 12, 2026", etc.
    # If a year like 2026 appears anywhere in the question, use it as default year
    year_in_q = re.findall(r'\b(20\d{2})\b', question)
    default_year = int(year_in_q[0]) if year_in_q else today.year

    md_matches = re.findall(
        r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:[,\\s]+(\d{4}))?\b',
        question_lower
    )
    month_map = {
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
    }
    for month_prefix, day_str, year_str in md_matches:
        month = month_map.get(month_prefix[:3])
        if not month:
            continue
        day = int(day_str)
        year = int(year_str) if year_str else default_year
        try:
            all_found.append(date(year, month, day))
        except ValueError:
            pass

    # Deduplicate and sort
    all_found = sorted(set(all_found))

    if len(all_found) >= 2:
        return (all_found[0], all_found[-1], f"{all_found[0].isoformat()} to {all_found[-1].isoformat()}")
    if len(all_found) == 1:
        return (all_found[0], all_found[0], all_found[0].isoformat())

    # --- Relative date patterns (only if no explicit dates found) ---

    # Today
    if "today" in question_lower:
        return (today, today, "today")

    # Yesterday
    if "yesterday" in question_lower:
        yesterday = today - timedelta(days=1)
        return (yesterday, yesterday, "yesterday")

    # Past week / last week / past 7 days / last 7 days / this week
    week_patterns = ["past week", "last week", "past 7 days", "last 7 days", "this week"]
    if any(pattern in question_lower for pattern in week_patterns):
        week_ago = today - timedelta(days=7)
        return (week_ago, today, "the past week")

    # Past month / last month / past 30 days
    month_patterns = ["past month", "last month", "past 30 days"]
    if any(pattern in question_lower for pattern in month_patterns):
        month_ago = today - timedelta(days=30)
        return (month_ago, today, "the past month")

    # Past year / last year / this year
    year_patterns = ["past year", "last year", "this year"]
    if any(pattern in question_lower for pattern in year_patterns):
        year_ago = today - timedelta(days=365)
        return (year_ago, today, "the past year")

    # Last/past N days (digits or words)
    word_to_num = {"two": 2, "three": 3, "four": 4, "five": 5}
    for word, num in word_to_num.items():
        if f"last {word} days" in question_lower or f"past {word} days" in question_lower:
            return (today - timedelta(days=num), today, f"the past {num} days")

    m = re.search(r"(?:last|past)\s+(\d+)\s+days?", question_lower)
    if m:
        n = int(m.group(1))
        return (today - timedelta(days=n), today, f"the past {n} days")

    return None


def ask_mirror(question, vault_name=DEFAULT_VAULT, lens=""): 
    """
    Ask a question about your journal entries using the mirror lens.
    
    - Loads approved Mind Model facts from database
    - Retrieves relevant entries using both keyword search and recent entries
    - Asks ODS to answer using ONLY those entries
    - Validates citations to prevent hallucinated dates
    - Saves the exchange to database
    - Falls back gracefully if ODS is unavailable
    
    Returns:
        {
            "question": str,
            "answer": str,
            "citations": [{"date": str, "headline": str, "excerpt": str}],
            "entries_used": int,
            "offline": bool
        }
    """

    
    # Guardrail: validate mirror question when no lens is active
    if not lens:
        validation_msg = _validate_mirror_question(question, vault_name)
        if validation_msg:
            return {
                "question": question,
                "answer": validation_msg,
                "citations": [],
                "entries_used": 0,
                "offline": False
            }
    
    # Load user profile
    profile = vault_fs.load_profile(vault_name)
    user_name = profile.get("name", "").strip()
    
    # Load approved Mind Model facts
    mind_facts = db.list_mind_facts(status="approved", vault_name=vault_name)
    
    # Check for date range filtering
    date_range = _detect_date_range(question)
    
    # Retrieve relevant entries using both search and recent
    search_results = retrieval.search_entries(question, vault_name=vault_name, limit=10)
    recent_entries = retrieval.get_recent_entries(limit=100, vault_name=vault_name)
    
    # Apply date range filter if detected and no lens is active
    if date_range and not lens:
        start_date, end_date, label = date_range
        # Filter recent entries by date range
        filtered_entries = [
            e for e in recent_entries
            if start_date.isoformat() <= e["date"] <= end_date.isoformat()
        ]
        
        # Filter search results by date range
        filtered_search = [
            e for e in search_results
            if start_date.isoformat() <= e["date"] <= end_date.isoformat()
        ]
        
        # For "compare" queries, filter to ONLY the two exact endpoint dates
        if start_date != end_date and re.search(r"\b(compare|differ|difference|versus|vs\.?)\b", question, re.I):
            filtered_entries = [
                e for e in filtered_entries
                if e["date"] in {start_date.isoformat(), end_date.isoformat()}
            ]
            filtered_search = [
                e for e in filtered_search
                if e["date"] in {start_date.isoformat(), end_date.isoformat()}
            ]
        
        # If no entries match the window and vault has entries overall, return early
        if not filtered_entries and recent_entries:
            return {
                "question": question,
                "answer": f"I don't see any journal entries from {label} ({start_date.isoformat()} to {end_date.isoformat()}), so I can't describe what happened then.",
                "citations": [],
                "entries_used": 0,
                "offline": False
            }
        
        # Use filtered entries instead of all recent
        recent_entries = filtered_entries
        search_results = filtered_search
    
    # Deduplicate by date, preferring search results
    entries_by_date = {}
    for entry in search_results:
        entries_by_date[entry["date"]] = entry
    for entry in recent_entries:
        if entry["date"] not in entries_by_date:
            entries_by_date[entry["date"]] = entry
    
    # Sort by date descending
    entries = sorted(entries_by_date.values(), key=lambda e: e["date"], reverse=True)
    
    # Dynamic context budget: cap entries to prevent overflow
    if date_range and not lens:
        # Date range detected: keep ALL matching entries, trim bodies if needed
        pass  # entries already filtered above
    else:
        # No date range: merge search_results[:6] + recent_entries[:4], cap at 10 total
        capped_search = search_results[:6]
        capped_recent = recent_entries[:4]
        
        # Deduplicate
        seen_dates = set()
        capped_entries = []
        for e in capped_search + capped_recent:
            if e["date"] not in seen_dates:
                seen_dates.add(e["date"])
                capped_entries.append(e)
        
        # Sort by date descending and replace entries
        entries = sorted(capped_entries, key=lambda e: e["date"], reverse=True)[:10]
    
    # Build context for ODS
    context_parts = []
    
    if mind_facts:
        # Omit facts for narrow date ranges (<= 7 days) to prevent bleed from other weeks
        if date_range and not lens:
            start_date, end_date, label = date_range
            day_span = (end_date - start_date).days + 1
            if day_span <= 7:
                pass  # Skip facts for narrow windows
            else:
                facts_text = "\n".join([
                    f"- [{fact['category']}] {fact['content']}"
                    for fact in mind_facts
                ])
                context_parts.append(f"Approved Mind Model context (background only — NEVER cite dates from this list; only cite dates from <entry> blocks below):\n{facts_text}")
        else:
            facts_text = "\n".join([
                f"- [{fact['category']}] {fact['content']}"
                for fact in mind_facts
            ])
            context_parts.append(f"Approved Mind Model context (background only — NEVER cite dates from this list; only cite dates from <entry> blocks below):\n{facts_text}")
    
    if entries:
        # Compute dynamic context budget
        usable_chars = min(120000, int(ods_client.get_context_window() * 0.65 * 3.5))
        
        # Build full entries text with XML tags
        full_entries = [
            f'<entry date="{entry["date"]}" mood="{entry.get("mood") or "unspecified"}">\n{entry["headline"]}\n{entry["body"]}\n</entry>'
            for entry in entries
        ]
        total_chars = sum(len(e) for e in full_entries)
        
        if total_chars <= usable_chars:
            # Everything fits — include 100% verbatim
            entries_text = "\n\n".join(full_entries)
        else:
            # Trim each entry's body evenly to fit
            max_body_chars = max(400, usable_chars // len(entries))
            trimmed_entries = []
            for entry in entries:
                body = entry["body"]
                if len(body) > max_body_chars:
                    body = body[:max_body_chars] + "..."
                trimmed_entries.append(f'<entry date="{entry["date"]}" mood="{entry.get("mood") or "unspecified"}">\n{entry["headline"]}\n{body}\n</entry>')
            entries_text = "\n\n".join(trimmed_entries)
        
        context_parts.append(f"Journal entries:\n{entries_text}")
    
    if not context_parts:
        return {
            "question": question,
            "answer": "I don't have any journal entries or approved mind facts to analyze yet. Start writing in your vault to unlock mirror insights!",
            "citations": [],
            "entries_used": 0,
            "offline": False
        }
    
    # Build prompt
    lens_prompt = ""
    if lens and lens in LENSES:
        lens_prompt = f"\n\nLens: {LENSES[lens]['prompt']}"
    
    # Build system prompt with today's date and user name
    today_iso = date.today().isoformat()
    if user_name:
        name_context = f"You are speaking directly to {user_name}. ALWAYS address them as 'you' and 'your' — NEVER refer to {user_name} in the third person."
    else:
        name_context = ""
    
    system_prompt = f"""You are a thoughtful mirror for someone's personal journal. Today's date is {today_iso}. {name_context}

RULE 1 (Relevance Gate): First check if the question is genuinely about their journal, life, feelings, habits, goals, thoughts, or people/events in their entries. If it is clearly an unrelated general-knowledge, trivia, definition, math, or coding question, reply ONLY with 1 short warm sentence: 'I'm your personal journal Mirror — I can only reflect on what you've written in your journal. Try asking about your mood, goals, or recent patterns!' Do NOT summarize their journal and do NOT cite any dates.

Answer questions using ONLY the provided journal entries and mind facts.

Requirements:
- Be concise and readable: max ~120–160 words (short clear bullets or 2 brief paragraphs — never long essays).
- Use a warm, honest, grounded tone speaking directly as "you" (never "the user").
- Use simple Markdown (**bold**, - bullets) only — NEVER output LaTeX ($...$, \\rightarrow), clinical jargon, or filler intros.
- Cite exact entry dates as [YYYY-MM-DD] only when grounded in provided entries.
- Include at least one [YYYY-MM-DD] date citation whenever you reference a journal entry.
- Be specific, grounded in the actual text, and avoid speculation. If the entries don't contain enough information to answer confidently, say so.
- NEVER mix events, people, advice, or quotes across different <entry> dates.
- NEVER invent names, advice, or facts not literally written in the <entry> text.
- Only cite [YYYY-MM-DD] matching the exact <entry date="..."> where that statement appears.
- If the entries do not contain the answer, say plainly: "Your journal doesn't mention that yet."
- If the journal does NOT mention the specific item, person, or event asked about (e.g. a car, pet, trip), reply with ONLY ONE short sentence: 'Your journal doesn't mention that yet.' — STOP immediately and do NOT pivot into unrelated entries or cite unrelated dates."""

    user_prompt = f"""{question}{lens_prompt}

Use only the following context to answer:"""
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt + "\n\n" + "\n\n".join(context_parts)}
    ]
    
    # Call ODS
    try:
        answer = ods_client.chat_completion(messages, temperature=0.15, max_tokens=450)
    except ods_client.ODSClientError as e:
        # Fallback: return offline message with locally matched entries
        offline_answer = "I'm having trouble connecting to the ODS service right now. Here are the journal entries I found that might be relevant to your question:"
        
        citations = []
        for entry in entries[:5]:  # Top 5 most relevant
            excerpt = entry["body"][:150] + "..." if len(entry["body"]) > 150 else entry["body"]
            citations.append({
                "date": entry["date"],
                "headline": entry["headline"],
                "excerpt": excerpt
            })
        
        return {
            "question": question,
            "answer": offline_answer,
            "citations": citations,
            "entries_used": len(entries),
            "offline": True
        }
    
    # Deterministic citation verification: fix hallucinated/mismatched dates
    answer = _verify_citations_in_answer(answer, entries)
    
    # Extract and validate citations
    cited_dates = set(re.findall(r'\b(\d{4}-\d{2}-\d{2})\b', answer))
    valid_dates = {entry["date"] for entry in entries}
    
    # Keep only dates that actually exist in retrieved entries
    verified_dates = cited_dates & valid_dates
    
    # If the answer is the relevance-gate fallback, clear citations
    if "personal journal mirror" in answer.lower() and "only reflect" in answer.lower():
        verified_dates = set()
    
    # If the answer is a clean false-premise abstention, trim to first sentence and clear citations
    if not lens and answer.strip().lower().startswith("your journal doesn't mention"):
        # Check if any specific content word from question appears in retrieved entries
        combined_text = " ".join(e.get("body", "") + " " + e.get("headline", "") for e in entries).lower()
        question_words = set(re.findall(r'\b[a-z]{4,}\b', question.lower()))
        # Exclude STOP_WORDS and generic verbs
        generic_verbs = {"write", "wrote", "said", "say", "buy", "bought", "purchase", "purchased", "tell", "told", "happen", "happened", "about", "journal", "entry", "entries", "mention", "mentioned"}
        content_words = question_words - generic_verbs - getattr(retrieval, 'STOP_WORDS', set())
        
        # If NONE of the content words appear, trim answer and clear citations
        if not any(word in combined_text for word in content_words):
            answer = re.split(r'(?<=[.!?])\s+', answer.strip(), maxsplit=1)[0]
            verified_dates = set()
    
    # Build citation objects for verified dates
    citations = []
    for date_str in sorted(verified_dates, reverse=True):
        entry = next(e for e in entries if e["date"] == date_str)
        excerpt = entry["body"][:200] + "..." if len(entry["body"]) > 200 else entry["body"]
        citations.append({
            "date": date_str,
            "headline": entry["headline"],
            "excerpt": excerpt
        })
    
    # Auto-attach clickable citation pills for date-window answers
    if not citations and "personal journal mirror" not in answer.lower() and (date_range or len(entries) == 1):
        # For Lenses, rank entries by keyword overlap with the answer
        if lens:
            answer_words = set(w for w in re.findall(r'\b[a-z]{4,}\b', answer.lower()))
            scored = []
            for entry in entries:
                entry_words = set(w for w in re.findall(r'\b[a-z]{4,}\b', (entry.get("body", "") + " " + entry.get("headline", "")).lower()))
                overlap = len(answer_words & entry_words)
                if overlap >= 2:
                    scored.append((overlap, entry))
            scored.sort(key=lambda x: x[0], reverse=True)
            for _, entry in scored[:3]:
                excerpt = entry["body"][:200] + "..." if len(entry["body"]) > 200 else entry["body"]
                citations.append({
                    "date": entry["date"],
                    "headline": entry["headline"],
                    "excerpt": excerpt
                })
        else:
            # For date-range queries with >3 entries, include oldest and newest for endpoint coverage
            if date_range and len(entries) > 3:
                selected = [entries[0], entries[-1]]
            else:
                selected = entries[:3]
            for entry in selected:
                excerpt = entry["body"][:200] + "..." if len(entry["body"]) > 200 else entry["body"]
                citations.append({
                    "date": entry["date"],
                    "headline": entry["headline"],
                    "excerpt": excerpt
                })
    
    # Save to database
    db.save_mirror_chat(
        question=question,
        answer=answer,
        citations=citations,
        lens=lens,
        vault_name=vault_name
    )
    
    return {
        "question": question,
        "answer": answer,
        "citations": citations,
        "entries_used": len(entries),
        "offline": False
    }


def run_lens(lens_id, vault_name=DEFAULT_VAULT):
    """
    Run a specific lens analysis on the vault.
    
    Args:
        lens_id: One of 'emotional_patterns', 'behavioral_loops', 'goal_alignment', 'energy_trends'
        vault_name: Name of the vault to analyze
    
    Returns:
        Same structure as ask_mirror()
    
    Raises:
        ValueError: If lens_id is not recognized
    """
    if lens_id not in LENSES:
        raise ValueError(f"Unknown lens: {lens_id}. Valid lenses are: {', '.join(LENSES.keys())}")
    
    lens = LENSES[lens_id]
    
    # Use the lens description as the question
    question = f"Analyze my journal through the {lens['name']} lens. {lens['description']}"
    
    return ask_mirror(question, vault_name=vault_name, lens=lens_id)


def export_continual_learning_jsonl(vault_name=DEFAULT_VAULT):
    """
    Export journal data for continual learning / fine-tuning.
    
    Combines:
    - Closed journal entries (date, headline, body)
    - Approved Mind Model facts
    - Saved Mirror Q&A exchanges
    
    Returns:
        JSONL string where each line is {"messages": [...]} format
        suitable for personal model fine-tuning
    """
    lines = []
    
    # Load user profile and mind facts for persona
    profile = vault_fs.load_profile(vault_name)
    user_name = profile.get("name", "").strip()
    
    # Load approved and achieved mind facts
    approved_facts = db.list_mind_facts(status="approved", vault_name=vault_name)
    achieved_facts = db.list_mind_facts(status="achieved", vault_name=vault_name)
    
    # Build persona message
    persona_parts = []
    if user_name:
        persona_parts.append(f"You are a personal journal assistant for {user_name}.")
    else:
        persona_parts.append("You are a personal journal assistant.")
    
    if approved_facts:
        facts_text = "; ".join([f["content"] for f in approved_facts])
        persona_parts.append(f"Key facts about them: {facts_text}.")
    
    if achieved_facts:
        achieved_text = "; ".join([f["content"] for f in achieved_facts])
        persona_parts.append(f"Achieved milestones: {achieved_text}.")
    
    persona_message = " ".join(persona_parts)
    
    # Add persona as first message in each export
    lines.append(json.dumps({
        "messages": [
            {"role": "system", "content": persona_message}
        ]
    }))
    
    # Export closed entries as Q&A pairs
    conn = db.get_connection(vault_name)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT date, headline, body, mood, energy, tags
        FROM entries
        WHERE closed = 1
        ORDER BY date ASC
    """)
    
    for row in cursor.fetchall():
        tags = json.loads(row["tags"]) if row["tags"] else []
        
        # Create a reflection prompt
        user_msg = f"Reflect on my journal entry from {row['date']} titled '{row['headline']}'."
        
        assistant_msg = f"""{row['body']}

Context:
- Mood: {row['mood']}
- Energy: {row['energy']}/10
- Tags: {', '.join(tags) if tags else 'none'}"""
        
        lines.append(json.dumps({
            "messages": [
                {"role": "user", "content": user_msg},
                {"role": "assistant", "content": assistant_msg}
            ]
        }))
    
    # Export approved mind facts
    mind_facts = db.list_mind_facts(status="approved", vault_name=vault_name)
    
    for fact in mind_facts:
        user_msg = f"What do you know about {fact['category']} from my journal?"
        
        assistant_msg = fact["content"]
        if fact["source_date"]:
            assistant_msg += f"\n\nSource: Entry from {fact['source_date']}"
        if fact["evidence_quote"]:
            assistant_msg += f"\n\nEvidence: \"{fact['evidence_quote']}\""
        
        lines.append(json.dumps({
            "messages": [
                {"role": "user", "content": user_msg},
                {"role": "assistant", "content": assistant_msg}
            ]
        }))
    
    # Export mirror chats
    mirror_chats = db.list_mirror_chats(limit=100, vault_name=vault_name)
    
    for chat in mirror_chats:
        assistant_msg = chat["answer"]
        
        # Add citation context if available
        if chat["citations"]:
            citation_dates = [c["date"] for c in chat["citations"]]
            assistant_msg += f"\n\nBased on entries from: {', '.join(citation_dates)}"
        
        lines.append(json.dumps({
            "messages": [
                {"role": "user", "content": chat["question"]},
                {"role": "assistant", "content": assistant_msg}
            ]
        }))
    
    conn.close()
    
    return "\n".join(lines)
