"""ODS API client for journal backend."""
import os
import re
import json
import time
import urllib.request
import urllib.error
from config import ODS_BASE_URL, ODS_MODEL

# Module-level cache for context window
_context_window_cache = {
    "value": None,
    "timestamp": 0
}


class ODSClientError(Exception):
    """Custom exception for ODS client errors."""
    pass


def strip_thinking(text: str) -> str:
    """Strip <think>...</think> tags if a reasoning model emits them."""
    return re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE)


def extract_json(text: str):
    """
    Strip <think> blocks and markdown code fences, then find and parse
    the first valid JSON object {...} or list [...].
    
    Raises ValueError if no valid JSON found.
    """
    # Strip thinking blocks
    text = strip_thinking(text)
    
    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    text = re.sub(r'```(?:json)?\s*\n?(.*?)\n?```', r'\1', text, flags=re.DOTALL)
    
    # Find first JSON object or list
    # Try object first
    obj_match = re.search(r'\{.*\}', text, re.DOTALL)
    if obj_match:
        try:
            return json.loads(obj_match.group(0))
        except json.JSONDecodeError:
            pass
    
    # Try list
    list_match = re.search(r'\[.*\]', text, re.DOTALL)
    if list_match:
        try:
            return json.loads(list_match.group(0))
        except json.JSONDecodeError:
            pass
    
    raise ValueError("No valid JSON found in text")


def get_context_window(default: int = 16384) -> int:
    """
    Get the model's context window size, cached for 5 minutes.
    
    Checks in order:
    1. ODS_CONTEXT_WINDOW environment variable (if valid int > 1024)
    2. Model metadata from check_health() (n_ctx, context_window, or max_model_len)
    3. Falls back to default (16384)
    
    Returns:
        int: Context window size in tokens
    """
    global _context_window_cache
    
    # Check cache (5 minute TTL)
    now = time.time()
    if _context_window_cache["value"] is not None and (now - _context_window_cache["timestamp"]) < 300:
        return _context_window_cache["value"]
    
    result = default
    
    try:
        # First check environment variable
        env_value = os.environ.get("ODS_CONTEXT_WINDOW")
        if env_value:
            try:
                parsed = int(env_value)
                if parsed > 1024:
                    result = parsed
                    _context_window_cache["value"] = result
                    _context_window_cache["timestamp"] = now
                    return result
            except (ValueError, TypeError):
                pass
        
        # Otherwise inspect health check models
        health = check_health()
        if health.get("ok") and health.get("models"):
            for model in health["models"]:
                meta = model.get("meta", {})
                # Try multiple possible field names
                for field in ["n_ctx", "context_window", "max_model_len"]:
                    value = meta.get(field) or model.get(field)
                    if value:
                        try:
                            parsed = int(value)
                            if parsed > 0:
                                result = parsed
                                break
                        except (ValueError, TypeError):
                            continue
                if result != default:
                    break
        
        _context_window_cache["value"] = result
        _context_window_cache["timestamp"] = now
        return result
        
    except Exception:
        # Fall back safely on any error
        _context_window_cache["value"] = default
        _context_window_cache["timestamp"] = now
        return default


def check_health(base_url: str = None, timeout: int = 5) -> dict:
    """
    Check ODS API health by GETting {base_url}/models.
    
    Returns:
        {"ok": True, "models": [...], "base_url": ...} on success
        {"ok": False, "error": "..."} on failure (never crashes)
    """
    base = base_url or ODS_BASE_URL
    url = f"{base.rstrip('/')}/models"
    
    try:
        req = urllib.request.Request(url, method='GET')
        
        # Add auth header if available
        api_key = os.environ.get('ODS_API_KEY') or os.environ.get('LITELLM_KEY')
        if api_key:
            req.add_header('Authorization', f'Bearer {api_key}')
        
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read().decode('utf-8'))
            
            # Handle both {"data": [...]} and direct list response
            models = data.get('data', []) if isinstance(data, dict) else data
            
            return {
                "ok": True,
                "models": models,
                "base_url": base
            }
    
    except urllib.error.URLError as e:
        return {
            "ok": False,
            "error": f"Network error: {str(e)}"
        }
    except Exception as e:
        return {
            "ok": False,
            "error": f"Unexpected error: {str(e)}"
        }


def chat_completion(
    messages: list,
    temperature: float = 0.3,
    max_tokens: int = 1024,
    model: str = None,
    base_url: str = None,
    timeout: int = 60
) -> str:
    """
    POST to {base_url}/chat/completions and return cleaned assistant text.
    
    Args:
        messages: List of message dicts with 'role' and 'content'
        temperature: Sampling temperature (default 0.3)
        max_tokens: Maximum tokens to generate (default 1024)
        model: Model name (defaults to ODS_MODEL from config)
        base_url: Base URL (defaults to ODS_BASE_URL from config)
        timeout: Request timeout in seconds (default 60)
    
    Returns:
        Cleaned assistant text (with <think> tags stripped)
    
    Raises:
        ODSClientError: On network/HTTP errors
    """
    base = base_url or ODS_BASE_URL
    model_name = model or ODS_MODEL
    url = f"{base.rstrip('/')}/chat/completions"
    
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens
    }
    
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        # Add auth header if available
        api_key = os.environ.get('ODS_API_KEY') or os.environ.get('LITELLM_KEY')
        if api_key:
            req.add_header('Authorization', f'Bearer {api_key}')
        
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read().decode('utf-8'))
            
            # Extract assistant message
            if 'choices' not in data or not data['choices']:
                raise ODSClientError("No choices in response")
            
            choice = data['choices'][0]
            if 'message' not in choice:
                raise ODSClientError("No message in choice")
            
            content = choice['message'].get('content', '')
            
            # Strip thinking tags
            return strip_thinking(content)
    
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8') if e.fp else ''
        raise ODSClientError(f"HTTP {e.code}: {e.reason}\n{error_body}")
    
    except urllib.error.URLError as e:
        raise ODSClientError(f"Network error: {str(e)}")
    
    except json.JSONDecodeError as e:
        raise ODSClientError(f"Invalid JSON response: {str(e)}")
    
    except Exception as e:
        raise ODSClientError(f"Unexpected error: {str(e)}")