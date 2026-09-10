"""NFR-08: summarization/compression middleware.

Only the parts that don't require a live model call are tested here: the
compression-threshold check, and that `compress_thread` refuses to run
without a real API key rather than silently returning a templated or fake
summary. The actual Gemini-backed compression is pending live verification
(see the module docstring) — deliberately not tested with a mocked model
response, since that would not prove anything about real summarization
quality and could be mistaken for this being "done."
"""

import pytest

from src.context.summarization_middleware import compress_thread, needs_compression


def test_short_thread_does_not_need_compression():
    assert needs_compression("short thread") is False


def test_long_thread_needs_compression():
    long_thread = "x" * 5000
    assert needs_compression(long_thread) is True


def test_compress_thread_refuses_to_run_without_an_api_key(monkeypatch):
    monkeypatch.setattr("src.context.summarization_middleware.GEMINI_API_KEY", None)
    with pytest.raises(RuntimeError):
        compress_thread("some long investigation thread")
