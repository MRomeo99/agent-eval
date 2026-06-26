"""pytest configuration and shared fixtures."""

import os
from unittest.mock import MagicMock, patch

import pytest


def _noop_observe(func=None, *, name=None, as_type=None, capture_input=None,
                  capture_output=None, transform_to_string=None):
    """No-op @observe decorator for tests."""
    if func is not None:
        return func
    return lambda f: f


_mock_langfuse_instance = MagicMock()
_mock_langfuse_instance.get_current_trace_id.return_value = "test-trace-id"
_mock_langfuse_instance.flush.return_value = None
_mock_langfuse_instance.create_score.return_value = None
_mock_langfuse_instance.update_current_span.return_value = None
_mock_langfuse_instance.update_current_trace.return_value = None
_mock_langfuse_class = MagicMock(return_value=_mock_langfuse_instance)

_mock_portkey_instance = MagicMock()
_mock_portkey_class = MagicMock(return_value=_mock_portkey_instance)

# Patch at module level before any test modules import project code.
patch("langfuse.Langfuse", _mock_langfuse_class).start()
patch("langfuse.observe", _noop_observe).start()
patch("langfuse.get_client", return_value=_mock_langfuse_instance).start()
patch("portkey_ai.Portkey", _mock_portkey_class).start()


@pytest.fixture(autouse=True)
def set_test_env(monkeypatch):
    """Set required environment variables for all tests."""
    env_vars = {
        "LANGFUSE_PUBLIC_KEY": "pk-test",
        "LANGFUSE_SECRET_KEY": "sk-test",
        "LANGFUSE_BASE_URL": "http://localhost:3000",
        "PORTKEY_API_KEY": "test-portkey-key",
        "PORTKEY_VIRTUAL_KEY_GEMINI": "test-virtual-key",
        "PORTKEY_PROMPT_JUDGE_ID": "pp-test",
        "FACT_LIBRARY_BASE_URL": "http://localhost:8001",
        "DUCKDB_PATH": ":memory:",
    }
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)
