"""Unit tests for ODS client module."""
import unittest
import json
import os
from unittest.mock import patch, Mock
import urllib.error

# Add parent directory to path for imports
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from ods_client import (
    ODSClientError,
    strip_thinking,
    extract_json,
    check_health,
    chat_completion
)


class TestODSClient(unittest.TestCase):
    """Test suite for ODS client functions."""

    def test_strip_thinking(self):
        """Test that strip_thinking removes <think>...</think> tags."""
        # Basic case
        text = "Hello <think>internal reasoning</think> world"
        self.assertEqual(strip_thinking(text), "Hello  world")
        
        # Multiple think blocks
        text = "<think>first</think>middle<think>second</think>end"
        self.assertEqual(strip_thinking(text), "middleend")
        
        # Multiline think block
        text = "Before <think>\nline1\nline2\n</think> After"
        self.assertEqual(strip_thinking(text), "Before  After")
        
        # No think tags
        text = "Plain text without thinking"
        self.assertEqual(strip_thinking(text), "Plain text without thinking")
        
        # Case insensitive
        text = "Test <THINK>case</THINK> test"
        self.assertEqual(strip_thinking(text), "Test  test")

    def test_extract_json_plain(self):
        """Test extract_json with plain JSON object."""
        text = '{"key": "value", "number": 42}'
        result = extract_json(text)
        self.assertEqual(result, {"key": "value", "number": 42})

    def test_extract_json_list(self):
        """Test extract_json with JSON list."""
        text = '[1, 2, 3, "four"]'
        result = extract_json(text)
        self.assertEqual(result, [1, 2, 3, "four"])

    def test_extract_json_fenced(self):
        """Test extract_json with markdown code fences."""
        # With json language hint
        text = '''```json
{"status": "ok", "data": [1, 2, 3]}
```'''
        result = extract_json(text)
        self.assertEqual(result, {"status": "ok", "data": [1, 2, 3]})
        
        # Without language hint
        text = '''```
{"test": true}
```'''
        result = extract_json(text)
        self.assertEqual(result, {"test": True})

    def test_extract_json_prose_wrapped(self):
        """Test extract_json with JSON embedded in prose."""
        text = '''Here is the result you requested:
        
        {"analysis": "complete", "score": 0.95}
        
        Let me know if you need anything else!'''
        result = extract_json(text)
        self.assertEqual(result, {"analysis": "complete", "score": 0.95})

    def test_extract_json_with_thinking(self):
        """Test extract_json strips thinking blocks first."""
        text = '''<think>
I need to analyze this request and provide a JSON response.
Let me structure the output properly.
</think>

Here's the JSON:
{"result": "success", "items": [1, 2, 3]}'''
        result = extract_json(text)
        self.assertEqual(result, {"result": "success", "items": [1, 2, 3]})

    def test_extract_json_invalid(self):
        """Test extract_json raises ValueError on invalid JSON."""
        # No JSON at all
        with self.assertRaises(ValueError):
            extract_json("This is just plain text with no JSON")
        
        # Malformed JSON
        with self.assertRaises(ValueError):
            extract_json('{"key": "value"')  # Missing closing brace
        
        # Empty string
        with self.assertRaises(ValueError):
            extract_json("")

    @patch('ods_client.urllib.request.urlopen')
    def test_check_health_ok(self, mock_urlopen):
        """Test check_health returns success when API is reachable."""
        # Mock successful response
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({
            "data": [
                {"id": "model-1", "object": "model"},
                {"id": "model-2", "object": "model"}
            ]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        result = check_health(base_url="http://test-api.example.com/v1")
        
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["models"]), 2)
        self.assertEqual(result["base_url"], "http://test-api.example.com/v1")
        
        # Verify the request was made correctly
        mock_urlopen.assert_called_once()
        call_args = mock_urlopen.call_args
        request_obj = call_args[0][0]
        self.assertEqual(request_obj.full_url, "http://test-api.example.com/v1/models")
        self.assertEqual(request_obj.get_method(), 'GET')

    @patch('ods_client.urllib.request.urlopen')
    def test_check_health_unreachable(self, mock_urlopen):
        """Test check_health returns error when API is unreachable."""
        # Mock network error
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")
        
        result = check_health(base_url="http://unreachable.example.com/v1")
        
        self.assertFalse(result["ok"])
        self.assertIn("Network error", result["error"])
        self.assertIn("Connection refused", result["error"])

    @patch('ods_client.urllib.request.urlopen')
    def test_check_health_with_auth(self, mock_urlopen):
        """Test check_health includes auth header when API key is set."""
        # Mock successful response
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({"data": []}).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        # Set API key environment variable
        with patch.dict(os.environ, {'ODS_API_KEY': 'test-key-123'}):
            result = check_health(base_url="http://test-api.example.com/v1")
        
        self.assertTrue(result["ok"])
        
        # Verify auth header was added
        call_args = mock_urlopen.call_args
        request_obj = call_args[0][0]
        self.assertEqual(request_obj.get_header('Authorization'), 'Bearer test-key-123')

    @patch('ods_client.urllib.request.urlopen')
    def test_chat_completion_success(self, mock_urlopen):
        """Test chat_completion returns cleaned assistant text."""
        # Mock successful response
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "This is the assistant response."
                    }
                }
            ]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        messages = [
            {"role": "user", "content": "Hello"}
        ]
        
        result = chat_completion(
            messages=messages,
            temperature=0.5,
            max_tokens=500,
            model="test-model",
            base_url="http://test-api.example.com/v1"
        )
        
        self.assertEqual(result, "This is the assistant response.")
        
        # Verify request payload
        call_args = mock_urlopen.call_args
        request_obj = call_args[0][0]
        self.assertEqual(request_obj.full_url, "http://test-api.example.com/v1/chat/completions")
        self.assertEqual(request_obj.get_method(), 'POST')
        
        # Verify payload structure
        payload = json.loads(request_obj.data.decode('utf-8'))
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["messages"], messages)
        self.assertEqual(payload["temperature"], 0.5)
        self.assertEqual(payload["max_tokens"], 500)

    @patch('ods_client.urllib.request.urlopen')
    def test_chat_completion_strips_thinking(self, mock_urlopen):
        """Test chat_completion strips <think> tags from response."""
        # Mock response with thinking tags
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "<think>Internal reasoning here</think>The actual answer is 42."
                    }
                }
            ]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        messages = [{"role": "user", "content": "What is the answer?"}]
        result = chat_completion(messages=messages)
        
        self.assertEqual(result, "The actual answer is 42.")
        self.assertNotIn("<think>", result)
        self.assertNotIn("</think>", result)

    @patch('ods_client.urllib.request.urlopen')
    def test_chat_completion_http_error(self, mock_urlopen):
        """Test chat_completion raises ODSClientError on HTTP errors."""
        # Mock HTTP error
        error_body = '{"error": {"message": "Invalid API key"}}'
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="http://test-api.example.com/v1/chat/completions",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=Mock()
        )
        mock_urlopen.side_effect.fp.read.return_value = error_body.encode('utf-8')
        
        messages = [{"role": "user", "content": "Test"}]
        
        with self.assertRaises(ODSClientError) as context:
            chat_completion(messages=messages)
        
        error_msg = str(context.exception)
        self.assertIn("HTTP 401", error_msg)
        self.assertIn("Unauthorized", error_msg)

    @patch('ods_client.urllib.request.urlopen')
    def test_chat_completion_network_error(self, mock_urlopen):
        """Test chat_completion raises ODSClientError on network errors."""
        # Mock network error
        mock_urlopen.side_effect = urllib.error.URLError("Connection timeout")
        
        messages = [{"role": "user", "content": "Test"}]
        
        with self.assertRaises(ODSClientError) as context:
            chat_completion(messages=messages)
        
        error_msg = str(context.exception)
        self.assertIn("Network error", error_msg)
        self.assertIn("Connection timeout", error_msg)

    @patch('ods_client.urllib.request.urlopen')
    def test_chat_completion_with_auth(self, mock_urlopen):
        """Test chat_completion includes auth header when API key is set."""
        # Mock successful response
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({
            "choices": [{"message": {"content": "Response"}}]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        # Set API key environment variable
        with patch.dict(os.environ, {'LITELLM_KEY': 'litellm-key-456'}):
            messages = [{"role": "user", "content": "Test"}]
            result = chat_completion(messages=messages)
        
        self.assertEqual(result, "Response")
        
        # Verify auth header was added
        call_args = mock_urlopen.call_args
        request_obj = call_args[0][0]
        self.assertEqual(request_obj.get_header('Authorization'), 'Bearer litellm-key-456')

    @patch('ods_client.urllib.request.urlopen')
    def test_chat_completion_no_choices(self, mock_urlopen):
        """Test chat_completion raises error when response has no choices."""
        # Mock response without choices
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({"error": "No choices"}).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        
        with self.assertRaises(ODSClientError) as context:
            chat_completion(messages=messages)
        
        self.assertIn("No choices in response", str(context.exception))


if __name__ == '__main__':
    unittest.main(verbosity=2)