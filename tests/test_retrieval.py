"""Unit tests for retrieval.py"""
import unittest
import tempfile
import shutil
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
import db
import vault_fs
import retrieval


class TestRetrieval(unittest.TestCase):
    def setUp(self):
        """Create a temporary directory for test data."""
        self.test_dir = tempfile.TemporaryDirectory()
        self.original_data_dir = config.DATA_DIR
        config.DATA_DIR = Path(self.test_dir.name)
        
        # Initialize database
        db.init_db()
        
        # Create test entries and sync to database
        vault_fs.save_entry(
            date_str="2026-12-10",
            mood="happy",
            energy="7",
            tags=["work", "project"],
            headline="Completed the project",
            body="Finally finished the major project. The team worked well together and we delivered on time. Feeling accomplished and relieved.",
            closed=True
        )
        
        vault_fs.save_entry(
            date_str="2026-12-12",
            mood="tired",
            energy="4",
            tags=["health", "rest"],
            headline="Need more sleep",
            body="Been sleeping poorly lately. Need to establish a better sleep schedule. Health is important but I keep neglecting it.",
            closed=True
        )
        
        vault_fs.save_entry(
            date_str="2026-12-14",
            mood="anxious",
            energy="5",
            tags=["work", "deadline"],
            headline="Deadline pressure",
            body="The upcoming deadline is causing anxiety. Need to prioritize tasks and break them into smaller chunks. Should focus on one thing at a time.",
            closed=True
        )
        
        # Sync all entries to database
        for date_str in vault_fs.list_entries():
            entry_dict = vault_fs.load_entry(date_str)
            db.upsert_entry(entry_dict)
    
    def tearDown(self):
        """Clean up temporary directory."""
        config.DATA_DIR = self.original_data_dir
        self.test_dir.cleanup()
    
    def test_sanitize_fts_query_with_punctuation(self):
        """Test that sanitize_fts_query handles weird punctuation correctly."""
        # Test with various punctuation
        query = "What's the project? I'm working on it!"
        result = retrieval.sanitize_fts_query(query)
        # Should strip punctuation and stop words, leaving only keywords
        self.assertNotIn("?", result)
        self.assertNotIn("'", result)
        self.assertNotIn("!", result)
        # Should not contain stop words
        self.assertNotIn("what", result.lower())
        self.assertNotIn("the", result.lower())
        self.assertNotIn("i'm", result.lower())
        # Should contain keywords
        self.assertIn("project", result.lower())
        self.assertIn("working", result.lower())
        
        # Test with special FTS5 characters
        query2 = "test* AND (query OR \"phrase\") -exclude"
        result2 = retrieval.sanitize_fts_query(query2)
        self.assertNotIn("*", result2)
        self.assertNotIn("(", result2)
        self.assertNotIn(")", result2)
        self.assertNotIn("\"", result2)
        self.assertNotIn("-", result2)
        # Should contain the actual words
        self.assertIn("test", result2.lower())
        self.assertIn("query", result2.lower())
        self.assertIn("phrase", result2.lower())
        self.assertIn("exclude", result2.lower())
        
        # Test with only stop words
        query3 = "the is am why what my and to a of i"
        result3 = retrieval.sanitize_fts_query(query3)
        self.assertEqual(result3, "")
        
        # Test with empty query
        result4 = retrieval.sanitize_fts_query("")
        self.assertEqual(result4, "")
        
        # Test with None
        result5 = retrieval.sanitize_fts_query(None)
        self.assertEqual(result5, "")
    
    def test_search_entries_with_exclude_date(self):
        """Test FTS5 search with exclude_date parameter."""
        # Search for "project" - should find 2026-12-10
        results = retrieval.search_entries("project", exclude_date=None)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["date"], "2026-12-10")
        self.assertIn("project", results[0]["headline"].lower())
        
        # Search with exclude_date - should exclude 2026-12-10
        results_excluded = retrieval.search_entries("project", exclude_date="2026-12-10")
        self.assertEqual(len(results_excluded), 0)
        
        # Search for "work" - should find 2026-12-10 and 2026-12-14
        results_work = retrieval.search_entries("work")
        self.assertEqual(len(results_work), 2)
        
        # Exclude one date
        results_work_excluded = retrieval.search_entries("work", exclude_date="2026-12-10")
        self.assertEqual(len(results_work_excluded), 1)
        self.assertEqual(results_work_excluded[0]["date"], "2026-12-14")
        
        # Test with empty query
        results_empty = retrieval.search_entries("")
        self.assertEqual(len(results_empty), 0)
        
        # Test with query that has no matches
        results_nomatch = retrieval.search_entries("xyznonexistent")
        self.assertEqual(len(results_nomatch), 0)
    
    def test_get_recent_entries(self):
        """Test get_recent_entries returns latest entries."""
        # Get all recent entries
        recent = retrieval.get_recent_entries(limit=10)
        self.assertEqual(len(recent), 3)
        # Should be ordered by date DESC
        self.assertEqual(recent[0]["date"], "2026-12-14")
        self.assertEqual(recent[1]["date"], "2026-12-12")
        self.assertEqual(recent[2]["date"], "2026-12-10")
        
        # Get with limit
        recent_limited = retrieval.get_recent_entries(limit=2)
        self.assertEqual(len(recent_limited), 2)
        self.assertEqual(recent_limited[0]["date"], "2026-12-14")
        self.assertEqual(recent_limited[1]["date"], "2026-12-12")
        
        # Get with exclude_date
        recent_excluded = retrieval.get_recent_entries(limit=10, exclude_date="2026-12-14")
        self.assertEqual(len(recent_excluded), 2)
        self.assertEqual(recent_excluded[0]["date"], "2026-12-12")
        self.assertEqual(recent_excluded[1]["date"], "2026-12-10")
    
    def test_get_memory_echo_keyword_match(self):
        """Test get_memory_echo finds relevant entry using keyword match."""
        # Search for "project" - should find the project entry
        echo = retrieval.get_memory_echo(draft_text="I finished the project today", exclude_date="2026-12-16")
        self.assertIsNotNone(echo)
        self.assertEqual(echo["date"], "2026-12-10")
        self.assertIn("project", echo["headline"].lower())
        self.assertIn("mood", echo)
        self.assertIn("quote", echo)
        # Quote should be 1-2 sentences
        self.assertTrue(len(echo["quote"]) > 0)
        
        # Search for "sleep" - should find the sleep entry
        echo2 = retrieval.get_memory_echo(draft_text="Need better sleep schedule", exclude_date="2026-12-16")
        self.assertIsNotNone(echo2)
        self.assertEqual(echo2["date"], "2026-12-12")
        self.assertIn("sleep", echo2["headline"].lower())
        
        # Search for "deadline" - should find the deadline entry
        echo3 = retrieval.get_memory_echo(draft_text="Deadline is causing anxiety", exclude_date="2026-12-16")
        self.assertIsNotNone(echo3)
        self.assertEqual(echo3["date"], "2026-12-14")
        self.assertIn("deadline", echo3["headline"].lower())
    
    def test_get_memory_echo_blank_draft_fallback(self):
        """Test get_memory_echo falls back to recent entry when draft is blank."""
        # Blank draft should fall back to most recent entry
        echo = retrieval.get_memory_echo(draft_text="", exclude_date="2026-12-16")
        self.assertIsNotNone(echo)
        self.assertEqual(echo["date"], "2026-12-14")  # Most recent
        self.assertIn("mood", echo)
        self.assertIn("quote", echo)
        
        # None draft should also fall back
        echo2 = retrieval.get_memory_echo(draft_text=None, exclude_date="2026-12-16")
        self.assertIsNotNone(echo2)
        self.assertEqual(echo2["date"], "2026-12-14")
        
        # Draft with only stop words should fall back
        echo3 = retrieval.get_memory_echo(draft_text="the is am", exclude_date="2026-12-16")
        self.assertIsNotNone(echo3)
        self.assertEqual(echo3["date"], "2026-12-14")
        
        # Draft with no matches should fall back
        echo4 = retrieval.get_memory_echo(draft_text="xyznonexistent", exclude_date="2026-12-16")
        self.assertIsNotNone(echo4)
        self.assertEqual(echo4["date"], "2026-12-14")


if __name__ == "__main__":
    unittest.main(verbosity=2)