"""Tests for mind_engine module."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
import db
import vault_fs
import mind_engine
import ods_client


class TestMindEngine(unittest.TestCase):
    """Test cases for mind_engine functions."""

    def setUp(self):
        """Set up test environment with temporary directory."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_data_dir = config.DATA_DIR
        config.DATA_DIR = Path(self.temp_dir.name)
        
        # Initialize database
        db.init_db()
        
        # Create a test entry
        vault_fs.save_entry(
            "2026-12-15",
            "Had a productive day working on the new feature. Made good progress on the API integration. Feeling motivated and focused.",
            mood="happy",
            energy=8,
            tags=["work", "productivity"],
            vault_name="personal"
        )
    
    def tearDown(self):
        """Clean up test environment."""
        config.DATA_DIR = self.original_data_dir
        self.temp_dir.cleanup()
    
    @patch('mind_engine.ods_client.chat_completion')
    def test_close_day_happy_path_with_proposals_and_drift(self, mock_chat):
        """Test close_day with full happy path including proposals and drift alerts."""
        # Mock ODS response with proposals and drift
        mock_response = {
            "headline": "Productive day with API progress",
            "proposals": [
                {
                    "category": "goal",
                    "content": "Complete API integration by end of week",
                    "evidence_quote": "Made good progress on the API integration"
                },
                {
                    "category": "principle",
                    "content": "Focus and motivation lead to productivity",
                    "evidence_quote": "Feeling motivated and focused"
                }
            ],
            "drift_alerts": [
                {
                    "content": "Energy levels have increased compared to last week",
                    "evidence_quote": "energy: 8"
                }
            ]
        }
        
        mock_chat.return_value = json.dumps(mock_response)
        
        # Call close_day
        result = mind_engine.close_day("2026-12-15", vault_name="personal")
        
        # Verify result
        self.assertTrue(result["success"])
        self.assertEqual(result["headline"], "Productive day with API progress")
        self.assertEqual(len(result["proposals"]), 2)
        self.assertEqual(len(result["drift_alerts"]), 1)
        self.assertIsNone(result["error"])
        
        # Verify entry is closed in vault_fs
        entry = vault_fs.load_entry("2026-12-15", "personal")
        self.assertTrue(entry["closed"])
        self.assertEqual(entry["headline"], "Productive day with API progress")
        
        # Verify entry is closed in db
        conn = db.get_connection("personal")
        db_entry = conn.execute(
            "SELECT closed, headline FROM entries WHERE date = ?",
            ("2026-12-15",)
        ).fetchone()
        self.assertEqual(db_entry["closed"], 1)
        self.assertEqual(db_entry["headline"], "Productive day with API progress")
        
        # Verify proposals are saved as pending
        pending_facts = db.list_mind_facts(status="pending", vault_name="personal")
        self.assertEqual(len(pending_facts), 3)  # 2 proposals + 1 drift
        
        # Verify categories
        categories = [f["category"] for f in pending_facts]
        self.assertIn("goal", categories)
        self.assertIn("principle", categories)
        self.assertIn("drift", categories)
        
        # Verify evidence quotes are preserved
        for fact in pending_facts:
            self.assertTrue(len(fact["evidence_quote"]) > 0)
    
    @patch('mind_engine.ods_client.chat_completion')
    def test_close_day_filters_invalid_categories(self, mock_chat):
        """Test that close_day filters out proposals with invalid categories."""
        # Mock response with mix of valid and invalid categories
        mock_response = {
            "headline": "Test headline",
            "proposals": [
                {
                    "category": "goal",
                    "content": "Valid goal",
                    "evidence_quote": "Some evidence"
                },
                {
                    "category": "invalid_category",
                    "content": "Invalid proposal",
                    "evidence_quote": "Some evidence"
                },
                {
                    "category": "principle",
                    "content": "Valid principle",
                    "evidence_quote": "More evidence"
                },
                {
                    "category": "not_a_category",
                    "content": "Another invalid",
                    "evidence_quote": "Evidence here"
                }
            ],
            "drift_alerts": []
        }
        
        mock_chat.return_value = json.dumps(mock_response)
        
        # Call close_day
        result = mind_engine.close_day("2026-12-15", vault_name="personal")
        
        # Verify only valid proposals are returned
        self.assertTrue(result["success"])
        self.assertEqual(len(result["proposals"]), 2)
        
        # Verify categories
        categories = [p["category"] for p in result["proposals"]]
        self.assertEqual(set(categories), {"goal", "principle"})
        
        # Verify only valid facts are saved
        pending_facts = db.list_mind_facts(status="pending", vault_name="personal")
        self.assertEqual(len(pending_facts), 2)
        fact_categories = [f["category"] for f in pending_facts]
        self.assertEqual(set(fact_categories), {"goal", "principle"})
    
    @patch('mind_engine.ods_client.chat_completion')
    def test_close_day_handles_ods_error_gracefully(self, mock_chat):
        """Test that close_day handles ODSClientError gracefully."""
        # Mock ODS to raise error
        mock_chat.side_effect = ods_client.ODSClientError("Connection failed")
        
        # Call close_day
        result = mind_engine.close_day("2026-12-15", vault_name="personal")
        
        # Verify graceful fallback
        self.assertTrue(result["success"])
        self.assertEqual(result["headline"], "")
        self.assertEqual(len(result["proposals"]), 0)
        self.assertEqual(len(result["drift_alerts"]), 0)
        self.assertIn("ODS error", result["error"])
        
        # Verify entry is still closed
        entry = vault_fs.load_entry("2026-12-15", "personal")
        self.assertTrue(entry["closed"])
        
        # Verify no facts were added
        pending_facts = db.list_mind_facts(status="pending", vault_name="personal")
        self.assertEqual(len(pending_facts), 0)
    
    @patch('mind_engine.ods_client.chat_completion')
    def test_close_day_handles_invalid_json_gracefully(self, mock_chat):
        """Test that close_day handles invalid JSON gracefully."""
        # Mock ODS to return invalid JSON
        mock_chat.return_value = "This is not valid JSON {broken"
        
        # Call close_day
        result = mind_engine.close_day("2026-12-15", vault_name="personal")
        
        # Verify graceful fallback
        self.assertTrue(result["success"])
        self.assertEqual(result["headline"], "")
        self.assertEqual(len(result["proposals"]), 0)
        self.assertEqual(len(result["drift_alerts"]), 0)
        self.assertIn("Invalid JSON", result["error"])
        
        # Verify entry is still closed
        entry = vault_fs.load_entry("2026-12-15", "personal")
        self.assertTrue(entry["closed"])
        
        # Verify no facts were added
        pending_facts = db.list_mind_facts(status="pending", vault_name="personal")
        self.assertEqual(len(pending_facts), 0)
    
    def test_get_mind_model_summary_grouping(self):
        """Test that get_mind_model_summary groups facts correctly."""
        # Add some test facts
        fact_id = db.add_mind_fact(
            category="goal",
            content="Learn Python",
            source_date="2026-12-01",
            evidence_quote="Want to learn Python",
            vault_name="personal"
        )
        conn = db.get_connection("personal")
        conn.execute("UPDATE mind_facts SET status = ? WHERE id = ?", ("pending", fact_id))
        conn.commit()
        
        fact_id = db.add_mind_fact(
            category="principle",
            content="Practice daily",
            source_date="2026-12-02",
            evidence_quote="Practice makes perfect",
            vault_name="personal"
        )
        conn = db.get_connection("personal")
        conn.execute("UPDATE mind_facts SET status = ? WHERE id = ?", ("approved", fact_id))
        conn.commit()
        
        fact_id = db.add_mind_fact(
            category="habit",
            content="Morning exercise",
            source_date="2026-12-03",
            evidence_quote="Exercise every morning",
            vault_name="personal"
        )
        conn = db.get_connection("personal")
        conn.execute("UPDATE mind_facts SET status = ? WHERE id = ?", ("pending", fact_id))
        conn.commit()
        
        fact_id = db.add_mind_fact(
            category="goal",
            content="Read 12 books",
            source_date="2026-12-04",
            evidence_quote="Reading goal for the year",
            vault_name="personal"
        )
        conn = db.get_connection("personal")
        conn.execute("UPDATE mind_facts SET status = ? WHERE id = ?", ("approved", fact_id))
        conn.commit()
        
        # Get summary
        summary = mind_engine.get_mind_model_summary(vault_name="personal")
        
        # Verify structure
        self.assertIn("pending", summary)
        self.assertIn("approved", summary)
        
        # Verify pending facts
        self.assertIn("goal", summary["pending"])
        self.assertIn("habit", summary["pending"])
        self.assertEqual(len(summary["pending"]["goal"]), 1)
        self.assertEqual(len(summary["pending"]["habit"]), 1)
        self.assertEqual(summary["pending"]["goal"][0]["content"], "Learn Python")
        self.assertEqual(summary["pending"]["habit"][0]["content"], "Morning exercise")
        
        # Verify approved facts
        self.assertIn("principle", summary["approved"])
        self.assertIn("goal", summary["approved"])
        self.assertEqual(len(summary["approved"]["principle"]), 1)
        self.assertEqual(len(summary["approved"]["goal"]), 1)
        self.assertEqual(summary["approved"]["principle"][0]["content"], "Practice daily")
        self.assertEqual(summary["approved"]["goal"][0]["content"], "Read 12 books")
        
        # Verify categories not present are not in summary
        self.assertNotIn("blocker", summary["pending"])
        self.assertNotIn("project", summary["approved"])


if __name__ == "__main__":
    unittest.main(verbosity=2)