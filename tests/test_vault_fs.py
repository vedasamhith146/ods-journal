"""Tests for vault_fs module."""
import sys
import tempfile
import unittest
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
import vault_fs


class TestVaultFs(unittest.TestCase):
    def setUp(self):
        """Create a temporary directory for each test."""
        self.test_dir = tempfile.TemporaryDirectory()
        self.original_data_dir = config.DATA_DIR
        config.DATA_DIR = Path(self.test_dir.name)
    
    def tearDown(self):
        """Clean up temporary directory."""
        config.DATA_DIR = self.original_data_dir
        self.test_dir.cleanup()
    
    def test_validate_date_valid(self):
        """Test valid date formats."""
        self.assertTrue(vault_fs.validate_date("2026-12-16"))
        self.assertTrue(vault_fs.validate_date("2024-02-29"))  # Leap year
        self.assertTrue(vault_fs.validate_date("2026-01-01"))
    
    def test_validate_date_invalid(self):
        """Test invalid date formats."""
        self.assertFalse(vault_fs.validate_date("2026-13-01"))  # Invalid month
        self.assertFalse(vault_fs.validate_date("2026-12-32"))  # Invalid day
        self.assertFalse(vault_fs.validate_date("2026-02-30"))  # Invalid leap day
        self.assertFalse(vault_fs.validate_date("12-16-2026"))  # Wrong format
        self.assertFalse(vault_fs.validate_date("../etc/passwd"))  # Path traversal
        self.assertFalse(vault_fs.validate_date("2026-12-16\n"))  # Trailing newline
    
    def test_save_and_load_entry(self):
        """Test saving and loading an entry."""
        body = "This is a test journal entry."
        result = vault_fs.save_entry(
            "2026-12-16",
            body,
            mood="happy",
            energy="high",
            tags=["test", "journal"],
            headline="Test Entry",
            closed=True,
        )
        
        self.assertEqual(result["body"], body)
        self.assertEqual(result["word_count"], 6)
        
        loaded = vault_fs.load_entry("2026-12-16")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["date"], "2026-12-16")
        self.assertEqual(loaded["mood"], "happy")
        self.assertEqual(loaded["energy"], "high")
        self.assertEqual(loaded["tags"], ["test", "journal"])
        self.assertEqual(loaded["headline"], "Test Entry")
        self.assertTrue(loaded["closed"])
        self.assertEqual(loaded["body"], body)
        self.assertEqual(loaded["word_count"], 6)
    
    def test_load_missing_entry(self):
        """Test loading a non-existent entry."""
        result = vault_fs.load_entry("2026-12-16")
        self.assertIsNone(result)
    
    def test_list_entries(self):
        """Test listing entries sorted newest-first."""
        vault_fs.save_entry("2026-12-14", "Entry 1")
        vault_fs.save_entry("2026-12-16", "Entry 2")
        vault_fs.save_entry("2026-12-15", "Entry 3")
        
        dates = vault_fs.list_entries()
        self.assertEqual(dates, ["2026-12-16", "2026-12-15", "2026-12-14"])
    
    def test_list_entries_empty(self):
        """Test listing entries when none exist."""
        dates = vault_fs.list_entries()
        self.assertEqual(dates, [])
    
    def test_append_and_load_sparks(self):
        """Test appending and loading sparks."""
        vault_fs.append_spark("First spark")
        vault_fs.append_spark("Second spark")
        
        sparks = vault_fs.load_sparks()
        self.assertEqual(len(sparks), 2)
        self.assertIn("First spark", sparks[0])
        self.assertIn("Second spark", sparks[1])
        self.assertTrue(sparks[0].startswith("- ["))
        self.assertTrue(sparks[1].startswith("- ["))
    
    def test_load_sparks_empty(self):
        """Test loading sparks when none exist."""
        sparks = vault_fs.load_sparks()
        self.assertEqual(sparks, [])
    
    def test_unsupported_vault(self):
        """Test that unsupported vault names raise ValueError."""
        with self.assertRaises(ValueError):
            vault_fs.save_entry("2026-12-16", "test", vault_name="invalid")
        
        with self.assertRaises(ValueError):
            vault_fs.load_entry("2026-12-16", vault_name="invalid")
        
        with self.assertRaises(ValueError):
            vault_fs.list_entries(vault_name="invalid")
        
        with self.assertRaises(ValueError):
            vault_fs.append_spark("test", vault_name="invalid")
        
        with self.assertRaises(ValueError):
            vault_fs.load_sparks(vault_name="invalid")


if __name__ == "__main__":
    unittest.main()