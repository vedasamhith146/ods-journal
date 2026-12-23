"""
server.py — HTTP server for the ODS Journal app.

Serves the static UI and provides JSON API routes that connect every UI
button to the Python modules (vault_fs, db, retrieval, mind_engine,
mirror_engine, ods_client).

Uses only Python's built-in http.server.ThreadingHTTPServer — zero pip
installs.
"""

import io
import json
import os
import re
import sys
import threading
import zipfile
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import config
import db
import vault_fs
import retrieval
import ods_client
import mind_engine
import mirror_engine

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}


def _resolve_vault(query: dict) -> str:
    """Return the vault name from query params, defaulting to personal."""
    v = query.get("vault", [config.DEFAULT_VAULT])[0]
    if v not in config.SUPPORTED_VAULTS:
        return config.DEFAULT_VAULT
    return v


def _read_body(handler) -> dict:
    """Read and parse a JSON request body."""
    length = int(handler.headers.get("Content-Length", 0))
    if length == 0:
        return {}
    raw = handler.rfile.read(length)
    return json.loads(raw.decode("utf-8"))


def _json_response(handler, data, status=200):
    """Send a JSON response."""
    body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(body)


def _error_response(handler, message, status=400):
    _json_response(handler, {"error": message}, status)


def _safe_static_path(url_path: str) -> str | None:
    """
    Map a URL path to a file inside STATIC_DIR, blocking path traversal.
    Returns the absolute file path or None if unsafe / not found.
    """
    # Normalize and strip leading /
    clean = url_path.lstrip("/")
    if not clean:
        clean = "index.html"

    # Resolve against STATIC_DIR
    full = os.path.normpath(os.path.join(STATIC_DIR, clean))

    # Ensure the resolved path is still inside STATIC_DIR
    if not full.startswith(os.path.normpath(STATIC_DIR) + os.sep) and full != os.path.normpath(STATIC_DIR):
        return None

    if not os.path.isfile(full):
        return None

    return full


# ---------------------------------------------------------------------------
# Route handlers
# ---------------------------------------------------------------------------

def handle_health(handler, query):
    ods_status = ods_client.check_health()
    _json_response(handler, {
        "status": "ok",
        "server": "ods-journal",
        "ods": ods_status,
    })


def handle_get_entries(handler, query):
    vault = _resolve_vault(query)
    q = query.get("q", [None])[0]

    if q:
        q_clean = re.sub(r"[,]", " ", q).strip().lower()
        tokens = [t for t in q_clean.split() if t]
        all_entries = retrieval.get_recent_entries(limit=5000, vault_name=vault)
        fts_dates = {e["date"] for e in retrieval.search_entries(q, vault_name=vault, limit=50)}

        # --- Clean date-prefix matcher (runs before general text search) ---
        month_day_re = re.compile(
            r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:\s+(\d{4}))?$"
        )
        iso_prefix_re = re.compile(r"^\d{4}-\d{1,2}(?:-\d{1,2})?$")

        date_matched = []
        if month_day_re.match(q_clean):
            m = month_day_re.match(q_clean)
            typed_month = m.group(1)
            typed_day = m.group(2)
            typed_year = m.group(3)
            month_names = ["jan", "feb", "mar", "apr", "may", "jun",
                           "jul", "aug", "sep", "oct", "nov", "dec"]
            month_idx = month_names.index(typed_month)
            month_num = month_idx + 1
            for e in all_entries:
                dt = datetime.strptime(e["date"], "%Y-%m-%d")
                if dt.month != month_num:
                    continue
                if typed_year and str(dt.year) != typed_year:
                    continue
                day_str = str(dt.day)
                if day_str == typed_day:
                    date_matched.append((0, e))
                elif day_str.startswith(typed_day):
                    date_matched.append((1, e))
            date_matched.sort(key=lambda x: (x[0], -int(x[1]["date"].replace("-", ""))))
            results = [e for _, e in date_matched]
        elif iso_prefix_re.match(q_clean):
            results = [e for e in all_entries if e["date"].startswith(q_clean)]
            results.sort(key=lambda x: x["date"], reverse=True)
        else:
            # --- General text search ---
            matched = []
            for e in all_entries:
                dt = datetime.strptime(e["date"], "%Y-%m-%d")
                human_date = dt.strftime("%b %d %B %Y")
                human_date_short = dt.strftime("%b %d")
                haystack = f"{e['date']} {human_date} {human_date_short} {e.get('mood','')} {e.get('headline','')} {e.get('body','')}".lower()

                if all(tok in haystack for tok in tokens):
                    if e["date"] in fts_dates:
                        tier = 0
                    elif all(re.search(r"\b" + re.escape(tok), haystack) for tok in tokens):
                        tier = 1
                    else:
                        tier = 2
                    matched.append((tier, e))

            matched.sort(key=lambda x: (x[0], -int(x[1]["date"].replace("-", ""))))
            results = [e for _, e in matched]
    else:
        results = retrieval.get_recent_entries(limit=5000, vault_name=vault)

    _json_response(handler, {"entries": results, "vault": vault})


def handle_get_entry(handler, query, entry_date):
    vault = _resolve_vault(query)
    entry = vault_fs.load_entry(entry_date, vault_name=vault)
    if entry is None:
        _error_response(handler, f"No entry for {entry_date}", 404)
        return
    _json_response(handler, {"entry": entry, "vault": vault})


def handle_delete_entry(handler, query, entry_date):
    vault = _resolve_vault(query)
    
    # Validate date
    if not vault_fs.validate_date(entry_date):
        _error_response(handler, f"Invalid date: {entry_date}")
        return
    
    # Delete from vault_fs (markdown)
    vault_fs.delete_entry(entry_date, vault_name=vault)
    
    # Delete from db (SQLite with cascade)
    db.delete_entry(entry_date, vault_name=vault)
    
    _json_response(handler, {"ok": True, "date": entry_date, "vault": vault})


def handle_post_entry(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)

    entry_date = body.get("date", date.today().isoformat())
    text = body.get("text", "") or body.get("body", "")
    mood = body.get("mood", "")
    energy = body.get("energy", "")
    tags = body.get("tags", [])
    headline = body.get("headline", "")
    closed = body.get("closed", False)

    if not text.strip():
        _error_response(handler, "Entry text is required")
        return

    # Validate date
    if not vault_fs.validate_date(entry_date):
        _error_response(handler, f"Invalid date: {entry_date}", 400)
        return

    # Save to vault_fs (markdown)
    vault_fs.save_entry(
        entry_date,
        text,
        mood=mood,
        energy=energy,
        tags=tags,
        headline=headline,
        closed=closed,
        vault_name=vault
    )

    # Save to db (SQLite)
    entry_dict = {
        "date": entry_date,
        "mood": mood,
        "energy": energy,
        "tags": tags,
        "headline": headline,
        "body": text,
        "word_count": len(text.split()),
        "closed": 1 if closed else 0
    }
    db.upsert_entry(entry_dict, vault)

    _json_response(handler, {"ok": True, "date": entry_date, "vault": vault})


def handle_get_sparks(handler, query):
    vault = _resolve_vault(query)
    sparks = vault_fs.load_sparks(vault)
    _json_response(handler, {"sparks": sparks, "vault": vault})


def handle_post_spark(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    text = body.get("text", "").strip()

    if not text:
        _error_response(handler, "Spark text is required")
        return

    timestamp = body.get("timestamp")
    vault_fs.append_spark(text, vault, timestamp=timestamp)
    _json_response(handler, {"ok": True, "vault": vault})


def handle_delete_spark(handler, query, spark_index):
    vault = _resolve_vault(query)
    vault_fs.delete_spark(int(spark_index), vault_name=vault)
    _json_response(handler, {"ok": True, "vault": vault})


def handle_echo(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    draft_text = body.get("draft_text", "")
    exclude_date = body.get("exclude_date")

    if not draft_text.strip():
        _error_response(handler, "draft_text is required")
        return

    results = retrieval.get_memory_echo(draft_text=draft_text, exclude_date=exclude_date, vault_name=vault)
    _json_response(handler, {"echoes": results, "vault": vault})


def handle_close_today(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    entry_date = body.get("date", date.today().isoformat())
    background = body.get("background", False)

    if background:
        # Load entry and save immediately with closed=True
        entry = vault_fs.load_entry(entry_date, vault_name=vault)
        
        # If no entry exists, return error
        if not entry:
            _error_response(handler, "Write something before closing the day", 400)
            return
        
        # If already closed, return immediately without spawning background thread
        if entry.get("closed"):
            _json_response(handler, {
                "ok": True,
                "already_closed": True,
                "stats": db.get_vault_stats(vault_name=vault),
                "vault": vault
            })
            return
        
        vault_fs.save_entry(
            entry_date,
            entry.get("body", ""),
            mood=entry.get("mood", ""),
            energy=entry.get("energy", ""),
            tags=entry.get("tags", []),
            headline=entry.get("headline", ""),
            closed=True,
            vault_name=vault
        )
        db.upsert_entry({"date": entry_date, "mood": entry.get("mood", ""), "energy": entry.get("energy", ""), "tags": entry.get("tags", []), "headline": entry.get("headline", ""), "body": entry.get("body", ""), "word_count": len(entry.get("body", "").split()), "closed": 1}, vault_name=vault)

        # Start background thread for mind_engine.close_day
        def _background_close():
            try:
                mind_engine.close_day(date_str=entry_date, vault_name=vault, auto_approve=True)
            except Exception:
                pass  # Background errors never crash the server

        thread = threading.Thread(target=_background_close, daemon=True)
        thread.start()

        _json_response(handler, {
            "ok": True,
            "background": True,
            "stats": db.get_vault_stats(vault_name=vault),
            "vault": vault
        })
    else:
        # Synchronous close (existing behavior)
        try:
            result = mind_engine.close_day(date_str=entry_date, vault_name=vault)
            _json_response(handler, {"ok": True, "result": result, "vault": vault})
        except Exception as e:
            _error_response(handler, f"Close day failed: {e}", 500)


def handle_get_mind_model(handler, query):
    vault = _resolve_vault(query)
    facts = db.list_mind_facts(vault_name=vault)
    _json_response(handler, {"facts": facts, "vault": vault})


def handle_patch_mind_model(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)

    fact_id = body.get("id")
    action = body.get("action")  # approve, edit, dismiss
    new_text = body.get("text")

    if not fact_id or not action:
        _error_response(handler, "id and action are required")
        return

    if action == "approve":
        db.update_mind_fact(fact_id, status="approved", vault_name=vault)
    elif action == "dismiss":
        db.update_mind_fact(fact_id, status="dismissed", vault_name=vault)
    elif action == "edit":
        if not new_text:
            _error_response(handler, "text is required for edit action")
            return
        db.update_mind_fact(fact_id, content=new_text, status="approved", vault_name=vault)
    elif action == "achieve":
        db.update_mind_fact(fact_id, status="achieved", vault_name=vault)
    elif action == "delete":
        db.delete_mind_fact(fact_id, vault_name=vault)
    else:
        _error_response(handler, f"Unknown action: {action}")
        return

    _json_response(handler, {"ok": True, "vault": vault})


def handle_mirror_history(handler, query):
    vault = _resolve_vault(query)
    chats = db.list_mirror_chats(vault_name=vault)
    _json_response(handler, {"chats": chats, "vault": vault})


def handle_delete_mirror_chat(handler, query, chat_id):
    vault = _resolve_vault(query)
    db.delete_mirror_chat(int(chat_id), vault_name=vault)
    _json_response(handler, {"ok": True, "id": int(chat_id), "vault": vault})


def handle_mirror_ask(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    question = body.get("question", "").strip()

    if not question:
        _error_response(handler, "question is required")
        return

    try:
        result = mirror_engine.ask_mirror(question=question, vault_name=vault)
        _json_response(handler, {"ok": True, "result": result, "vault": vault})
    except Exception as e:
        _error_response(handler, f"Mirror ask failed: {e}", 500)


def handle_mirror_lens(handler, query, lens_id):
    vault = _resolve_vault(query)

    if lens_id not in mirror_engine.LENSES:
        _error_response(handler, f"Unknown lens: {lens_id}", 404)
        return

    try:
        result = mirror_engine.run_lens(lens_id=lens_id, vault_name=vault)
        _json_response(handler, {"ok": True, "result": result, "vault": vault})
    except Exception as e:
        _error_response(handler, f"Lens application failed: {e}", 500)


def handle_vault_stats(handler, query):
    vault = _resolve_vault(query)
    stats = db.get_vault_stats(vault_name=vault)
    heatmap = db.get_heatmap_data(vault_name=vault)
    _json_response(handler, {"stats": stats, "heatmap": heatmap, "vault": vault})


def handle_get_profile(handler, query):
    vault = _resolve_vault(query)
    profile = vault_fs.load_profile(vault)
    _json_response(handler, {"profile": profile, "vault": vault})


def handle_post_profile(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    name = body.get("name", "").strip()
    profile = vault_fs.save_profile({"name": name}, vault)
    _json_response(handler, {"ok": True, "profile": profile, "vault": vault})


def handle_vault_backup(handler, query):
    vault = _resolve_vault(query)

    # Build an in-memory zip archive of clean human-readable files only
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # Add all entries from vault_fs
        entries = vault_fs.list_entries(vault)
        entries_path = config.get_entries_path(vault)
        for entry_date in entries:
            md_file = entries_path / f"{entry_date}.md"
            if md_file.exists():
                zf.writestr(f"entries/{entry_date}.md", md_file.read_text(encoding="utf-8"))

        # Add sparks (one per line)
        sparks = vault_fs.load_sparks(vault)
        if sparks:
            sparks_content = "\n".join(sparks) + "\n"
            zf.writestr("sparks.md", sparks_content)

        # Add mind_model.md (grouped under ## Category headings)
        facts = db.list_mind_facts(vault_name=vault)
        if facts:
            by_category = {}
            for fact in facts:
                cat = fact.get("category") or "Uncategorized"
                by_category.setdefault(cat, []).append(fact)
            lines = []
            for cat in sorted(by_category):
                lines.append(f"## {cat}")
                for fact in by_category[cat]:
                    lines.append(f"- {fact['content']}")
                lines.append("")
            zf.writestr("mind_model.md", "\n".join(lines).rstrip() + "\n")

    buffer.seek(0)
    zip_bytes = buffer.read()

    handler.send_response(200)
    handler.send_header("Content-Type", "application/zip")
    handler.send_header("Content-Disposition", f'attachment; filename="{vault}-backup.zip"')
    handler.send_header("Content-Length", str(len(zip_bytes)))
    handler.end_headers()
    handler.wfile.write(zip_bytes)


def handle_vault_export_jsonl(handler, query):
    vault = _resolve_vault(query)

    try:
        jsonl_text = mirror_engine.export_continual_learning_jsonl(vault)
    except Exception as e:
        _error_response(handler, f"Export failed: {e}", 500)
        return

    body = jsonl_text.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def handle_get_commitments(handler, query):
    vault = _resolve_vault(query)
    status = query.get("status", [None])[0]
    commitments = db.list_commitments(status=status, vault_name=vault)
    _json_response(handler, {"commitments": commitments, "vault": vault})


def handle_post_commitment(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    text = body.get("text", "").strip()
    source_date = body.get("source_date", date.today().isoformat())

    if not text:
        _error_response(handler, "Commitment text is required")
        return

    cid = db.add_commitment(source_date, text, vault_name=vault)
    _json_response(handler, {"ok": True, "id": cid, "vault": vault})


def handle_patch_commitment(handler, query):
    vault = _resolve_vault(query)
    body = _read_body(handler)
    cid = body.get("id")
    status = body.get("status")

    if status not in ("open", "done", "missed", "skipped"):
        _error_response(handler, f"Invalid status: {status}")
        return

    db.update_commitment(cid, status, vault_name=vault)
    _json_response(handler, {"ok": True, "vault": vault})


def handle_clear_demo(handler, query):
    # Safety check: only allow clearing demo vault
    vault = query.get("vault", ["demo"])[0]
    if vault == "personal":
        _error_response(handler, "Only the demo vault can be cleared", 403)
        return

    try:
        # Remove demo vault directory and database
        import shutil
        vault_path = config.get_vault_path(vault)
        if vault_path.exists():
            shutil.rmtree(vault_path)
        
        # Reinitialize empty demo vault
        db.init_db(vault)
        _json_response(handler, {"ok": True, "vault": vault})
    except Exception as e:
        _error_response(handler, f"Clear vault failed: {e}", 500)


# ---------------------------------------------------------------------------
# Route table
# ---------------------------------------------------------------------------

ROUTES = [
    ("GET", re.compile(r"^api/health$"), handle_health),
    ("GET", re.compile(r"^api/entries$"), handle_get_entries),
    ("POST", re.compile(r"^api/entries$"), handle_post_entry),
    ("GET", re.compile(r"^api/entries/([\d-]+)$"), handle_get_entry),
    ("GET", re.compile(r"^api/sparks$"), handle_get_sparks),
    ("POST", re.compile(r"^api/sparks$"), handle_post_spark),
    ("DELETE", re.compile(r"^api/sparks/(\d+)$"), handle_delete_spark),
    ("POST", re.compile(r"^api/echo$"), handle_echo),
    ("POST", re.compile(r"^api/close-today$"), handle_close_today),
    ("GET", re.compile(r"^api/mind-model$"), handle_get_mind_model),
    ("PATCH", re.compile(r"^api/mind-model$"), handle_patch_mind_model),
    ("POST", re.compile(r"^api/mind-model$"), handle_patch_mind_model),  # fallback
    ("GET", re.compile(r"^api/mirror/history$"), handle_mirror_history),
    ("DELETE", re.compile(r"^api/mirror/history/(\d+)$"), handle_delete_mirror_chat),
    ("POST", re.compile(r"^api/mirror/ask$"), handle_mirror_ask),
    ("POST", re.compile(r"^api/mirror/lens/([\w-]+)$"), handle_mirror_lens),
    ("GET", re.compile(r"^api/vault/stats$"), handle_vault_stats),
    ("GET", re.compile(r"^api/profile$"), handle_get_profile),
    ("POST", re.compile(r"^api/profile$"), handle_post_profile),
    ("GET", re.compile(r"^api/vault/backup$"), handle_vault_backup),
    ("GET", re.compile(r"^api/vault/export-jsonl$"), handle_vault_export_jsonl),
    ("POST", re.compile(r"^api/vault/clear-demo$"), handle_clear_demo),
    ("DELETE", re.compile(r"^api/entries/([\d-]+)$"), handle_delete_entry),
    ("GET", re.compile(r"^api/commitments$"), handle_get_commitments),
    ("POST", re.compile(r"^api/commitments$"), handle_post_commitment),
    ("PATCH", re.compile(r"^api/commitments$"), handle_patch_commitment),
]


# ---------------------------------------------------------------------------
# Request handler
# ---------------------------------------------------------------------------

class JournalRequestHandler(BaseHTTPRequestHandler):
    """Handle HTTP requests for the journal app."""

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_OPTIONS(self):
        # CORS preflight
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _dispatch(self, method):
        parsed = urlparse(self.path)
        path = parsed.path.lstrip("/")
        query = parse_qs(parsed.query)

        # Try API routes first
        for route_method, pattern, handler in ROUTES:
            if method == route_method:
                match = pattern.match(path)
                if match:
                    try:
                        # Pass captured groups as extra args
                        if match.groups():
                            handler(self, query, *match.groups())
                        else:
                            handler(self, query)
                    except json.JSONDecodeError:
                        _error_response(self, "Invalid JSON body", 400)
                    except Exception as e:
                        _error_response(self, f"Internal error: {e}", 500)
                    return

        # If not an API route, try static files
        if not path.startswith("api/"):
            file_path = _safe_static_path(path)
            if file_path:
                self._serve_static(file_path)
                return

        # 404
        _error_response(self, "Not found", 404)

    def _serve_static(self, file_path):
        """Serve a static file with appropriate content type."""
        ext = os.path.splitext(file_path)[1].lower()
        content_type = CONTENT_TYPES.get(ext, "application/octet-stream")

        try:
            with open(file_path, "rb") as f:
                content = f.read()

            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            _error_response(self, f"Failed to read file: {e}", 500)

    def log_message(self, format, *args):
        """Suppress default logging; add custom logging if needed."""
        pass


# ---------------------------------------------------------------------------
# Server startup
# ---------------------------------------------------------------------------

def run_server():
    """Initialize databases and start the HTTP server."""
    print("Initializing vaults...")

    # Initialize both vaults
    for vault in config.SUPPORTED_VAULTS:
        try:
            db.init_db(vault)
            print(f"  ✓ Initialized {vault} vault")
        except Exception as e:
            print(f"  ✗ Failed to initialize {vault} vault: {e}", file=sys.stderr)
            sys.exit(1)

    # Start server
    server = ThreadingHTTPServer((config.HOST, config.PORT), JournalRequestHandler)
    print(f"\nODS Journal server running at http://{config.HOST}:{config.PORT}")
    print("Press Ctrl+C to stop\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == "__main__":
    run_server()
