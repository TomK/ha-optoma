"""Tests for splitting the projector's byte stream into lines."""

from custom_components.optoma.protocol.framing import LineSplitter


def test_reply_after_prompt():
    assert LineSplitter().feed(b"Optoma_PJ> OK1\r\nOptoma_PJ> ") == ["OK1"]


def test_partial_line_buffered():
    s = LineSplitter()
    assert s.feed(b"OK04") == []
    assert s.feed(b"805\r\n") == ["OK04805"]


def test_failure_with_nul_padding():
    assert LineSplitter().feed(b"F\r\x00\x00\x00\x00\n") == ["F"]


def test_notification_and_reply_in_one_chunk():
    assert LineSplitter().feed(b"INFO1\r\nOK1\r\nOptoma_PJ> ") == ["INFO1", "OK1"]


def test_prompt_only():
    assert LineSplitter().feed(b"Optoma_PJ> ") == []


def test_prompt_split_across_reads():
    s = LineSplitter()
    assert s.feed(b"Optoma_") == []
    assert s.feed(b"PJ> OK1\r\n") == ["OK1"]
