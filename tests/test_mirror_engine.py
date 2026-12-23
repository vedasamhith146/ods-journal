"""Tests for mirror_engine.py"""
import unittest
import json
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import db
import mirror_engine
import ods_client


class TestMirrorEngine(unittest.TestCase):
    """Test suite for mirror engine functionality"""
    
    def setUp(self):
        """Set up test database"""
        self.test_dir = tempfile.mkdtemp()
        self.test_vault = "personal"  # Use existing vault name
        
        # Patch config.DATA_DIR to use isolated temp directory
        import config
        self.original_data_dir = config.DATA_DIR
        config.DATA_DIR = Path(self.test_dir)
        
        # Initialize test database
        db.init_db(self.test_vault)
        
        # Add test entries
        test_entries = [
            {
                "date": "2026-12-15",
                "headline": "Productive morning",
                "body": "Had a great start to the day. Completed the project proposal and felt energized.",
                "mood": 8,
                "energy": 9,
                "tags": ["work", "productivity"],
                "closed": 1
            },
            {
                "date": "2026-12-16",
                "headline": "Struggled with focus",
                "body": "Couldn't get into flow today. Kept getting distracted by notifications.",
                "mood": 5,
                "energy": 4,
                "tags": ["work", "focus"],
                "closed": 1
            },
            {
                "date": "2026-12-17",
                "headline": "Breakthrough moment",
                "body": "Finally solved the algorithm problem! The key was stepping back and thinking differently.",
                "mood": 9,
                "energy": 8,
                "tags": ["learning", "breakthrough"],
                "closed": 1
            }
        ]
        
        for entry in test_entries:
            db.upsert_entry(entry, vault_name=self.test_vault)
        
        # Add test mind facts
        fact_id1 = db.add_mind_fact(
            category="behavioral_pattern",
            content="I tend to procrastinate when tasks feel overwhelming",
            source_date="2026-12-16",
            evidence_quote="Couldn't get into flow today",
            vault_name=self.test_vault
        )
        db.update_mind_fact(fact_id1, status="approved", vault_name=self.test_vault)
        
        fact_id2 = db.add_mind_fact(
            category="strength",
            content="I have breakthrough moments when I step back from problems",
            source_date="2026-12-17",
            evidence_quote="The key was stepping back and thinking differently",
            vault_name=self.test_vault
        )
        db.update_mind_fact(fact_id2, status="approved", vault_name=self.test_vault)
    
    def tearDown(self):
        """Clean up test database"""
        import config
        config.DATA_DIR = self.original_data_dir
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_ask_mirror_with_verified_citations(self):
        """Test ask_mirror filters out hallucinated dates"""
        # Mock ODS response with mixed valid and invalid citations
        mock_response = """Looking at your entries, I can see patterns in your productivity.

On [2026-12-15], you had a productive morning and completed your project proposal. This shows strong execution when you're energized.

However, on [2026-12-16], you struggled with focus and distractions. This aligns with your behavioral pattern of procrastination when tasks feel overwhelming.

Interestingly, on [2026-12-18] (a date that doesn't exist), you supposedly had another breakthrough. But I can only verify the entries from the 15th, 16th, and 17th.

On [2026-12-17], you had a breakthrough moment solving the algorithm problem, which matches your strength of stepping back from problems."""
        
        with patch.object(ods_client, 'chat_completion', return_value=mock_response):
            result = mirror_engine.ask_mirror(
                "What patterns do you see in my productivity?",
                vault_name=self.test_vault
            )
        
        # Should have 3 verified citations (not the hallucinated 2026-12-18)
        self.assertEqual(len(result["citations"]), 3)
        
        # Verify the hallucinated date is NOT in citations
        citation_dates = [c["date"] for c in result["citations"]]
        self.assertNotIn("2026-12-18", citation_dates)
        self.assertIn("2026-12-15", citation_dates)
        self.assertIn("2026-12-16", citation_dates)
        self.assertIn("2026-12-17", citation_dates)
        
        # Should not be offline
        self.assertFalse(result["offline"])
        self.assertEqual(result["entries_used"], 3)
    
    def test_ask_mirror_saves_to_database(self):
        """Test that ask_mirror persists the exchange"""
        mock_response = "Based on your entries, I see a pattern of high energy on productive days."
        
        with patch.object(ods_client, 'chat_completion', return_value=mock_response):
            result = mirror_engine.ask_mirror(
                "What do you notice about my energy?",
                vault_name=self.test_vault
            )
        
        # Verify it was saved
        chats = db.list_mirror_chats(vault_name=self.test_vault)
        self.assertEqual(len(chats), 1)
        self.assertEqual(chats[0]["question"], "What do you notice about my energy?")
        self.assertEqual(chats[0]["answer"], mock_response)
    
    def test_ask_mirror_offline_fallback(self):
        """Test graceful fallback when ODS is unavailable"""
        with patch.object(ods_client, 'chat_completion', side_effect=ods_client.ODSClientError("Connection failed")):
            result = mirror_engine.ask_mirror(
                "What patterns do you see?",
                vault_name=self.test_vault
            )
        
        # Should be marked as offline
        self.assertTrue(result["offline"])
        
        # Should still return citations from local entries
        self.assertGreater(len(result["citations"]), 0)
        
        # Answer should mention offline status
        self.assertIn("trouble connecting", result["answer"])
    
    def test_ask_mirror_empty_vault(self):
        """Test behavior with no entries or facts"""
        # Create a fresh isolated vault with no data
        import config
        original_dir = config.DATA_DIR
        empty_dir = tempfile.mkdtemp()
        config.DATA_DIR = Path(empty_dir)
        
        try:
            db.init_db(self.test_vault)
            result = mirror_engine.ask_mirror(
                "What do you see?",
                vault_name=self.test_vault
            )
            
            # Should return friendly message
            self.assertIn("don't have any journal entries", result["answer"])
            self.assertEqual(len(result["citations"]), 0)
            self.assertEqual(result["entries_used"], 0)
            self.assertFalse(result["offline"])
        finally:
            config.DATA_DIR = original_dir
            shutil.rmtree(empty_dir, ignore_errors=True)
    
    def test_run_lens_valid(self):
        """Test run_lens with valid lens IDs"""
        mock_response = "Analyzing through the emotional patterns lens..."
        
        for lens_id in mirror_engine.LENSES.keys():
            with patch.object(ods_client, 'chat_completion', return_value=mock_response):
                result = mirror_engine.run_lens(lens_id, vault_name=self.test_vault)
                
                self.assertEqual(result["question"], f"Analyze my journal through the {mirror_engine.LENSES[lens_id]['name']} lens. {mirror_engine.LENSES[lens_id]['description']}")
                self.assertFalse(result["offline"])
    
    def test_run_lens_invalid(self):
        """Test run_lens raises ValueError for unknown lens"""
        with self.assertRaises(ValueError) as context:
            mirror_engine.run_lens("invalid_lens", vault_name=self.test_vault)
        
        self.assertIn("Unknown lens", str(context.exception))
        self.assertIn("invalid_lens", str(context.exception))
    
    def test_export_continual_learning_jsonl(self):
        """Test JSONL export format"""
        # Add a mirror chat first
        mock_response = "I see patterns in your journal."
        
        with patch.object(ods_client, 'chat_completion', return_value=mock_response):
            mirror_engine.ask_mirror(
                "What patterns?",
                vault_name=self.test_vault
            )
        
        # Export
        jsonl = mirror_engine.export_continual_learning_jsonl(vault_name=self.test_vault)
        
        # Should be valid JSONL
        lines = jsonl.strip().split('\n')
        self.assertGreater(len(lines), 0)
        
        # Each line should be valid JSON with messages array
        for line in lines:
            data = json.loads(line)
            self.assertIn("messages", data)
            self.assertIsInstance(data["messages"], list)
            self.assertGreater(len(data["messages"]), 0)
            
            # Each message should have role and content
            for msg in data["messages"]:
                self.assertIn("role", msg)
                self.assertIn("content", msg)
                self.assertIn(msg["role"], ["user", "assistant", "system"])
        
        # Should have entries (3 closed entries)
        # Should have mind facts (2 approved)
        # Should have mirror chat (1)
        # Total: 6 lines minimum
        self.assertGreaterEqual(len(lines), 6)
    
    def test_lens_definitions(self):
        """Test that all required lenses are defined"""
        required_lenses = ["emotional_patterns", "behavioral_loops", "goal_alignment", "energy_trends"]
        
        for lens_id in required_lenses:
            self.assertIn(lens_id, mirror_engine.LENSES)
            lens = mirror_engine.LENSES[lens_id]
            self.assertIn("name", lens)
            self.assertIn("description", lens)
            self.assertIn("prompt", lens)


if __name__ == '__main__':
    unittest.main(verbosity=2)
