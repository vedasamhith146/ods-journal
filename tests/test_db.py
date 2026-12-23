"""Unit tests for db.py."""
import unittest
import tempfile
import shutil
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
import db


class TestDatabase(unittest.TestCase):
    """Test database operations."""

    def setUp(self):
        """Create temporary directory and redirect config.DATA_DIR."""
        self.test_dir = tempfile.TemporaryDirectory()
        self.original_data_dir = config.DATA_DIR
        config.DATA_DIR = Path(self.test_dir.name)
        
        # Initialize database
        db.init_db("personal")

    def tearDown(self):
        """Clean up temporary directory."""
        config.DATA_DIR = self.original_data_dir
        self.test_dir.cleanup()

    def test_upsert_and_fts_search(self):
        """Test entry upsert and FTS5 search."""
        # Insert entry
        entry = {
            "date": "2026-12-16",
            "mood": "happy",
            "energy": 8,
            "tags": ["work", "project"],
            "headline": "Completed database layer",
            "body": "Finished implementing the SQLite database layer with FTS5 support.",
            "word_count": 12,
            "closed": 1
        }
        db.upsert_entry(entry, "personal")
        
        # Search FTS
        conn = db.get_connection("personal")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT date, headline, body FROM entries_fts 
            WHERE entries_fts MATCH 'database'
        """)
        results = cursor.fetchall()
        conn.close()
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["date"], "2026-12-16")
        self.assertIn("database", results[0]["headline"].lower())
        
        # Update entry
        entry["body"] = "Updated body with new content about testing."
        entry["word_count"] = 10
        db.upsert_entry(entry, "personal")
        
        # Verify update
        conn = db.get_connection("personal")
        cursor = conn.cursor()
        cursor.execute("SELECT body, word_count FROM entries WHERE date = ?", ("2026-12-16",))
        row = cursor.fetchone()
        conn.close()
        
        self.assertIn("testing", row["body"])
        self.assertEqual(row["word_count"], 10)

    def test_heatmap_and_streak_stats(self):
        """Test heatmap data and streak calculation."""
        # Insert consecutive entries
        for i in range(1, 6):
            entry = {
                "date": f"2026-12-{10+i:02d}",
                "mood": "good",
                "energy": 7,
                "tags": ["test"],
                "headline": f"Day {i}",
                "body": f"Entry for day {i}",
                "word_count": 5,
                "closed": 1
            }
            db.upsert_entry(entry, "personal")
        
        # Get heatmap data
        heatmap = db.get_heatmap_data("personal")
        self.assertEqual(len(heatmap), 5)
        self.assertEqual(heatmap[0]["date"], "2026-12-11")
        self.assertEqual(heatmap[-1]["date"], "2026-12-15")
        self.assertTrue(heatmap[0]["closed"])
        
        # Get stats
        stats = db.get_vault_stats("personal")
        self.assertEqual(stats["total_entries"], 5)
        self.assertEqual(stats["total_words"], 25)
        self.assertEqual(stats["current_streak"], 5)

    def test_mind_facts_crud(self):
        """Test mind facts add, filter, approve, and missing ID."""
        # Add facts
        fact_id1 = db.add_mind_fact(
            category="insight",
            content="Database layer improves performance",
            source_date="2026-12-16",
            evidence_quote="Tests pass quickly",
            vault_name="personal"
        )
        
        fact_id2 = db.add_mind_fact(
            category="pattern",
            content="Users prefer dark mode",
            source_date="2026-12-15",
            vault_name="personal"
        )
        
        self.assertIsInstance(fact_id1, int)
        self.assertIsInstance(fact_id2, int)
        self.assertNotEqual(fact_id1, fact_id2)
        
        # List all facts
        all_facts = db.list_mind_facts(vault_name="personal")
        self.assertEqual(len(all_facts), 2)
        
        # Filter by category
        insight_facts = db.list_mind_facts(category="insight", vault_name="personal")
        self.assertEqual(len(insight_facts), 1)
        self.assertEqual(insight_facts[0]["category"], "insight")
        
        # Filter by status
        pending_facts = db.list_mind_facts(status="pending", vault_name="personal")
        self.assertEqual(len(pending_facts), 2)
        
        # Update fact (approve)
        updated = db.update_mind_fact(fact_id1, status="approved", vault_name="personal")
        self.assertIsNotNone(updated)
        self.assertEqual(updated["status"], "approved")
        self.assertEqual(updated["id"], fact_id1)
        
        # Verify update persisted
        approved_facts = db.list_mind_facts(status="approved", vault_name="personal")
        self.assertEqual(len(approved_facts), 1)
        self.assertEqual(approved_facts[0]["id"], fact_id1)
        
        # Update content
        updated2 = db.update_mind_fact(fact_id2, content="Users strongly prefer dark mode", vault_name="personal")
        self.assertIsNotNone(updated2)
        self.assertIn("strongly", updated2["content"])
        
        # Missing ID returns None
        missing = db.update_mind_fact(9999, status="approved", vault_name="personal")
        self.assertIsNone(missing)

    def test_mirror_chat_round_trip(self):
        """Test mirror chat save and list with citations."""
        # Save chat
        citations = [
            {"date": "2026-12-16", "excerpt": "Database layer complete"},
            {"date": "2026-12-15", "excerpt": "Testing phase"}
        ]
        
        chat_id = db.save_mirror_chat(
            question="What progress have I made?",
            answer="You completed the database layer and started testing.",
            citations=citations,
            lens="progress",
            vault_name="personal"
        )
        
        self.assertIsInstance(chat_id, int)
        
        # List chats
        chats = db.list_mirror_chats(limit=10, vault_name="personal")
        self.assertEqual(len(chats), 1)
        
        chat = chats[0]
        self.assertEqual(chat["id"], chat_id)
        self.assertEqual(chat["question"], "What progress have I made?")
        self.assertEqual(chat["answer"], "You completed the database layer and started testing.")
        self.assertEqual(chat["lens"], "progress")
        self.assertIsInstance(chat["citations"], list)
        self.assertEqual(len(chat["citations"]), 2)
        self.assertEqual(chat["citations"][0]["date"], "2026-12-16")
        
        # Save another chat
        db.save_mirror_chat(
            question="What patterns do you see?",
            answer="You're focused on building solid foundations.",
            citations=[],
            lens="patterns",
            vault_name="personal"
        )
        
        chats = db.list_mirror_chats(limit=10, vault_name="personal")
        self.assertEqual(len(chats), 2)
        
        # Test limit
        chats_limited = db.list_mirror_chats(limit=1, vault_name="personal")
        self.assertEqual(len(chats_limited), 1)


if __name__ == "__main__":
    unittest.main()